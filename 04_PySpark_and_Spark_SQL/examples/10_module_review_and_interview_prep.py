# Module 04, 10 · Module Review and Interview Preparation
# Every runnable example from the topic, in order.
# Run:  python 10_module_review_and_interview_prep.py

import tempfile
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
source = load_tables(spark)
LAKE = tempfile.mkdtemp(prefix="xyz_capstone_")

def latest(df, key, order_col):
    w = Window.partitionBy(key).orderBy(F.col(order_col).desc())
    return df.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn")

def run_pipeline(run_date):
    # BRONZE: as received, with metadata
    for name in ["customers", "orders", "order_items"]:
        (source[name].withColumn("_ingested_at", F.lit(run_date + " 01:00:00").cast("timestamp"))
                     .withColumn("dt", F.lit(run_date))
                     .write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/bronze/{name}"))

    # SILVER: typed, deduplicated
    bronze = lambda n: spark.read.parquet(f"{LAKE}/bronze/{n}")
    orders = (latest(bronze("orders"), "order_id", "_ingested_at")
              .withColumn("order_date", F.to_date("order_date"))
              .withColumn("status", F.lower(F.trim("status"))))
    items = bronze("order_items").withColumn("line_total", F.round(F.col("quantity") * F.col("unit_price"), 2))
    customers = latest(bronze("customers"), "customer_id", "_ingested_at")

    # QUALITY GATE: stop before publishing if something is wrong
    assert orders.count() == orders.select("order_id").distinct().count(), "duplicate order_id in silver"
    assert items.where("quantity <= 0 OR unit_price <= 0").count() == 0, "non-positive quantity or price"
    orphans = items.join(orders, "order_id", "left_anti").count()
    assert orphans == 0, f"{orphans} order lines without an order"

    # GOLD: revenue by region and quarter, completed orders
    gold = (items.join(orders.where("status = 'completed'"), "order_id")
                 .join(customers, "customer_id")
                 .withColumn("quarter", F.concat_ws("-Q", F.year("order_date").cast("string"), F.quarter("order_date").cast("string")))
                 .groupBy("region", "quarter")
                 .agg(F.round(F.sum("line_total"), 1).alias("revenue"))
                 .withColumn("dt", F.lit(run_date)))
    gold.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/gold/revenue")
    return spark.read.parquet(f"{LAKE}/gold/revenue")

def summary(df):
    rows = df.groupBy("region").agg(F.round(F.sum("revenue"), 1).alias("revenue")).orderBy("region").collect()
    return {r["region"]: r["revenue"] for r in rows}, df.count()

first = summary(run_pipeline("2025-12-31"))
second = summary(run_pipeline("2025-12-31"))      # rerun, same date

print("run 1:", first)
print("run 2:", second)
print("idempotent (identical results):", first == second)
