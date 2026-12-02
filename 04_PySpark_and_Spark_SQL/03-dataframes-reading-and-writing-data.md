# 03 · DataFrames, Reading and Writing Data

> **Module 04 · Topic 03 of 10** &nbsp;|&nbsp; Reading time: ~60 min &nbsp;|&nbsp; Level: Beginner to Intermediate

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Spark Architecture and Execution Model](02-spark-architecture-and-execution-model.md) &nbsp;·&nbsp; [Next: Transformations and Column Expressions →](04-transformations-and-column-expressions.md)

![A DataFrame is a distributed table with a schema](assets/diagrams/svg/03-dataframe-anatomy.svg)

## What you will learn

- What a **DataFrame** is, and how a **schema** describes it
- How to create DataFrames and **define schemas explicitly**
- How to read **CSV, JSON and Parquet**, and handle bad rows
- How to **write** data, and what the **save modes** do
- How **partitioned folders** work, and how Spark skips data it does not need

---

## 1. The business problem

A partner delivers order files, and the data engineer must turn them into something the company can trust. Three things go wrong in the first week.

| Problem | Example | Why it hurts |
|---|---|---|
| Everything arrives as text | `order_id` read as a string, so `"10"` sorts before `"9"` | Wrong sorting, failed joins, wrong sums |
| Bad rows | A date column contains `not-a-date` | The pipeline crashes, or worse, silently loads wrong data |
| Re-running a load | The same file loaded twice | Duplicate orders. Revenue is doubled |
| Slow reads | Every report scans every column of a huge CSV | Cost and waiting time grow with the data |

The fixes are in this topic: **explicit schemas**, **a read mode that decides what happens to bad rows**, **correct save modes**, and **columnar, partitioned storage**.

---

## 2. What is a DataFrame?

A **DataFrame** is a distributed table: rows and named, typed columns, split into partitions across the cluster. It is the same idea as a SQL table or a pandas DataFrame, with three important differences.

| Property | Meaning |
|---|---|
| **Distributed** | Rows live in partitions, spread over executors |
| **Immutable** | You never change a DataFrame. Each transformation returns a **new** one |
| **Lazy** | A DataFrame is a **plan** for producing rows, not the rows themselves ([Topic 02](02-spark-architecture-and-execution-model.md)) |

The **schema** is the list of column names, data types and whether each can be null. It is what lets Spark check your code, optimise it and store data compactly.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
tables = load_tables(spark)
orders = tables["orders"]

orders.printSchema()
orders.show(3)
print(orders.dtypes[:3])
```

```text
root
 |-- order_id: long (nullable = true)
 |-- customer_id: long (nullable = true)
 |-- order_date: string (nullable = true)
 |-- status: string (nullable = true)
 |-- channel: string (nullable = true)
 |-- shipping_fee: double (nullable = true)

+--------+-----------+----------+---------+-------+------------+
|order_id|customer_id|order_date|   status|channel|shipping_fee|
+--------+-----------+----------+---------+-------+------------+
|       1|         60|2025-07-01|completed|    app|        49.0|
|       2|         37|2025-07-01|completed|    app|         0.0|
|       3|         43|2025-07-01|completed|    app|         0.0|
+--------+-----------+----------+---------+-------+------------+
only showing top 3 rows
[('order_id', 'bigint'), ('customer_id', 'bigint'), ('order_date', 'string')]
```

`order_date` is a **string** here, the same as in the SQLite database in Module 02. [Topic 04](04-transformations-and-column-expressions.md) converts it to a real date. Notice that `printSchema()` and `show()` are actions that print directly. They return nothing.

### Spark data types

| Spark type | Python equivalent | Example |
|---|---|---|
| `StringType` | `str` | `'West'` |
| `LongType` / `IntegerType` | `int` | `1001` |
| `DoubleType` / `DecimalType(p, s)` | `float` / `Decimal` | `499.99` |
| `BooleanType` | `bool` | `True` |
| `DateType` / `TimestampType` | `date` / `datetime` | `2025-12-01` |
| `ArrayType`, `MapType`, `StructType` | list, dict, nested record | `["a", "b"]` |

For **money**, prefer `DecimalType` over `DoubleType`: floating-point numbers cannot represent most decimals exactly, which is how totals end up a cent off.

---

## 3. Creating DataFrames

From Python data, with the schema written as a short **DDL string**:

```python
rows = [(1001, "Meera Iyer", "West", 1200.5),
        (1002, "Rohan Shah", "East", 800.0),
        (1003, "Anika Gupta", None, 500.0)]

df = spark.createDataFrame(rows, "order_id long, customer string, region string, amount double")
df.show()
df.printSchema()
```

```text
+--------+-----------+------+------+
|order_id|   customer|region|amount|
+--------+-----------+------+------+
|    1001| Meera Iyer|  West|1200.5|
|    1002| Rohan Shah|  East| 800.0|
|    1003|Anika Gupta|  NULL| 500.0|
+--------+-----------+------+------+

root
 |-- order_id: long (nullable = true)
 |-- customer: string (nullable = true)
 |-- region: string (nullable = true)
 |-- amount: double (nullable = true)
```

The third row has `None` for the region, which Spark stores as `NULL`, with the same three-valued logic as SQL ([Module 02, Topic 02](../02_SQL_for_Data_Engineers/02-querying-fundamentals.md)).

`createDataFrame` is for tests, lookups and small tables. Real data comes from files and tables.

---

## 4. Reading files

The reading pattern is always the same:

```python
spark.read.format("csv").option("header", True).load(path)     # general form
spark.read.option("header", True).csv(path)                    # shortcut
```

To practise, write the orders as a CSV file in a temporary folder, then read it back several ways.

```python
import os, tempfile

workdir = tempfile.mkdtemp()
csv_path = os.path.join(workdir, "orders_csv")

orders.coalesce(1).write.option("header", True).csv(csv_path)

print(sorted(f for f in os.listdir(csv_path) if not f.startswith(".")) [0])
print(any(f.startswith("part-") for f in os.listdir(csv_path)))
```

```text
_SUCCESS
True
```

Notice what `csv_path` is: **a folder**, not a file. Spark writes one `part-` file per partition, plus a `_SUCCESS` marker. This is how distributed writes work: each task writes its own file in parallel. Reading a folder reads all its parts.

### Three ways to read the same file

**1. No options.** Everything is text and the header is treated as data:

```python
spark.read.csv(csv_path).show(2)
```

```text
+--------+-----------+----------+---------+-------+------------+
|     _c0|        _c1|       _c2|      _c3|    _c4|         _c5|
+--------+-----------+----------+---------+-------+------------+
|order_id|customer_id|order_date|   status|channel|shipping_fee|
|       1|         60|2025-07-01|completed|    app|        49.0|
+--------+-----------+----------+---------+-------+------------+
only showing top 2 rows
```

**2. Header and type guessing (`inferSchema`).** Spark reads the data once to guess types:

```python
guessed = spark.read.option("header", True).option("inferSchema", True).csv(csv_path)
guessed.printSchema()
```

```text
root
 |-- order_id: integer (nullable = true)
 |-- customer_id: integer (nullable = true)
 |-- order_date: date (nullable = true)
 |-- status: string (nullable = true)
 |-- channel: string (nullable = true)
 |-- shipping_fee: double (nullable = true)
```

It guessed `integer` for the ids, where the original was `long`, and it read an extra pass over the data to do so. On a large file that is slow, and the guess depends on the sample. A column that is numeric today can be guessed as text tomorrow if one bad value appears.

**3. An explicit schema (recommended for pipelines).** You state the types, so the result is the same on every run and no extra pass is needed:

```python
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
```

```text
root
 |-- order_id: long (nullable = true)
 |-- customer_id: long (nullable = true)
 |-- order_date: date (nullable = true)
 |-- status: string (nullable = true)
 |-- channel: string (nullable = true)
 |-- shipping_fee: double (nullable = true)

+--------+-----------+----------+---------+-------+------------+
|order_id|customer_id|order_date|   status|channel|shipping_fee|
+--------+-----------+----------+---------+-------+------------+
|       1|         60|2025-07-01|completed|    app|        49.0|
|       2|         37|2025-07-01|completed|    app|         0.0|
+--------+-----------+----------+---------+-------+------------+
only showing top 2 rows
```

The same schema can be written as a DDL string: `"order_id long, customer_id long, order_date date, status string, channel string, shipping_fee double"`.

| Approach | Types | Speed | Use for |
|---|---|---|---|
| No options | All strings | Fast | Never in a pipeline |
| `inferSchema` | Guessed | Slower, extra pass | Quick exploration |
| **Explicit schema** | **Exactly what you declare** | **Fast** | **Production pipelines** |

Parquet files carry their own schema, so they need no schema argument.

### Handling bad rows: read modes

What if a value cannot be converted to its type? CSV, JSON and similar sources have a **mode** option. This file has a bad date and a bad amount in row 2:

```python
bad_path = os.path.join(workdir, "bad.csv")
with open(bad_path, "w") as f:
    f.write("order_id,order_date,amount\n1,2025-12-01,100.5\n2,not-a-date,abc\n3,2025-12-03,75\n")

line_schema = "order_id long, order_date date, amount double"

spark.read.option("header", True).schema(line_schema).csv(bad_path).show()
```

```text
+--------+----------+------+
|order_id|order_date|amount|
+--------+----------+------+
|       1|2025-12-01| 100.5|
|       2|      NULL|  NULL|
|       3|2025-12-03|  75.0|
+--------+----------+------+
```

The default mode, **PERMISSIVE**, keeps the row and turns the unreadable values into `NULL`. That is dangerous if nobody notices. The other modes:

| Mode | Behaviour | Use when |
|---|---|---|
| `PERMISSIVE` (default) | Keep the row. Bad values become `NULL` | Together with a corrupt-record column, to **capture** bad rows |
| `DROPMALFORMED` | Silently drop bad rows | Rarely. Rows vanish without a trace |
| `FAILFAST` | Stop with an error on the first bad row | Strict pipelines where bad input must not pass |

```python
import re

try:
    spark.read.option("header", True).option("mode", "FAILFAST").schema(line_schema).csv(bad_path).collect()
except Exception as error:
    found = re.search(r"Malformed records are detected in record parsing: \[[^\]]*\]", str(error))
    print("FAILFAST stopped the read:", found.group(0) if found else str(error)[:100])
```

```text
FAILFAST stopped the read: Malformed records are detected in record parsing: [2,null,null]
```

The error names the offending record (`[2,null,null]` is row 2). The exact wording of Spark errors differs between versions.

The best pattern for pipelines is PERMISSIVE with a **corrupt-record column**, which keeps the raw text of every bad row for the reject table, the same **reject pattern** as [Module 02, Topic 07](../02_SQL_for_Data_Engineers/07-cleaning-and-validating-data.md). [Topic 07](07-cleaning-and-quality-at-scale.md) builds it.

### JSON

JSON files hold **one JSON object per line** (JSON Lines) by default.

```python
json_path = os.path.join(workdir, "orders_json")
orders.coalesce(1).write.json(json_path)

first_file = [f for f in os.listdir(json_path) if f.endswith(".json")][0]
with open(os.path.join(json_path, first_file)) as f:
    print(f.readline().strip())

spark.read.json(json_path).printSchema()
```

```text
{"order_id":1,"customer_id":60,"order_date":"2025-07-01","status":"completed","channel":"app","shipping_fee":49.0}
root
 |-- channel: string (nullable = true)
 |-- customer_id: long (nullable = true)
 |-- order_date: string (nullable = true)
 |-- order_id: long (nullable = true)
 |-- shipping_fee: double (nullable = true)
 |-- status: string (nullable = true)
```

Spark inferred the schema from the data, and the columns came back in **alphabetical order**, not the original order. Another reason to give JSON an explicit schema. Nested objects become `StructType` columns, and arrays become `ArrayType`, which [Topic 04](04-transformations-and-column-expressions.md) uses.

---

## 5. File formats

![Row-based and columnar file formats](assets/diagrams/svg/03-file-formats.svg)

| Format | Layout | Schema | Compression | Best for |
|---|---|---|---|---|
| **CSV** | Text, row by row | None (header only) | Poor | Exchanging data with other systems |
| **JSON** | Text, row by row | Self-describing but loose | Poor | APIs, semi-structured data |
| **Parquet** | **Binary, columnar** | **Stored in the file** | **Excellent** | Analytics. The default choice in lakehouses |
| **ORC** | Binary, columnar | Stored | Excellent | Hive-based systems |
| **Delta** | Parquet files plus a transaction log | Stored, enforced | Excellent | Reliable tables ([Topic 08](08-medallion-pipeline-with-delta-lake.md)) |

**Why columnar wins for analytics.** A query such as `SUM(shipping_fee)` needs one column. In a row-based file Spark must read every column of every row. In Parquet it reads **only that column's data**. Each column stores values of one type together, which also compresses well, and each block records minimum and maximum values so that blocks that cannot match a filter are skipped. This is the same idea as the column-store note in [Module 02, Topic 09](../02_SQL_for_Data_Engineers/09-query-performance-and-execution.md).

---

## 6. Writing data

```python
df.write.mode("overwrite").parquet(path)
df.write.format("parquet").mode("append").partitionBy("status").save(path)
```

### Save modes

| Mode | If the target already exists | Typical use |
|---|---|---|
| `errorifexists` (default) | **Fails** | Protects against accidents |
| `append` | Adds the new rows | Incremental loads. **Rerunning duplicates data** |
| `overwrite` | Replaces everything | Full refreshes |
| `ignore` | Does nothing | Rare |

### Partitioned output

`partitionBy` writes one **sub-folder per value** of a column:

```python
parquet_path = os.path.join(workdir, "orders_parquet")
orders.write.partitionBy("status").parquet(parquet_path)

print(sorted(f for f in os.listdir(parquet_path) if f.startswith("status=")))
```

```text
['status=cancelled', 'status=completed', 'status=pending']
```

![Partitioned folders](assets/diagrams/svg/03-partitioned-layout.svg)

The partition column is stored in the **folder name**, not inside the files. When the data is read back, Spark recovers it from the path:

```python
reloaded = spark.read.parquet(parquet_path)
reloaded.printSchema()
```

```text
root
 |-- order_id: long (nullable = true)
 |-- customer_id: long (nullable = true)
 |-- order_date: string (nullable = true)
 |-- channel: string (nullable = true)
 |-- shipping_fee: double (nullable = true)
 |-- status: string (nullable = true)
```

`status` is back in the schema (at the end). And a filter on it lets Spark **skip entire folders**. This is **partition pruning**. The plan line shows it (shortened, and with the file location removed):

```python
import io, contextlib, re

completed = reloaded.where(F.col("status") == "completed")

buffer = io.StringIO()
with contextlib.redirect_stdout(buffer):
    completed.explain()
scan = [line for line in buffer.getvalue().splitlines() if "FileScan" in line][0]
print(re.search(r"PartitionFilters: \[[^\]]*\]\s*,", re.sub(r"#\d+L?", "", scan)).group(0))
print("completed orders:", completed.count())
```

```text
PartitionFilters: [isnotnull(status), (status = completed)],
completed orders: 852
```

`PartitionFilters` means that only the `status=completed` folder is read. Pending and cancelled orders are never touched.

**Choosing partition columns.** Partition by columns with **few distinct values that queries filter on**, such as a date or a region. Never partition by a column with many values, such as `order_id`, which creates millions of tiny folders and files (the *small files problem*). [Topic 09](09-performance-and-tuning.md) covers this.

### Save modes in action

```python
try:
    orders.write.partitionBy("status").parquet(parquet_path)
except Exception as error:
    print(type(error).__name__, "-", str(error).splitlines()[0][:78])

orders.where("status = 'pending'").write.mode("append").partitionBy("status").parquet(parquet_path)
print("after append:   ", spark.read.parquet(parquet_path).count(), "rows")

orders.write.mode("overwrite").partitionBy("status").parquet(parquet_path)
print("after overwrite:", spark.read.parquet(parquet_path).count(), "rows")
```

```text
AnalysisException - [PATH_ALREADY_EXISTS] Path file:/tmp/tmpa_e2a8v1/orders_parquet already exists
after append:    930 rows
after overwrite: 916 rows
```

The default refused to overwrite existing data. The `append` added the 14 pending orders a **second time**: 916 + 14 = 930 rows, with 14 duplicate orders. Then `overwrite` restored exactly 916. This is the double-count problem from [Module 02, Topic 08](../02_SQL_for_Data_Engineers/08-modelling-and-loading-with-sql.md): `append` is **not idempotent**. Pipelines that must be safe to rerun overwrite a partition, or use `MERGE` on Delta tables ([Topic 08](08-medallion-pipeline-with-delta-lake.md)).

### Controlling the number of output files

Each partition becomes one file. After a shuffle there may be 200 tiny files. `coalesce(n)` before writing reduces them, as `coalesce(1)` did above. The `.write` folder structure is also why two jobs must never write to the same folder at once.

---

## 7. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **`inferSchema` is risky** | Extra pass, guessed types, and the guess can change between runs. Use explicit schemas in pipelines |
| **PERMISSIVE hides bad data** | Unreadable values silently become `NULL`. Capture rejected rows or use FAILFAST |
| **Writes are folders** | Output is a directory of part files, not one file. Downstream tools must read the folder |
| **`append` duplicates on rerun** | Not idempotent. Overwrite a partition or use Delta `MERGE` |
| **Plain files have no transactions** | A failed write can leave partial files. Delta Lake fixes this |
| **Small files** | Many tiny files make reads slow. Control partitions and compact files |
| **Over-partitioning** | Partitioning on a high-cardinality column creates huge numbers of folders |
| **Schema evolution** | Files written with different columns need explicit handling (`mergeSchema`) |
| **Decimals for money** | `DoubleType` has rounding error. Use `DecimalType` |

## 8. Real-world applications

- **Landing zones:** raw files read with an explicit schema and written as Parquet into the bronze layer.
- **Incremental loads:** read only the newest partition (`order_date=2025-12-01`) instead of all history.
- **Data exchange:** export CSV or JSON for partners, keep Parquet or Delta internally.
- **Cost control:** columnar formats and pruning reduce the bytes scanned, which directly reduces cloud bills.
- **Quality control:** FAILFAST or corrupt-record capture at the entry point of a pipeline.

---

## Key takeaways

1. A **DataFrame** is a distributed, immutable, lazy table with a **schema**.
2. Read files with an **explicit schema** in pipelines. `inferSchema` is for exploration.
3. A **read mode** decides what happens to bad rows: `PERMISSIVE` (nulls), `DROPMALFORMED` (drop) or `FAILFAST` (stop). Never let bad data pass unnoticed.
4. Reads and writes work on **folders** of part files.
5. **Parquet** is columnar, carries its schema and compresses well, so it is the default for analytics.
6. `partitionBy` creates folders per value, and filters on that column **prune** whole folders.
7. Save modes matter: the default refuses, **`append` duplicates on rerun**, `overwrite` replaces. Design for idempotency.
8. Partition by low-cardinality columns that queries filter on, and avoid the small-files problem.

## Interview questions

<details><summary><b>1.</b> What is a DataFrame, and how does it differ from an RDD?</summary>

A DataFrame is a distributed collection of rows organised into named, typed columns, with a schema that Spark's optimiser understands. An RDD is a lower-level collection of objects with no schema, so Spark cannot optimise it as well. DataFrames are the recommended API.
</details>

<details><summary><b>2.</b> Why should production pipelines define the schema explicitly?</summary>

`inferSchema` costs an extra pass over the data and can guess differently between runs. An explicit schema is faster, consistent, and makes unexpected data fail or be captured, instead of silently changing types.
</details>

<details><summary><b>3.</b> Explain PERMISSIVE, DROPMALFORMED and FAILFAST.</summary>

PERMISSIVE keeps malformed rows and sets unreadable fields to NULL (and can capture the raw text in a corrupt-record column). DROPMALFORMED discards them. FAILFAST throws an exception on the first malformed record.
</details>

<details><summary><b>4.</b> Why is Parquet preferred over CSV for analytics?</summary>

It is columnar, so queries read only the needed columns. It stores the schema, compresses well, and keeps min/max statistics so blocks can be skipped. CSV is row-based text, with no types and poor compression.
</details>

<details><summary><b>5.</b> What does <code>partitionBy</code> do, and how does it speed up queries?</summary>

It writes one sub-folder per value of the chosen columns. A filter on those columns lets Spark read only matching folders (partition pruning), so less data is scanned.
</details>

<details><summary><b>6.</b> What are the DataFrame save modes?</summary>

`errorifexists` (default, fails if the target exists), `append`, `overwrite` and `ignore`.
</details>

<details><summary><b>7.</b> A job that appends daily data was rerun after a failure and totals doubled. Why, and what do you do?</summary>

`append` is not idempotent: the rerun added the same rows again. Overwrite the specific partition being loaded (dynamic partition overwrite), or use a Delta `MERGE` keyed on the business key, so that rerunning gives the same result.
</details>

<details><summary><b>8.</b> Why is the output of <code>df.write.csv(path)</code> a folder?</summary>

Each partition is written by its own task as a separate part file, in parallel. The folder also holds a `_SUCCESS` marker. Reading the folder path reads all the parts.
</details>

<details><summary><b>9.</b> What is the small files problem?</summary>

Too many tiny files, from too many partitions or high-cardinality partitioning, make listing and reading slow because of per-file overhead. Reduce with `coalesce` or `repartition` before writing, sensible partition columns and file compaction (for example Delta `OPTIMIZE`).
</details>

## Official documentation

- [Spark SQL guide: Data sources](https://spark.apache.org/docs/latest/sql-data-sources.html) · [Generic load/save functions](https://spark.apache.org/docs/latest/sql-data-sources-load-save-functions.html)
- [CSV files](https://spark.apache.org/docs/latest/sql-data-sources-csv.html) · [JSON files](https://spark.apache.org/docs/latest/sql-data-sources-json.html) · [Parquet files](https://spark.apache.org/docs/latest/sql-data-sources-parquet.html)
- [Data types](https://spark.apache.org/docs/latest/sql-ref-datatypes.html)
- [PySpark: DataFrameReader](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameReader.html) · [DataFrameWriter](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Spark Architecture and Execution Model](02-spark-architecture-and-execution-model.md) | [Module home](README.md#topics-covered) | [Transformations and Column Expressions →](04-transformations-and-column-expressions.md) |
