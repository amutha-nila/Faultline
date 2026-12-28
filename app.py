
import os
import json
from pathlib import Path
from datetime import datetime, timezone, date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from faultline.config import ACCESS_PASSWORD, MAX_UPLOAD_MB
from faultline.db import (
    init_db,
    load_production,
    replace_production,
    append_production,
    add_capa,
    load_capa,
    load_telemetry,
    load_ingestion_runs,
)
from faultline.security import authenticate, validate_upload, safe_text
from faultline.ingestion import parse_csv
from faultline.demo_data import make_demo_data
from faultline.analytics.defects import (
    group_quality,
    defect_summary,
    daily_quality,
    pareto,
)
from faultline.analytics.spc import p_chart, run_rule, imr_chart
from faultline.analytics.capa import before_after, difference_in_differences
from faultline.analytics.defect_model import evaluate_defect_classifier
from faultline.live_sources import fetch_thingspeak, freshness_status


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="FAULTLINE | Manufacturing Intelligence",
    page_icon="F",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()


# ============================================================
# STYLING
# ============================================================

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');

:root {
    --bg: #080f1b;
    --panel: #101d2d;
    --line: #263b51;
    --muted: #93a8bd;
    --cyan: #64ded5;
    --text: #edf4fb;
}

.stApp {
    background: radial-gradient(
        ellipse at 10% -10%,
        #173e50 0%,
        #0b1726 38%,
        #080f1b 78%
    );
    color: var(--text);
    font-family: Manrope, sans-serif;
}

.block-container {
    max-width: 1540px;
    padding-top: 1.35rem;
    padding-bottom: 3rem;
}

[data-testid=stSidebar] {
    background: linear-gradient(180deg, #101e30, #091321);
    border-right: 1px solid var(--line);
}

[data-testid=stSidebar] * {
    color: #dce8f5;
}

.hero {
    padding: 30px 34px;
    border: 1px solid #31556b;
    border-radius: 22px;
    background: linear-gradient(112deg, #1a58614a, #51498738);
    box-shadow: 0 18px 60px #0004;
    margin-bottom: 20px;
}

.hero .eyebrow {
    font: 500 .69rem 'DM Mono';
    letter-spacing: 2.2px;
    color: var(--cyan);
}

.hero h1 {
    font-size: 2.25rem;
    letter-spacing: -1.2px;
    margin: .35rem 0;
    color: #f5f8ff;
}

.hero p {
    color: #a7bacd;
    margin: 0;
    max-width: 850px;
}

.kpi {
    background: linear-gradient(145deg, #172a40, #101b2b);
    border: 1px solid #2a4058;
    border-radius: 16px;
    padding: 17px 19px;
    min-height: 112px;
}

.kpi .label {
    font: 500 .68rem 'DM Mono';
    letter-spacing: 1.2px;
    color: #8fa6bd;
}

.kpi .value {
    font-size: 1.85rem;
    font-weight: 800;
    color: #f4f8ff;
    margin-top: 6px;
}

.kpi .sub {
    font-size: .75rem;
    color: #8fa6bd;
}

.panel {
    background: #101c2b99;
    border: 1px solid #263b51;
    border-radius: 16px;
    padding: 18px 20px;
}

.stButton > button {
    border-radius: 10px;
    border: 1px solid #4c8992;
    background: linear-gradient(100deg, #1a6570, #4b4b83);
    color: white;
    font-weight: 700;
    transition: .2s;
}

.stButton > button:hover {
    transform: translateY(-1px);
    border-color: #7ce9df;
    color: white;
}

.stDownloadButton > button {
    border-radius: 9px;
}

.stTabs [data-baseweb=tab] {
    font-weight: 700;
}

.stDataFrame {
    border: 1px solid #263b51;
    border-radius: 12px;
    overflow: hidden;
}

[data-testid=stMetric] {
    background: #142337;
    border: 1px solid #2a4058;
    border-radius: 13px;
    padding: 12px 14px;
}

.small-muted {
    color: #93a8bd;
    font-size: .82rem;
}

.status-dot {
    color: #65e0b8;
}

.stAlert {
    border-radius: 12px;
}
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def hero(title, desc, tag):
    st.markdown(
        f"""
        <div class="hero">
            <div class="eyebrow">{tag}</div>
            <h1>{title}</h1>
            <p>{desc}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi(label, value, sub=""):
    st.markdown(
        f"""
        <div class="kpi">
            <div class="label">{label}</div>
            <div class="value">{value}</div>
            <div class="sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def chart_theme(fig):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Manrope", color="#dce8f5"),
        margin=dict(l=12, r=12, t=45, b=12),
        legend=dict(orientation="h", y=1.12),
    )
    return fig


def source_note(label):
    st.caption(
        f"Data classification: **{label}**. "
        "Source labels and observation timestamps are retained; "
        "synthetic data is never represented as actual factory data."
    )


@st.cache_data(show_spinner=False)
def get_defectdna_evaluation():
    dataset_path = (
        Path(__file__).resolve().parent
        / "data"
        / "external"
        / "steel_plates_faults.csv"
    )

    return evaluate_defect_classifier(dataset_path)


# ============================================================
# AUTHENTICATION
# ============================================================

if not ACCESS_PASSWORD:
    hero(
        "FAULTLINE",
        "Find the signal. Understand the shift. Prove the action.",
        "MANUFACTURING QUALITY INTELLIGENCE",
    )

    st.error("Workspace is locked because no password is configured.")

    st.code(
        "Copy-Item .env.example .env\nnotepad .env",
        language="powershell",
    )

    st.info(
        "Set FAULTLINE_ACCESS_PASSWORD in .env, save, "
        "then restart the app."
    )
    st.stop()


if not st.session_state.get("auth"):
    hero(
        "FAULTLINE",
        "A quality intelligence workspace for manufacturing data.",
        "SECURE LOCAL WORKSPACE",
    )

    with st.form("login"):
        pwd = st.text_input("Workspace password", type="password")

        if st.form_submit_button(
            "Unlock workspace",
            use_container_width=True,
        ):
            if authenticate(pwd):
                st.session_state.auth = True
                st.rerun()
            else:
                st.error("Invalid password.")

    st.caption(
        "Local prototype authentication. "
        "Do not expose this app directly to the public internet."
    )
    st.stop()


# ============================================================
# WORKSPACE NAVIGATION
# ============================================================

pages = [
    "Command Centre",
    "DefectDNA",
    "DriftWatch",
    "CAPA360",
    "Live Telemetry",
    "Data Studio",
    "Evaluation & Methods",
]

st.sidebar.markdown("# FAULTLINE")
st.sidebar.caption("MANUFACTURING QUALITY INTELLIGENCE")

page = st.sidebar.radio(
    "WORKSPACE",
    pages,
    label_visibility="collapsed",
)

st.sidebar.divider()
st.sidebar.markdown(
    '<span class="status-dot">●</span> LOCAL WORKSPACE',
    unsafe_allow_html=True,
)

if st.sidebar.button("Lock session", use_container_width=True):
    st.session_state.auth = False
    st.rerun()

st.sidebar.caption("Build 1.0 | Research / portfolio prototype")

df = load_production()
tele = load_telemetry()
actions = load_capa()


# ============================================================
# COMMAND CENTRE
# ============================================================

if page == "Command Centre":

    hero(
        "Quality command centre",
        "One operational view across defect patterns, process stability, "
        "corrective actions and incoming machine telemetry.",
        "EXECUTIVE OVERVIEW",
    )

    if df.empty:

        st.info(
            "No production-quality dataset is loaded. "
            "Start with a clearly labelled demonstration dataset "
            "or import a permitted dataset in Data Studio."
        )

        if st.button("Load labelled synthetic demonstration data"):
            replace_production(make_demo_data())
            st.success("Synthetic demo data loaded.")
            st.rerun()

    else:

        units = int(df.units_produced.sum())
        defects = int(df.defects.sum())
        rate = defects / units * 100 if units else 0

        cols = st.columns(4)

        metrics = [
            ("UNITS PRODUCED", f"{units:,}", "Across loaded records"),
            ("RECORDED DEFECTS", f"{defects:,}", "Reported defect count"),
            ("WEIGHTED DEFECT RATE", f"{rate:.2f}%", "Defects / units produced"),
            ("PRODUCTION LINES", str(df.line_id.nunique()), "Distinct line identifiers"),
        ]

        for col, (label, value, sub) in zip(cols, metrics):
            with col:
                kpi(label, value, sub)

        trend = daily_quality(df)

        st.subheader("Quality trend")

        if not trend.empty:
            st.plotly_chart(
                chart_theme(
                    px.area(
                        trend,
                        x="event_date",
                        y="defect_rate_pct",
                        title="Daily weighted defect rate (%)",
                    )
                ),
                use_container_width=True,
            )

        a, b = st.columns(2)

        with a:
            st.subheader("Highest defect burden by line")
            st.dataframe(
                group_quality(df, "line_id"),
                use_container_width=True,
                hide_index=True,
            )

        with b:
            st.subheader("Defect composition")
            ds = defect_summary(df)

            if not ds.empty:
                st.plotly_chart(
                    chart_theme(
                        px.pie(
                            ds,
                            names="defect_type",
                            values="defects",
                            hole=0.58,
                        )
                    ),
                    use_container_width=True,
                )

        st.subheader("Workspace signals")

        c1, c2, c3 = st.columns(3)

        with c1:
            open_actions = (
                int((actions.status != "Closed").sum())
                if not actions.empty
                else 0
            )
            kpi("CAPA ACTIONS", len(actions), f"{open_actions} not closed")

        with c2:
            kpi("TELEMETRY RECORDS", len(tele), "Historical + external + simulated")

        with c3:
            kpi("DATA SOURCES", df.source_label.nunique(), "Production provenance labels")

        source_note(", ".join(sorted(df.source_label.dropna().unique())))


# ============================================================
# DEFECTDNA
# ============================================================

elif page == "DefectDNA":

    hero(
        "DefectDNA",
        "Discover where defects concentrate and generate prioritised "
        "investigation leads.",
        "MODULE 01 / DEFECT INTELLIGENCE",
    )

    # --------------------------------------------------------
    # PRODUCTION DEFECT INVESTIGATION
    # --------------------------------------------------------

    st.subheader("Production defect investigation")

    if df.empty:

        st.warning(
            "No production dataset is loaded. "
            "Import production data in Data Studio to use this analysis."
        )

    else:

        dims = [
            "line_id",
            "machine_id",
            "product",
            "shift",
            "defect_type",
            "material_lot",
        ]

        dim = st.selectbox("Investigation dimension", dims)

        result = group_quality(df, dim)

        st.dataframe(
            result,
            use_container_width=True,
            hide_index=True,
        )

        a, b = st.columns(2)

        with a:
            st.plotly_chart(
                chart_theme(
                    px.bar(
                        result.head(15),
                        x="defects",
                        y=dim,
                        orientation="h",
                        title=f"Defect burden by {dim}",
                    )
                ),
                use_container_width=True,
            )

        with b:
            p = pareto(df, "defect_type")

            if not p.empty:

                fig = go.Figure()

                fig.add_bar(
                    x=p.defect_type,
                    y=p.defects,
                    name="Defects",
                )

                fig.add_scatter(
                    x=p.defect_type,
                    y=p.cumulative_pct,
                    name="Cumulative %",
                    yaxis="y2",
                    mode="lines+markers",
                )

                fig.update_layout(
                    title="Defect Pareto",
                    yaxis_title="Defect count",
                    yaxis2=dict(
                        title="Cumulative %",
                        overlaying="y",
                        side="right",
                        range=[0, 105],
                    ),
                )

                st.plotly_chart(
                    chart_theme(fig),
                    use_container_width=True,
                )

        st.info(
            "Interpretation: these are associations and investigation "
            "priorities, not proof of root cause. Confirm with process "
            "knowledge and designed investigation."
        )

        with st.expander("Export stratified analysis"):
            st.download_button(
                "Download CSV",
                result.to_csv(index=False).encode("utf-8"),
                file_name="faultline_defectdna.csv",
                mime="text/csv",
            )

    # --------------------------------------------------------
    # EXTERNAL UCI CLASSIFICATION EVALUATION
    # --------------------------------------------------------

    st.divider()

    st.subheader("External defect classification evaluation")

    st.caption(
        "UCI Steel Plates Faults dataset | Historical classification "
        "benchmark | Stratified random holdout"
    )

    st.info(
        "This is a separate external benchmark. It does not train on "
        "or make predictions for the production records loaded above."
    )

    try:

        with st.spinner("Evaluating defect classification model..."):
            evaluation = get_defectdna_evaluation()

        model = evaluation["model"]
        baseline = evaluation["baseline"]

        st.caption(
            f"{evaluation['observations']:,} observations | "
            f"{evaluation['feature_count']} input features | "
            f"{evaluation['class_count']} defect classes | "
            f"{evaluation['train_observations']:,} training / "
            f"{evaluation['test_observations']:,} testing"
        )

        a, b, c, d = st.columns(4)

        with a:
            kpi("MODEL ACCURACY", f"{model['accuracy']:.1%}")

        with b:
            kpi(
                "BALANCED ACCURACY",
                f"{model['balanced_accuracy']:.1%}",
            )

        with c:
            kpi("MACRO F1", f"{model['macro_f1']:.3f}")

        with d:
            kpi("WEIGHTED F1", f"{model['weighted_f1']:.3f}")

        # Model comparison

        st.subheader("Model versus majority-class baseline")

        comparison = pd.DataFrame(
            [
                {
                    "Model": "Random Forest",
                    "Accuracy": model["accuracy"],
                    "Balanced accuracy": model["balanced_accuracy"],
                    "Macro F1": model["macro_f1"],
                },
                {
                    "Model": "Majority baseline",
                    "Accuracy": baseline["accuracy"],
                    "Balanced accuracy": baseline["balanced_accuracy"],
                    "Macro F1": baseline["macro_f1"],
                },
            ]
        )

        st.dataframe(
            comparison,
            use_container_width=True,
            hide_index=True,
        )

        # Per-class metrics

        st.subheader("Per-class performance")

        class_results = (
            pd.DataFrame.from_dict(
                evaluation["per_class"],
                orient="index",
            )
            .rename_axis("Defect class")
            .reset_index()
        )

        st.dataframe(
            class_results,
            use_container_width=True,
            hide_index=True,
        )

        st.plotly_chart(
            chart_theme(
                px.bar(
                    class_results,
                    x="Defect class",
                    y=["precision", "recall", "f1_score"],
                    barmode="group",
                    title="Classification metrics by defect class",
                )
            ),
            use_container_width=True,
        )

        # Confusion matrix

        st.subheader("Confusion matrix")

        confusion = pd.DataFrame(
            evaluation["confusion_matrix"],
            index=evaluation["class_labels"],
            columns=evaluation["class_labels"],
        )

        fig = px.imshow(
            confusion,
            text_auto=True,
            aspect="auto",
            labels={
                "x": "Predicted class",
                "y": "Actual class",
                "color": "Observations",
            },
            title="Random Forest classification results",
        )

        st.plotly_chart(
            chart_theme(fig),
            use_container_width=True,
        )

        # Feature importance

        st.subheader("Top contributing features")

        importance = pd.DataFrame(
            list(evaluation["feature_importance"].items())[:10],
            columns=["Feature", "Importance"],
        )

        st.plotly_chart(
            chart_theme(
                px.bar(
                    importance.sort_values("Importance"),
                    x="Importance",
                    y="Feature",
                    orientation="h",
                    title="Top 10 Random Forest feature importances",
                )
            ),
            use_container_width=True,
        )

        # Limitations

        with st.expander("Dataset and evaluation limitations"):

            for limitation in evaluation["limitations"]:
                st.write(f"- {limitation}")

            st.warning(
                "This evaluation does not establish performance on "
                "live factory data. Feature importance is not proof "
                "of causation."
            )

        # Report download

        st.download_button(
            "Download evaluation report (JSON)",
            json.dumps(evaluation, indent=4).encode("utf-8"),
            file_name="defectdna_uci_evaluation.json",
            mime="application/json",
        )

    except Exception as exc:

        st.error(
            "External classification evaluation unavailable: "
            f"{safe_text(exc, 300)}"
        )


# ============================================================
# DRIFTWATCH
# ============================================================

elif page == "DriftWatch":

    hero(
        "DriftWatch",
        "Monitor defect proportions using line-specific daily "
        "subgroups and statistical control limits.",
        "MODULE 02 / PROCESS MONITORING",
    )

    if df.empty:

        st.warning("Load production data first.")

    else:

        line = st.selectbox(
            "Production line",
            sorted(df.line_id.dropna().unique()),
        )

        chart, meta = p_chart(df, line)

        if meta["status"] != "ok":

            st.warning(
                "Not enough valid daily subgroups. "
                f"Need at least 8; found {meta.get('available', 0)}."
            )

        else:

            a, b, c = st.columns(3)

            with a:
                kpi(
                    "BASELINE DEFECT PROPORTION",
                    f"{meta['pbar'] * 100:.3f}%",
                    "Pooled line-specific baseline",
                )

            with b:
                kpi(
                    "3-SIGMA SIGNALS",
                    meta["signals"],
                    "Points beyond variable limits",
                )

            with c:
                kpi(
                    "DAILY SUBGROUPS",
                    meta["subgroups"],
                    "Days with non-zero production",
                )

            fig = go.Figure()

            for col, label in [
                ("p", "Observed"),
                ("ucl", "UCL"),
                ("center", "Centre"),
                ("lcl", "LCL"),
            ]:

                fig.add_scatter(
                    x=chart.event_date,
                    y=chart[col] * 100,
                    name=label,
                    mode=(
                        "lines+markers"
                        if col == "p"
                        else "lines"
                    ),
                    line=dict(
                        dash="solid" if col == "p" else "dash"
                    ),
                )

            fig.update_layout(
                title=f"{line} | p-chart",
                yaxis_title="Defect proportion (%)",
                xaxis_title="Date",
            )

            st.plotly_chart(
                chart_theme(fig),
                use_container_width=True,
            )

            runs = run_rule(chart)

            if meta["signals"] or runs:

                st.error(
                    f"Investigation required: {meta['signals']} "
                    f"3-sigma signal(s), {len(runs)} five-point "
                    "same-side run endpoint(s)."
                )

            else:

                st.success(
                    "No configured rule violations detected in the "
                    "displayed subgroups. This does not prove the "
                    "process is stable."
                )

            st.caption(
                "Method note: variable 3-sigma limits use daily "
                "subgroup sizes. Five consecutive points on one side "
                "of centre are flagged as a supplementary run rule. "
                "Validate rational subgrouping, overdispersion and "
                "Phase I baseline before operational use."
            )

        with st.expander("Individual-measurement chart (telemetry)"):

            t = load_telemetry(source=None)

            metric = st.selectbox(
                "Telemetry variable",
                [
                    "temperature_c",
                    "vibration_mm_s",
                    "current_a",
                    "rpm",
                ],
            )

            if not t.empty and t[metric].notna().sum() >= 5:

                im = imr_chart(t[metric])

                st.json(
                    {
                        k: v
                        for k, v in im.items()
                        if k != "values"
                    }
                )

                chartdf = t[t[metric].notna()]

                fig = px.line(
                    chartdf,
                    x="observed_at",
                    y=metric,
                    title=f"{metric} | individual readings",
                )

                st.plotly_chart(
                    chart_theme(fig),
                    use_container_width=True,
                )

            else:

                st.info(
                    "At least five numeric telemetry readings are "
                    "needed for an exploratory I-MR summary."
                )


# ============================================================
# CAPA360
# ============================================================

elif page == "CAPA360":

    hero(
        "CAPA360",
        "Track corrective actions and evaluate whether improvements "
        "persist beyond the intervention date.",
        "MODULE 03 / CORRECTIVE ACTION EFFECTIVENESS",
    )

    with st.expander(
        "Register a corrective / preventive action",
        expanded=actions.empty,
    ):

        with st.form("new_capa"):

            a, b = st.columns(2)

            name = a.text_input("Action title")
            line = b.text_input("Affected production line")

            c, d = st.columns(2)

            when = c.date_input(
                "Intervention date",
                value=date.today(),
            )

            owner = d.text_input("Owner")

            status = st.selectbox(
                "Status",
                ["Open", "In progress", "Closed"],
            )

            desc = st.text_area(
                "Problem, containment and action details"
            )

            submit = st.form_submit_button("Save CAPA")

        if submit:

            if not all([name.strip(), line.strip(), owner.strip()]):

                st.error(
                    "Action title, line and owner are required."
                )

            else:

                add_capa(
                    safe_text(name),
                    safe_text(line),
                    str(when),
                    safe_text(owner),
                    status,
                    safe_text(desc, 1000),
                )

                st.success("CAPA saved.")
                st.rerun()

    actions = load_capa()

    if actions.empty:

        st.info("No CAPA actions registered yet.")

    else:

        st.dataframe(
            actions,
            use_container_width=True,
            hide_index=True,
        )

        if not df.empty:

            chosen = st.selectbox(
                "Evaluate action",
                actions.id.tolist(),
                format_func=lambda i: (
                    f"#{i} | "
                    f"{actions.loc[actions.id == i, 'action_name'].iloc[0]}"
                ),
            )

            act = actions[actions.id == chosen].iloc[0]

            result = before_after(
                df,
                act.line_id,
                act.intervention_date,
            )

            a, b, c, d = st.columns(4)

            with a:
                kpi(
                    "BEFORE RATE",
                    (
                        f"{result['before_rate_pct']:.3f}%"
                        if result["before_rate_pct"] is not None
                        else "N/A"
                    ),
                    f"{result['before_batches']} batches",
                )

            with b:
                kpi(
                    "AFTER RATE",
                    (
                        f"{result['after_rate_pct']:.3f}%"
                        if result["after_rate_pct"] is not None
                        else "N/A"
                    ),
                    f"{result['after_batches']} batches",
                )

            with c:
                kpi(
                    "BEFORE UNITS",
                    f"{result['before_units']:,}",
                )

            with d:
                kpi(
                    "AFTER UNITS",
                    f"{result['after_units']:,}",
                )

            controls = [
                v
                for v in sorted(df.line_id.unique())
                if v != act.line_id
            ]

            if controls:

                control = st.selectbox(
                    "Optional comparison line for exploratory DiD",
                    controls,
                )

                st.json(
                    difference_in_differences(
                        df,
                        act.line_id,
                        control,
                        act.intervention_date,
                    )
                )

            st.warning(
                "Before/after and DiD are observational summaries. "
                "Regression to the mean, seasonality, mix changes, "
                "concurrent actions and parallel-trends assumptions "
                "must be assessed before causal claims."
            )


# ============================================================
# LIVE TELEMETRY
# ============================================================

elif page == "Live Telemetry":

    hero(
        "Live telemetry",
        "Connect a public ThingSpeak channel or inspect locally "
        "generated sensor readings. Every source is labelled and "
        "freshness-checked.",
        "EXTERNAL DATA / DEVICE INGESTION",
    )

    st.info(
        "A public API endpoint is not automatically a live factory "
        "feed. Faultline records source metadata and reports stale "
        "observations honestly."
    )

    tab1, tab2, tab3 = st.tabs(
        [
            "ThingSpeak public channel",
            "Local sensor simulator",
            "Telemetry explorer",
        ]
    )

    with tab1:

        st.markdown("**Read-only public channel ingestion**")

        with st.form("thingspeak"):

            channel = st.text_input("Public channel ID")

            key = st.text_input(
                "Read API key (only if required)",
                type="password",
            )

            n = st.slider(
                "Records to request",
                10,
                8000,
                100,
                10,
            )

            go = st.form_submit_button("Fetch channel now")

        if go:

            try:

                result = fetch_thingspeak(
                    channel,
                    n,
                    key or None,
                )

                st.success(
                    f"Received {result['received']} | "
                    f"inserted {result['inserted']} new records."
                )

                st.write(
                    "Latest source observation:",
                    result["latest_observation"],
                )

                st.write(
                    "Channel metadata:",
                    result["channel"],
                )

                st.caption(
                    "Field names are mapped only when labels contain "
                    "temperature, vibration, current/amp or RPM/speed. "
                    "Unmapped fields remain preserved in raw payload JSON."
                )

            except Exception as e:

                st.error(
                    f"Fetch failed: {safe_text(e, 240)}"
                )

        st.caption(
            "No API key is stored. If a channel requires a read key, "
            "enter it for this request only. Confirm the channel owner, "
            "licence and update frequency before relying on its values."
        )

    with tab2:

        st.markdown(
            "**Local simulation for testing the ingestion pipeline**"
        )

        st.code(
            "python -m faultline.sensor_simulator --interval 5",
            language="powershell",
        )

        st.warning(
            "This generates SIMULATED readings. It is not a physical "
            "sensor or factory feed. Do not report it as real-world "
            "production data."
        )

        if st.button("Generate one simulated reading now"):

            from faultline.sensor_simulator import emit

            st.json(emit())

    with tab3:

        t = load_telemetry()

        if t.empty:

            st.info(
                "No telemetry records yet. Fetch a channel or run "
                "the local simulator."
            )

        else:

            t["freshness"] = t.observed_at.apply(freshness_status)

            a, b, c = st.columns(3)

            with a:
                kpi("TELEMETRY RECORDS", len(t))

            with b:
                kpi("SOURCES", t.source.nunique())

            with c:
                kpi(
                    "LATEST OBSERVATION",
                    str(t.observed_at.max())[:19],
                )

            st.dataframe(
                t.drop(columns=["payload_json"]),
                use_container_width=True,
                hide_index=True,
            )

            for src, grp in t.groupby("source"):

                latest = grp.observed_at.max()

                st.write(
                    f"**{src}** | {freshness_status(latest)} "
                    f"| latest observation {latest}"
                )

            st.download_button(
                "Export telemetry CSV",
                t.to_csv(index=False).encode("utf-8"),
                file_name="faultline_telemetry.csv",
                mime="text/csv",
            )

        runs = load_ingestion_runs()

        if not runs.empty:

            st.subheader("Ingestion audit log")

            st.dataframe(
                runs,
                use_container_width=True,
                hide_index=True,
            )


# ============================================================
# DATA STUDIO
# ============================================================

elif page == "Data Studio":

    hero(
        "Data studio",
        "Import permitted manufacturing datasets, inspect quality "
        "and preserve data provenance.",
        "DATA ENGINEERING / GOVERNANCE",
    )

    st.markdown(
        "**Required columns:** "
        "`event_date,batch_id,product,line_id,machine_id,shift,"
        "units_produced,defects`. "
        "Optional: `material_lot,defect_type,source_label`."
    )

    upload = st.file_uploader(
        f"Upload CSV (max {MAX_UPLOAD_MB} MB)",
        type=["csv"],
    )

    if upload:

        try:

            preview = parse_csv(validate_upload(upload))

            st.success(
                f"{len(preview):,} rows passed schema and value validation."
            )

            st.dataframe(
                preview.head(30),
                use_container_width=True,
                hide_index=True,
            )

            mode = st.radio(
                "Import behaviour",
                [
                    "Replace current production dataset",
                    "Append to current dataset",
                ],
                horizontal=True,
            )

            if st.button("Import validated records"):

                if mode.startswith("Replace"):
                    replace_production(preview)
                else:
                    append_production(preview)

                st.success("Import completed.")
                st.rerun()

        except Exception as e:

            st.error(safe_text(e, 300))

    st.divider()

    a, b = st.columns(2)

    with a:

        if st.button("Load synthetic demonstration dataset"):

            replace_production(make_demo_data())

            st.success("Synthetic data loaded and labelled.")
            st.rerun()

    with b:

        if st.button("Clear production dataset"):

            from faultline.db import connect

            with connect() as con:
                con.execute("DELETE FROM production")

            st.success("Production dataset cleared.")
            st.rerun()

    current = load_production()

    if not current.empty:

        st.subheader("Current dataset profile")

        a, b, c, d = st.columns(4)

        with a:
            kpi("ROWS", f"{len(current):,}")

        with b:
            kpi(
                "DATE RANGE",
                f"{current.event_date.min()} to {current.event_date.max()}",
            )

        with c:
            kpi("LINES", current.line_id.nunique())

        with d:
            kpi("SOURCE LABELS", current.source_label.nunique())

        prov = (
            current.groupby("source_label")
            .agg(
                rows=("id", "count"),
                first_date=("event_date", "min"),
                last_date=("event_date", "max"),
            )
            .reset_index()
        )

        st.dataframe(
            prov,
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Export current production data",
            current.to_csv(index=False).encode("utf-8"),
            file_name="faultline_production_export.csv",
            mime="text/csv",
        )


# ============================================================
# EVALUATION & METHODS
# ============================================================

elif page == "Evaluation & Methods":

    hero(
        "Evaluation & methods",
        "Understand what the system measures, how it is evaluated "
        "and where evidence is still required.",
        "VALIDATION / TRANSPARENCY",
    )

    st.subheader("Scenario evaluation plan")

    scenarios = pd.DataFrame(
        [
            (
                "S01",
                "Stable baseline",
                "No designed process shift",
                "False alarm rate / rule behaviour",
            ),
            (
                "S02",
                "Sudden deterioration",
                "Step increase in defect probability",
                "Detection delay / sensitivity",
            ),
            (
                "S03",
                "Gradual drift",
                "Progressive deterioration",
                "Detection delay",
            ),
            (
                "S04",
                "Successful intervention",
                "Sustained post-CAPA reduction",
                "Effect estimate / persistence",
            ),
            (
                "S05",
                "Failed intervention",
                "No post-action improvement",
                "Correct rejection",
            ),
            (
                "S06",
                "Regression to mean",
                "Action triggered at temporary spike",
                "False success classification",
            ),
            (
                "S07",
                "Recurring defect",
                "Improvement followed by recurrence",
                "Recurrence detection",
            ),
            (
                "S08",
                "Shift-specific issue",
                "One shift has elevated defect rate",
                "Stratification recovery",
            ),
            (
                "S09",
                "Machine-specific issue",
                "One machine has elevated defect rate",
                "Machine-level localisation",
            ),
            (
                "S10",
                "Unequal subgroup sizes",
                "Daily production volumes vary",
                "Variable control-limit correctness",
            ),
        ],
        columns=[
            "ID",
            "Scenario",
            "Designed condition",
            "Evaluation target",
        ],
    )

    st.dataframe(
        scenarios,
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        "The scenario generator and ground-truth behaviours have "
        "automated tests. These controlled synthetic tests do not "
        "establish performance on actual factory data."
    )

    st.subheader("Data labels")

    st.markdown(
        """
        - **Observed / uploaded:** records supplied by the user or retrieved from an identified source.
        - **External public feed:** records retrieved from an external public endpoint; freshness and provenance must be checked.
        - **SIMULATED:** locally generated test telemetry.
        - **synthetic_demo:** generated production-quality demonstration records.
        - **UCI historical benchmark:** external historical steel-plate defect-classification dataset.
        """
    )

    st.subheader("Known methodological limitations")

    st.markdown(
        """
        - Control charts require appropriate rational subgroups and a stable Phase I baseline.
        - Defect associations do not prove root cause.
        - DiD is exploratory until parallel trends and confounding are assessed.
        - Public sensor feeds may be stale, synthetic, or unrelated to a production environment.
        - UCI classification results use a random holdout and do not establish live factory performance.
        - Feature importance does not establish causal relationships.
        - This prototype is not validated for safety-critical factory decisions.
        """
    )

    st.subheader("Exportable project facts")

    st.write(
        {
            "production_rows": len(df),
            "telemetry_rows": len(tele),
            "capa_actions": len(actions),
            "production_sources": (
                sorted(df.source_label.dropna().unique().tolist())
                if not df.empty
                else []
            ),
        }
    )
