# 04 · Transformations and Column Expressions

> **Module 04 · Topic 04 of 10** &nbsp;|&nbsp; Reading time: ~65 min &nbsp;|&nbsp; Level: Intermediate

[Module home](README.md) &nbsp;·&nbsp; [← Previous: DataFrames, Reading and Writing Data](03-dataframes-reading-and-writing-data.md) &nbsp;·&nbsp; [Next: Aggregations and Joins →](05-aggregations-and-joins.md)

![A chain of transformations builds one plan](assets/diagrams/svg/04-transformation-chain.svg)

## What you will learn

- How to **select, rename, add and drop** columns
- How **column expressions** work, and how to **filter** rows correctly
- `when/otherwise` for **conditional logic**, and how Spark handles **NULL**
- Working with **dates and strings** using built-in functions
- Why built-in functions beat **Python UDFs**, and how to work with **arrays** (`explode`)

---

## 1. The business problem

The orders table has what the business needs, but not in the shape it needs it.

| Request | What the data has | What is needed |
|---|---|---|
| "Revenue by quarter" | `order_date` as text `'2025-10-17'` | A real date, and a `2025-Q4` label |
| "Group order lines into sizes" | Only `quantity` and `unit_price` | A `line_total`, and a size band: small, medium, large |
| "Customers by city" | 4 customers with no city, 6 with no segment | Clear handling of unknowns |
| "Customer tenure" | A `signup_date` | Days since signup at year end |
| Reuse the logic across many jobs | Copy-pasted expressions | Clean, testable steps |

In SQL this was `CAST`, `CASE WHEN`, `COALESCE` and date functions ([Module 02, Topic 02](../02_SQL_for_Data_Engineers/02-querying-fundamentals.md)). PySpark has equivalents for all of them as **functions on columns**. This topic is the translation table, plus the parts that are new in Spark.

---

## 2. The model: DataFrames in, DataFrames out

Every transformation takes a DataFrame and **returns a new one**. They chain naturally, and each line only extends the plan ([Topic 02](02-spark-architecture-and-execution-model.md)). Nothing runs until an action.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F
from pyspark.sql.types import StringType

spark = get_spark()
tables = load_tables(spark)
orders, customers, items = tables["orders"], tables["customers"], tables["order_items"]

print(type(orders.where(F.col("status") == "completed")).__name__)
```

```text
DataFrame
```

`where` returned a DataFrame, not rows. Nothing was computed. The standard import is `from pyspark.sql import functions as F`, so every function is written `F.something`.

### Referring to columns

Four equivalent ways. Use `F.col` in pipeline code, because it works in every context:

| Style | Example | Notes |
|---|---|---|
| `F.col("name")` | `F.col("status") == "completed"` | The usual choice |
| String | `df.select("status")` | Fine for simple selection |
| Attribute | `df.status` | Breaks if the name has spaces or clashes with a method |
| Index | `df["status"]` | Useful to disambiguate columns after a join |

---

## 3. Selecting, adding, renaming and dropping columns

| Task | Method | SQL equivalent |
|---|---|---|
| Choose columns | `select("a", "b")` | `SELECT a, b` |
| Add or replace a column | `withColumn("new", expr)` | `SELECT *, expr AS new` |
| Rename | `withColumnRenamed("old", "new")` | `AS` |
| Remove | `drop("a")` | Leave it out of `SELECT` |
| Write SQL text | `selectExpr("a * 2 AS b")` | Direct |

Converting the text date to a real date and deriving a month and a quarter label:

```python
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
```

```text
+--------+----------+----------+-------+---------+
|order_id|order_date|year_month|quarter|   status|
+--------+----------+----------+-------+---------+
|       1|2025-07-01|   2025-07|2025-Q3|completed|
|       2|2025-07-01|   2025-07|2025-Q3|completed|
|       3|2025-07-01|   2025-07|2025-Q3|completed|
+--------+----------+----------+-------+---------+
only showing top 3 rows
root
 |-- order_id: long (nullable = true)
 |-- order_date: date (nullable = true)
 |-- year_month: string (nullable = true)
 |-- quarter: string (nullable = false)
 |-- status: string (nullable = true)
```

`order_date` is now a `date`. `withColumn` with an existing name **replaces** that column. Because the quarter is computed from a real date, the label is right even for dates near the end of a quarter, which string slicing would get wrong.

### Casting

`cast` converts a column's type, like SQL `CAST`:

```python
F.col("amount").cast("double")
F.col("order_id").cast("string")
F.col("price").cast("decimal(12,2)")
```

What happens to a value that cannot be converted depends on **ANSI mode** (`spark.sql.ansi.enabled`). It is **on by default in Spark 4**, where `cast('abc' as double)` raises a `CAST_INVALID_INPUT` error. In Spark 3.x and with ANSI off, the same cast silently gives `NULL`, the same silent-failure risk as SQLite in Module 02. To get `NULL` on purpose, whatever the setting, use `try_cast`. [Topic 07](07-cleaning-and-quality-at-scale.md) uses it to clean the raw orders.

---

## 4. Filtering rows

`where` and `filter` are identical. Conditions are **column expressions** combined with `&` (and), `|` (or) and `~` (not).

```python
completed_with_fee = orders.where((F.col("status") == "completed") & (F.col("shipping_fee") > 0))
print(completed_with_fee.count())
```

```text
230
```

### The brackets trap

In Python, `&` binds **more tightly** than `==` and `>`. So without brackets, Python evaluates `"completed" & F.col("shipping_fee")` first, and Spark refuses:

```python
try:
    orders.where(F.col("status") == "completed" & F.col("shipping_fee") > 0)
except Exception as error:
    print(type(error).__name__, "-", str(error).splitlines()[0][:70])
```

```text
PySparkValueError - [CANNOT_CONVERT_COLUMN_INTO_BOOL] Cannot convert column into bool (off
```

The error is Spark telling you that Python's `and` or `&` precedence produced something that is not a boolean. **Always put each comparison in brackets.**

### Useful filter expressions

| Need | PySpark | SQL |
|---|---|---|
| In a list | `F.col("channel").isin("web", "app")` | `IN (...)` |
| Range | `F.col("shipping_fee").between(0, 50)` | `BETWEEN` |
| Pattern | `F.col("name").like("A%")` | `LIKE` |
| Regex | `F.col("name").rlike("^A.*i$")` | `RLIKE` |
| Missing | `F.col("city").isNull()` | `IS NULL` |
| Present | `F.col("city").isNotNull()` | `IS NOT NULL` |
| Not equal | `F.col("status") != "cancelled"` | `<>` |

---

## 5. Conditional logic: `when` and `otherwise`

`F.when(condition, value)` is the `CASE WHEN` of PySpark. Conditions are checked in order, and the first match wins. `otherwise` is the `ELSE`. Without it, unmatched rows get `NULL`.

First a line total, then a size band:

```python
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
```

```text
+------+-----+---------+
|  size|lines|  revenue|
+------+-----+---------+
| large|  333|2523811.0|
|medium| 1148|2917729.6|
| small|  292| 198939.3|
+------+-----+---------+
```

Large lines are only 333 of 1,773, yet they bring in over 2.5 million. The same `CASE` logic in SQL would give the same numbers.

---

## 6. NULL handling

Spark follows SQL's three-valued logic exactly: `NULL == NULL` is not true, and `NULL` in a comparison gives `NULL` ([Module 02, Topic 02](../02_SQL_for_Data_Engineers/02-querying-fundamentals.md)). The customers table has unknown cities and segments.

```python
customers.agg(
    F.count("*").alias("customers"),
    F.count("city").alias("city_known"),                              # count(col) ignores NULL
    F.sum(F.col("segment").isNull().cast("int")).alias("segment_null"),
).show()
```

```text
+---------+----------+------------+
|customers|city_known|segment_null|
+---------+----------+------------+
|       60|        56|           6|
+---------+----------+------------+
```

`F.count("city")` counts only non-null values, so 60 customers but 56 known cities, exactly the `COUNT(*)` versus `COUNT(col)` rule from SQL.

| Task | PySpark | SQL |
|---|---|---|
| Replace NULL | `F.coalesce("city", F.lit("Unknown"))` | `COALESCE(city, 'Unknown')` |
| Fill defaults in many columns | `df.na.fill({"city": "Unknown", "segment": "None"})` | |
| Drop rows with NULLs | `df.na.drop(subset=["city"])` | `WHERE city IS NOT NULL` |
| Turn a value into NULL | `F.nullif(col, F.lit(""))` (Spark 3.5+) or `when(col == "", None).otherwise(col)` | `NULLIF` |
| NULL-safe equality | `F.col("a").eqNullSafe(F.col("b"))` | `IS NOT DISTINCT FROM` |

```python
(customers
    .where(F.col("segment").isNull())
    .select("customer_id", F.coalesce("city", F.lit("Unknown")).alias("city"), "segment")
    .orderBy("customer_id")
    .show(4))
```

```text
+-----------+-------+-------+
|customer_id|   city|segment|
+-----------+-------+-------+
|         10| Jaipur|   NULL|
|         20|Kolkata|   NULL|
|         30|Unknown|   NULL|
|         40|Kolkata|   NULL|
+-----------+-------+-------+
only showing top 4 rows
```

`F.lit("Unknown")` creates a column holding a constant. Many mistakes come from forgetting that a function needs a **column**, not a bare Python value, in places where Spark expects one.

---

## 7. Dates and strings

### Dates

| Task | Function |
|---|---|
| Text to date | `F.to_date("col")`, with a format when needed: `F.to_date("col", "dd/MM/yyyy")` |
| Parts | `F.year`, `F.month`, `F.quarter`, `F.dayofweek` |
| Format as text | `F.date_format("col", "yyyy-MM")` |
| Difference in days | `F.datediff(end, start)` |
| Add or subtract | `F.date_add`, `F.add_months` |
| Round down | `F.date_trunc("month", "col")` |
| Today | `F.current_date()` (never use it in logic that must be repeatable) |

```python
tenure = customers.select(
    "customer_id",
    F.datediff(F.lit("2025-12-31").cast("date"), F.to_date("signup_date")).alias("tenure_days"),
)
tenure.orderBy("customer_id").show(3)
```

```text
+-----------+-----------+
|customer_id|tenure_days|
+-----------+-----------+
|          1|        569|
|          2|        503|
|          3|        178|
+-----------+-----------+
only showing top 3 rows
```

Use a fixed reference date, not `current_date()`, in pipelines. A job that depends on today's date gives a different answer when rerun tomorrow, which breaks the idempotency habit from Module 02.

### Strings

| Task | Function |
|---|---|
| Trim, case | `F.trim`, `F.lower`, `F.upper`, `F.initcap` |
| Replace | `F.regexp_replace("col", ",", "")` |
| Split to array | `F.split("col", ",")` |
| Join | `F.concat_ws("-", "a", "b")` |
| Slice | `F.substring("col", 1, 3)` |
| Length | `F.length("col")` |

```python
messy = spark.createDataFrame([("  meera IYER ", "1,200.50"), ("rohan shah", "800")], "customer string, amount string")

cleaned = messy.select(
    F.initcap(F.trim("customer")).alias("customer"),
    F.regexp_replace("amount", ",", "").cast("double").alias("amount"),
)
cleaned.show()
```

```text
+----------+------+
|  customer|amount|
+----------+------+
|Meera Iyer|1200.5|
|Rohan Shah| 800.0|
+----------+------+
```

These chain just like the Python string methods in [Module 03, Topic 07](../03_Python_for_Data_Engineers/07-strings-i.md), but they run on every row in parallel inside Spark.

---

## 8. Built-in functions versus Python UDFs

A **UDF** (user-defined function) lets you apply your own Python function to a column. It is tempting, because you already know Python. It is usually the wrong choice.

```python
from pyspark.sql.types import StringType

def band(total):
    return "large" if total >= 5000 else "medium" if total >= 1000 else "small"

band_udf = F.udf(band, StringType())

with_udf = lines.withColumn("size", band_udf("line_total"))
with_udf.explain()
```

```text
== Physical Plan ==
*(2) Project [order_id#16L, line_no#17L, product_id#18L, quantity#19L, unit_price#20, line_total#62, pythonUDF0#152 AS size#151]
+- ArrowEvalPython [band(line_total#62)#150], [pythonUDF0#152], 101
   +- *(1) Project [order_id#16L, line_no#17L, product_id#18L, quantity#19L, unit_price#20, round((cast(quantity#19L as double) * unit_price#20), 2) AS line_total#62]
      +- *(1) Scan ExistingRDD[order_id#16L,line_no#17L,product_id#18L,quantity#19L,unit_price#20]
```

Reading the plan from the bottom up, a new step appears between the scan and the projection: **`ArrowEvalPython`** (named `BatchEvalPython` in older versions). It means that Spark must send rows out of the JVM to a **separate Python process**, run your function, and bring the results back.

| | **Built-in function** | **Python UDF** |
|---|---|---|
| **Runs in** | Spark's engine (JVM), optimised | A separate Python process |
| **Data movement** | None | Rows serialised to Python and back |
| **Optimiser** | Sees inside, can push filters and prune columns | Treats it as a **black box** |
| **Speed** | Fast | Several times slower, often much more |

It produces the same answer, which we can verify:

```python
by_udf = with_udf.groupBy("size").count().orderBy("size").collect()
by_builtin = sized.groupBy("size").count().orderBy("size").collect()
print("Same result as when/otherwise:", by_udf == by_builtin)
```

```text
Same result as when/otherwise: True
```

**Rule:** look for a built-in function first. `pyspark.sql.functions` has several hundred. Use a UDF only when no combination of built-ins can express the logic. If you must, a **pandas UDF** (vectorised, using Apache Arrow) is far faster than a plain UDF because it processes whole batches.

---

## 9. Arrays and `explode`

Real data often has lists inside a column. `split` makes an array, and `explode` turns each array element into **its own row**, like unnesting.

```python
baskets = spark.createDataFrame([(1, "shoes,socks"), (2, "cap")], "order_id long, items string")

baskets.withColumn("item", F.explode(F.split("items", ","))).show()
```

```text
+--------+-----------+-----+
|order_id|      items| item|
+--------+-----------+-----+
|       1|shoes,socks|shoes|
|       1|shoes,socks|socks|
|       2|        cap|  cap|
+--------+-----------+-----+
```

Order 1 became two rows. This is how you turn a JSON array of line items into the one-row-per-line shape that SQL works well with, and it is the **grain** question from [Module 02, Topic 08](../02_SQL_for_Data_Engineers/08-modelling-and-loading-with-sql.md) again: after `explode`, one row means one item, not one order.

Related functions: `F.size("arr")`, `F.array_contains("arr", "x")`, `F.collect_list("col")` (aggregate rows back into an array), and `F.struct(...)` for nested records.

---

## 10. Other everyday transformations

```python
print("distinct channels:", [row.channel for row in orders.select("channel").distinct().orderBy("channel").collect()])
print("one order per status:", orders.dropDuplicates(["status"]).count())
```

```text
distinct channels: ['app', 'marketplace', 'web']
one order per status: 3
```

| Task | Method |
|---|---|
| Unique rows | `distinct()` |
| Unique by columns | `dropDuplicates(["a", "b"])` (keeps an arbitrary row per key, unlike `ROW_NUMBER`) |
| Sort | `orderBy("a")`, `orderBy(F.col("a").desc())` |
| First N | `limit(n)` |
| Stack DataFrames with the same columns | `union` / `unionByName` (prefer `unionByName`) |
| Sample | `sample(0.1, seed=42)` |

`dropDuplicates` keeps an arbitrary row, so when you need *the latest* row per key, use a window function ([Topic 06](06-spark-sql-and-window-functions.md)).

---

## 11. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Operator precedence** | `&`, `|`, `~` need brackets around each comparison |
| **UDF cost** | Slow and opaque to the optimiser. Prefer built-ins, then pandas UDFs |
| **Cast failures** | With ANSI on (Spark 4 default) a bad `cast` fails the job. With ANSI off it gives `NULL`. Use `try_cast` and validate (Topic 07) |
| **`withColumn` in long loops** | Each call adds a projection to the plan. For many columns, use one `select` |
| **Time zones** | Timestamps depend on `spark.sql.session.timeZone`. This module fixes it to UTC |
| **Non-deterministic functions** | `current_date()`, `rand()` make reruns differ |
| **Column names** | Avoid spaces and special characters. They need backticks and cause trouble in downstream tools |
| **`collect()`** | Pulls data to the driver. Use it only on small results |

## 12. Real-world applications

- **Standardisation:** trim, case-fix and cast raw columns into a typed silver table.
- **Feature columns:** quarters, tenure and size bands for dashboards and models.
- **Flattening nested data:** `explode` on arrays from JSON APIs.
- **Reusable pipeline steps:** small functions that take a DataFrame and return a DataFrame, which can be tested separately.

---

## Key takeaways

1. Every transformation returns a **new** DataFrame, and nothing runs until an action.
2. Use `select`, `withColumn`, `withColumnRenamed` and `drop` to shape columns. `withColumn` with an existing name replaces it.
3. Put brackets around every comparison combined with `&`, `|` or `~`.
4. `F.when(...).otherwise(...)` is `CASE WHEN`. Conditions are checked in order.
5. NULL follows SQL rules. Use `isNull`, `coalesce` and `na.fill`, and remember `count(col)` skips NULLs.
6. Convert text to real dates with `to_date`, and use fixed reference dates, not `current_date()`, in repeatable jobs.
7. Prefer **built-in functions**. A Python UDF is a black box that moves data to another process.
8. `explode` unnests arrays into rows. Check the grain afterwards.

## Interview questions

<details><summary><b>1.</b> What does <code>withColumn</code> do if the column already exists?</summary>

It replaces that column with the new expression, returning a new DataFrame. DataFrames are immutable, so the original is unchanged.
</details>

<details><summary><b>2.</b> Why must conditions in <code>where</code> be wrapped in brackets when combined with <code>&</code>?</summary>

In Python `&` has higher precedence than comparison operators, so `a == 1 & b > 2` is parsed as `a == (1 & b) > 2`, which fails or gives wrong results. Writing `(a == 1) & (b > 2)` fixes the order.
</details>

<details><summary><b>3.</b> How do you write a CASE expression in PySpark?</summary>

`F.when(cond1, v1).when(cond2, v2).otherwise(default)`. Branches are evaluated in order, and rows matching none get the `otherwise` value, or `NULL` if it is omitted.
</details>

<details><summary><b>4.</b> How does Spark treat NULL in comparisons and counts?</summary>

Like SQL: any comparison with NULL gives NULL, which a filter treats as false, and `NULL == NULL` is not true. `count("col")` ignores NULLs, while `count("*")` counts all rows. Use `isNull()`, `coalesce` or `eqNullSafe` to handle them.
</details>

<details><summary><b>5.</b> Why are Python UDFs slower than built-in functions?</summary>

Rows must be serialised and sent from the JVM to a Python worker process and back, and the optimiser cannot see inside the function, so it cannot optimise around it. Built-ins run inside the engine and are optimised. Pandas UDFs reduce the cost by processing batches with Arrow.
</details>

<details><summary><b>6.</b> What does <code>explode</code> do?</summary>

It converts each element of an array (or map) column into its own row, repeating the other columns. The row grain changes, so check counts afterwards.
</details>

<details><summary><b>7.</b> <code>distinct</code> versus <code>dropDuplicates(["key"])</code>?</summary>

`distinct` removes fully identical rows. `dropDuplicates` with columns keeps one arbitrary row per key combination. To keep the latest row per key deterministically, use `row_number()` over a window.
</details>

<details><summary><b>8.</b> Why avoid <code>current_date()</code> in a repeatable pipeline?</summary>

It changes with the day the job runs, so a rerun produces different results. Pass the processing date as a parameter instead.
</details>

## Official documentation

- [PySpark SQL functions](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/functions.html)
- [PySpark Column](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/column.html) · [DataFrame](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/dataframe.html)
- [Spark SQL built-in functions](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html) · [NULL semantics](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html)
- [Python user-defined functions](https://spark.apache.org/docs/latest/api/python/user_guide/sql/python_udtf.html) · [pandas UDFs](https://spark.apache.org/docs/latest/api/python/user_guide/sql/arrow_pandas.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← DataFrames, Reading and Writing Data](03-dataframes-reading-and-writing-data.md) | [Module home](README.md#topics-covered) | [Aggregations and Joins →](05-aggregations-and-joins.md) |
