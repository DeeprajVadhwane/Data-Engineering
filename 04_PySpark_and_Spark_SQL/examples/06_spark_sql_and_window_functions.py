# Module 04, 06 · Spark SQL and Window Functions
# Every runnable example from the topic, in order.
# Run:  python 06_spark_sql_and_window_functions.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
t = load_tables(spark)       # also registers temp views: customers, products, orders, order_items, ...

print([table.name for table in spark.catalog.listTables()])

result = spark.sql("""
    SELECT status, COUNT(*) AS orders
    FROM orders
    GROUP BY status
    ORDER BY status
""")
print(type(result).__name__)
result.show()

sql_df = spark.sql("SELECT channel, COUNT(*) AS n FROM orders WHERE status = 'completed' GROUP BY channel")
api_df = t["orders"].where(F.col("status") == "completed").groupBy("channel").agg(F.count("*").alias("n"))

sql_df.explain()
print("Same rows:", sorted(sql_df.collect()) == sorted(api_df.collect()))

quarterly = spark.sql("""
    WITH line_revenue AS (
        SELECT o.order_id, o.order_date, c.region, i.quantity * i.unit_price AS amount
        FROM orders o
        JOIN order_items i ON i.order_id = o.order_id
        JOIN customers   c ON c.customer_id = o.customer_id
        WHERE o.status = 'completed'
    )
    SELECT region,
           CONCAT(YEAR(TO_DATE(order_date)), '-Q', QUARTER(TO_DATE(order_date))) AS quarter,
           ROUND(SUM(amount), 1) AS revenue
    FROM line_revenue
    GROUP BY region, quarter
    ORDER BY region, quarter
""")
quarterly.createOrReplaceTempView("quarterly")
quarterly.show(8)

growth = spark.sql("""
    SELECT region, quarter, revenue,
           LAG(revenue) OVER (PARTITION BY region ORDER BY quarter) AS previous,
           ROUND(100.0 * (revenue - LAG(revenue) OVER (PARTITION BY region ORDER BY quarter))
                 / LAG(revenue) OVER (PARTITION BY region ORDER BY quarter), 1) AS growth_pct
    FROM quarterly
    WHERE quarter IN ('2025-Q3', '2025-Q4')
    ORDER BY region, quarter
""")
growth.where("quarter = '2025-Q4'").select("region", "previous", "revenue", "growth_pct").show()

w = Window.partitionBy("region").orderBy("quarter")

growth_api = (
    quarterly.where(F.col("quarter").isin("2025-Q3", "2025-Q4"))
    .withColumn("previous", F.lag("revenue").over(w))
    .withColumn("growth_pct", F.round(100.0 * (F.col("revenue") - F.col("previous")) / F.col("previous"), 1))
    .where(F.col("quarter") == "2025-Q4")
    .select("region", "previous", "revenue", "growth_pct")
    .orderBy("region")
)
growth_api.show()

product_revenue = spark.sql("""
    SELECT p.category, p.name AS product, ROUND(SUM(i.quantity * i.unit_price), 0) AS revenue
    FROM order_items i JOIN products p ON p.product_id = i.product_id
    GROUP BY p.category, p.name
""")

wr = Window.partitionBy("category").orderBy(F.col("revenue").desc())
top2 = (product_revenue
        .withColumn("rank", F.dense_rank().over(wr))
        .where("rank <= 2")
        .orderBy("category", "rank"))
top2.show(6, truncate=False)

w_running = Window.partitionBy("region").orderBy("quarter").rowsBetween(Window.unboundedPreceding, Window.currentRow)

(quarterly
   .withColumn("running_revenue", F.round(F.sum("revenue").over(w_running), 1))
   .where("region = 'West'")
   .select("quarter", "revenue", "running_revenue")
   .show())

latest_wnd = Window.partitionBy("customer_id").orderBy(F.col("order_date").desc(), F.col("order_id").desc())

latest = (t["orders"]
          .withColumn("rn", F.row_number().over(latest_wnd))
          .where("rn = 1")
          .drop("rn"))

print("rows:", latest.count(), "| distinct customers with orders:", t["orders"].select("customer_id").distinct().count())
latest.orderBy("customer_id").select("customer_id", "order_id", "order_date").show(3)

safe = spark.sql(
    "SELECT COUNT(*) AS n FROM orders WHERE status = :status AND channel = :channel",
    args={"status": "completed", "channel": "web"},
)
safe.show()
