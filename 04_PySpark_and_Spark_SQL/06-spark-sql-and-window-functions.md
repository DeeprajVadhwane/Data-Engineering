# 06 · Spark SQL and Window Functions

> **Module 04 · Topic 06 of 10** &nbsp;|&nbsp; Reading time: ~65 min &nbsp;|&nbsp; Level: Intermediate

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Aggregations and Joins](05-aggregations-and-joins.md) &nbsp;·&nbsp; [Next: Cleaning and Quality at Scale →](07-cleaning-and-quality-at-scale.md)

![SQL and the DataFrame API compile to the same plan](assets/diagrams/svg/06-sql-and-dataframe.svg)

## What you will learn

- How to run **SQL** on DataFrames with temporary views
- That SQL and the DataFrame API produce the **same plan**, so you can mix them freely
- **CTEs** and subqueries in Spark SQL
- **Window functions** in both SQL and PySpark: ranking, running totals, `LAG`, and latest row per key

---

## 1. The business problem

Your team knows SQL ([Module 02](../02_SQL_for_Data_Engineers/README.md)). Analysts want to keep writing SQL, and the data now lives in Spark. Engineers want to use Python for the rest of the pipeline. Both groups need to work on the same data without rewriting each other's logic.

| Need | Solution |
|---|---|
| Analysts write SQL on pipeline tables | Register DataFrames as views |
| Engineers write pipeline steps in Python | DataFrame API |
| Reuse a Module 02 query unchanged | `spark.sql("...")` |
| "Latest row per key", "top 3 per group", "growth vs last quarter" | Window functions |

Spark SQL is not a second engine. It is another **front door** to the same one.

---

## 2. Temporary views and `spark.sql`

`createOrReplaceTempView` gives a DataFrame a name that SQL can use. `spark.sql` runs a query and returns a **DataFrame**.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F, Window

spark = get_spark()
t = load_tables(spark)       # also registers temp views: customers, products, orders, order_items, ...

print([table.name for table in spark.catalog.listTables()])

result = spark.sql("""
    SELECT status, COUNT(*) AS orders
    FROM orders
    GROUP BY status
    ORDER BY status
""")
print(type(result).__name__)
result.show()
```

```text
['customers', 'order_items', 'orders', 'products', 'raw_orders_stage', 'returns']
DataFrame
+---------+------+
|   status|orders|
+---------+------+
|cancelled|    50|
|completed|   852|
|  pending|    14|
+---------+------+
```

A temporary view is just a name for a plan. It stores no data and lasts for the session. Because the result is a DataFrame, you can keep chaining Python after the SQL.

### SQL and the DataFrame API compile to the same plan

```python
sql_df = spark.sql("SELECT channel, COUNT(*) AS n FROM orders WHERE status = 'completed' GROUP BY channel")
api_df = t["orders"].where(F.col("status") == "completed").groupBy("channel").agg(F.count("*").alias("n"))

sql_df.explain()
print("Same rows:", sorted(sql_df.collect()) == sorted(api_df.collect()))
```

```text
== Physical Plan ==
AdaptiveSparkPlan isFinalPlan=false
+- HashAggregate(keys=[channel#14], functions=[count(1)])
   +- Exchange hashpartitioning(channel#14, 4), ENSURE_REQUIREMENTS, [plan_id=104]
      +- HashAggregate(keys=[channel#14], functions=[partial_count(1)])
         +- Project [channel#14]
            +- Filter (isnotnull(status#13) AND (status#13 = completed))
               +- Scan ExistingRDD[order_id#10L,customer_id#11L,order_date#12,status#13,channel#14,shipping_fee#15]


Same rows: True
```

Both are parsed into a logical plan, optimised by Catalyst, and turned into the same physical plan ([Topic 02](02-spark-architecture-and-execution-model.md)). Choose by readability, not speed:

| Use SQL when | Use the DataFrame API when |
|---|---|
| The logic is a reporting query | You build steps programmatically (loops over columns, parameters) |
| Analysts must read and review it | You want IDE help, tests and reuse as Python functions |
| You are porting a warehouse query | You need the type checking and composition of code |

---

## 3. CTEs and subqueries

Common table expressions work as in Module 02. Quarterly revenue by region, in SQL:

```python
quarterly = spark.sql("""
    WITH line_revenue AS (
        SELECT o.order_id, o.order_date, c.region, i.quantity * i.unit_price AS amount
        FROM orders o
        JOIN order_items i ON i.order_id = o.order_id
        JOIN customers   c ON c.customer_id = o.customer_id
        WHERE o.status = 'completed'
    )
    SELECT region,
           CONCAT(YEAR(TO_DATE(order_date)), '-Q', QUARTER(TO_DATE(order_date))) AS quarter,
           ROUND(SUM(amount), 1) AS revenue
    FROM line_revenue
    GROUP BY region, quarter
    ORDER BY region, quarter
""")
quarterly.createOrReplaceTempView("quarterly")
quarterly.show(8)
```

```text
+------+-------+---------+
|region|quarter|  revenue|
+------+-------+---------+
|  East|2025-Q3| 596778.0|
|  East|2025-Q4| 582948.9|
| North|2025-Q3| 372889.0|
| North|2025-Q4| 402468.2|
| South|2025-Q3| 809421.0|
| South|2025-Q4| 873558.6|
|  West|2025-Q3| 368579.0|
|  West|2025-Q4|1197802.8|
+------+-------+---------+
```

The result became a view called `quarterly`, which later queries can use. This is how pipelines pass an intermediate result between steps.

---

## 4. Window functions

A window function computes a value **for each row using related rows**, without collapsing them like `GROUP BY` ([Module 02, Topic 06](../02_SQL_for_Data_Engineers/06-window-functions.md)). The anatomy:

```sql
function() OVER (PARTITION BY group_column ORDER BY sort_column [frame])
```

In PySpark the `OVER (...)` part is a `Window` specification:

```python
w = Window.partitionBy("region").orderBy("quarter")
F.lag("revenue").over(w)
```

| Family | Functions | Typical use |
|---|---|---|
| **Ranking** | `row_number`, `rank`, `dense_rank`, `ntile` | Top N per group, deduplication |
| **Offset** | `lag`, `lead` | Compare with the previous or next row |
| **Aggregate** | `sum`, `avg`, `count` with `.over(w)` | Running totals, moving averages |
| **Position** | `first`, `last` | First or last value in the window |

### Growth versus the previous quarter

The question from Module 02: how did each region's revenue change from Q3 to Q4? In SQL:

```python
growth = spark.sql("""
    SELECT region, quarter, revenue,
           LAG(revenue) OVER (PARTITION BY region ORDER BY quarter) AS previous,
           ROUND(100.0 * (revenue - LAG(revenue) OVER (PARTITION BY region ORDER BY quarter))
                 / LAG(revenue) OVER (PARTITION BY region ORDER BY quarter), 1) AS growth_pct
    FROM quarterly
    WHERE quarter IN ('2025-Q3', '2025-Q4')
    ORDER BY region, quarter
""")
growth.where("quarter = '2025-Q4'").select("region", "previous", "revenue", "growth_pct").show()
```

```text
+------+--------+---------+----------+
|region|previous|  revenue|growth_pct|
+------+--------+---------+----------+
|  East|596778.0| 582948.9|      -2.3|
| North|372889.0| 402468.2|       7.9|
| South|809421.0| 873558.6|       7.9|
|  West|368579.0|1197802.8|     225.0|
+------+--------+---------+----------+
```

The filter `WHERE quarter IN (...)` runs **before** the window function, so `LAG` for Q3 is the Q3 row's neighbour within those two quarters only. West grew 225.0%, from 368,579.0 to 1,197,802.8, and East shrank 2.3%, the same story as in Module 02.

The same in PySpark:

```python
w = Window.partitionBy("region").orderBy("quarter")

growth_api = (
    quarterly.where(F.col("quarter").isin("2025-Q3", "2025-Q4"))
    .withColumn("previous", F.lag("revenue").over(w))
    .withColumn("growth_pct", F.round(100.0 * (F.col("revenue") - F.col("previous")) / F.col("previous"), 1))
    .where(F.col("quarter") == "2025-Q4")
    .select("region", "previous", "revenue", "growth_pct")
    .orderBy("region")
)
growth_api.show()
```

```text
+------+--------+---------+----------+
|region|previous|  revenue|growth_pct|
+------+--------+---------+----------+
|  East|596778.0| 582948.9|      -2.3|
| North|372889.0| 402468.2|       7.9|
| South|809421.0| 873558.6|       7.9|
|  West|368579.0|1197802.8|     225.0|
+------+--------+---------+----------+
```

### Top N per group

Top 2 products by revenue within each category, using `dense_rank`:

```python
product_revenue = spark.sql("""
    SELECT p.category, p.name AS product, ROUND(SUM(i.quantity * i.unit_price), 0) AS revenue
    FROM order_items i JOIN products p ON p.product_id = i.product_id
    GROUP BY p.category, p.name
""")

wr = Window.partitionBy("category").orderBy(F.col("revenue").desc())
top2 = (product_revenue
        .withColumn("rank", F.dense_rank().over(wr))
        .where("rank <= 2")
        .orderBy("category", "rank"))
top2.show(6, truncate=False)
```

```text
+-----------+-----------------+--------+----+
|category   |product          |revenue |rank|
+-----------+-----------------+--------+----+
|Electronics|Smart Watch      |917847.0|1   |
|Electronics|Bluetooth Speaker|570727.0|2   |
|Fashion    |Running Shoes    |567188.0|1   |
|Fashion    |Denim Jacket     |484787.0|2   |
|Grocery    |Olive Oil 1L     |186093.0|1   |
|Grocery    |Basmati Rice 5kg |175266.0|2   |
+-----------+-----------------+--------+----+
only showing top 6 rows
```

A window function cannot be used directly in `WHERE`, so compute it in a column first, then filter, as here. In SQL that is a CTE or subquery.

### Running totals and frames

```python
w_running = Window.partitionBy("region").orderBy("quarter").rowsBetween(Window.unboundedPreceding, Window.currentRow)

(quarterly
   .withColumn("running_revenue", F.round(F.sum("revenue").over(w_running), 1))
   .where("region = 'West'")
   .select("quarter", "revenue", "running_revenue")
   .show())
```

```text
+-------+---------+---------------+
|quarter|  revenue|running_revenue|
+-------+---------+---------------+
|2025-Q3| 368579.0|       368579.0|
|2025-Q4|1197802.8|      1566381.8|
+-------+---------+---------------+
```

The **frame** (`rowsBetween`) says which rows around the current one to include. This frame, from the first row up to the current row, produces a running total. If you add `orderBy` without a frame, the default frame already behaves this way for aggregates, which surprises people, so state it explicitly.

### Latest row per key

`dropDuplicates` keeps an arbitrary row ([Topic 04](04-transformations-and-column-expressions.md)). To keep the **latest**, rank within each key and keep rank 1. Each customer's most recent order:

```python
latest_wnd = Window.partitionBy("customer_id").orderBy(F.col("order_date").desc(), F.col("order_id").desc())

latest = (t["orders"]
          .withColumn("rn", F.row_number().over(latest_wnd))
          .where("rn = 1")
          .drop("rn"))

print("rows:", latest.count(), "| distinct customers with orders:", t["orders"].select("customer_id").distinct().count())
latest.orderBy("customer_id").select("customer_id", "order_id", "order_date").show(3)
```

```text
rows: 54 | distinct customers with orders: 54
+-----------+--------+----------+
|customer_id|order_id|order_date|
+-----------+--------+----------+
|          1|     891|2025-12-28|
|          2|     740|2025-11-29|
|          3|     834|2025-12-17|
+-----------+--------+----------+
only showing top 3 rows
```

One row per customer. Notice the second sort key, `order_id`, as a **tie-breaker**: without it, two orders on the same date make the winner arbitrary, and a rerun could pick a different row. A deterministic result needs a deterministic order.

### The cost of windows

A window with `PARTITION BY` forces all rows of a partition value onto one task, which is a shuffle by that key. With no `PARTITION BY`, **all data goes to one task**, which does not scale. Spark warns about it in the logs. Always partition windows on a key with many values, and watch for skew ([Topic 09](09-performance-and-tuning.md)).

---

## 5. Mixing SQL and Python in a pipeline

A common layout is SQL for the business logic and Python for the glue:

```python
def revenue_by_region(spark, status):
    return spark.sql(f"... WHERE o.status = '{status}' ...")      # avoid this; see below
```

Building SQL by pasting values into a string is open to injection and quoting bugs. Since Spark 3.4 you can pass parameters safely:

```python
safe = spark.sql(
    "SELECT COUNT(*) AS n FROM orders WHERE status = :status AND channel = :channel",
    args={"status": "completed", "channel": "web"},
)
safe.show()
```

```text
+---+
|  n|
+---+
|286|
+---+
```

The values are bound as parameters, not text. It is the same reason Module 02 used `?` placeholders.

---

## 6. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Windows without `PARTITION BY`** | All rows go to a single task |
| **Windows are shuffles** | Reuse one window specification for several columns so Spark sorts once |
| **Tie-breakers** | `ROW_NUMBER` with a non-unique `ORDER BY` is non-deterministic |
| **Temp views are session-scoped** | They vanish when the session ends. Use tables for sharing |
| **Filtering after windows** | Filter on the rank column in an outer step, not in the same `WHERE` |
| **SQL strings** | Hard to test and refactor at scale. Use parameters, not string formatting |
| **SQL dialect** | Spark SQL is close to ANSI SQL but differs from the warehouse you came from, for example in date functions |

## 7. Real-world applications

- **Latest-record selection** for slowly changing data and CDC feeds.
- **Top-N reports** by category, region or customer.
- **Period-over-period metrics** with `LAG`.
- **Sessionisation:** gaps between events per user with `LAG` and a running sum.
- **Deduplication** of event streams by key and timestamp.

---

## Key takeaways

1. `createOrReplaceTempView` makes a DataFrame queryable. `spark.sql` returns a DataFrame.
2. SQL and the DataFrame API share one optimiser and give the same plan. Choose by readability.
3. CTEs and subqueries work as in Module 02, and a result can be saved as a view for the next step.
4. A window is `function OVER (PARTITION BY ... ORDER BY ... frame)`, in SQL or with `Window.partitionBy(...)` in PySpark.
5. `row_number` for deduplication, `dense_rank` for ties, `lag` for period comparisons, a frame for running totals.
6. Always include a tie-breaker in `ORDER BY` when you keep one row per key.
7. Windows shuffle data. Partition them on a high-cardinality key.
8. Bind values with parameters rather than building SQL strings.

## Interview questions

<details><summary><b>1.</b> What is a temporary view in Spark?</summary>

A name registered for a DataFrame's query plan so SQL can reference it. It stores no data and exists only for the session.
</details>

<details><summary><b>2.</b> Is Spark SQL slower than the DataFrame API?</summary>

No. Both are converted to a logical plan, optimised by Catalyst and executed by the same engine. The plans are identical for equivalent logic.
</details>

<details><summary><b>3.</b> How do you keep the latest record per key?</summary>

Use `row_number()` over a window partitioned by the key and ordered by the timestamp descending, plus a unique tie-breaker, then keep rows where it equals 1.
</details>

<details><summary><b>4.</b> <code>rank</code>, <code>dense_rank</code> and <code>row_number</code>?</summary>

`row_number` gives unique sequential numbers. `rank` gives tied rows the same number and skips the next ones. `dense_rank` gives ties the same number with no gaps.
</details>

<details><summary><b>5.</b> Why can you not use a window function in <code>WHERE</code>?</summary>

`WHERE` is evaluated before windows are computed. Compute the window in a column or CTE and filter in an outer query.
</details>

<details><summary><b>6.</b> What happens with a window that has no <code>PARTITION BY</code>?</summary>

All rows are moved to one partition and processed by one task, which is slow and may run out of memory on large data.
</details>

<details><summary><b>7.</b> How would you compute a running total?</summary>

`sum(col).over(Window.partitionBy(key).orderBy(order_col).rowsBetween(Window.unboundedPreceding, Window.currentRow))`.
</details>

<details><summary><b>8.</b> How do you pass values into <code>spark.sql</code> safely?</summary>

Use named parameter markers such as `:status` with the `args` dictionary (Spark 3.4+), rather than formatting values into the string.
</details>

## Official documentation

- [Spark SQL guide](https://spark.apache.org/docs/latest/sql-programming-guide.html) · [SQL reference](https://spark.apache.org/docs/latest/sql-ref.html)
- [Window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html) · [Built-in window functions](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html#window-functions)
- [Common table expressions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-cte.html)
- [PySpark Window](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/window.html)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Aggregations and Joins](05-aggregations-and-joins.md) | [Module home](README.md#topics-covered) | [Cleaning and Quality at Scale →](07-cleaning-and-quality-at-scale.md) |
