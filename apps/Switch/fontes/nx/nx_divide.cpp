// Divisao do quadro do jogo em dois nucleos: a linha principal atualiza o quadro seguinte enquanto a auxiliar executa a lista de desenho e troca a tela.
// O jogo ja' protege os objetos da lista com contagem de uso (func_00294EA4 / func_00295168); so' o comando 71 (textura por endereco) aponta para memoria
// sem essa protecao, entao a descricao (24 bytes) e' copiada antes. Conferido com nx_ck.c. NX_DIV=0 desliga.
#define u128 nx_u128      // ps3types.h tem outro u128
#define s128 nx_s128
#include <switch.h>
#undef u128
#undef s128
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../ps3recomp/runtime/ppu/ppu_context.h"
#define ENTRADA 0x0D1F1DE0u
#define NT 1024
typedef void (*chama_t)(void*);
extern "C" {
extern uint8_t* vm_base; int64_t sys_ppu_thread_create(ppu_context*);
int nx_div_tex_liga;
static Mutex s_m; static CondVar s_cv;   // LEvent da libnx com autoclear volta na hora sem limpar o sinal: a espera virava laco ocupado
static void avisa(u32* p, u32 v) { mutexLock(&s_m); __atomic_store_n(p, v, __ATOMIC_RELEASE); condvarWakeAll(&s_cv); mutexUnlock(&s_m); }
static void espera_mudar(u32* p, u32 v) { mutexLock(&s_m); while (__atomic_load_n(p, __ATOMIC_ACQUIRE) == v) condvarWait(&s_cv, &s_m); mutexUnlock(&s_m); }
static void espera_ser(u32* p, u32 v) { if (__atomic_load_n(p, __ATOMIC_ACQUIRE) == v) return; mutexLock(&s_m); while (__atomic_load_n(p, __ATOMIC_ACQUIRE) != v) condvarWait(&s_cv, &s_m); mutexUnlock(&s_m); }
 static u32 s_ped, s_feito, s_tk[2]; static int s_modo = -1; static chama_t s_chama;
static struct { u64 r[11], ctr; double f[5]; } s_t[2]; static u32 s_area; static u64 s_tid;
static struct { u32 p, ger, copia; } s_h[NT * 2]; static u32 s_ger, s_nt; static u64 s_espera, s_aux, s_varre, s_n, s_t0; static u32 s_direto; static u64 s_fimj, s_cj, s_auxk[2];   // fim da junta; junta->envio; tempos da execucao e da troca
static inline u32 le(u32 a) { return __builtin_bswap32(*(u32*)(vm_base + a)); }
void nx_divide_linha(ppu_context* c)        // corpo da linha auxiliar (ppu_thread_entry_trampoline)
{
    const u64 sp = c->gpr[1]; s_tid = c->thread_id; avisa(&s_area, (u32)((sp & ~0xFFFull) - 0xF0000));
    for (;;) {
        espera_mudar(&s_ped, s_feito); const u32 k = s_feito & 1; const u64 t = armGetSystemTick();
        for (int i = 2; i < 11; i++) c->gpr[i] = s_t[k].r[i];
        for (int i = 1; i < 5; i++) c->fpr[i] = s_t[k].f[i];
        c->gpr[1] = sp; c->ctr = s_t[k].ctr; c->lr = 0; s_chama(c);
        { const u64 d = armGetSystemTick() - t; s_aux += d; s_auxk[s_tk[k]] += d; } avisa(&s_feito, s_feito + 1);
    }
}
static u32 s_qt; void nx_div_quadros(u32* q) { *q = s_qt; }
int nx_div_ativo(void) { return s_modo > 0; }
void nx_div_junta(void)                     // a principal espera a auxiliar acabar o quadro anterior
{
    s_qt++; if (s_modo <= 0) return; const u64 t = armGetSystemTick(); espera_ser(&s_feito, s_ped);
    const u64 a = armGetSystemTick(); s_espera += a - t; s_n++; nx_div_tex_liga = 0; s_fimj = a;
    if (armTicksToNs(a - s_t0) < 5000000000ull) return; const double q = 1e6 * (s_n ? s_n : 1);
    fprintf(stderr, "[div] por quadro: auxiliar %.1f ms, principal esperou %.1f ms, varredura %.2f ms, %u texturas, %u quadros direto | execucao %.1f, troca %.1f, da junta ao envio %.1f\n", armTicksToNs(s_aux) / q, armTicksToNs(s_espera) / q, armTicksToNs(s_varre) / q, s_nt, s_direto, armTicksToNs(s_auxk[0]) / q, armTicksToNs(s_auxk[1]) / q, armTicksToNs(s_cj) / q);
    s_t0 = a; s_auxk[0] = s_auxk[1] = s_cj = 0; s_aux = s_espera = s_varre = s_n = 0;
}
static int varre(u32 l)                     // copia as descricoes de textura da lista; 0 = nao coube
{
    const u32 base = le(l + 8), z = le(l + 0x14); s_nt = 0; if (++s_ger == 0) { memset(s_h, 0, sizeof s_h); s_ger = 1; }
    for (u32 i = le(l + 0x10); i != z; i += 8) for (u32 c = base + le(i + 4) * 4, w; (w = le(c)) != 0x10000u; c += (w & 0xFFFF) * 4) {
        if (!(w & 0xFFFF)) return 0; if (w >> 16 != 71) continue; const u32 p = le(c + 8); if (!p) continue;
        u32 k = (p >> 2) * 2654435761u >> 21; while (s_h[k].ger == s_ger && s_h[k].p != p) k = (k + 1) % (NT * 2);
        if (s_h[k].ger == s_ger) continue; if (s_nt == NT) return 0;
        s_h[k].p = p; s_h[k].ger = s_ger; s_h[k].copia = s_area + 32 * s_nt++; memcpy(vm_base + s_h[k].copia, vm_base + p, 24);
    }
    return 1;
}
u32 nx_div_tex(ppu_context* c, u32 p)       // func_0029899C: na auxiliar, le a copia
{
    if (c->thread_id != s_tid) return p; u32 k = (p >> 2) * 2654435761u >> 21; for (; s_h[k].ger == s_ger; k = (k + 1) % (NT * 2)) if (s_h[k].p == p) return s_h[k].copia; return p;
}
static void manda(ppu_context* c, u32 tipo)
{
    const u32 k = s_ped & 1; for (int i = 2; i < 11; i++) s_t[k].r[i] = c->gpr[i]; for (int i = 1; i < 5; i++) s_t[k].f[i] = c->fpr[i]; s_t[k].ctr = c->ctr;
    s_tk[k] = tipo; avisa(&s_ped, s_ped + 1);
}
extern volatile int nx_reabre_ja; void ps3_reiniciar_jogo(void);
int nx_div_exec(ppu_context* c, chama_t f)  // 1 = foi para a auxiliar
{
    if (nx_reabre_ja) { nx_reabre_ja = 0; ps3_reiniciar_jogo(); }      // [dk53] so' para teste (NX_REABRE_EM)
    if (s_modo < 0) {
        const char* e = getenv("NX_DIV"); s_modo = !e || atoi(e); s_chama = f; s_t0 = armGetSystemTick();
        if (s_modo) { static ppu_context t; t = *c; memset(&t.gpr[3], 0, 8 * 8); t.gpr[4] = ENTRADA; t.gpr[6] = 1000; t.gpr[7] = 0x100000; const long long r = sys_ppu_thread_create(&t);
            if (r) s_modo = 0; else espera_mudar(&s_area, 0); }
        fprintf(stderr, "[div] envio da cena em outro nucleo: %s\n", s_modo ? "sim" : "nao");
    }
    if (!s_modo) return 0;
    const u64 t = armGetSystemTick(); const int ok = varre((u32)c->gpr[4]); s_varre += armGetSystemTick() - t; if (!ok) { s_direto++; return 0; }
    nx_div_tex_liga = 1; manda(c, 0); s_cj += armGetSystemTick() - s_fimj; return 1;
}
int nx_div_troca(ppu_context* c) { if (s_modo <= 0) return 0; if (!nx_div_tex_liga) return 0; manda(c, 1); return 1; }
}
