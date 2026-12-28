
import numpy as np
import pandas as pd


def _empty_result():
    return {
        "before_units": 0,
        "before_defects": 0,
        "before_rate": None,
        "before_rate_pct": None,
        "before_batches": 0,
        "after_units": 0,
        "after_defects": 0,
        "after_rate": None,
        "after_rate_pct": None,
        "after_batches": 0,
        "percentage_change": None,
    }


def _valid_data(df):
    """Keep only valid production records with valid dates."""
    required = {
        "event_date",
        "line_id",
        "units_produced",
        "defects",
    }

    if (
        df is None
        or not isinstance(df, pd.DataFrame)
        or df.empty
        or not required.issubset(df.columns)
    ):
        return pd.DataFrame(
            columns=[
                "event_date",
                "line_id",
                "units_produced",
                "defects",
            ]
        )

    data = df.copy()

    data["event_date"] = pd.to_datetime(
        data["event_date"],
        errors="coerce",
    )

    data["units_produced"] = pd.to_numeric(
        data["units_produced"],
        errors="coerce",
    )

    data["defects"] = pd.to_numeric(
        data["defects"],
        errors="coerce",
    )

    data = data.dropna(
        subset=[
            "event_date",
            "line_id",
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

    return data.copy()


def _weighted(df):
    """Calculate the weighted defect rate from valid records."""
    if (
        df is None
        or df.empty
        or not {"units_produced", "defects"}.issubset(df.columns)
    ):
        return 0, 0, None

    units = float(df["units_produced"].sum())
    defects = float(df["defects"].sum())

    if units <= 0:
        return 0, 0, None

    rate = defects / units

    return int(units), int(defects), float(rate)


def before_after(df, line_id, intervention_date):
    """
    Compare weighted defect rates before and after an intervention.

    Before: event_date < intervention_date
    After:  event_date >= intervention_date
    """
    result = _empty_result()

    try:
        intervention = pd.Timestamp(intervention_date)
    except (TypeError, ValueError):
        return result

    if pd.isna(intervention):
        return result

    data = _valid_data(df)

    if data.empty:
        return result

    data = data[
        data["line_id"].astype(str) == str(line_id)
    ]

    before = data[
        data["event_date"] < intervention
    ]

    after = data[
        data["event_date"] >= intervention
    ]

    bu, bd, br = _weighted(before)
    au, ad, ar = _weighted(after)

    percentage_change = None

    if br is not None and br > 0 and ar is not None:
        percentage_change = (
            (ar - br) / br
        ) * 100

    return {
        "before_units": bu,
        "before_defects": bd,
        "before_rate": br,
        "before_rate_pct": None if br is None else br * 100,
        "before_batches": int(len(before)),
        "after_units": au,
        "after_defects": ad,
        "after_rate": ar,
        "after_rate_pct": None if ar is None else ar * 100,
        "after_batches": int(len(after)),
        "percentage_change": percentage_change,
    }


def difference_in_differences(
    df,
    treatment_line,
    control_line,
    intervention_date,
):
    """
    Calculate an exploratory weighted-rate
    Difference-in-Differences estimate.

    The estimate is not automatically causal.
    Parallel trends and confounding assumptions
    require separate assessment.
    """
    try:
        intervention = pd.Timestamp(intervention_date)
    except (TypeError, ValueError):
        intervention = pd.NaT

    data = _valid_data(df)

    def period(line, pre):
        if pd.isna(intervention) or data.empty:
            selected = data.iloc[0:0]
        else:
            selected = data[
                data["line_id"].astype(str) == str(line)
            ]

            if pre:
                selected = selected[
                    selected["event_date"] < intervention
                ]
            else:
                selected = selected[
                    selected["event_date"] >= intervention
                ]

        units, defects, rate = _weighted(selected)

        return {
            "units": units,
            "defects": defects,
            "rate": rate,
            "batches": int(len(selected)),
        }

    tpre = period(treatment_line, True)
    tpost = period(treatment_line, False)

    cpre = period(control_line, True)
    cpost = period(control_line, False)

    rates = [
        tpre["rate"],
        tpost["rate"],
        cpre["rate"],
        cpost["rate"],
    ]

    if any(rate is None for rate in rates):
        effect = None
    else:
        effect = (
            (tpost["rate"] - tpre["rate"])
            - (cpost["rate"] - cpre["rate"])
        )

    return {
        "status": "exploratory",
        "treatment_pre": tpre,
        "treatment_post": tpost,
        "control_pre": cpre,
        "control_post": cpost,
        "did_effect": effect,
        "confidence_interval": None,
        "warning": (
            "Observational estimate; causality requires "
            "parallel trends, confounding assessment "
            "and adequate data."
        ),
    }
