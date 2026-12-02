# Module 04, 08 · Medallion Pipeline with Delta Lake
# Every runnable example from the topic, in order.
# Run:  python 08_medallion_pipeline_with_delta_lake.py

import os, tempfile
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
tables = load_tables(spark)

LAKE = tempfile.mkdtemp(prefix="xyz_lake_")
RUN_DATE = "2025-12-31"          # a parameter, never current_date()

def to_bronze(name):
    df = (tables[name]
          .withColumn("_source", F.lit("xyz_sqlite"))
          .withColumn("_ingested_at", F.lit(RUN_DATE + " 01:00:00").cast("timestamp"))
          .withColumn("dt", F.lit(RUN_DATE)))
    df.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/bronze/{name}")
    return df.count()

for name in ["customers", "orders", "order_items"]:
    print(f"bronze.{name}: {to_bronze(name)} rows")

print(sorted(os.listdir(f"{LAKE}/bronze/orders")))

def read(layer, name):
    return spark.read.parquet(f"{LAKE}/{layer}/{name}")

def latest_per_key(df, key, order_col="_ingested_at"):
    w = Window.partitionBy(key).orderBy(F.col(order_col).desc())
    return df.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn")

silver_orders = (latest_per_key(read("bronze", "orders"), "order_id")
                 .withColumn("order_date", F.to_date("order_date"))
                 .withColumn("status", F.lower(F.trim("status")))
                 .drop("_source", "_ingested_at"))

silver_items = (read("bronze", "order_items")
                .withColumn("line_total", F.round(F.col("quantity") * F.col("unit_price"), 2))
                .drop("_source", "_ingested_at"))

silver_customers = latest_per_key(read("bronze", "customers"), "customer_id").drop("_source", "_ingested_at")

for name, df in [("orders", silver_orders), ("order_items", silver_items), ("customers", silver_customers)]:
    df.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/silver/{name}")
    print(f"silver.{name}: {df.count()} rows")

silver_orders.printSchema()

gold = (read("silver", "order_items")
        .join(read("silver", "orders").where("status = 'completed'"), "order_id")
        .join(read("silver", "customers"), "customer_id")
        .withColumn("quarter", F.concat_ws("-Q", F.year("order_date").cast("string"), F.quarter("order_date").cast("string")))
        .groupBy("region", "quarter")
        .agg(F.round(F.sum("line_total"), 1).alias("revenue"),
             F.countDistinct("order_id").alias("orders"))
        .withColumn("dt", F.lit(RUN_DATE)))

gold.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/gold/revenue_by_region_quarter")

(read("gold", "revenue_by_region_quarter")
   .groupBy("region").agg(F.round(F.sum("revenue"), 1).alias("revenue"))
   .orderBy("region").show())

path = f"{LAKE}/gold/revenue_by_region_quarter"
before = spark.read.parquet(path).count()

# Idempotent: dynamic partition overwrite replaces only the dt=2025-12-31 partition
gold.write.mode("overwrite").partitionBy("dt").parquet(path)
after_overwrite = spark.read.parquet(path).count()

# Not idempotent: append adds the same rows again
gold.write.mode("append").partitionBy("dt").parquet(path)
after_append = spark.read.parquet(path).count()

print("before:", before, "| after rerun with overwrite:", after_overwrite, "| after rerun with append:", after_append)

gold.write.mode("overwrite").partitionBy("dt").parquet(path)
print("gold rows after restore:", spark.read.parquet(path).count())
