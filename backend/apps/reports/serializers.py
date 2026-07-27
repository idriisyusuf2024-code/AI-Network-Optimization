from rest_framework import serializers

from apps.reports.models import Report, ReportType


class ReportSerializer(serializers.ModelSerializer):
    requested_by_username = serializers.CharField(source="requested_by.username", read_only=True, default=None)

    class Meta:
        model = Report
        fields = [
            "id",
            "report_type",
            "status",
            "period_start",
            "period_end",
            "requested_by",
            "requested_by_username",
            "data",
            "narrative",
            "error",
            "generated_at",
            "created_at",
        ]
        read_only_fields = fields


class GenerateReportSerializer(serializers.Serializer):
    report_type = serializers.ChoiceField(choices=ReportType.choices)
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["period_start"] >= attrs["period_end"]:
            raise serializers.ValidationError("period_start must be before period_end.")
        return attrs
