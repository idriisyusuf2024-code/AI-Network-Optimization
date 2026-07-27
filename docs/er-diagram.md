# AWNOS Entity-Relationship Diagram

A logical ER diagram covering the structurally important models and
relationships across all 14 apps — not every field (see each app's
`models.py` for the full definition; `apps/telemetry/models.py` in
particular has ~20 metric fields on `TelemetryReading` not reproduced
here for readability).

```mermaid
erDiagram
    User {
        string username
        string email
        string role
        bool is_mfa_required
    }
    LoginHistory {
        string username_attempted
        bool was_successful
        datetime created_at
    }
    UserSession {
        string refresh_token_jti
        datetime revoked_at
    }
    AuditLog {
        string action
        string resource_type
        string resource_id
        json changes
    }
    TowerSite {
        string name
        string code
        point location
        string status
    }
    Sector {
        string name
        int azimuth_degrees
        int beamwidth_degrees
        string frequency_band
        int center_frequency_mhz
        int channel_width_mhz
        float tx_power_dbm
        float antenna_gain_dbi
    }
    Device {
        string name
        string hardware_model
        string role
        string mac_address
        string ip_address
        point location
        string status
    }
    Subscriber {
        string account_number
        string full_name
        point location
        string status
    }
    TelemetryReading {
        datetime collected_at
        string source
        float rssi_dbm
        float ccq_percent
        int connected_clients
    }
    HealthScore {
        float score
        float confidence
        json factors
        datetime computed_at
    }
    AIPrediction {
        string prediction_type
        float predicted_value
        float confidence_score
        string model_version
        json details
    }
    RFEvent {
        string event_type
        string severity
        float confidence
        datetime detected_at
        datetime resolved_at
    }
    RFSimulation {
        string simulation_type
        json input_parameters
        json baseline_snapshot
        json simulated_results
        float confidence_score
    }
    OptimizationRecommendation {
        string recommendation_type
        json current_values
        json recommended_values
        float confidence_score
        string risk_level
        string status
    }
    AutomationJob {
        string execution_mode
        string status
        bool dry_run
        json result
    }
    Report {
        string report_type
        string status
        datetime period_start
        datetime period_end
        json data
    }
    Notification {
        string notification_type
        string severity
        string title
        bool is_read
    }

    User ||--o{ LoginHistory : "attempts"
    User ||--o{ UserSession : "holds"
    User ||--o{ AuditLog : "acts as actor in"
    User ||--o{ AutomationJob : "approves"
    User ||--o{ Report : "requests"
    User ||--o{ Notification : "receives"

    TowerSite ||--o{ Sector : "contains"
    Sector ||--o{ Device : "hosts"
    Sector ||--o{ Subscriber : "serves"
    Device ||--o{ Subscriber : "connects"

    Device ||--o{ TelemetryReading : "reports"
    Device ||--o{ HealthScore : "scored by"
    Device ||--o{ AIPrediction : "predicted for"
    Sector ||--o{ AIPrediction : "predicted for"
    Device ||--o{ RFEvent : "detected on"
    Sector ||--o{ RFEvent : "detected on"

    Sector ||--o{ RFSimulation : "simulated for"
    RFSimulation ||--o{ OptimizationRecommendation : "backs (required FK)"
    Sector ||--o{ OptimizationRecommendation : "recommended for"
    Sector ||--o{ OptimizationRecommendation : "related_sector (optional)"

    OptimizationRecommendation ||--o{ AutomationJob : "executed via"
    AutomationJob ||--o| AutomationJob : "rollback_of (self-FK)"
```

## Notable constraints not visible in the diagram

- `OptimizationRecommendation.simulation` is a **required, `PROTECT`**
  foreign key — "never apply changes before simulation" is enforced by
  the schema, not just a process step (`apps/optimization/models.py`).
- `AutomationJob.recommendation` is also `PROTECT` — a recommendation
  can't be deleted out from under its execution history.
- `TelemetryReading` is **range-partitioned by month** at the PostgreSQL
  level (`collected_at`), via a hand-written migration
  (`apps/telemetry/migrations/0001_initial.py`) — the ORM model looks
  like any other table, but the physical storage is partitioned for
  query performance and cheap retention at millions-of-rows scale.
- `Device.location`, `TowerSite.location`, `Subscriber.location` are
  PostGIS `PointField(geography=True)` — all three are nullable, since
  AirControl-imported records may not report coordinates until someone
  fills them in.
