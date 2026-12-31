/* So' com -DNX_CHK: avisa nx_ck de cada acesso do codigo do jogo a' memoria (fontes/nx/nx_ck.c). Nao vai na versao de jogar. */
extern "C" { extern int nx_ck_fase NX_OC; __attribute__((preserve_most, noinline)) void nx_ck(uint32_t ea, uint32_t n_w); void nx_ck_marca(int fase, uint32_t sp); }
NX_IN uint64_t nx_ckl(uint64_t a, uint32_t n) { if (__builtin_expect(nx_ck_fase, 0)) nx_ck((uint32_t)a, n); return a; }
NX_IN uint64_t nx_ckg(uint64_t a, uint32_t n) { if (__builtin_expect(nx_ck_fase, 0)) nx_ck((uint32_t)a, n | 256); return a; }
#define nx_ale8(a) (nx_ale8)(nx_ckl(a, 1))
#define nx_ale16(a) (nx_ale16)(nx_ckl(a, 2))
#define nx_ale32(a) (nx_ale32)(nx_ckl(a, 4))
#define nx_ale64(a) (nx_ale64)(nx_ckl(a, 8))
#define nx_agr8(a, v) (nx_agr8)(nx_ckg(a, 1), v)
#define nx_agr16(a, v) (nx_agr16)(nx_ckg(a, 2), v)
#define nx_agr32(a, v) (nx_agr32)(nx_ckg(a, 4), v)
#define nx_agr64(a, v) (nx_agr64)(nx_ckg(a, 8), v)
#define nx_pil8(a) (nx_pil8)(nx_ckl(a, 1))
#define nx_pil16(a) (nx_pil16)(nx_ckl(a, 2))
#define nx_pil32(a) (nx_pil32)(nx_ckl(a, 4))
#define nx_pil64(a) (nx_pil64)(nx_ckl(a, 8))
#define nx_q_le(a) (nx_q_le)((uint32_t)nx_ckl(a, 16))
#define nx_q_gr(a, q) (nx_q_gr)((uint32_t)nx_ckg(a, 16), q)
#define nx_lvlx(d, a) (nx_lvlx)(d, nx_ckl(a, 1))
#define nx_lvrx(d, a) (nx_lvrx)(d, nx_ckl(a, 1))
#undef VM_RAW_LD
#undef VM_RAW_ST
#define VM_RAW_LD(T, ea) nx_cru_le_##T((uint32_t)nx_ckl((uint32_t)(ea), sizeof(T)))
#define VM_RAW_ST(T, ea, v) nx_cru_gr_##T((uint32_t)nx_ckg((uint32_t)(ea), sizeof(T)), (v))
