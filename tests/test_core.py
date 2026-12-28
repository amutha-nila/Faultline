
import pandas as pd
import pytest

from faultline.demo_data import make_demo_data
from faultline.analytics.defects import (
    group_quality,
    daily_quality,
    pareto,
)
from faultline.analytics.spc import (
    p_chart,
    run_rule,
    imr_chart,
)
from faultline.analytics.capa import (
    before_after,
    difference_in_differences,
)
from faultline.ingestion import parse_csv
from faultline.scenarios import (
    generate_scenario,
    scenario_catalog,
)
from faultline.live_sources import freshness_status


def test_demo_data_is_labelled_and_valid():
    d = make_demo_data(days=10)

    assert set(d.source_label) == {"synthetic_demo"}
    assert (d.defects <= d.units_produced).all()


def test_group_quality_and_daily():
    d = make_demo_data(days=12)

    assert not group_quality(d, "line_id").empty
    assert len(daily_quality(d)) == 12
    assert pareto(d).cumulative_pct.iloc[-1] == pytest.approx(100)


def test_p_chart_variable_subgroups():
    d = make_demo_data(days=12)

    chart, meta = p_chart(d, "LINE-A")

    assert meta["status"] == "ok"
    assert {"ucl", "lcl", "center", "p"}.issubset(chart.columns)


def test_p_chart_insufficient():
    _, meta = p_chart(make_demo_data(days=4), "LINE-A")

    assert meta["status"] == "insufficient"


def test_imr():
    result = imr_chart([1, 1.1, 1.2, 1.1, 1.3, 1.2])

    assert result["status"] == "ok"


def test_capa_before_after_and_did():
    d = make_demo_data(days=90)

    result = before_after(d, "LINE-B", "2025-03-01")

    assert result["before_units"] > 0
    assert result["after_units"] > 0

    did = difference_in_differences(
        d,
        "LINE-B",
        "LINE-A",
        "2025-03-01",
    )

    assert did["status"] == "exploratory"


def test_csv_validation():
    raw = (
        b"event_date,batch_id,product,line_id,machine_id,shift,"
        b"units_produced,defects\n"
        b"2025-01-01,b1,p1,L1,M1,Day,100,2\n"
    )

    d = parse_csv(raw)

    assert d.iloc[0].source_label == "uploaded"


def test_csv_rejects_invalid_counts():
    raw = (
        b"event_date,batch_id,product,line_id,machine_id,shift,"
        b"units_produced,defects\n"
        b"2025-01-01,b1,p1,L1,M1,Day,10,11\n"
    )

    with pytest.raises(ValueError):
        parse_csv(raw)


def test_ten_scenario_catalog_and_ground_truth():
    assert len(scenario_catalog()) == 10

    for sid in [f"S{i:02}" for i in range(1, 11)]:
        d = generate_scenario(sid, seed=7, days=8)

        assert d.source_label.nunique() == 1
        assert d.source_label.iloc[0] == f"synthetic_scenario_{sid}"


def test_freshness_classification():
    assert freshness_status("not-a-date") == "UNKNOWN"


# --------------------------------------------------
# SCENARIO GROUND-TRUTH VALIDATION
# --------------------------------------------------

def _scenario_rate(data):
    units = data["units_produced"].sum()
    defects = data["defects"].sum()

    if units <= 0:
        return None

    return defects / units


def test_scenario_ground_truth_behaviour():

    days = 180
    seed = 42

    dates = pd.date_range(
        "2025-01-01",
        periods=days,
        freq="D",
    )

    scenarios = {
        sid: generate_scenario(
            sid,
            seed=seed,
            days=days,
        )
        for sid in [f"S{i:02}" for i in range(1, 11)]
    }

    # S01: Stable baseline
    s01 = scenarios["S01"]

    first_half = s01[s01["event_date"] < dates[90]]
    second_half = s01[s01["event_date"] >= dates[90]]

    assert abs(
        _scenario_rate(first_half)
        - _scenario_rate(second_half)
    ) < 0.01

    # S02: Sudden deterioration on LINE-A
    s02 = scenarios["S02"]

    cut = int(days * 0.6)

    pre = s02[
        (s02["line_id"] == "LINE-A")
        & (s02["event_date"] < dates[cut])
    ]

    post = s02[
        (s02["line_id"] == "LINE-A")
        & (s02["event_date"] >= dates[cut])
    ]

    assert _scenario_rate(post) > _scenario_rate(pre) * 1.5

    # S03: Gradual drift on LINE-B
    s03 = scenarios["S03"]

    line_b = s03[s03["line_id"] == "LINE-B"]

    early = line_b[line_b["event_date"] < dates[60]]
    late = line_b[line_b["event_date"] >= dates[120]]

    assert _scenario_rate(late) > _scenario_rate(early)

    # S04: Successful sustained intervention
    s04 = scenarios["S04"]

    line_c = s04[s04["line_id"] == "LINE-C"]

    before = line_c[~line_c["intervention_applied"]]
    after = line_c[line_c["intervention_applied"]]

    assert len(before) > 0
    assert len(after) > 0

    assert _scenario_rate(after) < _scenario_rate(before) * 0.8

    # Verify intervention marker is exclusive to LINE-C
    assert not s04.loc[
        s04["line_id"] != "LINE-C",
        "intervention_applied",
    ].any()

    # S05: Ineffective intervention
    s05 = scenarios["S05"]

    line_c = s05[s05["line_id"] == "LINE-C"]

    before = line_c[~line_c["intervention_applied"]]
    after = line_c[line_c["intervention_applied"]]

    assert len(before) > 0
    assert len(after) > 0

    assert abs(
        _scenario_rate(after)
        - _scenario_rate(before)
    ) < 0.012

    # S06: Early elevated defect probability followed by baseline
    s06 = scenarios["S06"]

    early = s06[s06["event_date"] < dates[45]]
    later = s06[s06["event_date"] >= dates[45]]

    assert _scenario_rate(early) > _scenario_rate(later) * 1.4

    # S07: Improvement followed by deterioration
    s07 = scenarios["S07"]

    line_a = s07[s07["line_id"] == "LINE-A"]

    early = line_a[line_a["event_date"] < dates[45]]

    middle = line_a[
        (line_a["event_date"] >= dates[45])
        & (line_a["event_date"] < dates[108])
    ]

    late = line_a[line_a["event_date"] >= dates[108]]

    assert _scenario_rate(middle) < _scenario_rate(early)
    assert _scenario_rate(middle) < _scenario_rate(late)

    # S08: Night shift has elevated defect probability
    s08 = scenarios["S08"]

    shift_totals = s08.groupby("shift").agg(
        units=("units_produced", "sum"),
        defects=("defects", "sum"),
    )

    shift_rates = (
        shift_totals["defects"] / shift_totals["units"]
    )

    assert shift_rates["Night"] > shift_rates["Day"]
    assert shift_rates["Night"] > shift_rates["Evening"]

    # S09: M-A2 has elevated defect probability
    s09 = scenarios["S09"]

    machine_totals = s09.groupby("machine_id").agg(
        units=("units_produced", "sum"),
        defects=("defects", "sum"),
    )

    machine_rates = (
        machine_totals["defects"] / machine_totals["units"]
    )

    assert machine_rates["M-A2"] > machine_rates["M-A1"]

    # S10: Deliberately unequal LINE-A batch sizes
    s10 = scenarios["S10"]

    line_a = s10[s10["line_id"] == "LINE-A"]
    other_lines = s10[s10["line_id"] != "LINE-A"]

    assert line_a["units_produced"].std() > 30

    assert (
        line_a["units_produced"].max()
        - line_a["units_produced"].min()
    ) > 100

    assert (
        line_a["units_produced"].std()
        > other_lines["units_produced"].std()
    )
