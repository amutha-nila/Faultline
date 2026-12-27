import numpy as np
import pandas as pd


def p_chart(df, line_id):
    empty_meta = {"status": "insufficient", "pbar": None, "signals": 0, "subgroups": 0, "available": 0}
    if df is None or df.empty or "line_id" not in df:
        return pd.DataFrame(columns=["event_date", "p", "ucl", "lcl", "center", "n", "d", "out_of_control"]), empty_meta
    data = df[df["line_id"].astype(str) == str(line_id)].copy()
    data["units_produced"] = pd.to_numeric(data.get("units_produced"), errors="coerce")
    data["defects"] = pd.to_numeric(data.get("defects"), errors="coerce")
    data["event_date"] = pd.to_datetime(data["event_date"], errors="coerce")
    data = data[(data.units_produced > 0) & data.defects.notna() & data.event_date.notna()]
    if data.empty:
        return pd.DataFrame(columns=["event_date", "p", "ucl", "lcl", "center", "n", "d", "out_of_control"]), empty_meta
    chart = data.groupby("event_date").agg(n=("units_produced", "sum"), d=("defects", "sum")).reset_index()
    chart = chart[(chart.n > 0) & (chart.d >= 0) & (chart.d <= chart.n)].sort_values("event_date").reset_index(drop=True)
    available = len(chart)
    if available < 8:
        meta = dict(empty_meta, available=available, subgroups=available)
        return chart.assign(p=chart.d / chart.n, ucl=np.nan, lcl=np.nan, center=np.nan, out_of_control=False), meta
    pbar = chart.d.sum() / chart.n.sum()
    chart["p"] = chart.d / chart.n
    chart["center"] = pbar
    chart["ucl"] = (pbar + 3 * np.sqrt(pbar * (1-pbar) / chart.n)).clip(upper=1)
    chart["lcl"] = (pbar - 3 * np.sqrt(pbar * (1-pbar) / chart.n)).clip(lower=0)
    chart["out_of_control"] = (chart.p > chart.ucl) | (chart.p < chart.lcl)
    meta = {"status": "ok", "pbar": float(pbar), "signals": int(chart.out_of_control.sum()), "subgroups": available, "available": available}
    return chart, meta


def run_rule(chart):
    if chart is None or chart.empty or not {"p", "center"}.issubset(chart):
        return []
    p = pd.to_numeric(chart["p"], errors="coerce")
    center = pd.to_numeric(chart["center"], errors="coerce")
    side = pd.Series(np.nan, index=chart.index)
    side[p > center] = 1
    side[p < center] = -1
    endpoints = []
    run = 0
    previous = None
    for i, value in side.items():
        if pd.isna(value) or value == 0:
            run = 0
            previous = None
        elif value == previous:
            run += 1
            if run >= 5:
                endpoints.append(i)
        else:
            run = 1
            previous = value
    return endpoints


def imr_chart(values):
    values = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
    if len(values) < 5:
        return {"status": "insufficient", "n": len(values), "mean": None, "moving_range_mean": None, "individual_ucl": None, "individual_lcl": None, "mr_ucl": None, "mr_lcl": None}
    moving = values.diff().abs().dropna()
    if moving.empty:
        return {"status": "insufficient", "n": len(values), "mean": None, "moving_range_mean": None, "individual_ucl": None, "individual_lcl": None, "mr_ucl": None, "mr_lcl": None}
    mean = float(values.mean())
    mrbar = float(moving.mean())
    sigma = mrbar / 1.128
    return {"status": "ok", "n": int(len(values)), "mean": mean, "moving_range_mean": mrbar,
            "individual_ucl": mean + 3*sigma, "individual_lcl": mean - 3*sigma,
            "mr_ucl": mrbar * 3.267, "mr_lcl": 0.0}
