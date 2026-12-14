#!/usr/bin/env python3
# reducer.py - sums counts per path and prints the top 20 (Hadoop Streaming)
# Hadoop sorts mapper output by key, but a dict also works if keys arrive unsorted.
import sys
from collections import defaultdict
counts = defaultdict(int)
for line in sys.stdin:
    line = line.rstrip("\n")
    if not line:
        continue
    path, count = line.split("\t")
    counts[path] += int(count)
for path, c in sorted(counts.items(), key=lambda kv: -kv[1])[:20]:
    print(f"{path}\t{c}")
