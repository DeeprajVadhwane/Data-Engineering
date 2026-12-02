# 08 · Medallion Pipeline with Delta Lake

> **Module 04 · Topic 08 of 10** &nbsp;|&nbsp; Reading time: ~70 min &nbsp;|&nbsp; Level: Intermediate to Advanced

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Cleaning and Quality at Scale](07-cleaning-and-quality-at-scale.md) &nbsp;·&nbsp; [Next: Performance and Tuning →](09-performance-and-tuning.md)

![Bronze, silver and gold layers with Delta Lake underneath](assets/diagrams/svg/08-medallion-delta.svg)

## What you will learn

- The **medallion architecture** (bronze, silver, gold) built end to end in PySpark
- How to make a pipeline **idempotent**, so a rerun gives the same result
- What **Delta Lake** adds to Parquet files: a transaction log, `MERGE`, time travel and schema enforcement
- How to move the same pipeline onto Delta tables

> **What was run here.** The pipeline in sections 2 to 5 runs on **Parquet** and every output is real. Delta Lake needs its library jars downloaded from Maven, which this build environment could not reach, so the Delta code in section 6 is **not run here**. It is marked in the text and follows the official Delta Lake API. Run it on your machine or on Databricks, where Delta is built in.

---

## 1. The business problem

The XYZ pipeline so far is a set of separate steps. A real platform needs them connected, repeatable and trustworthy.

| Problem | What goes wrong |
|---|---|
| Analysts query the raw files directly | Dirty data and duplicates reach reports |
| The job fails halfway and is rerun | Duplicate rows or half-written output |
| A bad load needs undoing | Files are overwritten, no history |
| Two jobs write the same table | Readers see partial results |
| "What did this table look like last Tuesday?" | Cannot be answered |

The answer to the first problem is the **medallion architecture** from [Module 01, Topic 09](../01_Foundations_of_Big_Data_and_Data_Engineering/09-modern-data-platforms-and-databricks.md). The answer to the others is a **table format** such as Delta Lake.

| Layer | Contents | Rule |
|---|---|---|
| **Bronze** | Data exactly as received, plus load metadata | Never modify, never lose |
| **Silver** | Cleaned, typed, deduplicated | One trusted row per business key |
| **Gold** | Aggregated for a purpose | Shaped for reports and models |

---

## 2. Bronze: land the data as received

Bronze keeps the source data unchanged and adds **metadata** saying where and when it came from. The three XYZ tables go in, partitioned by load date `dt`.

```python
import os, tempfile
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
tables = load_tables(spark)

LAKE = tempfile.mkdtemp(prefix="xyz_lake_")
RUN_DATE = "2025-12-31"          # a parameter, never current_date()

def to_bronze(name):
    df = (tables[name]
          .withColumn("_source", F.lit("xyz_sqlite"))
          .withColumn("_ingested_at", F.lit(RUN_DATE + " 01:00:00").cast("timestamp"))
          .withColumn("dt", F.lit(RUN_DATE)))
    df.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/bronze/{name}")
    return df.count()

for name in ["customers", "orders", "order_items"]:
    print(f"bronze.{name}: {to_bronze(name)} rows")

print(sorted(os.listdir(f"{LAKE}/bronze/orders")))
```

```text
bronze.customers: 60 rows
bronze.orders: 916 rows
bronze.order_items: 1773 rows
['dt=2025-12-31']
```

Three things make this a good bronze layer: nothing is cleaned, the source and time are recorded, and `dt` partitions let a rerun replace exactly one day.

---

## 3. Silver: clean, type and deduplicate

Silver reads bronze and applies the rules from Topics 04 and 07: real dates, one row per business key.

```python
def read(layer, name):
    return spark.read.parquet(f"{LAKE}/{layer}/{name}")

def latest_per_key(df, key, order_col="_ingested_at"):
    w = Window.partitionBy(key).orderBy(F.col(order_col).desc())
    return df.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn")

silver_orders = (latest_per_key(read("bronze", "orders"), "order_id")
                 .withColumn("order_date", F.to_date("order_date"))
                 .withColumn("status", F.lower(F.trim("status")))
                 .drop("_source", "_ingested_at"))

silver_items = (read("bronze", "order_items")
                .withColumn("line_total", F.round(F.col("quantity") * F.col("unit_price"), 2))
                .drop("_source", "_ingested_at"))

silver_customers = latest_per_key(read("bronze", "customers"), "customer_id").drop("_source", "_ingested_at")

for name, df in [("orders", silver_orders), ("order_items", silver_items), ("customers", silver_customers)]:
    df.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/silver/{name}")
    print(f"silver.{name}: {df.count()} rows")

silver_orders.printSchema()
```

```text
silver.orders: 916 rows
silver.order_items: 1773 rows
silver.customers: 60 rows
root
 |-- order_id: long (nullable = true)
 |-- customer_id: long (nullable = true)
 |-- order_date: date (nullable = true)
 |-- status: string (nullable = true)
 |-- channel: string (nullable = true)
 |-- shipping_fee: double (nullable = true)
 |-- dt: date (nullable = true)
```

`order_date` is now a `date`, and `line_total` is computed once instead of in every query. The row counts match bronze, as expected, because the source has no duplicates. The quality checks from [Topic 07](07-cleaning-and-quality-at-scale.md) would run here, between reading and writing.

---

## 4. Gold: aggregate for a purpose

Gold serves a specific consumer. This table answers the question management asks every quarter: revenue by region and quarter, completed orders only.

```python
gold = (read("silver", "order_items")
        .join(read("silver", "orders").where("status = 'completed'"), "order_id")
        .join(read("silver", "customers"), "customer_id")
        .withColumn("quarter", F.concat_ws("-Q", F.year("order_date").cast("string"), F.quarter("order_date").cast("string")))
        .groupBy("region", "quarter")
        .agg(F.round(F.sum("line_total"), 1).alias("revenue"),
             F.countDistinct("order_id").alias("orders"))
        .withColumn("dt", F.lit(RUN_DATE)))

gold.write.mode("overwrite").partitionBy("dt").parquet(f"{LAKE}/gold/revenue_by_region_quarter")

(read("gold", "revenue_by_region_quarter")
   .groupBy("region").agg(F.round(F.sum("revenue"), 1).alias("revenue"))
   .orderBy("region").show())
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

The four regional totals are the same as in Modules 02 and 04, which is the end-to-end check: raw files to gold table with no number lost on the way.

---

## 5. Idempotency: rerunning safely

A pipeline will be rerun, because of a failure, a late file or a bug fix. A rerun must **replace**, not add. Compare the two behaviours on the gold table:

```python
path = f"{LAKE}/gold/revenue_by_region_quarter"
before = spark.read.parquet(path).count()

# Idempotent: dynamic partition overwrite replaces only the dt=2025-12-31 partition
gold.write.mode("overwrite").partitionBy("dt").parquet(path)
after_overwrite = spark.read.parquet(path).count()

# Not idempotent: append adds the same rows again
gold.write.mode("append").partitionBy("dt").parquet(path)
after_append = spark.read.parquet(path).count()

print("before:", before, "| after rerun with overwrite:", after_overwrite, "| after rerun with append:", after_append)
```

```text
before: 8 | after rerun with overwrite: 8 | after rerun with append: 16
```

Overwrite kept the count the same. Append doubled it, which would double every revenue number. This is [the save mode lesson from Topic 03](03-dataframes-reading-and-writing-data.md) applied to a pipeline. The rules:

| Rule | Why |
|---|---|
| Partition by a **run date** parameter | A rerun targets exactly one partition |
| Use `partitionOverwriteMode=dynamic` with `overwrite` | Replaces only partitions present in the output |
| Never use `current_date()` inside the logic | Reruns on another day would differ |
| Never `append` without a de-duplication key | Reruns duplicate data |

Restore the clean state before moving on:

```python
gold.write.mode("overwrite").partitionBy("dt").parquet(path)
print("gold rows after restore:", spark.read.parquet(path).count())
```

```text
gold rows after restore: 8
```

---

## 6. Where Parquet runs out: Delta Lake

Plain Parquet files in a folder have real limits:

| Limit | Example |
|---|---|
| **No atomic writes** | A reader can see half-written output while a job runs |
| **No updates** | Changing one row means rewriting files by hand |
| **No history** | An overwrite destroys the previous version |
| **No schema protection** | A job can write a column of the wrong type |
| **Slow listing** | Finding files means listing the folder |

**Delta Lake** is an open table format that stores data as Parquet files plus a **transaction log** (`_delta_log`) of JSON files recording every change. Readers always use the log to know which files make up the current version. The log gives:

| Feature | How |
|---|---|
| **ACID transactions** | A write is a single new log entry. It is fully visible or not at all |
| **Updates, deletes, `MERGE`** | The log marks old files removed and new files added |
| **Time travel** | Read the table as of any earlier version or timestamp |
| **Schema enforcement and evolution** | Writes with a mismatching schema are rejected unless evolution is enabled |
| **File compaction** | `OPTIMIZE` merges small files |

### Using Delta in PySpark (not run here)

> **Not run in this environment.** The Delta jars could not be downloaded here. The code below follows the official Delta Lake API for Spark 4. To run it locally: `pip install delta-spark`, and build the session with `configure_spark_with_delta_pip`. On Databricks, Delta is already configured and the same code works.

```python
from delta import configure_spark_with_delta_pip, DeltaTable

builder = (SparkSession.builder.appName("xyz-delta").master("local[2]")
           .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
           .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
spark = configure_spark_with_delta_pip(builder).getOrCreate()

# Write: the same API, with format("delta")
silver_orders.write.format("delta").mode("overwrite").save("lake/silver/orders")

# Read
orders = spark.read.format("delta").load("lake/silver/orders")
```

### MERGE: upsert instead of rewrite

When a day's changes arrive, insert new orders and update existing ones in one atomic step:

```python
updates = spark.read.parquet("lake/bronze/orders_changes")      # the day's changes

target = DeltaTable.forPath(spark, "lake/silver/orders")
(target.alias("t")
       .merge(updates.alias("s"), "t.order_id = s.order_id")
       .whenMatchedUpdateAll()
       .whenNotMatchedInsertAll()
       .execute())
```

This is the same upsert as `INSERT ... ON CONFLICT` in [Module 02, Topic 08](../02_SQL_for_Data_Engineers/08-modelling-and-loading-with-sql.md). It is also naturally idempotent: running the same changes again updates the same rows. The equivalent SQL is `MERGE INTO silver.orders t USING updates s ON t.order_id = s.order_id WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *`.

### Time travel and history

```python
spark.read.format("delta").option("versionAsOf", 3).load("lake/silver/orders")
DeltaTable.forPath(spark, "lake/silver/orders").history().select("version", "timestamp", "operation").show()
```

A bad load can be investigated, or rolled back with `RESTORE TABLE ... TO VERSION AS OF n`.

### Maintenance

| Command | Purpose |
|---|---|
| `OPTIMIZE table` | Compact small files into larger ones |
| `VACUUM table` | Delete files no longer referenced, beyond the retention period (7 days by default) |
| `DESCRIBE HISTORY table` | List versions and operations |

`VACUUM` removes the files that time travel needs, so time travel works only within the retention period.

### Other table formats

Delta is not the only one. **Apache Iceberg** and **Apache Hudi** solve the same problem with different designs. The ideas in this section (log or metadata files over data files, atomic commits, snapshots) carry over to all three.

---

## 7. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Parquet-only pipelines** | Rely on careful overwrite patterns for safety, and give no history or updates |
| **Bronze growth** | Keeps everything, so plan retention and storage cost |
| **Delta small files** | Many small writes create many small files. Compact with `OPTIMIZE` |
| **`VACUUM` and time travel** | Vacuuming removes old versions. Keep retention at least as long as your recovery window |
| **Concurrent writers** | Delta uses optimistic concurrency, so conflicting writes can fail and must retry |
| **Layers cost storage and compute** | Three copies of the data. The benefit is trust and reprocessing |
| **Version compatibility** | Delta versions are tied to Spark versions. Check the compatibility table before upgrading |
| **Gold sprawl** | Many near-identical gold tables drift apart. Govern them |

## 8. Real-world applications

- **Lakehouse platforms** on Databricks, Fabric and open-source stacks, all organised in bronze, silver and gold.
- **CDC pipelines:** source changes merged into silver with `MERGE`.
- **Reprocessing:** fix a silver rule and rebuild from untouched bronze.
- **Audit and compliance:** time travel answers what the data looked like on a date.
- **ML features** served from gold tables.

---

## Key takeaways

1. **Bronze** is raw and permanent, **silver** is trusted and typed, **gold** is shaped for a consumer.
2. Each layer is rebuilt from the one below, so a bug in silver is fixed by rerunning, not by editing data.
3. Make every step **idempotent**: parameterised run date, partition overwrite, never blind appends.
4. The XYZ pipeline reproduces the same regional revenue from raw files to gold, which is the end-to-end check.
5. Plain Parquet has no transactions, updates or history.
6. **Delta Lake** adds a transaction log: ACID writes, `MERGE`, time travel, schema enforcement.
7. Iceberg and Hudi solve the same problem with similar ideas.
8. Treat anything not run in your own environment as unverified until you test it.

## Interview questions

<details><summary><b>1.</b> Explain the medallion architecture.</summary>

Three layers of increasing quality. Bronze holds raw data as received with load metadata. Silver holds cleaned, typed, deduplicated data. Gold holds aggregated data shaped for reports or models. Each layer is derived from the previous one, so it can be rebuilt.
</details>

<details><summary><b>2.</b> How do you make a Spark pipeline idempotent?</summary>

Pass the run date as a parameter, partition output by it, and use partition overwrite (or `MERGE` on a key) so a rerun replaces data. Avoid `append` without deduplication and avoid `current_date()` in logic.
</details>

<details><summary><b>3.</b> What does Delta Lake add on top of Parquet?</summary>

A transaction log that provides ACID transactions, updates, deletes and `MERGE`, time travel, schema enforcement and evolution, and file compaction.
</details>

<details><summary><b>4.</b> What is in the <code>_delta_log</code> folder?</summary>

Ordered JSON commit files (with periodic Parquet checkpoints) recording which data files were added or removed in each version. Readers replay it to know the current files.
</details>

<details><summary><b>5.</b> What does <code>MERGE</code> do?</summary>

It matches source rows to target rows on a condition, then updates matches and inserts non-matches (and optionally deletes) in one atomic operation. It is how CDC or daily changes are applied.
</details>

<details><summary><b>6.</b> What is the risk of <code>VACUUM</code>?</summary>

It deletes unreferenced files, which removes the older versions that time travel and rollback need. Keep the retention period at least as long as your recovery needs.
</details>

<details><summary><b>7.</b> Why keep a bronze layer at all?</summary>

It preserves the source exactly, so you can reprocess when rules change or bugs are found, and audit what was received.
</details>

<details><summary><b>8.</b> Delta, Iceberg and Hudi?</summary>

Open table formats that add a metadata layer over Parquet files for transactions, schema management and time travel. They differ in design details and ecosystem support, but solve the same problem.
</details>

## Official documentation

- [Delta Lake documentation](https://docs.delta.io/latest/index.html) · [Quickstart](https://docs.delta.io/latest/quick-start.html) · [Releases and Spark compatibility](https://docs.delta.io/latest/releases.html)
- [Delta table batch reads and writes](https://docs.delta.io/latest/delta-batch.html) · [Table deletes, updates and merges](https://docs.delta.io/latest/delta-update.html)
- [Apache Iceberg](https://iceberg.apache.org/docs/latest/) · [Apache Hudi](https://hudi.apache.org/docs/overview)
- [Databricks medallion architecture](https://docs.databricks.com/en/lakehouse/medallion.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Cleaning and Quality at Scale](07-cleaning-and-quality-at-scale.md) | [Module home](README.md#topics-covered) | [Performance and Tuning →](09-performance-and-tuning.md) |
