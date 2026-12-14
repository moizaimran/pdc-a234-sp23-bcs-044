// Part-III (3) 4 horizontal bands on 4 CUDA streams: H2D copy of band i+1 overlaps the kernel of band i.
// nvcc -O3 -arch=sm_75 async.cu -o async && ./async image.raw
// Profile overlap:  nsys profile -o async_report ./async image.raw   (timeline shows copies & kernels overlapping)
#include "blur_common.h"
#define NB 4
int main(int argc, char** argv) {
    const int N = 4096; size_t bytes = (size_t)N * N;
    uint8_t* src = load_raw(argc > 1 ? argv[1] : "image.raw", N);
    uint8_t *h_in, *h_out;                                   // pinned memory is required for real async copies
    CHECK(cudaMallocHost(&h_in, bytes)); CHECK(cudaMallocHost(&h_out, bytes));
    memcpy(h_in, src, bytes);
    uint8_t* h_ref = (uint8_t*)malloc(bytes);
    uint8_t *d_in, *d_out;
    CHECK(cudaMalloc(&d_in, bytes)); CHECK(cudaMalloc(&d_out, bytes));
    cudaStream_t s[NB]; for (int i = 0; i < NB; ++i) CHECK(cudaStreamCreate(&s[i]));
    const int band = N / NB;
    dim3 block(BX, BY), gridFull((N + BX - 1) / BX, (N + BY - 1) / BY), gridBand((N + BX - 1) / BX, (band + BY - 1) / BY);

    // baseline for speedup
    CHECK(cudaMemcpy(d_in, h_in, bytes, cudaMemcpyHostToDevice));
    float naive_ms = time_kernel([&] { blur_naive<<<gridFull, block>>>(d_in, d_out, N, N); });
    // compute-only time of the 4 band kernels (data already on the GPU)
    float kernel_ms = time_kernel([&] {
        for (int b = 0; b < NB; ++b) blur_shared<<<gridBand, block, 0, s[b]>>>(d_in, d_out, N, N, b * band, band);
    });
    CHECK(cudaMemset(d_in, 0, bytes)); CHECK(cudaMemset(d_out, 0, bytes));

    // full asynchronous run: copy-in (band + 2-row halo) -> kernel -> copy-out, per stream
    auto run = [&] {
        for (int b = 0; b < NB; ++b) {
            int r0 = b * band, r1 = r0 + band;
            int c0 = r0 - R < 0 ? 0 : r0 - R, c1 = r1 + R > N ? N : r1 + R;    // halo rows
            CHECK(cudaMemcpyAsync(d_in + (size_t)c0 * N, h_in + (size_t)c0 * N, (size_t)(c1 - c0) * N,
                                  cudaMemcpyHostToDevice, s[b]));
            blur_shared<<<gridBand, block, 0, s[b]>>>(d_in, d_out, N, N, r0, band);
            CHECK(cudaMemcpyAsync(h_out + (size_t)r0 * N, d_out + (size_t)r0 * N, (size_t)band * N,
                                  cudaMemcpyDeviceToHost, s[b]));
        }
    };
    float async_ms = time_kernel(run, 10);
    CHECK(cudaDeviceSynchronize()); CHECK(cudaGetLastError());

    // reference: same pipeline fully serialised on one stream (no overlap), for comparison
    float serial_ms = time_kernel([&] {
        CHECK(cudaMemcpy(d_in, h_in, bytes, cudaMemcpyHostToDevice));
        blur_shared<<<gridFull, block>>>(d_in, d_out, N, N, 0, N);
        CHECK(cudaMemcpy(h_out, d_out, bytes, cudaMemcpyDeviceToHost));
    }, 10);
    run(); CHECK(cudaDeviceSynchronize());

    blur_cpu(src, h_ref, N, N);
    printf("naive %.3f ms | async kernels %.3f ms | async total (incl. transfers) %.3f ms | "
           "serial total %.3f ms | mismatches %ld\n",
           naive_ms, kernel_ms, async_ms, serial_ms, count_mismatch(h_out, h_ref, bytes));
    FILE* j = fopen("kernel_metrics_async.json", "w");
    fprintf(j, "{\n  \"roll\": \"%s\",\n  \"version\": \"async\",\n  \"image_size\": \"4096x4096\",\n"
               "  \"gpu\": \"T4\",\n  \"kernel_ms\": %.3f,\n  \"async_ms\": %.3f,\n  \"speedup_vs_naive\": %.2f\n}\n",
               ROLL, kernel_ms, async_ms, naive_ms / kernel_ms);
    fclose(j);
    return 0;
}
