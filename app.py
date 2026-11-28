"""Global Electronics Retail - Executive BI Dashboard (BIDM Assignment 3)

Run locally:  streamlit run app.py
"""
from datetime import timedelta
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import metrics as m

st.set_page_config(page_title="Global Electronics Dashboard", page_icon="📊", layout="wide")

DATA_DIR = Path(__file__).parent / "data"  # relative path = works on Streamlit Cloud (Linux)


@st.cache_data  # load + clean + merge once; filter clicks stay fast
def load_data():
    return m.load_all(DATA_DIR)


df = load_data()

# ------------------------------------------------------------------ Sidebar filters (OLAP slice / dice)
st.sidebar.header("Dashboard Filters")

min_d, max_d = df["Order Date"].min().date(), df["Order Date"].max().date()
default_start = max(min_d, max_d - timedelta(days=364))  # default view = last 12 months of data
date_range = st.sidebar.date_input(
    "Order date range", value=(default_start, max_d), min_value=min_d, max_value=max_d
)
if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.info("Pick an end date to complete the date range.")
    st.stop()
start, end = date_range

all_countries = sorted(df["Store Country"].dropna().unique())
all_categories = sorted(df["Category"].dropna().unique())
all_brands = sorted(df["Brand"].dropna().unique())

countries = st.sidebar.multiselect("Store country (Online = web store)", all_countries, default=all_countries)
categories = st.sidebar.multiselect("Category", all_categories, default=all_categories)
brands = st.sidebar.multiselect("Brand", all_brands, default=all_brands)

filtered = m.apply_filters(df, start, end, countries, categories, brands)

# Guard against empty filters: users never see a traceback
if filtered.empty:
    st.warning("No sales match the current filters. Widen the date range or select more options.")
    st.stop()

prev = m.previous_period(df, start, end, countries, categories, brands)

# ------------------------------------------------------------------ Header
st.title("📊 Global Electronics Retail Dashboard")
st.caption(
    f"{start:%d %b %Y} → {end:%d %b %Y}  |  {len(filtered):,} order lines  |  "
    "Deltas compare with the previous period of equal length."
)

# ------------------------------------------------------------------ KPI cards with context
cur_k = m.kpis(filtered)
prev_k = m.kpis(prev) if not prev.empty else None


def delta_pct(key):
    if prev_k is None:
        return None
    d = m.pct_delta(cur_k[key], prev_k[key])
    return None if d is None else f"{d:+.1f}% vs prev period"


c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Revenue", f"${cur_k['revenue']/1e6:.2f}M", delta_pct("revenue"))
c2.metric("Net Profit", f"${cur_k['profit']/1e6:.2f}M", delta_pct("profit"))
margin_delta = None if prev_k is None else f"{cur_k['margin'] - prev_k['margin']:+.1f} pts"
c3.metric("Profit Margin", f"{cur_k['margin']:.1f}%", margin_delta)
c4.metric("Total Orders", f"{cur_k['orders']:,}", delta_pct("orders"))
c5.metric("Avg Order Value", f"${cur_k['aov']:,.0f}", delta_pct("aov"))

# ------------------------------------------------------------------ Automated insights
st.subheader("💡 Automated Insights")
for level, text in m.insights(filtered, prev):
    {"warning": st.warning, "success": st.success, "info": st.info}[level](text)

# ------------------------------------------------------------------ Interactive Plotly visuals
tab_trend, tab_compare, tab_price, tab_drill = st.tabs(
    ["📈 Trend", "📊 Comparison", "🎯 Price vs Quantity", "🔎 Drill-down"]
)

with tab_trend:
    mon = m.monthly(filtered)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=mon["Year-Month"], y=mon["Revenue"], name="Revenue (USD)", marker_color="#3B82F6"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=mon["Year-Month"], y=mon["Orders"], name="Orders", mode="lines+markers",
                   line=dict(color="#10B981", width=3)),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Revenue (USD)", secondary_y=False)
    fig.update_yaxes(title_text="Orders", secondary_y=True)
    fig.update_layout(title="Monthly Revenue and Orders", hovermode="x unified",
                      template="plotly_dark", legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, use_container_width=True)

with tab_compare:
    left, right = st.columns(2)

    brand_df = m.summary(filtered, "Brand").sort_values("Revenue")
    fig_brand = px.bar(
        brand_df, x="Revenue", y="Brand", orientation="h", color="Margin %",
        color_continuous_scale="Tealgrn", text_auto=".3s", template="plotly_dark",
        title="Revenue by Brand (color = Margin %)",
    )
    left.plotly_chart(fig_brand, use_container_width=True)

    cat_df = m.summary(filtered, "Category").sort_values("Revenue")
    fig_cat = px.bar(
        cat_df, x="Revenue", y="Category", orientation="h", color="Margin %",
        color_continuous_scale="Tealgrn", text_auto=".3s", template="plotly_dark",
        title="Revenue by Category (color = Margin %)",
    )
    right.plotly_chart(fig_cat, use_container_width=True)

    with st.expander("🔄 Pivot table (rotate the axes)"):
        p1, p2 = st.columns(2)
        pv_rows = p1.selectbox("Rows", ["Category", "Brand", "Store Country", "Channel"], index=0)
        pv_cols = p2.selectbox("Columns", ["Store Country", "Channel", "Category", "Brand"], index=0)
        if pv_rows == pv_cols:
            st.warning("Choose two different dimensions to pivot.")
        else:
            st.dataframe((m.pivot_view(filtered, pv_rows, pv_cols) / 1e6).round(2), use_container_width=True)
            st.caption("Revenue in USD millions - same numbers, rotated axes.")

with tab_price:
    prod_df = m.product_scatter(filtered)
    fig_sc = px.scatter(
        prod_df, x="Unit Price USD", y="Quantity", size="Revenue", color="Category",
        hover_name="Product Name", log_x=True, size_max=28, opacity=0.65,
        template="plotly_dark", title="Product Price vs Units Sold (bubble size = Revenue)",
    )
    st.plotly_chart(fig_sc, use_container_width=True)
    st.caption("Price axis is logarithmic because prices range from about $1 to $3,200.")

with tab_drill:
    fig_sun = px.sunburst(
        filtered, path=["Store Country", "Category", "Brand"], values="Revenue",
        maxdepth=2, template="plotly_dark",
        title="Click a slice to drill down: Country → Category → Brand",
    )
    st.plotly_chart(fig_sun, use_container_width=True)

# ------------------------------------------------------------------ Executive scorecard
st.subheader("🏆 Country Scorecard")
score = m.country_scorecard(filtered)
st.dataframe(
    score,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Revenue": st.column_config.ProgressColumn(
            "Revenue (USD M)", format="$%.1fM", min_value=0, max_value=float(score["Revenue"].max())
        ),
        "Margin %": st.column_config.NumberColumn("Margin %", format="%.1f%%"),
        "Orders": st.column_config.NumberColumn("Orders", format="%d"),
        "Avg Order (USD)": st.column_config.NumberColumn("Avg Order", format="$%.0f"),
        "Trend": st.column_config.LineChartColumn("6-Mo Trend (USD M)"),
    },
)

# ------------------------------------------------------------------ Export
export_cols = [
    "Order Number", "Order Date", "Store Country", "Channel", "Customer Country",
    "Category", "Brand", "Product Name", "Quantity", "Unit Price USD", "Revenue", "Profit",
]
st.download_button(
    "⬇️ Download filtered data (CSV)",
    data=filtered[export_cols].to_csv(index=False).encode("utf-8"),
    file_name="global_electronics_filtered.csv",
    mime="text/csv",
)
