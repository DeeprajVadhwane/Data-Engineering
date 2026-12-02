# Module 04, 05 · Aggregations and Joins
# Every runnable example from the topic, in order.
# Run:  python 05_aggregations_and_joins.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
t = load_tables(spark)
orders, customers, items, products, returns = (
    t["orders"], t["customers"], t["order_items"], t["products"], t["returns"]
)

(orders.groupBy("status")
       .agg(F.count("*").alias("orders"),
            F.round(F.avg("shipping_fee"), 2).alias("avg_fee"),
            F.max("order_date").alias("latest"))
       .orderBy("status")
       .show())

line_revenue = items.withColumn("line_total", F.col("quantity") * F.col("unit_price"))

revenue_by_region = (
    line_revenue
    .join(orders.where(F.col("status") == "completed"), "order_id")
    .join(customers, "customer_id")
    .groupBy("region")
    .agg(F.round(F.sum("line_total"), 1).alias("revenue"))
    .orderBy("region")
)
revenue_by_region.show()

never_ordered = products.join(items, "product_id", "left_anti")
print("products never ordered:", never_ordered.count())
print("products with orders  :", products.join(items, "product_id", "left_semi").count())

joined = orders.join(returns, "order_id", "left")
print("orders:", orders.count(), "| after join:", joined.count())
print("returns per order > 1 exists:", returns.groupBy("order_id").count().where("count > 1").count() > 0)

plan_df = orders.join(customers, "customer_id")
plan_df.explain()

from pyspark.sql.functions import broadcast
hinted = orders.join(broadcast(customers), "customer_id")
hinted.explain()
