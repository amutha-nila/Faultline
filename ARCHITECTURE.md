# Architecture

```text
Public ThingSpeak REST feed ─┐
Local bench sensor / MQTT ───┼─> validated telemetry adapter ─> SQLite telemetry + ingestion_runs
Local simulator (TEST ONLY) ┘                                  │
                                                               ├─> telemetry explorer / I-MR
CSV historical production data ─> validation + provenance ─> SQLite production
                                                               ├─> DefectDNA
                                                               ├─> DriftWatch (line-specific p-chart)
                                                               └─> CAPA360 (descriptive / exploratory DiD)
```

## Data classes

- `uploaded`: user-provided historical production data.
- `external_public_feed`: public API telemetry with source and observation timestamp.
- `SIMULATED`: local telemetry simulator records.
- `synthetic_demo` / `synthetic_scenario_*`: generated quality-analysis test data.

## Boundaries

- The external adapter is read-only. It does not control equipment.
- Raw external payloads are retained to support remapping when channel metadata changes.
- Telemetry deduplication key: `(source, device_id, observed_at)`.
- Production imports are validated before database writes.
- The dashboard is a local research interface. It is not a multi-tenant production SaaS deployment.
