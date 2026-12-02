# Module 04, 01 · Why Spark and Distributed Processing
# Every runnable example from the topic, in order.
# Run:  python 01_why_spark_and_distributed_processing.py

from xyz_spark import get_spark, load_tables

spark = get_spark()
print("Master:  ", spark.sparkContext.master)
print("App name:", spark.sparkContext.appName)
print("Default parallelism:", spark.sparkContext.defaultParallelism)

tables = load_tables(spark)

for name, frame in tables.items():
    print(f"{name:<18} {frame.count():>6} rows   {len(frame.columns)} columns")

from pyspark.sql import functions as F

revenue = (
    tables["orders"]
    .where(F.col("status") == "completed")
    .join(tables["order_items"], "order_id")
    .join(tables["customers"], "customer_id")
    .groupBy("region")
    .agg(F.round(F.sum(F.col("quantity") * F.col("unit_price")), 1).alias("revenue"))
    .orderBy("region")
)

revenue.show()

revenue_sql = spark.sql("""
    SELECT c.region,
           ROUND(SUM(oi.quantity * oi.unit_price), 1) AS revenue
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    JOIN customers   AS c  ON c.customer_id = o.customer_id
    WHERE o.status = 'completed'
    GROUP BY c.region
    ORDER BY c.region
""")

revenue_sql.show()
print("Same answer:", revenue.collect() == revenue_sql.collect())
