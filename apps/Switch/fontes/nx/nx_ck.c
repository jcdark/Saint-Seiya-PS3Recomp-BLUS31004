/* Verificador de divisao (so' com -DNX_CHK no codigo do jogo). Fase 1 = o trecho que iria para outro nucleo; fase 2 = o que passaria a rodar ao mesmo tempo.
 * Conflito = a fase 2 escreve palavra que a 1 leu ou escreveu, ou le palavra que a 1 escreveu. Sai em ck.txt a cada 5 s: tipo, funcao da fase 2, funcao da fase 1, vezes, ultimo endereco. */
#include <switch.h>
#include <malloc.h>
#include <stdio.h>
#include <string.h>
#define NCK 32768
int nx_ck_fase; static u32* s_sm[2048]; static u32 s_ep = 1, s_sp, s_pares; static void* s_eu; extern char _start[];
static struct { u32 b, a, t, n, ea; } s_c[NCK]; static u64 s_t0, s_ac[3], s_fora;
__attribute__((preserve_most, noinline)) void nx_ck(u32 ea, u32 nw)
{
    if (armGetTls() != s_eu || (ea < s_sp && ea >= s_sp - 0x100000)) return;      /* a pilha de cada linha e' so' dela */
    const u32 pc = (u32)(((u64)__builtin_return_address(0) - (u64)_start) >> 4), n = nw & 255, w = nw >> 8; s_ac[nx_ck_fase]++;
    for (u32 e = ea & ~3u; e < ea + n; e += 4) {
        u32** b = &s_sm[e >> 21]; if (!*b) { if (nx_ck_fase == 2) continue; if (!(*b = memalign(0x1000, 0x200000))) { s_fora++; continue; } memset(*b, 0, 0x200000); }
        u32* p = *b + ((e & 0x1FFFFF) >> 2); const int vale = (*p >> 26) == s_ep; 
        if (nx_ck_fase == 1) { if (!vale || (w && !(*p >> 25 & 1))) *p = s_ep << 26 | w << 25 | (pc & 0x1FFFFFF); continue; }
        if (!vale || (!w && !(*p >> 25 & 1))) continue;
        const u32 a = *p & 0x1FFFFFF, t = w << 1 | (*p >> 25 & 1); u32 k = (pc * 2654435761u ^ a * 40503u ^ t) % NCK;
        for (int q = 0; q < 64; q++, k = (k + 1) % NCK) if (!s_c[k].n || (s_c[k].b == pc && s_c[k].a == a && s_c[k].t == t)) { s_c[k].b = pc; s_c[k].a = a; s_c[k].t = t; s_c[k].ea = e; s_c[k].n++; break; }
    }
}
void nx_ck_marca(int f, u32 sp)
{
    if (f == 1) { s_eu = armGetTls(); s_sp = sp; s_pares++; if (++s_ep == 63) { s_ep = 1; for (int i = 0; i < 2048; i++) if (s_sm[i]) memset(s_sm[i], 0, 0x200000); } }
    if (f && armGetTls() != s_eu) return;
    if (f == 3) f = 1;      /* segue na mesma rodada */
    nx_ck_fase = f; const u64 t = armGetSystemTick(); if (f || armTicksToNs(t - s_t0) < 5000000000ull) return; s_t0 = t;
    FILE* o = fopen("ck.txt", "wb"); if (!o) return; fprintf(o, "# %u quadros, %llu e %llu acessos, sem memoria %llu\n", s_pares, (unsigned long long)s_ac[1], (unsigned long long)s_ac[2], (unsigned long long)s_fora);
    for (int k = 0; k < NCK; k++) if (s_c[k].n) fprintf(o, "%u %x %x %u %08x\n", s_c[k].t, s_c[k].b << 4, s_c[k].a << 4, s_c[k].n, s_c[k].ea); fclose(o);
}
