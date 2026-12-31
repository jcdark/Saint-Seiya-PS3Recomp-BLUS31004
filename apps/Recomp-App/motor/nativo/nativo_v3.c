/* Partes rapidas do motor. Compila com: clang -O2 -shared -o nativo_v3.dll nativo_v3.c */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>
#define EXP __declspec(dllexport)

/* CRILAYLA -> 0 se deu certo. saida precisa ter o tamanho final (cabecalho de 256 + corpo) */
EXP int crilayla(const uint8_t *d, int64_t n, uint8_t *out, int64_t total)
{
    if (n < 272 || memcmp(d, "CRILAYLA", 8)) return 1;
    uint32_t cru, pac; memcpy(&cru, d + 8, 4); memcpy(&pac, d + 12, 4);
    if ((int64_t)cru + 256 != total || 16 + (int64_t)pac + 256 > n) return 2;
    memcpy(out, d + 16 + pac, 256);
    const uint8_t *s = d + 16; int64_t pos = (int64_t)pac - 1, w = total - 1; uint32_t pool = 0; int left = 0, falta = 0;
#define BITS(r, k) do { int k_ = (k); r = 0; while (k_) { if (!left) { if (pos < 0) { falta = 1; pool = 0; } else pool = s[pos--]; left = 8; } \
        int c_ = left < k_ ? left : k_; r = r << c_ | (pool >> (left - c_) & ((1u << c_) - 1)); left -= c_; k_ -= c_; } } while (0)
    static const int nv[4] = {2, 3, 5, 8};
    while (w >= 256 && !falta) {
        uint32_t b; BITS(b, 1);
        if (b) {
            uint32_t o, x; int64_t t = 3; int i; BITS(o, 13); o += 3;
            for (i = 0; i < 4; i++) { BITS(x, nv[i]); t += x; if (x != (1u << nv[i]) - 1) break; }
            if (i == 4) do { BITS(x, 8); t += x; } while (x == 255 && !falta);
            if (w + o >= total || w - t + 1 < 256) return 3;
            while (t--) { out[w] = out[w + o]; w--; }
        } else { BITS(b, 8); out[w--] = (uint8_t)b; }
    }
    return falta ? 4 : 0;
}

static inline uint64_t mist(const uint8_t *p)
{
    uint64_t a, b; memcpy(&a, p, 8); memcpy(&b, p + 8, 8);
    a = (a ^ (b << 31 | b >> 33)) * 0x9E3779B97F4A7C15ull; a ^= a >> 29; a = (a + b) * 0xBF58476D1CE4E5B9ull; return a ^ a >> 32;
}

/* impressoes de janelas de 16 bytes escolhidas pelo conteudo (1 em 64), sem as repetitivas. -> quantas */
EXP int64_t impressoes(const uint8_t *d, int64_t n, uint64_t *out, int64_t max)
{
    int64_t k = 0;
    for (int64_t i = 0; i + 16 <= n && k < max; i++) {
        uint64_t a, b; memcpy(&a, d + i, 8); memcpy(&b, d + i + 8, 8);
        if (a == b) continue;
        uint64_t m = mist(d + i); if ((m & 63) == 0) out[k++] = m;
    }
    return k;
}

/* ---- diferenca entre arquivos (mesma ideia do bsdiff) ----
   ops: trios int64 (soltos, copia, origem): grava 'soltos' bytes do fluxo de literais e depois 'copia' bytes da fonte somados ao fluxo de diferencas */
#define HB 22
static inline uint32_t hx(const uint8_t *p) { uint64_t a; memcpy(&a, p, 8); return (uint32_t)((a * 0x9E3779B97F4A7C15ull) >> (64 - HB)); }

EXP int64_t compara(const uint8_t *s, int64_t ns, const uint8_t *t, int64_t nt, int64_t *ops, int64_t maxops, uint8_t *dif, uint8_t *lit, int64_t *tam)
{
    int32_t *cab = malloc(sizeof(int32_t) << HB), *ant = malloc(sizeof(int32_t) * (ns + 1));
    int64_t *A = malloc(sizeof(int64_t) * 3 * maxops), na = 0;
    if (!cab || !ant || !A) { free(cab); free(ant); free(A); return -1; }
    memset(cab, 255, sizeof(int32_t) << HB);
    for (int64_t i = 0; i + 8 <= ns; i++) {
        uint64_t a; memcpy(&a, s + i, 8); if (i && a == (a << 8 | a >> 56) && s[i - 1] == s[i]) { ant[i] = -1; continue; }   /* corrida igual: so' o comeco */
        uint32_t k = hx(s + i); ant[i] = cab[k]; cab[k] = (int32_t)i;
    }
    /* 1. ancoras: trechos iguais; so' troca de diagonal quando compensa */
    int64_t i = 0, dg = 0; int tem = 0;
    while (i + 8 <= nt) {
        int64_t mL = 0, mj = -1, cont = 0;
        if (tem && i + dg >= 0 && i + dg < ns) { int64_t j = i + dg; while (i + cont < nt && j + cont < ns && t[i + cont] == s[j + cont]) cont++; }
        if (cont >= 32) { mL = cont; mj = i + dg; }
        else {
            int v = 0;
            for (int32_t j = cab[hx(t + i)]; j >= 0 && v < 48; j = ant[j], v++) {
                if (mL && (i + mL >= nt || j + mL >= ns || t[i + mL] != s[j + mL])) continue;
                int64_t L = 0; while (i + L < nt && j + L < ns && t[i + L] == s[j + L]) L++;
                if (L > mL) { mL = L; mj = j; }
                if (L > 4096) break;
            }
            if (tem && mj >= 0 && mj != i + dg) {               /* quanto a diagonal atual ja' acerta neste trecho */
                int64_t c = 0, m = mL < 256 ? mL : 256; for (int64_t q = 0; q < m; q++) { int64_t j = i + q + dg; if (j >= 0 && j < ns && s[j] == t[i + q]) c++; }
                if (m < c + 12) { i += cont ? cont : 1; continue; }
            } else if (mj < 0 || mL < 8) { i += cont ? cont : 1; continue; }
            if (mL < 12 && !(tem && mj == i + dg)) { i++; continue; }
        }
        if (na && A[3 * na - 2] - A[3 * na - 3] == mj - i) A[3 * na - 1] = i + mL - A[3 * na - 3];      /* mesma diagonal: junta */
        else { if (na == maxops) { free(cab); free(ant); free(A); return -2; } A[3 * na] = i; A[3 * na + 1] = mj; A[3 * na + 2] = mL; na++; }
        dg = mj - i; tem = 1; i += mL;
    }
    free(cab); free(ant);
    /* 2. estica cada ancora para os lados enquanto pelo menos metade bate */
    int64_t no = 0, pt = 0, nd = 0, nl = 0;
    for (int64_t a = 0; a < na; a++) {
        int64_t ti = A[3 * a], si = A[3 * a + 1], L = A[3 * a + 2], r = 0, m = 0, best = 0;
        for (int64_t q = 1; ti - q >= pt && si - q >= 0; q++) { r += t[ti - q] == s[si - q] ? 1 : -1; if (r > best) { best = r; m = q; } if (r < best - 400) break; }
        ti -= m; si -= m; L += m;
        int64_t lim = a + 1 < na ? A[3 * a + 3] : nt; r = best = m = 0;
        for (int64_t q = 0; ti + L + q < lim && si + L + q < ns; q++) { r += t[ti + L + q] == s[si + L + q] ? 1 : -1; if (r > best) { best = r; m = q + 1; } if (r < best - 400) break; }
        L += m;
        ops[3 * no] = ti - pt; ops[3 * no + 1] = L; ops[3 * no + 2] = si; no++;
        memcpy(lit + nl, t + pt, ti - pt); nl += ti - pt;
        for (int64_t q = 0; q < L; q++) dif[nd + q] = t[ti + q] - s[si + q];
        nd += L; pt = ti + L;
    }
    free(A);
    if (pt < nt) { if (no == maxops) return -2; ops[3 * no] = nt - pt; ops[3 * no + 1] = 0; ops[3 * no + 2] = 0; no++; memcpy(lit + nl, t + pt, nt - pt); nl += nt - pt; }
    tam[0] = nd; tam[1] = nl; return no;
}

EXP int aplica(const uint8_t *s, int64_t ns, const int64_t *ops, int64_t no, const uint8_t *dif, int64_t nd, const uint8_t *lit, int64_t nl, uint8_t *out, int64_t nt)
{
    int64_t p = 0, d = 0, l = 0;
    for (int64_t a = 0; a < no; a++) {
        int64_t x = ops[3 * a], c = ops[3 * a + 1], o = ops[3 * a + 2];
        if (x < 0 || c < 0 || o < 0 || x > nl - l || x > nt - p) return 1;
        memcpy(out + p, lit + l, x); p += x; l += x;
        if (c > nt - p || c > nd - d || o > ns || c > ns - o) return 2;
        for (int64_t q = 0; q < c; q++) out[p + q] = s[o + q] + dif[d + q];
        p += c; d += c;
    }
    return p == nt && d == nd && l == nl ? 0 : 3;
}

/* ---- tangente das partes que nao tem uma: perpendicular 'a normal, igual a converter.py (vertice de 64 bytes, normal em +12, tangente em +32) ---- */
static float bf(const uint8_t *p) { uint32_t x = (uint32_t)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]; float f; memcpy(&f, &x, 4); return f; }
static void tang(const uint8_t *v, uint8_t *o)
{
    double n0 = bf(v + 12), n1 = bf(v + 16), n2 = bf(v + 20), a0 = fabs(n1) < .9 ? 0. : 1., a1 = fabs(n1) < .9 ? 1. : 0.;
    double t[3] = {a1 * n2 - 0. * n1, 0. * n0 - a0 * n2, a0 * n1 - a1 * n0}, m = sqrt(0. + t[0] * t[0] + t[1] * t[1] + t[2] * t[2]);
    if (m == 0.) m = 1.;
    for (int i = 0; i < 3; i++) { float f = (float)(t[i] / m); uint32_t x; memcpy(&x, &f, 4); o[4 * i] = x >> 24; o[4 * i + 1] = x >> 16; o[4 * i + 2] = x >> 8; o[4 * i + 3] = x; }
}
/* zonas: pares (posicao, vertices). gravar=0: devolve em ok[] quais vertices ja' tem esta tangente; gravar=1: escreve */
EXP int tangentes(uint8_t *d, int64_t n, const int64_t *z, int64_t nz, int gravar, uint8_t *ok)
{
    int64_t k = 0; uint8_t o[12];
    for (int64_t a = 0; a < nz; a++) {
        if (z[2 * a] < 0 || z[2 * a + 1] < 0 || z[2 * a + 1] > n / 64 || z[2 * a] > n - 64 * z[2 * a + 1]) return 1;
        for (int64_t i = 0; i < z[2 * a + 1]; i++, k++) {
            uint8_t *v = d + z[2 * a] + 64 * i; tang(v, o);
            if (gravar) memcpy(v + 32, o, 12); else ok[k] = !memcmp(v + 32, o, 12);
        }
    }
    return 0;
}
