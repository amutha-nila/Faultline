import pandas as pd

from faultline.analytics.defects import (
    group_quality,
    daily_quality,
    pareto,
)


def test_group_quality_handles_missing_required_columns():
    result = group_quality(
        pd.DataFrame({"line_id": ["LINE-A"]}),
        "line_id",
    )
    assert result.empty


def test_daily_quality_handles_missing_numeric_columns():
    result = daily_quality(
        pd.DataFrame({"event_date": ["2025-01-01"]})
    )
    assert result.empty


def test_pareto_handles_missing_defects_column():
    result = pareto(
        pd.DataFrame({"defect_type": ["Surface"]})
    )
    assert result.empty


def test_group_quality_excludes_invalid_production_rows():
    data = pd.DataFrame({
        "line_id": ["A", "A", "B", "B"],
        "units_produced": [100, 100, 0, 100],
        "defects": [5, 120, 2, -1],
    })

    result = group_quality(data, "line_id")

    assert len(result) == 1
    assert result.iloc[0]["line_id"] == "A"
    assert result.iloc[0]["units_produced"] == 100
    assert result.iloc[0]["defects"] == 5


def test_pareto_excludes_invalid_production_rows():
    data = pd.DataFrame({
        "defect_type": ["Surface", "Surface", "Assembly"],
        "units_produced": [100, 100, 100],
        "defects": [5, 120, -2],
    })

    result = pareto(data)

    assert len(result) == 1
    assert result.iloc[0]["defect_type"] == "Surface"
    assert result.iloc[0]["defects"] == 5
    assert result.iloc[0]["cumulative_pct"] == 100