"""Part-V: top-20 requested paths with the MapReduce model on Spark.
Usage: spark-submit --master spark://HOST:7077 --total-executor-cores K spark_top_paths.py log.txt K"""
import sys, re, time, json
from pyspark.sql import SparkSession

ROLL = "SP23-BCS-036"
PATTERN = re.compile(r'"GET (\S+) HTTP')

def mapper(line):                       # Map: emit (path, 1)
    m = PATTERN.search(line)
    return [(m.group(1), 1)] if m else []

if __name__ == "__main__":
    path, workers = sys.argv[1], int(sys.argv[2])
    spark = (SparkSession.builder.appName(f"top-paths-{workers}w")
             .config("spark.scheduler.minRegisteredResourcesRatio", "1.0")
             .config("spark.scheduler.maxRegisteredResourcesWaitingTime", "30s")
             .getOrCreate())
    sc = spark.sparkContext
    sc.parallelize(range(1000), 8).count()     # warm-up: start Python workers on every executor
    best = None
    for run in range(3):                       # 3 timed runs, keep the best
        t0 = time.perf_counter()
        lines = sc.textFile(path, minPartitions=8)
        counts = lines.flatMap(mapper).reduceByKey(lambda a, b: a + b)   # Reduce: sum per path
        top20 = counts.takeOrdered(20, key=lambda kv: -kv[1])
        el = time.perf_counter() - t0
        print(f"run {run+1}: {el:.2f}s")
        best = el if best is None else min(best, el)
    elapsed = best
    for p, c in top20:
        print(f"{p}\t{c}")
    metrics = {"roll": ROLL, "workers": workers, "elapsed_seconds": round(elapsed, 2),
               "top_path": top20[0][0], "top_count": top20[0][1]}
    print(json.dumps(metrics))
    with open(f"mapreduce_metrics_{workers}w.json", "w") as f:
        json.dump(metrics, f, indent=2)
    spark.stop()
