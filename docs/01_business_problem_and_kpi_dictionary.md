# Stage 1: Business Problem Understanding, Scope & KPI Dictionary
**Project Title:** End-to-End E-Commerce Cart Abandonment & Checkout Funnel Analysis  
**Business Entity:** UrbanKart India (Multi-Category B2C E-Commerce Marketplace)  
**Domain:** Retail & E-Commerce (Indian Market — INR ₹)  
**Role Context:** Product & Growth Data Analyst  
**Tech Stack:** Python (Pandas, NumPy, SciPy, Matplotlib/Seaborn), PostgreSQL, Power BI, GenAI (Automated Friction Summarizer / Text-to-SQL Assistant)

---

## 1. Executive Summary & Problem Statement

### 1.1 Company Context
**UrbanKart India** is a pan-India B2C online marketplace operating across Metro, Tier-2, and Tier-3 cities. It sells products across five core verticals—**Electronics, Fashion & Apparel, Beauty & Personal Care, Home & Kitchen, and Daily Groceries**—through three channels (**Android/iOS Mobile App, Mobile Web, and Desktop Web**) and supports five payment modes (**UPI, Credit/Debit Card, NetBanking, Cash on Delivery [COD], and Buy Now Pay Later [BNPL]**).

### 1.2 Industry Context & Why This Matters
Across global e-commerce benchmarks compiled from 50 studies by the Baymard Institute, the average documented cart abandonment rate stands at **70.22%**—meaning roughly 7 out of 10 shoppers who add items to a cart leave without completing payment. Mobile devices typically experience abandonment rates around **80%** compared to roughly **69%** on desktop.

While approximately **43%** of abandoners are simply window-shopping or comparing prices, the remaining **~57%** possess genuine purchase intent and exit due to **preventable checkout friction**. For UrbanKart India, high checkout abandonment creates three direct financial drains:
1. **Wasted Customer Acquisition Cost (CAC):** Marketing spend used to bring high-intent users to the `Add to Cart` stage yields zero Gross Merchandise Value (GMV) when users drop off mid-checkout.
2. **Direct Revenue Leakage (Abandoned GMV):** High-ticket baskets (especially in Electronics and Home & Kitchen) stall at delivery fee surprises, long ETAs, or UPI/card gateway timeouts.
3. **High-ROI Optimization Opportunity:** Improving checkout UX and payment reliability increases conversion across *existing* traffic without spending additional ad budget.

### 1.3 Core Business Question
> *"Where in the checkout flow are customers dropping off the most, which customer segments, devices, product categories, and friction points drive the highest revenue loss (Abandoned GMV), and what specific actions should the Product, Payments, and Growth teams prioritize first?"*

---

## 2. Business Objectives

1. **Funnel Leakage Mapping:** Measure session volume, step-to-step conversion rates, and drop-off percentages across all 5 stages of the checkout funnel.
2. **Friction & Root-Cause Attribution:** Quantify how much abandonment is driven by extra cost surprises (shipping + platform/GST fees), forced account login, slow delivery estimates, coupon failures, or payment gateway declines.
3. **Multi-Dimensional Segmentation:** Compare checkout behavior across **Devices** (Mobile App, Mobile Web, Desktop), **City Tiers** (Metro, Tier-2, Tier-3), **Customer Types** (New vs. Returning), **Product Categories**, and **Time Windows** (hour of day / day of week).
4. **Revenue Loss Quantification:** Calculate exact **Abandoned GMV (₹)** per funnel step, category, and failure reason to separate high-volume/low-value drop-offs from high-revenue bottlenecks.
5. **Conversion Recovery Simulation:** Model realistic GMV recovery scenarios (e.g., reducing Step 3 shipping drop-off or Step 4 UPI failure rate by 10%–20%) to guide engineering and product sprint prioritization.

---

## 3. Stakeholders & Decision Matrix

| Stakeholder Team | Core Questions They Need Answered | Decisions Driven by This Analysis |
| :--- | :--- | :--- |
| **Product & UX Design** | Which checkout step has the sharpest drop-off? Is Mobile Web lagging behind the Mobile App? | Enabling Guest Checkout, simplifying address forms, displaying total landed cost earlier in the cart. |
| **Payments Engineering** | Which payment mode (UPI, Cards, NetBanking, COD) has the highest failure rate? Are failures clustered by device or bank? | Adding backup UPI payment gateways, fixing intent-app timeouts, adjusting COD eligibility rules. |
| **Growth & Marketing** | Which abandoned carts hold the highest recoverable GMV, and when do users abandon? | Triggering automated WhatsApp/SMS/email nudges within 1 hour, offering targeted free-shipping thresholds. |
| **Category & Logistics** | Which categories and Tier-2/Tier-3 pin codes abandon due to delivery ETAs or high shipping fees? | Revising minimum cart value for free delivery, partnering with faster regional couriers. |

---

## 4. Checkout Funnel Architecture & Counting Rules

To prevent double-counting or ambiguous metrics across Python, SQL, and Power BI, all datasets and queries strictly enforce the following funnel structure and edge-case rules.

### 4.1 Sequential 5-Step Checkout Funnel
1. **`Step 1: Cart Viewed`** — User adds $\ge 1$ item to the basket and opens the cart summary screen. *(Entry point of the checkout funnel).*
2. **`Step 2: Login / Guest Verified`** — User authenticates via mobile OTP/password or proceeds via Guest Checkout.
3. **`Step 3: Address & Delivery Selected`** — User enters/confirms delivery pin code and views exact shipping fee, platform/GST charges, COD availability, and estimated delivery date (ETA).
4. **`Step 4: Payment Initiated`** — User chooses a payment method (`UPI`, `Credit Card`, `Debit Card`, `NetBanking`, `COD`, `BNPL`) and clicks *Pay Now / Place Order*.
5. **`Step 5: Order Completed`** — Payment is authorized (or COD order is confirmed) and a valid `order_id` is generated.

### 4.2 Analytical Grain & Edge-Case Rules
* **Primary Grain:** `1 row = 1 unique shopping session (session_id)` in which a cart was created (`Step 1` reached).
* **Session Timeout Rule:** A checkout session is classified as **Abandoned** if the user reaches `Step 1` and fails to reach `Step 5` within **30 minutes** of last activity (matching industry session-window standards).
* **Funnel Progression Rule:** Steps are evaluated sequentially (`Step 1 -> Step 2 -> Step 3 -> Step 4 -> Step 5`). A session's `max_step_reached` identifies the exact step where the user exited.
* **Abandoned GMV Valuation Rule:** Lost revenue is calculated using **`cart_subtotal`** (sum of `unit_price * quantity` before shipping fees and taxes) so lost merchandise value is never artificially inflated by uncollected delivery charges.
* **Multi-Item Cart Category Rule:** Each session tracks total item count (`total_items`), distinct categories, and a **`primary_category`** (the category contributing the highest ₹ value to that cart) for clean category-level slicing.

---

## 5. Complete KPI Dictionary

All KPIs below will be implemented identically in SQL views, Python validation notebooks, and Power BI DAX measures.

| KPI Name | Business Definition | Exact Mathematical Formula | Benchmark / Target Direction |
| :--- | :--- | :--- | :--- |
| **Total Carts Created** | Total unique sessions that reached Step 1 (`Cart Viewed`). | $\text{COUNT}(\text{DISTINCT } \text{session\_id})$ | Volume baseline |
| **Completed Orders** | Total unique sessions that reached Step 5 (`Order Completed`). | $\text{COUNT}(\text{DISTINCT } \text{session\_id}_{\text{order\_completed}=1})$ | Higher is better |
| **Abandoned Carts** | Total unique sessions that created a cart but did not complete an order. | $\text{Total Carts Created} - \text{Completed Orders}$ | Lower is better |
| **Cart Abandonment Rate (CAR)** | Percentage of created carts that ended without a completed order. | $\frac{\text{Abandoned Carts}}{\text{Total Carts Created}} \times 100$ | Lower is better (Industry benchmark: ~70.2%) |
| **Checkout Conversion Rate** | Percentage of created carts that successfully converted into orders. | $\frac{\text{Completed Orders}}{\text{Total Carts Created}} \times 100$ | Higher is better |
| **Step-to-Step Conversion Rate** | Percentage of users at Step $N$ who successfully advance to Step $N+1$. | $\frac{\text{Sessions Reaching Step } N+1}{\text{Sessions Reaching Step } N} \times 100$ | Higher is better |
| **Step Drop-Off Rate** | Percentage of users entering Step $N$ who exit at Step $N$ before reaching Step $N+1$. | $\frac{\text{Sessions at Step } N - \text{Sessions at Step } N+1}{\text{Sessions at Step } N} \times 100$ | Lower is better (identifies bottleneck) |
| **Overall Funnel Share Lost at Step $N$** | Share of all abandoned carts attributable to a specific step. | $\frac{\text{Sessions Dropped at Step } N}{\text{Total Abandoned Carts}} \times 100$ | Diagnostic mix metric |
| **Total Gross Cart Value (₹)** | Combined merchandise subtotal of all carts created. | $\sum \text{cart\_subtotal}$ | Volume baseline |
| **Realized GMV / Revenue (₹)** | Total merchandise value from completed orders. | $\sum \text{cart\_subtotal}_{\text{completed}}$ | Higher is better |
| **Abandoned GMV / Lost Revenue (₹)** | Total merchandise value left behind in uncompleted carts. | $\sum \text{cart\_subtotal}_{\text{abandoned}}$ | Lower is better |
| **Average Order Value (AOV) (₹)** | Mean merchandise value per completed order. | $\frac{\text{Realized GMV}}{\text{Completed Orders}}$ | Higher is better |
| **Average Abandoned Cart Value (₹)** | Mean merchandise value per abandoned cart. | $\frac{\text{Abandoned GMV}}{\text{Abandoned Carts}}$ | Diagnostic metric |
| **Price Shock Ratio (%)** | Extra charges (shipping + platform/packaging fee + GST surcharge) as a % of cart subtotal revealed at Step 3. | $\frac{\text{shipping\_fee} + \text{extra\_fees}}{\text{cart\_subtotal}} \times 100$ | Lower is better (>12% flags high shock) |
| **Payment Failure Rate (%)** | Percentage of Step 4 payment attempts that failed due to gateway, UPI, or card declines. | $\frac{\text{Failed Payment Sessions}}{\text{Sessions Reaching Step 4}} \times 100$ | Lower is better |
| **Simulated Recovered GMV (₹)** | Estimated additional revenue gained if drop-off at a target step is reduced by $r\%$. | $\text{Abandoned GMV}_{\text{step}} \times r\%$ | Target impact metric |

---

## 6. Testable Business Hypotheses (Analytical Roadmap for Stages 4 & 5)

Before generating or analyzing data, five concrete business hypotheses are defined to guide Exploratory Data Analysis (Python) and Funnel Querying (SQL):

* **Hypothesis 1 (Unexpected Cost / Price Shock at Step 3):**  
  *Premise:* Carts with a subtotal below **₹799** incur a flat ₹79 shipping fee + ₹20 platform fee, pushing the **Price Shock Ratio above 12%**.  
  *Expected Outcome:* Step 3 (`Address & Delivery`) drop-off rate for carts under ₹799 will be at least **1.5x higher** than carts above ₹799 (which qualify for free delivery).

* **Hypothesis 2 (Mobile Web UX & Login Friction at Step 2):**  
  *Premise:* Shoppers arriving via social/search links on **Mobile Web** face forced OTP login prompts and slower page loads compared to logged-in **Mobile App** users.  
  *Expected Outcome:* Mobile Web will exhibit the highest overall Cart Abandonment Rate (>78%), with a sharp spike at Step 2 (`Login / Guest Verified`).

* **Hypothesis 3 (Tier-3 Delivery ETA & COD Friction at Step 3):**  
  *Premise:* Customers in **Tier-3 cities** face longer estimated delivery windows (5–8 days) and restricted Cash-on-Delivery (COD) on orders above ₹3,000.  
  *Expected Outcome:* Tier-3 sessions will show significantly higher abandonment at Step 3 than Metro sessions, particularly when `delivery_eta_days >= 5`.

* **Hypothesis 4 (Payment Gateway & UPI Timeouts on High-Ticket Orders at Step 4):**  
  *Premise:* While Step 3 may lose the highest *count* of low-value carts, Step 4 (`Payment Initiated`) loses the highest *₹ value (Abandoned GMV)* due to UPI transaction limits/timeouts and Credit Card declines on **Electronics** and **Home & Kitchen** orders.  
  *Expected Outcome:* Step 4 will represent the #1 source of Lost GMV despite having fewer dropped sessions than Step 3.

* **Hypothesis 5 (Late-Night Window Shopping vs. High-Intent Evening Buyers):**  
  *Premise:* Sessions between **11:00 PM and 2:00 AM** reflect casual browsing, whereas **7:00 PM – 10:00 PM** reflects high-intent shopping.  
  *Expected Outcome:* Late-night sessions will drop disproportionately at Step 1 (`Cart Viewed`) without entering checkout, while evening sessions progress deeper into Steps 3–4.

---

## 7. Planned Relational Data Schema (Blueprint for Stage 2)

To mirror a real production e-commerce data warehouse (and showcase `JOIN`, `CTE`, and `Window Function` skills in Stage 5), the dataset will be structured into **4 normalized relational tables**:

1. **`customers` (`customer_id`)**: User demographics, `city_tier` (Metro, Tier-2, Tier-3), `state`, `account_age_days`, `customer_segment` (New, Returning, VIP), `is_registered`.
2. **`products` (`product_id`)**: Catalog metadata including `product_name`, `category`, `sub_category`, `unit_price`, `weight_kg`, `is_cod_eligible`.
3. **`sessions_funnel` (`session_id`)**: Core checkout funnel table capturing `customer_id`, `session_timestamp`, `device_type`, `traffic_source`, `step_1_cart`, `step_2_login`, `step_3_address`, `step_4_payment`, `step_5_order`, `cart_subtotal`, `shipping_fee`, `platform_fee`, `discount_amount`, `delivery_eta_days`, `payment_method`, `payment_status`, and `abandonment_reason_code`.
4. **`cart_items` (`cart_item_id`)**: Line-item table linking `session_id` and `product_id` with `quantity` and `item_total` (allowing multi-item basket analysis).

---

## 8. Scope Boundaries (In-Scope vs. Out-of-Scope)

* **In-Scope:**
  * End-to-end 5-step checkout funnel analysis across 50,000+ realistic e-commerce sessions.
  * Data cleaning & anomaly handling (duplicate session events, negative/null prices, timestamp mismatches, inconsistent device labels).
  * Statistical hypothesis testing (Chi-square tests for categorical drop-offs, Mann-Whitney U / t-tests for cart values & price shock ratios).
  * PostgreSQL analytical queries (funnel conversion, cohort/segment splits, rolling trends, lost GMV ranking).
  * Interactive 3-page Power BI dashboard with What-If recovery sliders.
  * Practical GenAI module for automated weekly executive summaries and natural-language funnel querying.
* **Out-of-Scope:**
  * Post-purchase returns, RTO (Return to Origin) logistics, and refund accounting.
  * Paid marketing channel ad-spend attribution (ROAS/CAC modeling).
  * Real-time streaming ingestion pipelines (Kafka/Spark).

---

## 9. Stage 1 Completion & Sign-Off Checklist

- [x] Project folder architecture initialized (`docs/`, `data/raw/`, `data/processed/`, `notebooks/`, `sql/`, `powerbi/`, `genai_assistant/`).
- [x] Business context, stakeholders, and core problem statement documented.
- [x] 5-step checkout funnel and edge-case counting rules locked.
- [x] 16 standardized KPIs with exact mathematical formulas defined.
- [x] 5 testable business hypotheses formulated.
- [x] 4-table relational warehouse schema blueprinted for Stage 2.
- [ ] Saved as `docs/01_business_problem_and_kpi_dictionary.md` and committed to GitHub.