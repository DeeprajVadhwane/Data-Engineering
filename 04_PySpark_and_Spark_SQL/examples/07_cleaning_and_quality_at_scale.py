# Module 04, 07 · Cleaning and Quality at Scale
# Every runnable example from the topic, in order.
# Run:  python 07_cleaning_and_quality_at_scale.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
raw = load_tables(spark)["raw_orders_stage"]
raw.orderBy("order_ref", "loaded_at").show(truncate=False)

std = raw.select(
    F.trim("order_ref").alias("order_ref"),
    F.initcap(F.trim("customer")).alias("customer"),
    F.initcap(F.nullif(F.trim("region"), F.lit(""))).alias("region"),
    F.try_to_timestamp(F.col("order_ts"), F.lit("yyyy-MM-dd HH:mm:ss")).alias("order_ts"),
    F.regexp_replace("amount", ",", "").try_cast("double").alias("amount"),
    F.when(F.lower(F.trim("status")).isin("complete", "completed"), "completed")
     .otherwise(F.lower(F.trim("status"))).alias("status"),
    F.to_timestamp("loaded_at").alias("loaded_at"),
)
std.orderBy("order_ref", "loaded_at").show(truncate=False)

w = Window.partitionBy("order_ref").orderBy(F.col("loaded_at").desc())

latest = (std.withColumn("rn", F.row_number().over(w))
             .where("rn = 1")
             .drop("rn"))

print("raw rows:", std.count(), "| distinct orders:", latest.count())
latest.where("order_ref IN ('A-1002', 'A-1005')").select("order_ref", "amount", "loaded_at").orderBy("order_ref").show(truncate=False)

rules = {
    "amount_missing_or_not_numeric": F.col("amount").isNull(),
    "amount_not_positive":           F.col("amount") <= 0,
    "order_ts_unparseable":          F.col("order_ts").isNull(),
    "status_not_allowed":            ~F.col("status").isin("completed", "cancelled", "pending", "shipped"),
}

# One array of failed rule names per row; array_compact removes the NULLs of passing rules
reasons = F.array_compact(F.array(*[
    F.when(cond, F.lit(name)) for name, cond in rules.items()
]))

checked = latest.withColumn("reasons", reasons)

clean    = checked.where(F.size("reasons") == 0).drop("reasons")
rejected = checked.where(F.size("reasons") > 0)

print("clean:", clean.count(), "| rejected:", rejected.count())
rejected.select("order_ref", "amount", "order_ts", F.concat_ws("; ", "reasons").alias("reasons")).orderBy("order_ref").show(truncate=False)

clean.select("order_ref", "customer", "region", "amount", "status").orderBy("order_ref").show(truncate=False)

def check(name, passed, detail):
    print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")
    return passed

deduped = latest.count()
results = [
    check("row accounting", clean.count() + rejected.count() == deduped,
          f"{clean.count()} + {rejected.count()} = {deduped}"),
    check("unique key in clean", clean.count() == clean.select("order_ref").distinct().count(),
          "order_ref has no duplicates"),
    check("no NULL amounts in clean", clean.where("amount IS NULL").count() == 0, "0 NULLs"),
    check("reject rate under 60%", rejected.count() / deduped < 0.6,
          f"{rejected.count() / deduped:.0%}"),
]

if not all(results):
    raise RuntimeError("data quality checks failed")
print("all checks passed" if all(results) else "FAILED")

import os, tempfile
from pyspark.sql.types import StructType, StructField, StringType, LongType, DoubleType

path = os.path.join(tempfile.mkdtemp(), "orders.csv")
with open(path, "w") as f:
    f.write("order_id,amount\n1,100.5\n2,oops\n3,75.0\n4\n")

schema = StructType([
    StructField("order_id", LongType()),
    StructField("amount", DoubleType()),
    StructField("_corrupt_record", StringType()),
])

parsed = (spark.read.schema(schema).option("header", True)
               .option("mode", "PERMISSIVE")
               .option("columnNameOfCorruptRecord", "_corrupt_record")
               .csv(path).cache())

parsed.show(truncate=False)
print("good rows:", parsed.where("_corrupt_record IS NULL").count())
print("bad rows :", parsed.where("_corrupt_record IS NOT NULL").count())
