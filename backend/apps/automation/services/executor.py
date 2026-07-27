"""Approval → execution → rollback workflow for `AutomationJob`. This is
where every safety guarantee the platform promises actually gets
enforced: recommendations must be approved before a job can exist,
automatic execution is gated by settings and a confidence/risk bar,
execution refuses to proceed if the sector's config has drifted since it
was simulated, dry-run never touches hardware, and a failed real
execution triggers an automatic rollback attempt.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.utils import timezone

from apps.automation.models import AutomationJob, ExecutionMode, JobStatus
from apps.automation.services import device_push
from apps.automation.services.device_push import DevicePushError
from apps.devices.models import Device, DeviceRole
from apps.optimization.models import OptimizationRecommendation, RecommendationStatus, RiskLevel

logger = logging.getLogger(__name__)

_RISK_ORDER = [RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]


class ExecutionSafetyError(Exception):
    """Raised whenever a safety precondition isn't met — an invalid
    status transition, automatic execution disabled/below its bar, or
    the sector's live config has drifted from what was simulated. Always
    means "refuse to act," never "act anyway."
    """


def _risk_levels_at_or_below(max_level: str) -> set[str]:
    return set(_RISK_ORDER[: _RISK_ORDER.index(max_level) + 1])


def create_job_for_recommendation(
    recommendation: OptimizationRecommendation,
    execution_mode: str,
    *,
    scheduled_for=None,
    dry_run: bool = True,
) -> AutomationJob:
    """A recommendation must already be approved before a job can be
    created for it — reviewing the recommendation and deciding how/when
    to execute it are separate steps.
    """
    if recommendation.status != RecommendationStatus.APPROVED:
        raise ExecutionSafetyError(
            f"Cannot create a job for a recommendation in status '{recommendation.status}' — approve it first."
        )

    if execution_mode == ExecutionMode.AUTOMATIC:
        if not settings.AUTOMATION_ALLOW_AUTOMATIC_EXECUTION:
            raise ExecutionSafetyError("Automatic execution is disabled (AUTOMATION_ALLOW_AUTOMATIC_EXECUTION=False).")
        if recommendation.confidence_score < settings.AUTOMATION_AUTOMATIC_MIN_CONFIDENCE:
            raise ExecutionSafetyError(
                f"Recommendation confidence {recommendation.confidence_score} is below the automatic-execution "
                f"threshold {settings.AUTOMATION_AUTOMATIC_MIN_CONFIDENCE}."
            )
        allowed_risk_levels = _risk_levels_at_or_below(settings.AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL)
        if recommendation.risk_level not in allowed_risk_levels:
            raise ExecutionSafetyError(
                f"Recommendation risk level '{recommendation.risk_level}' exceeds the automatic-execution "
                f"ceiling '{settings.AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL}'."
            )

    job = AutomationJob.objects.create(
        recommendation=recommendation,
        execution_mode=execution_mode,
        dry_run=dry_run,
        scheduled_for=scheduled_for,
        status=JobStatus.PENDING_APPROVAL,
    )

    if execution_mode == ExecutionMode.AUTOMATIC:
        # Cleared the bar above — system-approves immediately.
        # `approved_by` stays None, distinguishing this from human review.
        job.status = JobStatus.APPROVED
        job.approved_at = timezone.now()
        job.save(update_fields=["status", "approved_at", "updated_at"])

    return job


def approve_job(job: AutomationJob, user) -> AutomationJob:
    if job.status != JobStatus.PENDING_APPROVAL:
        raise ExecutionSafetyError(f"Cannot approve a job in status '{job.status}'.")

    job.approved_by = user
    job.approved_at = timezone.now()
    job.status = JobStatus.SCHEDULED if job.execution_mode == ExecutionMode.SCHEDULED else JobStatus.APPROVED
    job.save(update_fields=["approved_by", "approved_at", "status", "updated_at"])
    return job


def _check_no_drift(recommendation: OptimizationRecommendation) -> None:
    """Refuse to execute if the sector's live config no longer matches
    what the simulation this recommendation is based on assumed — someone
    else may have changed it in the meantime.
    """
    sector = recommendation.sector
    baseline = recommendation.simulation.baseline_snapshot
    current = {
        "center_frequency_mhz": sector.center_frequency_mhz,
        "channel_width_mhz": sector.channel_width_mhz,
        "tx_power_dbm": sector.tx_power_dbm,
        "antenna_gain_dbi": sector.antenna_gain_dbi,
        "frequency_band": sector.frequency_band,
    }
    drifted = {key: (baseline.get(key), current.get(key)) for key in baseline if baseline.get(key) != current.get(key)}
    if drifted:
        raise ExecutionSafetyError(
            f"Sector {sector.pk}'s configuration has changed since this recommendation was simulated "
            f"(baseline vs. current: {drifted}) — re-simulate and generate a fresh recommendation before executing."
        )


def _finalize_recommendation_status(job: AutomationJob) -> None:
    recommendation = job.recommendation
    if job.rollback_of_id:
        recommendation.status = RecommendationStatus.ROLLED_BACK
        job.rollback_of.status = JobStatus.ROLLED_BACK
        job.rollback_of.save(update_fields=["status", "updated_at"])
    else:
        recommendation.status = RecommendationStatus.APPLIED
    recommendation.save(update_fields=["status", "updated_at"])


def _attempt_auto_rollback(job: AutomationJob, devices: list[Device]) -> None:
    rollback_values = job.recommendation.current_values
    attempts = []
    for device in devices:
        try:
            device_push.push_config(device, rollback_values)
            attempts.append({"device_id": device.pk, "rolled_back": True})
        except DevicePushError as exc:
            attempts.append({"device_id": device.pk, "rolled_back": False, "error": str(exc)})
    job.result = {**job.result, "auto_rollback_attempts": attempts}
    job.save(update_fields=["result", "updated_at"])


def execute_job(job: AutomationJob) -> AutomationJob:
    """Execute an approved (or due-scheduled) job. Dry-run logs the plan
    without ever opening a device connection. A real run does pre-change
    drift check → push → post-change verification read, and attempts an
    automatic rollback if verification fails.
    """
    is_rollback = job.rollback_of_id is not None

    if job.status not in (JobStatus.APPROVED, JobStatus.SCHEDULED):
        raise ExecutionSafetyError(f"Cannot execute a job in status '{job.status}'.")
    if job.status == JobStatus.SCHEDULED and job.scheduled_for and job.scheduled_for > timezone.now():
        raise ExecutionSafetyError("Job is scheduled for the future — not due yet.")

    recommendation = job.recommendation
    values_to_apply = recommendation.current_values if is_rollback else recommendation.recommended_values

    if not is_rollback:
        _check_no_drift(recommendation)

    job.status = JobStatus.RUNNING
    job.save(update_fields=["status", "updated_at"])

    if job.dry_run:
        commands = device_push.build_commands(values_to_apply)
        job.result = {"dry_run": True, "planned_commands": commands, "target_values": values_to_apply}
        job.status = JobStatus.SUCCEEDED
        job.executed_at = timezone.now()
        job.save(update_fields=["status", "result", "executed_at", "updated_at"])
        _finalize_recommendation_status(job)
        return job

    devices = list(Device.objects.filter(sector=recommendation.sector, role=DeviceRole.ACCESS_POINT))
    if not devices:
        job.status = JobStatus.FAILED
        job.result = {"error": "No access point device found in this sector to push config to."}
        job.executed_at = timezone.now()
        job.save(update_fields=["status", "result", "executed_at", "updated_at"])
        return job

    device_results = []
    succeeded_devices = []
    failed = False
    for device in devices:
        try:
            push_result = device_push.push_config(device, values_to_apply)
            verification = device_push.read_current_radio_status(device)
            device_results.append({"device_id": device.pk, "push": push_result, "verification": verification})
            succeeded_devices.append(device)
        except DevicePushError as exc:
            failed = True
            device_results.append({"device_id": device.pk, "error": str(exc)})
            logger.error("Automation job %s failed on device %s: %s", job.pk, device.pk, exc)
            break  # stop pushing to further devices once one fails

    job.result = {"devices": device_results}
    job.executed_at = timezone.now()

    if failed:
        job.status = JobStatus.FAILED
        job.save(update_fields=["status", "result", "executed_at", "updated_at"])
        if succeeded_devices:
            _attempt_auto_rollback(job, succeeded_devices)
        return job

    job.status = JobStatus.SUCCEEDED
    job.save(update_fields=["status", "result", "executed_at", "updated_at"])
    _finalize_recommendation_status(job)
    return job


def rollback_job(job: AutomationJob, *, reason: str = "") -> AutomationJob:
    """Create and immediately execute a rollback job that restores the
    original (pre-change) values from `job.recommendation.current_values`.
    """
    if job.status not in (JobStatus.SUCCEEDED, JobStatus.FAILED):
        raise ExecutionSafetyError(f"Cannot roll back a job in status '{job.status}' — nothing to undo.")
    if job.rollback_of_id is not None:
        raise ExecutionSafetyError("Cannot roll back a rollback job.")

    rollback = AutomationJob.objects.create(
        recommendation=job.recommendation,
        execution_mode=ExecutionMode.MANUAL,
        status=JobStatus.APPROVED,
        dry_run=job.dry_run,
        rollback_of=job,
        approved_at=timezone.now(),
        result={"reason": reason} if reason else {},
    )
    return execute_job(rollback)


def execute_due_scheduled_jobs() -> dict:
    """Called by the Celery Beat sweep — executes every `scheduled` job
    whose time has come.
    """
    due_jobs = AutomationJob.objects.filter(status=JobStatus.SCHEDULED, scheduled_for__lte=timezone.now())
    executed = errors = 0
    for job in due_jobs:
        try:
            execute_job(job)
            executed += 1
        except Exception:
            logger.exception("Scheduled execution failed for job %s", job.pk)
            errors += 1
    return {"executed": executed, "errors": errors}
