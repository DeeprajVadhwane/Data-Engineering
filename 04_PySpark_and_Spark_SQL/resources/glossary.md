# Glossary

Terms used in Module 04, in alphabetical order, with the topic where each is explained.

| Term | Meaning | Topic |
|---|---|---|
| **Action** | An operation that triggers execution, such as `count`, `show`, `collect` or `write` | [02](../02-spark-architecture-and-execution-model.md) |
| **Adaptive Query Execution (AQE)** | Run-time optimisation that coalesces partitions, switches join strategies and splits skewed partitions | [09](../09-performance-and-tuning.md) |
| **ANSI mode** | Setting under which invalid casts and overflows raise errors instead of returning NULL. On by default in Spark 4 | [04](../04-transformations-and-column-expressions.md), [07](../07-cleaning-and-quality-at-scale.md) |
| **Bronze, silver, gold** | Medallion layers: raw, cleaned, and business-ready data | [08](../08-medallion-pipeline-with-delta-lake.md) |
| **Broadcast join** | A join that copies a small table to every executor so the large table is not shuffled | [05](../05-aggregations-and-joins.md) |
| **Cache** | Keeping a computed DataFrame in memory (or disk) for reuse across actions | [09](../09-performance-and-tuning.md) |
| **Catalyst** | Spark's query optimiser, shared by SQL and the DataFrame API | [02](../02-spark-architecture-and-execution-model.md), [06](../06-spark-sql-and-window-functions.md) |
| **Cluster manager** | The system that allocates machines to Spark: local, standalone, YARN or Kubernetes | [02](../02-spark-architecture-and-execution-model.md) |
| **Column expression** | A computation on columns, such as `F.col("a") * 2`, evaluated by Spark | [04](../04-transformations-and-column-expressions.md) |
| **DataFrame** | A distributed table with named, typed columns | [03](../03-dataframes-reading-and-writing-data.md) |
| **Data skew** | Uneven distribution of rows across keys that makes one task much slower | [09](../09-performance-and-tuning.md) |
| **Delta Lake** | Open table format adding a transaction log to Parquet files | [08](../08-medallion-pipeline-with-delta-lake.md) |
| **Driver** | The process that runs your program, plans the work and collects results | [02](../02-spark-architecture-and-execution-model.md) |
| **Exchange** | The plan node for a shuffle | [02](../02-spark-architecture-and-execution-model.md) |
| **Executor** | A process on a worker that runs tasks and holds cached data | [02](../02-spark-architecture-and-execution-model.md) |
| **Idempotent** | Safe to rerun: the second run gives the same result as the first | [08](../08-medallion-pipeline-with-delta-lake.md) |
| **Job** | The work started by one action | [02](../02-spark-architecture-and-execution-model.md) |
| **Lazy evaluation** | Transformations build a plan, and nothing runs until an action | [02](../02-spark-architecture-and-execution-model.md) |
| **Lineage** | The recorded chain of transformations used to recompute lost partitions | [02](../02-spark-architecture-and-execution-model.md) |
| **MERGE** | Atomic upsert of changes into a table (Delta) | [08](../08-medallion-pipeline-with-delta-lake.md) |
| **Narrow transformation** | One where each output partition depends on one input partition | [02](../02-spark-architecture-and-execution-model.md) |
| **Parquet** | Columnar, compressed, typed file format | [03](../03-dataframes-reading-and-writing-data.md) |
| **Partition** | A slice of a DataFrame processed by one task. Also a folder per value when written with `partitionBy` | [02](../02-spark-architecture-and-execution-model.md), [03](../03-dataframes-reading-and-writing-data.md) |
| **Partition pruning** | Skipping folders that cannot match a filter on the partition column | [03](../03-dataframes-reading-and-writing-data.md) |
| **Predicate pushdown** | Passing filters to the data source so it skips non-matching data | [09](../09-performance-and-tuning.md) |
| **Quarantine (reject) table** | Where invalid rows are written with the reasons for rejection | [07](../07-cleaning-and-quality-at-scale.md) |
| **Salting** | Adding a random suffix to a hot key to spread its rows over partitions | [09](../09-performance-and-tuning.md) |
| **Schema** | Column names and types of a DataFrame | [03](../03-dataframes-reading-and-writing-data.md) |
| **Shuffle** | Redistribution of data between partitions across machines | [02](../02-spark-architecture-and-execution-model.md) |
| **Sort-merge join** | A join that shuffles and sorts both sides by key, used for two large tables | [05](../05-aggregations-and-joins.md) |
| **SparkSession** | The entry point to Spark functionality | [01](../01-why-spark-and-distributed-processing.md) |
| **Stage** | A group of tasks that can run without a shuffle | [02](../02-spark-architecture-and-execution-model.md) |
| **Task** | The smallest unit of work: one stage on one partition | [02](../02-spark-architecture-and-execution-model.md) |
| **Temporary view** | A session-scoped name that lets SQL query a DataFrame | [06](../06-spark-sql-and-window-functions.md) |
| **Time travel** | Reading a table as of an earlier version (Delta) | [08](../08-medallion-pipeline-with-delta-lake.md) |
| **Transformation** | A lazy operation that returns a new DataFrame | [02](../02-spark-architecture-and-execution-model.md) |
| **UDF** | User-defined function. A Python UDF runs outside the engine and hides logic from the optimiser | [04](../04-transformations-and-column-expressions.md) |
| **Window function** | A calculation over related rows without collapsing them | [06](../06-spark-sql-and-window-functions.md) |
