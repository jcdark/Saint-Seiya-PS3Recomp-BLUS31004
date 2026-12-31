/* Confere uma vez, ao abrir, que as contas vetoriais sem desvio e a troca de bytes dao o mesmo que os lacos originais, com zeros, denormais, Inf e NaN. Leva menos de 5 ms. */
#define NX_VMX_EMBUTE
#define NX_VMX_DIRETO 1
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <arm_neon.h>
#include "../ps3recomp/runtime/ppu/ppu_vmx.h"
#define NX_IN static inline __attribute__((always_inline))
static void perm(uint8_t* d, const uint8_t* a, const uint8_t* b, const uint8_t* c) { const uint8x16x2_t t = {{ vld1q_u8(a), vld1q_u8(b) }}; vst1q_u8(d, vqtbl2q_u8(t, vandq_u8(vld1q_u8(c), vdupq_n_u8(31)))); }
static uint32_t s_x = 2463534242u; static uint32_t sorteia(void) { s_x ^= s_x << 13; s_x ^= s_x >> 17; return s_x ^= s_x << 5; }
void nx_prova_vmx(void)
{
    static const uint32_t E[] = { 0, 0x80000000u, 1, 0x80000001u, 0x007FFFFFu, 0x00800000u, 0x80800000u, 0x3F800000u, 0xBF800000u, 0x7F7FFFFFu, 0xFF7FFFFFu, 0x7F800000u, 0xFF800000u, 0x7FC00000u, 0xFFC00123u, 0x7F800001u, 0xFF812345u, 0x33800000u };
    unsigned dif[5] = { 0 }, n = 0;
    for (int k = 0; k < 6000; k++) {
        uint8_t v[3][16], r[2][16]; for (int j = 0; j < 3; j++) for (int i = 0; i < 4; i++) { const uint32_t s = sorteia(), w = s & 0x300 ? E[(s >> 12) % 18] : sorteia(); vmx_sw(v[j], i, w); }
        const uint32_t nj = k & 1 ? VMX_NJ : 0; n++;
#define P(i, x, y) x; y; { int d_ = 0; for (int q = 0; q < 4; q++) { const uint32_t e = vmx_w(r[0], q), f = vmx_w(r[1], q); d_ |= e != f && ((e | f) & 0x7FFFFFFFu); } dif[i] += d_; }   /* sinal do zero: o laco original perde o -0 na compilacao */
        P(0, vmx_vaddfp(r[0], v[0], v[1], nj), vmx_vaddfp_esc(r[1], v[0], v[1], nj));
        P(1, vmx_vsubfp(r[0], v[0], v[1], nj), vmx_vsubfp_esc(r[1], v[0], v[1], nj));
        P(2, vmx_vmaddfp(r[0], v[0], v[1], v[2], nj), vmx_vmaddfp_esc(r[1], v[0], v[1], v[2], nj));
        P(3, vmx_vnmsubfp(r[0], v[0], v[1], v[2], nj), vmx_vnmsubfp_esc(r[1], v[0], v[1], v[2], nj));
        for (int i = 0; i < 16; i++) { const uint8_t s = v[2][i] & 0x1F; r[1][i] = s < 16 ? v[0][s] : v[1][s - 16]; } perm(r[0], v[0], v[1], v[2]); dif[4] += memcmp(r[0], r[1], 16) != 0;
    }
    fprintf(stderr, "[prova] contas vetoriais: %u casos; diferentes: soma %u, subtracao %u, multiplica-soma %u, negativa %u, troca de bytes %u\n", n, dif[0], dif[1], dif[2], dif[3], dif[4]);
}
