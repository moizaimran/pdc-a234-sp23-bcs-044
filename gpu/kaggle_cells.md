# Kaggle notebook cells (Settings -> Accelerator -> GPU T4 x1)

```bash
!git clone https://github.com/<your-username>/pdc-a234-sp23-bcs-036.git && cd pdc-a234-sp23-bcs-036
!python gen_image.py SP23-BCS-036 image.raw
!cd gpu && nvcc -O3 -arch=sm_75 naive.cu -o naive && ./naive ../image.raw
!cd gpu && nvcc -O3 -arch=sm_75 -Xptxas -v optimized.cu -o optimized 2>&1 | grep -A2 blur_shared && ./optimized ../image.raw
!cd gpu && nvcc -O3 -arch=sm_75 async.cu -o async && ./async ../image.raw
# profiler evidence (screenshot these):
!cd gpu && ncu --metrics l1tex__data_pipe_lsu_wavefronts_mem_shared_op_ld.sum,dram__bytes_read.sum -k regex:blur ./optimized ../image.raw
!cd gpu && nsys profile --stats=true -o async_report ./async ../image.raw
!cat gpu/kernel_metrics_*.json
```
