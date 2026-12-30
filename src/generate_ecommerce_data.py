import os
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

# Set reproducible seed
SEED = 42
np.random.seed(SEED)
random.seed(SEED)

OUTPUT_DIR = os.path.join("data", "raw")
os.makedirs(OUTPUT_DIR, exist_ok=True)

print("🚀 Generating realistic Indian E-Commerce Cart Abandonment dataset...")

# ---------------------------------------------------------
# 1. GENERATE CUSTOMERS TABLE (18,000 Customers)
# ---------------------------------------------------------
N_CUSTOMERS = 18000

CITIES_BY_TIER = {
    "Metro": [
        ("Mumbai", "Maharashtra"), ("Delhi", "Delhi"), ("Bengaluru", "Karnataka"),
        ("Hyderabad", "Telangana"), ("Chennai", "Tamil Nadu"), ("Pune", "Maharashtra"),
        ("Kolkata", "West Bengal")
    ],
    "Tier-2": [
        ("Jaipur", "Rajasthan"), ("Lucknow", "Uttar Pradesh"), ("Dehradun", "Uttarakhand"),
        ("Indore", "Madhya Pradesh"), ("Chandigarh", "Chandigarh"), ("Coimbatore", "Tamil Nadu"),
        ("Kochi", "Kerala"), ("Patna", "Bihar")
    ],
    "Tier-3": [
        ("Bareilly", "Uttar Pradesh"), ("Rampur", "Uttar Pradesh"), ("Haridwar", "Uttarakhand"),
        ("Jodhpur", "Rajasthan"), ("Siliguri", "West Bengal"), ("Udaipur", "Rajasthan"),
        ("Ranchi", "Jharkhand"), ("Gorakhpur", "Uttar Pradesh")
    ]
}

tiers = np.random.choice(["Metro", "Tier-2", "Tier-3"], size=N_CUSTOMERS, p=[0.44, 0.34, 0.22])
cities, states = [], []
for t in tiers:
    city, state = random.choice(CITIES_BY_TIER[t])
    cities.append(city)
    states.append(state)

signup_offsets = np.random.randint(1, 900, size=N_CUSTOMERS)
base_ref_date = datetime(2026, 12, 31)
signup_dates = [(base_ref_date - timedelta(days=int(d))).strftime("%Y-%m-%d") for d in signup_offsets]

segments = np.where(
    signup_offsets <= 45, "New",
    np.where(signup_offsets <= 365, "Returning", "VIP")
)
is_registered = np.where(segments == "New", np.random.choice([1, 0], size=N_CUSTOMERS, p=[0.62, 0.38]), 1)

customers_df = pd.DataFrame({
    "customer_id": [f"CUST_{100000 + i}" for i in range(N_CUSTOMERS)],
    "city": cities,
    "state": states,
    "city_tier": tiers,
    "signup_date": signup_dates,
    "customer_segment": segments,
    "is_registered": is_registered
})

# ---------------------------------------------------------
# 2. GENERATE PRODUCTS CATALOG (450 SKUs)
# ---------------------------------------------------------
N_PRODUCTS = 450

CATEGORY_CONFIG = {
    "Electronics": {
        "subs": ["Wireless Earbuds", "Smartwatches", "Power Banks", "Bluetooth Speakers", "Laptop Accessories"],
        "price_range": (1299, 14999),
        "weight_range": (0.2, 2.5),
        "cod_prob": 0.65
    },
    "Fashion & Apparel": {
        "subs": ["Men Casual Shirts", "Women Kurtis", "Running Shoes", "Denim Jeans", "Backpacks"],
        "price_range": (499, 3499),
        "weight_range": (0.3, 1.4),
        "cod_prob": 0.92
    },
    "Beauty & Personal Care": {
        "subs": ["Sunscreen & Skincare", "Hair Serum", "Perfumes", "Grooming Kits", "Face Wash"],
        "price_range": (249, 1899),
        "weight_range": (0.1, 0.8),
        "cod_prob": 0.95
    },
    "Home & Kitchen": {
        "subs": ["Air Fryers", "Bedsheets", "Mixer Grinders", "Storage Containers", "LED Lamps"],
        "price_range": (599, 6999),
        "weight_range": (0.5, 4.5),
        "cod_prob": 0.78
    },
    "Daily Groceries": {
        "subs": ["Dry Fruits & Nuts", "Cold Pressed Oils", "Tea & Coffee", "Protein Snacks", "Organic Staples"],
        "price_range": (199, 1499),
        "weight_range": (0.4, 3.0),
        "cod_prob": 0.96
    }
}

cat_names = list(CATEGORY_CONFIG.keys())
prod_cats = np.random.choice(cat_names, size=N_PRODUCTS, p=[0.20, 0.28, 0.20, 0.17, 0.15])

prod_rows = []
for i, cat in enumerate(prod_cats):
    cfg = CATEGORY_CONFIG[cat]
    sub = random.choice(cfg["subs"])
    raw_price = np.random.randint(cfg["price_range"][0], cfg["price_range"][1])
    # Realistic Indian psychological pricing (.99 / ending in 9)
    unit_price = int(round(raw_price / 10.0) * 10 - 1)
    unit_price = max(149, unit_price)
    weight = round(np.random.uniform(*cfg["weight_range"]), 2)
    cod_ok = int(np.random.rand() < cfg["cod_prob"])
    prod_rows.append({
        "product_id": f"PROD_{2000 + i}",
        "product_name": f"{sub} - Model {100 + i}",
        "category": cat,
        "sub_category": sub,
        "unit_price": unit_price,
        "weight_kg": weight,
        "is_cod_eligible": cod_ok
    })

products_df = pd.DataFrame(prod_rows)

# ---------------------------------------------------------
# 3. GENERATE SESSIONS, CART ITEMS & CHECKOUT FUNNEL (55,000 Sessions)
# ---------------------------------------------------------
N_SESSIONS = 55000
start_period = datetime(2026, 7, 1, 0, 0, 0)

# Hour-of-day weights (peak evening 19-22, late night browsing 23-01)
hour_weights = np.array([
    0.025, 0.015, 0.008, 0.005, 0.005, 0.008,
    0.015, 0.025, 0.035, 0.045, 0.055, 0.060,
    0.062, 0.058, 0.052, 0.050, 0.052, 0.058,
    0.068, 0.078, 0.085, 0.078, 0.048, 0.035
])
hour_weights = hour_weights / hour_weights.sum()

cust_indices = np.random.randint(0, N_CUSTOMERS, size=N_SESSIONS)
sampled_custs = customers_df.iloc[cust_indices].reset_index(drop=True)

devices = np.random.choice(
    ["Mobile App", "Mobile Web", "Desktop"],
    size=N_SESSIONS,
    p=[0.52, 0.28, 0.20]  # ~80% mobile traffic matching Indian e-commerce
)
sources = np.random.choice(
    ["Organic Search", "Instagram/Meta Ads", "Google Ads", "Direct", "WhatsApp/Email Push"],
    size=N_SESSIONS,
    p=[0.28, 0.26, 0.20, 0.16, 0.10]
)

# Pre-sample cart items cleanly for speed
prod_ids = products_df["product_id"].values
prod_prices = products_df["unit_price"].values
prod_cats_arr = products_df["category"].values
prod_cod_arr = products_df["is_cod_eligible"].values

session_records = []
cart_item_records = []
cart_item_counter = 1

for s_idx in range(N_SESSIONS):
    session_id = f"SESS_{500000 + s_idx}"
    cust = sampled_custs.iloc[s_idx]
    device = devices[s_idx]
    source = sources[s_idx]

    day_offset = int(np.random.randint(0, 184))
    hour_val = int(np.random.choice(np.arange(24), p=hour_weights))
    minute_val = int(np.random.randint(0, 60))
    sec_val = int(np.random.randint(0, 60))
    step1_ts = start_period + timedelta(days=day_offset, hours=hour_val, minutes=minute_val, seconds=sec_val)

    # Sample 1 to 4 products in cart
    n_items = int(np.random.choice([1, 2, 3, 4], p=[0.54, 0.28, 0.12, 0.06]))
    chosen_p_idxs = np.random.choice(N_PRODUCTS, size=n_items, replace=False)

    cart_subtotal = 0.0
    total_qty = 0
    best_item_val = -1.0
    primary_category = ""
    all_cod_eligible = True

    for p_i in chosen_p_idxs:
        qty = int(np.random.choice([1, 2, 3], p=[0.80, 0.16, 0.04]))
        u_price = float(prod_prices[p_i])
        line_total = round(u_price * qty, 2)
        cart_subtotal += line_total
        total_qty += qty
        if line_total > best_item_val:
            best_item_val = line_total
            primary_category = prod_cats_arr[p_i]
        if prod_cod_arr[p_i] == 0:
            all_cod_eligible = False

        cart_item_records.append({
            "cart_item_id": f"ITEM_{cart_item_counter}",
            "session_id": session_id,
            "product_id": prod_ids[p_i],
            "quantity": qty,
            "unit_price": u_price,
            "item_total": line_total
        })
        cart_item_counter += 1

    cart_subtotal = round(cart_subtotal, 2)

    # Coupon / discount logic
    has_coupon = np.random.rand() < (0.28 if cust["customer_segment"] in ["Returning", "VIP"] else 0.18)
    discount_amount = round(cart_subtotal * np.random.choice([0.05, 0.10, 0.15]), 2) if has_coupon else 0.0
    net_cart_value = max(99.0, round(cart_subtotal - discount_amount, 2))

    # Shipping & platform fees (Free delivery >= Rs 799)
    shipping_fee = 0.0 if net_cart_value >= 799 else 79.0
    platform_fee = 20.0 if net_cart_value < 1500 else 10.0

    # Delivery ETA based on city tier
    if cust["city_tier"] == "Metro":
        eta_days = int(np.random.choice([1, 2, 3], p=[0.35, 0.45, 0.20]))
    elif cust["city_tier"] == "Tier-2":
        eta_days = int(np.random.choice([2, 3, 4, 5], p=[0.20, 0.40, 0.25, 0.15]))
    else:
        eta_days = int(np.random.choice([4, 5, 6, 7, 8], p=[0.15, 0.30, 0.25, 0.20, 0.10]))

    # -----------------------------------------------------
    # FUNNEL PROGRESSION PROBABILITIES (Injected Business Rules)
    # -----------------------------------------------------
    # Step 1 -> Step 2 (Cart Viewed -> Login/Guest Verified)
    p_step2 = 0.74
    if hour_val in [23, 0, 1, 2]:  # Hypothesis 5: Late-night casual browsing
        p_step2 -= 0.14
    if source == "Instagram/Meta Ads":
        p_step2 -= 0.05
    if cust["customer_segment"] == "VIP":
        p_step2 += 0.08

    reached_step2 = int(np.random.rand() < np.clip(p_step2, 0.25, 0.95))

    # Step 2 -> Step 3 (Login -> Address & Delivery Selected)
    reached_step3 = 0
    if reached_step2:
        p_step3 = 0.80
        if device == "Mobile Web" and cust["is_registered"] == 0:  # Hypothesis 2: Forced login friction on Mobile Web
            p_step3 -= 0.22
        elif device == "Mobile Web":
            p_step3 -= 0.09
        if cust["customer_segment"] == "New":
            p_step3 -= 0.06
        reached_step3 = int(np.random.rand() < np.clip(p_step3, 0.25, 0.96))

    # Step 3 -> Step 4 (Address & Delivery -> Payment Initiated)
    reached_step4 = 0
    cod_blocked = (cust["city_tier"] == "Tier-3" and net_cart_value > 3000) or (not all_cod_eligible)
    if reached_step3:
        p_step4 = 0.76
        price_shock_ratio = (shipping_fee + platform_fee) / max(cart_subtotal, 1.0)
        if price_shock_ratio > 0.12:  # Hypothesis 1: High price shock on small carts
            p_step4 -= 0.24
        if eta_days >= 6:  # Hypothesis 3: Slow delivery ETA in Tier-3
            p_step4 -= 0.15
        if cod_blocked and cust["city_tier"] == "Tier-3":
            p_step4 -= 0.10
        reached_step4 = int(np.random.rand() < np.clip(p_step4, 0.20, 0.95))

    # Step 4 -> Step 5 (Payment Initiated -> Order Completed)
    reached_step5 = 0
    payment_method = None
    payment_status = "Not Initiated"

    if reached_step4:
        if cod_blocked:
            pm_choices = ["UPI", "Credit Card", "Debit Card", "NetBanking", "BNPL"]
            pm_probs = [0.58, 0.20, 0.11, 0.06, 0.05]
        else:
            pm_choices = ["UPI", "COD", "Credit Card", "Debit Card", "NetBanking", "BNPL"]
            pm_probs = [0.48, 0.26, 0.12, 0.07, 0.04, 0.03]

        payment_method = str(np.random.choice(pm_choices, p=pm_probs))

        p_step5 = 0.86
        # Hypothesis 4: High-ticket Electronics/Home UPI & Card gateway declines
        if payment_method == "UPI" and net_cart_value > 5000:
            p_step5 -= 0.18
        elif payment_method == "UPI":
            p_step5 -= 0.08
        elif payment_method in ["Credit Card", "Debit Card"] and primary_category == "Electronics":
            p_step5 -= 0.12
        elif payment_method == "NetBanking":
            p_step5 -= 0.14
        elif payment_method == "COD":
            p_step5 += 0.06

        if device == "Mobile Web":
            p_step5 -= 0.05

        reached_step5 = int(np.random.rand() < np.clip(p_step5, 0.35, 0.97))
        payment_status = "Success" if reached_step5 else "Failed"

    # Generate realistic step timestamps
    step2_ts = (step1_ts + timedelta(seconds=int(np.random.randint(25, 240)))).strftime("%Y-%m-%d %H:%M:%S") if reached_step2 else None
    step3_ts = (datetime.strptime(step2_ts, "%Y-%m-%d %H:%M:%S") + timedelta(seconds=int(np.random.randint(30, 300)))).strftime("%Y-%m-%d %H:%M:%S") if reached_step3 else None
    step4_ts = (datetime.strptime(step3_ts, "%Y-%m-%d %H:%M:%S") + timedelta(seconds=int(np.random.randint(20, 240)))).strftime("%Y-%m-%d %H:%M:%S") if reached_step4 else None
    step5_ts = (datetime.strptime(step4_ts, "%Y-%m-%d %H:%M:%S") + timedelta(seconds=int(np.random.randint(15, 180)))).strftime("%Y-%m-%d %H:%M:%S") if reached_step5 else None

    # Determine abandonment reason code
    if reached_step5:
        reason = "Completed"
    elif not reached_step2:
        reason = "Window Shopping / Browsing" if hour_val in [23, 0, 1, 2] else "Cart Comparison / Exit"
    elif not reached_step3:
        reason = "Forced Account Login" if (device == "Mobile Web" and cust["is_registered"] == 0) else "Form / OTP Friction"
    elif not reached_step4:
        if (shipping_fee + platform_fee) / max(cart_subtotal, 1.0) > 0.12:
            reason = "Unexpected Shipping & Fees"
        elif eta_days >= 6:
            reason = "Slow Delivery ETA"
        elif cod_blocked:
            reason = "COD Unavailable"
        else:
            reason = "Coupon / Total Price Hesitation"
    else:
        if payment_method == "UPI":
            reason = "UPI Timeout / Bank Decline"
        elif payment_method in ["Credit Card", "Debit Card"]:
            reason = "Card Authorization Failed"
        else:
            reason = "Payment Gateway Error"

    session_records.append({
        "session_id": session_id,
        "customer_id": cust["customer_id"],
        "session_date": step1_ts.strftime("%Y-%m-%d"),
        "device_type": device,
        "traffic_source": source,
        "primary_category": primary_category,
        "total_items": total_qty,
        "cart_subtotal": cart_subtotal,
        "discount_amount": discount_amount,
        "shipping_fee": shipping_fee,
        "platform_fee": platform_fee,
        "delivery_eta_days": eta_days,
        "step_1_cart": 1,
        "step_2_login": reached_step2,
        "step_3_address": reached_step3,
        "step_4_payment": reached_step4,
        "step_5_order": reached_step5,
        "step_1_ts": step1_ts.strftime("%Y-%m-%d %H:%M:%S"),
        "step_2_ts": step2_ts,
        "step_3_ts": step3_ts,
        "step_4_ts": step4_ts,
        "step_5_ts": step5_ts,
        "payment_method": payment_method,
        "payment_status": payment_status,
        "abandonment_reason": reason
    })

sessions_df = pd.DataFrame(session_records)
cart_items_df = pd.DataFrame(cart_item_records)

# ---------------------------------------------------------
# 4. INJECT REALISTIC DIRTY DATA (FOR STAGE 3 DATA CLEANING)
# ---------------------------------------------------------
print("🧪 Injecting realistic data quality issues for Stage 3 cleaning...")

# 4a. Duplicate 820 random sessions (~1.5% duplicate logs)
dup_sessions = sessions_df.sample(n=820, random_state=SEED)
sessions_df = pd.concat([sessions_df, dup_sessions], ignore_index=True)

# 4b. Inconsistent device_type labels
dirty_device_map = {
    "Mobile Web": ["mobile_web", "M-Web", "Mobile Web "],
    "Mobile App": ["Android App", "iOS App", "mobile_app"],
    "Desktop": ["desktop", "Desktop Web"]
}
mask_dirty_dev = np.random.rand(len(sessions_df)) < 0.06
for idx in sessions_df[mask_dirty_dev].index:
    orig = sessions_df.at[idx, "device_type"]
    sessions_df.at[idx, "device_type"] = random.choice(dirty_device_map[orig])

# 4c. Missing values (NULLs) in traffic_source, delivery_eta_days, and customers.city_tier
sessions_df.loc[sessions_df.sample(frac=0.018, random_state=SEED).index, "traffic_source"] = np.nan
sessions_df.loc[sessions_df.sample(frac=0.012, random_state=SEED + 1).index, "delivery_eta_days"] = np.nan
customers_df.loc[customers_df.sample(frac=0.015, random_state=SEED + 2).index, "city_tier"] = np.nan

# 4d. Negative shipping fee glitch & zero-quantity cart item rows
neg_ship_idxs = sessions_df.sample(n=95, random_state=SEED + 3).index
sessions_df.loc[neg_ship_idxs, "shipping_fee"] = -79.0

zero_qty_idxs = cart_items_df.sample(n=110, random_state=SEED + 4).index
cart_items_df.loc[zero_qty_idxs, "quantity"] = 0
cart_items_df.loc[zero_qty_idxs, "item_total"] = 0.0

# 4e. Client clock-drift timestamp inversion (step_3_ts earlier than step_2_ts)
valid_s3 = sessions_df[sessions_df["step_3_ts"].notna()].sample(n=60, random_state=SEED + 5).index
for idx in valid_s3:
    s2_dt = datetime.strptime(sessions_df.at[idx, "step_2_ts"], "%Y-%m-%d %H:%M:%S")
    sessions_df.at[idx, "step_3_ts"] = (s2_dt - timedelta(seconds=45)).strftime("%Y-%m-%d %H:%M:%S")

# Shuffle sessions so duplicates aren't all at the bottom
sessions_df = sessions_df.sample(frac=1.0, random_state=SEED).reset_index(drop=True)

# ---------------------------------------------------------
# 5. SAVE RAW CSV FILES & PRINT VALIDATION SUMMARY
# ---------------------------------------------------------
customers_df.to_csv(os.path.join(OUTPUT_DIR, "customers.csv"), index=False)
products_df.to_csv(os.path.join(OUTPUT_DIR, "products.csv"), index=False)
sessions_df.to_csv(os.path.join(OUTPUT_DIR, "sessions_funnel.csv"), index=False)
cart_items_df.to_csv(os.path.join(OUTPUT_DIR, "cart_items.csv"), index=False)

raw_car = (1 - sessions_df["step_5_order"].mean()) * 100
print("\n✅ Raw dataset generated successfully in data/raw/:")
print(f"   • customers.csv       : {len(customers_df):,} rows")
print(f"   • products.csv        : {len(products_df):,} rows")
print(f"   • sessions_funnel.csv : {len(sessions_df):,} rows (Raw Cart Abandonment Rate: {raw_car:.2f}%)")
print(f"   • cart_items.csv      : {len(cart_items_df):,} rows")