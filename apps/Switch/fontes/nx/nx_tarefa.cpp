// Tarefas do quadro do jogo (func_00474D90 chama uma por vez). NX_TAREFA=1: ordem, tempo e numero de chamadas de cada uma em tarefas.txt, a cada 5 s.
#define u128 nx_u128
#define s128 nx_s128
#include <switch.h>
#undef u128
#undef s128
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../ps3recomp/runtime/ppu/ppu_context.h"
extern "C" {
void nx_div_quadros(u32*);
static struct { u32 alvo, n, ordem; u64 t; } s_a[512]; static u32 s_na; static int s_on = -1; static u64 s_t0; static u32 s_q0, s_seq, s_quadro;
int nx_tarefa(ppu_context* c, void (*chama)(ppu_context*))
{
    if (s_on < 0) { const char* e = getenv("NX_TAREFA"); s_on = e && *e == '1'; }
    if (!s_on) return 0;
    u32 q; nx_div_quadros(&q); if (q != s_quadro) { s_quadro = q; s_seq = 0; }
    const u32 alvo = (u32)c->ctr, seq = s_seq++; const u64 t = armGetSystemTick(); chama(c); const u64 d = armGetSystemTick() - t;
    u32 k = 0; while (k < s_na && s_a[k].alvo != alvo) k++; if (k == s_na && s_na < 512) { s_a[s_na++].alvo = alvo; }
    if (k < 512) { s_a[k].n++; s_a[k].t += d; s_a[k].ordem += seq; }
    if (seq == 0 && armTicksToNs(t - s_t0) > 5000000000ull) {
        FILE* o = fopen("tarefas.txt", "ab"); const double n = q - s_q0 ? q - s_q0 : 1; if (o) { fprintf(o, "# %.0f quadros em %.2f s\n", n, armTicksToNs(t - s_t0) / 1e9);
        for (u32 i = 0; i < s_na; i++) if (s_a[i].n) fprintf(o, "%08x %.2f %.3f %.1f\n", s_a[i].alvo, s_a[i].n / n, armTicksToNs(s_a[i].t) / 1e6 / n, (double)s_a[i].ordem / s_a[i].n); fclose(o); }
        for (u32 i = 0; i < s_na; i++) s_a[i].n = s_a[i].ordem = 0, s_a[i].t = 0; s_t0 = t; s_q0 = q;
    }
    return 1;
}
}
