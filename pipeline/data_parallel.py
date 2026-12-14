"""Version 1 - DATA parallelism: split the log into N chunks, run all 3 stages per chunk
in a separate process (multiprocessing.Pool), merge partial results on the root."""
import sys, time, csv, os
from multiprocessing import Pool
from common import parse, filter_transform, aggregate, merge, byte_ranges, read_range, write_summary

def work(args):
    path, rng = args
    return aggregate(filter_transform(parse(read_range(path, rng))))

def run(path, n):
    t0 = time.perf_counter()
    chunks = [(path, r) for r in byte_ranges(path, n)]
    if n == 1:
        partials = [work(chunks[0])]
    else:
        with Pool(n) as pool:
            partials = pool.map(work, chunks)
    result = merge(partials)
    return time.perf_counter() - t0, result["lines"], result

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "log.txt"
    workers = [int(x) for x in sys.argv[2:]] or [1, 2, 4, 8]
    new = not os.path.exists("results.csv")
    with open("results.csv", "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["mode", "num_workers", "run", "elapsed_seconds"])
        for n in workers:
            times = []
            for r in range(3):
                el, total, res = run(path, n)
                times.append(el); w.writerow(["data_parallel", n, r + 1, round(el, 4)])
            best = min(times)
            print(f"N={n}: best {best:.3f}s  runs={[round(t,3) for t in times]}")
            if n == max(workers):
                print(write_summary("data_parallel", n, best, total, res))
