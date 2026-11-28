"""BI logic for the Global Electronics dashboard (pandas only - no Streamlit/Plotly).

Keeping the calculations here makes them easy to test, and keeps app.py focused on layout.

OLAP mapping:
  Slice / Dice  -> apply_filters()
  Roll-up       -> monthly(), summary()
  Drill-down    -> sunburst in app.py + country_scorecard()
  Pivot         -> pivot_view()
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

BRAND_MARGIN_GAP = 2.0   # flag a brand if its margin is this many pts below average
DECLINE_ALERT = -10.0    # flag revenue drops worse than -10% vs previous period


# ---------------------------------------------------------------- Load + clean + merge
def load_all(data_dir) -> pd.DataFrame:
    """Read the 4 CSVs, clean prices, merge into one analysis table."""
    data_dir = Path(data_dir)
    customers = pd.read_csv(data_dir / "customers.csv", encoding="cp1252")
    products = pd.read_csv(data_dir / "products.csv")
    stores = pd.read_csv(data_dir / "stores.csv")
    sales = pd.read_csv(data_dir / "sales.csv")

    # Prices arrive as text like "$1,199.00" -> convert to numbers
    for col in ["Unit Cost USD", "Unit Price USD"]:
        products[col] = pd.to_numeric(
            products[col].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce"
        )

    # Rename the overlapping Country/State columns so merge doesn't create _x / _y
    customers = customers[["CustomerKey", "Gender", "Country", "Continent"]].rename(
        columns={"Country": "Customer Country"}
    )
    stores = stores[["StoreKey", "Country", "State", "Square Meters"]].rename(
        columns={"Country": "Store Country", "State": "Store State"}
    )
    products = products[
        ["ProductKey", "Product Name", "Brand", "Unit Cost USD", "Unit Price USD", "Subcategory", "Category"]
    ]

    df = (
        sales.merge(customers, on="CustomerKey", how="left")
        .merge(products, on="ProductKey", how="left")
        .merge(stores, on="StoreKey", how="left")
    )

    df["Order Date"] = pd.to_datetime(df["Order Date"], format="%m/%d/%Y")
    df["Delivery Date"] = pd.to_datetime(df["Delivery Date"], format="%m/%d/%Y")
    df["Revenue"] = df["Quantity"] * df["Unit Price USD"]
    df["Profit"] = df["Quantity"] * (df["Unit Price USD"] - df["Unit Cost USD"])
    df["Year-Month"] = df["Order Date"].dt.to_period("M").astype(str)
    df["Channel"] = np.where(df["StoreKey"] == 0, "Online", "In-store")
    df["Delivery Days"] = (df["Delivery Date"] - df["Order Date"]).dt.days  # online orders only
    return df


# ---------------------------------------------------------------- Slice / Dice
def apply_filters(df, start, end, countries, categories, brands) -> pd.DataFrame:
    mask = (
        (df["Order Date"] >= pd.Timestamp(start))
        & (df["Order Date"] <= pd.Timestamp(end))
        & df["Store Country"].isin(countries)
        & df["Category"].isin(categories)
        & df["Brand"].isin(brands)
    )
    return df[mask]


def previous_period(df, start, end, countries, categories, brands) -> pd.DataFrame:
    """Same filters, but for the window of equal length right before [start, end]."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    prev_end = start - pd.Timedelta(days=1)
    prev_start = prev_end - (end - start)
    return apply_filters(df, prev_start, prev_end, countries, categories, brands)


# ---------------------------------------------------------------- KPIs
def kpis(df) -> dict:
    revenue = float(df["Revenue"].sum())
    profit = float(df["Profit"].sum())
    orders = int(df["Order Number"].nunique())
    return {
        "revenue": revenue,
        "profit": profit,
        "margin": profit / revenue * 100 if revenue else 0.0,   # percent
        "orders": orders,
        "aov": revenue / orders if orders else 0.0,             # average order value
    }


def pct_delta(cur: float, prev: float | None):
    """Percent change vs previous period; None when there is no baseline."""
    if prev is None or prev == 0:
        return None
    return (cur - prev) / prev * 100


# ---------------------------------------------------------------- Roll-ups
def monthly(df) -> pd.DataFrame:
    return (
        df.groupby("Year-Month", as_index=False)
        .agg(Revenue=("Revenue", "sum"), Profit=("Profit", "sum"), Orders=("Order Number", "nunique"))
        .sort_values("Year-Month")
    )


def summary(df, by: str) -> pd.DataFrame:
    """Revenue / profit / margin % grouped by one column, sorted by revenue."""
    s = df.groupby(by, as_index=False).agg(Revenue=("Revenue", "sum"), Profit=("Profit", "sum"))
    s["Margin %"] = s["Profit"] / s["Revenue"] * 100
    return s.sort_values("Revenue", ascending=False).reset_index(drop=True)


def product_scatter(df) -> pd.DataFrame:
    """One row per product: avg price vs units sold (the 'price vs quantity' view)."""
    return df.groupby("Product Name", as_index=False).agg(
        **{
            "Unit Price USD": ("Unit Price USD", "mean"),
            "Quantity": ("Quantity", "sum"),
            "Revenue": ("Revenue", "sum"),
            "Category": ("Category", "first"),
        }
    )


def country_scorecard(df) -> pd.DataFrame:
    """One row per store country, with a 6-month revenue sparkline (USD millions)."""
    last6 = sorted(df["Year-Month"].unique())[-6:]
    rows = []
    for country, g in df.groupby("Store Country"):
        trend = (
            g[g["Year-Month"].isin(last6)].groupby("Year-Month")["Revenue"].sum()
            .reindex(last6, fill_value=0.0) / 1e6
        )
        orders = g["Order Number"].nunique()
        rows.append(
            {
                "Store Country": country,
                "Revenue": g["Revenue"].sum() / 1e6,
                "Margin %": g["Profit"].sum() / g["Revenue"].sum() * 100,
                "Orders": orders,
                "Avg Order (USD)": g["Revenue"].sum() / orders,
                "Trend": trend.round(3).tolist(),
            }
        )
    return pd.DataFrame(rows).sort_values("Revenue", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- Pivot
def pivot_view(df, rows: str, cols: str) -> pd.DataFrame:
    return df.pivot_table(values="Revenue", index=rows, columns=cols, aggfunc="sum")


# ---------------------------------------------------------------- Automated insights
def insights(df, prev) -> list[tuple[str, str]]:
    """Business callouts as (level, text); level is warning / success / info."""
    out: list[tuple[str, str]] = []
    if df.empty:
        return out
    cur = kpis(df)

    # 1) Revenue vs previous period
    if prev is not None and not prev.empty:
        d = pct_delta(cur["revenue"], kpis(prev)["revenue"])
        if d is not None:
            if d <= DECLINE_ALERT:
                out.append(("warning", f"Revenue is down {abs(d):.1f}% vs the previous period. "
                                       "Check which countries and categories drove the drop."))
            elif d >= -DECLINE_ALERT:
                out.append(("success", f"Revenue is up {d:.1f}% vs the previous period."))
            else:
                out.append(("info", f"Revenue is roughly flat ({d:+.1f}%) vs the previous period."))

    # 2) Top market
    by_country = df.groupby("Store Country")["Revenue"].sum().sort_values(ascending=False)
    if len(by_country) > 1:
        share = by_country.iloc[0] / by_country.sum() * 100
        out.append(("success", f"Top market: {by_country.index[0]} brings ${by_country.iloc[0]/1e6:.2f}M "
                               f"({share:.1f}% of revenue)."))

    # 3) Online share (and its change)
    if df["Channel"].nunique() > 1:
        share = df.loc[df["Channel"] == "Online", "Revenue"].sum() / cur["revenue"] * 100
        text = f"Online orders make up {share:.1f}% of revenue"
        if prev is not None and not prev.empty and prev["Channel"].nunique() > 1:
            prev_share = prev.loc[prev["Channel"] == "Online", "Revenue"].sum() / prev["Revenue"].sum() * 100
            text += f" ({share - prev_share:+.1f} pts vs previous period)"
        out.append(("info", text + "."))

    # 4) Weakest-margin brand (only brands with >= 1% of revenue, to avoid noise)
    b = summary(df, "Brand")
    b = b[b["Revenue"] >= 0.01 * b["Revenue"].sum()]
    if len(b) > 1:
        low = b.sort_values("Margin %").iloc[0]
        gap = cur["margin"] - low["Margin %"]
        if gap >= BRAND_MARGIN_GAP:
            out.append(("warning", f"Lowest-margin brand: {low['Brand']} at {low['Margin %']:.1f}% "
                                   f"({gap:.1f} pts below the average). Review its pricing and costs."))
        else:
            out.append(("success", f"All brands are within {BRAND_MARGIN_GAP:.0f} pts of the average margin."))

    # 5) Delivery speed (online orders carry a delivery date)
    days = df["Delivery Days"].dropna()
    if len(days):
        out.append(("info", f"Online orders take {days.mean():.1f} days on average to deliver "
                            f"(slowest: {int(days.max())} days)."))
    return out
