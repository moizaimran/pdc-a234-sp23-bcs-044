// Part-III (2) shared-memory kernel.  nvcc -O3 -arch=sm_75 -Xptxas -v optimized.cu -o optimized && ./optimized image.raw
// (-Xptxas -v prints "bytes smem" for blur_shared: compiler evidence that shared memory is used)
#include "blur_common.h"
int main(int argc, char** argv) {
    const int N = 4096; size_t bytes = (size_t)N * N;
    uint8_t* h_in = load_raw(argc > 1 ? argv[1] : "image.raw", N);
    uint8_t *h_out = (uint8_t*)malloc(bytes), *h_ref = (uint8_t*)malloc(bytes);
    uint8_t *d_in, *d_out;
    CHECK(cudaMalloc(&d_in, bytes)); CHECK(cudaMalloc(&d_out, bytes));
    CHECK(cudaMemcpy(d_in, h_in, bytes, cudaMemcpyHostToDevice));
    dim3 block(BX, BY), grid((N + BX - 1) / BX, (N + BY - 1) / BY);
    float naive_ms = time_kernel([&] { blur_naive<<<grid, block>>>(d_in, d_out, N, N); });
    float ms = time_kernel([&] { blur_shared<<<grid, block>>>(d_in, d_out, N, N, 0, N); });
    CHECK(cudaGetLastError());
    CHECK(cudaMemcpy(h_out, d_out, bytes, cudaMemcpyDeviceToHost));
    blur_cpu(h_in, h_ref, N, N);
    printf("naive %.3f ms | optimized %.3f ms | speedup %.2fx | mismatches %ld\n",
           naive_ms, ms, naive_ms / ms, count_mismatch(h_out, h_ref, bytes));
    FILE* j = fopen("kernel_metrics_optimized.json", "w");
    fprintf(j, "{\n  \"roll\": \"%s\",\n  \"version\": \"optimized\",\n  \"image_size\": \"4096x4096\",\n"
               "  \"gpu\": \"T4\",\n  \"kernel_ms\": %.3f,\n  \"speedup_vs_naive\": %.2f\n}\n", ROLL, ms, naive_ms / ms);
    fclose(j);
    return 0;
}
