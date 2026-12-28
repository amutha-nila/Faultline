
import pandas as pd


def _valid(df):
    """Return rows with valid production and defect counts."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame()

    required = {"units_produced", "defects"}

    if not required.issubset(df.columns):
        return pd.DataFrame()

    data = df.copy()

    data["units_produced"] = pd.to_numeric(
        data["units_produced"], errors="coerce"
    )
    data["defects"] = pd.to_numeric(
        data["defects"], errors="coerce"
    )

    data = data.dropna(subset=["units_produced", "defects"])

    data = data[
        (data["units_produced"] > 0)
        & (data["defects"] >= 0)
        & (data["defects"] <= data["units_produced"])
    ]

    return data


def group_quality(df, dimension):
    """Aggregate production and defect counts by a selected dimension."""
    columns = [
        dimension,
        "units_produced",
        "defects",
        "defect_rate",
        "defect_rate_pct",
    ]

    if (
        df is None
        or not isinstance(df, pd.DataFrame)
        or dimension not in df.columns
    ):
        return pd.DataFrame(columns=columns)

    data = _valid(df)

    if data.empty:
        return pd.DataFrame(columns=columns)

    data[dimension] = (
        data[dimension]
        .fillna("Missing")
        .astype(str)
        .str.strip()
        .replace("", "Missing")
    )

    grouped = (
        data.groupby(dimension, dropna=False)
        .agg(
            units_produced=("units_produced", "sum"),
            defects=("defects", "sum"),
        )
        .reset_index()
    )

    grouped["defect_rate"] = (
        grouped["defects"] / grouped["units_produced"]
    )

    grouped["defect_rate_pct"] = (
        grouped["defect_rate"] * 100
    )

    return grouped.sort_values(
        ["defects", dimension],
        ascending=[False, True],
    ).reset_index(drop=True)


def defect_summary(df):
    """Return defect totals grouped by defect type."""
    return group_quality(df, "defect_type")


def daily_quality(df):
    """Aggregate daily production and defect rates."""
    columns = [
        "event_date",
        "units_produced",
        "defects",
        "defect_rate",
        "defect_rate_pct",
    ]

    if (
        df is None
        or not isinstance(df, pd.DataFrame)
        or "event_date" not in df.columns
    ):
        return pd.DataFrame(columns=columns)

    data = _valid(df)

    if data.empty:
        return pd.DataFrame(columns=columns)

    data["event_date"] = pd.to_datetime(
        data["event_date"], errors="coerce"
    )

    data = data.dropna(subset=["event_date"])

    if data.empty:
        return pd.DataFrame(columns=columns)

    result = (
        data.groupby("event_date")
        .agg(
            units_produced=("units_produced", "sum"),
            defects=("defects", "sum"),
        )
        .reset_index()
        .sort_values("event_date")
        .reset_index(drop=True)
    )

    result["defect_rate"] = (
        result["defects"] / result["units_produced"]
    )

    result["defect_rate_pct"] = (
        result["defect_rate"] * 100
    )

    return result


def pareto(df, dimension="defect_type"):
    """Build a Pareto summary from valid production records."""
    columns = [
        dimension,
        "defects",
        "cumulative_defects",
        "cumulative_pct",
    ]

    if (
        df is None
        or not isinstance(df, pd.DataFrame)
        or dimension not in df.columns
    ):
        return pd.DataFrame(columns=columns)

    data = _valid(df)

    if data.empty:
        return pd.DataFrame(columns=columns)

    data[dimension] = (
        data[dimension]
        .fillna("Missing")
        .astype(str)
        .str.strip()
        .replace("", "Missing")
    )

    result = (
        data.groupby(dimension, dropna=False)["defects"]
        .sum()
        .reset_index()
        .sort_values(
            ["defects", dimension],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    result["cumulative_defects"] = result["defects"].cumsum()

    total_defects = result["defects"].sum()

    if total_defects > 0:
        result["cumulative_pct"] = (
            result["cumulative_defects"] / total_defects * 100
        )
        result.loc[result.index[-1], "cumulative_pct"] = 100.0
    else:
        result["cumulative_pct"] = 0.0

    return result
