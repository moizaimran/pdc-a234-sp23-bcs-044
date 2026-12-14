#!/bin/bash
# Usage: ./run_edge_cloud.sh ubuntu@<VM-PUBLIC-IP> ~/.ssh/key.pem
VM=$1; KEY=$2
python3 ../gen_image.py SP23-BCS-036 image.raw
gcc -O2 blur_cpu.c -o blur_cpu
echo "== EDGE (local) =="; for i in 1 2 3; do ./blur_cpu image.raw; done | tee edge_times.txt
echo "== DATA TRANSFER (scp 16 MiB to VM) =="
/usr/bin/time -f "scp_seconds=%e" scp -i "$KEY" image.raw blur_cpu.c "$VM":~ 2>&1 | tee transfer_time.txt
echo "== CLOUD (VM over SSH) =="
ssh -i "$KEY" "$VM" "gcc -O2 blur_cpu.c -o blur_cpu && for i in 1 2 3; do ./blur_cpu image.raw; done" | tee cloud_times.txt
