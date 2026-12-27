# FAULTLINE — Manufacturing Quality Intelligence

**Find the signal. Understand the shift. Prove the action.**

Faultline is a local-first research and portfolio application for manufacturing quality analytics. It combines defect intelligence, statistical process monitoring, corrective-action evaluation, data ingestion and telemetry exploration.

## What is included

| Area | Implemented capability |
|---|---|
| Command Centre | Production KPIs, quality trend, line summary, defect composition, source labels |
| DefectDNA | Stratification by line/machine/product/shift/defect/material lot, Pareto and CSV export |
| DriftWatch | Line-specific daily p-chart with variable subgroup limits, five-point same-side run rule, exploratory I-MR summary for telemetry |
| CAPA360 | CAPA register, before/after summary, exploratory difference-in-differences |
| Live Telemetry | Read-only ThingSpeak public-channel fetch, timestamp freshness classification, local simulator, telemetry audit table |
| Data Studio | CSV validation, replace/append imports, provenance profile and export |
| Evaluation | Ten deterministic synthetic scenario specifications and generator |
| Storage | SQLite with indexes, telemetry deduplication and ingestion audit log |

## Quick start — Windows PowerShell

Use Python 3.12 (recommended) or another compatible Python 3.11+ installation.

```powershell
cd path\to\Faultline
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set a unique password in `.env`, for example a long random string. Do not use the example value. Then run:

```powershell
python -m streamlit run app.py
```

Open http://localhost:8501.

If `py -3.12` is unavailable, run `py -0p` to list installed Python versions and substitute an installed 3.11+ version.

## Live data: what is genuinely live?

### 1. Public ThingSpeak channel

In **Live Telemetry → ThingSpeak public channel**, enter a numeric public channel ID and fetch its latest records. A read key is optional and only needed for private channels. Faultline:

- fetches using the official ThingSpeak REST feed endpoint;
- validates the response shape and applies a request timeout;
- preserves original feed payload and observed timestamp;
- deduplicates by source/device/timestamp;
- maps only field labels that clearly indicate temperature, vibration, current or RPM;
- labels the source as an external public feed and classifies freshness.

A successful API request does **not** prove that the channel is a live factory feed. Verify the channel owner, data origin, licence and update frequency. Public channels may be stale, synthetic or unrelated to industrial production. A source is only as current as its latest observation.

### 2. Local telemetry simulator

Run in a second PowerShell terminal:

```powershell
.\.venv\Scripts\Activate.ps1
python -m faultline.sensor_simulator --interval 5
```

This writes simulated readings to the same SQLite database. It is for integration testing only and is explicitly labelled `SIMULATED`. It is not physical sensor data.

### 3. Physical sensor extension

To collect genuinely live measurements without a factory partnership, connect a bench motor and suitable temperature/vibration/current sensors to a microcontroller or edge computer. Send timestamped measurements to the same `save_telemetry` interface or a secured MQTT broker. Calibrate sensors and document the test rig. Never label a bench test as factory production data.

## Production quality CSV format

Required columns:

`event_date,batch_id,product,line_id,machine_id,shift,units_produced,defects`

Optional columns:

`material_lot,defect_type,source_label`

Dates must be parseable. Counts must be non-negative whole numbers and `defects` cannot exceed `units_produced`. Files are limited by `FAULTLINE_MAX_UPLOAD_MB` and one million rows. Do not upload confidential company data without permission.

A starter template is in `data/production_template.csv`.

## Ten scenario generator

Generate a scenario CSV from Python:

```powershell
python -c "from faultline.scenarios import generate_scenario; generate_scenario('S02').to_csv('data/scenario_S02.csv', index=False)"
```

Scenario records are synthetic and labelled. Scenario specifications are not evidence of model performance. Run the tests and design a separate evaluation report before reporting sensitivity, false-alarm rate or detection delay.

## Tests

```powershell
pytest -q
```

## Docker

```powershell
Copy-Item .env.example .env
# Edit .env and set a unique strong password
docker compose up --build
```

The container runs as a non-root user and stores SQLite data in a persistent volume. Docker startup has not been verified on every host; ensure Docker Desktop is running before using Compose.

## Data and research sources

- ThingSpeak API documentation: https://www.mathworks.com/help/thingspeak/ — API usage and channel access.
- Industrial Beverage Bottling Production Time-Series Dataset: https://zenodo.org/records/18146866 — review its CC BY 4.0 terms and source metadata before use.
- Renault AutoVI: https://zenodo.org/records/10254684 — CC BY-NC-SA 4.0; non-commercial terms apply.
- MVTec AD: https://www.mvtec.com/research-teaching/datasets/mvtec-ad — CC BY-NC-SA 4.0; non-commercial terms apply.
- Bosch Production Line Performance: https://www.kaggle.com/competitions/bosch-production-line-performance/data — follow competition rules; do not assume general commercial reuse rights.

These datasets are not interchangeable. Image anomaly datasets do not provide machine telemetry; monthly industry indicators are not machine-level live production measurements. Keep separate datasets and provenance.

## Important limitations

- No company has granted Faultline access to private factory systems. No private MES/ERP/QMS integration is included.
- The ThingSpeak connector is read-only and requires the user to identify a channel. The app does not ship with a verified live factory channel.
- The local simulator is synthetic, not real sensor evidence.
- DefectDNA associations are not causal root-cause findings.
- The p-chart uses daily aggregated subgroups by selected line. Confirm rational subgrouping, baseline stability, overdispersion and autocorrelation before operational interpretation.
- DiD is exploratory. Parallel trends, confounding, intervention assignment and uncertainty are not fully modelled.
- This is a portfolio/research prototype, not validated safety-critical factory software.

## Security notes

No default password is accepted; `.env` is excluded from Git. CSV imports are allowlisted and validated; database statements are parameterized; external requests use timeouts; telemetry deduplication prevents repeated feed entries. Do not expose Streamlit directly to the public internet. Before production deployment, add proper user identity, RBAC, CSRF-aware authentication, TLS reverse proxy, rate limiting, audit controls, encrypted backups, secret management, dependency scanning and independent security testing.
