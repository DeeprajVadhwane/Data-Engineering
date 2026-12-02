"""Shared setup for Module 04: a local SparkSession and the XYZ tables as Spark DataFrames.

The data is the same deterministic XYZ database used in Module 02 (built in memory with
SQLite by xyz_data.py), copied into Spark so SQL and PySpark results can be compared.
"""
import os
import sqlite3
import warnings

os.environ.setdefault("PYSPARK_PYTHON", "python3")
warnings.filterwarnings("ignore")

from pyspark.sql import SparkSession
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

import xyz_data

TABLES = ["customers", "products", "orders", "order_items", "returns", "raw_orders_stage"]
_SPARK_TYPE = {"INTEGER": LongType(), "REAL": DoubleType(), "TEXT": StringType()}


def get_spark(app_name="xyz", shuffle_partitions=4):
    """A small local Spark: 2 worker threads, no web UI, few shuffle partitions for tiny data."""
    spark = (
        SparkSession.builder.master("local[2]")
        .appName(app_name)
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def load_tables(spark, register_views=True):
    """Copy every XYZ table into a Spark DataFrame. Returns {name: DataFrame}."""
    db = xyz_data.build()
    xyz_data.load_staging(db)
    frames = {}
    for name in TABLES:
        info = db.execute(f"PRAGMA table_info({name})").fetchall()  # cid, name, type, ...
        schema = StructType([StructField(c[1], _SPARK_TYPE[c[2].upper()], True) for c in info])
        rows = db.execute(f"SELECT * FROM {name}").fetchall()
        frames[name] = spark.createDataFrame(rows, schema)
        if register_views:
            frames[name].createOrReplaceTempView(name)
    return frames
