# app.py
"""
E-commerce Sales Analytics Dashboard (Streamlit)
Run:
  pip install -r requirements.txt
  streamlit run app.py
"""
from pathlib import Path
import io
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="E‑commerce Sales Analytics", layout="wide")
st.title("E‑commerce Sales Analytics Dashboard")

st.markdown(
    """
    **Overview:** Interactive dashboard for exploring sales, customers and product performance.
    Upload your CSV into the `data/` folder (or use the sample data included) and use the filters.
    """
)

# -------------------- Load data --------------------
def _load_data():
    files = list(DATA_DIR.glob("*.csv"))
    if not files:
        return pd.DataFrame()
    # pick the largest CSV by rows as primary
    files_sorted = sorted(files, key=lambda p: p.stat().st_size, reverse=True)
    df = pd.read_csv(files_sorted[0], parse_dates=["order_date"], dayfirst=False, infer_datetime_format=True)
    return df

df = _load_data()

if df.empty:
    st.warning("No CSV files found in ./data. A sample file is included in this repo. Add your CSV and refresh.")
    st.stop()

# standardize names lower-case
df.columns = [c.strip().replace(" ", "_").lower() for c in df.columns]

# Expected columns in sample: order_id, order_date, customer_id, product_id, product_category,
# country, city, quantity, price, revenue (if not present, computed as quantity*price)

if "revenue" not in df.columns and "quantity" in df.columns and "price" in df.columns:
    df["revenue"] = df["quantity"] * df["price"]

# -------------------- Sidebar filters --------------------
st.sidebar.header("Filters")
min_date = df["order_date"].min().date()
max_date = df["order_date"].max().date()
date_range = st.sidebar.date_input("Order date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)
if len(date_range) != 2:
    date_range = (min_date, max_date)

selected_cats = ["(All)"]
if "product_category" in df.columns:
    cats = sorted(df["product_category"].dropna().unique().astype(str).tolist())
    selected_cats = st.sidebar.multiselect("Product Category", options=cats, default=cats[:3] if len(cats)>3 else cats)
else:
    selected_cats = ["(All)"]

selected_countries = ["(All)"]
if "country" in df.columns:
    countries = sorted(df["country"].dropna().unique().astype(str).tolist())
    selected_countries = st.sidebar.multiselect("Country", options=countries, default=countries[:3] if len(countries)>3 else countries)
else:
    selected_countries = ["(All)"]

# Apply filters
fdf = df.copy()
start_date = pd.to_datetime(date_range[0])
end_date = pd.to_datetime(date_range[1])
fdf = fdf[(fdf["order_date"] >= start_date) & (fdf["order_date"] <= end_date)]

if "(All)" not in selected_cats and "product_category" in fdf.columns:
    fdf = fdf[fdf["product_category"].astype(str).isin(selected_cats)]
if "(All)" not in selected_countries and "country" in fdf.columns:
    fdf = fdf[fdf["country"].astype(str).isin(selected_countries)]

# -------------------- KPIs --------------------
st.subheader("Key Performance Indicators")
col1, col2, col3, col4 = st.columns(4)
total_sales = fdf["revenue"].sum() if "revenue" in fdf.columns else 0.0
total_orders = fdf["order_id"].nunique() if "order_id" in fdf.columns else len(fdf)
total_customers = fdf["customer_id"].nunique() if "customer_id" in fdf.columns else fdf.shape[0]
avg_order_value = total_sales / total_orders if total_orders else 0.0

with col1:
    st.metric("Total Sales", f"₹{total_sales:,.2f}")
with col2:
    st.metric("Total Orders", int(total_orders))
with col3:
    st.metric("Unique Customers", int(total_customers))
with col4:
    st.metric("Avg Order Value", f"₹{avg_order_value:,.2f}")

st.markdown("---")

# -------------------- Charts --------------------

tabs = st.tabs(["Sales Over Time", "Top Products / Categories", "Customer Segmentation", "Geography", "Revenue Distribution"])

with tabs[0]:
    st.markdown("**Sales Over Time**")
    by_date = fdf.groupby(pd.Grouper(key="order_date", freq="W")).agg({"revenue": "sum", "order_id": "nunique"}).reset_index()
    fig = px.line(by_date, x="order_date", y="revenue", title="Revenue over time (weekly)", labels={"order_date":"Week","revenue":"Revenue"})
    st.plotly_chart(fig, use_container_width=True)
    fig2 = px.bar(by_date, x="order_date", y="order_id", title="Orders over time (weekly)", labels={"order_date":"Week","order_id":"Orders"})
    st.plotly_chart(fig2, use_container_width=True)

with tabs[1]:
    st.markdown("**Top Products & Categories**")
    if "product_id" in fdf.columns:
        top_products = fdf.groupby("product_id").agg({"revenue":"sum","order_id":"nunique"}).reset_index().sort_values("revenue", ascending=False).head(15)
        fig = px.bar(top_products, x="product_id", y="revenue", title="Top 15 Products by Revenue")
        st.plotly_chart(fig, use_container_width=True)
    if "product_category" in fdf.columns:
        by_cat = fdf.groupby("product_category").agg({"revenue":"sum","order_id":"nunique"}).reset_index().sort_values("revenue", ascending=False)
        fig = px.pie(by_cat, names="product_category", values="revenue", title="Revenue share by Category")
        st.plotly_chart(fig, use_container_width=True)

with tabs[2]:
    st.markdown("**Customer Segmentation (RFM-like)**")
    if "customer_id" in fdf.columns:
        rfm = fdf.groupby("customer_id").agg({"order_date":"max","order_id":"nunique","revenue":"sum"}).reset_index()
        rfm["recency_days"] = (pd.Timestamp("today") - rfm["order_date"]).dt.days
        rfm["frequency"] = rfm["order_id"]
        rfm["monetary"] = rfm["revenue"]
        # simple segmentation by monetary quartiles
        rfm["segment"] = pd.qcut(rfm["monetary"].rank(method="first"), 4, labels=["Bronze","Silver","Gold","Platinum"])
        seg_count = rfm["segment"].value_counts().reset_index().rename(columns={"index":"segment","segment":"count"})
        fig = px.bar(seg_count, x="segment", y="count", title="Customer segments (by spend)")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(rfm.sort_values("monetary", ascending=False).head(50))

with tabs[3]:
    st.markdown("**Geography**")
    if "country" in fdf.columns:
        by_country = fdf.groupby("country").agg({"revenue":"sum","order_id":"nunique"}).reset_index().sort_values("revenue", ascending=False)
        fig = px.bar(by_country.head(20), x="country", y="revenue", title="Top countries by revenue")
        st.plotly_chart(fig, use_container_width=True)
    if "city" in fdf.columns:
        by_city = fdf.groupby("city").agg({"revenue":"sum"}).reset_index().sort_values("revenue", ascending=False).head(20)
        fig = px.bar(by_city, x="city", y="revenue", title="Top cities by revenue")
        st.plotly_chart(fig, use_container_width=True)

with tabs[4]:
    st.markdown("**Revenue Distribution & Price vs Quantity**")
    if "revenue" in fdf.columns:
        fig = px.histogram(fdf, x="revenue", nbins=50, title="Revenue distribution")
        st.plotly_chart(fig, use_container_width=True)
    if "price" in fdf.columns and "quantity" in fdf.columns:
        fig = px.scatter(fdf, x="price", y="quantity", size="revenue", hover_data=["product_id","order_id"], title="Price vs Quantity (bubble size = revenue)")
        st.plotly_chart(fig, use_container_width=True)

st.markdown("---")
st.subheader("Filtered data (first 200 rows)")
st.dataframe(fdf.head(200), use_container_width=True)

st.markdown("---")
st.download_button("Download filtered CSV", data=fdf.to_csv(index=False).encode("utf-8"), file_name="filtered_sales.csv")
