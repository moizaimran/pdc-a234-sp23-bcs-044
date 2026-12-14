#!/bin/bash
# Fault-tolerance test: start 5 nodes, wait, kill the leader (node4), check node3 takes over.
cd "$(dirname "$0")"
rm -f election_log.txt
for i in 0 1 2 3 4; do python3 node.py --id $i > node$i.out 2>&1 & echo $! > node$i.pid; done
sleep 8
cp election_log.txt election_log_before_kill.txt
echo "$(date +%H:%M:%S.%3N) TEST: kill -9 leader node4" | tee -a election_log.txt
kill -9 $(cat node4.pid)
sleep 12
cp election_log.txt election_log_after_kill.txt
for i in 0 1 2 3; do kill $(cat node$i.pid) 2>/dev/null; done
rm -f node*.pid
