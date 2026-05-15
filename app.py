import sqlite3
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(
    page_title="Sales & Revenue Analysis Dashboard",
    page_icon=":bar_chart:",
    layout="wide",
)


REQUIRED_FIELDS = {
    "order_date": ["order_date", "date", "sales_date", "transaction_date"],
    "product": ["product", "product_name", "item", "item_name"],
    "category": ["category", "product_category", "segment"],
    "region": ["region", "state", "location", "market"],
    "channel": ["channel", "sales_channel", "platform", "source"],
    "quantity": ["quantity", "units", "qty", "order_quantity"],
    "unit_price": ["unit_price", "price", "selling_price", "rate"],
    "revenue": ["revenue", "sales", "amount", "total_sales", "total_revenue"],
}


def normalize_column_name(name: str) -> str:
    return (
        str(name)
        .strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
    )


def standardize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    df = dataframe.copy()
    df.columns = [normalize_column_name(column) for column in df.columns]

    rename_map = {}
    for canonical_name, candidates in REQUIRED_FIELDS.items():
        for candidate in candidates:
            if candidate in df.columns:
                rename_map[candidate] = canonical_name
                break

    df = df.rename(columns=rename_map)
    return df


def validate_and_prepare(dataframe: pd.DataFrame) -> pd.DataFrame:
    df = standardize_columns(dataframe)

    if "order_date" not in df.columns:
        raise ValueError("A date column is required. Try names like Date or Order Date.")

    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"]).copy()

    for text_column in ["product", "category", "region", "channel"]:
        if text_column not in df.columns:
            df[text_column] = "Unknown"
        df[text_column] = df[text_column].fillna("Unknown").astype(str)

    if "quantity" not in df.columns:
        df["quantity"] = 1
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)

    if "unit_price" not in df.columns:
        df["unit_price"] = 0
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce").fillna(0)

    if "revenue" not in df.columns:
        df["revenue"] = df["quantity"] * df["unit_price"]
    else:
        df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce").fillna(0)
        if (df["revenue"] == 0).all() and "unit_price" in df.columns:
            df["revenue"] = df["quantity"] * df["unit_price"]

    df["month"] = df["order_date"].dt.to_period("M").dt.to_timestamp()
    return df


@st.cache_data(show_spinner=False)
def load_csv(uploaded_file) -> pd.DataFrame:
    return pd.read_csv(uploaded_file)


@st.cache_data(show_spinner=False)
def load_excel(uploaded_file) -> pd.DataFrame:
    return pd.read_excel(uploaded_file)


def load_sqlite_database(uploaded_file):
    suffix = Path(uploaded_file.name).suffix or ".db"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_db:
        temp_db.write(uploaded_file.getbuffer())
        temp_db_path = temp_db.name

    connection = sqlite3.connect(temp_db_path)
    table_query = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    tables = pd.read_sql_query(table_query, connection)["name"].tolist()
    return connection, temp_db_path, tables


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.header("Filters / Slicers")

    min_date = df["order_date"].min().date()
    max_date = df["order_date"].max().date()
    selected_dates = st.sidebar.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
        df = df[df["order_date"].between(pd.Timestamp(start_date), pd.Timestamp(end_date))]

    for column_name, label in [
        ("region", "Region"),
        ("category", "Category"),
        ("channel", "Channel"),
        ("product", "Product"),
    ]:
        options = sorted(value for value in df[column_name].dropna().unique() if value != "")
        selected = st.sidebar.multiselect(label, options=options, default=options)
        if selected:
            df = df[df[column_name].isin(selected)]

    return df


def render_kpis(df: pd.DataFrame):
    total_revenue = df["revenue"].sum()
    total_quantity = df["quantity"].sum()
    total_orders = len(df)
    average_order_value = total_revenue / total_orders if total_orders else 0

    first_month = df["month"].min()
    last_month = df["month"].max()
    monthly_revenue = df.groupby("month", as_index=False)["revenue"].sum()
    latest_month_revenue = monthly_revenue.loc[monthly_revenue["month"] == last_month, "revenue"].sum()
    first_month_revenue = monthly_revenue.loc[monthly_revenue["month"] == first_month, "revenue"].sum()
    growth_pct = (
        ((latest_month_revenue - first_month_revenue) / first_month_revenue) * 100
        if first_month_revenue
        else 0
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Revenue", f"${total_revenue:,.2f}")
    col2.metric("Units Sold", f"{total_quantity:,.0f}")
    col3.metric("Average Order Value", f"${average_order_value:,.2f}")
    col4.metric("Revenue Growth", f"{growth_pct:,.1f}%")


def render_charts(df: pd.DataFrame):
    monthly_revenue = df.groupby("month", as_index=False)["revenue"].sum()
    product_revenue = (
        df.groupby("product", as_index=False)
        .agg(revenue=("revenue", "sum"), quantity=("quantity", "sum"))
        .sort_values("revenue", ascending=False)
        .head(10)
    )
    region_revenue = (
        df.groupby("region", as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
    )
    category_revenue = (
        df.groupby("category", as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
    )

    left, right = st.columns((2, 1))
    with left:
        trend_chart = px.line(
            monthly_revenue,
            x="month",
            y="revenue",
            markers=True,
            title="Revenue Trend",
        )
        trend_chart.update_layout(yaxis_title="Revenue", xaxis_title="Month")
        st.plotly_chart(trend_chart, use_container_width=True)

    with right:
        category_chart = px.pie(
            category_revenue,
            names="category",
            values="revenue",
            title="Revenue by Category",
            hole=0.45,
        )
        st.plotly_chart(category_chart, use_container_width=True)

    left, right = st.columns(2)
    with left:
        top_products_chart = px.bar(
            product_revenue,
            x="revenue",
            y="product",
            orientation="h",
            title="Top Performing Products",
            text_auto=".2s",
        )
        top_products_chart.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(top_products_chart, use_container_width=True)

    with right:
        region_chart = px.bar(
            region_revenue,
            x="region",
            y="revenue",
            color="revenue",
            title="Revenue by Region",
            text_auto=".2s",
        )
        st.plotly_chart(region_chart, use_container_width=True)


def render_summary(df: pd.DataFrame):
    st.subheader("Business Insights")
    best_product = df.groupby("product")["revenue"].sum().idxmax()
    best_region = df.groupby("region")["revenue"].sum().idxmax()
    best_channel = df.groupby("channel")["revenue"].sum().idxmax()

    st.write(
        f"- Highest revenue product: **{best_product}**\n"
        f"- Strongest region: **{best_region}**\n"
        f"- Best performing channel: **{best_channel}**"
    )

    st.subheader("Filtered Dataset")
    st.dataframe(
        df.sort_values("order_date", ascending=False),
        use_container_width=True,
        hide_index=True,
    )


def main():
    st.title("Sales & Revenue Analysis Dashboard")
    st.caption(
        "Import sales data from CSV, Excel, or SQLite database to track KPIs and generate business insights."
    )

    st.sidebar.header("Data Source")
    source_type = st.sidebar.radio(
        "Choose an input source",
        options=["Sample Data", "CSV", "Excel", "SQLite Database"],
    )

    try:
        if source_type == "Sample Data":
            raw_df = pd.read_csv("sample_sales_data.csv")

        elif source_type == "CSV":
            uploaded_file = st.sidebar.file_uploader("Upload CSV file", type=["csv"])
            if uploaded_file is None:
                st.info("Upload a CSV file to begin.")
                return
            raw_df = load_csv(uploaded_file)

        elif source_type == "Excel":
            uploaded_file = st.sidebar.file_uploader("Upload Excel file", type=["xlsx", "xls"])
            if uploaded_file is None:
                st.info("Upload an Excel file to begin.")
                return
            raw_df = load_excel(uploaded_file)

        else:
            uploaded_file = st.sidebar.file_uploader("Upload SQLite database", type=["db", "sqlite", "sqlite3"])
            if uploaded_file is None:
                st.info("Upload a SQLite database to begin.")
                return

            connection, temp_path, tables = load_sqlite_database(uploaded_file)
            if not tables:
                st.warning("No tables were found in the uploaded database.")
                connection.close()
                Path(temp_path).unlink(missing_ok=True)
                return

            selected_table = st.sidebar.selectbox("Select table", options=tables)
            raw_df = pd.read_sql_query(f"SELECT * FROM [{selected_table}]", connection)
            connection.close()
            Path(temp_path).unlink(missing_ok=True)

        prepared_df = validate_and_prepare(raw_df)
        filtered_df = apply_filters(prepared_df)

        if filtered_df.empty:
            st.warning("No records match the current filters.")
            return

        render_kpis(filtered_df)
        render_charts(filtered_df)
        render_summary(filtered_df)

    except Exception as error:
        st.error(f"Unable to load the dataset: {error}")
        st.stop()


if __name__ == "__main__":
    main()
