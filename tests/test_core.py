import pandas as pd
import pytest
from faultline.demo_data import make_demo_data
from faultline.analytics.defects import group_quality,daily_quality,pareto
from faultline.analytics.spc import p_chart,run_rule,imr_chart
from faultline.analytics.capa import before_after,difference_in_differences
from faultline.ingestion import parse_csv
from faultline.scenarios import generate_scenario,scenario_catalog
from faultline.live_sources import freshness_status

def test_demo_data_is_labelled_and_valid():
    d=make_demo_data(days=10); assert set(d.source_label)=={'synthetic_demo'}; assert (d.defects<=d.units_produced).all()
def test_group_quality_and_daily():
    d=make_demo_data(days=12); assert not group_quality(d,'line_id').empty; assert len(daily_quality(d))==12
    assert pareto(d).cumulative_pct.iloc[-1]==pytest.approx(100)
def test_p_chart_variable_subgroups():
    d=make_demo_data(days=12); chart,meta=p_chart(d,'LINE-A'); assert meta['status']=='ok'; assert {'ucl','lcl','center','p'}.issubset(chart.columns)
def test_p_chart_insufficient():
    _,meta=p_chart(make_demo_data(days=4),'LINE-A'); assert meta['status']=='insufficient'
def test_imr():
    r=imr_chart([1,1.1,1.2,1.1,1.3,1.2]); assert r['status']=='ok'
def test_capa_before_after_and_did():
    d=make_demo_data(days=90); r=before_after(d,'LINE-B','2025-03-01'); assert r['before_units']>0 and r['after_units']>0
    did=difference_in_differences(d,'LINE-B','LINE-A','2025-03-01'); assert did['status']=='exploratory'
def test_csv_validation():
    raw=b'event_date,batch_id,product,line_id,machine_id,shift,units_produced,defects\n2025-01-01,b1,p1,L1,M1,Day,100,2\n'
    d=parse_csv(raw); assert d.iloc[0].source_label=='uploaded'
def test_csv_rejects_invalid_counts():
    raw=b'event_date,batch_id,product,line_id,machine_id,shift,units_produced,defects\n2025-01-01,b1,p1,L1,M1,Day,10,11\n'
    with pytest.raises(ValueError): parse_csv(raw)
def test_ten_scenario_catalog_and_ground_truth():
    assert len(scenario_catalog())==10
    for sid in [f'S{i:02}' for i in range(1,11)]:
        d=generate_scenario(sid,seed=7,days=8); assert d.source_label.nunique()==1; assert d.source_label.iloc[0]==f'synthetic_scenario_{sid}'
def test_freshness_classification():
    assert freshness_status('not-a-date')=='UNKNOWN'
