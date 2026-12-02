"""Module 04 diagrams (SVG). Palette: blue storage and data, orange Spark engine and logic, green results, red problems."""
from lib import S, P

NAVY, INK, GREY = P["navy"], P["ink"], P["grey"]


def box(s, x, y, w, h, lines, fill, stroke, size=17, fg=None, bold_first=True):
    s.rect(x, y, w, h, fill, stroke, 2, 12)
    n = len(lines)
    top = y + h / 2 - (n - 1) * size * 0.68 + size * 0.33
    for i, l in enumerate(lines):
        s.text(x + w / 2, top + i * size * 1.35, l, size, fg or INK, "bold" if (i == 0 and bold_first) else "normal", "middle")


def flow(s, y, items, x0=40, w=190, h=100, gap=40, size=17):
    for i, (t, sub, f, c) in enumerate(items):
        x = x0 + i * (w + gap)
        box(s, x, y, w, h, [t] + sub, f, c, size)
        if i < len(items) - 1:
            s.arrow(x + w + 2, y + h / 2, x + w + gap - 2, y + h / 2, NAVY, 3)


def parts(s, x, y, n, w=44, h=34, fill=None, gap=8, labels=True):
    """Row of small partition blocks."""
    fill = fill or P["lblue"]
    for i in range(n):
        s.rect(x + i * (w + gap), y, w, h, fill, P["blue"], 2, 6)
        if labels:
            s.text(x + i * (w + gap) + w / 2, y + h * 0.66, f"P{i}", 14, NAVY, "bold", "middle")


def d00_banner(path):
    s = S(1200, 320)
    s.text(60, 120, "PySpark and Spark SQL", 54, NAVY, "bold")
    s.add(f'<rect x="60" y="140" width="110" height="7" rx="3.5" fill="{P["orange"]}"/>')
    s.text(60, 192, "From one machine to a tuned lakehouse pipeline", 24, GREY)
    s.text(60, 240, "Module 04  |  10 topics  |  Apache Spark 4", 20, P["blue"], "bold")
    for i in range(4):
        s.server(760 + (i % 2) * 150, 60 + (i // 2) * 95, 120, 70)
    s.chip(760, 262, 100, 30, "SQL", P["blue"], size=14)
    s.chip(870, 262, 130, 30, "DataFrame", P["orange"], size=14)
    s.chip(1010, 262, 100, 30, "Delta", P["green"], size=14)
    s.save(path)


def d00_roadmap(path):
    s = S(1200, 520, "Learning roadmap", "10 topics in four stages. Each builds on the one before")
    stages = [
        ("1  Foundations", P["lblue"], P["blue"], ["01 Why Spark", "02 Architecture", "03 Reading and writing"]),
        ("2  Transform", P["lorange"], P["orange"], ["04 Column expressions", "05 Aggregations and joins", "06 Spark SQL and windows"]),
        ("3  Build", P["lgreen"], P["green"], ["07 Cleaning and quality", "08 Medallion and Delta"]),
        ("4  Tune and review", P["lgold"], P["gold"], ["09 Performance and tuning", "10 Review and prep"]),
    ]
    x = 40
    for t, f, c, items in stages:
        s.rect(x, 140, 260, 330, f, c, 2.5, 16)
        s.text(x + 130, 180, t, 20, NAVY, "bold", "middle")
        for i, it in enumerate(items):
            s.rect(x + 16, 205 + i * 84, 228, 68, "#FFFFFF", c, 2, 10)
            s.text(x + 130, 245 + i * 84, it, 16, INK, "bold", "middle")
        x += 290
    for i in range(3):
        s.arrow(40 + i * 290 + 262, 305, 40 + (i + 1) * 290 - 2, 305, NAVY, 3)
    s.save(path)


def d01_single_vs_cluster(path):
    s = S(1200, 520, "One machine versus a cluster", "The same 1 TB of orders, processed two ways")
    s.rect(40, 130, 500, 340, "#FFFFFF", P["red"], 2.5, 16)
    s.text(290, 168, "One machine", 22, P["red"], "bold", "middle")
    s.server(215, 200, 150, 100)
    s.rect(100, 330, 380, 28, P["lblue"], P["blue"], 2, 6)
    s.text(290, 350, "1 TB of data, read by one process", 15, INK, "normal", "middle")
    s.lines(290, 392, ["Limits: memory, disk, one CPU set", "Time grows with data. A crash loses the job"], 16, GREY, "normal", "middle")
    s.rect(660, 130, 500, 340, "#FFFFFF", P["green"], 2.5, 16)
    s.text(910, 168, "A Spark cluster", 22, P["green"], "bold", "middle")
    s.rect(780, 190, 260, 50, P["lorange"], P["orange"], 2, 10)
    s.text(910, 221, "Driver: plans the work", 16, NAVY, "bold", "middle")
    for i in range(4):
        x = 690 + i * 114
        s.arrow(910, 242, x + 48, 288, P["orange"], 2)
        s.server(x, 290, 96, 56)
        s.rect(x + 8, 358, 80, 26, P["lblue"], P["blue"], 2, 6)
        s.text(x + 48, 376, "250 GB", 14, INK, "normal", "middle")
    s.lines(910, 414, ["Data and work are split into partitions", "Add machines to go faster. Failed tasks rerun"], 16, GREY, "normal", "middle")
    s.arrow(545, 300, 655, 300, NAVY, 4)
    s.text(600, 285, "scale out", 15, NAVY, "bold", "middle")
    s.save(path)


def d01_spark_stack(path):
    s = S(1200, 560, "The Spark stack", "One engine, several libraries, many places to run")
    s.rect(40, 130, 1120, 90, P["lorange"], P["orange"], 2, 12)
    s.text(60, 158, "Libraries", 16, P["orange"], "bold")
    for i, t in enumerate(["Spark SQL and DataFrames", "Structured Streaming", "MLlib", "GraphX"]):
        box(s, 70 + i * 270, 165, 250, 46, [t], "#FFFFFF", P["orange"], 17)
    s.rect(40, 240, 1120, 80, P["lblue"], P["blue"], 2, 12)
    s.text(60, 268, "Spark Core", 16, P["blue"], "bold")
    for i, t in enumerate(["Task scheduler", "Memory management", "Shuffle", "Fault recovery"]):
        box(s, 70 + i * 270, 276, 250, 36, [t], "#FFFFFF", P["blue"], 16, bold_first=False)
    s.rect(40, 340, 1120, 80, P["lgrey"], P["grey"], 2, 12)
    s.text(60, 368, "Cluster managers", 16, GREY, "bold")
    for i, t in enumerate(["Local mode", "Standalone", "YARN", "Kubernetes"]):
        box(s, 70 + i * 270, 376, 250, 36, [t], "#FFFFFF", P["grey"], 16, bold_first=False)
    s.rect(40, 440, 1120, 80, P["lgreen"], P["green"], 2, 12)
    s.text(60, 468, "Storage", 16, P["green"], "bold")
    for i, t in enumerate(["Cloud object storage", "HDFS", "Delta, Iceberg, Hudi", "Databases and files"]):
        box(s, 70 + i * 270, 476, 250, 36, [t], "#FFFFFF", P["green"], 16, bold_first=False)
    s.save(path)


def d02_architecture(path):
    s = S(1200, 560, "Spark architecture", "One driver plans. Executors on worker machines run the tasks")
    s.rect(40, 130, 380, 380, P["lorange"], P["orange"], 2.5, 16)
    s.text(230, 164, "Driver", 22, P["orange"], "bold", "middle")
    box(s, 70, 185, 320, 64, ["SparkSession", "your code, the plan"], "#FFFFFF", P["orange"], 16)
    box(s, 70, 265, 320, 64, ["Catalyst optimiser", "logical plan to physical plan"], "#FFFFFF", P["orange"], 16)
    box(s, 70, 345, 320, 64, ["DAG and task scheduler", "jobs, stages, tasks"], "#FFFFFF", P["orange"], 16)
    s.text(230, 450, "collect() sends results here", 15, P["red"], "normal", "middle", True)
    s.rect(500, 130, 220, 110, P["lgrey"], GREY, 2, 14)
    s.text(610, 168, "Cluster manager", 18, NAVY, "bold", "middle")
    s.text(610, 196, "local, YARN,", 15, GREY, "normal", "middle")
    s.text(610, 216, "Kubernetes", 15, GREY, "normal", "middle")
    s.arrow(422, 200, 498, 190, NAVY, 3)
    for k, y in enumerate([280, 400]):
        pass
    for k in range(2):
        x = 800 + 0
        y = 130 + k * 200
        s.rect(x, y, 360, 180, P["lblue"], P["blue"], 2.5, 16)
        s.text(x + 180, y + 32, f"Executor {k + 1}", 20, P["blue"], "bold", "middle")
        s.server(x + 20, y + 50, 90, 60)
        for j in range(3):
            s.rect(x + 130, y + 48 + j * 36, 100, 28, "#FFFFFF", P["blue"], 2, 6)
            s.text(x + 180, y + 67 + j * 36, f"task on P{k * 3 + j}", 14, INK, "normal", "middle")
        s.rect(x + 245, y + 48, 100, 100, P["lgold"], P["gold"], 2, 8)
        s.text(x + 295, y + 92, "Cache", 15, NAVY, "bold", "middle")
        s.text(x + 295, y + 112, "memory", 14, GREY, "normal", "middle")
        s.arrow(722, 190 + k * 20, 798, y + 90, P["blue"], 3)
        s.arrow(422, 300 + k * 60, 798, y + 120, P["orange"], 2.5, "6 5")
    s.text(610, 520, "dashed orange: tasks sent to executors", 15, GREY, "normal", "middle", True)
    s.save(path)


def d02_job_stage_task(path):
    s = S(1200, 550, "Job, stage, task", "One action starts one job. Shuffles cut the job into stages")
    s.chip(40, 128, 260, 36, "Action: df.groupBy(...).count()", P["orange"], size=15)
    s.arrow(300, 146, 360, 146, NAVY, 3)
    s.rect(360, 120, 800, 370, "#FFFFFF", NAVY, 2.5, 16)
    s.text(380, 150, "Job", 18, NAVY, "bold")
    s.rect(390, 175, 330, 290, P["lblue"], P["blue"], 2, 14)
    s.text(555, 205, "Stage 1", 19, P["blue"], "bold", "middle")
    s.text(555, 228, "scan, filter, partial count", 15, GREY, "normal", "middle")
    for i in range(3):
        box(s, 420, 245 + i * 62, 270, 50, [f"Task {i}  on partition {i}"], "#FFFFFF", P["blue"], 15, bold_first=False)
    s.rect(830, 175, 300, 290, P["lgreen"], P["green"], 2, 14)
    s.text(980, 205, "Stage 2", 19, P["green"], "bold", "middle")
    s.text(980, 228, "final count per key", 15, GREY, "normal", "middle")
    for i in range(2):
        box(s, 860, 245 + i * 62, 240, 50, [f"Task {i}  on partition {i}"], "#FFFFFF", P["green"], 15, bold_first=False)
    s.rect(738, 270, 74, 120, P["lorange"], P["orange"], 2, 10)
    s.text(775, 322, "Shuffle", 15, P["orange"], "bold", "middle")
    s.text(775, 342, "Exchange", 14, GREY, "normal", "middle")
    s.arrow(722, 330, 736, 330, NAVY, 3)
    s.arrow(814, 330, 828, 330, NAVY, 3)
    s.text(600, 526, "A task is the smallest unit: one partition, one stage, one core", 16, GREY, "normal", "middle", True)
    s.save(path)


def d02_lazy(path):
    s = S(1200, 460, "Lazy evaluation", "Transformations build a plan. Only an action runs it")
    items = [("read", P["lblue"], P["blue"]), ("filter", P["lorange"], P["orange"]), ("select", P["lorange"], P["orange"]),
             ("groupBy", P["lorange"], P["orange"])]
    for i, (t, f, c) in enumerate(items):
        x = 40 + i * 200
        box(s, x, 160, 150, 70, [t], f, c, 18)
        if i < 3:
            s.arrow(x + 152, 195, x + 198, 195, NAVY, 3)
    s.text(40, 135, "Transformations: nothing runs, the plan grows", 17, P["orange"], "bold")
    s.arrow(790, 195, 850, 195, P["red"], 4)
    box(s, 860, 150, 300, 90, ["Action: count(), show(), write()", "Spark optimises the whole plan", "then runs it"], P["lgreen"], P["green"], 16)
    s.rect(40, 290, 1120, 130, "#FFFFFF", P["grey"], 2, 14)
    s.text(60, 322, "Why wait?", 18, NAVY, "bold")
    s.lines(60, 352, ["Spark sees the whole plan before it starts, so it can reorder steps, read only needed columns and skip data.",
                      "A filter written after a join can run before it. Nothing is computed for steps nobody asks for."], 16, INK)
    s.save(path)


def d02_narrow_wide(path):
    s = S(1200, 520, "Narrow versus wide transformations", "A shuffle moves data between machines. It is the expensive step")
    s.rect(40, 130, 520, 360, "#FFFFFF", P["green"], 2.5, 16)
    s.text(300, 165, "Narrow: filter, select, withColumn", 19, P["green"], "bold", "middle")
    for i in range(3):
        parts(s, 90, 215 + i * 80, 1, 60, 40, P["lblue"], labels=False)
        s.text(120, 241 + i * 80, f"P{i}", 15, NAVY, "bold", "middle")
        s.arrow(152, 235 + i * 80, 388, 235 + i * 80, P["green"], 3)
        s.rect(390, 215 + i * 80, 60, 40, P["lgreen"], P["green"], 2, 6)
        s.text(420, 241 + i * 80, f"P{i}", 15, NAVY, "bold", "middle")
    s.text(300, 470, "Each output partition needs one input partition", 15, GREY, "normal", "middle")
    s.rect(640, 130, 520, 360, "#FFFFFF", P["red"], 2.5, 16)
    s.text(900, 165, "Wide: groupBy, join, distinct, orderBy", 19, P["red"], "bold", "middle")
    ys = [215, 295, 375]
    for i in range(3):
        s.rect(690, ys[i], 60, 40, P["lblue"], P["blue"], 2, 6)
        s.text(720, ys[i] + 26, f"P{i}", 15, NAVY, "bold", "middle")
        s.rect(1030, ys[i], 60, 40, P["lorange"], P["orange"], 2, 6)
        s.text(1060, ys[i] + 26, f"P{i}", 15, NAVY, "bold", "middle")
        for j in range(3):
            s.arrow(752, ys[i] + 20, 1028, ys[j] + 20, P["orange"] if i == j else P["mid"], 1.8)
    s.text(900, 470, "Each output needs rows from every input: a shuffle", 15, GREY, "normal", "middle")
    s.save(path)


def d03_df_anatomy(path):
    s = S(1200, 520, "Anatomy of a DataFrame", "A table with a schema, split into partitions across executors")
    cols = [("order_id", "long"), ("customer_id", "long"), ("order_date", "date"), ("status", "string"), ("shipping_fee", "double")]
    s.text(40, 140, "Schema", 18, NAVY, "bold")
    for i, (n, t) in enumerate(cols):
        x = 40 + i * 216
        s.rect(x, 155, 200, 62, P["lorange"], P["orange"], 2, 8)
        s.text(x + 100, 182, n, 17, NAVY, "bold", "middle")
        s.text(x + 100, 204, t, 15, GREY, "normal", "middle")
    rows = [("1", "17", "2025-07-02", "completed", "15.0"), ("2", "8", "2025-07-02", "cancelled", "0.0"),
            ("3", "17", "2025-07-03", "completed", "20.0"), ("4", "31", "2025-07-05", "pending", "12.5")]
    for p, (y, fill, label) in enumerate([(250, P["lblue"], "Partition 0 on executor 1"), (370, P["lgreen"], "Partition 1 on executor 2")]):
        s.rect(40, y, 1080, 100, fill, P["blue"] if p == 0 else P["green"], 2, 12)
        s.text(56, y + 24, label, 16, NAVY, "bold")
        for r in range(2):
            vals = rows[p * 2 + r]
            for i, v in enumerate(vals):
                s.text(40 + i * 216 + 100, y + 52 + r * 28, v, 16, INK, "normal", "middle")
    s.text(40, 500, "Immutable: every transformation returns a new DataFrame. printSchema() shows the schema, rdd.getNumPartitions() the split", 15, GREY)
    s.save(path)


def d03_file_formats(path):
    s = S(1200, 540, "Row files versus columnar files", "Reading two columns from a wide table")
    s.rect(40, 130, 540, 360, "#FFFFFF", P["red"], 2.5, 16)
    s.text(310, 165, "CSV: stored row by row", 20, P["red"], "bold", "middle")
    for r in range(4):
        for c in range(4):
            s.rect(90 + c * 110, 200 + r * 50, 100, 40, P["lred"] if False else "#FDE8E4", P["red"], 1.5, 4)
            s.text(140 + c * 110, 226 + r * 50, f"c{c + 1}", 15, NAVY, "normal", "middle")
    s.text(310, 430, "Every row is read in full, then parsed", 16, INK, "normal", "middle")
    s.text(310, 458, "No types, no statistics, weak compression", 15, GREY, "normal", "middle")
    s.rect(620, 130, 540, 360, "#FFFFFF", P["green"], 2.5, 16)
    s.text(890, 165, "Parquet: stored column by column", 20, P["green"], "bold", "middle")
    for c in range(4):
        keep = c in (0, 2)
        for r in range(4):
            s.rect(670 + c * 110, 200 + r * 50, 100, 40, P["lgreen"] if keep else "#EEF1F3", P["green"] if keep else P["mid"], 1.5, 4)
        s.text(720 + c * 110, 190, f"c{c + 1}", 15, NAVY, "bold", "middle")
        if keep:
            s.tick(720 + c * 110, 420, 12)
        else:
            s.text(720 + c * 110, 426, "skipped", 14, GREY, "normal", "middle")
    s.text(890, 458, "Only c1 and c3 are read. Types, statistics and compression built in", 15, INK, "normal", "middle")
    s.save(path)


def d03_partitioned(path):
    s = S(1200, 520, "Partitioned layout on disk", "partitionBy writes one folder per value, so filters can skip folders")
    s.rect(40, 130, 520, 350, P["lgrey"], GREY, 2, 14)
    lines = ["orders/", "  dt=2025-12-29/", "      part-0000.parquet", "  dt=2025-12-30/", "      part-0000.parquet",
             "  dt=2025-12-31/", "      part-0000.parquet", "  _SUCCESS"]
    for i, l in enumerate(lines):
        s.text(70, 175 + i * 36, l.replace("  ", "  "), 18, NAVY if l.endswith("/") else INK, "bold" if l.endswith("/") else "normal")
    s.card(620, 130, 540, 150, "Query", P["lorange"], P["orange"], size=18)
    s.text(890, 215, "WHERE dt = '2025-12-31'", 20, NAVY, "bold", "middle")
    s.text(890, 245, "PartitionFilters: [dt = 2025-12-31]", 15, GREY, "normal", "middle")
    s.card(620, 310, 540, 170, "Result", P["lgreen"], P["green"], size=18)
    s.text(890, 372, "Only the dt=2025-12-31 folder is read", 17, INK, "normal", "middle")
    s.text(890, 402, "The other folders are never opened", 17, INK, "normal", "middle")
    s.text(890, 440, "Partition by low-cardinality columns such as date", 15, P["red"], "normal", "middle", True)
    s.arrow(562, 300, 618, 200, NAVY, 3)
    s.save(path)


def d04_chain(path):
    s = S(1200, 460, "A chain of transformations", "Each step returns a new DataFrame and only extends the plan")
    steps = [("orders", "source", P["lblue"], P["blue"]), ("to_date", "withColumn", P["lorange"], P["orange"]),
             ("filter", "where(...)", P["lorange"], P["orange"]), ("when", "size band", P["lorange"], P["orange"]),
             ("groupBy", "agg(...)", P["lorange"], P["orange"]), ("show()", "action", P["lgreen"], P["green"])]
    for i, (t, sub, f, c) in enumerate(steps):
        x = 40 + i * 190
        box(s, x, 170, 160, 90, [t, sub], f, c, 17)
        if i < 5:
            s.arrow(x + 162, 215, x + 188, 215, NAVY, 3)
    s.text(40, 150, "Lazy: the plan grows with each line", 16, P["orange"], "bold")
    s.text(1010, 150, "runs here", 16, P["green"], "bold", "middle")
    s.rect(40, 310, 1120, 110, "#FFFFFF", GREY, 2, 14)
    s.text(60, 342, "Remember", 17, NAVY, "bold")
    s.lines(60, 370, ["Brackets around every comparison joined by & or |. Built-in functions over Python UDFs.",
                      "NULL follows SQL rules. Check the grain after explode."], 16, INK)
    s.save(path)


def d05_shuffle_join(path):
    s = S(1200, 600, "How a join moves data", "Sort-merge join shuffles both sides. Broadcast join copies the small side")
    s.rect(40, 130, 700, 440, "#FFFFFF", P["orange"], 2.5, 16)
    s.text(390, 164, "Sort-merge join: shuffle both sides by key", 19, P["orange"], "bold", "middle")
    s.text(90, 200, "orders", 15, P["blue"], "bold")
    s.text(90, 330, "customers", 15, P["blue"], "bold")
    for i, k in enumerate(["k=1,2", "k=3,4"]):
        s.rect(90 + i * 100, 210, 90, 40, P["lblue"], P["blue"], 2, 6)
        s.text(135 + i * 100, 236, k, 14, NAVY, "bold", "middle")
        s.rect(90 + i * 100, 340, 90, 40, P["lgold"], P["gold"], 2, 6)
        s.text(135 + i * 100, 366, k, 14, NAVY, "bold", "middle")
    s.rect(330, 250, 120, 80, P["lorange"], P["orange"], 2, 10)
    s.text(390, 285, "Exchange", 16, NAVY, "bold", "middle")
    s.text(390, 308, "hash(key)", 14, GREY, "normal", "middle")
    s.arrow(290, 240, 328, 275, P["orange"], 2.5)
    s.arrow(290, 360, 328, 305, P["orange"], 2.5)
    for i, k in enumerate(["key group A", "key group B"]):
        box(s, 500, 205 + i * 140, 200, 100, [k, "orders + customers", "sorted, merged"], P["lgreen"], P["green"], 15)
        s.arrow(452, 280, 498, 255 + i * 140, P["orange"], 2.5)
    s.text(390, 520, "Same key always lands on the same partition", 16, INK, "normal", "middle")
    s.text(390, 546, "Cost: network, disk, and sorting for both sides", 15, P["red"], "normal", "middle")
    s.rect(780, 130, 380, 440, "#FFFFFF", P["green"], 2.5, 16)
    s.text(970, 164, "Broadcast join", 19, P["green"], "bold", "middle")
    box(s, 830, 195, 280, 54, ["customers (small)", "copied to every executor"], P["lgold"], P["gold"], 15)
    for i in range(2):
        s.arrow(970, 251, 900 + i * 140, 305, P["gold"], 2.5)
        box(s, 830 + i * 140, 310, 130, 90, [f"Executor {i + 1}", "orders part", "local join"], P["lgreen"], P["green"], 14)
    s.text(970, 450, "No shuffle of the big table", 16, INK, "normal", "middle")
    s.text(970, 476, "Use broadcast(small_df) when stats are missing", 14, GREY, "normal", "middle")
    s.save(path)


def d06_sql_df(path):
    s = S(1200, 500, "SQL and DataFrame: one engine", "Both front doors compile to the same optimised plan")
    box(s, 40, 150, 330, 110, ["Spark SQL", "spark.sql(\"SELECT ... GROUP BY\")"], P["lblue"], P["blue"], 16)
    box(s, 40, 290, 330, 110, ["DataFrame API", "df.groupBy(...).agg(...)"], P["lblue"], P["blue"], 16)
    s.arrow(372, 205, 450, 260, NAVY, 3)
    s.arrow(372, 345, 450, 290, NAVY, 3)
    box(s, 450, 215, 220, 100, ["Catalyst", "parse, analyse,", "optimise"], P["lorange"], P["orange"], 16)
    s.arrow(672, 265, 740, 265, NAVY, 3)
    box(s, 740, 215, 190, 100, ["One physical plan", "same for both"], P["lgold"], P["gold"], 16)
    s.arrow(932, 265, 990, 265, NAVY, 3)
    box(s, 990, 215, 170, 100, ["Executors", "run the tasks"], P["lgreen"], P["green"], 16)
    s.text(600, 450, "Choose by readability: SQL for reports and analysts, DataFrames for programmatic steps", 17, GREY, "normal", "middle")
    s.save(path)


def d07_clean_reject(path):
    s = S(1200, 560, "Clean and reject", "Every row is accounted for: clean plus rejected equals input")
    flow(s, 150, [("Raw", ["10 rows, text"], P["lblue"], P["blue"]),
                  ("Standardise", ["trim, case,", "try_cast"], P["lorange"], P["orange"]),
                  ("Deduplicate", ["latest per key", "8 rows"], P["lorange"], P["orange"]),
                  ("Validate", ["rules give", "reasons"], P["lorange"], P["orange"])], x0=40, w=200, h=100, gap=50)
    s.arrow(900, 252, 1020, 308, P["green"], 3)
    s.arrow(900, 252, 700, 308, P["red"], 3)
    s.rect(880, 310, 280, 110, P["lgreen"], P["green"], 2.5, 14)
    s.text(1020, 345, "Silver (clean)", 18, P["green"], "bold", "middle")
    s.text(1020, 375, "4 rows", 17, INK, "normal", "middle")
    s.text(1020, 400, "typed, unique key", 15, GREY, "normal", "middle")
    s.rect(560, 310, 280, 110, "#FDE8E4", P["red"], 2.5, 14)
    s.text(700, 345, "Rejects (quarantine)", 18, P["red"], "bold", "middle")
    s.text(700, 375, "4 rows + reasons", 17, INK, "normal", "middle")
    s.text(700, 400, "fix at source, reprocess", 15, GREY, "normal", "middle")
    s.rect(40, 310, 480, 110, "#FFFFFF", NAVY, 2, 14)
    s.text(60, 345, "Quality gate", 18, NAVY, "bold")
    s.lines(60, 372, ["row accounting, unique key, no NULLs,", "reject rate under a limit. A failure stops the run"], 15, INK)
    s.text(600, 480, "Never drop rows silently", 20, NAVY, "bold", "middle")
    s.save(path)


def d08_medallion(path):
    s = S(1200, 580, "Medallion pipeline on Delta Lake", "Each layer is rebuilt from the one before. Delta adds transactions underneath")
    layers = [("Bronze", "as received", ["raw copy + load metadata", "never modified"], "#F3E3D3", "#B5651D"),
              ("Silver", "cleaned", ["typed, deduplicated", "one trusted row per key"], P["lgrey"], GREY),
              ("Gold", "business-ready", ["aggregated for a purpose", "reports and models"], P["lgold"], P["gold"])]
    for i, (t, sub, ls, f, c) in enumerate(layers):
        x = 40 + i * 390
        s.rect(x, 140, 340, 200, f, c, 3, 16)
        s.text(x + 170, 180, t, 26, NAVY, "bold", "middle")
        s.text(x + 170, 208, sub, 16, GREY, "normal", "middle")
        s.lines(x + 170, 250, ls, 16, INK, "normal", "middle")
        if i < 2:
            s.arrow(x + 342, 240, x + 388, 240, NAVY, 4)
    s.text(40, 130, "", 10)
    s.rect(40, 380, 1120, 150, P["lblue"], P["blue"], 2.5, 16)
    s.text(60, 412, "Delta Lake table format", 19, P["blue"], "bold")
    for i, (t, d) in enumerate([("Transaction log", "ACID commits"), ("MERGE", "upsert changes"), ("Time travel", "read old versions"),
                                ("Schema checks", "reject bad writes")]):
        box(s, 60 + i * 275, 430, 255, 74, [t, d], "#FFFFFF", P["blue"], 16)
    s.text(600, 560, "Idempotent writes: run date parameter, partition overwrite or MERGE", 16, GREY, "normal", "middle", True)
    s.save(path)


def d09_tuning(path):
    s = S(1200, 625, "Tuning map", "Find the symptom, name the cause, apply the fix")
    rows = [("One task far slower than the rest", "Data skew", "AQE skew join, isolate hot key, broadcast, salting"),
            ("Thousands of tiny tasks or files", "Too many partitions, small files", "coalesce before write, partition by low-cardinality"),
            ("Few huge tasks, spilling to disk", "Too few partitions", "repartition, raise shuffle partitions"),
            ("Same data recomputed", "Repeated actions", "cache() reused results, then unpersist()"),
            ("Both sides of a join shuffled", "No broadcast", "broadcast(small_df), check statistics"),
            ("Python rows crawling", "A UDF", "built-in functions, then pandas UDF"),
            ("Reading far more than needed", "No pruning", "select early, filter early, Parquet, partition by date")]
    s.rect(40, 125, 1120, 40, P["navy"], None, 0, 8)
    for x, t in [(60, "Symptom"), (440, "Likely cause"), (720, "Fix")]:
        s.text(x, 151, t, 17, "#FFFFFF", "bold")
    for i, (a, b, c) in enumerate(rows):
        y = 175 + i * 58
        s.rect(40, y, 1120, 50, "#FFFFFF" if i % 2 == 0 else P["lgrey"], P["mid"], 1, 6)
        s.text(60, y + 31, a, 16, INK, "bold")
        s.text(440, y + 31, b, 16, P["red"])
        s.text(720, y + 31, c, 15, P["green"])
    s.text(600, 612, "Measure first with the Spark UI and explain(). Change one thing at a time", 16, GREY, "normal", "middle", True)
    s.save(path)


def d10_path(path):
    s = S(1200, 500, "The Spark learning path", "From why to a tuned, repeatable pipeline")
    steps = ["Why Spark", "Architecture", "DataFrames", "Transform", "Aggregate, join", "SQL, windows", "Clean", "Medallion", "Tune"]
    for i, t in enumerate(steps):
        x = 40 + (i % 5) * 225
        y = 150 if i < 5 else 300
        f = [P["lblue"], P["lblue"], P["lblue"], P["lorange"], P["lorange"], P["lorange"], P["lgreen"], P["lgreen"], P["lgold"]][i]
        c = [P["blue"], P["blue"], P["blue"], P["orange"], P["orange"], P["orange"], P["green"], P["green"], P["gold"]][i]
        box(s, x, y, 195, 90, [f"{i + 1:02d}", t], f, c, 18)
        if i % 5 < 4 and i != 4:
            s.arrow(x + 197, y + 45, x + 223, y + 45, NAVY, 3)
    s.arrow(1100, 242, 1100, 270, NAVY, 3)
    s.line(1100, 270, 140, 270, NAVY, 3)
    s.arrow(140, 270, 140, 298, NAVY, 3)
    box(s, 940, 300, 195, 90, ["10", "Review"], P["lpurple"], P["purple"], 18)
    s.text(600, 450, "Capstone: raw files to gold table, quality gate, rerun gives identical results", 17, GREY, "normal", "middle")
    s.save(path)


ALL = [
    ("00-module-banner", d00_banner), ("00-learning-roadmap", d00_roadmap),
    ("01-single-machine-vs-cluster", d01_single_vs_cluster), ("01-spark-stack", d01_spark_stack),
    ("02-spark-architecture", d02_architecture), ("02-job-stage-task", d02_job_stage_task),
    ("02-lazy-evaluation", d02_lazy), ("02-narrow-vs-wide", d02_narrow_wide),
    ("03-dataframe-anatomy", d03_df_anatomy), ("03-file-formats", d03_file_formats), ("03-partitioned-layout", d03_partitioned),
    ("04-transformation-chain", d04_chain), ("05-shuffle-join", d05_shuffle_join), ("06-sql-and-dataframe", d06_sql_df),
    ("07-clean-and-reject", d07_clean_reject), ("08-medallion-delta", d08_medallion), ("09-tuning-map", d09_tuning),
    ("10-spark-learning-path", d10_path),
]
