# Examples

Each topic has one Python file containing every runnable example from the document, in order. The output shown in the documents was captured by running this code.

| File | Topic | What it shows |
|---|---|---|
| `xyz_data.py` | all | Builds the deterministic XYZ SQLite data used in Module 02 |
| `xyz_spark.py` | all | Shared setup: a local Spark session and the XYZ tables as DataFrames and temp views |
| `01_why_spark_and_distributed_processing.py` | [01](../01-why-spark-and-distributed-processing.md) | First session, table counts, DataFrame versus SQL |
| `02_spark_architecture_and_execution_model.py` | [02](../02-spark-architecture-and-execution-model.md) | Partitions, lazy evaluation, plans, stages |
| `03_dataframes_reading_and_writing_data.py` | [03](../03-dataframes-reading-and-writing-data.md) | Schemas, read modes, JSON, Parquet, partitioning, save modes |
| `04_transformations_and_column_expressions.py` | [04](../04-transformations-and-column-expressions.md) | Column expressions, `when`, NULL, dates, UDF versus built-in |
| `05_aggregations_and_joins.py` | [05](../05-aggregations-and-joins.md) | `groupBy`, join types, broadcast hint, join plans |
| `06_spark_sql_and_window_functions.py` | [06](../06-spark-sql-and-window-functions.md) | Temp views, CTEs, windows, parameterised SQL |
| `07_cleaning_and_quality_at_scale.py` | [07](../07-cleaning-and-quality-at-scale.md) | Clean and reject pipeline, quality checks, corrupt records |
| `08_medallion_pipeline_with_delta_lake.py` | [08](../08-medallion-pipeline-with-delta-lake.md) | Bronze, silver, gold on Parquet, idempotent reruns |
| `09_performance_and_tuning.py` | [09](../09-performance-and-tuning.md) | Partitions, AQE, skew, pushdown, caching, small files |
| `10_module_review_and_interview_prep.py` | [10](../10-module-review-and-interview-prep.md) | The end-to-end capstone pipeline |

## Quick start

```bash
pip install pyspark
cd examples
python 05_aggregations_and_joins.py
python 10_module_review_and_interview_prep.py
```

## Notes

- Spark writes console messages about logging and warnings. The scripts reduce them, but some JVM startup lines may still appear.
- Scripts that write files use temporary folders, so nothing is left behind.
- Each script is self-contained and starts its own Spark session.
- Delta Lake code in Topic 08 is shown in the document but is **not** in the script, because it needs the Delta jars.
