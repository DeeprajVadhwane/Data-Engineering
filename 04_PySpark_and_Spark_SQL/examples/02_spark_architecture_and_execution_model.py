# Module 04, 02 · Spark Architecture and Execution Model
# Every runnable example from the topic, in order.
# Run:  python 02_spark_architecture_and_execution_model.py

from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
tables = load_tables(spark)
items = tables["order_items"]

print("order_items partitions:        ", items.rdd.getNumPartitions())
print("after repartition(8):          ", items.repartition(8).rdd.getNumPartitions())
print("after coalesce(1):             ", items.coalesce(1).rdd.getNumPartitions())

sc = spark.sparkContext
counter = sc.accumulator(0)

def tick(value):
    counter.add(1)          # runs once for every row a task processes
    return value

rdd = sc.parallelize(range(1773), 2).map(tick)      # a transformation

print("after map()    counter =", counter.value)    # nothing has run yet

rows = rdd.count()                                  # an action
print("after count()  counter =", counter.value, "  rows =", rows)

narrow = items.where(F.col("quantity") > 1).select("order_id", "quantity")
narrow.explain()

wide = items.groupBy("product_id").agg(F.sum("quantity").alias("units"))
wide.explain()

spark.conf.set("spark.sql.adaptive.enabled", "false")
tracker = sc.statusTracker()

def describe(label, build, group):
    sc.setJobGroup(group, label)
    build().collect()                                         # the action
    stage_tasks = []
    for job_id in tracker.getJobIdsForGroup(group):
        for stage_id in tracker.getJobInfo(job_id).stageIds:
            stage_tasks.append(tracker.getStageInfo(stage_id).numTasks)
    print(f"{label:<28} stages: {len(stage_tasks)}   tasks per stage: {stage_tasks}")

describe("filter + select (narrow)",
         lambda: items.where(F.col("quantity") > 1).select("order_id", "quantity"), "a")
describe("groupBy (wide)",
         lambda: items.groupBy("product_id").agg(F.sum("quantity").alias("units")), "b")

spark.conf.set("spark.sql.adaptive.enabled", "true")
