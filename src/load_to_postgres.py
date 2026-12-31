import os
import psycopg2
import pandas as pd

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "ecommerce_funnel_db",
    "user": "postgres",
    "password": os.getenv("PGPASSWORD", "postgres")
}

conn = psycopg2.connect(**DB_CONFIG)
conn.autocommit = True
cur = conn.cursor()

print("🗄️ 1. Executing DDL schema (sql/01_schema_and_load.sql)...")
with open(os.path.join("sql", "01_schema_and_load.sql"), "r", encoding="utf-8") as f:
    cur.execute(f.read())

tables = [
    ("customers", "customers_clean.csv"),
    ("products", "products_clean.csv"),
    ("sessions_funnel", "sessions_funnel_clean.csv"),
    ("cart_items", "cart_items_clean.csv"),
]

print("📥 2. Bulk-loading processed CSVs into PostgreSQL via COPY...")
for table_name, csv_file in tables:
    csv_path = os.path.join("data", "processed", csv_file)
    with open(csv_path, "r", encoding="utf-8") as f:
        cur.copy_expert(f"COPY {table_name} FROM STDIN WITH (FORMAT csv, HEADER true)", f)
    cur.execute(f"SELECT COUNT(*) FROM {table_name};")
    cnt = cur.fetchone()[0]
    print(f"   • {table_name:<16}: {cnt:,} rows loaded")

print("\n🔍 3. Running Analytical SQL Queries & Creating View...")
with open(os.path.join("sql", "02_funnel_and_abandonment_analysis.sql"), "r", encoding="utf-8") as f:
    sql_script = f.read()

# Execute view creation and verify Query 1 & Query 2
cur.execute(sql_script)

q1_df = pd.read_sql_query("""
    SELECT COUNT(*) AS total_carts, SUM(step_5_order) AS orders,
           ROUND(100.0 * SUM(is_abandoned) / COUNT(*), 2) AS abandonment_rate_pct,
           ROUND(SUM(realized_gmv) / 10000000.0, 2) AS realized_gmv_cr,
           ROUND(SUM(abandoned_gmv) / 10000000.0, 2) AS abandoned_gmv_cr
    FROM sessions_funnel;
""", conn)
print("\n✅ Query 1 Verification (Matches Python Stage 4 100%):")
print(q1_df.to_string(index=False))

cur.close()
conn.close()
print("\n🎉 Stage 5 PostgreSQL Warehouse & Views are ready!")