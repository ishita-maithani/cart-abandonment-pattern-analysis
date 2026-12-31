-- ============================================================================
-- STAGE 5 (PART 1): POSTGRESQL DATA WAREHOUSE DDL & INDEXES
-- Database: ecommerce_funnel_db
-- ============================================================================

DROP TABLE IF EXISTS cart_items CASCADE;
DROP TABLE IF EXISTS sessions_funnel CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

-- 1. DIMENSION TABLE: CUSTOMERS
CREATE TABLE customers (
    customer_id      VARCHAR(20) PRIMARY KEY,
    city             VARCHAR(60) NOT NULL,
    state            VARCHAR(60) NOT NULL,
    city_tier        VARCHAR(20) NOT NULL CHECK (city_tier IN ('Metro', 'Tier-2', 'Tier-3')),
    signup_date      DATE NOT NULL,
    customer_segment VARCHAR(20) NOT NULL CHECK (customer_segment IN ('New', 'Returning', 'VIP')),
    is_registered    SMALLINT NOT NULL CHECK (is_registered IN (0, 1))
);

-- 2. DIMENSION TABLE: PRODUCTS
CREATE TABLE products (
    product_id      VARCHAR(20) PRIMARY KEY,
    product_name    VARCHAR(120) NOT NULL,
    category        VARCHAR(50) NOT NULL,
    sub_category    VARCHAR(60) NOT NULL,
    unit_price      NUMERIC(10, 2) NOT NULL CHECK (unit_price > 0),
    weight_kg       NUMERIC(6, 2) NOT NULL,
    is_cod_eligible SMALLINT NOT NULL CHECK (is_cod_eligible IN (0, 1))
);

-- 3. FACT TABLE: SESSIONS CHECKOUT FUNNEL (Grain: 1 row = 1 unique session)
CREATE TABLE sessions_funnel (
    session_id            VARCHAR(20) PRIMARY KEY,
    customer_id           VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    session_date          DATE NOT NULL,
    device_type           VARCHAR(20) NOT NULL,
    traffic_source        VARCHAR(40) NOT NULL,
    primary_category      VARCHAR(50) NOT NULL,
    total_items           INT NOT NULL CHECK (total_items > 0),
    cart_subtotal         NUMERIC(12, 2) NOT NULL CHECK (cart_subtotal >= 0),
    discount_amount       NUMERIC(10, 2) NOT NULL DEFAULT 0,
    shipping_fee          NUMERIC(10, 2) NOT NULL DEFAULT 0,
    platform_fee          NUMERIC(10, 2) NOT NULL DEFAULT 0,
    delivery_eta_days     INT NOT NULL,
    step_1_cart           SMALLINT NOT NULL CHECK (step_1_cart IN (0, 1)),
    step_2_login          SMALLINT NOT NULL CHECK (step_2_login IN (0, 1)),
    step_3_address        SMALLINT NOT NULL CHECK (step_3_address IN (0, 1)),
    step_4_payment        SMALLINT NOT NULL CHECK (step_4_payment IN (0, 1)),
    step_5_order          SMALLINT NOT NULL CHECK (step_5_order IN (0, 1)),
    step_1_ts             TIMESTAMP NOT NULL,
    step_2_ts             TIMESTAMP NULL,
    step_3_ts             TIMESTAMP NULL,
    step_4_ts             TIMESTAMP NULL,
    step_5_ts             TIMESTAMP NULL,
    payment_method        VARCHAR(30) NULL,
    payment_status        VARCHAR(30) NOT NULL,
    abandonment_reason    VARCHAR(60) NOT NULL,
    max_step_reached      SMALLINT NOT NULL,
    last_step_name        VARCHAR(40) NOT NULL,
    is_abandoned          SMALLINT NOT NULL CHECK (is_abandoned IN (0, 1)),
    realized_gmv          NUMERIC(12, 2) NOT NULL,
    abandoned_gmv         NUMERIC(12, 2) NOT NULL,
    total_extra_charges   NUMERIC(10, 2) NOT NULL,
    grand_total_payable   NUMERIC(12, 2) NOT NULL,
    price_shock_ratio     NUMERIC(6, 2) NOT NULL,
    is_high_price_shock   SMALLINT NOT NULL CHECK (is_high_price_shock IN (0, 1)),
    cart_value_bucket     VARCHAR(30) NOT NULL,
    session_hour          SMALLINT NOT NULL,
    day_of_week           VARCHAR(15) NOT NULL,
    time_of_day_band      VARCHAR(30) NOT NULL,
    checkout_duration_sec INT NOT NULL
);

-- 4. LINE-ITEM FACT TABLE: CART ITEMS (Grain: 1 row = 1 product inside a cart)
CREATE TABLE cart_items (
    cart_item_id VARCHAR(20) PRIMARY KEY,
    session_id   VARCHAR(20) NOT NULL REFERENCES sessions_funnel(session_id),
    product_id   VARCHAR(20) NOT NULL REFERENCES products(product_id),
    quantity     INT NOT NULL CHECK (quantity > 0),
    unit_price   NUMERIC(10, 2) NOT NULL,
    item_total   NUMERIC(12, 2) NOT NULL
);

-- 5. INDEXES FOR ANALYTICAL QUERY PERFORMANCE
CREATE INDEX idx_sessions_customer ON sessions_funnel(customer_id);
CREATE INDEX idx_sessions_date ON sessions_funnel(session_date);
CREATE INDEX idx_sessions_device_cat ON sessions_funnel(device_type, primary_category);
CREATE INDEX idx_cart_items_session ON cart_items(session_id);
CREATE INDEX idx_cart_items_product ON cart_items(product_id);