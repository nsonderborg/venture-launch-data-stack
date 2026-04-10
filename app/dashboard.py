"""Venture Launch Data Stack — Streamlit Dashboard.

Four-view GTM dashboard with venture-level filtering:
  1. Portfolio Overview — KPI cards
  2. Pipeline Funnel   — Plotly funnel chart
  3. Lead Scoring      — Top leads with activity drill-down
  4. Attribution       — Leads and conversions by source channel

Usage:
    streamlit run app/dashboard.py
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import psycopg2
import psycopg2.extras
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

pio.templates.default = "plotly_white"

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

@st.cache_resource
def get_connection():
    """Persistent database connection."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "venture_stack"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )


@st.cache_data(ttl=300)
def run_query(query: str, params: tuple | None = None) -> pd.DataFrame:
    """Execute a query and return results as a DataFrame."""
    conn = get_connection()
    return pd.read_sql_query(query, conn, params=params)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Venture Launch Dashboard", layout="wide")
st.title("Venture Launch Data Stack")

ventures = run_query("SELECT id, name FROM ventures ORDER BY name")
venture_options = {"All Ventures": None}
venture_options.update(dict(zip(ventures["name"], ventures["id"])))

selected_venture = st.sidebar.selectbox("Venture", list(venture_options.keys()))
venture_id = venture_options[selected_venture]

# Build a WHERE clause fragment for venture filtering
venture_filter = "AND l.venture_id = %s" if venture_id else ""
venture_params = (venture_id,) if venture_id else ()


# ---------------------------------------------------------------------------
# Tab 1: Portfolio Overview
# ---------------------------------------------------------------------------

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
    "Portfolio Overview", "Pipeline Funnel", "Lead Scoring", "Attribution", "Cohort Analysis",
    "Bifrost Financials", "Bifrost GTM", "Bifrost Product",
])

with tab1:
    st.header("Portfolio Overview")

    where = "WHERE l.venture_id = %s" if venture_id else "WHERE TRUE"
    params = (venture_id,) if venture_id else ()

    kpis = run_query(f"""
        SELECT
            COUNT(DISTINCT l.id)                                AS total_leads,
            COUNT(DISTINCT l.id) FILTER (WHERE l.status = 'won') AS won_leads,
            COALESCE(SUM(d.value) FILTER (
                WHERE d.stage NOT IN ('closed_won', 'closed_lost')
            ), 0)                                               AS pipeline_value,
            COALESCE(SUM(d.value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                                AS closed_revenue,
            ROUND(AVG(d.value) FILTER (WHERE d.stage = 'closed_won'), 2)
                                                                AS avg_deal_size
        FROM leads l
        LEFT JOIN deals d ON d.lead_id = l.id
        {where}
    """, params)

    row = kpis.iloc[0]
    total_leads = int(row["total_leads"])
    won_leads = int(row["won_leads"])
    win_rate = round(100 * won_leads / total_leads, 1) if total_leads else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Leads", f"{total_leads:,}")
    c2.metric("Pipeline Value", f"${row['pipeline_value']:,.0f}")
    c3.metric("Win Rate", f"{win_rate}%")
    c4.metric("Avg Deal Size", f"${row['avg_deal_size']:,.0f}" if row["avg_deal_size"] else "N/A")

    # Revenue by venture breakdown
    if not venture_id:
        rev = run_query("""
            SELECT
                v.name AS venture,
                COALESCE(SUM(d.value) FILTER (WHERE d.stage = 'closed_won'), 0) AS revenue
            FROM ventures v
            LEFT JOIN deals d ON d.venture_id = v.id
            GROUP BY v.id, v.name
            ORDER BY revenue DESC
        """)
        fig = go.Figure(go.Bar(x=rev["venture"], y=rev["revenue"], marker_color="#636EFA"))
        fig.update_layout(title="Closed Revenue by Venture", yaxis_title="Revenue ($)")
        st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------------------
# Tab 2: Pipeline Funnel
# ---------------------------------------------------------------------------

with tab2:
    st.header("Pipeline Funnel")

    funnel_data = run_query(f"""
        SELECT
            'Total Leads' AS stage, COUNT(*) AS count FROM leads l {("WHERE l.venture_id = %s" if venture_id else "WHERE TRUE")}
        UNION ALL
        SELECT
            'Contacted', COUNT(*) FROM leads l WHERE status IN ('contacted','qualified','won','lost') {venture_filter}
        UNION ALL
        SELECT
            'Qualified', COUNT(*) FROM leads l WHERE status IN ('qualified','won') {venture_filter}
        UNION ALL
        SELECT
            'Won', COUNT(*) FROM leads l WHERE status = 'won' {venture_filter}
    """, venture_params * 4 if venture_id else None)

    fig = go.Figure(go.Funnel(
        y=funnel_data["stage"],
        x=funnel_data["count"],
        textinfo="value+percent initial",
        marker_color=["#636EFA", "#EF553B", "#00CC96", "#AB63FA"],
    ))
    fig.update_layout(title="Lead → Won Funnel")
    st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------------------
# Tab 3: Lead Scoring
# ---------------------------------------------------------------------------

with tab3:
    st.header("Top Scored Leads")

    where_score = "WHERE ls.venture_id = %s" if venture_id else "WHERE TRUE"
    params_score = (venture_id,) if venture_id else ()

    top_leads = run_query(f"""
        SELECT
            ls.score,
            ls.ai_score,
            ls.ai_reason,
            c.first_name || ' ' || c.last_name AS contact_name,
            c.email,
            co.name AS company,
            l.status,
            ls.factors,
            l.id AS lead_id
        FROM lead_scores ls
        JOIN leads l      ON ls.lead_id = l.id
        JOIN contacts c   ON l.contact_id = c.id
        LEFT JOIN companies co ON c.company_id = co.id
        {where_score}
        ORDER BY ls.score DESC
        LIMIT 20
    """, params_score)

    if top_leads.empty:
        st.info("No scored leads found. Run the scoring refresh first.")
    else:
        # Show AI scoring status
        has_ai = top_leads["ai_score"].notna().any()

        display_cols = ["score", "contact_name", "company", "email", "status"]
        if has_ai:
            # Compute divergence flag: |rule - ai| > 30
            top_leads["divergence"] = (
                (top_leads["score"] - top_leads["ai_score"]).abs()
            )
            top_leads["flag"] = top_leads["divergence"].apply(
                lambda d: "Review" if pd.notna(d) and d > 30 else ""
            )
            display_cols.insert(1, "ai_score")
            display_cols.append("flag")
            st.caption(
                "Score = rule-based | AI Score = LLM strategic fit (via Ollama) | "
                "Flag = scores diverge by >30 pts, needs human review"
            )

        st.dataframe(
            top_leads[display_cols],
            use_container_width=True,
            hide_index=True,
        )

        # Lead detail drill-down
        st.subheader("Lead Detail")
        lead_names = dict(zip(top_leads["contact_name"], top_leads["lead_id"]))
        selected_lead = st.selectbox("Select a lead", list(lead_names.keys()))

        if selected_lead:
            lead_id_sel = int(lead_names[selected_lead])
            lead_row = top_leads[top_leads["lead_id"] == lead_id_sel].iloc[0]

            # AI Insight card
            if pd.notna(lead_row.get("ai_score")):
                st.markdown(
                    f"**AI Strategic Fit:** {int(lead_row['ai_score'])}/100 — "
                    f"_{lead_row['ai_reason']}_"
                )

            # Activity history
            st.subheader("Activity History")
            activities = run_query("""
                SELECT type, notes, created_at
                FROM activities
                WHERE lead_id = %s
                ORDER BY created_at DESC
            """, (lead_id_sel,))

            if activities.empty:
                st.write("No activities recorded.")
            else:
                st.dataframe(activities, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Tab 4: Attribution
# ---------------------------------------------------------------------------

with tab4:
    st.header("Attribution by Source")

    where_attr = "WHERE l.venture_id = %s" if venture_id else "WHERE TRUE"
    params_attr = (venture_id,) if venture_id else ()

    attr = run_query(f"""
        SELECT
            l.source,
            COUNT(*)                                                AS total_leads,
            COUNT(*) FILTER (WHERE l.status IN ('qualified', 'won')) AS converted
        FROM leads l
        {where_attr}
        GROUP BY l.source
        ORDER BY total_leads DESC
    """, params_attr)

    if attr.empty:
        st.info("No lead data found.")
    else:
        attr["conversion_rate"] = (100 * attr["converted"] / attr["total_leads"]).round(1)

        fig = go.Figure()
        fig.add_trace(go.Bar(
            name="Total Leads",
            x=attr["source"],
            y=attr["total_leads"],
            marker_color="#636EFA",
        ))
        fig.add_trace(go.Bar(
            name="Converted",
            x=attr["source"],
            y=attr["converted"],
            marker_color="#00CC96",
        ))
        fig.update_layout(
            barmode="group",
            title="Leads vs. Conversions by Source",
            yaxis_title="Count",
        )
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(attr, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Tab 5: Cohort Analysis
# ---------------------------------------------------------------------------

with tab5:
    st.header("Cohort Analysis")
    st.caption("Win rate by lead creation month — is the GTM machine improving?")

    where_cohort = "WHERE l.venture_id = %s" if venture_id else "WHERE TRUE"
    params_cohort = (venture_id,) if venture_id else ()

    cohort = run_query(f"""
        WITH cohorts AS (
            SELECT
                v.name                                              AS venture,
                DATE_TRUNC('month', l.created_at)::DATE             AS cohort_month,
                COUNT(*)                                            AS total_leads,
                COUNT(*) FILTER (WHERE l.status IN ('qualified', 'won'))
                                                                    AS qualified,
                COUNT(*) FILTER (WHERE l.status = 'won')            AS won,
                COALESCE(SUM(d.value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                                    AS revenue
            FROM
                leads l
                JOIN ventures v ON l.venture_id = v.id
                LEFT JOIN deals d ON d.lead_id = l.id
            {where_cohort}
            GROUP BY
                v.id, v.name, DATE_TRUNC('month', l.created_at)
        )
        SELECT
            venture,
            cohort_month,
            total_leads,
            qualified,
            won,
            ROUND(100.0 * won / NULLIF(total_leads, 0), 1) AS win_rate_pct,
            revenue
        FROM cohorts
        ORDER BY venture, cohort_month
    """, params_cohort)

    if cohort.empty:
        st.info("No cohort data available.")
    else:
        # Win rate trend line per venture
        fig = go.Figure()
        for venture_name in cohort["venture"].unique():
            vc = cohort[cohort["venture"] == venture_name]
            fig.add_trace(go.Scatter(
                x=vc["cohort_month"],
                y=vc["win_rate_pct"],
                mode="lines+markers",
                name=venture_name,
            ))
        fig.update_layout(
            title="Win Rate by Monthly Cohort",
            xaxis_title="Cohort Month",
            yaxis_title="Win Rate (%)",
            yaxis_range=[0, max(cohort["win_rate_pct"].max() * 1.2, 10)],
        )
        st.plotly_chart(fig, use_container_width=True)

        # Revenue per cohort bar chart
        fig2 = go.Figure()
        for venture_name in cohort["venture"].unique():
            vc = cohort[cohort["venture"] == venture_name]
            fig2.add_trace(go.Bar(
                x=vc["cohort_month"],
                y=vc["revenue"],
                name=venture_name,
            ))
        fig2.update_layout(
            title="Revenue by Monthly Cohort",
            xaxis_title="Cohort Month",
            yaxis_title="Revenue ($)",
            barmode="group",
        )
        st.plotly_chart(fig2, use_container_width=True)

        # Data table
        st.dataframe(cohort, use_container_width=True, hide_index=True)


# =========================================================================
# Bifrost Studios Tabs — Portfolio Financial + GTM + Product Metrics
# =========================================================================

# Bifrost venture selector (sidebar)
bf_ventures = run_query("SELECT venture_id, name FROM bf_ventures ORDER BY name")
if not bf_ventures.empty:
    bf_options = {"All Bifrost Ventures": None}
    bf_options.update(dict(zip(bf_ventures["name"], bf_ventures["venture_id"])))
    selected_bf = st.sidebar.selectbox("Bifrost Venture", list(bf_options.keys()))
    bf_vid = bf_options[selected_bf]
    bf_filter = "AND f.venture_id = %s" if bf_vid else ""
    bf_params = (bf_vid,) if bf_vid else ()


# ---------------------------------------------------------------------------
# Tab 6: Bifrost Financials
# ---------------------------------------------------------------------------

with tab6:
    st.header("Bifrost — Financial Overview")

    if bf_ventures.empty:
        st.info("No Bifrost data loaded. Run: python -m etl.bifrost_loader")
    else:
        bf_where = "WHERE f.venture_id = %s" if bf_vid else "WHERE TRUE"
        bf_p = (bf_vid,) if bf_vid else ()

        # KPI cards — latest month
        latest = run_query(f"""
            SELECT
                SUM(f.mrr_eur) AS total_mrr,
                SUM(f.arr_eur) AS total_arr,
                ROUND(AVG(f.gross_margin_pct), 1) AS avg_gm,
                SUM(f.net_burn_eur) AS total_net_burn,
                SUM(f.cash_balance_eur) AS total_cash
            FROM bf_finance f
            WHERE f.date_id = (SELECT MAX(date_id) FROM bf_finance)
            {bf_filter}
        """, bf_params)

        if not latest.empty:
            r = latest.iloc[0]
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Total MRR", f"\u20ac{r['total_mrr']:,.0f}")
            c2.metric("Total ARR", f"\u20ac{r['total_arr']:,.0f}")
            c3.metric("Avg Gross Margin", f"{r['avg_gm']}%")
            c4.metric("Net Burn", f"\u20ac{r['total_net_burn']:,.0f}")
            c5.metric("Cash Balance", f"\u20ac{r['total_cash']:,.0f}")

        # MRR trend
        mrr = run_query(f"""
            SELECT d.month_name, v.name AS venture, f.mrr_eur, f.arr_eur,
                   f.net_burn_eur, f.cash_balance_eur, f.gross_margin_pct,
                   f.churn_rate_pct, f.vs_target_pct
            FROM bf_finance f
            JOIN bf_dates d ON f.date_id = d.date_id
            JOIN bf_ventures v ON f.venture_id = v.venture_id
            {bf_where}
            ORDER BY f.date_id
        """, bf_p)

        if not mrr.empty:
            fig = go.Figure()
            for vname in mrr["venture"].unique():
                vm = mrr[mrr["venture"] == vname]
                fig.add_trace(go.Scatter(
                    x=vm["month_name"], y=vm["mrr_eur"],
                    mode="lines+markers", name=vname,
                ))
            fig.update_layout(title="MRR Trend by Venture", yaxis_title="MRR (\u20ac)")
            st.plotly_chart(fig, use_container_width=True)

            # Burn vs Cash
            if bf_vid:
                fig2 = go.Figure()
                fig2.add_trace(go.Bar(
                    x=mrr["month_name"], y=mrr["net_burn_eur"],
                    name="Net Burn", marker_color="#EF553B",
                ))
                fig2.add_trace(go.Scatter(
                    x=mrr["month_name"], y=mrr["cash_balance_eur"],
                    name="Cash Balance", mode="lines+markers", marker_color="#636EFA",
                    yaxis="y2",
                ))
                fig2.update_layout(
                    title="Burn Rate vs Cash Runway",
                    yaxis_title="Net Burn (\u20ac)",
                    yaxis2=dict(title="Cash (\u20ac)", overlaying="y", side="right"),
                    barmode="relative",
                )
                st.plotly_chart(fig2, use_container_width=True)

            # MRR vs Target
            if bf_vid:
                target = run_query(f"""
                    SELECT d.month_name, f.mrr_eur, f.target_mrr_eur, f.vs_target_pct
                    FROM bf_finance f
                    JOIN bf_dates d ON f.date_id = d.date_id
                    WHERE f.venture_id = %s
                    ORDER BY f.date_id
                """, (bf_vid,))
                if not target.empty:
                    fig3 = go.Figure()
                    fig3.add_trace(go.Scatter(
                        x=target["month_name"], y=target["mrr_eur"],
                        name="Actual MRR", mode="lines+markers",
                    ))
                    fig3.add_trace(go.Scatter(
                        x=target["month_name"], y=target["target_mrr_eur"],
                        name="Target MRR", mode="lines", line=dict(dash="dash"),
                    ))
                    fig3.update_layout(title="MRR vs Target", yaxis_title="MRR (\u20ac)")
                    st.plotly_chart(fig3, use_container_width=True)


# ---------------------------------------------------------------------------
# Tab 7: Bifrost GTM
# ---------------------------------------------------------------------------

with tab7:
    st.header("Bifrost — GTM Performance")

    if bf_ventures.empty:
        st.info("No Bifrost data loaded.")
    else:
        bf_where_gtm = "WHERE g.venture_id = %s" if bf_vid else "WHERE TRUE"
        bf_p_gtm = (bf_vid,) if bf_vid else ()

        # KPIs — latest month
        gtm_kpi = run_query(f"""
            SELECT
                SUM(g.leads_generated) AS total_leads,
                SUM(g.mqls) AS total_mqls,
                SUM(g.sqls) AS total_sqls,
                SUM(g.deals_won) AS total_won,
                ROUND(AVG(g.ltv_cac_ratio), 1) AS avg_ltv_cac
            FROM bf_gtm g
            WHERE g.date_id = (SELECT MAX(date_id) FROM bf_gtm)
            {bf_filter.replace('f.', 'g.')}
        """, bf_params)

        if not gtm_kpi.empty:
            r = gtm_kpi.iloc[0]
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Leads (latest)", f"{int(r['total_leads']):,}")
            c2.metric("MQLs", f"{int(r['total_mqls']):,}")
            c3.metric("SQLs", f"{int(r['total_sqls']):,}")
            c4.metric("Deals Won", f"{int(r['total_won']):,}")
            c5.metric("Avg LTV/CAC", f"{r['avg_ltv_cac']}x")

        # Channel performance
        channel_perf = run_query(f"""
            SELECT
                ch.channel_name,
                SUM(g.spend_eur) AS total_spend,
                SUM(g.leads_generated) AS total_leads,
                SUM(g.mqls) AS total_mqls,
                SUM(g.deals_won) AS total_won,
                ROUND(AVG(g.cac_eur), 0) AS avg_cac,
                ROUND(AVG(g.ltv_eur), 0) AS avg_ltv,
                ROUND(AVG(g.ltv_cac_ratio), 1) AS avg_ltv_cac
            FROM bf_gtm g
            JOIN bf_channels ch ON g.channel_id = ch.channel_id
            {bf_where_gtm}
            GROUP BY ch.channel_name
            ORDER BY total_leads DESC
        """, bf_p_gtm)

        if not channel_perf.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                name="Leads", x=channel_perf["channel_name"],
                y=channel_perf["total_leads"], marker_color="#636EFA",
            ))
            fig.add_trace(go.Bar(
                name="MQLs", x=channel_perf["channel_name"],
                y=channel_perf["total_mqls"], marker_color="#00CC96",
            ))
            fig.add_trace(go.Bar(
                name="Deals Won", x=channel_perf["channel_name"],
                y=channel_perf["total_won"], marker_color="#AB63FA",
            ))
            fig.update_layout(
                title="Channel Performance — Leads → MQLs → Deals Won",
                barmode="group", yaxis_title="Count",
            )
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(channel_perf, use_container_width=True, hide_index=True)

        # Funnel over time
        funnel_time = run_query(f"""
            SELECT
                d.month_name,
                SUM(g.leads_generated) AS leads,
                SUM(g.mqls) AS mqls,
                SUM(g.sqls) AS sqls,
                SUM(g.deals_won) AS won
            FROM bf_gtm g
            JOIN bf_dates d ON g.date_id = d.date_id
            {bf_where_gtm}
            GROUP BY d.date_id, d.month_name
            ORDER BY d.date_id
        """, bf_p_gtm)

        if not funnel_time.empty:
            fig2 = go.Figure()
            for col, color in [("leads", "#636EFA"), ("mqls", "#EF553B"),
                               ("sqls", "#00CC96"), ("won", "#AB63FA")]:
                fig2.add_trace(go.Scatter(
                    x=funnel_time["month_name"], y=funnel_time[col],
                    mode="lines+markers", name=col.upper(),
                    marker_color=color,
                ))
            fig2.update_layout(
                title="GTM Funnel Over Time",
                yaxis_title="Count",
            )
            st.plotly_chart(fig2, use_container_width=True)


# ---------------------------------------------------------------------------
# Tab 8: Bifrost Product
# ---------------------------------------------------------------------------

with tab8:
    st.header("Bifrost — Product Health")

    if bf_ventures.empty:
        st.info("No Bifrost data loaded.")
    else:
        bf_where_prod = "WHERE p.venture_id = %s" if bf_vid else "WHERE TRUE"
        bf_p_prod = (bf_vid,) if bf_vid else ()

        # KPIs — latest month
        prod_kpi = run_query(f"""
            SELECT
                SUM(p.mau) AS total_mau,
                SUM(p.dau) AS total_dau,
                ROUND(AVG(p.activation_rate_pct), 1) AS avg_activation,
                ROUND(AVG(p.nps_score), 0) AS avg_nps,
                ROUND(AVG(p.retention_rate_pct), 1) AS avg_retention
            FROM bf_product p
            WHERE p.date_id = (SELECT MAX(date_id) FROM bf_product)
            {bf_filter.replace('f.', 'p.')}
        """, bf_params)

        if not prod_kpi.empty:
            r = prod_kpi.iloc[0]
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("MAU", f"{int(r['total_mau']):,}")
            c2.metric("DAU", f"{int(r['total_dau']):,}")
            c3.metric("Activation Rate", f"{r['avg_activation']}%")
            c4.metric("NPS Score", f"{int(r['avg_nps'])}")
            c5.metric("Retention", f"{r['avg_retention']}%")

        # MAU/DAU trend
        engagement = run_query(f"""
            SELECT d.month_name, v.name AS venture,
                   p.mau, p.dau, p.activation_rate_pct,
                   p.nps_score, p.retention_rate_pct
            FROM bf_product p
            JOIN bf_dates d ON p.date_id = d.date_id
            JOIN bf_ventures v ON p.venture_id = v.venture_id
            {bf_where_prod}
            ORDER BY p.date_id
        """, bf_p_prod)

        if not engagement.empty:
            fig = go.Figure()
            for vname in engagement["venture"].unique():
                ve = engagement[engagement["venture"] == vname]
                fig.add_trace(go.Scatter(
                    x=ve["month_name"], y=ve["mau"],
                    mode="lines+markers", name=vname,
                ))
            fig.update_layout(title="MAU Trend by Venture", yaxis_title="Monthly Active Users")
            st.plotly_chart(fig, use_container_width=True)

            # NPS trend
            fig2 = go.Figure()
            for vname in engagement["venture"].unique():
                ve = engagement[engagement["venture"] == vname]
                fig2.add_trace(go.Scatter(
                    x=ve["month_name"], y=ve["nps_score"],
                    mode="lines+markers", name=vname,
                ))
            fig2.update_layout(
                title="NPS Score Trend",
                yaxis_title="NPS",
                yaxis_range=[0, 100],
            )
            st.plotly_chart(fig2, use_container_width=True)

            # Activation + Retention
            if bf_vid:
                fig3 = go.Figure()
                fig3.add_trace(go.Scatter(
                    x=engagement["month_name"], y=engagement["activation_rate_pct"],
                    name="Activation %", mode="lines+markers",
                ))
                fig3.add_trace(go.Scatter(
                    x=engagement["month_name"], y=engagement["retention_rate_pct"],
                    name="Retention %", mode="lines+markers",
                ))
                fig3.update_layout(
                    title="Activation & Retention Rates",
                    yaxis_title="%",
                    yaxis_range=[0, 100],
                )
                st.plotly_chart(fig3, use_container_width=True)
