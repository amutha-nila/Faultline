
import pandas as pd
import pytest

from faultline.analytics.capa import (
    before_after,
    difference_in_differences,
)


def sample_data():
    return pd.DataFrame({
        "event_date": [
            "2025-01-01",
            "2025-01-02",
            "2025-01-03",
            "2025-01-04",
            "2025-01-01",
            "2025-01-02",
            "2025-01-03",
            "2025-01-04",
        ],
        "line_id": [
            "T", "T", "T", "T",
            "C", "C", "C", "C",
        ],
        "units_produced": [
            100, 200, 100, 200,
            100, 100, 100, 100,
        ],
        "defects": [
            10, 20, 5, 10,
            10, 10, 10, 10,
        ],
    })


def test_before_after_uses_weighted_rates():
    data = sample_data()

    result = before_after(
        data,
        "T",
        "2025-01-03",
    )

    assert result["before_units"] == 300
    assert result["before_defects"] == 30
    assert result["before_rate"] == pytest.approx(0.10)

    assert result["after_units"] == 300
    assert result["after_defects"] == 15
    assert result["after_rate"] == pytest.approx(0.05)


def test_before_after_excludes_invalid_rows():
    data = sample_data()

    invalid = pd.DataFrame({
        "event_date": [
            "2025-01-01",
            "2025-01-01",
            "2025-01-01",
            "invalid-date",
        ],
        "line_id": ["T", "T", "T", "T"],
        "units_produced": [100, 100, 0, 100],
        "defects": [150, -5, 0, 5],
    })

    data = pd.concat(
        [data, invalid],
        ignore_index=True,
    )

    result = before_after(
        data,
        "T",
        "2025-01-03",
    )

    assert result["before_units"] == 300
    assert result["before_defects"] == 30
    assert result["before_batches"] == 2


def test_before_after_handles_missing_columns():
    data = pd.DataFrame({
        "line_id": ["T"],
        "units_produced": [100],
    })

    result = before_after(
        data,
        "T",
        "2025-01-03",
    )

    assert result["before_rate"] is None
    assert result["after_rate"] is None


def test_before_after_handles_empty_period():
    data = sample_data()

    result = before_after(
        data,
        "T",
        "2025-01-01",
    )

    assert result["before_units"] == 0
    assert result["before_rate"] is None
    assert result["after_units"] == 600


def test_did_calculates_exact_effect():
    data = sample_data()

    result = difference_in_differences(
        data,
        "T",
        "C",
        "2025-01-03",
    )

    expected = (0.05 - 0.10) - (0.10 - 0.10)

    assert result["did_effect"] == pytest.approx(expected)
    assert result["status"] == "exploratory"
    assert result["confidence_interval"] is None


def test_did_handles_missing_period():
    data = sample_data()

    data = data[
        ~(
            (data["line_id"] == "C")
            & (data["event_date"] >= "2025-01-03")
        )
    ]

    result = difference_in_differences(
        data,
        "T",
        "C",
        "2025-01-03",
    )

    assert result["did_effect"] is None
    assert result["control_post"]["rate"] is None


def test_did_excludes_invalid_production_rows():
    data = sample_data()

    invalid = pd.DataFrame({
        "event_date": ["2025-01-03"],
        "line_id": ["T"],
        "units_produced": [100],
        "defects": [150],
    })

    data = pd.concat(
        [data, invalid],
        ignore_index=True,
    )

    result = difference_in_differences(
        data,
        "T",
        "C",
        "2025-01-03",
    )

    assert result["treatment_post"]["units"] == 300
    assert result["treatment_post"]["defects"] == 15
