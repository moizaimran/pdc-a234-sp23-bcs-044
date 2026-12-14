"""Version 2 - TASK/PIPELINE parallelism: Parse, Filter and Aggregate run as 3 concurrent
processes connected by queues (producer-consumer). While chunk i is aggregated,
chunk i+1 is filtered and chunk i+2 parsed."""
import sys, time, csv, os
from multiprocessing import Process, Queue
from common import parse, filter_transform, aggregate, new_partial, write_summary

CHUNK = 10_000
STOP = None

def parse_stage(path, q_out):
    with open(path) as f:
        buf = []
        for line in f:
            if line.strip():
                buf.append(line)
            if len(buf) == CHUNK:
                q_out.put(parse(buf)); buf = []
        if buf: q_out.put(parse(buf))
    q_out.put(STOP)

def filter_stage(q_in, q_out):
    while (recs := q_in.get()) is not STOP:
        q_out.put(filter_transform(recs))
    q_out.put(STOP)

def aggregate_stage(q_in, q_res):
    p = new_partial()
    while (recs := q_in.get()) is not STOP:
        aggregate(recs, p)
    q_res.put(p)

def run_pipeline(path):
    q1, q2, q3 = Queue(maxsize=8), Queue(maxsize=8), Queue()
    procs = [Process(target=parse_stage, args=(path, q1)),
             Process(target=filter_stage, args=(q1, q2)),
             Process(target=aggregate_stage, args=(q2, q3))]
    t0 = time.perf_counter()
    for p in procs: p.start()
    result = q3.get()
    for p in procs: p.join()
    return time.perf_counter() - t0, result

def run_baseline(path):
    t0 = time.perf_counter()
    with open(path) as f:
        lines = [l for l in f if l.strip()]
    res = aggregate(filter_transform(parse(lines)))
    return time.perf_counter() - t0, res

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "log.txt"
    bt = min(run_baseline(path)[0] for _ in range(3))
    runs = [run_pipeline(path) for _ in range(3)]
    el, res = min(runs, key=lambda r: r[0])
    total = res["lines"]
    with open("results.csv", "a", newline="") as f:
        w = csv.writer(f)
        for i, (t, _) in enumerate(runs):
            w.writerow(["pipeline", 3, i + 1, round(t, 4)])
    print(f"baseline {bt:.3f}s = {total/bt:,.0f} lines/s")
    print(f"pipeline {el:.3f}s = {total/el:,.0f} lines/s  (speedup {bt/el:.2f}x)")
    print(write_summary("pipeline", 3, el, total, res))
