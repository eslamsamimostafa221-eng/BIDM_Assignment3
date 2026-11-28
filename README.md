# 📊 Global Electronics Retail - Executive BI Dashboard

Interactive Business Intelligence dashboard built with **Streamlit + Plotly + Pandas** for the BIDM course (Assignment 3).

🔗 **Live app:** [https://bidmassignment3-rknvcqkqnysizeet96qdov.streamlit.app/](https://bidmassignment3-rknvcqkqnysizeet96qdov.streamlit.app/)

![Dashboard screenshot](images/dashboard.png)

![Monthly revenue and orders trend](images/trend.png)

## Features

- **4 sidebar filters** (OLAP slice / dice) with an empty-state guard: order date range, store country, category, brand
- **5 KPI cards** with period-over-period deltas: revenue, profit, profit margin, orders, average order value
- **4 interactive Plotly visuals:**
  - Monthly revenue (bars) and orders (line), dual axis
  - Revenue by brand and by category, colored by margin %, plus an interactive pivot table
  - Price vs units sold, bubble scatter (log price axis)
  - Sunburst drill-down: Country → Category → Brand
- **Country scorecard** with progress bars and 6-month sparklines
- **Automated insight callouts** (revenue change, top market, online share, weakest-margin brand, delivery speed)
- **CSV download** of the filtered data

## Data

[Global Electronics Retailer dataset](https://mavenanalytics.io/data-playground/global-electronics-retailer) (Maven Analytics Data Playground), stored in `data/`:

| File | Content |
|------|---------|
| `sales.csv` | 62,884 order lines (Jan 2016 - Feb 2021) |
| `products.csv` | 2,517 products with price, cost, brand, category |
| `customers.csv` | 15,266 customers |
| `stores.csv` | 67 stores (StoreKey 0 = the online store) |
| `exchange_rates.csv` | Currency rates (not used by the dashboard) |

Revenue = `Quantity × Unit Price USD`. Profit = `Quantity × (Unit Price USD − Unit Cost USD)`.
Prices are stored as text (`$1,199.00`) and cleaned when the data is loaded.

## Business recommendations

1. **Launch a recovery plan for physical stores, starting with Italy, Germany, the Netherlands, the UK and Australia.** Monthly revenue fell from $2.23M in Feb 2020 to $0.22M in Apr 2020 and has not returned to 2019 levels. In the last 12 months, these markets fell 70-79% against the previous 12 months, versus 56-62% for France, Canada and the US. The timing overlaps with the COVID-19 period, but the data does not state a cause.
2. **Keep investing in the online store.** Its share of revenue grew from 16.8% in 2016 to 22.3% in 2020, and its last-12-month drop (−58.7%) was the second smallest of the 9 markets. Online orders also arrive in about 4.5 days on average.
3. **Review pricing and costs for The Phone Company.** Margins are very uniform (about 58.6% overall), so volume recovery matters more than margin. The exception is The Phone Company: 56.8% margin on 9.7% of revenue, the largest margin gap among material brands. Tailspin Toys has the lowest margin (54.6%) but only 1.2% of revenue.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows PowerShell  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py
```

## Project structure

```
app.py                  Streamlit dashboard (layout, filters, charts)
metrics.py              Pandas logic (load/clean/merge, filters, KPIs, roll-ups, insights)
data/                   CSV files (lowercase names - required on Linux cloud servers)
images/                 Screenshots for this README
.streamlit/config.toml  Dark theme
requirements.txt        Cloud dependencies
```

## Deploy

Push to GitHub, then at [share.streamlit.io](https://share.streamlit.io) choose *Create app* → repo, branch `main`, file `app.py`.
