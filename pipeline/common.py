"""Shared Parse -> Filter/Transform -> Aggregate stages for Part-I."""
import json, os, re

ROLL = "SP23-BCS-036"
LINE_RE = re.compile(r'^(\S+) \S+ \S+ \[[^\]]+\] "[^"]*" (\d{3}) (\d+)$')

def parse(lines):
    """Stage 1: raw line -> {ip, status, bytes}; malformed lines become None."""
    out = []
    for line in lines:
        m = LINE_RE.match(line.rstrip("\n"))
        out.append({"ip": m.group(1), "status": int(m.group(2)), "bytes": int(m.group(3))} if m else None)
    return out

def filter_transform(records):
    """Stage 2: drop malformed records, bucket status into 2xx/3xx/4xx/5xx."""
    out = []
    for r in records:
        if r is None or not (200 <= r["status"] <= 599):
            continue
        r["bucket"] = f"{r['status'] // 100}xx"
        out.append(r)
    return out

def new_partial():
    return {"ips": {}, "status": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}, "lines": 0}

def aggregate(records, partial=None):
    """Stage 3: per-IP [count, bytes] and per-bucket counts."""
    p = partial or new_partial()
    ips, st = p["ips"], p["status"]
    for r in records:
        e = ips.get(r["ip"])
        if e is None:
            ips[r["ip"]] = [1, r["bytes"]]
        else:
            e[0] += 1; e[1] += r["bytes"]
        st[r["bucket"]] += 1
    p["lines"] += len(records)
    return p

def merge(partials):
    total = new_partial()
    for p in partials:
        for ip, (c, b) in p["ips"].items():
            e = total["ips"].setdefault(ip, [0, 0])
            e[0] += c; e[1] += b
        for k, v in p["status"].items():
            total["status"][k] += v
        total["lines"] += p["lines"]
    return total

def read_chunks(path, n):
    with open(path) as f:
        lines = f.read().split("\n")
    lines = [l for l in lines if l]
    size = (len(lines) + n - 1) // n
    return [lines[i:i + size] for i in range(0, len(lines), size)], len(lines)

def byte_ranges(path, n):
    """Split the file into n byte ranges aligned on line boundaries."""
    size = os.path.getsize(path)
    bounds = [0]
    with open(path, "rb") as f:
        for i in range(1, n):
            f.seek(size * i // n)
            f.readline()
            bounds.append(f.tell())
    bounds.append(size)
    return list(zip(bounds[:-1], bounds[1:]))

def read_range(path, rng):
    start, end = rng
    with open(path, "rb") as f:
        f.seek(start)
        data = f.read(end - start)
    return [l for l in data.decode().split("\n") if l]

def write_summary(mode, workers, elapsed, total_lines, result, out_dir="."):
    top_ip, (top_req, _) = max(result["ips"].items(), key=lambda kv: kv[1][0])
    s = {"roll": ROLL, "mode": mode, "num_workers": workers,
         "elapsed_seconds": round(elapsed, 3), "total_lines": total_lines,
         "status_counts": result["status"], "top_ip": top_ip, "top_ip_requests": top_req}
    with open(os.path.join(out_dir, f"summary_{mode}.json"), "w") as f:
        json.dump(s, f, indent=2)
    return s
