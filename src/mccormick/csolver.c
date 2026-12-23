/* Integer search core for simple letter ciphers (Phase 4). All arithmetic that decides the result is integer, so a Mac
   and a GitHub runner give the same answer for the same seed. The caller supplies the table of log(u) values. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define A 26
#define NMAX 6
typedef struct { uint64_t s; } Rng;
static uint64_t next64(Rng *r) {                       /* splitmix64 */
    uint64_t z = (r->s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static int below(Rng *r, int n) { return (int)(((next64(r) >> 32) * (uint64_t)n) >> 32); }

/* lm: tables for k = 1..order one after another; off[k-1] = start of table k. ctx[i] = letters available at i. */
typedef struct { const int16_t *lm; const int64_t *off; int order, L; const uint8_t *ctx; } Model;

static inline int term(const Model *m, const uint8_t *pt, int i) {
    int k = m->ctx[i];
    int32_t c = 0;
    for (int j = i - k + 1; j <= i; j++) c = c * A + pt[j];
    return m->lm[m->off[k - 1] + c];
}
static int64_t total(const Model *m, const uint8_t *pt) {
    int64_t s = 0;
    for (int i = 0; i < m->L; i++) s += term(m, pt, i);
    return s;
}
int64_t score_text(const int16_t *lm, const int64_t *off, int order, int L, const uint8_t *ctx, const uint8_t *pt) {
    Model m = {lm, off, order, L, ctx};
    return total(&m, pt);
}

/* metropolis: accept a change d at temperature T if d >= T log(u); logu holds 4096 values x 65536 (negative) */
static inline int accept(Rng *r, int64_t d, int64_t T, const int32_t *logu) {
    return d >= 0 || d * 65536 >= T * (int64_t)logu[next64(r) >> 52];
}
static int64_t temperature(int t0, int t1, int64_t s, int64_t n) {   /* falls quadratically, in integers */
    int64_t left = n - s;
    return t1 + (int64_t)((__int128)(t0 - t1) * left * left / ((__int128)n * n));
}

/* Substitution. ids: symbol per position, S symbols. injective: one-to-one key (moves swap two letters);
   otherwise a move gives one symbol a new letter or swaps the letters of two symbols. key: in/out (used as the start
   when warm). Returns the best score; best key in key. */
int64_t solve_sub(const int16_t *lm, const int64_t *off, int order, int L, const uint8_t *ctx, const uint8_t *ids, int S,
                  int injective, int restarts, int64_t steps, int t0, int t1, const int32_t *logu, uint64_t seed,
                  int warm, uint8_t *key_io) {
    Model m = {lm, off, order, L, ctx};
    Rng r = {seed};
    int *cnt = calloc(S + 1, sizeof(int)), *pos = malloc(sizeof(int) * L * (order + 1)), *start = malloc(sizeof(int) * (S + 1));
    int *stamp = calloc(L, sizeof(int)), *trm = malloc(sizeof(int) * L), *chg = malloc(sizeof(int) * L), *val = malloc(sizeof(int) * L);
    uint8_t *pt = malloc(L), key[256], best_key[256];
    int *occ = malloc(sizeof(int) * L), *ostart = malloc(sizeof(int) * (S + 1));
    int n = 0, no = 0, st = 0;
    (void)cnt;
    for (int s = 0; s < S; s++) {                      /* positions whose term contains symbol s */
        start[s] = n; ostart[s] = no; st++;
        for (int i = 0; i < L; i++) if (ids[i] == s) {
            occ[no++] = i;
            for (int j = i; j < i + order && j < L; j++)
                if (j - ctx[j] + 1 <= i && stamp[j] != st) { stamp[j] = st; pos[n++] = j; }
        }
    }
    start[S] = n; ostart[S] = no;
    int64_t best = INT64_MIN;
    for (int q = 0; q < restarts; q++) {
        int holder[A];
        if (warm) memcpy(key, key_io, S);
        else if (injective) {
            int p[A];
            for (int i = 0; i < A; i++) p[i] = i;
            for (int i = A - 1; i > 0; i--) { int j = below(&r, i + 1), t = p[i]; p[i] = p[j]; p[j] = t; }
            for (int s = 0; s < S; s++) key[s] = p[s];
        } else for (int s = 0; s < S; s++) key[s] = below(&r, A);
        if (injective) { for (int i = 0; i < A; i++) holder[i] = -1; for (int s = 0; s < S; s++) holder[key[s]] = s; }
        int64_t cur = 0;
        for (int i = 0; i < L; i++) pt[i] = key[ids[i]];
        for (int i = 0; i < L; i++) cur += trm[i] = term(&m, pt, i);
        if (cur > best) { best = cur; memcpy(best_key, key, S); }
        for (int64_t step = 0; step < steps; step++) {
            int64_t T = temperature(t0, t1, step, steps);
            int s = below(&r, S), u = -1, ls = key[s], l;
            if (injective) { l = below(&r, A); if (l == ls) continue; u = holder[l]; }
            else if (S > 1 && (next64(&r) >> 63)) { u = below(&r, S); l = key[u]; if (l == ls) continue; }
            else { l = below(&r, A); if (l == ls) continue; }
            for (int i = ostart[s]; i < ostart[s + 1]; i++) pt[occ[i]] = l;
            if (u >= 0) for (int i = ostart[u]; i < ostart[u + 1]; i++) pt[occ[i]] = ls;
            int c = 0; int64_t d = 0;
            st++;
            for (int i = start[s]; i < start[s + 1]; i++) {
                int j = pos[i]; stamp[j] = st; int v = term(&m, pt, j); chg[c] = j; val[c++] = v; d += v - trm[j];
            }
            if (u >= 0) for (int i = start[u]; i < start[u + 1]; i++) {
                int j = pos[i]; if (stamp[j] == st) continue;
                int v = term(&m, pt, j); chg[c] = j; val[c++] = v; d += v - trm[j];
            }
            if (accept(&r, d, T, logu)) {
                key[s] = l; if (u >= 0) key[u] = ls;
                if (injective) { holder[l] = s; holder[ls] = u; }
                for (int i = 0; i < c; i++) trm[chg[i]] = val[i];
                cur += d;
                if (cur > best) { best = cur; memcpy(best_key, key, S); }
            } else {
                for (int i = ostart[s]; i < ostart[s + 1]; i++) pt[occ[i]] = ls;
                if (u >= 0) for (int i = ostart[u]; i < ostart[u + 1]; i++) pt[occ[i]] = l;
            }
        }
    }
    memcpy(key_io, best_key, S);
    free(cnt); free(pos); free(start); free(stamp); free(trm); free(chg); free(val); free(pt); free(occ); free(ostart);
    return best;
}

/* Column orders. perm[j] = plaintext column written j-th. by_columns: 0 = each row's letters are written in the order
   perm; 1 = whole columns are written one after another in that order. Pages (plen) are laid out separately. The last row
   may be short. out[i] = ciphertext index of plaintext letter i. */
void column_map(const int *plen, int pages, int w, const int *perm, int by_columns, int32_t *out) {
    int base = 0;
    for (int p = 0; p < pages; p++) {
        int L = plen[p], q = 0, rows = (L + w - 1) / w;
        if (by_columns) { for (int j = 0; j < w; j++) for (int i = perm[j]; i < L; i += w) out[base + i] = base + q++; }
        else for (int a = 0; a < rows; a++) for (int j = 0; j < w; j++) { int i = a * w + perm[j]; if (i < L) out[base + i] = base + q++; }
        base += L;
    }
}
static int64_t pair_stat(const uint8_t *x, const int32_t *map, const int *plen, int pages, int *n2) {
    memset(n2, 0, sizeof(int) * A * A);
    int64_t s = 0; int b = 0;
    for (int p = 0; p < pages; p++) {
        for (int i = 1; i < plen[p]; i++) s += 2 * n2[x[map[b + i - 1]] * A + x[map[b + i]]]++ + 1;
        b += plen[p];
    }
    return s;
}
static void move_perm(Rng *r, const int *a, int *b, int w) {
    int i = below(r, w), j = below(r, w), kind = below(r, 3);
    memcpy(b, a, sizeof(int) * w);
    if (kind == 0) { b[i] = a[j]; b[j] = a[i]; return; }
    if (kind == 1) {                                   /* take one column out and put it back elsewhere */
        int v = a[i], n = 0, t[64];
        for (int k = 0; k < w; k++) if (k != i) t[n++] = a[k];
        for (int k = 0, m = 0; k < w; k++) b[k] = k == j ? v : t[m++];
        return;
    }
    int len = 1 + below(r, w - 1);                    /* move a block: rotate a[lo..hi] */
    int lo = i < j ? i : j, hi = i < j ? j : i, n = hi - lo + 1;
    for (int k = 0; k < n; k++) b[lo + k] = a[lo + (k + len) % n];
}
/* Annealing of a column order on the count of repeated adjacent pairs, which does not depend on the substitution.
   The order is held as inverse (position of each plaintext column) so that neighbours in the text are neighbours here. */
int64_t anneal_columns(const uint8_t *x, const int *plen, int pages, int w, int by_columns, int restarts, int64_t steps,
                       int t0, int t1, const int32_t *logu, uint64_t seed, int *best_perm) {
    int L = 0, n2[A * A], inv[64], cand[64], perm[64];
    for (int p = 0; p < pages; p++) L += plen[p];
    int32_t *map = malloc(sizeof(int32_t) * L);
    Rng r = {seed};
    int64_t best = INT64_MIN;
    for (int q = 0; q < restarts; q++) {
        for (int i = 0; i < w; i++) inv[i] = i;
        for (int i = w - 1; i > 0; i--) { int j = below(&r, i + 1), t = inv[i]; inv[i] = inv[j]; inv[j] = t; }
        int64_t cur = INT64_MIN;
        for (int64_t s = 0; s <= steps; s++) {
            if (s == 0) memcpy(cand, inv, sizeof(int) * w); else move_perm(&r, inv, cand, w);
            for (int i = 0; i < w; i++) perm[cand[i]] = i;
            column_map(plen, pages, w, perm, by_columns, map);
            int64_t v = pair_stat(x, map, plen, pages, n2);
            if (s == 0 || accept(&r, v - cur, temperature(t0, t1, s, steps), logu)) {
                cur = v; memcpy(inv, cand, sizeof(int) * w);
                if (cur > best) { best = cur; memcpy(best_perm, perm, sizeof(int) * w); }
            }
        }
    }
    free(map);
    return best;
}
/* Annealing of a column order on the language-model score, for a fixed substitution (x already deciphered). */
int64_t refine_columns(const int16_t *lm, const int64_t *off, int order, const uint8_t *ctx, const uint8_t *x, const int *plen,
                       int pages, int w, int by_columns, int64_t steps, int t0, int t1, const int32_t *logu, uint64_t seed, int *perm_io) {
    int L = 0, inv[64], cand[64], perm[64];
    for (int p = 0; p < pages; p++) L += plen[p];
    int32_t *map = malloc(sizeof(int32_t) * L);
    uint8_t *pt = malloc(L);
    Model m = {lm, off, order, L, ctx};
    Rng r = {seed};
    int64_t best = INT64_MIN, cur = INT64_MIN;
    for (int i = 0; i < w; i++) inv[perm_io[i]] = i;
    for (int64_t s = 0; s <= steps; s++) {
        if (s == 0) memcpy(cand, inv, sizeof(int) * w); else move_perm(&r, inv, cand, w);
        for (int i = 0; i < w; i++) perm[cand[i]] = i;
        column_map(plen, pages, w, perm, by_columns, map);
        for (int i = 0; i < L; i++) pt[i] = x[map[i]];
        int64_t v = total(&m, pt);
        if (s == 0 || accept(&r, v - cur, temperature(t0, t1, s, steps), logu)) {
            cur = v; memcpy(inv, cand, sizeof(int) * w);
            if (cur > best) { best = cur; memcpy(perm_io, perm, sizeof(int) * w); }
        }
    }
    free(map); free(pt);
    return best;
}
