<div align="center">

![Module 04: PySpark and Spark SQL](assets/diagrams/svg/00-module-banner.svg)

![Level](https://img.shields.io/badge/level-intermediate-2272B4)
![Topics](https://img.shields.io/badge/topics-10-FF5F46)
![Diagrams](https://img.shields.io/badge/diagrams-18-1B8A5A)
![Spark](https://img.shields.io/badge/apache%20spark-4.x-E8A317)
![Study time](https://img.shields.io/badge/study%20time-11--14%20hours-6C4FBF)

</div>

# PySpark and Spark SQL

**Module 04 of the Data Engineering learning path.**

[Module 02](../02_SQL_for_Data_Engineers/README.md) taught SQL on one database. [Module 03](../03_Python_for_Data_Engineers/README.md) taught the Python that runs around it. This module joins them on a **distributed engine**: Apache Spark, used from Python (PySpark) and from SQL, on data too large for one machine.

The running story is the same. Asha at XYZ Company queried 916 orders in SQLite. The company now expects hundreds of millions, and the nightly job no longer fits its window. Each topic opens with a problem Asha faces and teaches exactly the Spark needed to solve it. To keep the results comparable, the **same XYZ data** is used, so the regional revenue figures match Module 02 to the decimal.

![Where Spark sits](assets/diagrams/svg/01-spark-stack.svg)

---

## Introduction

Every topic follows the structure used in Modules 01 to 03:

1. **The business problem:** a realistic scenario that motivates the idea
2. **The concept:** what it is and why it works that way
3. **How it works:** architecture, internal behaviour, diagrams
4. **Examples:** PySpark and Spark SQL you can run, with the real output beneath it
5. **Limitations and engineering considerations**
6. **Real-world applications, key takeaways and interview questions**

## Who is this for?

| Audience | What you get |
|---|---|
| **Analysts and SQL developers** | The same queries, now running on a cluster engine, with the model behind them |
| **Python developers** | The DataFrame API, and how it differs from pandas |
| **Interview candidates** | Questions with answers in every topic, plus rapid-fire and scenario practice in Topic 10 |
| **Trainers** | A topic-by-topic sequence with examples ready to run in class on a laptop |

**Prerequisites:** SQL ([Module 02](../02_SQL_for_Data_Engineers/README.md)) and basic Python ([Module 03](../03_Python_for_Data_Engineers/README.md), through Topic 13 is enough). Module 01 gives the context for distributed systems and the medallion architecture.

## Learning objectives

After completing this module you will be able to:

- **Explain** why distributed processing exists, and how Spark's driver, executors and partitions work
- **Predict** what runs when: lazy transformations, actions, shuffles, stages and tasks
- **Read and write** CSV, JSON and Parquet with explicit schemas, read modes, partitioning and safe save modes
- **Transform** data with column expressions, conditional logic, NULL rules, dates and strings, and avoid Python UDFs
- **Aggregate and join** tables, choose the right join type, and read join strategies in a plan
- **Use Spark SQL and window functions** on the same data and get the same plan as the DataFrame API
- **Clean** raw data into clean and rejected sets with checks that can stop a pipeline
- **Build** an idempotent bronze, silver and gold pipeline, and say what Delta Lake adds
- **Diagnose** skew, small files and shuffles, and tune with evidence

---

## Topics covered

| # | Topic | Key concepts | Time |
|---|---|---|---|
| 01 | [Why Spark and Distributed Processing](01-why-spark-and-distributed-processing.md) | Scale limits, MapReduce to Spark, the Spark stack, first session | 45 min |
| 02 | [Spark Architecture and Execution Model](02-spark-architecture-and-execution-model.md) | Driver, executors, partitions, lazy evaluation, shuffle, jobs, stages, tasks | 60 min |
| 03 | [DataFrames, Reading and Writing Data](03-dataframes-reading-and-writing-data.md) | Schemas, read modes, Parquet, `partitionBy`, save modes | 60 min |
| 04 | [Transformations and Column Expressions](04-transformations-and-column-expressions.md) | `select`, `withColumn`, `when`, NULL, dates, UDFs, `explode` | 65 min |
| 05 | [Aggregations and Joins](05-aggregations-and-joins.md) | `groupBy`, join types, broadcast and sort-merge joins | 70 min |
| 06 | [Spark SQL and Window Functions](06-spark-sql-and-window-functions.md) | Temp views, CTEs, ranking, `lag`, running totals | 65 min |
| 07 | [Cleaning and Quality at Scale](07-cleaning-and-quality-at-scale.md) | Standardise, deduplicate, clean and reject, quality gates | 65 min |
| 08 | [Medallion Pipeline with Delta Lake](08-medallion-pipeline-with-delta-lake.md) | Bronze, silver, gold, idempotency, transaction log, `MERGE` | 70 min |
| 09 | [Performance and Tuning](09-performance-and-tuning.md) | Partitions, AQE, skew, pushdown, caching, small files | 70 min |
| 10 | [Module Review and Interview Prep](10-module-review-and-interview-prep.md) | Capstone, cheat sheet, rapid-fire and scenario questions | 60 min |

**Reference:** [Glossary](resources/glossary.md) · [Further reading](resources/further-reading.md) · [Examples guide](examples/README.md)

## Learning roadmap

![Learning roadmap](assets/diagrams/svg/00-learning-roadmap.svg)

### Choose your path

| Path | Time | Do this |
|---|---|---|
| **Express** | ~5 hours | Topics 01, 02, 04, 05, 06 and the cheat sheet in 10, for learners who know SQL and Python well |
| **Standard** | ~11-14 hours | All 10 topics in order, running the examples as you go |
| **Deep dive** | ~18+ hours | Standard path, plus the exercises in Topic 10 and a Delta Lake run on your own machine (Topic 08) |

---

## Repository structure

```text
04_PySpark_and_Spark_SQL/
├── README.md                                  <- you are here
├── 01-why-spark-and-distributed-processing.md
├── 02-spark-architecture-and-execution-model.md
│   ...
├── 09-performance-and-tuning.md
├── 10-module-review-and-interview-prep.md
├── examples/                                  runnable Python, one file per topic
├── resources/                                 glossary, further reading
└── assets/diagrams/
    ├── svg/                                   18 diagrams (used in the docs)
    ├── png/                                   same diagrams for slides
    └── src/                                   Python that draws them
```

## Running the examples

You need **Python 3.9 or newer**, **Java 17 or newer**, and PySpark. Spark runs on your laptop in *local mode*, so no cluster is needed.

```bash
pip install pyspark            # the examples were run with PySpark 4.3.0
java -version                  # must report 17 or newer

cd examples
python 02_spark_architecture_and_execution_model.py
python 10_module_review_and_interview_prep.py        # the capstone pipeline
```

The first run of a script starts a Spark session, which takes a few seconds. Topic 08 also describes Delta Lake. Those blocks are marked **not run here** because Delta's jars must be downloaded at run time. To try them: `pip install delta-spark` and follow the setup in Topic 08.

> [!NOTE]
> The examples use a fixed local session defined in [`examples/xyz_spark.py`](examples/xyz_spark.py) (two cores, four shuffle partitions, UTC time zone) and the same deterministic XYZ data as Module 02, built by [`examples/xyz_data.py`](examples/xyz_data.py). Query plans contain generated ids such as `#14` and `plan_id=1380`. They change between runs, so compare the **shape** of a plan, not the numbers.

## Conventions used in these documents

| Element | Meaning |
|---|---|
| **Business problem** section | Every topic opens with a realistic scenario |
| Python block followed by a `text` block | The code was **executed**, and the output shown is real |
| Blocks without output | Syntax shown for reference, or an error shown on purpose |
| Blocks labelled **not run here** | Could not be executed in the build environment. Treat as unverified until you run them |
| Collapsible **Interview questions** | Try answering before expanding |
| Diagram colours | Blue = data and storage, orange = Spark engine and logic, green = results, red = problems |

> [!NOTE]
> Blocks within one document share a namespace, like cells in a notebook, so a later block can use names defined in an earlier one. The extracted example files keep the same order.

## Using the diagrams in your own material

All diagrams are in [`assets/diagrams/png`](assets/diagrams/png) (slides) and [`assets/diagrams/svg`](assets/diagrams/svg) (sharp at any size). To edit one, change the Python in [`assets/diagrams/src`](assets/diagrams/src) and run `python build.py` (needs `pip install cairosvg`).

---

## Navigation

[Start with Topic 01: Why Spark and Distributed Processing →](01-why-spark-and-distributed-processing.md)
