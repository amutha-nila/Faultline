
import numpy as np
import pandas as pd


CATALOG = [
    {"id": "S01", "name": "Stable baseline", "ground_truth": "Constant low defect probability across all periods.", "evaluation": "No sustained shift should be detected."},
    {"id": "S02", "name": "Sudden deterioration", "ground_truth": "LINE-A probability increases abruptly at day 60% of the run.", "evaluation": "Post-change LINE-A rate exceeds pre-change rate."},
    {"id": "S03", "name": "Gradual process drift", "ground_truth": "LINE-B probability rises linearly across the run.", "evaluation": "Late-period LINE-B rate exceeds early-period rate."},
    {"id": "S04", "name": "Successful sustained intervention", "ground_truth": "LINE-C probability falls after 60% of run.", "evaluation": "Post-intervention LINE-C rate is lower."},
    {"id": "S05", "name": "Ineffective intervention", "ground_truth": "Intervention marker is present but probability is unchanged.", "evaluation": "No material pre/post rate change."},
    {"id": "S06", "name": "Regression-to-the-mean trap", "ground_truth": "A high-defect early period is followed by random mean reversion.", "evaluation": "Do not infer causality from regression alone."},
    {"id": "S07", "name": "Recurring defect after improvement", "ground_truth": "LINE-A improves, then deteriorates again.", "evaluation": "Middle rate lower than both adjacent periods."},
    {"id": "S08", "name": "Shift-specific defect issue", "ground_truth": "Night shift has elevated probability.", "evaluation": "Night rate exceeds Day and Evening rates."},
    {"id": "S09", "name": "Machine-specific defect issue", "ground_truth": "M-A2 has elevated probability.", "evaluation": "M-A2 rate exceeds M-A1 rate."},
    {"id": "S10", "name": "Unequal subgroup sizes", "ground_truth": "LINE-A uses deliberately unequal batch sizes.", "evaluation": "Subgroup sizes vary substantially."},
]


def scenario_catalog():
    return CATALOG


def generate_scenario(sid, seed=42, days=90):
    sid = str(sid).upper()
    ids = {x["id"] for x in CATALOG}

    if sid not in ids:
        raise ValueError(f"Unknown scenario {sid}")

    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=int(days), freq="D")

    lines = ["LINE-A", "LINE-B", "LINE-C"]

    machines = {
        "LINE-A": ["M-A1", "M-A2"],
        "LINE-B": ["M-B1", "M-B2"],
        "LINE-C": ["M-C1", "M-C2"],
    }

    rows = []
    cut = max(1, int(days * 0.6))

    for i, day in enumerate(dates):
        for line in lines:
            for machine in machines[line]:
                shift = rng.choice(["Day", "Evening", "Night"])

                base = 0.035
                probability = base

                intervention_applied = (
                    sid in {"S04", "S05"}
                    and line == "LINE-C"
                    and i >= cut
                )

                if sid == "S02" and line == "LINE-A" and i >= cut:
                    probability *= 2.2

                elif sid == "S03" and line == "LINE-B":
                    probability *= 1 + i / max(1, days)

                elif sid == "S04" and line == "LINE-C" and i >= cut:
                    probability *= 0.55

                elif sid == "S07" and line == "LINE-A":
                    if cut // 2 <= i < cut:
                        probability *= 0.55
                    elif i >= cut:
                        probability *= 1.8

                elif sid == "S06" and i < max(2, days // 4):
                    probability *= 2.0

                elif sid == "S08" and shift == "Night":
                    probability *= 1.8

                elif sid == "S09" and machine == "M-A2":
                    probability *= 1.8

                if sid == "S10" and line == "LINE-A":
                    units = int(
                        rng.integers(50, 251)
                        if i % 3 == 0
                        else rng.integers(90, 130)
                    )
                else:
                    units = int(rng.integers(100, 180))

                defects = int(
                    rng.binomial(
                        units,
                        min(float(probability), 0.55),
                    )
                )

                rows.append({
                    "event_date": day,
                    "batch_id": (
                        f"{sid}-{day:%Y%m%d}-{line}-{machine}"
                    ),
                    "product": rng.choice(
                        ["Product-X", "Product-Y", "Product-Z"]
                    ),
                    "line_id": line,
                    "machine_id": machine,
                    "shift": shift,
                    "units_produced": units,
                    "defects": defects,
                    "material_lot": f"LOT-{rng.integers(100, 130)}",
                    "defect_type": rng.choice(
                        ["Surface", "Dimensional", "Assembly", "Material"]
                    ),
                    "intervention_applied": bool(intervention_applied),
                    "source_label": f"synthetic_scenario_{sid}",
                })

    return pd.DataFrame(rows)
