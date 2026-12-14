// Shared helpers for the Part-III 5x5 box blur (CUDA, Kaggle T4).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cuda_runtime.h>

#define R 2                     // radius -> 5x5 window
#define BX 32                   // block width  (warp-wide -> coalesced rows)
#define BY 8                    // block height
#define ROLL "SP23-BCS-036"
#define CHECK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { \
    fprintf(stderr, "CUDA error %s at %s:%d\n", cudaGetErrorString(e), __FILE__, __LINE__); exit(1);} } while (0)

__device__ __forceinline__ int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

// 1) NAIVE: one thread per output pixel, 25 global-memory reads per thread.
__global__ void blur_naive(const uint8_t* __restrict__ in, uint8_t* __restrict__ out, int W, int H) {
    int x = blockIdx.x * blockDim.x + threadIdx.x;
    int y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    int sum = 0;
    for (int dy = -R; dy <= R; ++dy)
        for (int dx = -R; dx <= R; ++dx)
            sum += in[clampi(y + dy, 0, H - 1) * W + clampi(x + dx, 0, W - 1)];
    out[y * W + x] = (uint8_t)((sum + 12) / 25);
}

// 2) OPTIMIZED: each block loads its (BX+4)x(BY+4) tile once into shared memory,
//    then every thread reads its 25 neighbours from shared memory.
//    rowOffset/rows let the async version run the same kernel on one band.
__global__ void blur_shared(const uint8_t* __restrict__ in, uint8_t* __restrict__ out,
                            int W, int H, int rowOffset, int rows) {
    __shared__ uint8_t tile[BY + 2 * R][BX + 2 * R];
    int x0 = blockIdx.x * BX, y0 = rowOffset + blockIdx.y * BY;
    int tid = threadIdx.y * BX + threadIdx.x;
    // cooperative load: consecutive threads read consecutive x -> coalesced
    for (int i = tid; i < (BY + 2 * R) * (BX + 2 * R); i += BX * BY) {
        int ty = i / (BX + 2 * R), tx = i % (BX + 2 * R);
        int gy = clampi(y0 + ty - R, 0, H - 1), gx = clampi(x0 + tx - R, 0, W - 1);
        tile[ty][tx] = in[gy * W + gx];
    }
    __syncthreads();
    int x = x0 + threadIdx.x, y = y0 + threadIdx.y;
    if (x >= W || y >= H || y >= rowOffset + rows) return;
    int sum = 0;
    #pragma unroll
    for (int dy = 0; dy < 5; ++dy)
        #pragma unroll
        for (int dx = 0; dx < 5; ++dx)
            sum += tile[threadIdx.y + dy][threadIdx.x + dx];
    out[y * W + x] = (uint8_t)((sum + 12) / 25);
}

// CPU reference for correctness checking
static void blur_cpu(const uint8_t* in, uint8_t* out, int W, int H) {
    for (int y = 0; y < H; ++y)
        for (int x = 0; x < W; ++x) {
            int s = 0;
            for (int dy = -R; dy <= R; ++dy)
                for (int dx = -R; dx <= R; ++dx) {
                    int yy = y + dy < 0 ? 0 : (y + dy >= H ? H - 1 : y + dy);
                    int xx = x + dx < 0 ? 0 : (x + dx >= W ? W - 1 : x + dx);
                    s += in[yy * W + xx];
                }
            out[y * W + x] = (uint8_t)((s + 12) / 25);
        }
}

static uint8_t* load_raw(const char* path, int N) {
    FILE* f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    uint8_t* buf = (uint8_t*)malloc((size_t)N * N);
    if (fread(buf, 1, (size_t)N * N, f) != (size_t)N * N) { fprintf(stderr, "short read\n"); exit(1); }
    fclose(f);
    return buf;
}

static long count_mismatch(const uint8_t* a, const uint8_t* b, size_t n) {
    long m = 0; for (size_t i = 0; i < n; ++i) m += a[i] != b[i]; return m;
}

// Average kernel time over `reps` launches (after one warm-up), in ms.
template <typename F> static float time_kernel(F launch, int reps = 20) {
    cudaEvent_t a, b; CHECK(cudaEventCreate(&a)); CHECK(cudaEventCreate(&b));
    launch(); CHECK(cudaDeviceSynchronize());
    CHECK(cudaEventRecord(a));
    for (int i = 0; i < reps; ++i) launch();
    CHECK(cudaEventRecord(b)); CHECK(cudaEventSynchronize(b));
    float ms; CHECK(cudaEventElapsedTime(&ms, a, b));
    return ms / reps;
}
