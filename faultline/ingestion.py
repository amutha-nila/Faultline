import io
import pandas as pd


REQUIRED_COLUMNS = [
    "event_date",
    "batch_id",
    "product",
    "line_id",
    "machine_id",
    "shift",
    "units_produced",
    "defects",
]

OPTIONAL_COLUMNS = [
    "material_lot",
    "defect_type",
    "source_label",
]


def parse_csv(raw):
    if hasattr(raw, "getvalue"):
        raw = raw.getvalue()

    if isinstance(raw, str):
        raw = raw.encode("utf-8")

    if not raw:
        raise ValueError("The uploaded CSV is empty.")

    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise ValueError(f"Could not read CSV: {exc}") from exc

    df.columns = df.columns.str.strip()

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}"
        )

    if df.empty:
        raise ValueError("CSV contains no records.")

    for col in REQUIRED_COLUMNS[:6]:
        if df[col].isna().any():
            raise ValueError(f"Missing values in {col}.")

        df[col] = df[col].astype(str).str.strip()

        if (df[col] == "").any():
            raise ValueError(f"Empty values in {col}.")

    df["event_date"] = pd.to_datetime(
        df["event_date"], errors="coerce"
    )

    if df["event_date"].isna().any():
        raise ValueError("Invalid event_date values.")

    for col in ["units_produced", "defects"]:
        numeric = pd.to_numeric(df[col], errors="coerce")

        if numeric.isna().any():
            raise ValueError(f"{col} must contain numeric values.")

        if (numeric < 0).any():
            raise ValueError(f"{col} cannot be negative.")

        if (numeric % 1 != 0).any():
            raise ValueError(f"{col} must contain whole numbers.")

        df[col] = numeric.astype("int64")

    if (df["units_produced"] <= 0).any():
        raise ValueError("units_produced must be greater than zero.")

    if (df["defects"] > df["units_produced"]).any():
        raise ValueError(
            "Defects cannot exceed units produced."
        )

    for col in OPTIONAL_COLUMNS:
        if col not in df.columns:
            if col == "source_label":
                df[col] = "uploaded"
            elif col == "defect_type":
                df[col] = "Unspecified"
            else:
                df[col] = ""

    df["source_label"] = "uploaded"

    return df