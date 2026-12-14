# pdc-a234-sp23-bcs-044 — CSC334 Assignment 3 & 4
Moiza Imran · SP23-BCS-044 · COMSATS University Islamabad

| Part | Folder | Run |
|---|---|---|
| I – log pipeline | `pipeline/` | `python gen_log.py SP23-BCS-044 log.txt` then `cd pipeline && python data_parallel.py ../log.txt`, `python pipeline.py ../log.txt`, `python threaded.py ../log.txt` (run from repo root so `results.csv`/`summary_*.json` land there: `python pipeline/data_parallel.py log.txt`) |
| II – bully election | `election/` | `bash election/run_test.sh` (starts 5 nodes, kills leader node4, keeps logs) or manually `python election/node.py --id K` |
| III – GPU blur | `gpu/` | on Kaggle T4, see `gpu/kaggle_cells.md` |
| IV – cloud vs edge | `cloud_edge/` | `./run_edge_cloud.sh ubuntu@VM_IP key.pem` |
| V – MapReduce | `mapreduce/` | Spark: `bash mapreduce/run_standalone.sh`; Hadoop Streaming: `hadoop jar hadoop-streaming.jar -input log.txt -output out -mapper mapper.py -reducer reducer.py -file mapper.py -file reducer.py` |

`log.txt` and `image.raw` are not committed — regenerate them with the generators.
