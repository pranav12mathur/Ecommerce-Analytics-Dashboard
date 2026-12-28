# Commerce Insights — E-commerce Analytics Dashboard

A Streamlit dashboard analyzing actual historical transaction data from a UK online retailer. Designed as a data analyst portfolio project, with explicit KPI definitions, data quality checks, interactive filtering, customer segmentation and an evaluated baseline forecast.

## Run locally (Windows)
1. Install Python 3.10–3.12 (3.12 recommended).
2. Extract the ZIP and open the `ecommerce_analytics` folder in VS Code or a terminal.
3. Run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The app opens at http://localhost:8501. The data is included; no API key or separate database is required. Alternatively, upload a CSV or XLSX using the UCI column schema.
## Live URL
https://pranav-ecommerce-analytics.streamlit.app/
## Dashboard pages
- Executive overview — net revenue, invoices, average order value, identified customers, revenue bridge and top markets.
- Sales analytics — monthly sales, reversals, invoice volume, country breakdown and day/hour heatmap.
- Product analytics — stock-code performance, search and cumulative contribution (Pareto-style).
- Customer analytics — recency, frequency, monetary value, interpretable segments and repeat-buyer rate.
- Order analytics — invoice summaries, cancellation/reversal values and export.
- Sales forecast — recursive four-week moving average for weekly gross revenue; rolling-origin MAE against a last-week baseline.
- Data quality — cleaning audit and cleaned transaction export.

Global date and country filters apply to each analysis. An empty country selector means all countries. First and last months can be incomplete.

## Data source and attribution
Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33

Source: https://archive.ics.uci.edu/dataset/352/online+retail
License: Creative Commons Attribution 4.0 International (https://creativecommons.org/licenses/by/4.0/).

The original 541,909-row XLSX was downloaded from the repository and converted to gzip-compressed CSV without intentional record filtering. The app performs cleaning at load time. The transactions span December 2010 to December 2011. Prices are pounds sterling; dates are recorded as provided. The data is historical and is not a live ecommerce store.

## Methodology
- Gross sales = sum of positive-sale Quantity × UnitPrice.
- Reversals = absolute value of transactions with negative quantities or cancellation-prefixed invoices.
- Net revenue = gross sales minus reversals. This is transaction revenue, not profit.
- Sales invoices = distinct non-cancellation sales invoice IDs.
- Average order value = gross sales / sales invoices.
- Repeat customer rate = identified buyers with more than one distinct sales invoice / all identified buyers in the selected window.
- RFM = days since last purchase as of day after selection, distinct sales invoices, gross spend. Median-based recency/spend and repeat status define descriptive segments.
- Forecast = trailing four-week mean, recursively applied to future weeks; only fully observed Monday–Sunday weeks. Backtesting predicts each of the last 4–8 weeks using earlier actuals and compares MAE against a naive previous-week model.

Exact duplicate rows are removed as an assumption because there is no line-level ID; some could be legitimate. Invalid dates/IDs, zero quantities and nonpositive prices are excluded. Unidentified customers are retained in sales totals but not customer analysis. Reversals are not linked to the original invoice; reversal value is not a physical return count. Stock codes may include postage or other service lines.

Costs, product categories, payment methods, order fulfilment and customer lifetime value are not available in this source and are not fabricated. The forecast is exploratory and has no uncertainty bounds.

## Files
- app.py — Streamlit interface
- analytics.py — cleaning, KPIs and reusable analysis functions
- data/online_retail.csv.gz — original transactions converted to CSV
- tests/test_analytics.py — deterministic calculation tests
- requirements.txt — Python dependencies

## Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Suggested interview walkthrough
Explain the business objective, data provenance, cleaning decisions, metric definitions, one actionable insight, RFM limitations, and how the forecasting baseline was evaluated. Always distinguish measured revenue from profit and cancellations from verified physical returns.

## Reproducible baseline (default all-data filters)
The included data contains 541,909 original rows. After 5,268 exact duplicate rows and 2,512 invalid/non-positive-price rows are excluded, 534,129 rows remain. The default view yields approximately £10.64M gross sales, £0.894M reversals, £9.75M net revenue, 19,960 sales invoices, £533.17 AOV and 4,338 identified purchasing customers. Treat these as calculated results under the stated methodology, not company-reported financials.

Windows convenience: double-click `start_windows.bat` to create a virtual environment, install requirements, and launch the dashboard.
