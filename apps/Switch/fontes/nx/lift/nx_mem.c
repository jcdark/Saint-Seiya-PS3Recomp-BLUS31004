/* Caminho lento dos acessos (ver nx_mem.h): repete os testes exatos do ppu_recomp.h do PC. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define PPU_FENCE(o)
#include "nx_mem.h"
uint8_t vm_read8(uint64_t); uint16_t vm_read16(uint64_t); uint32_t vm_read32(uint64_t); uint64_t vm_read64(uint64_t);
void vm_write8(uint64_t, uint8_t); void vm_write16(uint64_t, uint16_t); void vm_write32(uint64_t, uint32_t); void vm_write64(uint64_t, uint64_t);
unsigned char nx_pag[1 << 20];
void nx_pag_inicia(void)
{
    memset(nx_pag, 3, 0x10); memset(nx_pag + 0xE0000, 3, 0x20000);          /* pagina nula; janelas de SPU e acima */
    nx_pag[(ppu_hle_inject_base + 0x2000u) >> 12] = 3;                       /* put e ref do FIFO */
    if (!vm_inline_ok) memset(nx_pag, 3, sizeof nx_pag); else if (!vm_inline_st_ok) for (unsigned i = 0; i < sizeof nx_pag; i++) nx_pag[i] |= 2;
    if (!vm_inline_ok || ppu_hle_inject_base != 0x20000000u) { fprintf(stderr, "[nx] leitura rapida nao vale: %d %x\n", vm_inline_ok, ppu_hle_inject_base); abort(); }      /* NX_REF e NX_FAIXA em nx_mem_asm.h */
    if (ppu_vm_size && ppu_vm_size < 0xE0000000u) { fprintf(stderr, "[nx] tamanho de memoria inesperado %x\n", ppu_vm_size); abort(); }
}
NX_LENTO uint64_t nx_le_lento(uint32_t ea, uint32_t n)
{
    const int ok = vm_inline_ok && ea >= 0x10000u && ea < 0xE0000000u - 8;
    switch (n) {
    case 8:  return ok ? *(nx_t8*)(nx_vb + ea) : vm_read8(ea);
    case 16: return ok ? __builtin_bswap16(*(nx_u16*)(nx_vb + ea)) : vm_read16(ea);
    case 32: return ok && ea != ppu_hle_inject_base + 0x2008u ? __builtin_bswap32(*(nx_u32*)(nx_vb + ea)) : vm_read32(ea);
    default: return ok ? __builtin_bswap64(*(nx_u64*)(nx_vb + ea)) : vm_read64(ea);
    }
}
NX_LENTO void nx_gr_lento(uint32_t ea, uint64_t v, uint32_t n)
{
    int ok = vm_inline_ok && vm_inline_st_ok && ea >= 0x10000u && ea < 0xE0000000u - 8 && !(g_barrier_sync_watch | g_null_sweep_hi);
    if (ok && g_spu_coh_bits && (g_spu_coh_bits[ea >> 10] >> (ea >> 7 & 7) & 1)) ok = 0;
    switch (n) {
    case 8:  if (ok) *(nx_t8*)(nx_vb + ea) = (uint8_t)v; else vm_write8(ea, (uint8_t)v); break;
    case 16: if (ok) *(nx_u16*)(nx_vb + ea) = __builtin_bswap16((uint16_t)v); else vm_write16(ea, (uint16_t)v); break;
    case 32: if (ok && ea != ppu_hle_inject_base + 0x2000u) *(nx_u32*)(nx_vb + ea) = __builtin_bswap32((uint32_t)v); else vm_write32(ea, (uint32_t)v); break;
    default: if (ok) *(nx_u64*)(nx_vb + ea) = __builtin_bswap64(v); else vm_write64(ea, v); break;
    }
}

/* func_0046B984 do jogo (memcpy: r3 destino, r4 origem, r5 tamanho): copia direta quando nenhuma pagina e' especial e os blocos nao se cruzam. 0 = seguir pelo codigo do jogo. */
int nx_copia(unsigned long long* r)
{
    const uint32_t d = (uint32_t)r[3], s = (uint32_t)r[4], n = (uint32_t)r[5];
    if (!n || n > 0x1000000u || d > 0xFFFFFFFFu - n || s > 0xFFFFFFFFu - n || (d < s + n && s < d + n)) return 0;
    for (uint32_t p = d >> 12; p <= (d + n - 1) >> 12; p++) if (nx_pag[p] & 2) return 0;
    for (uint32_t p = s >> 12; p <= (s + n - 1) >> 12; p++) if (nx_pag[p] & 1) return 0;
    memcpy(vm_base + d, vm_base + s, n); return 1;
}
