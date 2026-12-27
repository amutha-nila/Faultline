import pandas as pd
import numpy as np


def _weighted(df):
    units = pd.to_numeric(df["units_produced"], errors="coerce").fillna(0).sum()
    defects = pd.to_numeric(df["defects"], errors="coerce").fillna(0).sum()
    rate = defects / units if units else None
    return units, defects, rate


def before_after(df, line_id, intervention_date):
    data = df[df["line_id"].astype(str) == str(line_id)].copy()
    data["event_date"] = pd.to_datetime(data["event_date"], errors="coerce")
    intervention = pd.Timestamp(intervention_date)
    before = data[data.event_date < intervention]
    after = data[data.event_date >= intervention]
    bu, bd, br = _weighted(before)
    au, ad, ar = _weighted(after)
    pct = ((ar-br)/br*100) if br not in (None, 0) and ar is not None else None
    return {"before_units": int(bu), "before_defects": int(bd), "before_rate": br,
            "before_rate_pct": None if br is None else br*100, "before_batches": int(len(before)),
            "after_units": int(au), "after_defects": int(ad), "after_rate": ar,
            "after_rate_pct": None if ar is None else ar*100, "after_batches": int(len(after)),
            "percentage_change": pct}


def difference_in_differences(df, treatment_line, control_line, intervention_date):
    intervention = pd.Timestamp(intervention_date)
    data = df.copy()
    data["event_date"] = pd.to_datetime(data["event_date"], errors="coerce")
    def period(line, pre):
        d = data[data["line_id"].astype(str) == str(line)]
        d = d[d.event_date < intervention] if pre else d[d.event_date >= intervention]
        units, defects, rate = _weighted(d)
        return {"units": int(units), "defects": int(defects), "rate": rate, "batches": int(len(d))}
    tpre, tpost = period(treatment_line, True), period(treatment_line, False)
    cpre, cpost = period(control_line, True), period(control_line, False)
    if None in (tpre["rate"], tpost["rate"], cpre["rate"], cpost["rate"]):
        effect = None
    else:
        effect = (tpost["rate"]-tpre["rate"]) - (cpost["rate"]-cpre["rate"])
    return {"status": "exploratory", "treatment_pre": tpre, "treatment_post": tpost,
            "control_pre": cpre, "control_post": cpost, "did_effect": effect,
            "confidence_interval": None,
            "warning": "Observational estimate; causality requires parallel trends, confounding assessment and adequate data."}
