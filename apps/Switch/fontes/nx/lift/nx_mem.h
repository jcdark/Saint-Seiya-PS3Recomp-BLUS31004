/* Acesso do codigo do jogo a' memoria, versao Switch (troca a secao "Inline guest-load fast paths" do
 * ppu_recomp.h; quem monta e' ferramentas/constroi_v1.py). Mesmo resultado do PC, com menos instrucoes:
 * nx_pag[] tem 1 byte por pagina de 4 KB: bit 0 = leitura especial, bit 1 = escrita especial (pagina nula, janelas
 * de SPU, controle do FIFO, paginas com linhas reservadas por SPU). Pagina 0 = acesso direto. */
#include <string.h>
#include <arm_neon.h>
#define NX_OC __attribute__((visibility("hidden")))      /* endereco direto, sem passar pela tabela GOT */
#ifdef __cplusplus
extern "C" {
#endif
#ifndef NX_BASE_FIXA
extern uint8_t* vm_base;
#endif
extern uint8_t* const nx_vb __asm__("vm_base") NX_OC;   /* ja' definido antes do 1o codigo do jogo */
#ifdef NX_BASE_FIXA          /* o endereco nao muda depois da partida: nao reler a cada acesso */
#define vm_base nx_vb
#endif
extern unsigned char nx_pag[1 << 20] NX_OC;
#define NX_LENTO __attribute__((preserve_most, noinline, cold))
#define NX_IN static inline __attribute__((always_inline))
NX_LENTO uint64_t nx_le_lento(uint32_t ea, uint32_t n);
NX_LENTO void nx_gr_lento(uint32_t ea, uint64_t v, uint32_t n);
typedef volatile uint16_t __attribute__((aligned(1))) nx_u16; typedef volatile uint32_t __attribute__((aligned(1))) nx_u32; typedef volatile uint64_t __attribute__((aligned(1))) nx_u64;
#define nx_t8 volatile uint8_t
#define VM_RAW_LD(T, ea) (*(volatile T __attribute__((aligned(1)))*)(nx_vb + (uint32_t)(ea)))
#define VM_RAW_ST(T, ea, val) (*(volatile T __attribute__((aligned(1)))*)(nx_vb + (uint32_t)(ea)) = (val))
typedef volatile uint8x16_t __attribute__((aligned(1))) nx_q;
NX_IN void vm_raw_ld16(void* dst, uint64_t ea) { const uint8x16_t q = *(nx_q*)(nx_vb + (uint32_t)ea); vst1q_u8((uint8_t*)dst, q); }
NX_IN void vm_raw_st16(uint64_t ea, const void* src) { *(nx_q*)(nx_vb + (uint32_t)ea) = vld1q_u8((const uint8_t*)src); }
extern int vm_inline_ok, vm_inline_st_ok; extern uint32_t ppu_vm_size, ppu_hle_inject_base, g_barrier_sync_watch, g_null_sweep_hi; extern const unsigned char* g_spu_coh_bits;
#ifdef __cplusplus
}
#endif
typedef struct ppu_mm { char nada; } ppu_mm;
NX_IN ppu_mm ppu_mm_take(void) { ppu_mm m; m.nada = 0; return m; }
#define NX_LE(n, T, P, sw) NX_IN T vm_read##n##_mm(const ppu_mm* m, uint64_t a) { const uint32_t ea = (uint32_t)a; (void)m; \
    if (__builtin_expect(nx_pag[ea >> 12] & 1, 0)) return (T)nx_le_lento(ea, n); return (T)sw(*(P*)(nx_vb + ea)); }
#define NX_GR(n, T, P, sw) NX_IN void vm_write##n##_mm(const ppu_mm* m, uint64_t a, T v) { const uint32_t ea = (uint32_t)a; (void)m; \
    if (__builtin_expect(nx_pag[ea >> 12] & 2, 0)) { nx_gr_lento(ea, v, n); return; } *(P*)(nx_vb + ea) = (T)sw(v); }
NX_LE(8, uint8_t, nx_t8, ) NX_LE(16, uint16_t, nx_u16, __builtin_bswap16) NX_LE(32, uint32_t, nx_u32, __builtin_bswap32) NX_LE(64, uint64_t, nx_u64, __builtin_bswap64)
NX_GR(8, uint8_t, nx_t8, ) NX_GR(16, uint16_t, nx_u16, __builtin_bswap16) NX_GR(32, uint32_t, nx_u32, __builtin_bswap32) NX_GR(64, uint64_t, nx_u64, __builtin_bswap64)
#define NX_INL(n, T) NX_IN T vm_read##n##_inl(uint64_t a) { return vm_read##n##_mm(0, a); } NX_IN void vm_write##n##_inl(uint64_t a, T v) { vm_write##n##_mm(0, a, v); }
NX_INL(8, uint8_t) NX_INL(16, uint16_t) NX_INL(32, uint32_t) NX_INL(64, uint64_t)
#ifdef NX_ASM
#include "nx_mem_asm.h"
#ifdef NX_CHK
#include "nx_mem_chk.h"
#endif
#endif
