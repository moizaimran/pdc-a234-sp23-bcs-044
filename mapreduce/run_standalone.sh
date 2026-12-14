#!/bin/bash
# Option B: one machine, Spark standalone master + 2 separate worker JVM processes.
# (On a full Spark install you can use sbin/start-master.sh and sbin/start-worker.sh instead.)
cd "$(dirname "$0")"
SH=${SPARK_HOME:-$(python3 -c "import pyspark,os;print(os.path.dirname(pyspark.__file__))")}
export SPARK_HOME=$SH SPARK_LOCAL_IP=127.0.0.1
$SH/bin/spark-class org.apache.spark.deploy.master.Master -h 127.0.0.1 -p 7077 --webui-port 8080 > master.log 2>&1 &
sleep 5
$SH/bin/spark-class org.apache.spark.deploy.worker.Worker -c 1 -m 1g --webui-port 8081 spark://127.0.0.1:7077 > worker1.log 2>&1 &
$SH/bin/spark-class org.apache.spark.deploy.worker.Worker -c 1 -m 1g --webui-port 8082 spark://127.0.0.1:7077 > worker2.log 2>&1 &
sleep 8
for K in 1 2; do
  $SH/bin/spark-submit --master spark://127.0.0.1:7077 --total-executor-cores $K \
     --executor-cores 1 --executor-memory 900m spark_top_paths.py "$(realpath ../log.txt)" $K 2>spark_$K.err
done
