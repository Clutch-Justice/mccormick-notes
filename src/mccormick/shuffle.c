/* Many shuffles of one text, page by page: plain (mode 0), or keeping the first and last letter and every adjacent-pair
 * count (mode 1, uniform over all such texts: last exits drawn by cycle popping, then the other exits shuffled). */
#include <stdint.h>
#include <string.h>

#define A 64
typedef struct { uint64_t s; } Rng;
static uint64_t next64(Rng *r) {                       /* splitmix64 */
    uint64_t z = (r->s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static int below(Rng *r, int n) { return (int)(((next64(r) >> 32) * (uint64_t)n) >> 32); }
static void perm(Rng *r, uint8_t *v, int n) {
    for (int i = n - 1; i > 0; i--) { int j = below(r, i + 1); uint8_t t = v[i]; v[i] = v[j]; v[j] = t; }
}

/* x: letters 0..63; pages of plen[p] <= 4096 letters; out: reps rows of the same length */
void shuffles(const uint8_t *x, const int32_t *plen, int pages, int mode, int reps, uint64_t seed, uint8_t *out) {
    Rng r = {seed};
    static _Thread_local uint8_t ex[A][4096];
    for (int q = 0; q < reps; q++) {
        const uint8_t *s = x;
        for (int p = 0; p < pages; s += plen[p], out += plen[p], p++) {
            int n = plen[p];
            if (mode == 0 || n < 4) {
                memcpy(out, s, n);
                if (mode == 0) perm(&r, out, n);
                continue;
            }
            int cnt[A] = {0}, last[A], pos[A] = {0}, end = s[n - 1];
            uint8_t in[A] = {0};
            for (int i = 0; i + 1 < n; i++) ex[s[i]][cnt[s[i]]++] = s[i + 1];
            in[end] = 1;
            for (int a = 0; a < A; a++) {
                if (!cnt[a] || in[a]) continue;
                for (int u = a; !in[u]; u = ex[u][last[u]]) last[u] = below(&r, cnt[u]);
                for (int u = a; !in[u]; u = ex[u][last[u]]) in[u] = 1;
            }
            for (int a = 0; a < A; a++) {
                if (!cnt[a]) continue;
                if (a == end) { perm(&r, ex[a], cnt[a]); continue; }
                uint8_t t = ex[a][last[a]];
                ex[a][last[a]] = ex[a][cnt[a] - 1];
                ex[a][cnt[a] - 1] = t;
                perm(&r, ex[a], cnt[a] - 1);
            }
            out[0] = s[0];
            for (int i = 1; i < n; i++) { int a = out[i - 1]; out[i] = ex[a][pos[a]++]; }
        }
    }
}
