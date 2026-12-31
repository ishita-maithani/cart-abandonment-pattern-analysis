-- ============================================================================
-- STAGE 5 (PART 2): FUNNEL, COHORT, REVENUE LEAKAGE & RECOVERY SQL QUERIES
-- ============================================================================

-- ----------------------------------------------------------------------------
-- QUERY 1: Executive KPI Scorecard
-- Explanation: Uses PostgreSQL's FILTER (WHERE ...) clause for clean, readable
-- conditional averages without nested CASE statements.
-- ----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_carts_created,
    SUM(step_5_order) AS completed_orders,
    SUM(is_abandoned) AS abandoned_carts,
    ROUND(100.0 * SUM(is_abandoned) / COUNT(*), 2) AS cart_abandonment_rate_pct,
    ROUND(100.0 * SUM(step_5_order) / COUNT(*), 2) AS checkout_conversion_rate_pct,
    ROUND(SUM(realized_gmv) / 10000000.0, 2) AS realized_gmv_crores,
    ROUND(SUM(abandoned_gmv) / 10000000.0, 2) AS abandoned_gmv_crores,
    ROUND(AVG(cart_subtotal) FILTER (WHERE step_5_order = 1), 2) AS avg_order_value_inr,
    ROUND(AVG(cart_subtotal) FILTER (WHERE is_abandoned = 1), 2) AS avg_abandoned_cart_inr
FROM sessions_funnel;


-- ----------------------------------------------------------------------------
-- QUERY 2: 5-Step Checkout Funnel & Step-to-Step Drop-Off (CTEs + Window Functions)
-- Explanation:
--   • CTE `funnel_steps` unpivots the 5 step columns into sequential rows.
--   • FIRST_VALUE() computes overall retention relative to Step 1 (100%).
--   • LEAD() peeks at the next step's session count to compute exact step drop-off.
-- ----------------------------------------------------------------------------
WITH funnel_steps AS (
    SELECT 1 AS step_num, '1. Cart Viewed' AS step_name,
           SUM(step_1_cart) AS sessions_entered,
           SUM(cart_subtotal) FILTER (WHERE max_step_reached = 1) AS lost_gmv_inr
    FROM sessions_funnel
    UNION ALL
    SELECT 2, '2. Login / Guest Verified',
           SUM(step_2_login),
           SUM(cart_subtotal) FILTER (WHERE max_step_reached = 2)
    FROM sessions_funnel
    UNION ALL
    SELECT 3, '3. Address & Delivery Selected',
           SUM(step_3_address),
           SUM(cart_subtotal) FILTER (WHERE max_step_reached = 3)
    FROM sessions_funnel
    UNION ALL
    SELECT 4, '4. Payment Initiated',
           SUM(step_4_payment),
           SUM(cart_subtotal) FILTER (WHERE max_step_reached = 4)
    FROM sessions_funnel
    UNION ALL
    SELECT 5, '5. Order Completed',
           SUM(step_5_order),
           0
    FROM sessions_funnel
)
SELECT
    step_num,
    step_name,
    sessions_entered,
    ROUND(100.0 * sessions_entered / FIRST_VALUE(sessions_entered) OVER (ORDER BY step_num), 2) AS pct_of_initial_carts,
    COALESCE(sessions_entered - LEAD(sessions_entered) OVER (ORDER BY step_num), 0) AS sessions_dropped_here,
    COALESCE(
        ROUND(
            100.0 * (sessions_entered - LEAD(sessions_entered) OVER (ORDER BY step_num))
            / NULLIF(sessions_entered, 0),
            2
        ),
        0.00
    ) AS step_drop_off_rate_pct,
    ROUND(COALESCE(lost_gmv_inr, 0) / 10000000.0, 2) AS abandoned_gmv_crores
FROM funnel_steps
ORDER BY step_num;


-- ----------------------------------------------------------------------------
-- QUERY 3: Device Channel × City Tier Cross-Dimensional Friction
-- Explanation: Joins `sessions_funnel` with `customers` to isolate where Mobile
-- Web and Tier-3 logistics friction compound each other.
-- ----------------------------------------------------------------------------
SELECT
    s.device_type,
    c.city_tier,
    COUNT(*) AS total_carts,
    ROUND(100.0 * SUM(s.is_abandoned) / COUNT(*), 2) AS abandonment_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN s.max_step_reached = 2 THEN 1 ELSE 0 END) / NULLIF(SUM(s.step_2_login), 0), 2) AS step2_login_dropoff_pct,
    ROUND(100.0 * SUM(CASE WHEN s.max_step_reached = 3 THEN 1 ELSE 0 END) / NULLIF(SUM(s.step_3_address), 0), 2) AS step3_delivery_dropoff_pct,
    ROUND(SUM(s.abandoned_gmv) / 10000000.0, 2) AS abandoned_gmv_crores
FROM sessions_funnel s
JOIN customers c ON s.customer_id = c.customer_id
GROUP BY s.device_type, c.city_tier
ORDER BY abandonment_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- QUERY 4: The ₹799 Free-Shipping Cliff (Price Shock Impact at Step 3)
-- Explanation: Filters to sessions reaching Step 3 (`step_3_address = 1`) and
-- measures how extra shipping/platform charges trigger exit before payment.
-- ----------------------------------------------------------------------------
SELECT
    cart_value_bucket,
    COUNT(*) AS sessions_reaching_step3,
    ROUND(AVG(price_shock_ratio), 2) AS avg_price_shock_pct,
    SUM(CASE WHEN step_4_payment = 0 THEN 1 ELSE 0 END) AS dropped_at_step3,
    ROUND(100.0 * SUM(CASE WHEN step_4_payment = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS step3_dropoff_rate_pct,
    ROUND(SUM(CASE WHEN step_4_payment = 0 THEN cart_subtotal ELSE 0 END) / 10000000.0, 2) AS step3_lost_gmv_crores
FROM sessions_funnel
WHERE step_3_address = 1
GROUP BY cart_value_bucket
ORDER BY MIN(cart_subtotal);


-- ----------------------------------------------------------------------------
-- QUERY 5: Payment Gateway Failures & High-Ticket Revenue Leakage (Step 4)
-- Explanation: Uses RANK() window function to rank Payment Method × Category
-- combinations by total Lost GMV (₹ Crores).
-- ----------------------------------------------------------------------------
SELECT
    payment_method,
    primary_category,
    COUNT(*) AS payment_attempts,
    SUM(CASE WHEN step_5_order = 0 THEN 1 ELSE 0 END) AS failed_attempts,
    ROUND(100.0 * SUM(CASE WHEN step_5_order = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS payment_failure_rate_pct,
    ROUND(SUM(abandoned_gmv) / 10000000.0, 2) AS lost_gmv_crores,
    RANK() OVER (ORDER BY SUM(abandoned_gmv) DESC) AS revenue_loss_rank
FROM sessions_funnel
WHERE step_4_payment = 1
GROUP BY payment_method, primary_category
ORDER BY lost_gmv_crores DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- QUERY 6: Multi-Table Line-Item Join (Top Sub-Categories in Abandoned Carts)
-- Explanation: Joins `cart_items`, `products`, and `sessions_funnel` to see
-- which specific product sub-categories leak the most value in ₹ Lakhs.
-- ----------------------------------------------------------------------------
SELECT
    p.category,
    p.sub_category,
    COUNT(DISTINCT ci.session_id) AS carts_containing_subcat,
    SUM(ci.quantity) AS total_units_added,
    ROUND(100.0 * SUM(CASE WHEN s.is_abandoned = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS line_abandonment_rate_pct,
    ROUND(SUM(CASE WHEN s.is_abandoned = 1 THEN ci.item_total ELSE 0 END) / 100000.0, 2) AS abandoned_item_value_lakhs
FROM cart_items ci
JOIN products p ON ci.product_id = p.product_id
JOIN sessions_funnel s ON ci.session_id = s.session_id
GROUP BY p.category, p.sub_category
ORDER BY abandoned_item_value_lakhs DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- QUERY 7: Monthly Cohort & Segment Cumulative GMV Leakage (Running Total)
-- Explanation: Uses SUM(...) OVER (PARTITION BY customer_segment ORDER BY month)
-- to compute cumulative revenue lost per segment over H2 2026.
-- ----------------------------------------------------------------------------
WITH monthly_stats AS (
    SELECT
        DATE_TRUNC('month', session_date)::DATE AS cohort_month,
        c.customer_segment,
        COUNT(*) AS total_carts,
        ROUND(100.0 * SUM(s.is_abandoned) / COUNT(*), 2) AS abandonment_rate_pct,
        ROUND(SUM(s.abandoned_gmv) / 10000000.0, 2) AS abandoned_gmv_crores
    FROM sessions_funnel s
    JOIN customers c ON s.customer_id = c.customer_id
    GROUP BY DATE_TRUNC('month', session_date)::DATE, c.customer_segment
)
SELECT
    cohort_month,
    customer_segment,
    total_carts,
    abandonment_rate_pct,
    abandoned_gmv_crores,
    SUM(abandoned_gmv_crores) OVER (
        PARTITION BY customer_segment
        ORDER BY cohort_month
    ) AS cumulative_abandoned_gmv_crores
FROM monthly_stats
ORDER BY cohort_month, customer_segment;


-- ----------------------------------------------------------------------------
-- QUERY 8: Prioritized Revenue Recovery Simulation (What-If Impact)
-- Explanation: Quantifies recoverable GMV (₹ Cr) if targeted engineering/UX
-- fixes reduce abandonment by 10%, 15%, or 20% for each root cause.
-- ----------------------------------------------------------------------------
SELECT
    abandonment_reason,
    last_step_name,
    COUNT(*) AS abandoned_sessions,
    ROUND(SUM(abandoned_gmv) / 10000000.0, 2) AS current_lost_gmv_crores,
    ROUND((SUM(abandoned_gmv) * 0.10) / 10000000.0, 2) AS recovered_10pct_cr,
    ROUND((SUM(abandoned_gmv) * 0.15) / 10000000.0, 2) AS recovered_15pct_cr,
    ROUND((SUM(abandoned_gmv) * 0.20) / 10000000.0, 2) AS recovered_20pct_cr
FROM sessions_funnel
WHERE is_abandoned = 1
GROUP BY abandonment_reason, last_step_name
ORDER BY current_lost_gmv_crores DESC;


-- ----------------------------------------------------------------------------
-- ANALYTICAL VIEW FOR POWER BI & GENAI ASSISTANT
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_checkout_funnel_master AS
SELECT
    s.*,
    c.city,
    c.state,
    c.city_tier,
    c.customer_segment,
    c.is_registered
FROM sessions_funnel s
JOIN customers c ON s.customer_id = c.customer_id;