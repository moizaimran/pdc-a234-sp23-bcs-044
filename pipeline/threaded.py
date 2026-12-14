"""Version 3 - same data-parallel design as #1 but with threads instead of processes.
CPU-bound Python code holds the GIL, so threads take turns rather than run in parallel."""
import sys, time, csv
from concurrent.futures import ThreadPoolExecutor
from common import parse, filter_transform, aggregate, merge, byte_ranges, read_range, write_summary

def work(args):
    path, rng = args
    return aggregate(filter_transform(parse(read_range(path, rng))))

def run(path, n):
    t0 = time.perf_counter()
    chunks = [(path, r) for r in byte_ranges(path, n)]
    with ThreadPoolExecutor(max_workers=n) as ex:
        partials = list(ex.map(work, chunks))
    res = merge(partials)
    return time.perf_counter() - t0, res["lines"], res

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "log.txt"
    workers = [int(x) for x in sys.argv[2:]] or [1, 2, 4, 8]
    with open("results.csv", "a", newline="") as f:
        w = csv.writer(f)
        for n in workers:
            times = []
            for r in range(3):
                el, total, res = run(path, n)
                times.append(el); w.writerow(["threaded", n, r + 1, round(el, 4)])
            print(f"threads={n}: best {min(times):.3f}s")
            if n == max(workers):
                print(write_summary("threaded", n, min(times), total, res))
