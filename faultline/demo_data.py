import numpy as np
import pandas as pd


def make_demo_data(days=90, seed=42):
    rng = np.random.default_rng(seed)

    dates = pd.date_range(
        "2025-01-01",
        periods=days,
        freq="D"
    )

    lines = ["LINE-A", "LINE-B", "LINE-C"]
    machines = {
        "LINE-A": ["M-A1", "M-A2"],
        "LINE-B": ["M-B1", "M-B2"],
        "LINE-C": ["M-C1", "M-C2"],
    }

    rows = []

    for day_index, day in enumerate(dates):
        for line in lines:
            for machine in machines[line]:
                units = int(rng.integers(80, 180))

                probability = {
                    "LINE-A": 0.035,
                    "LINE-B": 0.055,
                    "LINE-C": 0.025,
                }[line]

                # A gradual deterioration in LINE-C.
                if line == "LINE-C" and day_index > days * 0.65:
                    probability += 0.025

                # A sustained improvement in LINE-B.
                if line == "LINE-B" and day >= pd.Timestamp("2025-03-01"):
                    probability *= 0.65

                probability = min(probability, 0.5)

                defects = int(
                    rng.binomial(units, probability)
                )

                defect_types = [
                    "Surface",
                    "Dimensional",
                    "Assembly",
                    "Material",
                ]

                defect_type = rng.choice(
                    defect_types,
                    p=[0.4, 0.25, 0.2, 0.15]
                )

                rows.append({
                    "event_date": day,
                    "batch_id": f"B-{day:%Y%m%d}-{line}-{machine}",
                    "product": rng.choice(
                        ["Product-X", "Product-Y", "Product-Z"]
                    ),
                    "line_id": line,
                    "machine_id": machine,
                    "shift": rng.choice(
                        ["Day", "Evening", "Night"]
                    ),
                    "units_produced": units,
                    "defects": defects,
                    "material_lot": f"LOT-{rng.integers(100, 130)}",
                    "defect_type": defect_type,
                    "source_label": "synthetic_demo",
                })

    return pd.DataFrame(rows)