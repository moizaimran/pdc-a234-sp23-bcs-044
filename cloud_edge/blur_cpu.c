/* Part-IV: sequential 5x5 box blur (CPU only) - run on the edge PC and on the cloud VM.
   gcc -O2 blur_cpu.c -o blur_cpu && ./blur_cpu image.raw out.raw */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <time.h>
#define N 4096
#define R 2
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }
int main(int argc, char** argv) {
    const char* inp = argc > 1 ? argv[1] : "image.raw";
    const char* outp = argc > 2 ? argv[2] : "blurred.raw";
    size_t bytes = (size_t)N * N;
    uint8_t *in = malloc(bytes), *out = malloc(bytes);
    FILE* f = fopen(inp, "rb");
    if (!f || fread(in, 1, bytes, f) != bytes) { fprintf(stderr, "cannot read %s\n", inp); return 1; }
    fclose(f);
    struct timespec t0, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int y = 0; y < N; ++y)
        for (int x = 0; x < N; ++x) {
            int s = 0;
            for (int dy = -R; dy <= R; ++dy)
                for (int dx = -R; dx <= R; ++dx)
                    s += in[clampi(y + dy, 0, N - 1) * N + clampi(x + dx, 0, N - 1)];
            out[y * N + x] = (uint8_t)((s + 12) / 25);
        }
    clock_gettime(CLOCK_MONOTONIC, &t1);
    double sec = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
    f = fopen(outp, "wb"); fwrite(out, 1, bytes, f); fclose(f);
    printf("compute_seconds=%.3f\n", sec);
    return 0;
}
