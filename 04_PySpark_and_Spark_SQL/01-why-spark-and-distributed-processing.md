# 01 · Why Spark and Distributed Processing

> **Module 04 · Topic 01 of 10** &nbsp;|&nbsp; Reading time: ~45 min &nbsp;|&nbsp; Level: Beginner

[Module home](README.md) &nbsp;·&nbsp; [Next: Spark Architecture and Execution Model →](02-spark-architecture-and-execution-model.md)

![Spark spreads one big job across many machines](assets/diagrams/svg/01-single-machine-vs-cluster.svg)

## What you will learn

- Why one machine stops being enough, and what **distributed processing** means
- A short history: **MapReduce, Hadoop and Spark**
- What Spark is made of: Core, SQL and DataFrames, Streaming, MLlib
- Where Spark runs in practice, and how this module runs it on your laptop
- How to start a **SparkSession** and run a first query in both **PySpark** and **Spark SQL**

---

## 1. The business problem

XYZ Company has grown. The orders table that Asha queried in [Module 02](../02_SQL_for_Data_Engineers/README.md) had 916 rows. The company now expects this.

| Today | Next year | What breaks |
|---|---|---|
| 916 orders, 1,773 lines | 900 million order lines | A single machine cannot hold the data in memory |
| One CSV of a few KB | Thousands of files, terabytes | Reading takes hours on one disk |
| A query finishes instantly | The same query takes all night | Throwing a faster CPU at it only helps up to a point |
| One analyst | Dozens of pipelines and users at once | One server becomes the bottleneck for everyone |

Two options exist. **Scale up**: buy a bigger machine. It is simple, but it has a ceiling and gets very expensive. **Scale out**: split the data and the work across many ordinary machines that work at the same time. This is **distributed processing**, and Apache Spark is the most widely used engine for it.

---

## 2. What is distributed processing?

The idea is divide and conquer.

1. **Split** the data into pieces called **partitions**.
2. Give each piece to a different worker.
3. Each worker processes its own piece **in parallel**.
4. **Combine** the partial results.

A revenue-by-region question shows it. Each worker totals revenue per region for its own partition. A final step adds the partial totals per region. Nobody ever needs the whole table in one place.

| | Single machine | Cluster |
|---|---|---|
| **Data limit** | Memory and disk of one machine | Add machines to add capacity |
| **Speed** | One set of cores | Many sets of cores working together |
| **Failure** | The machine dies, the job dies | A worker dies, its work is rerun elsewhere |
| **Complexity** | Low | Network, coordination, data movement |

The last row is the cost. Distribution adds complexity, and most of this module is about understanding where that complexity shows up, especially when data has to **move between machines** (a shuffle, [Topic 02](02-spark-architecture-and-execution-model.md)).

---

## 3. A short history

| Year | Event | Why it mattered |
|---|---|---|
| 2003-2004 | Google publishes the Google File System and **MapReduce** papers | Shows that ordinary machines can process huge data with a simple model |
| 2006 | **Hadoop** (HDFS and MapReduce) is released as open source | Brings the idea to everyone |
| 2009 | **Spark** starts at UC Berkeley's AMPLab | Goal: make iterative and interactive jobs much faster |
| 2010 | Spark is open sourced | |
| 2014 | Spark becomes a top-level Apache project, and Spark 1.0 is released | |
| 2016 | **Spark 2.0** unifies the APIs around DataFrames and Datasets | The model used in this module |
| 2020 | **Spark 3.0** adds Adaptive Query Execution and more | Smarter automatic optimisation |
| 2025 | **Spark 4.0** | Current major line |

### Why Spark replaced MapReduce

MapReduce wrote intermediate results to disk between every step. A job with many steps spent most of its time reading and writing files. Spark keeps intermediate data **in memory** where it can, plans the whole job as a graph before running it, and offers a much friendlier API. For multi-step work, that made it many times faster and far easier to write.

---

## 4. What is Spark?

**Apache Spark** is an open-source engine for large-scale data processing. You write code in Python, SQL, Scala, Java or R. Spark plans the work, splits it into tasks, runs them across a cluster and returns the result.

![The Spark stack](assets/diagrams/svg/01-spark-stack.svg)

| Component | Purpose | Used in this module |
|---|---|---|
| **Spark Core** | Scheduling, memory, fault tolerance, the base engine | Behind everything |
| **Spark SQL and DataFrames** | Structured data with SQL or a DataFrame API, with a query optimiser | **Topics 03-09** |
| **Structured Streaming** | Continuous processing of data as it arrives | Mentioned in Topic 08 |
| **MLlib** | Machine learning on large data | Out of scope |

### PySpark

**PySpark** is the Python API for Spark. You write Python, and Spark runs the heavy work on its own engine (a JVM process), not in the Python interpreter. This is the important point from [Topic 01 of Module 03](../03_Python_for_Data_Engineers/01-introduction-to-python-for-data-engineering.md): Python coordinates, and an engine does the work.

### SQL or DataFrames?

Both go through the same optimiser and produce the same plan, so they perform the same. Data engineers use both: SQL for set-based logic, and DataFrame code where Python control flow, functions and reuse help. You will do the same work both ways in this module, and compare it with the SQL you wrote in Module 02.

---

## 5. Where Spark runs

| Environment | What it is |
|---|---|
| **Databricks** | Managed Spark platform with notebooks, Delta Lake and jobs |
| **Cloud services** | Amazon EMR, Google Dataproc, Azure Synapse and Microsoft Fabric |
| **Your own cluster** | Spark on Kubernetes or YARN |
| **Local mode** | Spark inside one process on your computer, for learning and testing |

In a cluster, a **cluster manager** (Databricks, Kubernetes, YARN) allocates machines to Spark. This module uses **local mode**: the same code and the same engine, but on your laptop with a few threads. Everything you learn transfers to a cluster, only the scale changes.

> [!NOTE]
> Local mode is the right place to **learn and test** logic. Its performance is not representative. A cluster gets its speed from many machines, and with 1,773 rows no engine is faster than a plain Python loop. The point of this module is to learn how Spark thinks.

---

## 6. Setup

You need Python 3.8+ and **Java** (Spark runs on the JVM). Use Java 17 or newer with current Spark versions.

```bash
java -version          # Java 17 or newer
pip install pyspark    # includes Spark itself, enough for local mode
```

All examples use two small helpers in [`examples/xyz_spark.py`](examples/xyz_spark.py):

| Helper | What it does |
|---|---|
| `get_spark()` | Starts a local SparkSession with sensible small-data settings |
| `load_tables(spark)` | Loads the XYZ tables from Module 02 as DataFrames and registers them as SQL views |

The data is identical to Module 02, so every result can be checked against it.

---

## 7. The SparkSession

The **SparkSession** is the entry point to everything: it reads data, runs SQL and holds the configuration. You create one per application.

```python
from xyz_spark import get_spark, load_tables

spark = get_spark()
print("Master:  ", spark.sparkContext.master)
print("App name:", spark.sparkContext.appName)
print("Default parallelism:", spark.sparkContext.defaultParallelism)
```

```text
Master:   local[2]
App name: xyz
Default parallelism: 2
```

`local[2]` means "run locally with two worker threads". On a real cluster this would be the cluster manager's address. The default parallelism is the number of tasks Spark will run at the same time.

Now load the XYZ tables:

```python
tables = load_tables(spark)

for name, frame in tables.items():
    print(f"{name:<18} {frame.count():>6} rows   {len(frame.columns)} columns")
```

```text
customers              60 rows   6 columns
products               16 rows   4 columns
orders                916 rows   6 columns
order_items          1773 rows   5 columns
returns               119 rows   5 columns
raw_orders_stage       10 rows   7 columns
```

The counts match Module 02: 916 orders, 1,773 order lines, 119 returns.

---

## 8. A first query, two ways

Module 02's question: **revenue by region for completed orders**. First with the **DataFrame API**:

```python
from pyspark.sql import functions as F

revenue = (
    tables["orders"]
    .where(F.col("status") == "completed")
    .join(tables["order_items"], "order_id")
    .join(tables["customers"], "customer_id")
    .groupBy("region")
    .agg(F.round(F.sum(F.col("quantity") * F.col("unit_price")), 1).alias("revenue"))
    .orderBy("region")
)

revenue.show()
```

```text
+------+---------+
|region|  revenue|
+------+---------+
|  East|1179726.9|
| North| 775357.2|
| South|1682979.6|
|  West|1566381.8|
+------+---------+
```

The same question in **Spark SQL**. The tables were registered as views by `load_tables`, so the SQL is the same style as Module 02:

```python
revenue_sql = spark.sql("""
    SELECT c.region,
           ROUND(SUM(oi.quantity * oi.unit_price), 1) AS revenue
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    JOIN customers   AS c  ON c.customer_id = o.customer_id
    WHERE o.status = 'completed'
    GROUP BY c.region
    ORDER BY c.region
""")

revenue_sql.show()
print("Same answer:", revenue.collect() == revenue_sql.collect())
```

```text
+------+---------+
|region|  revenue|
+------+---------+
|  East|1179726.9|
| North| 775357.2|
| South|1682979.6|
|  West|1566381.8|
+------+---------+

Same answer: True
```

Two different languages, one result. Both were turned into the same internal plan by Spark's optimiser, which [Topic 02](02-spark-architecture-and-execution-model.md) and [Topic 09](09-performance-and-tuning.md) explore.

### Comparing with Module 02

| Idea | Module 02 (SQLite) | Module 04 (Spark) |
|---|---|---|
| Where it runs | One process, one file | Many workers, many files |
| Query language | SQL | SQL **and** the DataFrame API |
| Data size | Fits in memory | Larger than one machine |
| Speed trick | Indexes | Partitioning, columnar files, fewer shuffles |
| Transactions | Yes | On tables with Delta Lake ([Topic 08](08-medallion-pipeline-with-delta-lake.md)) |

---

## 9. When to use Spark, and when not to

| Use Spark when | Do not use Spark when |
|---|---|
| Data is too large for one machine, or growing toward it | The data fits comfortably in a database or in pandas |
| Many large files must be processed in parallel | You need millisecond lookups of single rows (use a database) |
| You need one engine for batch and streaming | The job is a small script that runs in seconds |
| You work on a lakehouse (Delta Lake, Databricks) | Setup and cost outweigh the benefit |

A common rule: start with the simplest tool that works (SQLite, PostgreSQL, pandas), and move to Spark when data volume or throughput makes that tool the bottleneck.

---

## 10. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Overhead** | Starting Spark and planning a job costs seconds. Tiny data is slower in Spark than in plain Python |
| **Data movement** | Moving data between machines (shuffles) is the main cost. Topic 02 and Topic 09 are about this |
| **Memory** | Executors need enough memory for their partitions. Too little causes spilling to disk or failures |
| **Lazy execution** | Errors and slowness appear at the action, not where the mistake was written |
| **Operational cost** | Clusters cost money. Idle or oversized clusters are a common waste |
| **Not a database** | Spark processes data. It does not replace a transactional database for serving applications |
| **Version differences** | Behaviour and defaults change between major versions. Check the documentation for yours |

## 11. Real-world applications

- **ETL and ELT at scale:** cleaning and joining terabytes of raw files into analytics tables.
- **Lakehouse pipelines:** bronze, silver and gold layers on Delta Lake.
- **Streaming:** processing events from Kafka or cloud queues in near real time.
- **Feature engineering for ML:** computing features over huge histories.
- **Data quality at scale:** running validation rules over every incoming batch.

---

## Key takeaways

1. A single machine has a ceiling. **Distributed processing** splits data into partitions and processes them in parallel across machines.
2. Spark followed MapReduce and is faster for multi-step jobs because it plans the whole job and keeps data in memory.
3. **Spark SQL and DataFrames** are the part you will use most. SQL and the DataFrame API give the same result and the same plan.
4. **PySpark** is Python code that tells a separate engine what to do. Python coordinates, and Spark does the heavy lifting.
5. A **SparkSession** is the entry point. Local mode runs the real engine on your laptop for learning and testing.
6. Distribution has a cost: coordination and **data movement**. Understanding that cost is the heart of Spark skill.
7. Use Spark when data or throughput demand it, not by default.

## Interview questions

<details><summary><b>1.</b> What is Apache Spark, and what problem does it solve?</summary>

An open-source distributed data processing engine. It splits large data into partitions, processes them in parallel across a cluster, and combines the results, so that datasets larger than one machine can be processed quickly and fault-tolerantly.
</details>

<details><summary><b>2.</b> How does Spark differ from Hadoop MapReduce?</summary>

MapReduce writes intermediate results to disk after every step. Spark plans the whole job as a graph and keeps intermediate data in memory where possible, which is much faster for multi-step and iterative workloads. Spark also has higher-level APIs (SQL, DataFrames) and supports streaming and ML in one engine.
</details>

<details><summary><b>3.</b> What is a SparkSession?</summary>

The unified entry point to Spark functionality since Spark 2.0. It is used to create DataFrames, read data, run SQL and set configuration.
</details>

<details><summary><b>4.</b> What is PySpark, and where does the work actually run?</summary>

The Python API for Spark. The Python code builds a description of the work, and the Spark engine (running on the JVM, on the executors) performs it. Heavy computation does not run in the Python interpreter.
</details>

<details><summary><b>5.</b> Spark SQL versus the DataFrame API: which is faster?</summary>

Neither. Both are compiled by the same Catalyst optimiser into the same physical plan, so equivalent queries perform the same. Choose by readability and the task.
</details>

<details><summary><b>6.</b> When would you not use Spark?</summary>

When data fits in one machine and a database or pandas is enough, for low-latency single-row lookups, or for small jobs where startup and planning overhead dominate.
</details>

<details><summary><b>7.</b> What is local mode?</summary>

Running Spark inside a single process on one machine with a few threads. It uses the same engine and API, so it is ideal for learning and testing, but its performance does not represent a cluster.
</details>

## Official documentation

- [Apache Spark documentation](https://spark.apache.org/docs/latest/) · [Spark SQL, DataFrames and Datasets Guide](https://spark.apache.org/docs/latest/sql-programming-guide.html)
- [PySpark documentation](https://spark.apache.org/docs/latest/api/python/index.html) · [Quick Start](https://spark.apache.org/docs/latest/quick-start.html)
- [Cluster mode overview](https://spark.apache.org/docs/latest/cluster-overview.html)
- [Databricks documentation](https://docs.databricks.com/)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Module home](README.md) | [Module home](README.md#topics-covered) | [Spark Architecture and Execution Model →](02-spark-architecture-and-execution-model.md) |
