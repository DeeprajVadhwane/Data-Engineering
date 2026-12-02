# Module 04, 03 · DataFrames, Reading and Writing Data
# Every runnable example from the topic, in order.
# Run:  python 03_dataframes_reading_and_writing_data.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
tables = load_tables(spark)
orders = tables["orders"]

orders.printSchema()
orders.show(3)
print(orders.dtypes[:3])

rows = [(1001, "Meera Iyer", "West", 1200.5),
        (1002, "Rohan Shah", "East", 800.0),
        (1003, "Anika Gupta", None, 500.0)]

df = spark.createDataFrame(rows, "order_id long, customer string, region string, amount double")
df.show()
df.printSchema()

import os, tempfile

workdir = tempfile.mkdtemp()
csv_path = os.path.join(workdir, "orders_csv")

orders.coalesce(1).write.option("header", True).csv(csv_path)

print(sorted(f for f in os.listdir(csv_path) if not f.startswith(".")) [0])
print(any(f.startswith("part-") for f in os.listdir(csv_path)))

spark.read.csv(csv_path).show(2)

guessed = spark.read.option("header", True).option("inferSchema", True).csv(csv_path)
guessed.printSchema()

from pyspark.sql.types import StructType, StructField, LongType, DoubleType, DateType, StringType

order_schema = StructType([
    StructField("order_id",     LongType(),   False),
    StructField("customer_id",  LongType(),   False),
    StructField("order_date",   DateType(),   False),
    StructField("status",       StringType(), False),
    StructField("channel",      StringType(), False),
    StructField("shipping_fee", DoubleType(), False),
])

typed = spark.read.option("header", True).schema(order_schema).csv(csv_path)
typed.printSchema()
typed.show(2)

bad_path = os.path.join(workdir, "bad.csv")
with open(bad_path, "w") as f:
    f.write("order_id,order_date,amount\n1,2025-12-01,100.5\n2,not-a-date,abc\n3,2025-12-03,75\n")

line_schema = "order_id long, order_date date, amount double"

spark.read.option("header", True).schema(line_schema).csv(bad_path).show()

import re

try:
    spark.read.option("header", True).option("mode", "FAILFAST").schema(line_schema).csv(bad_path).collect()
except Exception as error:
    found = re.search(r"Malformed records are detected in record parsing: \[[^\]]*\]", str(error))
    print("FAILFAST stopped the read:", found.group(0) if found else str(error)[:100])

json_path = os.path.join(workdir, "orders_json")
orders.coalesce(1).write.json(json_path)

first_file = [f for f in os.listdir(json_path) if f.endswith(".json")][0]
with open(os.path.join(json_path, first_file)) as f:
    print(f.readline().strip())

spark.read.json(json_path).printSchema()

parquet_path = os.path.join(workdir, "orders_parquet")
orders.write.partitionBy("status").parquet(parquet_path)

print(sorted(f for f in os.listdir(parquet_path) if f.startswith("status=")))

reloaded = spark.read.parquet(parquet_path)
reloaded.printSchema()

import io, contextlib, re

completed = reloaded.where(F.col("status") == "completed")

buffer = io.StringIO()
with contextlib.redirect_stdout(buffer):
    completed.explain()
scan = [line for line in buffer.getvalue().splitlines() if "FileScan" in line][0]
print(re.search(r"PartitionFilters: \[[^\]]*\]\s*,", re.sub(r"#\d+L?", "", scan)).group(0))
print("completed orders:", completed.count())

try:
    orders.write.partitionBy("status").parquet(parquet_path)
except Exception as error:
    print(type(error).__name__, "-", str(error).splitlines()[0][:78])

orders.where("status = 'pending'").write.mode("append").partitionBy("status").parquet(parquet_path)
print("after append:   ", spark.read.parquet(parquet_path).count(), "rows")

orders.write.mode("overwrite").partitionBy("status").parquet(parquet_path)
print("after overwrite:", spark.read.parquet(parquet_path).count(), "rows")
