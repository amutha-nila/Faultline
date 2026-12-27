import pandas as pd


def _valid(df):
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    for col in ("units_produced", "defects"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out[(out.units_produced > 0) & out.defects.notna() & (out.defects >= 0)]


def group_quality(df, dimension):
    if dimension not in getattr(df, "columns", []):
        return pd.DataFrame(columns=[dimension, "units_produced", "defects", "defect_rate", "defect_rate_pct"])
    data = _valid(df)
    if data.empty:
        return pd.DataFrame(columns=[dimension, "units_produced", "defects", "defect_rate", "defect_rate_pct"])
    data = data.copy()
    data[dimension] = data[dimension].fillna("Missing").astype(str)
    grouped = data.groupby(dimension, dropna=False).agg(units=("units_produced", "sum"), defects=("defects", "sum")).reset_index()
    grouped = grouped.rename(columns={"units": "units_produced"})
    grouped["defect_rate"] = grouped["defects"] / grouped["units_produced"].where(grouped["units_produced"] != 0)
    grouped["defect_rate_pct"] = grouped["defect_rate"].fillna(0) * 100
    return grouped.sort_values(["defects", dimension], ascending=[False, True]).reset_index(drop=True)


def defect_summary(df):
    return group_quality(df, "defect_type").rename(columns={"defect_type": "defect_type"})


def daily_quality(df):
    if df is None or df.empty or "event_date" not in df:
        return pd.DataFrame(columns=["event_date", "units_produced", "defects", "defect_rate", "defect_rate_pct"])
    data = _valid(df)
    if data.empty:
        return pd.DataFrame(columns=["event_date", "units_produced", "defects", "defect_rate", "defect_rate_pct"])
    data = data.copy()
    data["event_date"] = pd.to_datetime(data["event_date"], errors="coerce")
    data = data[data.event_date.notna()]
    out = data.groupby("event_date").agg(units_produced=("units_produced", "sum"), defects=("defects", "sum")).reset_index()
    out["defect_rate"] = out["defects"] / out["units_produced"].where(out.units_produced != 0)
    out["defect_rate_pct"] = out["defect_rate"].fillna(0) * 100
    return out


def pareto(df, dimension="defect_type"):
    if df is None or df.empty or dimension not in df:
        return pd.DataFrame(columns=[dimension, "defects", "cumulative_defects", "cumulative_pct"])
    data = df.copy()
    data[dimension] = data[dimension].fillna("Missing").astype(str)
    data["defects"] = pd.to_numeric(data.get("defects"), errors="coerce").fillna(0)
    out = data.groupby(dimension, dropna=False)["defects"].sum().reset_index()
    out = out.sort_values(["defects", dimension], ascending=[False, True]).reset_index(drop=True)
    out["cumulative_defects"] = out["defects"].cumsum()
    total = out["defects"].sum()
    out["cumulative_pct"] = out["cumulative_defects"] / total * 100 if total else 0
    if not out.empty:
        out.loc[out.index[-1], "cumulative_pct"] = 100 if total else 0
    return out
