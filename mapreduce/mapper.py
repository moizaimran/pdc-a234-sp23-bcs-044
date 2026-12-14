#!/usr/bin/env python3
# mapper.py - emits (path, 1) for every request line (Hadoop Streaming)
import sys, re
PATTERN = re.compile(r'"GET (\S+) HTTP')
for line in sys.stdin:
    m = PATTERN.search(line)
    if m:
        print(f"{m.group(1)}\t1")
