import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

# Set visual styling
sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 140
plt.rcParams["savefig.bbox"] = "tight"

PROCESSED_DIR = os.path.join("data", "processed")
FIGURES_DIR = os.path.join("reports", "figures")
os.makedirs(FIGURES_DIR, exist_ok=True)

print("📊 Starting Stage 4: Exploratory Data Analysis & Statistical Hypothesis Testing...\n")

# ---------------------------------------------------------
# 1. LOAD & MERGE CLEAN RELATIONAL TABLES
# ---------------------------------------------------------
customers = pd.read_csv(os.path.join(PROCESSED_DIR, "customers_clean.csv"))
products = pd.read_csv(os.path.join(PROCESSED_DIR, "products_clean.csv"))
sessions = pd.read_csv(os.path.join(PROCESSED_DIR, "sessions_funnel_clean.csv"))
cart_items = pd.read_csv(os.path.join(PROCESSED_DIR, "cart_items_clean.csv"))

df = sessions.merge(
    customers[["customer_id", "city", "state", "city_tier", "customer_segment", "is_registered"]],
    on="customer_id",
    how="left"
)

# ---------------------------------------------------------
# 2. OVERALL 5-STEP FUNNEL & REVENUE LEAKAGE BREAKDOWN
# ---------------------------------------------------------
steps = [
    ("1. Cart Viewed", "step_1_cart"),
    ("2. Login / Guest Verified", "step_2_login"),
    ("3. Address & Delivery Selected", "step_3_address"),
    ("4. Payment Initiated", "step_4_payment"),
    ("5. Order Completed", "step_5_order"),
]

funnel_rows = []
total_carts = len(df)

for i, (label, col) in enumerate(steps):
    entered = int(df[col].sum())
    if i < len(steps) - 1:
        next_col = steps[i + 1][1]
        proceeded = int(df[next_col].sum())
        dropped = entered - proceeded
        drop_rate = (dropped / entered) * 100 if entered > 0 else 0.0
        # Sessions whose max_step_reached == i + 1 dropped specifically at this step
        lost_gmv = df.loc[df["max_step_reached"] == (i + 1), "cart_subtotal"].sum()
    else:
        proceeded = entered
        dropped = 0
        drop_rate = 0.0
        lost_gmv = 0.0

    funnel_rows.append({
        "Step": label,
        "Sessions_Entered": entered,
        "Pct_of_Total_Carts": round((entered / total_carts) * 100, 2),
        "Sessions_Dropped_Here": dropped,
        "Step_Drop_Off_Rate_%": round(drop_rate, 2),
        "Abandoned_GMV_INR": round(lost_gmv, 2),
        "Abandoned_GMV_Cr": round(lost_gmv / 1e7, 2)
    })

funnel_summary = pd.DataFrame(funnel_rows)
print("=== 1. CHECKOUT FUNNEL & REVENUE LEAKAGE SUMMARY ===")
print(funnel_summary.to_string(index=False))
print()

# ---------------------------------------------------------
# 3. STATISTICAL HYPOTHESIS TESTING (H1 TO H5)
# ---------------------------------------------------------
print("=== 2. STATISTICAL HYPOTHESIS VALIDATION (ALPHA = 0.05) ===")

# H1: Price Shock (>12% extra charges) impact on Step 3 drop-off
s3_df = df[df["step_3_address"] == 1].copy()
s3_df["dropped_at_s3"] = (s3_df["step_4_payment"] == 0).astype(int)
ct_h1 = pd.crosstab(s3_df["is_high_price_shock"], s3_df["dropped_at_s3"])
chi2_h1, p_h1, _, _ = stats.chi2_contingency(ct_h1)
rate_shock = s3_df[s3_df["is_high_price_shock"] == 1]["dropped_at_s3"].mean() * 100
rate_normal = s3_df[s3_df["is_high_price_shock"] == 0]["dropped_at_s3"].mean() * 100
print(f"[H1 - Price Shock >12%] Step 3 Drop-Off: High Shock = {rate_shock:.2f}% vs Normal = {rate_normal:.2f}% | chi2 = {chi2_h1:.2f}, p = {p_h1:.4e} -> {'SUPPORTED' if p_h1 < 0.05 else 'NOT SUPPORTED'}")

# H2: Mobile Web vs Mobile App & Desktop Abandonment
ct_h2 = pd.crosstab(df["device_type"], df["is_abandoned"])
chi2_h2, p_h2, _, _ = stats.chi2_contingency(ct_h2)
dev_car = df.groupby("device_type")["is_abandoned"].mean() * 100
print(f"[H2 - Device Friction] Abandonment by Device: {dev_car.round(2).to_dict()} | chi2 = {chi2_h2:.2f}, p = {p_h2:.4e} -> {'SUPPORTED' if p_h2 < 0.05 else 'NOT SUPPORTED'}")

# H3: City Tier & Slow Delivery ETA (>=6 days) at Step 3
ct_h3 = pd.crosstab(s3_df["city_tier"], s3_df["dropped_at_s3"])
chi2_h3, p_h3, _, _ = stats.chi2_contingency(ct_h3)
tier_s3 = s3_df.groupby("city_tier")["dropped_at_s3"].mean() * 100
print(f"[H3 - City Tier Logistics] Step 3 Drop-Off by Tier: {tier_s3.round(2).to_dict()} | chi2 = {chi2_h3:.2f}, p = {p_h3:.4e} -> {'SUPPORTED' if p_h3 < 0.05 else 'NOT SUPPORTED'}")

# H4: Payment Failures at Step 4 by Payment Method & Category
s4_df = df[df["step_4_payment"] == 1].copy()
s4_df["payment_failed"] = (s4_df["step_5_order"] == 0).astype(int)
ct_h4 = pd.crosstab(s4_df["payment_method"], s4_df["payment_failed"])
chi2_h4, p_h4, _, _ = stats.chi2_contingency(ct_h4)
pm_fail = s4_df.groupby("payment_method")["payment_failed"].mean() * 100
print(f"[H4 - Payment Failures] Step 4 Failure Rate by Method: {pm_fail.round(2).to_dict()} | chi2 = {chi2_h4:.2f}, p = {p_h4:.4e} -> {'SUPPORTED' if p_h4 < 0.05 else 'NOT SUPPORTED'}")

# H5: Late-Night (22:00-05:59) vs Evening Peak (17:00-21:59) Step 1 Exit Rate
df["dropped_at_s1"] = (df["step_2_login"] == 0).astype(int)
time_sub = df[df["time_of_day_band"].isin(["Late Night (22:00-05:59)", "Evening Peak (17:00-21:59)"])]
ct_h5 = pd.crosstab(time_sub["time_of_day_band"], time_sub["dropped_at_s1"])
chi2_h5, p_h5, _, _ = stats.chi2_contingency(ct_h5)
time_s1 = time_sub.groupby("time_of_day_band")["dropped_at_s1"].mean() * 100
print(f"[H5 - Time-of-Day Intent] Step 1 Exit Rate: {time_s1.round(2).to_dict()} | chi2 = {chi2_h5:.2f}, p = {p_h5:.4e} -> {'SUPPORTED' if p_h5 < 0.05 else 'NOT SUPPORTED'}\n")

# ---------------------------------------------------------
# 4. TOP ABANDONMENT REASONS & CATEGORY REVENUE LOSS
# ---------------------------------------------------------
abandoned_only = df[df["is_abandoned"] == 1]
reason_summary = (
    abandoned_only.groupby("abandonment_reason", as_index=False)
    .agg(
        Abandoned_Sessions=("session_id", "count"),
        Lost_GMV_Cr=("abandoned_gmv", lambda x: round(x.sum() / 1e7, 2)),
        Avg_Cart_Value=("abandoned_gmv", lambda x: round(x.mean(), 2))
    )
    .sort_values("Lost_GMV_Cr", ascending=False)
)
print("=== 3. TOP ABANDONMENT REASONS RANKED BY LOST GMV (₹ CRORES) ===")
print(reason_summary.to_string(index=False))
print()

cat_summary = (
    df.groupby("primary_category", as_index=False)
    .agg(
        Total_Carts=("session_id", "count"),
        Abandonment_Rate_Pct=("is_abandoned", lambda x: round(x.mean() * 100, 2)),
        Realized_GMV_Cr=("realized_gmv", lambda x: round(x.sum() / 1e7, 2)),
        Abandoned_GMV_Cr=("abandoned_gmv", lambda x: round(x.sum() / 1e7, 2)),
        Avg_Order_Value=("cart_subtotal", lambda x: round(x.mean(), 2))
    )
    .sort_values("Abandoned_GMV_Cr", ascending=False)
)
print("=== 4. PRODUCT CATEGORY PERFORMANCE & REVENUE LEAKAGE ===")
print(cat_summary.to_string(index=False))
print()

# ---------------------------------------------------------
# 5. GENERATE & SAVE 4 PORTFOLIO VISUALIZATIONS
# ---------------------------------------------------------
print("🎨 Generating 4 high-resolution analytical charts in reports/figures/...")

# CHART 1: Checkout Funnel Progression vs. Lost GMV by Step
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
sns.barplot(
    data=funnel_summary, x="Sessions_Entered", y="Step",
    palette="Blues_r", ax=axes[0], hue="Step", legend=False
)
axes[0].set_title("Checkout Funnel Progression (Sessions Entered)", fontsize=12, fontweight="bold")
axes[0].set_xlabel("Unique Sessions")
axes[0].set_ylabel("")
for idx, row in funnel_summary.iterrows():
    axes[0].text(row["Sessions_Entered"] + 600, idx, f"{row['Sessions_Entered']:,} ({row['Pct_of_Total_Carts']}%)", va="center", fontsize=9)
axes[0].set_xlim(0, total_carts * 1.22)

drop_steps = funnel_summary.iloc[:-1]
sns.barplot(
    data=drop_steps, x="Abandoned_GMV_Cr", y="Step",
    palette="Reds_r", ax=axes[1], hue="Step", legend=False
)
axes[1].set_title("Abandoned GMV Lost at Each Step (₹ Crores)", fontsize=12, fontweight="bold")
axes[1].set_xlabel("Lost Merchandise Value (₹ Crores)")
axes[1].set_ylabel("")
for idx, row in drop_steps.iterrows():
    axes[1].text(row["Abandoned_GMV_Cr"] + 0.15, idx, f"₹{row['Abandoned_GMV_Cr']} Cr (Drop: {row['Step_Drop_Off_Rate_%']}%)", va="center", fontsize=9)
axes[1].set_xlim(0, drop_steps["Abandoned_GMV_Cr"].max() * 1.32)

plt.tight_layout()
plt.savefig(os.path.join(FIGURES_DIR, "01_checkout_funnel_and_lost_gmv.png"))
plt.close()

# CHART 2: Cart Value Buckets vs. Step 3 Drop-Off Rate (Price Shock Cliff)
bucket_order = ["< ₹500", "₹500 - ₹798", "₹799 - ₹1,999", "₹2,000 - ₹4,999", "₹5,000+"]
s3_bucket = (
    s3_df.groupby("cart_value_bucket", observed=False, as_index=False)
    .agg(
        Step3_Drop_Rate=("dropped_at_s3", lambda x: round(x.mean() * 100, 2)),
        Avg_Price_Shock=("price_shock_ratio", lambda x: round(x.mean(), 2))
    )
)

fig, ax1 = plt.subplots(figsize=(10, 5))
sns.barplot(data=s3_bucket, x="cart_value_bucket", y="Step3_Drop_Rate", order=bucket_order, color="#2b5c8f", ax=ax1)
ax1.set_title("The ₹799 Free-Shipping Cliff: Step 3 Drop-Off Rate vs. Price Shock Ratio", fontsize=12, fontweight="bold")
ax1.set_xlabel("Cart Subtotal Bracket (INR)")
ax1.set_ylabel("Step 3 (Address & Delivery) Drop-Off Rate (%)", color="#2b5c8f", fontweight="bold")
ax1.set_ylim(0, s3_bucket["Step3_Drop_Rate"].max() * 1.25)

for i, row in s3_bucket.iterrows():
    ax1.text(i, row["Step3_Drop_Rate"] + 1.0, f"{row['Step3_Drop_Rate']}%", ha="center", fontsize=9.5, fontweight="bold", color="#2b5c8f")

ax2 = ax1.twinx()
ax2.plot(range(len(s3_bucket)), s3_bucket["Avg_Price_Shock"], color="#d95f02", marker="o", linewidth=2.5, label="Avg Price Shock Ratio (%)")
ax2.set_ylabel("Avg Extra Fee / Price Shock Ratio (%)", color="#d95f02", fontweight="bold")
ax2.set_ylim(0, s3_bucket["Avg_Price_Shock"].max() * 1.3)
ax2.grid(False)

plt.tight_layout()
plt.savefig(os.path.join(FIGURES_DIR, "02_price_shock_and_cart_buckets.png"))
plt.close()

# CHART 3: Heatmap of Cart Abandonment Rate (%) by Device Type & City Tier
pivot_dev_tier = df.pivot_table(index="device_type", columns="city_tier", values="is_abandoned", aggfunc=lambda x: round(x.mean() * 100, 2))
pivot_dev_tier = pivot_dev_tier[["Metro", "Tier-2", "Tier-3"]]

plt.figure(figsize=(8, 4.5))
sns.heatmap(pivot_dev_tier, annot=True, fmt=".2f", cmap="YlOrRd", cbar_kws={"label": "Abandonment Rate (%)"})
plt.title("Cart Abandonment Rate (%) by Device Channel & City Tier", fontsize=12, fontweight="bold")
plt.xlabel("City Tier")
plt.ylabel("Device Type")
plt.tight_layout()
plt.savefig(os.path.join(FIGURES_DIR, "03_device_and_city_tier_heatmap.png"))
plt.close()

# CHART 4: Top Abandonment Reasons by Lost GMV (₹ Crores)
plt.figure(figsize=(10, 5))
sns.barplot(data=reason_summary, x="Lost_GMV_Cr", y="abandonment_reason", palette="viridis", hue="abandonment_reason", legend=False)
plt.title("Revenue Leakage by Root Cause: Abandoned GMV (₹ Crores)", fontsize=12, fontweight="bold")
plt.xlabel("Abandoned GMV (₹ Crores)")
plt.ylabel("")
for i, row in reason_summary.reset_index(drop=True).iterrows():
    plt.text(row["Lost_GMV_Cr"] + 0.1, i, f"₹{row['Lost_GMV_Cr']} Cr ({row['Abandoned_Sessions']:,} carts)", va="center", fontsize=9)
plt.xlim(0, reason_summary["Lost_GMV_Cr"].max() * 1.32)
plt.tight_layout()
plt.savefig(os.path.join(FIGURES_DIR, "04_abandonment_reasons_lost_gmv.png"))
plt.close()

print("✅ Stage 4 EDA Complete! All 4 charts saved in reports/figures/.")