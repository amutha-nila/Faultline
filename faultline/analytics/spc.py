
import numpy as np
import pandas as pd


CHART_COLUMNS = [
    "event_date",
    "p",
    "ucl",
    "lcl",
    "center",
    "n",
    "d",
    "out_of_control",
]


def _empty_chart():
    return pd.DataFrame(columns=CHART_COLUMNS)


def _empty_meta(available=0):
    return {
        "status": "insufficient",
        "pbar": None,
        "signals": 0,
        "subgroups": available,
        "available": available,
    }


def p_chart(df, line_id):
    """
    Build a three-sigma p-chart for one production line.

    Daily subgroups are formed by aggregating valid production records.
    At least eight valid daily subgroups are required by this application
    before control limits are calculated.
    """
    required = {
        "line_id",
        "event_date",
        "units_produced",
        "defects",
    }

    if (
        df is None
        or not isinstance(df, pd.DataFrame)
        or df.empty
        or not required.issubset(df.columns)
    ):
        return _empty_chart(), _empty_meta()

    data = df.loc[
        df["line_id"].astype(str) == str(line_id)
    ].copy()

    if data.empty:
        return _empty_chart(), _empty_meta()

    data["units_produced"] = pd.to_numeric(
        data["units_produced"], errors="coerce"
    )

    data["defects"] = pd.to_numeric(
        data["defects"], errors="coerce"
    )

    data["event_date"] = pd.to_datetime(
        data["event_date"], errors="coerce"
    )

    # Remove missing, non-finite and invalid production records
    data = data.dropna(
        subset=[
            "event_date",
            "units_produced",
            "defects",
        ]
    )

    data = data[
        np.isfinite(data["units_produced"])
        & np.isfinite(data["defects"])
        & (data["units_produced"] > 0)
        & (data["defects"] >= 0)
        & (data["defects"] <= data["units_produced"])
    ]

    if data.empty:
        return _empty_chart(), _empty_meta()

    # Aggregate only valid records into daily subgroups
    chart = (
        data.groupby("event_date")
        .agg(
            n=("units_produced", "sum"),
            d=("defects", "sum"),
        )
        .reset_index()
        .sort_values("event_date")
        .reset_index(drop=True)
    )

    chart = chart[
        (chart["n"] > 0)
        & (chart["d"] >= 0)
        & (chart["d"] <= chart["n"])
    ].copy()

    available = len(chart)

    if available == 0:
        return _empty_chart(), _empty_meta()

    chart["p"] = chart["d"] / chart["n"]

    # Require eight daily subgroups before estimating limits.
    if available < 8:
        chart["ucl"] = np.nan
        chart["lcl"] = np.nan
        chart["center"] = np.nan
        chart["out_of_control"] = False

        meta = _empty_meta(available)

        return chart[CHART_COLUMNS], meta

    # Overall weighted fraction defective
    total_units = chart["n"].sum()
    total_defects = chart["d"].sum()

    pbar = total_defects / total_units

    chart["center"] = pbar

    # Variable subgroup-size three-sigma control limits
    standard_error = np.sqrt(
        pbar * (1 - pbar) / chart["n"]
    )

    chart["ucl"] = (
        pbar + 3 * standard_error
    ).clip(upper=1)

    chart["lcl"] = (
        pbar - 3 * standard_error
    ).clip(lower=0)

    chart["out_of_control"] = (
        (chart["p"] > chart["ucl"])
        | (chart["p"] < chart["lcl"])
    )

    meta = {
        "status": "ok",
        "pbar": float(pbar),
        "signals": int(chart["out_of_control"].sum()),
        "subgroups": available,
        "available": available,
    }

    return chart[CHART_COLUMNS], meta


def run_rule(chart):
    """
    Detect five or more consecutive points on the same side
    of the process center line.

    Returns the chart indices at which each qualifying run
    reaches five points and every subsequent point.
    """
    if (
        chart is None
        or not isinstance(chart, pd.DataFrame)
        or chart.empty
        or not {"p", "center"}.issubset(chart.columns)
    ):
        return []

    p = pd.to_numeric(
        chart["p"], errors="coerce"
    )

    center = pd.to_numeric(
        chart["center"], errors="coerce"
    )

    valid = (
        np.isfinite(p)
        & np.isfinite(center)
    )

    side = pd.Series(
        np.nan,
        index=chart.index,
        dtype=float,
    )

    side.loc[valid & (p > center)] = 1
    side.loc[valid & (p < center)] = -1

    endpoints = []
    run = 0
    previous = None

    for index, value in side.items():

        if pd.isna(value) or value == 0:
            run = 0
            previous = None

        elif value == previous:
            run += 1

            if run >= 5:
                endpoints.append(index)

        else:
            run = 1
            previous = value

    return endpoints


def _imr_insufficient(n):
    return {
        "status": "insufficient",
        "n": int(n),
        "mean": None,
        "moving_range_mean": None,
        "individual_ucl": None,
        "individual_lcl": None,
        "mr_ucl": None,
        "mr_lcl": None,
    }


def imr_chart(values):
    """
    Calculate Individuals and Moving Range control limits.

    Uses moving ranges of two consecutive observations.

    Constants:
        d2 = 1.128
        D4 = 3.267
        D3 = 0
    """
    try:
        values = pd.to_numeric(
            pd.Series(values),
            errors="coerce",
        )
    except (TypeError, ValueError):
        return _imr_insufficient(0)

    values = values.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna()

    n = len(values)

    if n < 5:
        return _imr_insufficient(n)

    mean = float(values.mean())

    moving = values.diff().abs().dropna()

    if moving.empty:
        return _imr_insufficient(n)

    mrbar = float(moving.mean())

    # For moving ranges of length two
    d2 = 1.128
    d4 = 3.267
    d3 = 0.0

    sigma = mrbar / d2

    individual_ucl = mean + 3 * sigma
    individual_lcl = mean - 3 * sigma

    mr_ucl = d4 * mrbar
    mr_lcl = d3 * mrbar

    return {
        "status": "ok",
        "n": int(n),
        "mean": mean,
        "moving_range_mean": mrbar,
        "individual_ucl": float(individual_ucl),
        "individual_lcl": float(individual_lcl),
        "mr_ucl": float(mr_ucl),
        "mr_lcl": float(mr_lcl),
    }
