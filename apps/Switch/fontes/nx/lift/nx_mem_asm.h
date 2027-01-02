/* Acesso rapido a' memoria do jogo em linguagem de montagem (so' nos arquivos de constroi_rapido_v4.py; incluido no fim de nx_mem.h).
 * Por que: escrita comum em C obriga o compilador a supor que ela pode ter mudado o `ctx`, e ele rele' todos os registradores do jogo a
 * cada acesso. O asm sem "memory" diz que o ctx nao muda. Por isso NADA nesses arquivos pode ler a memoria do jogo em C comum sem NX_BAR.
 * O caminho lento fica fora do codigo da funcao (.subsection; exige -ffunction-sections) e chama nx_mem_asm.S, que preserva tudo. */
#define NX_BAR __asm__ volatile("" ::: "memory")
#define NX_FAIXA 0xDFFEFFF8u      /* 0xE0000000 - 8 - 0x10000 */
#define NX_REF 0x20002008u        /* ppu_hle_inject_base + 0x2008, conferido em nx_pag_inicia */
#define NX_T0 "sub w16, %w[e], #16, lsl #12\n\tcmp w16, %w[k]\n\tb.hs 1f\n\t"
#define NX_T1 "sub w16, %w[e], #16, lsl #12\n\tcmp w16, %w[k]\n\tccmp %w[e], %w[f], #4, lo\n\tb.eq 1f\n\t"
#define NX_ALE(n, T, I, R, sw, TES, ...) NX_IN T nx_ale##n(uint64_t a) { uint64_t r; __asm__ volatile( \
    TES I " %" R "[r], [%[b], %w[e], uxtw]\n2:\n" \
    ".subsection 1\n1:\tstp x0, x30, [sp, #-16]!\n\tmov w0, %w[e]\n\tbl nx_v_le" #n "\n\tmov x16, x0\n\tldp x0, x30, [sp], #16\n\tmov %x[r], x16\n\tb 2b\n.previous" \
    : [r] "=r"(r) : [e] "r"((uint32_t)a), [k] "r"(NX_FAIXA), [b] "r"(nx_vb) __VA_ARGS__ : "x16", "x17", "cc"); return (T)sw((T)r); }
#define NX_AGR(n, T, I, R, sw) NX_IN void nx_agr##n(uint64_t a, T v) { const T s = (T)sw(v); __asm__ volatile( \
    "lsr w16, %w[e], #12\n\tldrb w16, [%[p], w16, uxtw]\n\tand w16, w16, #2\n\tcbnz w16, 1f\n\t" I " %" R "[s], [%[b], %w[e], uxtw]\n2:\n" \
    ".subsection 1\n1:\tstp x0, x1, [sp, #-32]!\n\tstr x30, [sp, #16]\n\tmov w16, %w[e]\n\tmov x1, %x[s]\n\tmov w0, w16\n\tbl nx_v_gr" #n "\n\tldr x30, [sp, #16]\n\tldp x0, x1, [sp], #32\n\tb 2b\n.previous" \
    : : [e] "r"((uint32_t)a), [s] "r"((uint64_t)s), [p] "r"(nx_pag), [b] "r"(nx_vb) : "x16", "x17"); }
NX_ALE(8, uint8_t, "ldrb", "w", , NX_T0) NX_ALE(16, uint16_t, "ldrh", "w", __builtin_bswap16, NX_T0) NX_ALE(32, uint32_t, "ldr", "w", __builtin_bswap32, NX_T1, , [f] "r"(NX_REF)) NX_ALE(64, uint64_t, "ldr", "x", __builtin_bswap64, NX_T0)
NX_AGR(8, uint8_t, "strb", "w", ) NX_AGR(16, uint16_t, "strh", "w", __builtin_bswap16) NX_AGR(32, uint32_t, "str", "w", __builtin_bswap32) NX_AGR(64, uint64_t, "str", "x", __builtin_bswap64)
#define vm_read8_mm(m, a) nx_ale8(a)
#define vm_read16_mm(m, a) nx_ale16(a)
#define vm_read32_mm(m, a) nx_ale32(a)
#define vm_read64_mm(m, a) nx_ale64(a)
#define vm_write8_mm(m, a, v) nx_agr8(a, v)
#define vm_write16_mm(m, a, v) nx_agr16(a, v)
#define vm_write32_mm(m, a, v) nx_agr32(a, v)
#define vm_write64_mm(m, a, v) nx_agr64(a, v)
#define vm_read8_inl nx_ale8
#define vm_read16_inl nx_ale16
#define vm_read32_inl nx_ale32
#define vm_read64_inl nx_ale64
#define vm_write8_inl nx_agr8
#define vm_write16_inl nx_agr16
#define vm_write32_inl nx_agr32
#define vm_write64_inl nx_agr64
/* sem teste de pagina, como os originais */
NX_IN uint8x16_t nx_q_le(uint32_t ea) { uint8x16_t q; __asm__ volatile("ldr %q0, [%1, %w2, uxtw]" : "=w"(q) : "r"(nx_vb), "r"(ea)); return q; }
NX_IN void nx_q_gr(uint32_t ea, uint8x16_t q) { __asm__ volatile("str %q0, [%1, %w2, uxtw]" :: "w"(q), "r"(nx_vb), "r"(ea)); }
#define vm_raw_ld16(d, ea) vst1q_u8((uint8_t*)(d), nx_q_le((uint32_t)(ea)))
#define vm_raw_st16(ea, s) nx_q_gr((uint32_t)(ea), vld1q_u8((const uint8_t*)(s)))
NX_IN uint32_t nx_cru_le_uint32_t(uint32_t ea) { uint32_t r; __asm__ volatile("ldr %w0, [%1, %w2, uxtw]" : "=r"(r) : "r"(nx_vb), "r"(ea)); return r; }
NX_IN void nx_cru_gr_uint32_t(uint32_t ea, uint32_t v) { __asm__ volatile("str %w0, [%1, %w2, uxtw]" :: "r"(v), "r"(nx_vb), "r"(ea)); }
NX_IN void nx_cru_gr_uint8_t(uint32_t ea, uint8_t v) { __asm__ volatile("strb %w0, [%1, %w2, uxtw]" :: "r"((uint32_t)v), "r"(nx_vb), "r"(ea)); }
NX_IN uint8_t nx_cru_le_uint8_t(uint32_t ea) { uint32_t r; __asm__ volatile("ldrb %w0, [%1, %w2, uxtw]" : "=r"(r) : "r"(nx_vb), "r"(ea)); return (uint8_t)r; }
NX_IN uint16_t nx_cru_le_uint16_t(uint32_t ea) { uint32_t r; __asm__ volatile("ldrh %w0, [%1, %w2, uxtw]" : "=r"(r) : "r"(nx_vb), "r"(ea)); return (uint16_t)r; }
NX_IN void nx_cru_gr_uint16_t(uint32_t ea, uint16_t v) { __asm__ volatile("strh %w0, [%1, %w2, uxtw]" :: "r"((uint32_t)v), "r"(nx_vb), "r"(ea)); }
NX_IN uint64_t nx_cru_le_uint64_t(uint32_t ea) { uint64_t r; __asm__ volatile("ldr %x0, [%1, %w2, uxtw]" : "=r"(r) : "r"(nx_vb), "r"(ea)); return r; }
NX_IN void nx_cru_gr_uint64_t(uint32_t ea, uint64_t v) { __asm__ volatile("str %x0, [%1, %w2, uxtw]" :: "r"(v), "r"(nx_vb), "r"(ea)); }
#undef VM_RAW_LD
#undef VM_RAW_ST
#define VM_RAW_LD(T, ea) nx_cru_le_##T((uint32_t)(ea))
#define VM_RAW_ST(T, ea, v) nx_cru_gr_##T((uint32_t)(ea), (v))
/* lvlx / lvrx: a parte do bloco de 16 bytes antes ou depois do endereco, o resto zero (indice fora de 0 a 15 da' zero no TBL) */
NX_IN uint8x16_t nx_idx(uint8_t k) { static const uint8_t i[16] = {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}; return vaddq_u8(vld1q_u8(i), vdupq_n_u8(k)); }
NX_IN void nx_lvlx(void* d, uint64_t ea) { vst1q_u8((uint8_t*)d, vqtbl1q_u8(nx_q_le((uint32_t)ea & ~15u), nx_idx((uint8_t)(ea & 15)))); }
NX_IN void nx_lvrx(void* d, uint64_t ea) { vst1q_u8((uint8_t*)d, vqtbl1q_u8(nx_q_le((uint32_t)ea & ~15u), nx_idx((uint8_t)((ea & 15) - 16)))); }
/* leitura a partir da pilha ou da tabela do programa: nunca e' pagina especial (constroi_rapido_v5.py) */
#define NX_PIL(n, T, I, R, sw) NX_IN T nx_pil##n(uint64_t a) { uint64_t r; __asm__ volatile(I " %" R "0, [%1, %w2, uxtw]" : "=r"(r) : "r"(nx_vb), "r"((uint32_t)a)); return (T)sw((T)r); }
NX_PIL(8, uint8_t, "ldrb", "w", ) NX_PIL(16, uint16_t, "ldrh", "w", __builtin_bswap16) NX_PIL(32, uint32_t, "ldr", "w", __builtin_bswap32) NX_PIL(64, uint64_t, "ldr", "x", __builtin_bswap64)
/* gravacao a partir de r1 (constroi_pgo_v4.py): a pilha nunca tem linha reservada por SPU; se um dia tiver, spu_coh_reserve avisa no registro ([nx_pag] pilha) */
#define NX_PIG(n, T, I, R, sw) NX_IN void nx_pig##n(uint64_t a, T v) { const T s = (T)sw(v); __asm__ volatile(I " %" R "0, [%1, %w2, uxtw]" :: "r"((uint64_t)s), "r"(nx_vb), "r"((uint32_t)a)); }
NX_PIG(8, uint8_t, "strb", "w", ) NX_PIG(16, uint16_t, "strh", "w", __builtin_bswap16) NX_PIG(32, uint32_t, "str", "w", __builtin_bswap32) NX_PIG(64, uint64_t, "str", "x", __builtin_bswap64)
/* vperm: 16 bytes escolhidos entre a (0 a 15) e b (16 a 31); d pode ser um dos tres (constroi_rapido_v6.py) */
NX_IN void nx_vperm(void* d, const void* a, const void* b, const void* c) { const uint8x16x2_t t = {{ vld1q_u8((const uint8_t*)a), vld1q_u8((const uint8_t*)b) }}; vst1q_u8((uint8_t*)d, vqtbl2q_u8(t, vandq_u8(vld1q_u8((const uint8_t*)c), vdupq_n_u8(31)))); }
