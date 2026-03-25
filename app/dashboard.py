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

tab1, tab2, tab3, tab4 = st.tabs([
    "Portfolio Overview", "Pipeline Funnel", "Lead Scoring", "Attribution",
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
        st.dataframe(
            top_leads[["score", "contact_name", "company", "email", "status"]],
            use_container_width=True,
            hide_index=True,
        )

        # Activity drill-down
        st.subheader("Activity History")
        lead_names = dict(zip(top_leads["contact_name"], top_leads["lead_id"]))
        selected_lead = st.selectbox("Select a lead", list(lead_names.keys()))

        if selected_lead:
            lead_id_sel = int(lead_names[selected_lead])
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
