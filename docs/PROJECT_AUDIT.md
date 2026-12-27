# Faultline v1.0 project audit

## Existing foundation retained
The original local Streamlit + SQLite project and its DefectDNA, DriftWatch and CAPA360 modules were retained and expanded.

## Added in this release
- Revised dashboard with Command Centre, DefectDNA, DriftWatch, CAPA360, Live Telemetry, Data Studio, and Evaluation pages.
- ThingSpeak read-only REST adapter with numeric channel validation, fixed HTTPS host, timeout, raw payload retention, timestamp freshness classification and duplicate-safe storage.
- Local telemetry simulator, explicitly marked SIMULATED.
- Ten deterministic scenario generator and scenario catalogue.
- Line-specific daily p-chart with variable subgroup-size limits; exploratory I-MR helper.
- CSV validation, replace/append import, data provenance profile and exports.
- SQLite telemetry and ingestion audit tables.
- Tests and updated setup/security documentation.

## Known gaps / not claimed complete
- No verified public feed is bundled; user must identify and validate a channel.
- No physical sensor/MQTT broker is included. A real bench sensor requires hardware, calibration and an adapter/publisher.
- No private MES/ERP/QMS connector or company data permission exists.
- The ten scenario generator exists, but a full benchmark report (sensitivity, false-positive rate, detection delay, confidence intervals) remains future work.
- CAPA DiD is descriptive/exploratory; no causal inference guarantee.
- No Power BI report, production SaaS multi-tenancy, SSO/RBAC or enterprise deployment is included.
- Docker runtime was not exercised in this environment.

## Validation performed
- Python bytecode compilation: passed.
- Unit tests: 10 passed.
- Streamlit UI runtime could not be launched in the build environment because Streamlit is not installed here. Install `requirements.txt` in the user's virtual environment before running.
