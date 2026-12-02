# 10 · Module Review and Interview Preparation

> **Module 04 · Topic 10 of 10** &nbsp;|&nbsp; Reading time: ~60 min &nbsp;|&nbsp; Level: Review

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Performance and Tuning](09-performance-and-tuning.md)

![The Spark learning path: from one machine to a tuned lakehouse pipeline](assets/diagrams/svg/10-spark-learning-path.svg)

## What you will do

- Review the whole module on one page
- Put the main ideas together in a **capstone pipeline** that runs end to end, twice
- Keep a **cheat sheet** of the patterns you will use every week
- Practise **rapid-fire** and **scenario** interview questions
- Work through **exercises**, and check yourself against a **self-assessment list**

---

## 1. The module on one page

Asha's SQL queries ran well on one database. Then the data grew past what one machine handles. She finished this module able to build, check and tune a PySpark pipeline that gives the same answers as her SQL, at any size.

| Topic | The problem it solved | The key idea |
|---|---|---|
| [01 Why Spark](01-why-spark-and-distributed-processing.md) | Data outgrew one machine | Split data and work across many machines. DataFrame and SQL give the same answer |
| [02 Architecture and execution](02-spark-architecture-and-execution-model.md) | A job that is slow and a plan nobody can read | Driver, executors, partitions. Lazy transformations, actions, shuffles, stages |
| [03 DataFrames, reading and writing](03-dataframes-reading-and-writing-data.md) | Getting data in and out safely | Explicit schemas, read modes, Parquet, partitioning, save modes |
| [04 Transformations](04-transformations-and-column-expressions.md) | Reshaping columns | `select`, `withColumn`, `when`, NULL rules, dates, built-ins over UDFs |
| [05 Aggregations and joins](05-aggregations-and-joins.md) | Combining tables | `groupBy`, join types, broadcast versus sort-merge |
| [06 Spark SQL and windows](06-spark-sql-and-window-functions.md) | Keeping SQL, adding Python | Temp views, same plan, ranking, `lag`, latest row per key |
| [07 Cleaning and quality](07-cleaning-and-quality-at-scale.md) | Dirty files | Standardise, deduplicate, validate, reject with reasons, checks that stop the job |
| [08 Medallion and Delta](08-medallion-pipeline-with-delta-lake.md) | A repeatable pipeline | Bronze, silver, gold. Idempotent writes. Delta adds transactions and `MERGE` |
| [09 Performance](09-performance-and-tuning.md) | A job that no longer fits the window | Measure, prune, avoid skew and small files, cache wisely, trust AQE |

---

## 2. Capstone: the XYZ pipeline, end to end

One function takes a run date, builds bronze, silver and gold, runs quality checks, and returns the numbers. It is the pipeline from Topic 08 with the checks from Topic 07, and it is run **twice** to prove it is idempotent.

```python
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
```

```text
run 1: ({'East': 1179726.9, 'North': 775357.2, 'South': 1682979.6, 'West': 1566381.8}, 8)
run 2: ({'East': 1179726.9, 'North': 775357.2, 'South': 1682979.6, 'West': 1566381.8}, 8)
idempotent (identical results): True
```

What the capstone shows, in one place:

| Idea | Where in the code |
|---|---|
| Parameterised run date, no `current_date()` | `run_pipeline(run_date)` |
| Bronze keeps the source plus metadata | `_ingested_at`, `dt` |
| Silver: typed, one row per key | `to_date`, `latest()` |
| Quality gate stops the run | the three `assert` lines |
| Gold shaped for a consumer | `groupBy("region", "quarter")` |
| Safe rerun | partition overwrite, so the second run replaces, not adds |
| Same numbers as SQL | East 1,179,726.9 · North 775,357.2 · South 1,682,979.6 · West 1,566,381.8 |

---

## 3. Cheat sheet

### Session, read, write

```python
spark = SparkSession.builder.appName("x").getOrCreate()
df = spark.read.schema(schema).option("header", True).csv(path)       # explicit schema
df.write.mode("overwrite").partitionBy("dt").parquet(path)            # idempotent with dynamic overwrite
```

### Transformations

```python
df.select("a", F.col("b").alias("c"))          df.withColumn("x", F.col("a") * 2)
df.where((F.col("a") > 1) & (F.col("b") == "x"))                      # brackets always
F.when(cond, v1).when(cond2, v2).otherwise(v3)  F.coalesce("a", F.lit("n/a"))
F.col("a").try_cast("double")             F.to_date("d") · F.date_format("d", "yyyy-MM")
```

### Aggregation, joins, windows

```python
df.groupBy("k").agg(F.sum("v").alias("total"), F.count("*").alias("n"))
a.join(b, "key", "left")          a.join(b, "key", "left_anti")       a.join(F.broadcast(b), "key")
w = Window.partitionBy("k").orderBy(F.col("t").desc(), F.col("id").desc())
df.withColumn("rn", F.row_number().over(w)).where("rn = 1")
```

### Plans and tuning

```python
df.explain()                                   # read bottom up; look for Exchange, FileScan, joins
df.rdd.getNumPartitions()
df.repartition("k")   df.coalesce(2)   df.cache()   df.unpersist()
```

### Traps

| Trap | Remedy |
|---|---|
| Missing brackets around `&` or `\|` conditions | Bracket every comparison |
| Python UDF where a built-in exists | Use `pyspark.sql.functions` |
| `inferSchema` on large files | Explicit schema |
| `append` on a rerunnable job | Partition overwrite or `MERGE` |
| `dropDuplicates` when you need the latest | `row_number` over a window with a tie-breaker |
| Joining on a non-unique key | Check uniqueness, aggregate first |
| `collect()` on large data | Aggregate first, or write to storage |
| Window without `partitionBy` | Partition by a key with many values |
| `current_date()` in pipeline logic | Pass the run date as a parameter |
| Guessing ambiguous date formats | Parse with a documented format, reject the rest |
| Plain `cast` in a cleaning step under ANSI mode | `try_cast` so bad values become NULL and are rejected, not fatal |

---

## 4. Rapid-fire questions

Answer each in one or two sentences before opening the answer.

<details><summary><b>R1.</b> What is Apache Spark?</summary>

A distributed engine that processes data in parallel across a cluster, with APIs for SQL, DataFrames, streaming and machine learning.
</details>

<details><summary><b>R2.</b> What are the driver and the executors?</summary>

The driver runs your program and plans the work. Executors are the processes that run tasks on partitions and hold cached data.
</details>

<details><summary><b>R3.</b> Transformation versus action?</summary>

Transformations such as `select` and `where` build a plan lazily. Actions such as `count`, `collect` and `write` trigger execution.
</details>

<details><summary><b>R4.</b> Narrow versus wide transformation?</summary>

Narrow: each output partition depends on one input partition (`filter`, `select`). Wide: data must move between partitions, which is a shuffle (`groupBy`, `join`).
</details>

<details><summary><b>R5.</b> What is a stage?</summary>

A group of tasks that can run without a shuffle. Spark cuts the job into stages at each shuffle boundary.
</details>

<details><summary><b>R6.</b> Why is Spark lazy?</summary>

So the optimiser can see the whole plan and reorder, prune and combine steps before running anything.
</details>

<details><summary><b>R7.</b> RDD, DataFrame, Dataset?</summary>

RDD is the low-level distributed collection. DataFrame is a table with a schema and gets the optimiser. Dataset adds compile-time types in Scala and Java. In Python, use DataFrames.
</details>

<details><summary><b>R8.</b> Why give an explicit schema?</summary>

Faster than `inferSchema` (no extra pass), consistent across runs, and bad data fails or is captured instead of changing types silently.
</details>

<details><summary><b>R9.</b> Read modes?</summary>

`PERMISSIVE` keeps going and nulls bad fields (optionally keeping the raw line in `_corrupt_record`), `DROPMALFORMED` discards bad rows, `FAILFAST` stops on the first one.
</details>

<details><summary><b>R10.</b> Why Parquet over CSV?</summary>

Columnar, compressed, typed, with statistics for pushdown. Spark reads only the needed columns and skips non-matching data.
</details>

<details><summary><b>R11.</b> What is partition pruning?</summary>

When data is stored in folders by a column (`dt=...`), a filter on that column reads only the matching folders. It shows as `PartitionFilters` in the plan.
</details>

<details><summary><b>R12.</b> <code>count("col")</code> versus <code>count("*")</code>?</summary>

The first ignores NULLs in that column. The second counts all rows.
</details>

<details><summary><b>R13.</b> Why are UDFs discouraged?</summary>

They run in a Python process, need serialisation, and are black boxes to the optimiser. Prefer built-ins, then pandas UDFs.
</details>

<details><summary><b>R14.</b> <code>left_semi</code> and <code>left_anti</code>?</summary>

Semi keeps left rows that have a match, anti keeps left rows with no match. Neither adds right columns or multiplies rows.
</details>

<details><summary><b>R15.</b> Broadcast hash join versus sort-merge join?</summary>

Broadcast copies a small table to every executor and avoids shuffling the big side. Sort-merge shuffles and sorts both sides, for two large tables.
</details>

<details><summary><b>R16.</b> Is Spark SQL different from the DataFrame API?</summary>

No. Both compile to the same optimised plan, so choose by readability.
</details>

<details><summary><b>R17.</b> How do you keep the latest row per key?</summary>

`row_number()` over a window partitioned by the key and ordered by timestamp descending with a tie-breaker, keeping rank 1.
</details>

<details><summary><b>R18.</b> What does <code>repartition</code> do versus <code>coalesce</code>?</summary>

`repartition` reshuffles into evenly sized partitions. `coalesce` only reduces partitions by merging, with no shuffle.
</details>

<details><summary><b>R19.</b> What is AQE?</summary>

Adaptive Query Execution: it adjusts the plan at run time using real statistics, by coalescing shuffle partitions, switching join strategies and splitting skewed partitions.
</details>

<details><summary><b>R20.</b> What is data skew?</summary>

An uneven distribution of rows across keys, so one task does far more work than the rest and the stage waits for it.
</details>

<details><summary><b>R21.</b> What makes a write idempotent?</summary>

A rerun produces the same result: parameterised run date, partition overwrite or `MERGE` on a key, no blind appends.
</details>

<details><summary><b>R22.</b> What does Delta Lake add to Parquet?</summary>

A transaction log giving ACID writes, `MERGE`, time travel and schema enforcement.
</details>

<details><summary><b>R23.</b> What are bronze, silver and gold?</summary>

Raw as received, cleaned and deduplicated, and aggregated for a consumer, respectively.
</details>

<details><summary><b>R24.</b> What does ANSI mode change?</summary>

With it on (default in Spark 4), invalid casts and arithmetic overflow raise errors instead of returning NULL. Use the `try_` functions when you want NULL.
</details>

---

## 5. Scenario questions

<details><summary><b>S1.</b> A nightly job slowed from 20 minutes to 4 hours as data grew tenfold. How do you investigate?</summary>

Open the Spark UI and find the slowest stage. Check whether tasks are even (skew), how much data is shuffled, whether tasks spill, and how many files are read. Then look for a missing broadcast, a UDF, too many small files, or reading unneeded columns. Fix the layout and plan before adding hardware.
</details>

<details><summary><b>S2.</b> One task in a join runs for an hour while others finish in seconds. What is it and what do you do?</summary>

Skew on the join key, often NULL or an "unknown" placeholder. Check key counts, filter or isolate the hot key, rely on AQE skew join, broadcast the other side if small, or salt the key.
</details>

<details><summary><b>S3.</b> A job is rerun after a failure and totals double. Why?</summary>

The write used `append` without a deduplication key. Make the write idempotent: partition by run date with partition overwrite, or `MERGE` on the business key.
</details>

<details><summary><b>S4.</b> The daily file sometimes has malformed rows. How do you keep the pipeline running and still know about them?</summary>

Read with an explicit schema in `PERMISSIVE` mode with `_corrupt_record`, validate with rules, write failures with reasons to a quarantine table, and fail the job if the reject rate exceeds a threshold.
</details>

<details><summary><b>S5.</b> Revenue is higher after joining a returns table. What went wrong?</summary>

The join key was not unique on the returns side, so order rows multiplied (fan-out). Aggregate returns to one row per key first, or use a semi/anti join if you only need existence.
</details>

<details><summary><b>S6.</b> A job produces 40,000 tiny files per day. What do you change?</summary>

Reduce shuffle partitions or coalesce before writing, partition by a low-cardinality column such as date, avoid partitioning by high-cardinality columns, and compact regularly (`OPTIMIZE` on Delta).
</details>

<details><summary><b>S7.</b> Analysts want SQL, engineers want Python. How do you serve both?</summary>

Register DataFrames as views or tables. Analysts query them with SQL while engineers build the pipeline in the DataFrame API. They share one optimiser, so there is no performance penalty either way.
</details>

<details><summary><b>S8.</b> A silver table must apply daily changes from a source database without rewriting everything. What do you use?</summary>

`MERGE` into a Delta table on the business key, matching to update and not matching to insert. It is atomic and naturally idempotent.
</details>

<details><summary><b>S9.</b> You must explain a slow query to a colleague using only the plan. What do you look for?</summary>

Read `explain()` bottom up: the scan (columns read, pushed filters, partition filters), each `Exchange` (shuffle), the join type, and any `ArrowEvalPython` step (a UDF). Unnecessary shuffles and missing pushdown are the usual findings.
</details>

---

## 6. Exercises

Write each as a script or notebook cell, and run it against the XYZ data.

| # | Exercise | Skills |
|---|---|---|
| 1 | Count orders per channel and status with `groupBy`, and compare with the SQL result from Module 02 | Aggregation |
| 2 | Add a `line_total` column and a size band with `when`, then total revenue per band | Transformations |
| 3 | List customers who never placed an order, using an anti join | Joins |
| 4 | Revenue per category per quarter, and the growth against the previous quarter | Joins, windows |
| 5 | The top 3 customers by revenue in each region with `dense_rank` | Windows |
| 6 | Run the cleaning pipeline on `raw_orders_stage`, but add a rule rejecting regions outside the four valid ones | Cleaning |
| 7 | Read a CSV with a bad row three ways: PERMISSIVE, DROPMALFORMED, FAILFAST, and describe the difference | Reading |
| 8 | Write orders partitioned by month, then read one month and show the `PartitionFilters` in the plan | Partitioning |
| 9 | Show that a broadcast hint removes an `Exchange` from a join plan | Performance |
| 10 | Extend the capstone with a `silver_rejects` output and a reject-rate check | Quality |
| 11 | Change the capstone to produce revenue by channel, and confirm a rerun gives identical results | Idempotency |
| 12 | If you have Delta Lake installed: turn the silver orders into a Delta table and `MERGE` a small set of changed orders into it | Delta |

---

## 7. Self-assessment

You are ready for the next module when you can do each of these without notes.

- [ ] Explain why a single machine stops being enough, and what Spark changes
- [ ] Describe driver, executors, partitions, jobs, stages and tasks
- [ ] Explain lazy evaluation, and tell a transformation from an action
- [ ] Identify a shuffle in a plan, and say what causes it
- [ ] Read a CSV and a Parquet file with an explicit schema, and choose a read mode
- [ ] Write a DataFrame with the right save mode, partitioned sensibly
- [ ] Write filters, conditional columns, NULL handling and date logic with built-in functions
- [ ] Join tables with the right join type, and spot row multiplication
- [ ] Run the same logic in SQL and the DataFrame API
- [ ] Use window functions for ranking, `lag`, running totals and latest row per key
- [ ] Clean raw data into clean and rejected sets, with checks that can stop the pipeline
- [ ] Build bronze, silver and gold layers, and make the run idempotent
- [ ] Say what Delta Lake adds to Parquet
- [ ] Diagnose skew, small files and missing broadcasts, and say what you would change

## 8. What comes next

This module taught batch processing at scale. Natural next steps:

- **Orchestration:** scheduling and monitoring the pipeline with a tool such as Apache Airflow or Databricks Workflows
- **Streaming:** Structured Streaming for data that arrives continuously
- **Data modelling for analytics:** star schemas and slowly changing dimensions on a lakehouse
- **Testing and CI for pipelines:** unit tests for transformation functions, and data contracts
- **Cloud platforms:** running the same code on Databricks, EMR, Dataproc or Fabric
- **pandas and the pandas API on Spark:** for smaller data and for interoperability

---

## Official documentation

- [Apache Spark documentation](https://spark.apache.org/docs/latest/) · [PySpark API reference](https://spark.apache.org/docs/latest/api/python/index.html)
- [Spark SQL guide](https://spark.apache.org/docs/latest/sql-programming-guide.html) · [Performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Delta Lake](https://docs.delta.io/latest/index.html) · [Structured Streaming guide](https://spark.apache.org/docs/latest/streaming/index.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Performance and Tuning](09-performance-and-tuning.md) | [Module home](README.md#topics-covered) | Next module (coming) |
