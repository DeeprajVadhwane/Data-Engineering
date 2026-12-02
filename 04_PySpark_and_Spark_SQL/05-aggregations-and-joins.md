# 05 · Aggregations and Joins

> **Module 04 · Topic 05 of 10** &nbsp;|&nbsp; Reading time: ~70 min &nbsp;|&nbsp; Level: Intermediate

[Module home](README.md) &nbsp;·&nbsp; [← Previous: Transformations and Column Expressions](04-transformations-and-column-expressions.md) &nbsp;·&nbsp; [Next: Spark SQL and Window Functions →](06-spark-sql-and-window-functions.md)

![Aggregation and join shuffle data between partitions](assets/diagrams/svg/05-shuffle-join.svg)

## What you will learn

- `groupBy` and `agg`, and the aggregate functions you use daily
- The **join types** and how to join the XYZ tables correctly
- How Spark executes a join: **broadcast hash join** versus **sort-merge join**
- How to read join behaviour in `explain()`, and the common join mistakes

---

## 1. The business problem

Management wants revenue by region. The facts are in `order_items`, the region is in `customers`, and the status is in `orders`. Three tables, one answer.

| Question | Tables needed |
|---|---|
| Revenue by region, completed orders only | `order_items` + `orders` + `customers` |
| Which products are never ordered? | `products` + `order_items` |
| Return rate by category | `returns` + `order_items` + `products` |

This is [Module 02, Topic 04](../02_SQL_for_Data_Engineers/04-joins.md) again. What is new is that on a cluster, rows with the same key must be brought **together on the same machine**, which means a **shuffle** ([Topic 02](02-spark-architecture-and-execution-model.md)).

---

## 2. Aggregations

`groupBy` splits rows into groups, and `agg` computes one or more aggregates per group.

```python
from xyz_spark import get_spark, load_tables
from pyspark.sql import functions as F

spark = get_spark()
t = load_tables(spark)
orders, customers, items, products, returns = (
    t["orders"], t["customers"], t["order_items"], t["products"], t["returns"]
)

(orders.groupBy("status")
       .agg(F.count("*").alias("orders"),
            F.round(F.avg("shipping_fee"), 2).alias("avg_fee"),
            F.max("order_date").alias("latest"))
       .orderBy("status")
       .show())
```

```text
+---------+------+-------+----------+
|   status|orders|avg_fee|    latest|
+---------+------+-------+----------+
|cancelled|    50|  13.56|2025-12-28|
|completed|   852|  15.27|2025-12-29|
|  pending|    14|  19.64|2025-12-31|
+---------+------+-------+----------+
```

| Function | Meaning |
|---|---|
| `F.count("*")`, `F.count("col")` | Rows, or non-null values |
| `F.countDistinct("col")` | Exact distinct count (expensive) |
| `F.approx_count_distinct("col")` | Estimated distinct count, far cheaper on big data |
| `F.sum`, `F.avg`, `F.min`, `F.max` | The usual |
| `F.collect_list`, `F.collect_set` | Gather values into an array |
| `F.first`, `F.last` | Arbitrary within a group unless the data is ordered |

Aggregating without `groupBy` summarises the whole DataFrame, as in the previous topic.

---

## 3. Joining tables

```python
left.join(right, on="key", how="inner")
left.join(right, left["a"] == right["b"], "left")
```

| `how` | Returns | SQL |
|---|---|---|
| `inner` | Rows with a match on both sides | `INNER JOIN` |
| `left` | All left rows, matches from the right or NULL | `LEFT JOIN` |
| `right`, `outer` | The mirror image, and all rows from both | `RIGHT`, `FULL OUTER` |
| `left_semi` | Left rows that have a match, no right columns | `WHERE EXISTS` |
| `left_anti` | Left rows with **no** match | `WHERE NOT EXISTS` |
| `cross` | Every combination | `CROSS JOIN` |

Revenue by region, completed orders, joining all three tables:

```python
line_revenue = items.withColumn("line_total", F.col("quantity") * F.col("unit_price"))

revenue_by_region = (
    line_revenue
    .join(orders.where(F.col("status") == "completed"), "order_id")
    .join(customers, "customer_id")
    .groupBy("region")
    .agg(F.round(F.sum("line_total"), 1).alias("revenue"))
    .orderBy("region")
)
revenue_by_region.show()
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

These are the same four figures as the SQL version in Module 02 (East 1,179,726.9, North 775,357.2, South 1,682,979.6, West 1,566,381.8), now computed by an engine that could do the same on a billion rows.

### Passing the key as a name

`join(df, "order_id")` joins on a column of that name present in both and keeps **one** copy. If you write `join(df, orders["order_id"] == items["order_id"])` you get **two** `order_id` columns and later references become ambiguous. Prefer the name form when the key name is the same.

### Finding what did not match

`left_anti` answers "which products were never ordered?" without the NULL checks a `LEFT JOIN` needs:

```python
never_ordered = products.join(items, "product_id", "left_anti")
print("products never ordered:", never_ordered.count())
print("products with orders  :", products.join(items, "product_id", "left_semi").count())
```

```text
products never ordered: 0
products with orders  : 16
```

All 16 products have been ordered, so the anti join is empty. Semi and anti joins never multiply rows, which makes them safe for existence checks.

### The row multiplication trap

A join on a key that is not unique on the right repeats left rows. Check before you aggregate:

```python
joined = orders.join(returns, "order_id", "left")
print("orders:", orders.count(), "| after join:", joined.count())
print("returns per order > 1 exists:", returns.groupBy("order_id").count().where("count > 1").count() > 0)
```

```text
orders: 916 | after join: 921
returns per order > 1 exists: True
```

If an order has two returned lines, the order appears twice, and summing an order-level amount would double count. This is the **fan-out** issue from Module 02. Aggregate the many side first, then join.

---

## 4. How Spark runs a join

Spark picks a **join strategy**. The two that matter:

| Strategy | When | How | Shuffle |
|---|---|---|---|
| **Broadcast hash join** | One side is small (default under 10 MB) | Copy the small table to every executor, then join locally | None for the big side |
| **Sort-merge join** | Both sides are large | Shuffle both by key, sort, merge | Both sides |

Look at the plan for orders joined with the 60-row customers table:

```python
plan_df = orders.join(customers, "customer_id")
plan_df.explain()
```

```text
== Physical Plan ==
AdaptiveSparkPlan isFinalPlan=false
+- Project [customer_id#11L, order_id#10L, order_date#12, status#13, channel#14, shipping_fee#15, name#1, city#2, region#3, segment#4, signup_date#5]
   +- SortMergeJoin [customer_id#11L], [customer_id#0L], Inner
      :- Sort [customer_id#11L ASC NULLS FIRST], false, 0
      :  +- Exchange hashpartitioning(customer_id#11L, 4), ENSURE_REQUIREMENTS, [plan_id=1374]
      :     +- Filter isnotnull(customer_id#11L)
      :        +- Scan ExistingRDD[order_id#10L,customer_id#11L,order_date#12,status#13,channel#14,shipping_fee#15]
      +- Sort [customer_id#0L ASC NULLS FIRST], false, 0
         +- Exchange hashpartitioning(customer_id#0L, 4), ENSURE_REQUIREMENTS, [plan_id=1375]
            +- Filter isnotnull(customer_id#0L)
               +- Scan ExistingRDD[customer_id#0L,name#1,city#2,region#3,segment#4,signup_date#5]
```

Even though customers is tiny, Spark chose a **`SortMergeJoin`**. Read the plan from the bottom: each side has an `Exchange hashpartitioning(customer_id, 4)`, which is a shuffle, followed by a `Sort`. The reason is that these DataFrames were built from in-memory Python data, so Spark has **no size statistics** and cannot know that customers is small. When data is read from files such as Parquet, Spark knows the file sizes and would broadcast automatically below `spark.sql.autoBroadcastJoinThreshold` (10 MB by default).

When Spark cannot tell, you tell it with a **hint**:

```python
from pyspark.sql.functions import broadcast
hinted = orders.join(broadcast(customers), "customer_id")
hinted.explain()
```

```text
== Physical Plan ==
AdaptiveSparkPlan isFinalPlan=false
+- Project [customer_id#11L, order_id#10L, order_date#12, status#13, channel#14, shipping_fee#15, name#1, city#2, region#3, segment#4, signup_date#5]
   +- BroadcastHashJoin [customer_id#11L], [customer_id#0L], Inner, BuildRight, false, false
      :- Filter isnotnull(customer_id#11L)
      :  +- Scan ExistingRDD[order_id#10L,customer_id#11L,order_date#12,status#13,channel#14,shipping_fee#15]
      +- BroadcastExchange HashedRelationBroadcastMode(List(input[0, bigint, false]),false), [plan_id=1404]
         +- Filter isnotnull(customer_id#0L)
            +- Scan ExistingRDD[customer_id#0L,name#1,city#2,region#3,segment#4,signup_date#5]
```

Now the plan has `BroadcastHashJoin` with a `BroadcastExchange` on the customers side, and the orders side has no `Exchange` at all. The small table is copied to every executor, and the large table is joined where it already sits. That is the saving: no shuffle of the big side.

The plan above is an **adaptive** plan (`AdaptiveSparkPlan isFinalPlan=false`). With Adaptive Query Execution, Spark can still change the strategy at run time once it sees real sizes ([Topic 09](09-performance-and-tuning.md)).

---

## 5. Common mistakes

| Mistake | Effect | Fix |
|---|---|---|
| Duplicate key on the right side | Row multiplication, inflated sums | Check uniqueness, aggregate first |
| Joining on columns with different types | No matches or implicit casts | Cast to the same type first |
| NULL keys | NULL never equals NULL, so rows silently vanish from an inner join | Handle NULLs, or use `eqNullSafe` |
| Filter on the right table after a `left` join | Turns it into an inner join | Filter before joining, or put the condition in the join |
| Ambiguous column after join | Error on reference | Join on names, or alias the DataFrames |
| Huge table joined with a huge table on a skewed key | One slow task | See Topic 09 |

---

## 6. Limitations and engineering considerations

| Issue | Detail |
|---|---|
| **Shuffle cost** | Joins and aggregations on large data are the most expensive steps |
| **`countDistinct`** | Exact but heavy. Use `approx_count_distinct` when an estimate is enough |
| **Broadcast memory** | A broadcast table must fit in driver and executor memory |
| **Skew** | One key with many rows makes one task slow |
| **Statistics** | Join choice depends on size estimates, which are missing for in-memory DataFrames |

## 7. Real-world applications

- **Enrichment:** attach customer or product attributes to events.
- **Reconciliation:** anti joins between source and target.
- **Reporting:** revenue by region, category or channel.
- **Deduplication keys:** semi joins against a list of known IDs.

---

## Key takeaways

1. `groupBy(...).agg(...)` is `GROUP BY`. Always alias the result.
2. Join types match SQL. Use `left_semi` and `left_anti` for existence checks.
3. Join on a column name when it is the same on both sides, to avoid duplicate columns.
4. Check key uniqueness before joining to avoid row multiplication.
5. Spark chooses a **broadcast hash join** for small tables and **sort-merge join** for large ones.
6. The plan shows the strategy. Without statistics Spark may pick a sort-merge join for a tiny table, and a `broadcast()` hint fixes that.
7. Joins and aggregations shuffle data, and shuffles are what you tune.

## Interview questions

<details><summary><b>1.</b> Difference between <code>left_semi</code> and <code>inner</code> join?</summary>

A semi join returns only left columns, only for rows with a match, and never duplicates left rows. An inner join returns columns from both sides and repeats left rows for each match.
</details>

<details><summary><b>2.</b> What is a broadcast join?</summary>

A small table is copied to every executor so each partition of the large table joins locally, with no shuffle of the large table. Spark does it automatically below `spark.sql.autoBroadcastJoinThreshold`, or when hinted with `broadcast()`.
</details>

<details><summary><b>3.</b> When does Spark use a sort-merge join?</summary>

When both sides are too large to broadcast. Both are shuffled by the join key, sorted and merged.
</details>

<details><summary><b>4.</b> How do you find rows in A with no match in B?</summary>

`A.join(B, key, "left_anti")`.
</details>

<details><summary><b>5.</b> Your revenue doubled after adding a join. Why?</summary>

The right side had duplicate keys, so left rows were repeated (fan-out). Aggregate the right side to one row per key before joining, or check uniqueness first.
</details>

<details><summary><b>6.</b> <code>countDistinct</code> versus <code>approx_count_distinct</code>?</summary>

The first is exact and needs a full shuffle of distinct values. The second uses HyperLogLog, uses little memory and is much faster, with a small error.
</details>

<details><summary><b>7.</b> Why do NULL keys disappear in a join?</summary>

NULL is not equal to anything, including NULL, so those rows never match. Use `eqNullSafe` if NULLs should match.
</details>

## Official documentation

- [Join hints](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-hints.html) · [Join strategies in performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [DataFrame.join](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.join.html)
- [Aggregate functions](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html#aggregate-functions)

---

| Previous | Contents | Next |
|:---|:---:|:---|
| [← Transformations and Column Expressions](04-transformations-and-column-expressions.md) | [Module home](README.md#topics-covered) | [Spark SQL and Window Functions →](06-spark-sql-and-window-functions.md) |
