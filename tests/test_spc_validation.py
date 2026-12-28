import numpy as np
import pandas as pd
import pytest

from faultline.analytics.spc import (
    p_chart,
    run_rule,
    imr_chart,
)


def _production_data(units, defects, line_id="LINE-A"):
    return pd.DataFrame({
        "event_date": pd.date_range(
            "2026-01-01",
            periods=len(units),
            freq="D",
        ),
        "line_id": [line_id] * len(units),
        "units_produced": units,
        "defects": defects,
    })


def test_p_chart_handles_missing_columns():
    df = pd.DataFrame({
        "event_date": pd.date_range(
            "2026-01-01",
            periods=10,
            freq="D",
        ),
        "units_produced": [100] * 10,
    })

    chart, meta = p_chart(df, "LINE-A")

    assert chart.empty
    assert meta["status"] == "insufficient"


def test_p_chart_excludes_invalid_rows_before_aggregation():
    df = _production_data(
        units=[100] * 9,
        defects=[5, 6, -1, 7, 8, 4, 5, 6, 4],
    )

    chart, meta = p_chart(df, "LINE-A")

    assert meta["status"] == "ok"
    assert meta["subgroups"] == 8
    assert len(chart) == 8


def test_p_chart_uses_variable_subgroup_limits():
    df = _production_data(
        units=[100, 200, 300, 400, 500, 600, 700, 800],
        defects=[5, 10, 15, 20, 25, 30, 35, 40],
    )

    chart, meta = p_chart(df, "LINE-A")

    assert meta["status"] == "ok"
    assert meta["pbar"] == pytest.approx(0.05)

    assert chart["ucl"].notna().all()
    assert chart["lcl"].notna().all()

    assert len(
        np.unique(np.round(chart["ucl"], 8))
    ) > 1

    assert (chart["ucl"] >= chart["center"]).all()
    assert (chart["lcl"] <= chart["center"]).all()


def test_p_chart_rejects_defects_greater_than_units():
    df = _production_data(
        units=[100] * 8,
        defects=[5, 6, 7, 101, 8, 9, 4, 5],
    )

    chart, meta = p_chart(df, "LINE-A")

    assert meta["status"] == "insufficient"
    assert len(chart) == 7


def test_p_chart_filters_by_line_id():
    df = _production_data(
        units=[100] * 8,
        defects=[5] * 8,
    )

    other = _production_data(
        units=[100] * 8,
        defects=[20] * 8,
        line_id="LINE-B",
    )

    df = pd.concat([df, other], ignore_index=True)

    chart, meta = p_chart(df, "LINE-A")

    assert meta["status"] == "ok"
    assert meta["pbar"] == pytest.approx(0.05)
    assert len(chart) == 8


def test_p_chart_detects_out_of_control_points():
    df = _production_data(
        units=[100] * 9,
        defects=[5, 5, 5, 5, 5, 5, 5, 5, 80],
    )

    chart, meta = p_chart(df, "LINE-A")

    assert meta["status"] == "ok"
    assert chart["out_of_control"].iloc[-1]
    assert meta["signals"] >= 1


def test_run_rule_detects_five_consecutive_points():
    chart = pd.DataFrame({
        "p": [0.08, 0.09, 0.10, 0.11, 0.12],
        "center": [0.05] * 5,
    })

    result = run_rule(chart)

    assert len(result) == 1
    assert result[0] == chart.index[-1]


def test_run_rule_resets_after_missing_values():
    chart = pd.DataFrame({
        "p": [0.08, 0.09, np.nan, 0.10, 0.11, 0.12],
        "center": [0.05] * 6,
    })

    result = run_rule(chart)

    assert result == []


def test_run_rule_detects_run_after_reset():
    chart = pd.DataFrame({
        "p": [0.08, 0.09, np.nan, 0.10, 0.11, 0.12, 0.13, 0.14],
        "center": [0.05] * 8,
    })

    result = run_rule(chart)

    assert result == [7]


def test_run_rule_handles_missing_columns():
    chart = pd.DataFrame({
        "p": [0.08, 0.09, 0.10],
    })

    assert run_rule(chart) == []


def test_imr_handles_constant_values():
    values = pd.Series([10, 10, 10, 10, 10, 10, 10])

    result = imr_chart(values)

    assert result["status"] == "ok"
    assert result["moving_range_mean"] == pytest.approx(0)
    assert result["individual_ucl"] == pytest.approx(10)
    assert result["individual_lcl"] == pytest.approx(10)


def test_imr_ignores_non_finite_values():
    values = pd.Series([
        10, 11, np.inf, 12, np.nan, 13, 14, -np.inf, 15
    ])

    result = imr_chart(values)

    assert result["status"] == "ok"
    assert result["n"] == 6


def test_imr_requires_five_valid_observations():
    values = pd.Series([10, 11, np.nan, 12, np.inf])

    result = imr_chart(values)

    assert result["status"] == "insufficient"


def test_imr_control_limits_are_ordered():
    values = pd.Series([10, 11, 12, 11, 13, 12, 14, 13])

    result = imr_chart(values)

    assert result["status"] == "ok"
    assert result["individual_ucl"] > result["mean"]
    assert result["individual_lcl"] < result["mean"]
    assert result["mr_ucl"] >= result["moving_range_mean"]
    assert result["mr_lcl"] == 0
