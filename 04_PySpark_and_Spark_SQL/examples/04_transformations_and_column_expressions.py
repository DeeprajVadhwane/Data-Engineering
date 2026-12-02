# Module 04, 04 · Transformations and Column Expressions
# Every runnable example from the topic, in order.
# Run:  python 04_transformations_and_column_expressions.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F
from pyspark.sql.types import StringType

spark = get_spark()
tables = load_tables(spark)
orders, customers, items = tables["orders"], tables["customers"], tables["order_items"]

print(type(orders.where(F.col("status") == "completed")).__name__)

prepared = (
    orders
    .withColumn("order_date", F.to_date("order_date"))
    .withColumn("year_month", F.date_format("order_date", "yyyy-MM"))
    .withColumn("quarter", F.concat_ws("-Q", F.year("order_date").cast("string"),
                                              F.quarter("order_date").cast("string")))
    .select("order_id", "order_date", "year_month", "quarter", "status")
)

prepared.show(3)
prepared.printSchema()

completed_with_fee = orders.where((F.col("status") == "completed") & (F.col("shipping_fee") > 0))
print(completed_with_fee.count())

try:
    orders.where(F.col("status") == "completed" & F.col("shipping_fee") > 0)
except Exception as error:
    print(type(error).__name__, "-", str(error).splitlines()[0][:70])

lines = items.withColumn("line_total", F.round(F.col("quantity") * F.col("unit_price"), 2))

sized = lines.withColumn(
    "size",
    F.when(F.col("line_total") >= 5000, "large")
     .when(F.col("line_total") >= 1000, "medium")
     .otherwise("small"),
)

(sized.groupBy("size")
      .agg(F.count("*").alias("lines"), F.round(F.sum("line_total"), 1).alias("revenue"))
      .orderBy("size")
      .show())

customers.agg(
    F.count("*").alias("customers"),
    F.count("city").alias("city_known"),                              # count(col) ignores NULL
    F.sum(F.col("segment").isNull().cast("int")).alias("segment_null"),
).show()

(customers
    .where(F.col("segment").isNull())
    .select("customer_id", F.coalesce("city", F.lit("Unknown")).alias("city"), "segment")
    .orderBy("customer_id")
    .show(4))

tenure = customers.select(
    "customer_id",
    F.datediff(F.lit("2025-12-31").cast("date"), F.to_date("signup_date")).alias("tenure_days"),
)
tenure.orderBy("customer_id").show(3)

messy = spark.createDataFrame([("  meera IYER ", "1,200.50"), ("rohan shah", "800")], "customer string, amount string")

cleaned = messy.select(
    F.initcap(F.trim("customer")).alias("customer"),
    F.regexp_replace("amount", ",", "").cast("double").alias("amount"),
)
cleaned.show()

from pyspark.sql.types import StringType

def band(total):
    return "large" if total >= 5000 else "medium" if total >= 1000 else "small"

band_udf = F.udf(band, StringType())

with_udf = lines.withColumn("size", band_udf("line_total"))
with_udf.explain()

by_udf = with_udf.groupBy("size").count().orderBy("size").collect()
by_builtin = sized.groupBy("size").count().orderBy("size").collect()
print("Same result as when/otherwise:", by_udf == by_builtin)

baskets = spark.createDataFrame([(1, "shoes,socks"), (2, "cap")], "order_id long, items string")

baskets.withColumn("item", F.explode(F.split("items", ","))).show()

print("distinct channels:", [row.channel for row in orders.select("channel").distinct().orderBy("channel").collect()])
print("one order per status:", orders.dropDuplicates(["status"]).count())
