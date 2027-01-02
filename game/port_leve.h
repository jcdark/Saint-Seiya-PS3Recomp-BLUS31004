/* [75x68] port_leve.h -- trechos pesados do jogo refeitos em codigo direto (os mesmos no PC e no Switch).
 * Mesmo resultado, bit a bit, do codigo convertido; quando a conta sai do caso comum (infinito, NaN, lista grande) devolvem 0 e o
 * codigo convertido roda como antes. PORT_LEVE=0 desliga. -DLEVE_CONFERE roda os dois e compara (so' para teste).
 * Incluido no comeco de ppu_recomp_001.cpp. */
#ifndef PORT_LEVE_H
#define PORT_LEVE_H
#include <stdlib.h>
#if defined(__aarch64__)
#include <arm_neon.h>
#elif defined(__x86_64__) || defined(_M_X64)
#include <immintrin.h>
#endif
static int leve_liga(void) { static int v = -1; if (v < 0) { const char* e = getenv("PORT_LEVE"); v = e ? atoi(e) : 1; } return v; }
#ifdef LEVE_CONFERE
static unsigned long long leve_n[4];      /* matrizes iguais, diferentes; listas iguais, diferentes */
static void leve_conta(int k) { if (!(++leve_n[k] % 200000) || ((k & 1) && leve_n[k] < 20) || (k == 2 && !(leve_n[k] % 2000)))
    { fprintf(stderr, "[LEVE] matrizes %llu iguais %llu diferentes | listas %llu iguais %llu diferentes\n", leve_n[0], leve_n[1], leve_n[2], leve_n[3]); fflush(stderr); } }
#endif

/* func_00294B00: lista de desenho em r3+0x10 (comeco) ate' r3+0x14 (fim), 8 bytes por item, ordem crescente pela chave de 32 bits do comeco
 * do item, mantendo a ordem dos iguais. O jogo faz a juncao recursiva (dezenas de milhares de acessos); aqui, contagem por byte da chave. */
#define LEVE_ITENS 16384
static uint64_t leve_a[LEVE_ITENS], leve_b[LEVE_ITENS]; static char leve_ocupado;
static uint64_t* leve_radix(uint64_t* a, uint64_t* b, uint32_t n)
{
    if (n <= 32) { for (uint32_t i = 1; i < n; i++) { const uint64_t x = a[i]; uint32_t j = i; while (j && (uint32_t)(a[j - 1] >> 32) > (uint32_t)(x >> 32)) { a[j] = a[j - 1]; j--; } a[j] = x; } return a; }
    uint32_t c[4][256]; memset(c, 0, sizeof c); uint32_t ordem = 1;
    for (uint32_t i = 0; i < n; i++) { const uint32_t k = (uint32_t)(a[i] >> 32); c[0][k & 255]++; c[1][k >> 8 & 255]++; c[2][k >> 16 & 255]++; c[3][k >> 24]++; if (i && k < (uint32_t)(a[i - 1] >> 32)) ordem = 0; }
    if (ordem) return a;
    for (int p = 0; p < 4; p++) {
        uint32_t* h = c[p]; const int s = 32 + 8 * p; if (h[a[0] >> s & 255] == n) continue;      /* byte igual em todos */
        uint32_t t = 0; for (int i = 0; i < 256; i++) { const uint32_t v = h[i]; h[i] = t; t += v; }
        for (uint32_t i = 0; i < n; i++) b[h[a[i] >> s & 255]++] = a[i];
        uint64_t* x = a; a = b; b = x;
    }
    return a;
}
static int leve_ordena(ppu_context* ctx)
{
    PPU_MM_SNAP
    if (!leve_liga()) return 0;
    const uint32_t o = (uint32_t)ctx->gpr[3], ini = vm_read32(o + 0x10), fim = vm_read32(o + 0x14);
    if (fim < ini) return 0;
    const uint32_t n = (fim - ini) >> 3; if (n > LEVE_ITENS || (fim - ini) & 7) return 0;
    if (n < 2) return 1;
    if (__atomic_test_and_set(&leve_ocupado, __ATOMIC_ACQUIRE)) return 0;
    for (uint32_t i = 0; i < n; i++) leve_a[i] = vm_read64(ini + 8 * i);
    const uint64_t* r = leve_radix(leve_a, leve_b, n);
#ifdef LEVE_CONFERE
    if (r != leve_a) memcpy(leve_a, r, n * 8); return 0;      /* leve_ordena_confere solta a trava */
#endif
    for (uint32_t i = 0; i < n; i++) vm_write64(ini + 8 * i, r[i]);
    __atomic_clear(&leve_ocupado, __ATOMIC_RELEASE); return 1;
}
#ifdef LEVE_CONFERE
static void leve_ordena_confere(uint32_t o)
{
    PPU_MM_SNAP
    if (!leve_ocupado) return;
    const uint32_t ini = vm_read32(o + 0x10), n = (vm_read32(o + 0x14) - ini) >> 3; int ruim = 0;
    for (uint32_t i = 0; i < n; i++) if (leve_a[i] != vm_read64(ini + 8 * i)) ruim++;
    leve_conta(ruim ? 3 : 2); __atomic_clear(&leve_ocupado, __ATOMIC_RELEASE);
}
#endif

/* func_0025ADC0: matriz do osso = matriz local (r31+0x70) vezes as duas do pai (M4(r31+0x18)+0xB0 e +0xF0), guardadas em r31+0xB0 e +0xF0. */
#if defined(__aarch64__)
#define LEVE_FMA
typedef uint32x4_t leve_v;
static inline leve_v leve_le(uint32_t ea) { uint8_t d[16]; vm_raw_ld16(d, ea); return vreinterpretq_u32_u8(vrev32q_u8(vld1q_u8(d))); }
static inline void leve_gr(uint32_t ea, leve_v v) { uint8_t d[16]; vst1q_u8(d, vrev32q_u8(vreinterpretq_u8_u32(v))); vm_raw_st16(ea, d); }
static inline leve_v leve_z(leve_v v, leve_v nj) { const leve_v s = vandq_u32(v, vdupq_n_u32(0x80000000u)); return vbslq_u32(vandq_u32(vceqq_u32(vandq_u32(v, vdupq_n_u32(0x7F800000u)), vdupq_n_u32(0)), nj), s, v); }
static inline leve_v leve_inf(leve_v v) { const leve_v e = vdupq_n_u32(0x7F800000u); return vceqq_u32(vandq_u32(v, e), e); }
static inline leve_v leve_ou(leve_v a, leve_v b) { return vorrq_u32(a, b); }
static inline int leve_algum(leve_v v) { return vmaxvq_u32(v) != 0; }
static inline leve_v leve_todos(uint32_t x) { return vdupq_n_u32(x); }
static inline leve_v leve_soma(leve_v a, leve_v b) { return vreinterpretq_u32_f32(vaddq_f32(vreinterpretq_f32_u32(a), vreinterpretq_f32_u32(b))); }
#define leve_mula(p, l, k, y) vreinterpretq_u32_f32(vfmaq_laneq_f32(vreinterpretq_f32_u32(y), vreinterpretq_f32_u32(p), vreinterpretq_f32_u32(l), k))
#elif defined(__clang__) && (defined(__x86_64__) || defined(_M_X64))
#define LEVE_FMA __attribute__((target("fma")))
typedef __m128i leve_v;
static inline leve_v leve_vira(leve_v v) { return _mm_shuffle_epi8(v, _mm_set_epi8(12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3)); }
static inline leve_v leve_le(uint32_t ea) { leve_v d; vm_raw_ld16(&d, ea); return leve_vira(d); }
static inline void leve_gr(uint32_t ea, leve_v v) { const leve_v d = leve_vira(v); vm_raw_st16(ea, &d); }
static inline leve_v leve_z(leve_v v, leve_v nj) { return _mm_andnot_si128(_mm_and_si128(_mm_cmpeq_epi32(_mm_and_si128(v, _mm_set1_epi32(0x7F800000)), _mm_setzero_si128()), _mm_and_si128(nj, _mm_set1_epi32(0x7FFFFFFF))), v); }
static inline leve_v leve_inf(leve_v v) { const leve_v e = _mm_set1_epi32(0x7F800000); return _mm_cmpeq_epi32(_mm_and_si128(v, e), e); }
static inline leve_v leve_ou(leve_v a, leve_v b) { return _mm_or_si128(a, b); }
static inline int leve_algum(leve_v v) { return _mm_movemask_epi8(v) != 0; }
static inline leve_v leve_todos(uint32_t x) { return _mm_set1_epi32((int)x); }
static inline leve_v leve_soma(leve_v a, leve_v b) { return _mm_castps_si128(_mm_add_ps(_mm_castsi128_ps(a), _mm_castsi128_ps(b))); }
#define leve_mula(p, l, k, y) _mm_castps_si128(_mm_fmadd_ps(_mm_castsi128_ps(p), _mm_castsi128_ps(_mm_shuffle_epi32(l, (k) * 0x55)), _mm_castsi128_ps(y)))
#endif
#ifdef LEVE_FMA
LEVE_FMA static int leve_produto(const leve_v* l, uint32_t p, leve_v* s, leve_v nj)      /* 0 = infinito ou NaN em algum lugar */
{
    leve_v q[4], ruim = leve_todos(0);
    for (int i = 0; i < 4; i++) { q[i] = leve_le(p + 16 * i); ruim = leve_ou(ruim, leve_inf(q[i])); q[i] = leve_z(q[i], nj); }
    for (int i = 0; i < 4; i++) {
        const leve_v a = leve_z(leve_mula(q[0], l[i], 0, leve_todos(0)), nj), b = leve_z(leve_mula(q[1], l[i], 1, leve_todos(0)), nj);
        const leve_v c = leve_z(leve_mula(q[2], l[i], 2, a), nj), d = leve_z(leve_mula(q[3], l[i], 3, b), nj);
        s[i] = leve_z(leve_soma(c, d), nj); ruim = leve_ou(ruim, leve_inf(s[i]));
    }
    return !leve_algum(ruim);
}
#ifdef LEVE_CONFERE
static leve_v leve_esp[8]; static uint32_t leve_esp_em;
#endif
LEVE_FMA static int leve_matrizes(ppu_context* ctx)
{
    PPU_MM_SNAP
    if (!leve_liga()) return 0;
#if !defined(__aarch64__)
    if (!vmx_tem_fma()) return 0;
#endif
    const uint32_t o = (uint32_t)ctx->gpr[31], p = vm_read32(o + 0x18); if (!p || p == o || (o | p) & 15) return 0;
    const leve_v nj = leve_todos((ctx->vscr & 0x00010000u) ? 0xFFFFFFFFu : 0u); leve_v l[4], s[8], ruim = leve_todos(0);
    for (int i = 0; i < 4; i++) { l[i] = leve_le(o + 0x70 + 16 * i); ruim = leve_ou(ruim, leve_inf(l[i])); l[i] = leve_z(l[i], nj); }
    if (leve_algum(ruim) || !leve_produto(l, p + 0xB0, s, nj) || !leve_produto(l, p + 0xF0, s + 4, nj)) return 0;
#ifdef LEVE_CONFERE
    memcpy(leve_esp, s, sizeof s); leve_esp_em = o; return 0;
#endif
    for (int i = 0; i < 8; i++) leve_gr(o + 0xB0 + 16 * i, s[i]);
    ctx->gpr[4] = 0x10; ctx->gpr[5] = 0x20; ctx->gpr[6] = 0x30; ctx->gpr[7] = (uint32_t)(p + 0xF0); ctx->gpr[27] = (uint32_t)(o + 0xF0); return 1;
}
#ifdef LEVE_CONFERE
static void leve_matrizes_confere(uint32_t o)
{
    if (leve_esp_em != o) return; leve_esp_em = 0; int ruim = 0;
    for (int i = 0; i < 8; i++) { const leve_v v = leve_le(o + 0xB0 + 16 * i); ruim |= memcmp(&v, &leve_esp[i], 16) != 0; }
    leve_conta(ruim ? 1 : 0);
}
#endif
#else
static int leve_matrizes(ppu_context* ctx) { (void)ctx; return 0; }
#endif
#endif
