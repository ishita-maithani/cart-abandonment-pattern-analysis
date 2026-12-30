import os
import numpy as np
import pandas as pd

RAW_DIR = os.path.join("data", "raw")
PROCESSED_DIR = os.path.join("data", "processed")
os.makedirs(PROCESSED_DIR, exist_ok=True)

print("🔍 Starting Stage 3: Data Audit, Cleaning & Feature Engineering...\n")

# ---------------------------------------------------------
# 1. LOAD RAW TABLES
# ---------------------------------------------------------
customers = pd.read_csv(os.path.join(RAW_DIR, "customers.csv"))
products = pd.read_csv(os.path.join(RAW_DIR, "products.csv"))
sessions = pd.read_csv(os.path.join(RAW_DIR, "sessions_funnel.csv"))
cart_items = pd.read_csv(os.path.join(RAW_DIR, "cart_items.csv"))

print("Initial Raw Row Counts:")
print(f"  customers       : {len(customers):,}")
print(f"  products        : {len(products):,}")
print(f"  sessions_funnel : {len(sessions):,}")
print(f"  cart_items      : {len(cart_items):,}\n")

# ---------------------------------------------------------
# 2. CLEAN CUSTOMERS TABLE
# ---------------------------------------------------------
customers = customers.drop_duplicates(subset=["customer_id"]).copy()
customers["signup_date"] = pd.to_datetime(customers["signup_date"])

# Deterministic imputation of missing city_tier using city -> city_tier mapping
city_to_tier = (
    customers.dropna(subset=["city_tier"])
    .drop_duplicates(subset=["city"])
    .set_index("city")["city_tier"]
    .to_dict()
)
missing_tiers_before = customers["city_tier"].isna().sum()
customers["city_tier"] = customers["city_tier"].fillna(customers["city"].map(city_to_tier))
print(f"[Customers] Imputed {missing_tiers_before} missing city_tier values via city lookup.")

# ---------------------------------------------------------
# 3. CLEAN PRODUCTS TABLE
# ---------------------------------------------------------
products = products.drop_duplicates(subset=["product_id"]).copy()
products = products[products["unit_price"] > 0].copy()

# ---------------------------------------------------------
# 4. CLEAN CART ITEMS TABLE
# ---------------------------------------------------------
cart_items = cart_items.drop_duplicates(subset=["cart_item_id"]).copy()
invalid_qty_count = (cart_items["quantity"] <= 0).sum()
cart_items = cart_items[cart_items["quantity"] > 0].copy()
cart_items["item_total"] = (cart_items["quantity"] * cart_items["unit_price"]).round(2)
print(f"[Cart Items] Removed {invalid_qty_count} zero/negative quantity line items.")

# ---------------------------------------------------------
# 5. CLEAN SESSIONS FUNNEL TABLE
# ---------------------------------------------------------
# 5a. Deduplicate sessions
dup_count = sessions.duplicated(subset=["session_id"]).sum()
sessions = sessions.drop_duplicates(subset=["session_id"], keep="first").copy()
print(f"[Sessions] Removed {dup_count} duplicate session records.")

# 5b. Standardize device_type labels
device_map = {
    "mobile_web": "Mobile Web",
    "M-Web": "Mobile Web",
    "Mobile Web ": "Mobile Web",
    "Mobile Web": "Mobile Web",
    "Android App": "Mobile App",
    "iOS App": "Mobile App",
    "mobile_app": "Mobile App",
    "Mobile App": "Mobile App",
    "desktop": "Desktop",
    "Desktop Web": "Desktop",
    "Desktop": "Desktop"
}
sessions["device_type"] = sessions["device_type"].str.strip().map(device_map).fillna("Mobile Web")
print(f"[Sessions] Standardized device_type values -> {sessions['device_type'].unique().tolist()}")

# 5c. Handle missing traffic_source
missing_src = sessions["traffic_source"].isna().sum()
sessions["traffic_source"] = sessions["traffic_source"].fillna("Unknown / Direct")
print(f"[Sessions] Imputed {missing_src} missing traffic_source values.")

# 5d. Reconcile cart_subtotal & total_items from cleaned cart_items
item_aggs = (
    cart_items.groupby("session_id", as_index=False)
    .agg(
        recalc_items=("quantity", "sum"),
        recalc_subtotal=("item_total", "sum")
    )
)
sessions = sessions.merge(item_aggs, on="session_id", how="left")
sessions["total_items"] = sessions["recalc_items"].fillna(sessions["total_items"]).astype(int)
sessions["cart_subtotal"] = sessions["recalc_subtotal"].fillna(sessions["cart_subtotal"]).round(2)
sessions.drop(columns=["recalc_items", "recalc_subtotal"], inplace=True)

# 5e. Fix negative shipping_fee values using business rule (Free shipping >= Rs 799 net cart value)
neg_ship_count = (sessions["shipping_fee"] < 0).sum()
net_val = (sessions["cart_subtotal"] - sessions["discount_amount"]).clip(lower=0)
sessions.loc[sessions["shipping_fee"] < 0, "shipping_fee"] = np.where(net_val[sessions["shipping_fee"] < 0] >= 799, 0.0, 79.0)
print(f"[Sessions] Repaired {neg_ship_count} negative shipping_fee records.")

# 5f. Impute missing delivery_eta_days using median ETA per customer city_tier
sessions = sessions.merge(customers[["customer_id", "city_tier"]], on="customer_id", how="left")
missing_eta = sessions["delivery_eta_days"].isna().sum()
tier_median_eta = sessions.groupby("city_tier")["delivery_eta_days"].transform("median")
sessions["delivery_eta_days"] = sessions["delivery_eta_days"].fillna(tier_median_eta).astype(int)
sessions.drop(columns=["city_tier"], inplace=True)
print(f"[Sessions] Imputed {missing_eta} missing delivery_eta_days using city-tier median.")

# 5g. Parse timestamps & repair client clock-drift inversions (step_3_ts < step_2_ts)
ts_cols = ["step_1_ts", "step_2_ts", "step_3_ts", "step_4_ts", "step_5_ts"]
for col in ts_cols:
    sessions[col] = pd.to_datetime(sessions[col], errors="coerce")

clock_drift_mask = sessions["step_3_ts"].notna() & sessions["step_2_ts"].notna() & (sessions["step_3_ts"] < sessions["step_2_ts"])
drift_count = clock_drift_mask.sum()
sessions.loc[clock_drift_mask, "step_3_ts"] = sessions.loc[clock_drift_mask, "step_2_ts"] + pd.Timedelta(seconds=45)
print(f"[Sessions] Repaired {drift_count} inverted step_3_ts clock-drift records.\n")

# ---------------------------------------------------------
# 6. FEATURE ENGINEERING FOR ANALYTICS & BI
# ---------------------------------------------------------
print("⚙️ Engineering analytical & KPI columns...")

# Funnel progression & abandonment flags
sessions["max_step_reached"] = (
    sessions["step_1_cart"]
    + sessions["step_2_login"]
    + sessions["step_3_address"]
    + sessions["step_4_payment"]
    + sessions["step_5_order"]
)

step_label_map = {
    1: "1. Cart Viewed",
    2: "2. Login / Guest Verified",
    3: "3. Address & Delivery Selected",
    4: "4. Payment Initiated",
    5: "5. Order Completed"
}
sessions["last_step_name"] = sessions["max_step_reached"].map(step_label_map)
sessions["is_abandoned"] = (sessions["step_5_order"] == 0).astype(int)

# Revenue & Lost GMV columns
sessions["realized_gmv"] = np.where(sessions["step_5_order"] == 1, sessions["cart_subtotal"], 0.0).round(2)
sessions["abandoned_gmv"] = np.where(sessions["step_5_order"] == 0, sessions["cart_subtotal"], 0.0).round(2)
sessions["total_extra_charges"] = (sessions["shipping_fee"] + sessions["platform_fee"]).round(2)
sessions["grand_total_payable"] = (sessions["cart_subtotal"] - sessions["discount_amount"] + sessions["total_extra_charges"]).clip(lower=0).round(2)

# Price Shock Ratio (%) & High Shock Flag (>12%)
sessions["price_shock_ratio"] = ((sessions["total_extra_charges"] / sessions["cart_subtotal"].replace(0, np.nan)) * 100).fillna(0).round(2)
sessions["is_high_price_shock"] = (sessions["price_shock_ratio"] > 12.0).astype(int)

# Cart Value Brackets (aligned with Rs 799 free-shipping threshold)
bins = [0, 499.99, 798.99, 1999.99, 4999.99, np.inf]
labels = ["< ₹500", "₹500 - ₹798", "₹799 - ₹1,999", "₹2,000 - ₹4,999", "₹5,000+"]
sessions["cart_value_bucket"] = pd.cut(sessions["cart_subtotal"], bins=bins, labels=labels)

# Time-of-day & calendar features
sessions["session_date"] = pd.to_datetime(sessions["step_1_ts"]).dt.date
sessions["session_hour"] = sessions["step_1_ts"].dt.hour
sessions["day_of_week"] = sessions["step_1_ts"].dt.day_name()

def get_time_band(h):
    if 6 <= h < 12:
        return "Morning (06:00-11:59)"
    elif 12 <= h < 17:
        return "Afternoon (12:00-16:59)"
    elif 17 <= h < 22:
        return "Evening Peak (17:00-21:59)"
    else:
        return "Late Night (22:00-05:59)"

sessions["time_of_day_band"] = sessions["session_hour"].apply(get_time_band)

# Total checkout duration in seconds (from step_1_ts to the latest step timestamp reached)
last_ts = sessions[ts_cols].max(axis=1)
sessions["checkout_duration_sec"] = (last_ts - sessions["step_1_ts"]).dt.total_seconds().clip(lower=0).astype(int)

# Keep only cart_items belonging to valid sessions
cart_items = cart_items[cart_items["session_id"].isin(sessions["session_id"])].copy()

# ---------------------------------------------------------
# 7. EXPORT CLEAN TABLES & PRINT VALIDATION REPORT
# ---------------------------------------------------------
customers.to_csv(os.path.join(PROCESSED_DIR, "customers_clean.csv"), index=False)
products.to_csv(os.path.join(PROCESSED_DIR, "products_clean.csv"), index=False)
sessions.to_csv(os.path.join(PROCESSED_DIR, "sessions_funnel_clean.csv"), index=False)
cart_items.to_csv(os.path.join(PROCESSED_DIR, "cart_items_clean.csv"), index=False)

clean_car = sessions["is_abandoned"].mean() * 100
total_abandoned_gmv = sessions["abandoned_gmv"].sum()
total_realized_gmv = sessions["realized_gmv"].sum()

print("✅ Stage 3 Cleaning Complete! Saved clean datasets to data/processed/:")
print(f"   • customers_clean.csv       : {len(customers):,} rows | Nulls: {customers.isna().sum().sum()}")
print(f"   • products_clean.csv        : {len(products):,} rows | Nulls: {products.isna().sum().sum()}")
print(f"   • sessions_funnel_clean.csv : {len(sessions):,} rows | Nulls (excl. unreached step_ts): {sessions.drop(columns=ts_cols[1:]).isna().sum().sum()}")
print(f"   • cart_items_clean.csv      : {len(cart_items):,} rows | Nulls: {cart_items.isna().sum().sum()}")
print("\n📊 Clean Baseline KPIs:")
print(f"   • Clean Cart Abandonment Rate : {clean_car:.2f}%")
print(f"   • Realized GMV (Completed)    : ₹{total_realized_gmv:,.2f}")
print(f"   • Abandoned GMV (Lost)        : ₹{total_abandoned_gmv:,.2f}")