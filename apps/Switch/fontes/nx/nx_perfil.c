/* Medidor de desempenho: NX_PERFIL=<ms> no ambiente.txt. A cada N ms olha onde cada linha esta' e, a cada 10 s,
 * grava perfil_NNN.txt (linha, tempo de CPU e enderecos relativos ao programa). Leitura: ferramentas/perfil_v1.py */
#include <switch.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NT 96
#define NH 65536
static struct { Handle h; void* f; u64 tick; } s_t[NT]; static int s_n; static Mutex s_m;
static struct { u32 linha, n; u64 pc, lr; } *s_h; static FILE* s_pil; static FILE* s_esp;    /* NX_ESPERA=1: espera.txt */
extern char _start[];
void nx_perfil_linha(Handle h, void* f) { mutexLock(&s_m); int i; for (i = 0; i < s_n; i++) if (s_t[i].h == h) break; if (i < NT) { s_t[i].h = h; s_t[i].f = f; s_t[i].tick = 0; if (i == s_n) s_n++; } mutexUnlock(&s_m); }
void nx_perfil_para(void)      /* [dk31] para todas as linhas criadas, menos a atual */
{
    const Handle eu = threadGetCurHandle();
    for (int i = 0; i < s_n; i++) if (s_t[i].h != eu) svcSetThreadActivity(s_t[i].h, ThreadActivity_Paused);
}
static void mede(void* a)
{
    const u64 passo = (u64)(uintptr_t)a * 1000000ull; u64 t0 = armGetSystemTick(); int arq = 0; const Handle eu = threadGetCurHandle();
    for (;;) {
        svcSleepThread(passo);
        mutexLock(&s_m);
        for (int i = 0; i < s_n; i++) {
            if (s_t[i].h == eu || R_FAILED(svcSetThreadActivity(s_t[i].h, ThreadActivity_Paused))) continue;
            ThreadContext c; const Result r = svcGetThreadContext3(&c, s_t[i].h);
            /* [dk47e] pilha.bin: quem chamou quem na linha principal, lida com ela parada. Registro = quantidade e enderecos, u32 (pc, lr, retornos). shortcut: teto de 60 MB, subir se faltar tempo de jogo */
            static u32 pil[66], gr; u32 np = 0;
            static int alvo = -1; if (alvo < 0) { const char* q = getenv("NX_PILHA_LINHA"); alvo = q ? atoi(q) : 0; }
            if (i == alvo && s_pil && R_SUCCEEDED(r) && gr < 15000000) {
                pil[1] = (u32)(c.pc.x - (u64)_start); pil[2] = (u32)(c.lr - (u64)_start); np = 2; MemoryInfo mi; u32 pi; u64 q = c.fp;
                if (R_SUCCEEDED(svcQueryMemory(&mi, &pi, q)) && (mi.perm & Perm_R)) while (np < 65 && !(q & 7) && q >= mi.addr && q + 16 <= mi.addr + mi.size) { const u64 w = ((const u64*)q)[0]; pil[++np] = (u32)(((const u64*)q)[1] - (u64)_start); if (w <= q) break; q = w; }
                pil[0] = np;
            }
            svcSetThreadActivity(s_t[i].h, ThreadActivity_Runnable); if (np) { fwrite(pil, 4, np + 1, s_pil); gr += np + 1; }
            if (R_FAILED(r)) continue;
            if (i == 0 && s_esp) {      /* linha principal parada no sistema: quem chamou (corrente de quadros x29) */
                u32 ins; const u64 p0 = c.pc.x - 4; ins = *(volatile u32*)p0; static u32 ng;
                if ((ins & 0xFFE0001F) == 0xD4000001 && ng < 6000) { ng++; fprintf(s_esp, "E"); u64 q = c.fp; for (int z = 0; z < 14 && q > 0x1000 && !(q & 7); z++) { MemoryInfo mi; u32 pi; if (!z && (R_FAILED(svcQueryMemory(&mi, &pi, q)) || !(mi.perm & Perm_R))) break; u64 v = ((u64*)q)[1], w = ((u64*)q)[0]; fprintf(s_esp, " %llx", (unsigned long long)(v - (u64)_start)); if (w <= q || w - q > 0x100000) break; q = w; } fprintf(s_esp, "\n"); }
            }
            const u64 pc = c.pc.x - (u64)_start, lr = c.lr - (u64)_start; u32 k = (u32)((pc * 2654435761u) ^ (lr >> 2) * 97 ^ i * 7919u) % NH;
            for (int q = 0; q < 64; q++, k = (k + 1) % NH) if (!s_h[k].n || (s_h[k].linha == (u32)i && s_h[k].pc == pc && s_h[k].lr == lr)) { s_h[k].linha = i; s_h[k].pc = pc; s_h[k].lr = lr; s_h[k].n++; break; }
        }
        mutexUnlock(&s_m);
        const u64 ag = armGetSystemTick(); if (armTicksToNs(ag - t0) < 10000000000ull) continue;
        char nome[40]; snprintf(nome, sizeof nome, "perfil_%03d.txt", arq++ % 1000); FILE* f = fopen(nome, "wb");
        if (f) {
            for (int i = 0; i < s_n; i++) { u64 t = 0; svcGetInfo(&t, InfoType_ThreadTickCount, s_t[i].h, -1); fprintf(f, "T %d %llx %.1f\n", i, (unsigned long long)((u64)s_t[i].f - (u64)_start), 100.0 * (double)(t - s_t[i].tick) / (double)(ag - t0)); s_t[i].tick = t; }
            for (u32 k = 0; k < NH; k++) if (s_h[k].n) fprintf(f, "%u %llx %llx %u\n", s_h[k].linha, (unsigned long long)s_h[k].pc, (unsigned long long)s_h[k].lr, s_h[k].n);
            fclose(f);
        }
        if (s_esp) fflush(s_esp); if (s_pil) fflush(s_pil);
        memset(s_h, 0, sizeof *s_h * NH); t0 = armGetSystemTick();
    }
}
void nx_perfil_inicia(void)
{
    const char* e = getenv("NX_PERFIL"); if (!e || atoi(e) <= 0) return;
    s_h = calloc(NH, sizeof *s_h); { const char* q = getenv("NX_ESPERA"); if (q && *q == '1') s_esp = fopen("espera.txt", "wb"); } if ((s_pil = fopen("pilha.bin", "wb"))) setvbuf(s_pil, NULL, _IOFBF, 0x10000); static Thread t; nx_perfil_linha(threadGetCurHandle(), NULL);
    if (R_SUCCEEDED(threadCreate(&t, mede, (void*)(uintptr_t)atoi(e), NULL, 0x20000, 0x2C, 2))) threadStart(&t);
}
