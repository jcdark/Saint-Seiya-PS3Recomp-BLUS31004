/* Camada do sistema para o Switch (libnx): memoria do jogo, linhas, sinais, registro e opcoes. */
#include <switch.h>
#include <errno.h>
#include <malloc.h>
#include <pthread.h>
#include <semaphore.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/ucontext.h>
#include <time.h>
#include <unistd.h>
#include <dlfcn.h>
#include "nx_host.h"
#undef sem_t

/* ---- memoria ---------------------------------------------------------- */
#define G4      0x100000000ull
#define JANELA  (G4 + 0x10000ull)
#define BLOCO   0x200000ull                 /* 2 MB por bloco comprometido */
#define NBLOCOS (G4 / BLOCO + 1)
static struct { Handle h; uint64_t b, n; } s_obj[16]; static int s_nobj, s_presos;      /* [dk53] para soltar antes de reabrir; s_presos: sem como soltar */
static uint8_t* s_jan; static uint8_t s_ok[NBLOCOS]; static Mutex s_mm; static uint64_t s_total;

uint8_t* nx_janela(void)
{
    mutexLock(&s_mm);
    if (!s_jan) {
        virtmemLock();
        uint8_t* p = (uint8_t*)virtmemFindCodeMemory(G4 * 2 + BLOCO, 0x1000);
        if (p) { virtmemAddReservation(p, G4 * 2 + BLOCO); s_jan = (uint8_t*)(((uint64_t)p + G4 - 1) & ~(G4 - 1)); }
        virtmemUnlock();
    }
    mutexUnlock(&s_mm);
    return s_jan;
}

/* [dk28] A calloc da newlib confia que memoria nova do heap vem zerada; nao vem (sobra do hbmenu, ou devolvida e pega de novo). memalign, e nao malloc: o GCC
 * trocaria malloc + memset por uma chamada a esta mesma funcao. */
void* calloc(size_t a, size_t b)
{
    size_t n; if (__builtin_mul_overflow(a, b, &n)) { errno = ENOMEM; return NULL; }
    void* p = memalign(16, n ? n : 1); if (p) memset(p, 0, n);
    return p;
}

/* Mapeia os blocos [b, b+n) de uma vez: memoria do heap vista tambem dentro da janela. */
static volatile int s_fundo; static void reg_grava(void); static void reg_direto(void); static void mede_memoria(void);
static int s_mudo;                                      /* dentro de uma excecao nao se escreve no registro */
static int mapeia(uint64_t b, uint64_t n)
{
    /* [dk41] Alinhado a 2 MB dos dois lados, o sistema usa paginas de 2 MB; alinhado so' a 4 KB, usava 4 KB e o processador perdia tempo achando cada uma. */
    const char* pg = getenv("NX_PAG2M"); uint8_t* src = !pg || *pg != '0' ? (uint8_t*)memalign(BLOCO, n * BLOCO) : NULL;      /* [dk42] medido no console: 174 ns contra 235 ns por leitura ao acaso; NX_PAG2M=0 volta */
    if (!src) src = (uint8_t*)memalign(0x1000, n * BLOCO);
    if (!src) return -1;
    Handle h = 0;
    Result r = svcCreateCodeMemory(&h, src, n * BLOCO);
    if (R_SUCCEEDED(r)) r = svcControlCodeMemory(h, CodeMapOperation_MapOwner, s_jan + b * BLOCO, n * BLOCO, Perm_Rw);
    /* [dk47] o sistema enche o objeto com 0xFF ao criar; o jogo conta com zero, como no PC. Por isso so' se zera aqui, pela janela. */
    if (R_SUCCEEDED(r)) memset(s_jan + b * BLOCO, 0, n * BLOCO);
    if (R_SUCCEEDED(r) && s_nobj < 9) { s_obj[s_nobj].h = h; s_obj[s_nobj].b = b; s_obj[s_nobj++].n = n; } else if (R_SUCCEEDED(r)) s_presos++;
    if (s_mudo) { if (h && (R_FAILED(r) || s_presos)) svcCloseHandle(h);      /* sao poucos objetos no sistema todo; o mapeamento continua */
        if (R_FAILED(r)) return -1; __atomic_store_n(&s_ok[b], 1, __ATOMIC_RELEASE); s_total += BLOCO; return 0; }
    if (R_FAILED(r)) { fprintf(stderr, "[nx] mapear %llx+%llx falhou: %x\n", (unsigned long long)(b * BLOCO), (unsigned long long)(n * BLOCO), r); return -1; }
    memset(s_ok + b, 1, n); s_total += n * BLOCO;
    { static int k; fprintf(stderr, "[nx] objeto de memoria %d: %llx+%llx\n", ++k, (unsigned long long)(b * BLOCO), (unsigned long long)(n * BLOCO)); }
    return 0;
}
int nx_compromete(uint64_t ea, uint64_t n)
{
    if (!nx_janela() || !n) return -1;
    uint64_t b = ea / BLOCO, f = (ea + n + BLOCO - 1) / BLOCO; int rc = 0;
    if (f > NBLOCOS) f = NBLOCOS;
    mutexLock(&s_mm);
    while (b < f && !rc) {
        if (s_ok[b]) { b++; continue; }
        uint64_t e = b; while (e < f && !s_ok[e]) e++;
        rc = mapeia(b, e - b); b = e;
    }
    mutexUnlock(&s_mm);
    return rc;
}
static int na_janela(const void* a) { return s_jan && (uint8_t*)a >= s_jan && (uint8_t*)a < s_jan + G4 + BLOCO; }
/* [dk29] Chamada por nx_excecao.S com a instrucao parada (o sistema so' deixa uma linha por vez aqui). 0 = tentar de novo. Teto de 128 MB. */
#define NBUR 64
static struct { u64 ea, pc; } s_bur[NBUR]; static volatile int s_nbur; static u64 s_burult; static int s_burrep;
extern char _start[]; int nx_prova_buraco(void*);
int nx_buraco(u64 a, u64 pc)
{
    if (!na_janela((void*)a)) return 1;
    const u64 o = a - (u64)s_jan, b = o / BLOCO; int rc = 0;
    if (__atomic_load_n(&s_ok[b], __ATOMIC_ACQUIRE)) {      /* outra linha acabou de criar; se insistir no mesmo lugar, e' defeito mesmo */
        s_burrep = s_burult == a ? s_burrep + 1 : 0; s_burult = a; return s_burrep > 1000;
    }
    if (s_nbur >= NBUR) return 1;
    mutexLock(&s_mm);
    if (!s_ok[b]) { s_mudo = 1; rc = mapeia(b, 1); s_mudo = 0; }
    mutexUnlock(&s_mm);
    if (rc) return 1;
    s_bur[s_nbur].ea = o; s_bur[s_nbur].pc = pc - (u64)_start; s_nbur++; return 0;
}
/* [dk33] O jogo e' limitado pela CPU: 1785 MHz e' a velocidade que o proprio sistema usa em carregamentos (o normal e' 1020), sem baixar a placa de video como o modo
 * dele faz. O sistema volta ao normal ao encaixar na base ou acordar: por isso confere a cada segundo. NX_CPU_MHZ=0 desliga. */
static ClkrstSession s_clk; static int s_clk_ok = -1; static u32 s_clk_antes, s_clk_alvo;
static void clock_confere(void)
{
    if (s_clk_ok < 0) {
        const char* e = getenv("NX_CPU_MHZ"); s_clk_alvo = (e ? (u32)atoi(e) : 1785u) * 1000000u; s_clk_ok = 0;
        if (!s_clk_alvo || s_clk_alvo > 1785000000u) return;
        Result r = clkrstInitialize(); if (R_SUCCEEDED(r)) r = clkrstOpenSession(&s_clk, PcvModuleId_CpuBus, 3);
        if (R_SUCCEEDED(r)) r = clkrstGetClockRate(&s_clk, &s_clk_antes);
        if (R_FAILED(r)) { fprintf(stderr, "[nx] velocidade da CPU nao mudou: %x\n", r); return; }
        s_clk_ok = 1;
    }
    u32 v = 0; if (s_clk_ok != 1 || R_FAILED(clkrstGetClockRate(&s_clk, &v)) || v == s_clk_alvo) return;
    const Result r = clkrstSetClockRate(&s_clk, s_clk_alvo); u32 d = 0; clkrstGetClockRate(&s_clk, &d);
    static int k; if (k++ < 20) fprintf(stderr, "[nx] CPU: %u -> %u MHz (%x)\n", v / 1000000u, d / 1000000u, r);
}
static ClkrstSession s_emc; static int s_emc_ok = -1; static u32 s_emc_antes, s_emc_alvo;
static void memoria_confere(void)
{
    if (s_emc_ok < 0) {
        const char* e = getenv("NX_EMC_MHZ"); s_emc_alvo = (e ? (u32)atoi(e) : 1600u) * 1000000u; s_emc_ok = 0; if (!s_emc_alvo || s_emc_alvo > 1600000000u) return;
        Result r = clkrstOpenSession(&s_emc, PcvModuleId_EMC, 3); if (R_SUCCEEDED(r)) r = clkrstGetClockRate(&s_emc, &s_emc_antes);
        if (R_FAILED(r)) { fprintf(stderr, "[nx] velocidade da memoria nao mudou: %x\n", r); return; }
        s_emc_ok = 1; fprintf(stderr, "[nx] memoria: estava a %u MHz\n", s_emc_antes / 1000000u);
    }
    u32 v = 0; if (s_emc_ok != 1 || R_FAILED(clkrstGetClockRate(&s_emc, &v)) || v >= s_emc_alvo) return;
    const Result r = clkrstSetClockRate(&s_emc, s_emc_alvo); u32 d = 0; clkrstGetClockRate(&s_emc, &d);
    static int k; if (k++ < 20) fprintf(stderr, "[nx] memoria: %u -> %u MHz (%x)\n", v / 1000000u, d / 1000000u, r);
}
static ClkrstSession s_gpu; static int s_gpu_ok = -1; static u32 s_gpu_antes, s_gpu_alvo;
void nx_pgo_confere(void);     /* [dk46] nx_pgo.c */
static void placa_confere(void)     /* [dk44] fora da base o sistema deixa a placa em 307 a 460 MHz; aqui nunca menos de 460. NX_GPU_MHZ=0 desliga */
{
    if (s_gpu_ok < 0) {
        const char* e = getenv("NX_GPU_MHZ"); s_gpu_alvo = e ? (u32)atoi(e) * 1000000u : 460800000u; s_gpu_ok = 0; if (!s_gpu_alvo || s_gpu_alvo > 460800000u) return;
        Result r = clkrstOpenSession(&s_gpu, PcvModuleId_GPU, 3); if (R_SUCCEEDED(r)) r = clkrstGetClockRate(&s_gpu, &s_gpu_antes);
        if (R_FAILED(r)) { fprintf(stderr, "[nx] velocidade da placa de video nao lida: %x\n", r); return; }
        s_gpu_ok = 1; fprintf(stderr, "[nx] placa de video: estava a %u MHz\n", s_gpu_antes / 1000000u);
    }
    u32 v = 0; if (s_gpu_ok != 1 || R_FAILED(clkrstGetClockRate(&s_gpu, &v)) || v >= s_gpu_alvo) return;
    const Result r = clkrstSetClockRate(&s_gpu, s_gpu_alvo); u32 d = 0; clkrstGetClockRate(&s_gpu, &d);
    static int k; if (k++ < 20) fprintf(stderr, "[nx] placa de video: %u -> %u MHz (%x)\n", v / 1000000u, d / 1000000u, r);
}
static void clock_fecha(void) { if (s_gpu_ok == 1) clkrstCloseSession(&s_gpu); if (s_emc_ok == 1) clkrstCloseSession(&s_emc); if (s_clk_ok == 1) clkrstCloseSession(&s_clk); clkrstExit(); }
static void clock_volta(void) { if (s_gpu_ok == 1 && s_gpu_antes) clkrstSetClockRate(&s_gpu, s_gpu_antes); if (s_emc_ok == 1 && s_emc_antes) clkrstSetClockRate(&s_emc, s_emc_antes); if (s_clk_ok == 1 && s_clk_antes) clkrstSetClockRate(&s_clk, s_clk_antes); }
/* [dk41] Tempo de uma leitura ao acaso em 64 MB: na memoria do jogo e no heap comum (que ja' e' de 2 MB). Parecidos = as paginas grandes valeram. */
/* [dk47] Tudo que passa pelo cartao: [0] leitura, [1] escrita. */
static u64 s_fsb[2], s_fsn[2], s_fst[2];
static void fs_conta(int q, u64 n, u64 t) { __atomic_fetch_add(&s_fsb[q], n, __ATOMIC_RELAXED); __atomic_fetch_add(&s_fsn[q], 1, __ATOMIC_RELAXED); __atomic_fetch_add(&s_fst[q], armGetSystemTick() - t, __ATOMIC_RELAXED); }
Result __real_fsFileRead(FsFile*, s64, void*, u64, u32, u64*); Result __real_fsFileWrite(FsFile*, s64, const void*, u64, u32);
Result __wrap_fsFileRead(FsFile* f, s64 o, void* p, u64 n, u32 op, u64* l) { const u64 t = armGetSystemTick(); const Result r = __real_fsFileRead(f, o, p, n, op, l); fs_conta(0, R_SUCCEEDED(r) && l ? *l : 0, t); return r; }
Result __wrap_fsFileWrite(FsFile* f, s64 o, const void* p, u64 n, u32 op) { const u64 t = armGetSystemTick(); const Result r = __real_fsFileWrite(f, o, p, n, op); fs_conta(1, R_SUCCEEDED(r) ? n : 0, t); return r; }
static void recursos(void)      /* a cada 5 s; "ocupado" soma as linhas, pode passar do tempo real */
{
    static u64 b[2], n[2], t[2], q; u64 d[2][3]; const u64 a = armGetSystemTick();
    for (int i = 0; i < 2; i++) { const u64 x = s_fsb[i], y = s_fsn[i], z = s_fst[i]; d[i][0] = x - b[i]; d[i][1] = y - n[i]; d[i][2] = z - t[i]; b[i] = x; n[i] = y; t[i] = z; }
    u32 v[3] = { 0, 0, 0 }; if (s_clk_ok == 1) clkrstGetClockRate(&s_clk, &v[0]); if (s_emc_ok == 1) clkrstGetClockRate(&s_emc, &v[1]); if (s_gpu_ok == 1) clkrstGetClockRate(&s_gpu, &v[2]);
    const u64 m0 = armGetSystemTick(); const struct mallinfo m = mallinfo(); const u64 m1 = armGetSystemTick();
    if (q) fprintf(stderr, "[recursos] em %.1f s: cartao leu %.2f MB (%llu pedidos, %.0f ms), gravou %.2f MB (%llu pedidos, %.0f ms) | memoria em uso %u MB, pedida ao sistema %u MB, janela %llu MB | CPU %u, memoria %u, placa %u MHz | medir custou %.2f ms\n",
        armTicksToNs(a - q) / 1e9, d[0][0] / 1048576.0, (unsigned long long)d[0][1], armTicksToNs(d[0][2]) / 1e6, d[1][0] / 1048576.0, (unsigned long long)d[1][1], armTicksToNs(d[1][2]) / 1e6,
        (unsigned)((size_t)(unsigned)m.uordblks >> 20), (unsigned)((size_t)(unsigned)m.arena >> 20), (unsigned long long)(s_total >> 20), v[0] / 1000000u, v[1] / 1000000u, v[2] / 1000000u, armTicksToNs(m1 - m0) / 1e6);
    q = a;
}
static double gbs(u64 n, u64 t) { return (double)n / (double)armTicksToNs(armGetSystemTick() - t); }
static void mede_faixas_seguidas(uint8_t* h)      /* 64 MB: 32 de origem, 32 de destino; um nucleo so' */
{
    const u64 N = 0x2000000; u64 t = armGetSystemTick(); u64 s = 0; for (const u64* p = (const u64*)h; p < (const u64*)(h + N); p += 8) s += p[0] + p[1] + p[2] + p[3] + p[4] + p[5] + p[6] + p[7]; const double l = gbs(N, t); *(volatile u64*)h = s;
    t = armGetSystemTick(); memset(h + N, 2, N); __asm__ volatile("" ::: "memory"); /* sem isto o compilador tira a gravacao */ const double g = gbs(N, t); t = armGetSystemTick(); memcpy(h + N, h, N); const double c = gbs(N, t);
    fprintf(stderr, "[nx] memoria seguida, um nucleo: leu %.1f GB/s, gravou %.1f GB/s, copiou %.1f GB/s\n", l, g, c);
}
static double mede_faixa(const uint8_t* p) { u32 x = 12345, s = 0; const u64 t = armGetSystemTick(); for (int i = 0; i < 100000; i++) { x = x * 1664525u + 1013904223u + s; s = *(volatile const u32*)(p + ((x >> 6) & 0x3FFFFFCu)) & 1; } return armTicksToNs(armGetSystemTick() - t) / 100000.0; }
static void mede_memoria(void)
{
    uint8_t* h = (uint8_t*)memalign(BLOCO, 0x4000000); if (!h) return; memset(h, 1, 0x4000000);
    const double a = mede_faixa(s_jan + 0x4000000), b = mede_faixa(h), c = mede_faixa(s_jan + 0x8000000), d = mede_faixa(h); mede_faixas_seguidas(h); free(h);
    fprintf(stderr, "[nx] leitura ao acaso: memoria do jogo %.0f e %.0f ns, heap %.0f e %.0f ns\n", a, c, b, d);
}
/* A cada segundo: conta os pedacos criados; a cada 5 manda o registro para o cartao, para nao se perder se o aparelho reiniciar. */
extern volatile int nx_reabre_ja;
static void vigia(void* x)
{
    for (int k = 0;; svcSleepThread(1000000000ull)) {
        for (; k < s_nbur; k++) fprintf(stderr, "[nx] pedaco vazio criado %d: jogo %llx, codigo +%llx\n", k + 1, (unsigned long long)s_bur[k].ea, (unsigned long long)s_bur[k].pc);
        if (!s_fundo) s_fundo = 1; reg_grava(); clock_confere(); memoria_confere(); placa_confere(); nx_pgo_confere(); { static int q; if (++q % 5 == 0) { recursos(); fflush(stderr); fsync(fileno(stderr)); } }
        { static int seg; const char* e = getenv("NX_FIM"); if (e && ++seg == atoi(e)) exit(0); }
        { static int seg; const char* e = getenv("NX_REABRE_EM"); if (e && ++seg == atoi(e)) nx_reabre_ja = 1; }      /* so' para teste */
    }
}
void nx_vigia_inicia(void)
{
    static int foi; if (foi++ || !s_jan) return;
    const int r = nx_prova_buraco(s_jan + 0xF0000000ull); fprintf(stderr, "[nx] prova de pedaco vazio: %s (%x), %d criados (0 = o sistema nao avisou, caso do emulador)\n", r ? "FALHOU" : "ok", r, s_nbur);
    mede_memoria(); static Thread t; if (R_SUCCEEDED(threadCreate(&t, vigia, 0, 0, 0x8000, 0x3B, -2))) threadStart(&t);
}
void nx_memoria(const char* onde)
{
    u64 t = 0, u = 0; svcGetInfo(&t, InfoType_TotalMemorySize, CUR_PROCESS_HANDLE, 0); svcGetInfo(&u, InfoType_UsedMemorySize, CUR_PROCESS_HANDLE, 0);
    struct mallinfo m = mallinfo();
    fprintf(stderr, "[nx] memoria (%s): processo %llu MB, janela do jogo %llu MB, heap em uso %llu MB\n", onde, (unsigned long long)(t >> 20), (unsigned long long)(s_total >> 20), (unsigned long long)((size_t)m.uordblks >> 20));
}
void* mmap(void* a, size_t n, int prot, int flags, int fd, off_t off)
{
    if (n >= G4) return nx_janela() ? s_jan : MAP_FAILED;
    if (a) { errno = ENOMEM; return MAP_FAILED; }
    void* p = memalign(0x1000, (n + 0xFFF) & ~0xFFFull);
    if (!p) { errno = ENOMEM; return MAP_FAILED; }
    memset(p, 0, n); return p;
}
int munmap(void* a, size_t n) { if (!na_janela(a) && n < G4) free(a); return 0; }
int mprotect(void* a, size_t n, int prot)
{
    if (!na_janela(a) || !(prot & PROT_WRITE)) return 0;
    if (nx_compromete((uint64_t)((uint8_t*)a - s_jan), n)) { errno = ENOMEM; return -1; }
    return 0;
}
int madvise(void* a, size_t n, int adv) { return 0; }
long sysconf(int k)
{
    if (k == _SC_PAGESIZE) return 0x1000;
    if (k == _SC_NPROCESSORS_ONLN || k == _SC_NPROCESSORS_CONF) return 3;
    return -1;
}

/* ---- linhas ------------------------------------------------------------
 * O clang usa TPIDR_EL0 para as variaveis de linha e o GCC chama __aarch64_read_tp; aqui os dois
 * passam a ver o mesmo endereco. Toda linha nasce liberada nos nucleos 0-2 e com prioridade 0x3B,
 * a unica em que o sistema alterna linhas iguais por tempo. */
extern void* __aarch64_read_tp(void);
typedef struct { ThreadFunc f; void* a; } entrada;
#define NLIN 256
static struct { Handle h; void* mem, * esp; size_t n; } s_lin[NLIN]; static Mutex s_linm; static int s_linfora;      /* [dk53] linhas vivas */
static void liga_tp(void) { __asm__ volatile("msr tpidr_el0, %0" :: "r"(__aarch64_read_tp())); }
static void comeca(void* p) { entrada e = *(entrada*)p; free(p); liga_tp(); e.f(e.a); }
void nx_prova_vmx(void); void nx_perfil_linha(Handle h, void* f); void nx_perfil_inicia(void);
Result __real_threadCreate(Thread*, ThreadFunc, void*, void*, size_t, int, int);
Result __wrap_threadCreate(Thread* t, ThreadFunc f, void* a, void* pilha, size_t n, int prio, int cpu)
{
    static u32 roda; entrada* e = (entrada*)malloc(sizeof *e); if (!e) return MAKERESULT(Module_Libnx, LibnxError_OutOfMemory);
    e->f = f; e->a = a;
    if (!pilha && n > 0x400000) n = 0x400000;     /* a pilha e' memoria de verdade: teto de 4 MB */
    if (!pilha && n < 0x40000) n = 0x40000;
    if (cpu < 0) prio = 0x3B;
    const int nuc = cpu < 0 ? (int)(__atomic_fetch_add(&roda, 1, __ATOMIC_RELAXED) % 3) : cpu;
    Result r = __real_threadCreate(t, comeca, e, pilha, n, prio, nuc);
    if (R_FAILED(r)) { fprintf(stderr, "[nx] linha nao criada: %x (pilha %zu KB)\n", r, n >> 10); free(e); return r; }
    if (cpu < 0) svcSetThreadCoreMask(t->handle, nuc, 7);
    nx_perfil_linha(t->handle, (void*)f);
    mutexLock(&s_linm); int i = 0; while (i < NLIN && s_lin[i].h) i++;
    if (i < NLIN) { s_lin[i].h = t->handle; s_lin[i].mem = t->stack_mem; s_lin[i].esp = t->stack_mirror; s_lin[i].n = t->stack_sz; } else s_linfora++;
    mutexUnlock(&s_linm); return r;
}
Result __real_threadClose(Thread*);
Result __wrap_threadClose(Thread* t)
{
    const Handle h = t->handle; const Result r = __real_threadClose(t);
    if (R_SUCCEEDED(r)) { mutexLock(&s_linm); for (int i = 0; i < NLIN; i++) if (s_lin[i].h == h) { memset(&s_lin[i], 0, sizeof s_lin[i]); break; } mutexUnlock(&s_linm); }
    return r;
}

void ThreadLimites_nx(unsigned long* a, unsigned long* b)
{
    Thread* t = threadGetSelf(); *a = t ? (unsigned long)t->stack_mirror : 0; *b = t ? *a + t->stack_sz : 0;
}

/* ---- semaforos e o que falta do pthread ------------------------------- */
int pthread_mutex_timedlock(pthread_mutex_t* m, const struct timespec* t)
{
    for (;;) {
        int r = pthread_mutex_trylock(m); if (r != EBUSY) return r;
        struct timespec n; clock_gettime(CLOCK_REALTIME, &n);
        if (n.tv_sec > t->tv_sec || (n.tv_sec == t->tv_sec && n.tv_nsec >= t->tv_nsec)) return ETIMEDOUT;
        svcSleepThread(200000);
    }
}
int pthread_kill(pthread_t t, int s) { return ENOSYS; }
int nx_sigaction(int s, const struct nx_sigaction* n, struct nx_sigaction* v) { if (v) memset(v, 0, sizeof *v); return s >= 27 ? -1 : 0; }
time_t timegm(struct tm* t)
{
    int y = t->tm_year + 1900, m = t->tm_mon + 1; y -= m <= 2;
    long e = (y >= 0 ? y : y - 399) / 400; unsigned a = (unsigned)(y - e * 400), d = (153u * (m + (m > 2 ? -3 : 9)) + 2) / 5 + t->tm_mday - 1;
    return (time_t)((e * 146097 + (long)(a * 365 + a / 4 - a / 100 + d) - 719468) * 86400 + t->tm_hour * 3600 + t->tm_min * 60 + t->tm_sec);
}

/* ---- fibras (cellFiber) ------------------------------------------------ */
extern void nx_fibra_entra(void);
void nx_fibra_corpo(ucontext_t* u) { u->fn(); if (u->uc_link) setcontext(u->uc_link); for (;;) svcSleepThread(1000000000ll); }
int getcontext(ucontext_t* u) { memset(u, 0, sizeof *u); return 0; }
void makecontext(ucontext_t* u, void (*fn)(void), int argc, ...)
{
    u->fn = fn; u->r[0] = (uint64_t)u; u->r[11] = (uint64_t)nx_fibra_entra;
    u->sp = ((uint64_t)u->uc_stack.ss_sp + u->uc_stack.ss_size) & ~15ull;
}

/* ---- bibliotecas dinamicas: nao ha ------------------------------------- */
extern char _start[];
void* dlopen(const char* n, int f) { return 0; }
void* dlsym(void* h, const char* n) { return 0; }
int   dlclose(void* h) { return 0; }
char* dlerror(void) { return (char*)"sem bibliotecas dinamicas no Switch"; }
int   dladdr(const void* a, Dl_info* i) { memset(i, 0, sizeof *i); i->dli_fname = "SaintSeiya"; i->dli_fbase = _start; return 1; }

/* ---- port_opcoes.ini ---------------------------------------------------- */
static Mutex s_ini;
static FILE* ini_abre(const char* arq, const char* modo)       /* ".\\x.ini" -> "x.ini": o console nao aceita barra invertida nem "." */
{
    char p[600]; snprintf(p, sizeof p, "%s", arq); for (char* c = p; *c; c++) if (*c == '\\') *c = '/';
    return fopen(!strncmp(p, "./", 2) ? p + 2 : p, modo);
}
static char* ini_le(const char* arq, size_t* n)
{
    FILE* f = ini_abre(arq, "rb"); char* b = (char*)calloc(1, 65536); *n = 0;
    if (f) { *n = fread(b, 1, 60000, f); fclose(f); }
    return b;
}
static char* ini_acha(char* b, const char* sec, const char* k, char** fim)
{
    char s[64]; snprintf(s, sizeof s, "[%s]", sec); char* p = strstr(b, s); if (!p) return 0;
    const size_t nk = strlen(k);
    for (p = strchr(p, '\n'); p; p = strchr(p, '\n')) {
        p++; if (*p == '[') return 0;
        if (!strncmp(p, k, nk) && p[nk] == '=') { char* e = p + strcspn(p, "\r\n"); if (fim) *fim = e; return p + nk + 1; }
    }
    return 0;
}
unsigned GetPrivateProfileIntA(const char* sec, const char* k, int padrao, const char* arq)
{
    size_t n; mutexLock(&s_ini); char* b = ini_le(arq, &n); char* v = ini_acha(b, sec, k, 0);
    const unsigned r = v ? (unsigned)atoi(v) : (unsigned)padrao; free(b); mutexUnlock(&s_ini); return r;
}
int WritePrivateProfileStringA(const char* sec, const char* k, const char* v, const char* arq)
{
    size_t n; mutexLock(&s_ini); char *b = ini_le(arq, &n), *e, *p = ini_acha(b, sec, k, &e); char s[64];
    if (!v && !p) { free(b); mutexUnlock(&s_ini); return 1; }
    if (!v) { p -= strlen(k) + 1; if (*e == '\r') e++; if (*e == '\n') e++; v = ""; }     /* v = NULL apaga a chave */
    if (p) { memmove(p + strlen(v), e, strlen(e) + 1); memcpy(p, v, strlen(v)); }
    else {
        snprintf(s, sizeof s, "[%s]", sec); p = strstr(b, s);
        if (!p) { strcat(b, s); strcat(b, "\n"); p = strstr(b, s); }
        p += strcspn(p, "\n"); if (*p) p++;
        char nv[160]; const int q = snprintf(nv, sizeof nv, "%s=%s\n", k, v); memmove(p + q, p, strlen(p) + 1); memcpy(p, nv, q);
    }
    FILE* f = ini_abre(arq, "wb"); int ok = 0; if (f) { ok = fwrite(b, 1, strlen(b), f) == strlen(b); fclose(f); fsdevCommitDevice("sdmc"); }
    free(b); mutexUnlock(&s_ini); return ok;
}

/* ---- fim e registro ------------------------------------------------------ */
/* [dk31] Ultima etapa de exit(): voltar ao menu tirava o .nro da memoria com as linhas do jogo ainda rodando (queda "Instruction Abort" de 27/12 23:49).
 * Aqui as outras linhas param e o sistema encerra o processo inteiro. */
void nx_perfil_para(void); extern u32 __nx_applet_exit_mode; static void clock_fecha(void);
/* [dk53] Reabrir sozinho: o carregador de homebrew troca o programa DENTRO do mesmo processo. Antes de voltar a ele: linhas paradas, pilhas e janela
 * do jogo soltas, video e som fechados. So' volta se a memoria estiver toda livre; senao encerra o processo, como na dk31. Um cao de guarda encerra
 * se algo travar. ARQ_RE guarda a tentativa: se a copia nova nao chegou a abrir, esta versao nao tenta de novo. */
#define ARQ_RE "sdmc:/switch/saintseiya/reabrir.txt"
#define VERSAO_RE __DATE__ " " __TIME__
volatile int nx_video_para, nx_video_parado; volatile int nx_reabre_ja; static int s_reabre, s_naoreabre; static volatile int s_solto, s_etapa, s_etlin; static void reg_manda(const char*, size_t);
extern char** __system_argv; extern int __system_argc; extern char* fake_heap_start; extern char* fake_heap_end; void __nx_win_exit(void); void nx_som_fecha(void); void __malloc_lock(struct _reent*); void __malloc_unlock(struct _reent*);
/* blocos de memoria da placa ainda abertos */
#define NMAPA 1024
static NvMap* s_mapa[NMAPA]; static Mutex s_mapam; static int s_mapafora;
Result __real_nvMapCreate(NvMap*, void*, u32, u32, NvKind, bool); void __real_nvMapClose(NvMap*);
Result __wrap_nvMapCreate(NvMap* m, void* a, u32 n, u32 al, NvKind k, bool c)
{
    const Result r = __real_nvMapCreate(m, a, n, al, k, c); if (R_FAILED(r)) return r;
    mutexLock(&s_mapam); int i = 0; while (i < NMAPA && s_mapa[i]) i++; if (i < NMAPA) s_mapa[i] = m; else s_mapafora++; mutexUnlock(&s_mapam); return r;
}
void __wrap_nvMapClose(NvMap* m) { mutexLock(&s_mapam); for (int i = 0; i < NMAPA; i++) if (s_mapa[i] == m) { s_mapa[i] = NULL; break; } mutexUnlock(&s_mapam); __real_nvMapClose(m); }
static void encerra(void) { __nx_applet_exit_mode = 1; LoaderReturnFn volta = envGetExitFuncPtr(), f = volta; for (int i = 0; i < 8 && f == volta; i++) { appletExit(); f = envGetExitFuncPtr(); } if (f != volta) f(0); svcExitProcess(); }
static void guarda_re(void* a) { (void)a; for (int i = 0; i < 100; i++) { svcSleepThread(100000000); if (s_solto) return; }
    char l[80]; const int n = snprintf(l, sizeof l, "[reabrir] travou na etapa %d, linha %d: encerrando\n", s_etapa, s_etlin); reg_manda(l, (size_t)n); fsdevCommitDevice("sdmc"); encerra(); }
#include <stdarg.h>
static void diz_re(const char* f, ...) { char l[640]; va_list v; va_start(v, f); int n = vsnprintf(l, sizeof l, f, v); va_end(v); if (n > (int)sizeof l - 1) n = sizeof l - 1; if (n > 0) reg_manda(l, (size_t)n); }
static Thread s_guarda;
static int memoria_presa(int diz)
{
    int k = 0; u64 a = (u64)fake_heap_start; const u64 z = (u64)fake_heap_end;
    while (a < z) {
        MemoryInfo m; u32 p; if (R_FAILED(svcQueryMemory(&m, &p, a))) return -1;
        if (((m.type & 0xFF) != MemType_Heap || (m.perm & Perm_Rw) != Perm_Rw || m.attr) && m.addr != (u64)s_guarda.stack_mem) { if (diz && k < 12) diz_re("[reabrir] preso: %llx+%llx tipo %x perm %x marca %x\n", (unsigned long long)m.addr, (unsigned long long)m.size, m.type, m.perm, m.attr); k++; }
        if (m.addr + m.size <= a) break; a = m.addr + m.size;
    }
    return k;
}
static void marca_re(const char* t) { FILE* f = fopen(ARQ_RE, "w"); if (f) { fprintf(f, "%s %s\n", t, VERSAO_RE); fclose(f); } fsdevCommitDevice("sdmc"); }
static void reabre_inicia(void)     /* ao abrir: viemos da reabertura? */
{
    char l[128] = ""; FILE* f = fopen(ARQ_RE, "r"); if (f) { if (!fgets(l, sizeof l, f)) l[0] = 0; fclose(f); } l[strcspn(l, "\r\n")] = 0;
    int veio = 0; for (int i = 0; i < __system_argc; i++) if (__system_argv && __system_argv[i] && !strcmp(__system_argv[i], "--reaberto")) veio = 1;
    if (!strncmp(l, "tentou", 6)) { if (veio) { remove(ARQ_RE); fsdevCommitDevice("sdmc"); } else { marca_re("falhou"); s_naoreabre = !strcmp(l + 7, VERSAO_RE); } }
    else if (!strncmp(l, "falhou", 6)) s_naoreabre = !strcmp(l + 7, VERSAO_RE);
    u64 nuc = 0, pri = 0; svcGetInfo(&nuc, InfoType_CoreMask, CUR_PROCESS_HANDLE, 0); svcGetInfo(&pri, InfoType_PriorityMask, CUR_PROCESS_HANDLE, 0);
    diz_re("[reabrir] veio da reabertura: %s; carregador aceita: %s; tentativa anterior: %s; programa %s\n[nx] nucleos permitidos %llx, prioridades %llx\n", veio ? "sim" : "nao", envHasNextLoad() ? "sim" : "nao", s_naoreabre ? "falhou, desligado" : "sem falha", __system_argc > 0 && __system_argv ? __system_argv[0] : "?", (unsigned long long)nuc, (unsigned long long)pri);
}
int nx_reabrir(void)     /* 1 = exit() vai tentar reabrir. So' a linha principal pode voltar ao carregador. */
{
    const char* e = getenv("NX_REABRE"); const int prova = e && *e == '2';      /* 2 = faz tudo menos voltar (teste no emulador) */
    if ((e && *e == '0') || threadGetCurHandle() != envGetMainThreadHandle() || s_naoreabre) return 0;
    if (!prova && (!envHasNextLoad() || __system_argc < 1 || !__system_argv || !__system_argv[0] || strncmp(__system_argv[0], "sdmc:/", 6))) return 0;
    return s_reabre = prova ? 2 : 1;
}
static void etapa(int n) { s_etapa = n; if (s_reabre == 2) { char l[40]; const int k = snprintf(l, sizeof l, "[reabrir] etapa %d\n", n); reg_manda(l, (size_t)k); fsync(2); } }
static void solta_tudo(void)
{
    if (R_FAILED(__real_threadCreate(&s_guarda, guarda_re, NULL, NULL, 0x4000, 0x2C, -2)) || R_FAILED(threadStart(&s_guarda))) return;
    nx_video_para = 1; for (int i = 0; i < 50 && !nx_video_parado; i++) svcSleepThread(10000000);      /* sem quadro novo ela ja' dorme sozinha */
    etapa(1); mutexLock(&s_linm); etapa(2); flockfile(stdout); etapa(3); flockfile(stderr); etapa(4); __malloc_lock(_REENT); etapa(5);      /* ninguem para com uma destas na mao */
    int n = 0, ruim = 0, mapas = 0, vivas = 0; Result e1 = 0, e2 = 0; for (int i = 0; i < NLIN; i++) if (s_lin[i].h) { s_etlin = i; const Result r = svcSetThreadActivity(s_lin[i].h, ThreadActivity_Paused); if (R_SUCCEEDED(r)) n++; else if (R_FAILED(svcWaitSynchronizationSingle(s_lin[i].h, 0))) { vivas++; e1 = r; } }
    etapa(6); svcSleepThread(20000000); __malloc_unlock(_REENT); funlockfile(stderr); funlockfile(stdout);
    for (int i = 0; i < NLIN; i++) if (s_lin[i].h) { s_etlin = i; MemoryInfo m; u32 p; if (s_lin[i].esp && R_SUCCEEDED(svcQueryMemory(&m, &p, (u64)s_lin[i].esp))) { const Result r = svcUnmapMemory(s_lin[i].esp, s_lin[i].mem, m.addr + m.size - (u64)s_lin[i].esp); if (R_FAILED(r)) { ruim++; e2 = r; } } svcCloseHandle(s_lin[i].h); }
    etapa(7); diz_re("[reabrir] video parado: %d; %d linhas paradas, %d vivas (%x), %d pilhas presas (%x), %d linhas fora da lista\n", nx_video_parado, n, vivas, e1, ruim, e2, s_linfora);
    for (int i = 0; i < s_nobj; i++) { const Result r = svcControlCodeMemory(s_obj[i].h, CodeMapOperation_UnmapOwner, s_jan + s_obj[i].b * BLOCO, s_obj[i].n * BLOCO, 0); if (R_FAILED(r)) diz_re("[reabrir] objeto %d nao soltou: %x\n", i + 1, r); svcCloseHandle(s_obj[i].h); }
    etapa(8); nx_som_fecha(); audoutExit(); etapa(9); __nx_win_exit(); etapa(10); for (int i = 0; i < NMAPA; i++) if (s_mapa[i]) { __real_nvMapClose(s_mapa[i]); mapas++; } diz_re("[reabrir] blocos da placa fechados: %d, fora da lista %d\n", mapas, s_mapafora); for (int i = 0; i < 16; i++) nvExit(); etapa(11); clock_fecha(); etapa(12);
    int p = memoria_presa(1); etapa(14); for (int i = 0; i < 40 && (p = memoria_presa(0)); i++) svcSleepThread(50000000);
    diz_re("[reabrir] pedacos de memoria presos: %d (objetos sem dono %d)\n", p, s_presos); if (p) memoria_presa(1);
    if (p || s_linfora || vivas) return;
    if (s_reabre == 2) diz_re("[reabrir] prova: chegaria ao carregador\n");
    else { char a[512]; snprintf(a, sizeof a, "\"%s\" --reaberto", __system_argv[0]); const Result r = envSetNextLoad(__system_argv[0], a); diz_re("[reabrir] proximo programa: %s (%x)\n", a, r);
    if (R_FAILED(r)) return;
    marca_re("tentou"); }
    fflush(stderr); fsync(fileno(stderr)); fsdevCommitDevice("sdmc");
    etapa(13); s_solto = 1; threadWaitForExit(&s_guarda); __real_threadClose(&s_guarda); svcSetThreadCoreMask(CUR_THREAD_HANDLE, 0, 1); svcSetThreadPriority(CUR_THREAD_HANDLE, 0x2C);
    _exit(0);       /* direto: o fim comum da newlib pegaria travas de arquivo das linhas paradas */
}
static void nx_fim(void)
{
    reg_direto();
    fprintf(stderr, s_reabre ? "[nx] fim: reabrindo\n" : "[nx] fim: encerrando o processo\n"); fflush(stdout); fflush(stderr); fsync(fileno(stderr)); fsdevCommitDevice("sdmc");
    if (s_reabre) { clock_volta(); solta_tudo(); fflush(stderr); fsync(fileno(stderr)); fsdevCommitDevice("sdmc"); }
    nx_perfil_para(); if (!s_reabre) clock_volta();
    __nx_applet_exit_mode = 1; LoaderReturnFn volta = envGetExitFuncPtr(), f = volta;
    for (int i = 0; i < 8 && f == volta; i++) { appletExit(); f = envGetExitFuncPtr(); }      /* o SDL tambem abre o servico: so' a ultima saida troca a funcao */
    if (f != volta) f(0);                                       /* pede o fim ao sistema e nao volta */
    svcExitProcess();
}
/* [dk31] stdout e stderr sao o mesmo arquivo: duas linhas gravando juntas somavam a posicao duas vezes e deixavam buracos com lixo do cartao. */
ssize_t __real__write_r(struct _reent*, int, const void*, size_t);
static char s_regs[2][0x40000]; static int s_rq; static size_t s_rn; static Mutex s_rm, s_gm;      /* s_rm: buffer em uso; s_gm: um gravador por vez */
static int pega_ate(Mutex* m) { int k = 0; for (int i = 0; i < 1000 && !(k = mutexTryLock(m)); i++) svcSleepThread(i < 20 ? 50000 : 1000000); return k; }      /* teto de 1 s: numa falha a linha parada pode ser a dona */
static void reg_manda(const char* p, size_t n) { const int g = pega_ate(&s_gm); while (n) { const ssize_t k = __real__write_r(_REENT, 2, p, n); if (k <= 0) break; p += k; n -= (size_t)k; } if (g) mutexUnlock(&s_gm); }
ssize_t __wrap__write_r(struct _reent* r, int fd, const void* p, size_t n)
{
    if (fd != 1 && fd != 2) return __real__write_r(r, fd, p, n);
    const int meu = pega_ate(&s_rm);
    if (meu && s_fundo > 0 && s_rn + n <= sizeof s_regs[0]) { memcpy(s_regs[s_rq] + s_rn, p, n); s_rn += n; mutexUnlock(&s_rm); return (ssize_t)n; }
    if (meu && s_rn) { reg_manda(s_regs[s_rq], s_rn); s_rn = 0; }      /* cheio, ou voltou a gravar na hora */
    reg_manda((const char*)p, n); if (meu) mutexUnlock(&s_rm); return (ssize_t)n;
}
/* [dk41] Cada linha do registro parava o jogo ate' o cartao responder. Agora vai para a memoria e a vigia grava a cada segundo. No fim e numa falha volta a gravar na hora. */
static void reg_grava(void)      /* so' a vigia chama: troca de buffer com a trava e grava sem ela */
{
    for (;;) { mutexLock(&s_gm); if (mutexTryLock(&s_rm)) break; mutexUnlock(&s_gm); svcSleepThread(100000); }      /* quem escreve pega as duas na ordem contraria */
    const char* p = s_regs[s_rq]; size_t n = s_rn; if (n) { s_rq ^= 1; s_rn = 0; } mutexUnlock(&s_rm);
    while (n) { const ssize_t k = __real__write_r(_REENT, 2, p, n); if (k <= 0) break; p += k; n -= (size_t)k; } mutexUnlock(&s_gm);
}
static void reg_direto(void) { s_fundo = -1; if (pega_ate(&s_rm)) { if (s_rn) reg_manda(s_regs[s_rq], s_rn); s_rn = 0; mutexUnlock(&s_rm); } }

/* ---- leitura do cartao --------------------------------------------------- */
/* [dk32] O fread da newlib le 1024 bytes por vez: um arquivo de 10 MB virava 10 mil pedidos ao sistema, de varias linhas juntas, e o servico de arquivos do
 * Atmosphere (ams.mitm) caia com "Cancelled" (relatorios fatais de 28/12). Aqui a leitura grande vai em pedacos de 256 KB por uma area comum (o sistema nao
 * aceita gravar direto na memoria do jogo) e so' ha' um pedido por vez. */
u32 __nx_fs_num_sessions = 1;
#define LE_MIN 0x1000u
#define LE_PED 0x40000u
size_t __real_fread(void*, size_t, size_t, FILE*);
size_t __wrap_fread(void* p, size_t sz, size_t n, FILE* f)
{
    size_t t; if (__builtin_mul_overflow(sz, n, &t) || t < LE_MIN) return __real_fread(p, sz, n, f);
    static Mutex m; alignas(0x1000) static char area[LE_PED];
    char* d = (char*)p; size_t k = 0;
    flockfile(f);
    if (__real_fread(d, 1, 1, f) == 1) {                        /* deixa o arquivo em modo de leitura e o buffer coerente */
        k = 1;
        if (f->_ub._base == NULL) {
            size_t r = f->_r > 0 ? (size_t)f->_r : 0; if (r > t - k) r = t - k;
            if (r) k += __real_fread(d + k, 1, r, f);           /* o que ja' estava no buffer */
            while (k < t && f->_r <= 0) {
                const size_t q = t - k < LE_PED ? t - k : LE_PED;
                mutexLock(&m);
                const ssize_t g = f->_read(_REENT, f->_cookie, area, q);
                if (g > 0) memcpy(d + k, area, (size_t)g);
                mutexUnlock(&m);
                f->_p = f->_bf._base; f->_r = 0;                /* o buffer nao vale mais: o fseek nao pode reaproveita'-lo */
                if (g <= 0) { f->_flags |= g ? __SERR : __SEOF; break; }
                k += (size_t)g;
            }
        } else k += __real_fread(d + k, 1, t - k, f);
    }
    funlockfile(f);
    return k / sz;
}

/* [dk39] As linhas do som passam na frente das outras (0x3B): o jogo tem 8 blocos (43 ms) de folga e, com os 3 nucleos cheios,
 * perdia a vez. Quem tem prioridade nao pode girar esperando uma trava: dorme um instante, para a dona da trava rodar. */
static __thread int s_frente;
void nx_prioridade_som(const char* nome) { const Result r = svcSetThreadPriority(CUR_THREAD_HANDLE, 0x38); s_frente = R_SUCCEEDED(r); fprintf(stderr, "[som] prioridade para \"%s\": %x\n", nome, r);
    /* [dk53] o 4o nucleo e' dividido so' com o sistema; os outros tres seguem permitidos, para nao depender dele */
    u64 m = 0; svcGetInfo(&m, InfoType_CoreMask, CUR_PROCESS_HANDLE, 0); const char* e = getenv("NX_SOM_N3"); if (!(m & 8) || (e && *e == '0')) return;
    const Result q = svcSetThreadCoreMask(CUR_THREAD_HANDLE, 3, 0xF); fprintf(stderr, "[som] \"%s\" no 4o nucleo: %x, agora no %u\n", nome, q, svcGetCurrentProcessorNumber()); }
void nx_gira(void) { static __thread unsigned n; if (s_frente && !(++n & 63)) svcSleepThread(20000); else __asm__ volatile("yield"); }
int __real_sched_yield(void);
int __wrap_sched_yield(void) { if (s_frente) { svcSleepThread(50000); return 0; } return __real_sched_yield(); }

/* [dk51] Aviso para todos sem ninguem esperando nao precisa ir ao sistema: o nucleo grava 1 na variavel quando alguem comeca a esperar, antes de
 * soltar a trava, e zera quando o ultimo sai. So' vale se a prova abaixo vir a marca com uma linha esperando de verdade. */
static int s_cv_marca; static Mutex s_cv_m; static CondVar s_cv_c; static volatile int s_cv_ja;
int __real___syscall_cond_broadcast(u32* c);
int __wrap___syscall_cond_broadcast(u32* c) { __asm__ volatile("dmb ish"); if (s_cv_marca && !*(volatile u32*)c) return 0; return __real___syscall_cond_broadcast(c); }
static void cv_espera(void* a) { (void)a; mutexLock(&s_cv_m); s_cv_ja = 1; condvarWaitTimeout(&s_cv_c, &s_cv_m, 2000000000ull); s_cv_ja = 2; mutexUnlock(&s_cv_m); }
static void nx_prova_aviso(void)
{
    Thread t; if (R_FAILED(threadCreate(&t, cv_espera, NULL, NULL, 0x4000, 0x2C, -2))) return;
    const u32 antes = s_cv_c; threadStart(&t); u32 com = 0;
    for (int i = 0; i < 200; i++) { svcSleepThread(1000000); mutexLock(&s_cv_m); com = *(volatile u32*)&s_cv_c; const int ja = s_cv_ja; mutexUnlock(&s_cv_m); if (ja && com) break; }
    condvarWakeAll(&s_cv_c); threadWaitForExit(&t); threadClose(&t); const u32 fim = *(volatile u32*)&s_cv_c;
    s_cv_marca = !antes && com && !fim;
    fprintf(stderr, "[prova] marca de espera do sistema: antes %u, com alguem %u, depois %u -> atalho %s\n", antes, com, fim, s_cv_marca ? "ligado" : "desligado");
}

/* ---- inicio -------------------------------------------------------------- */
#define PASTA "sdmc:/switch/saintseiya"
void nx_inicia(void)
{
    liga_tp(); atexit(nx_fim);          /* primeira registrada = ultima a rodar */
    svcSetThreadCoreMask(CUR_THREAD_HANDLE, 0, 7); svcSetThreadPriority(CUR_THREAD_HANDLE, 0x3B);
    mkdir("sdmc:/switch", 0777); mkdir(PASTA, 0777); chdir(PASTA);
    char nome[96]; struct stat st; int i = 1;      /* um registro novo por execucao */
    do snprintf(nome, sizeof nome, PASTA "/registro_%d.txt", i++); while (!stat(nome, &st));
    freopen(nome, "w", stderr); freopen("/dev/null", "r", stdin);
    setvbuf(stderr, 0, _IOLBF, 4096); dup2(fileno(stderr), 1);
    setvbuf(stdout, 0, _IOLBF, 4096);
    FILE* f = fopen(PASTA "/ambiente.txt", "r"); char l[512];   /* CHAVE=valor, uma por linha */
    while (f && fgets(l, sizeof l, f)) { l[strcspn(l, "\r\n")] = 0; char* v = strchr(l, '='); if (v && *l != '#') { *v = 0; setenv(l, v + 1, 1); fprintf(stderr, "[nx] %s=%s\n", l, v + 1); } }
    { extern void nx_bgm_inicia(void); nx_bgm_inicia(); }      /* depende das opcoes acima */
    if (f) fclose(f);
    fprintf(stderr, "[nx] registro %s, sistema %08x\n", nome, hosversionGet()); nx_memoria("inicio"); { const char* e = getenv("NX_SUJA"); if (e && (atoi(e) & 4)) { void* p[96]; u32 n = 0, v = 2463534242u; while (n < 96 && (p[n] = malloc(16u << 20))) { for (u32 i = 0; i < 4u << 20; i++) { v ^= v << 13; v ^= v >> 17; v ^= v << 5; ((u32*)p[n])[i] = v; } n++; } fprintf(stderr, "[nx] prova: %u MB de lixo na memoria\n", n * 16); while (n) free(p[--n]); } } nx_perfil_inicia(); reabre_inicia(); nx_prova_vmx(); nx_prova_aviso();
}
/* Falha de memoria no aparelho (o Eden nao chama isto: ele escreve no proprio registro). */
alignas(16) u8 __nx_exception_stack[0x8000]; u64 __nx_exception_stack_size = sizeof __nx_exception_stack;
void __libnx_exception_handler(ThreadExceptionDump* c)
{
    reg_direto();
    fprintf(stderr, "[nx] FALHA %x pc=%llx (base %p, +%llx) lr=%llx endereco=%llx\n", c->error_desc, (unsigned long long)c->pc.x, (void*)_start, (unsigned long long)(c->pc.x - (u64)_start), (unsigned long long)c->lr.x, (unsigned long long)c->far.x);
    if (s_jan) fprintf(stderr, "[nx] no jogo: %llx\n", (unsigned long long)(c->far.x - (u64)s_jan));
    for (int i = 0; i < 29; i++) fprintf(stderr, "%sx%d=%llx", i % 6 ? " " : "\n[nx] ", i, (unsigned long long)c->cpu_gprs[i].x);
    fprintf(stderr, "\n[nx] pilha:"); { MemoryInfo mi; u32 pi; const u64* p = (const u64*)(c->sp.x & ~7ull);     /* enderecos de codigo na pilha: quem chamou */
        if (R_SUCCEEDED(svcQueryMemory(&mi, &pi, c->sp.x)) && (mi.perm & Perm_R)) for (int i = 0, k = 0; i < 1024 && k < 40 && (u64)(p + i + 1) <= mi.addr + mi.size; i++) { const u64 d = p[i] - (u64)_start; if (p[i] > (u64)_start && d < 0xD000000) { fprintf(stderr, " +%llx", (unsigned long long)d); k++; } } }
    fprintf(stderr, "\n");
    fflush(stderr); fsync(fileno(stderr)); fsdevCommitDevice("sdmc");
}
int CopyFileA(const char* de, const char* para, int nao_troca)
{
    struct stat st; if (nao_troca && !stat(para, &st)) return 0;
    FILE* a = fopen(de, "rb"); if (!a) return 0;
    FILE* b = fopen(para, "wb"); int ok = b != 0; char* m = (char*)malloc(65536); size_t n;
    while (ok && (n = fread(m, 1, 65536, a)) > 0) ok = fwrite(m, 1, n, b) == n;
    free(m); fclose(a); if (b && fclose(b)) ok = 0;
    fsdevCommitDevice("sdmc"); return ok;
}
int MoveFileExA(const char* de, const char* para, unsigned f)
{
    struct stat st; if (stat(de, &st)) return 0;
    if ((f & 1) && !stat(para, &st)) remove(para);
    const int ok = rename(de, para) == 0; fsdevCommitDevice("sdmc"); return ok;
}
unsigned GetPrivateProfileStringA(const char* sec, const char* k, const char* padrao, char* o, unsigned n, const char* arq)
{
    size_t t; mutexLock(&s_ini); char *b = ini_le(arq, &t), *e, *v = ini_acha(b, sec, k, &e); if (v) *e = 0;
    snprintf(o, n, "%s", v ? v : padrao ? padrao : ""); free(b); mutexUnlock(&s_ini); return (unsigned)strlen(o);
}
void GetLocalTime(SYSTEMTIME* t)
{
    time_t h = time(0); struct tm m; localtime_r(&h, &m);
    *t = (SYSTEMTIME){ (unsigned short)(m.tm_year + 1900), (unsigned short)(m.tm_mon + 1), (unsigned short)m.tm_wday, (unsigned short)m.tm_mday, (unsigned short)m.tm_hour, (unsigned short)m.tm_min, (unsigned short)m.tm_sec, 0 };
}
/* Avisos de janela vao so' para o registro. */
int MessageBoxA(void* j, const char* t, const char* titulo, unsigned f) { fprintf(stderr, "[AVISO] %s: %s\n", titulo ? titulo : "", t); return 1; }
int MessageBoxW(void* j, const wchar_t* t, const wchar_t* titulo, unsigned f) { fprintf(stderr, "[AVISO] %ls: %ls\n", titulo ? titulo : L"", t); return 1; }
