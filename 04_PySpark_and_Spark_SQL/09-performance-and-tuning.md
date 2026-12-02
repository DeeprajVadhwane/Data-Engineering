# 09 · Performance and Tuning

> **Module 04 · Topic 09 of 10** &nbsp;|&nbsp; Reading time: ~70 min &nbsp;|&nbsp; Level: Advanced

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Medallion Pipeline with Delta Lake](08-medallion-pipeline-with-delta-lake.md) &nbsp;·&nbsp; [Next: Module Review and Interview Prep →](10-module-review-and-interview-prep.md)

![Where Spark time goes: shuffles, skew, small files and spills](assets/diagrams/svg/09-tuning-map.svg)

## What you will learn

- A **method** for tuning: measure, find the bottleneck, change one thing
- How to read **partitions** and control them with `repartition` and `coalesce`
- How to size **shuffle partitions** and what **Adaptive Query Execution (AQE)** does for you
- How to spot and fix **data skew**
- When to **cache**, how Parquet **pushdown** saves work, and the small-files problem

> **A note on scale.** This module runs on a laptop with 916 orders and 1,773 order lines. The numbers show *mechanisms* (partition counts, plans, file counts), which are real and identical in kind to production. Timings on data this small mean nothing, so this topic does not report any. On a real cluster you measure with the Spark UI.

---

## 1. The business problem

The nightly job took 20 minutes when the company had 100,000 orders. At 100 million it takes four hours, and the batch window is two. Throwing more machines at it did not help much.

| Symptom | Likely cause |
|---|---|
| One task runs for an hour while the rest finish in a minute | **Skew** |
| Thousands of tiny tasks, each doing almost nothing | Too many partitions, or **small files** |
| A few huge tasks that spill to disk | Too few partitions |
| Same data computed several times | Missing **cache**, or repeated actions |
| A join that shuffles both sides | Missing **broadcast** |
| Python rows crawling | A **UDF** where a built-in would do |

Tuning is not guessing at configuration. It is finding which of these applies.

---

## 2. A method

1. **Measure.** Find the slow stage in the Spark UI (stages tab) or in `explain()`.
2. **Look at the distribution.** Are tasks even? How much data is shuffled? Is anything spilling?
3. **Change one thing.** Re-measure.
4. **Fix the data layout first.** Partitioning, file sizes and formats usually matter more than any setting.

The cheapest speed-up is always **doing less work**: read fewer columns, read fewer files, shuffle less.

---

## 3. Partitions

Everything runs per partition ([Topic 02](02-spark-architecture-and-execution-model.md)). Too few partitions means too little parallelism and big tasks. Too many means scheduling overhead dominates.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
items = load_tables(spark)["order_items"]

print("input partitions            :", items.rdd.getNumPartitions())
print("repartition(8)              :", items.repartition(8).rdd.getNumPartitions())
print("coalesce(1)                 :", items.coalesce(1).rdd.getNumPartitions())
```

```text
input partitions            : 2
repartition(8)              : 8
coalesce(1)                 : 1
```

| | `repartition(n)` | `coalesce(n)` |
|---|---|---|
| **Direction** | Up or down | Down only |
| **Shuffle** | Full shuffle (wide) | None (narrow). Merges neighbours |
| **Balance** | Even | Can be uneven |
| **Use for** | Increasing parallelism, or placing equal keys together | Reducing file count before a write |

`repartition("col")` sends all rows with the same key to the same partition, which is what a join or window needs anyway. Its partition count comes from `spark.sql.shuffle.partitions`, and with AQE on, small results may be merged further (next section).

A common sizing guide for partitions in file-based work is **100 to 200 MB of data each**, and at least two to four partitions per CPU core. Treat it as a start, then measure.

---

## 4. Shuffle partitions and AQE

Every shuffle produces `spark.sql.shuffle.partitions` partitions. This module sets it to 4 for a tiny dataset. The Spark default is **200**, which is a sensible middle for medium data and wasteful for small data and too few for very large data.

**Adaptive Query Execution** (on by default since Spark 3.2) looks at real sizes after each shuffle and adjusts the rest of the plan:

| AQE feature | What it does |
|---|---|
| **Coalesce shuffle partitions** | Merges many tiny post-shuffle partitions into fewer |
| **Switch join strategy** | Turns a sort-merge join into a broadcast join if one side turns out small |
| **Skew join handling** | Splits oversized partitions in a skewed join |

See it work. The same aggregation with 200 shuffle partitions, AQE off and on:

```python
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
```

```text
200 shuffle partitions, AQE off: 200
200 shuffle partitions, AQE on : 1
```

With AQE off, 16 products are spread across 200 mostly empty partitions, which means 200 tasks for almost no data. AQE sees the real sizes and coalesces them. This is why you rarely need to hand-tune the setting on Spark 3 and 4, and why you should leave AQE on.

---

## 5. Data skew

Skew means some keys have far more rows than others. A shuffle sends each key to one partition, so one task gets a huge share and everyone waits for it.

Check how rows are spread across keys before a join or aggregation:

```python
counts = items.groupBy("product_id").count()
total = items.count()

top = counts.orderBy(F.col("count").desc()).limit(3).withColumn("share_pct", F.round(100 * F.col("count") / total, 1))
top.show()
print("keys:", counts.count(), "| average rows per key:", round(total / counts.count(), 1))
```

```text
+----------+-----+---------+
|product_id|count|share_pct|
+----------+-----+---------+
|        13|  119|      6.7|
|        10|  118|      6.7|
|        14|  116|      6.5|
+----------+-----+---------+

keys: 16 | average rows per key: 110.8
```

Here the biggest key has only a modest share, so XYZ is not skewed. A rule of thumb: when the top key holds many times the average share (for example a "null" or "unknown" key holding 40% of rows), you have a skew problem.

Where skew shows up and how to fix it:

| Fix | How |
|---|---|
| **AQE skew join** | On by default (`spark.sql.adaptive.skewJoin.enabled`). Splits big partitions |
| **Filter out junk keys** | NULL and placeholder keys are common culprits. Handle them separately |
| **Broadcast** | If one side is small, no shuffle of the skewed side |
| **Salting** | Add a random suffix to spread a hot key, aggregate twice |

Salting in action: sum quantity per product in two stages, first by (product, salt), then by product. The answer is identical, but the hot key's work is split across several tasks.

```python
salted = (items
          .withColumn("salt", (F.rand(seed=7) * 4).cast("int"))
          .groupBy("product_id", "salt").agg(F.sum("quantity").alias("part"))
          .groupBy("product_id").agg(F.sum("part").alias("units")))

plain = items.groupBy("product_id").agg(F.sum("quantity").alias("units"))

print("same answer:", sorted(salted.collect()) == sorted(plain.collect()))
```

```text
same answer: True
```

Salting costs an extra aggregation, so use it only when skew is proven. It works for aggregations that can be combined (sum, count, min, max), not for ones that cannot (median, exact distinct count).

---

## 6. Do less work: pruning and pushdown

Parquet is columnar ([Topic 03](03-dataframes-reading-and-writing-data.md)). Spark can read only the columns you use (**column pruning**) and skip data that cannot match a filter (**predicate pushdown**).

```python
import tempfile, os
path = os.path.join(tempfile.mkdtemp(), "items_parquet")
items.write.mode("overwrite").parquet(path)

query = spark.read.parquet(path).where(F.col("quantity") >= 5).select("order_id", "quantity")
query.explain()
```

```text
== Physical Plan ==
*(1) Filter (isnotnull(quantity#131L) AND (quantity#131L >= 5))
+- *(1) ColumnarToRow
   +- FileScan parquet [order_id#128L,quantity#131L] Batched: true, DataFilters: [isnotnull(quantity#131L), (quantity#131L >= 5)], Format: Parquet, Location: InMemoryFileIndex(1 paths)[file:/tmp/tmppur9gl3t/items_parquet], PartitionFilters: [], PushedFilters: [IsNotNull(quantity), GreaterThanOrEqual(quantity,5)], ReadSchema: struct<order_id:bigint,quantity:bigint>
```

In the `FileScan parquet` line, look for two things. **`ReadSchema`** lists only `order_id` and `quantity`: the other columns are never read. **`PushedFilters`** shows `GreaterThanOrEqual(quantity,5)`: the filter is handed to the Parquet reader, which can skip row groups using their min and max statistics. This is why Parquet beats CSV, and why you should **select and filter as early as possible**.

Pushdown does not work through a **Python UDF**, because the optimiser cannot see inside it ([Topic 04](04-transformations-and-column-expressions.md)). Another reason to prefer built-ins.

---

## 7. Caching

A DataFrame is recomputed for **every action**. If you use the same expensive result several times, cache it:

```python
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
```

```text
first action : 1773
second action: 333
+- InMemoryTableScan [order_id#16L, line_no#17L, product_id#18 ...
storage level: Disk Memory Deserialized 1x Replicated
```

The plan now contains **`InMemoryTableScan`** instead of the original scan and join: the second action reads the stored result. `cache()` is lazy, and the first action fills it.

| Do | Do not |
|---|---|
| Cache a DataFrame used by **several actions** | Cache something used once |
| Cache after the expensive step (join, aggregation) | Cache huge data that does not fit in memory |
| `unpersist()` when finished | Leave caches alive for the whole job |

Caching trades memory for recomputation. If the data does not fit, Spark spills to disk or recomputes, so the benefit shrinks.

---

## 8. The small files problem

Writing many tiny files hurts every later read: each file costs a listing, an open and a task.

```python
many = os.path.join(tempfile.mkdtemp(), "many")
few = os.path.join(tempfile.mkdtemp(), "few")

items.repartition(20).write.parquet(many)
items.coalesce(2).write.parquet(few)

count = lambda p: len([f for f in os.listdir(p) if f.endswith(".parquet")])
print("files after repartition(20):", count(many))
print("files after coalesce(2)    :", count(few))
```

```text
files after repartition(20): 20
files after coalesce(2)    : 2
```

Twenty partitions wrote twenty files for 1,773 rows, which would be absurd in production. Typical causes: too many shuffle partitions, partitioning by a column with high cardinality (such as `order_id`), or frequent small appends. Fixes: `coalesce` or `repartition` before writing, partition by low-cardinality columns such as date, and compact files with `OPTIMIZE` on Delta ([Topic 08](08-medallion-pipeline-with-delta-lake.md)). A common target is files of **128 MB to 1 GB**.

---

## 9. Other habits that pay off

| Habit | Reason |
|---|---|
| Prefer built-in functions to UDFs | Optimiser sees them, no Python round trip |
| Avoid `collect()` on large data | Brings everything to the driver and can crash it |
| Avoid `count()` just to log | It is a full action |
| Use `explain()` before long runs | Find unwanted shuffles and scans |
| Use `unionByName` and select needed columns early | Smaller rows shuffle faster |
| Use `approx_count_distinct` when exact is not needed | Far cheaper than `countDistinct` |
| Put data in **columnar, compressed** formats | Parquet with snappy or zstd |
| Right-size memory and cores last | Layout and plan fixes come first |

Useful settings, with their meaning rather than magic values:

| Setting | Meaning |
|---|---|
| `spark.sql.shuffle.partitions` | Partitions after each shuffle (default 200) |
| `spark.sql.adaptive.enabled` | AQE (default true) |
| `spark.sql.autoBroadcastJoinThreshold` | Largest table to broadcast automatically (default 10 MB) |
| `spark.executor.memory`, `spark.executor.cores` | Executor sizing (cluster setting, not changeable in a running local session) |
| `spark.sql.files.maxPartitionBytes` | Target bytes per input partition when reading files (default 128 MB) |

---

## 10. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Local timings mislead** | Tiny data tells you about mechanisms, not speed. Measure on representative data |
| **Settings are not magic** | Fix data layout and plans first |
| **Cache can hurt** | It uses memory that execution needs |
| **Salting adds complexity** | Use only for proven skew |
| **AQE is not a cure-all** | It cannot fix a bad data layout or a UDF |
| **Version differences** | Defaults and features change between Spark versions. Check the tuning guide for yours |
| **Cost** | More cluster is a cost choice, not a fix for a bad plan |

## 11. Real-world applications

- **Cutting batch windows** by removing a shuffle with a broadcast join.
- **Fixing a skewed join** caused by NULL or "unknown" keys.
- **Compacting small files** after streaming or frequent appends.
- **Right-sizing partitions** when data volume grows tenfold.
- **Cost control** on pay-per-use platforms by reading fewer columns and files.

---

## Key takeaways

1. Tune by **measuring**, not by guessing settings. The Spark UI and `explain()` are your tools.
2. Reduce the work first: select early, filter early, rely on **column pruning** and **predicate pushdown**.
3. `repartition` shuffles and balances. `coalesce` only merges and does not shuffle.
4. Leave **AQE** on. It coalesces shuffle partitions, switches join strategies and handles skew.
5. **Skew** (one key dominating) is the classic cause of one slow task. Check key distribution, filter junk keys, broadcast, or salt.
6. **Cache** only data reused by several actions, and release it.
7. Avoid **small files**: coalesce before writing, partition by low-cardinality columns, compact regularly.
8. Prefer built-ins to UDFs, and avoid `collect()` on large data.

## Interview questions

<details><summary><b>1.</b> A Spark job has one task running much longer than the others. What is the likely cause and fix?</summary>

Data skew: one key has far more rows, so one partition does most of the work. Confirm with the key distribution or the Spark UI task metrics. Fix with AQE skew handling, filtering junk keys, a broadcast join, or salting.
</details>

<details><summary><b>2.</b> <code>repartition</code> versus <code>coalesce</code>?</summary>

`repartition` does a full shuffle and can increase or decrease partitions with even sizes. `coalesce` only reduces partitions by merging existing ones without a shuffle, so it is cheaper but can be uneven.
</details>

<details><summary><b>3.</b> What is Adaptive Query Execution?</summary>

A runtime optimisation that uses real statistics collected after each shuffle to coalesce small partitions, switch join strategies (for example to broadcast) and split skewed partitions.
</details>

<details><summary><b>4.</b> What does <code>spark.sql.shuffle.partitions</code> control?</summary>

The number of partitions produced by shuffles in DataFrame and SQL operations such as joins and aggregations. The default is 200. With AQE, small results are coalesced automatically.
</details>

<details><summary><b>5.</b> When should you cache a DataFrame?</summary>

When an expensive result is used by multiple actions and fits in memory. Cache after the expensive step and unpersist when done. Do not cache data used once.
</details>

<details><summary><b>6.</b> What is predicate pushdown?</summary>

Passing filter conditions to the data source so it can skip data that cannot match, for example Parquet row groups excluded using min and max statistics. It appears as `PushedFilters` in the plan.
</details>

<details><summary><b>7.</b> Why are many small files a problem?</summary>

Each file adds listing and open overhead and usually its own task, so read performance and metadata operations degrade. Compact files and avoid over-partitioning.
</details>

<details><summary><b>8.</b> What is salting, and when does it not work?</summary>

Adding a random suffix to a hot key so its rows spread over several partitions, aggregating on the salted key, then aggregating again. It works for combinable aggregates (sum, count, min, max) but not for ones like median or exact distinct count.
</details>

## Official documentation

- [Performance tuning (SQL)](https://spark.apache.org/docs/latest/sql-performance-tuning.html) · [Tuning Spark](https://spark.apache.org/docs/latest/tuning.html)
- [Adaptive Query Execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution)
- [Monitoring and the Spark UI](https://spark.apache.org/docs/latest/web-ui.html) · [Configuration](https://spark.apache.org/docs/latest/configuration.html)
- [Parquet data source](https://spark.apache.org/docs/latest/sql-data-sources-parquet.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Medallion Pipeline with Delta Lake](08-medallion-pipeline-with-delta-lake.md) | [Module home](README.md#topics-covered) | [Module Review and Interview Prep →](10-module-review-and-interview-prep.md) |
