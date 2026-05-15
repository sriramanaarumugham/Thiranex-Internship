# Sales & Revenue Analysis Dashboard

This project is a simple internship-ready dashboard built with Streamlit. It helps analyze sales and revenue data from CSV, Excel, or SQLite database files.

## Features

- Import data from CSV, Excel (`.xlsx`, `.xls`), or SQLite database (`.db`, `.sqlite`, `.sqlite3`)
- KPI cards for total revenue, units sold, average order value, and revenue growth
- Interactive filters / slicers for date, region, category, channel, and product
- Charts for revenue trend, top products, revenue by region, and revenue by category
- Auto-detection of common column names such as `Date`, `Sales`, `Amount`, `Quantity`, and `Product`

## Expected Data Columns

The app works best when your dataset contains columns similar to:

- `Order Date`
- `Product`
- `Category`
- `Region`
- `Channel`
- `Quantity`
- `Unit Price`
- `Revenue`

If `Revenue` is missing, the app calculates it using `Quantity * Unit Price`.

## Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Demo Option

If you do not have a dataset yet, launch the app and choose `Sample Data` from the sidebar.

## Internship Talking Points

- This dashboard combines data import, cleaning, KPI tracking, and interactive visualization in one app.
- It helps identify top products, strongest regions, and monthly revenue trends.
- The filters let business users slice the data quickly without editing the raw file.
