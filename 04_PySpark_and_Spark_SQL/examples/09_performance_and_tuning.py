# Module 04, 09 · Performance and Tuning
# Every runnable example from the topic, in order.
# Run:  python 09_performance_and_tuning.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
items = load_tables(spark)["order_items"]

print("input partitions            :", items.rdd.getNumPartitions())
print("repartition(8)              :", items.repartition(8).rdd.getNumPartitions())
print("coalesce(1)                 :", items.coalesce(1).rdd.getNumPartitions())

def result_partitions(shuffle_partitions, aqe):
    spark.conf.set("spark.sql.shuffle.partitions", str(shuffle_partitions))
    spark.conf.set("spark.sql.adaptive.enabled", str(aqe).lower())
    result = items.groupBy("product_id").agg(F.sum("quantity").alias("units"))
    result.collect()                                  # run it so AQE can adapt
    return result.rdd.getNumPartitions()

print("200 shuffle partitions, AQE off:", result_partitions(200, False))
print("200 shuffle partitions, AQE on :", result_partitions(200, True))

spark.conf.set("spark.sql.shuffle.partitions", "4")
spark.conf.set("spark.sql.adaptive.enabled", "true")

counts = items.groupBy("product_id").count()
total = items.count()

top = counts.orderBy(F.col("count").desc()).limit(3).withColumn("share_pct", F.round(100 * F.col("count") / total, 1))
top.show()
print("keys:", counts.count(), "| average rows per key:", round(total / counts.count(), 1))

salted = (items
          .withColumn("salt", (F.rand(seed=7) * 4).cast("int"))
          .groupBy("product_id", "salt").agg(F.sum("quantity").alias("part"))
          .groupBy("product_id").agg(F.sum("part").alias("units")))

plain = items.groupBy("product_id").agg(F.sum("quantity").alias("units"))

print("same answer:", sorted(salted.collect()) == sorted(plain.collect()))

import tempfile, os
path = os.path.join(tempfile.mkdtemp(), "items_parquet")
items.write.mode("overwrite").parquet(path)

query = spark.read.parquet(path).where(F.col("quantity") >= 5).select("order_id", "quantity")
query.explain()

expensive = (items.join(load_tables(spark)["orders"], "order_id")
                  .withColumn("line_total", F.col("quantity") * F.col("unit_price")))

expensive.cache()
print("first action :", expensive.count())      # computes and stores
print("second action:", expensive.where("line_total > 5000").count())   # reads from memory

import io, contextlib
buffer = io.StringIO()
with contextlib.redirect_stdout(buffer):
    expensive.where("line_total > 5000").explain()
scan_line = [line.strip() for line in buffer.getvalue().splitlines() if "InMemoryTableScan" in line][0]
print(scan_line[:62], "...")
print("storage level:", expensive.storageLevel)
expensive.unpersist()

many = os.path.join(tempfile.mkdtemp(), "many")
few = os.path.join(tempfile.mkdtemp(), "few")

items.repartition(20).write.parquet(many)
items.coalesce(2).write.parquet(few)

count = lambda p: len([f for f in os.listdir(p) if f.endswith(".parquet")])
print("files after repartition(20):", count(many))
print("files after coalesce(2)    :", count(few))
