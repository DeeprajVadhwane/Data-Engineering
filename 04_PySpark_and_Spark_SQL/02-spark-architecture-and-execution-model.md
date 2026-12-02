# 02 · Spark Architecture and Execution Model

> **Module 04 · Topic 02 of 10** &nbsp;|&nbsp; Reading time: ~60 min &nbsp;|&nbsp; Level: Beginner to Intermediate

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Why Spark and Distributed Processing](01-why-spark-and-distributed-processing.md) &nbsp;·&nbsp; [Next: DataFrames, Reading and Writing Data →](03-dataframes-reading-and-writing-data.md)

![Spark architecture: a driver plans the work and executors run the tasks](assets/diagrams/svg/02-spark-architecture.svg)

## What you will learn

- The parts of a Spark application: **driver, executors and cluster manager**
- What **partitions** are, and why they decide parallelism
- **Lazy evaluation**: why `filter()` does nothing until you ask for a result
- **Transformations versus actions**, and **narrow versus wide** transformations
- How code becomes **jobs, stages and tasks**, and why a **shuffle** splits a job in two
- How to read a **query plan** with `explain()`

---

## 1. The business problem

Asha's first Spark job on a bigger copy of the data behaves in ways that surprise her.

| What she sees | What she expects | What is really happening |
|---|---|---|
| A 12-line transformation finishes **instantly** | It to take minutes | Nothing has run yet. Spark only recorded the plan |
| The job then runs for 20 minutes at the **last line** | The slow part to be where she wrote it | The work runs at the first *action*, not where the logic was written |
| One step splits into **two stages** in the Spark UI | One step | A `groupBy` needs rows with the same key together, which forces a shuffle |
| Adding more machines does not help one stage | More machines, faster job | Each stage only has as many parallel tasks as there are partitions |

All four are explained by one model. This topic builds it, because every later topic (joins, tuning, Delta) depends on it.

---

## 2. The architecture

A Spark application has three kinds of participant.

| Component | Role | Analogy |
|---|---|---|
| **Driver** | Runs your program, builds the plan, splits it into tasks, tracks progress and collects results | The project manager |
| **Executors** | Worker processes that run tasks on partitions of data, and keep cached data in memory | The team members |
| **Cluster manager** | Allocates machines and resources to the application (YARN, Kubernetes, Databricks, or Spark's standalone manager) | The facilities department |

![How a Spark job flows](assets/diagrams/svg/02-job-stage-task.svg)

The flow of one application:

1. Your code starts a **SparkSession** on the **driver**.
2. The driver asks the **cluster manager** for executors.
3. You write transformations and call an action.
4. The driver turns the work into **stages** and **tasks** and sends tasks to **executors**.
5. Executors run tasks on their **partitions** and send results back to the driver.

In **local mode** (used in this module) the driver and executors are threads inside one process, but the model is exactly the same.

---

## 3. Partitions

Spark does not see a table as one block. It sees a **collection of partitions**, each a slice of the rows. **One task processes one partition**, so the number of partitions sets how much work can happen in parallel.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
tables = load_tables(spark)
items = tables["order_items"]

print("order_items partitions:        ", items.rdd.getNumPartitions())
print("after repartition(8):          ", items.repartition(8).rdd.getNumPartitions())
print("after coalesce(1):             ", items.coalesce(1).rdd.getNumPartitions())
```

```text
order_items partitions:         2
after repartition(8):           8
after coalesce(1):              1
```

| Method | What it does | Shuffles? |
|---|---|---|
| `repartition(n)` | Redistributes rows into exactly `n` partitions, evenly | **Yes** |
| `coalesce(n)` | Merges partitions down to `n` without a full shuffle | No |

A rule of thumb for real data is a few partitions per CPU core, each around 100-200 MB. Too few partitions waste cores. Too many create tiny tasks whose overhead dominates ([Topic 09](09-performance-and-tuning.md)).

---

## 4. Lazy evaluation

Spark separates **describing** work from **doing** it.

| Kind | What it does | Runs work? | Examples |
|---|---|---|---|
| **Transformation** | Defines a new DataFrame from an existing one | **No**, it only adds to the plan | `select`, `filter`/`where`, `withColumn`, `join`, `groupBy`, `orderBy` |
| **Action** | Asks for a result | **Yes**, it triggers a job | `show`, `count`, `collect`, `write`, `first`, `take` |

![Lazy evaluation: transformations build a plan, an action runs it](assets/diagrams/svg/02-lazy-evaluation.svg)

The following experiment proves it. An **accumulator** is a counter that tasks can add to. We attach one to a `map` step and watch when it changes.

```python
sc = spark.sparkContext
counter = sc.accumulator(0)

def tick(value):
    counter.add(1)          # runs once for every row a task processes
    return value

rdd = sc.parallelize(range(1773), 2).map(tick)      # a transformation

print("after map()    counter =", counter.value)    # nothing has run yet

rows = rdd.count()                                  # an action
print("after count()  counter =", counter.value, "  rows =", rows)
```

```text
after map()    counter = 0
after count()  counter = 1773   rows = 1773
```

The counter is still `0` after `map()`. Only `count()` made Spark run the tasks. The same applies to DataFrames: `df.where(...).select(...)` returns immediately, and no data is read until an action.

### Why Spark is lazy

| Benefit | Explanation |
|---|---|
| **Optimisation** | Spark sees the whole plan before running anything, so it can reorder, combine and skip steps (for example, filter early and read only the needed columns) |
| **Efficiency** | Intermediate results are not materialised unless needed |
| **Fault tolerance** | The plan is a recipe (the **lineage**). If a partition is lost, Spark recomputes it from the recipe |

### The cost of laziness

| Consequence | What to do |
|---|---|
| An error appears at the **action**, not at the line that caused it | When debugging, call `.show()` or `.count()` after each step |
| The same plan **reruns** for every action | `count()` then `show()` reads and computes twice. Cache a DataFrame you reuse ([Topic 09](09-performance-and-tuning.md)) |
| Timing the transformation line measures nothing | Time the action |

---

## 4a. Reading a plan with `explain()`

`explain()` prints what Spark intends to run, **without running it**. Read plans from the **bottom up**: the scan is at the bottom and the result is at the top.

A filter and a column selection:

```python
narrow = items.where(F.col("quantity") > 1).select("order_id", "quantity")
narrow.explain()
```

```text
== Physical Plan ==
*(1) Project [order_id#16L, quantity#19L]
+- *(1) Filter (isnotnull(quantity#19L) AND (quantity#19L > 1))
   +- *(1) Scan ExistingRDD[order_id#16L,line_no#17L,product_id#18L,quantity#19L,unit_price#20]
```

Read it from the bottom: scan the data, filter rows, project two columns. Each step works on one partition at a time. A `groupBy` is different:

```python
wide = items.groupBy("product_id").agg(F.sum("quantity").alias("units"))
wide.explain()
```

```text
== Physical Plan ==
AdaptiveSparkPlan isFinalPlan=false
+- HashAggregate(keys=[product_id#18L], functions=[sum(quantity#19L)])
   +- Exchange hashpartitioning(product_id#18L, 4), ENSURE_REQUIREMENTS, [plan_id=76]
      +- HashAggregate(keys=[product_id#18L], functions=[partial_sum(quantity#19L)])
         +- Project [product_id#18L, quantity#19L]
            +- Scan ExistingRDD[order_id#16L,line_no#17L,product_id#18L,quantity#19L,unit_price#20]
```

> [!NOTE]
> The numbers after column names (`product_id#18L`) and `plan_id` are internal ids that change between runs. Read the operator names, not the numbers.

The line that matters is **`Exchange hashpartitioning(product_id, 4)`**. An **Exchange** is a **shuffle**. Reading from the bottom:

1. `HashAggregate (partial_sum)`: each partition first totals its own rows per product. This **shrinks the data before it moves**.
2. `Exchange hashpartitioning`: rows with the same `product_id` are sent to the same partition, across the network in a cluster.
3. `HashAggregate (sum)`: the partial totals for each product are added together.

`AdaptiveSparkPlan` is Adaptive Query Execution, which lets Spark improve the plan while the job runs ([Topic 09](09-performance-and-tuning.md)).

---

## 5. Narrow and wide transformations

| | **Narrow** | **Wide** |
|---|---|---|
| **Each output partition depends on** | One input partition | Many input partitions |
| **Data movement** | None | **Shuffle**: rows move across the network |
| **Examples** | `select`, `filter`, `withColumn`, `map`, `union` | `groupBy`, `join` (usually), `distinct`, `orderBy`, `repartition`, window functions with `partitionBy` |
| **Cost** | Cheap, pipelined | The expensive operation in Spark |

![Narrow and wide transformations](assets/diagrams/svg/02-narrow-vs-wide.svg)

**Why the shuffle exists.** To total revenue per region, all rows for `West` must be in one place. They are scattered across partitions, so Spark must **redistribute rows by key**. A shuffle writes data to disk on the sending side, moves it across the network, and reads it on the receiving side. It is the single biggest cost in most Spark jobs, which is why the optimisation advice in [Topic 09](09-performance-and-tuning.md) is largely about avoiding or shrinking shuffles.

---

## 6. Jobs, stages and tasks

| Term | Meaning | How it is created |
|---|---|---|
| **Job** | The work triggered by one action | One per action (Adaptive Execution can split it) |
| **Stage** | A set of steps that can run without a shuffle | A job is cut into stages **at each shuffle** |
| **Task** | One stage applied to one partition | One per partition in that stage |

So: **an action creates a job, shuffles cut the job into stages, and each stage becomes one task per partition.**

We can see this directly. Spark's status tracker reports the stages and the tasks in each one. Adaptive Execution is switched off here only so that the counts are stable and easy to read. The queries are rebuilt after the setting changes, because a plan that was already built keeps its old settings.

```python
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
```

```text
filter + select (narrow)     stages: 1   tasks per stage: [2]
groupBy (wide)               stages: 2   tasks per stage: [2, 4]
```

- The narrow query is **one stage with 2 tasks**, because the data has 2 partitions.
- The `groupBy` is **two stages**: the first (2 tasks) reads and partially aggregates each partition, and the second (**4 tasks**) combines the shuffled results. Four is the value of `spark.sql.shuffle.partitions`, which this module sets low for small data. Its default is 200.

That second number is the shuffle partition setting, and it is the most commonly tuned Spark parameter.

---

## 7. Fault tolerance

If an executor dies, Spark does not fail the job. Each partition's **lineage** is known: a chain of transformations from the source data. Spark reruns the lost tasks on another executor, recomputing only what was lost. This is why transformations must be **deterministic**, giving the same result when rerun, which echoes the idempotency rule from [Module 02, Topic 08](../02_SQL_for_Data_Engineers/08-modelling-and-loading-with-sql.md).

---

## 8. The Spark UI

Every running application has a web interface (port 4040 by default in a cluster) showing jobs, stages, tasks, data read and written, shuffle sizes and the SQL plan. It is how you find the slow stage and the skewed task, and Topic 09 relies on it. This module turns the UI off in local mode to keep runs quiet, but you can enable it by removing `spark.ui.enabled=false` in `xyz_spark.py`.

---

## 9. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Laziness hides cost** | A line that looks cheap may trigger a huge shuffle later. Always check `explain()` for heavy pipelines |
| **Repeated actions repeat work** | Cache DataFrames that several actions use |
| **`collect()` can crash the driver** | It pulls all results into the driver's memory. Use `show()`, `take()` or write to storage for large data |
| **Partition count mismatch** | Too few partitions leave cores idle. Too many create overhead |
| **Shuffle partitions default (200)** | Wasteful for small data and too few for very large data. Adaptive Execution helps, but know the setting |
| **Non-deterministic code** | Random values or external calls inside transformations can give different results when a task is retried |
| **Python workers** | Python functions (UDFs) run in separate Python processes with data copied across, which is slower than built-in functions ([Topic 04](04-transformations-and-column-expressions.md)) |

## 10. Real-world applications

- **Diagnosing slow jobs:** find the stage with the longest tasks in the UI, then see which transformation caused its shuffle.
- **Designing pipelines:** put filters and column selection before joins so less data is shuffled.
- **Capacity planning:** estimate the partitions and memory needed per stage.
- **Debugging failures:** an executor-lost error is retried through lineage, but a persistent failure points to a skewed partition or too little memory.

---

## Key takeaways

1. A Spark application has a **driver** (plans and coordinates), **executors** (run tasks) and a **cluster manager** (provides machines).
2. Data is split into **partitions**. **One task runs per partition**, so partitions set parallelism.
3. **Transformations** are lazy and only build a plan. **Actions** trigger execution. Errors and costs appear at the action.
4. **Narrow** transformations work within a partition. **Wide** ones (`groupBy`, `join`, `distinct`, `orderBy`) need a **shuffle**.
5. An action creates a **job**. Each shuffle cuts it into **stages**. Each stage runs one **task per partition**.
6. `explain()` shows the plan without running it. Read it from the bottom, and look for **`Exchange`**.
7. The **lineage** lets Spark recompute lost partitions, so transformations should be deterministic.

## Interview questions

<details><summary><b>1.</b> Describe the Spark architecture.</summary>

A driver program creates the SparkSession, builds the execution plan and schedules tasks. A cluster manager allocates resources. Executors on worker nodes run the tasks on partitions of data, cache data and return results to the driver.
</details>

<details><summary><b>2.</b> What is lazy evaluation and why does Spark use it?</summary>

Transformations only record a plan, and execution happens when an action is called. It lets Spark optimise the whole plan, avoid unnecessary intermediate results and recompute lost partitions from lineage.
</details>

<details><summary><b>3.</b> Give examples of transformations and actions.</summary>

Transformations: `select`, `filter`, `withColumn`, `join`, `groupBy`. Actions: `show`, `count`, `collect`, `write`, `take`.
</details>

<details><summary><b>4.</b> What is the difference between narrow and wide transformations?</summary>

A narrow transformation computes each output partition from one input partition, with no data movement. A wide one needs data from many input partitions and so triggers a shuffle.
</details>

<details><summary><b>5.</b> What is a shuffle and why is it expensive?</summary>

Redistribution of rows across partitions, typically by key, needed by operations such as `groupBy` and joins. It writes to disk, transfers data over the network and reads it back, and it creates a stage boundary.
</details>

<details><summary><b>6.</b> Explain jobs, stages and tasks.</summary>

An action triggers a job. The job is divided into stages at shuffle boundaries. Each stage is executed as a set of tasks, one per partition.
</details>

<details><summary><b>7.</b> <code>repartition</code> versus <code>coalesce</code>?</summary>

`repartition(n)` does a full shuffle and can increase or decrease partitions evenly. `coalesce(n)` only reduces partitions by merging, without a full shuffle, so it is cheaper but may leave uneven partitions.
</details>

<details><summary><b>8.</b> How does Spark recover from a failed executor?</summary>

It reruns the lost tasks on other executors, recomputing the affected partitions from their lineage, the recorded chain of transformations from the source.
</details>

<details><summary><b>9.</b> Why can calling <code>collect()</code> on a large DataFrame fail?</summary>

It brings all rows to the driver, which has limited memory. Use `show()`, `take(n)`, aggregation before collecting, or write results to storage.
</details>

## Official documentation

- [Cluster mode overview](https://spark.apache.org/docs/latest/cluster-overview.html)
- [RDD programming guide: transformations, actions and shuffle](https://spark.apache.org/docs/latest/rdd-programming-guide.html)
- [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Web UI](https://spark.apache.org/docs/latest/web-ui.html)
- [EXPLAIN statement](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Why Spark and Distributed Processing](01-why-spark-and-distributed-processing.md) | [Module home](README.md#topics-covered) | [DataFrames, Reading and Writing Data →](03-dataframes-reading-and-writing-data.md) |
