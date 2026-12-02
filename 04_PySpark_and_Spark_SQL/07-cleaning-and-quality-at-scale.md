# 07 · Cleaning and Quality at Scale

> **Module 04 · Topic 07 of 10** &nbsp;|&nbsp; Reading time: ~65 min &nbsp;|&nbsp; Level: Intermediate

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Spark SQL and Window Functions](06-spark-sql-and-window-functions.md) &nbsp;·&nbsp; [Next: Medallion Pipeline with Delta Lake →](08-medallion-pipeline-with-delta-lake.md)

![Raw rows split into clean rows and rejected rows with a reason](assets/diagrams/svg/07-clean-and-reject.svg)

## What you will learn

- How to turn a raw all-text table into a typed, standardised **silver** table in PySpark
- How to **deduplicate** by keeping the latest version of each record
- The **clean and reject** pattern: nothing is silently dropped
- How to write **data quality checks** that fail a pipeline when they should

---

## 1. The business problem

The order system sends a daily file, loaded as-is into `raw_orders_stage` with every column as text. [Module 02, Topic 07](../02_SQL_for_Data_Engineers/07-cleaning-and-validating-data.md) cleaned these ten rows in SQL. The files will soon be millions of rows, so the same logic must run in Spark.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
raw = load_tables(spark)["raw_orders_stage"]
raw.orderBy("order_ref", "loaded_at").show(truncate=False)
```

```text
+---------+-----------+------+-------------------+--------+---------+-------------------+
|order_ref|customer   |region|order_ts           |amount  |status   |loaded_at          |
+---------+-----------+------+-------------------+--------+---------+-------------------+
|A-1001   |Asha Rao   |south |2025-12-01 10:15:00|1,299.50|COMPLETE |2025-12-02 01:00:00|
|A-1002   |  Ravi Shah|NORTH |2025-12-01 11:40:00|499.00  |completed|2025-12-02 01:00:00|
|A-1002   |Ravi Shah  |North |2025-12-01 11:40:00|549.00  |Completed|2025-12-03 01:00:00|
|A-1003   |Meera Iyer | East |2025-12-02 09:05:00|        |completed|2025-12-03 01:00:00|
|A-1004   |Kiran Das  |      |02/12/2025         |250.00  |cancelled|2025-12-03 01:00:00|
|A-1005   |Diya Nair  |west  |2025-12-03 18:22:00|2,150.75|COMPLETE |2025-12-04 01:00:00|
|A-1005   |Diya Nair  |west  |2025-12-03 18:22:00|2,150.75|COMPLETE |2025-12-05 01:00:00|
|A-1006   |Imran Khan |North |2025-12-03 19:00:00|-120.00 |completed|2025-12-04 01:00:00|
|A-1007   |Sneha Patil|WEST  |2025-12-04 08:30:00|899.00  |shipped  |2025-12-05 01:00:00|
|A-1008   |Tarun Menon|South |2025-12-05 12:00:00|abc     |completed|2025-12-06 01:00:00|
+---------+-----------+------+-------------------+--------+---------+-------------------+
```

Problems visible by eye:

| Row | Problem |
|---|---|
| A-1002 (twice) | Same order loaded on two days with different amounts, and messy case and spaces |
| A-1005 (twice) | An exact reload |
| A-1003 | Amount is empty |
| A-1004 | Date written `02/12/2025`, and region empty |
| A-1006 | Negative amount |
| A-1008 | Amount is the text `abc` |
| `COMPLETE`, `completed`, `Completed` | Three spellings of one status |
| `1,299.50` | Thousands separator inside a number |

The goal is the same as before: a trustworthy silver table, plus a record of every row that was **not** accepted and why.

---

## 2. Step 1: standardise

Standardising makes values comparable. It does not judge them yet.

```python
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
```

```text
+---------+-----------+------+-------------------+-------+---------+-------------------+
|order_ref|customer   |region|order_ts           |amount |status   |loaded_at          |
+---------+-----------+------+-------------------+-------+---------+-------------------+
|A-1001   |Asha Rao   |South |2025-12-01 10:15:00|1299.5 |completed|2025-12-02 01:00:00|
|A-1002   |Ravi Shah  |North |2025-12-01 11:40:00|499.0  |completed|2025-12-02 01:00:00|
|A-1002   |Ravi Shah  |North |2025-12-01 11:40:00|549.0  |completed|2025-12-03 01:00:00|
|A-1003   |Meera Iyer |East  |2025-12-02 09:05:00|NULL   |completed|2025-12-03 01:00:00|
|A-1004   |Kiran Das  |NULL  |NULL               |250.0  |cancelled|2025-12-03 01:00:00|
|A-1005   |Diya Nair  |West  |2025-12-03 18:22:00|2150.75|completed|2025-12-04 01:00:00|
|A-1005   |Diya Nair  |West  |2025-12-03 18:22:00|2150.75|completed|2025-12-05 01:00:00|
|A-1006   |Imran Khan |North |2025-12-03 19:00:00|-120.0 |completed|2025-12-04 01:00:00|
|A-1007   |Sneha Patil|West  |2025-12-04 08:30:00|899.0  |shipped  |2025-12-05 01:00:00|
|A-1008   |Tarun Menon|South |2025-12-05 12:00:00|NULL   |completed|2025-12-06 01:00:00|
+---------+-----------+------+-------------------+-------+---------+-------------------+
```

What changed:

| Column | Treatment |
|---|---|
| `customer`, `region` | Trimmed and title-cased. Empty string turned into a real `NULL` with `nullif` |
| `order_ts` | Parsed with an explicit format by `try_to_timestamp`. `02/12/2025` does not match, so it becomes `NULL` instead of being guessed or crashing the job |
| `amount` | Commas removed, then `try_cast`. `abc` and the empty string become `NULL` |
| `status` | `complete` and `completed` mapped to one value |

`try_cast` and `try_to_timestamp` return `NULL` on failure for **any** setting of ANSI mode. This matters: Spark 4 runs with ANSI mode on, where a plain `cast('abc' as double)` or `to_timestamp` on a bad value **fails the whole job** (`CAST_INVALID_INPUT`, `CANNOT_PARSE_TIMESTAMP`). Failing fast is right for trusted data, but a cleaning step must tolerate bad input and route it to rejects, so it uses the `try_` versions explicitly. A parsing failure and a missing value both become `NULL`, which is why the check afterwards matters.

> **Never guess a date format.** `02/12/2025` is the 2nd of December in India and the 12th of February in the US. Leave it `NULL` and send it to rejects, or parse it only when the source system's format is documented.

---

## 3. Step 2: deduplicate, keeping the latest

An order can arrive more than once. The rule in Module 02: keep the version with the latest `loaded_at`. That is the window pattern from [Topic 06](06-spark-sql-and-window-functions.md).

```python
w = Window.partitionBy("order_ref").orderBy(F.col("loaded_at").desc())

latest = (std.withColumn("rn", F.row_number().over(w))
             .where("rn = 1")
             .drop("rn"))

print("raw rows:", std.count(), "| distinct orders:", latest.count())
latest.where("order_ref IN ('A-1002', 'A-1005')").select("order_ref", "amount", "loaded_at").orderBy("order_ref").show(truncate=False)
```

```text
raw rows: 10 | distinct orders: 8
+---------+-------+-------------------+
|order_ref|amount |loaded_at          |
+---------+-------+-------------------+
|A-1002   |549.0  |2025-12-03 01:00:00|
|A-1005   |2150.75|2025-12-05 01:00:00|
+---------+-------+-------------------+
```

A-1002 now has the corrected amount of 549.00 from the later load, and A-1005 is down to one row. Ten rows became eight.

---

## 4. Step 3: validate and split into clean and rejected

Define each rule as a column expression that is **true when the row is valid**, and collect every reason a row fails. Rows with no failures are clean.

```python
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
```

```text
clean: 4 | rejected: 4
+---------+------+-------------------+-----------------------------+
|order_ref|amount|order_ts           |reasons                      |
+---------+------+-------------------+-----------------------------+
|A-1003   |NULL  |2025-12-02 09:05:00|amount_missing_or_not_numeric|
|A-1004   |250.0 |NULL               |order_ts_unparseable         |
|A-1006   |-120.0|2025-12-03 19:00:00|amount_not_positive          |
|A-1008   |NULL  |2025-12-05 12:00:00|amount_missing_or_not_numeric|
+---------+------+-------------------+-----------------------------+
```

A NULL comparison inside `when` is not true, so a NULL amount does not trigger `amount_not_positive`. It is caught by the first rule, which is why every rule needs thinking through with NULL in mind ([Topic 04](04-transformations-and-column-expressions.md)).

The clean rows:

```python
clean.select("order_ref", "customer", "region", "amount", "status").orderBy("order_ref").show(truncate=False)
```

```text
+---------+-----------+------+-------+---------+
|order_ref|customer   |region|amount |status   |
+---------+-----------+------+-------+---------+
|A-1001   |Asha Rao   |South |1299.5 |completed|
|A-1002   |Ravi Shah  |North |549.0  |completed|
|A-1005   |Diya Nair  |West  |2150.75|completed|
|A-1007   |Sneha Patil|West  |899.0  |shipped  |
+---------+-----------+------+-------+---------+
```

### The reject table is part of the pipeline

Do not drop bad rows. Write them to a **reject** location with the reasons, so that someone can fix the source or the rules:

```python
rejected.write.mode("overwrite").parquet("quarantine/orders/dt=2025-12-06")
```

| Without a reject table | With a reject table |
|---|---|
| Rows vanish, nobody knows | Every row accounted for |
| Totals differ from the source, unexplained | Clean + rejected = input |
| Fixing a rule means re-asking the source | Rejected rows can be reprocessed |

---

## 5. Step 4: quality checks that stop the pipeline

Checks are assertions on the result. If one fails, the job should **fail loudly** before bad data reaches consumers.

```python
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
```

```text
PASS  row accounting: 4 + 4 = 8
PASS  unique key in clean: order_ref has no duplicates
PASS  no NULL amounts in clean: 0 NULLs
PASS  reject rate under 60%: 50%
all checks passed
```

| Check type | Example | Catches |
|---|---|---|
| **Row accounting** | clean + rejected = input | Rows lost or duplicated by a join |
| **Uniqueness** | key has no duplicates | Failed deduplication |
| **Completeness** | no NULL in required columns | Parsing failures |
| **Validity** | amount > 0, status in allowed list | Bad values |
| **Threshold** | reject rate below a limit | A source that broke entirely |
| **Freshness** | latest `loaded_at` is recent | A feed that stopped |

The reject-rate threshold deserves attention. The check above allows up to 60% (the sample really has 50%), which is generous for a ten-row sample. In production it would be a few percent, and exceeding it means the **source changed**, not that a few rows are bad. That should stop the pipeline and alert a person.

---

## 6. Reading malformed files: the reject path at read time

[Topic 03](03-dataframes-reading-and-writing-data.md) showed read modes. For files whose structure may be broken, capture bad lines instead of losing them by adding `_corrupt_record` to the schema in `PERMISSIVE` mode:

```python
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
```

```text
+--------+------+---------------+
|order_id|amount|_corrupt_record|
+--------+------+---------------+
|1       |100.5 |NULL           |
|2       |NULL  |2,oops         |
|3       |75.0  |NULL           |
|4       |NULL  |4              |
+--------+------+---------------+

good rows: 2
bad rows : 2
```

The bad lines survive as raw text in `_corrupt_record`, ready to go to the reject table. The `cache()` is needed because Spark does not allow queries on only the corrupt-record column of an uncached file read.

---

## 7. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **NULLs from `try_` functions** | Failed conversions give NULL. Count NULLs before and after |
| **`count()` is an action** | The checks above run the pipeline several times. Cache the DataFrame or write it first ([Topic 09](09-performance-and-tuning.md)) |
| **Ambiguous dates** | Never guess a format. Document and enforce one |
| **Rules in code** | Keep the rules in one place and version them |
| **Order of cleaning** | Standardise, deduplicate, validate. Deduplicating before standardising misses `A-1002` versus ` A-1002` |
| **Reject rate** | A sudden jump means the source changed |
| **Late data** | The "latest" row can arrive after the job ran, so reruns must be safe |
| **Scale** | The same code runs on millions of rows, but `distinct` and windows shuffle |

## 8. Real-world applications

- **Silver layers** in a medallion design ([Topic 08](08-medallion-pipeline-with-delta-lake.md)).
- **Quarantine tables** reviewed by data stewards.
- **Quality gates** before a gold table is refreshed.
- **Great Expectations, Deequ and Delta constraints** automate the same checks.

---

## Key takeaways

1. Clean in order: **standardise, deduplicate, validate**.
2. Use `try_cast`, `try_to_timestamp` and explicit date formats, so bad input becomes `NULL` predictably instead of failing the job under ANSI mode.
3. Keep the **latest** version with `row_number` over a window, and a deterministic order.
4. Split data into **clean** and **rejected**, with the reasons. Never silently drop rows.
5. **Row accounting** (clean + rejected = input) catches lost or duplicated rows.
6. Quality checks must be able to **stop** the pipeline.
7. Use `_corrupt_record` to keep malformed lines when reading files.

## Interview questions

<details><summary><b>1.</b> How do you deduplicate and keep the latest record in Spark?</summary>

Partition a window by the business key, order by the load timestamp descending, apply `row_number`, and keep rows where it equals 1. `dropDuplicates` keeps an arbitrary row.
</details>

<details><summary><b>2.</b> What is the clean and reject pattern?</summary>

Each row is validated against rules. Rows that pass go to the clean table. Rows that fail go to a reject or quarantine table with the reasons. Clean plus rejected equals input, so nothing is lost silently.
</details>

<details><summary><b>3.</b> What happens when a cast fails in Spark?</summary>

It depends on `spark.sql.ansi.enabled`. With ANSI on (the default in Spark 4) `cast` raises an error such as `CAST_INVALID_INPUT`. With it off (Spark 3.x default) the result is NULL. `try_cast` returns NULL in both cases, which makes the intent explicit.
</details>

<details><summary><b>4.</b> How do you catch malformed CSV lines without failing the job?</summary>

Read with `PERMISSIVE` mode and a `_corrupt_record` column in the schema. Bad lines are kept as raw text and can be routed to rejects.
</details>

<details><summary><b>5.</b> Why should a data quality check be able to stop a pipeline?</summary>

Because publishing wrong data is worse than publishing late. A failed check, such as a reject rate far above normal, signals a source problem that needs a person.
</details>

<details><summary><b>6.</b> Why not guess a date format such as 02/12/2025?</summary>

It can mean 2 December or 12 February. A wrong guess produces plausible but incorrect data. Parse with a documented format and reject the rest.
</details>

<details><summary><b>7.</b> Why standardise before deduplicating?</summary>

Variants such as extra spaces or different case make the same key look different, so duplicates survive. Normalise keys first.
</details>

## Official documentation

- [Spark SQL data types and ANSI mode](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html)
- [CSV data source options](https://spark.apache.org/docs/latest/sql-data-sources-csv.html) · [Handling bad records](https://spark.apache.org/docs/latest/sql-data-sources-csv.html#data-source-option)
- [`try_cast`](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.Column.try_cast.html) · [`try_to_timestamp`](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.try_to_timestamp.html)
- [Great Expectations](https://docs.greatexpectations.io/) · [AWS Deequ](https://github.com/awslabs/deequ)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Spark SQL and Window Functions](06-spark-sql-and-window-functions.md) | [Module home](README.md#topics-covered) | [Medallion Pipeline with Delta Lake →](08-medallion-pipeline-with-delta-lake.md) |
