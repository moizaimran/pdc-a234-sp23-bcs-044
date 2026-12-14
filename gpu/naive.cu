// Part-III (1) naive kernel.  nvcc -O3 -arch=sm_75 naive.cu -o naive && ./naive image.raw
#include "blur_common.h"
int main(int argc, char** argv) {
    const int N = 4096; size_t bytes = (size_t)N * N;
    uint8_t* h_in = load_raw(argc > 1 ? argv[1] : "image.raw", N);
    uint8_t *h_out = (uint8_t*)malloc(bytes), *h_ref = (uint8_t*)malloc(bytes);
    uint8_t *d_in, *d_out;
    CHECK(cudaMalloc(&d_in, bytes)); CHECK(cudaMalloc(&d_out, bytes));
    CHECK(cudaMemcpy(d_in, h_in, bytes, cudaMemcpyHostToDevice));
    dim3 block(BX, BY), grid((N + BX - 1) / BX, (N + BY - 1) / BY);
    float ms = time_kernel([&] { blur_naive<<<grid, block>>>(d_in, d_out, N, N); });
    CHECK(cudaGetLastError());
    CHECK(cudaMemcpy(h_out, d_out, bytes, cudaMemcpyDeviceToHost));
    blur_cpu(h_in, h_ref, N, N);
    printf("naive kernel: %.3f ms, mismatches vs CPU: %ld\n", ms, count_mismatch(h_out, h_ref, bytes));
    FILE* j = fopen("kernel_metrics_naive.json", "w");
    fprintf(j, "{\n  \"roll\": \"%s\",\n  \"version\": \"naive\",\n  \"image_size\": \"4096x4096\",\n"
               "  \"gpu\": \"T4\",\n  \"kernel_ms\": %.3f,\n  \"speedup_vs_naive\": 1.0\n}\n", ROLL, ms);
    fclose(j);
    FILE* o = fopen("blur_naive.raw", "wb"); fwrite(h_out, 1, bytes, o); fclose(o);
    return 0;
}
