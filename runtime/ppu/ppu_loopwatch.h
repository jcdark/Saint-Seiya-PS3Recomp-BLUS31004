/* ppu_loopwatch.h - DIA 58 (doc: ferramentas/patch_dia58.md)
 * Bloco GLOBAL de observacao do laco ocupado da thread principal (boot 212:
 * a partir de t~81 s, 100% de um nucleo, ~340 frames estaveis por 400 s).
 * Lido POR FORA pelo amostrador externo (ferramentas/dia58_sampler.py) via
 * ReadProcessMemory: o simbolo g_loopwatch fica no linker map. NAO altera
 * comportamento do guest -- so contadores/aneis. PS3_LOOPWATCH=1 liga.
 * Layout CONGELADO: os static_assert abaixo quebram o build de proposito se
 * alguem mudar a struct; o leitor python (ctypes) espelha estes offsets.
 * Contadores nao-atomicos: updates perdidos entre threads sao aceitaveis
 * (diagnostico; a thread principal domina o laco). */
#ifndef PPU_LOOPWATCH_H
#define PPU_LOOPWATCH_H

#include <stdint.h>
#include <stdlib.h>
#include <stddef.h>
#include "ppu_recomp.h"   /* ppu_context */

typedef struct { uint32_t addr, hits; uint64_t n; uint32_t r3, r4, lr, tid; } lw_tgt_t;    /* 32 B */
typedef struct { uint32_t mutex, hits, nlock, nunlock, ntry, nfast; uint64_t seq; } lw_mtx_t; /* 32 B */
typedef struct { uint32_t addr, r3, r4, lr; } lw_ring_t;        /* 16 B */
typedef struct { uint32_t op, mutex, tid, seq32; } lw_mring_t;  /* 16 B */

typedef struct {
    uint64_t magic;                 /* 0x4C573538 ("LW58") quando ligado */
    uint64_t seq;                   /* +1 por chamada indireta despachada */
    uint64_t n_icall, n_vmread, n_vmwrite, n_nullread, n_nullwrite;
    uint64_t n_lwlock, n_lwunlock, n_lwtry, n_lwfast;
    uint64_t ctx_main;              /* ppu_context* da thread 1 (endereco host) */
    uint32_t ring_pos, mring_pos;
    uint32_t pad0[2];
    lw_ring_t  ring[512];           /* ultimas 512 icalls da thread principal */
    lw_mring_t mring[256];          /* ultimas 256 operacoes lwmutex (todas as threads) */
    lw_tgt_t   tgt[1024];           /* alvo -> contagem/args: (addr>>2)&1023 (colisao reseta) */
    lw_mtx_t   mtx[256];            /* mutex -> contagens: (mutex>>2)&255 (colisao reseta) */
} ppu_loopwatch_t;

#ifdef __cplusplus
extern "C" {
#endif
extern ppu_loopwatch_t g_loopwatch;
extern int g_lw_on;                 /* -1 = ainda nao inicializado; 0 off; 1 on */
#ifdef __cplusplus
}
#endif

static_assert(sizeof(lw_tgt_t) == 32, "lw_tgt_t mudou de tamanho");
static_assert(sizeof(lw_mtx_t) == 32, "lw_mtx_t mudou de tamanho");
static_assert(sizeof(lw_ring_t) == 16, "lw_ring_t mudou de tamanho");
static_assert(sizeof(lw_mring_t) == 16, "lw_mring_t mudou de tamanho");
static_assert(sizeof(ppu_loopwatch_t) == 53360, "ppu_loopwatch_t mudou de tamanho");
static_assert(offsetof(ppu_loopwatch_t, ring) == 112, "offset ring mudou");
static_assert(offsetof(ppu_loopwatch_t, mring) == 8304, "offset mring mudou");
static_assert(offsetof(ppu_loopwatch_t, tgt) == 12400, "offset tgt mudou");
static_assert(offsetof(ppu_loopwatch_t, mtx) == 45168, "offset mtx mudou");
/* offsets do ppu_context que o amostrador externo le (layout conferido no
 * cabecalho ppu_context.h: gpr[32]@0, fpr[32]@256, vr[32]@512, cr@1024,
 * lr@1032, ctr@1040, xer@1048, fpscr@1052, vscr@1056, cia@1064, tid@1072) */
static_assert(offsetof(ppu_context, lr) == 1032, "offset ppu_context.lr mudou");
static_assert(offsetof(ppu_context, cia) == 1064, "offset ppu_context.cia mudou");
static_assert(offsetof(ppu_context, thread_id) == 1072, "offset ppu_context.thread_id mudou");
static_assert(sizeof(ppu_context) == 1104, "sizeof ppu_context mudou");

static inline void lw_init(void)
{
    const char* e = getenv("PS3_LOOPWATCH");
    g_lw_on = (e && e[0] == '1' && !e[1]) ? 1 : 0;
    if (g_lw_on) g_loopwatch.magic = 0x4C573538ULL;
}

/* chamada indireta DESPACHADA (alvo final, depois dos fixups do dispatcher) */
static inline void lw_hit_target(ppu_context* ctx, uint32_t addr)
{
    if (g_lw_on < 0) lw_init();
    if (!g_lw_on) return;
    ppu_loopwatch_t* w = &g_loopwatch;
    w->n_icall++; w->seq++;
    lw_tgt_t* t = &w->tgt[(addr >> 2) & 1023u];
    if (t->addr != addr) { t->addr = addr; t->hits = 0; t->n = 0; }
    t->hits++; t->n++;
    t->r3 = (uint32_t)ctx->gpr[3]; t->r4 = (uint32_t)ctx->gpr[4];
    t->lr = (uint32_t)ctx->lr; t->tid = (uint32_t)ctx->thread_id;
    if (ctx->thread_id == 1) {
        w->ctx_main = (uint64_t)(uintptr_t)ctx;
        lw_ring_t* r = &w->ring[w->ring_pos & 511u];
        r->addr = addr; r->r3 = t->r3; r->r4 = t->r4; r->lr = t->lr;
        w->ring_pos++;
    }
}

/* operacao lwmutex: op 1=lock 2=unlock 3=trylock 4=lock_fast(bem-sucedido) */
static inline void lw_hit_mutex(ppu_context* ctx, uint32_t mutex, int op)
{
    if (g_lw_on < 0) lw_init();
    if (!g_lw_on) return;
    ppu_loopwatch_t* w = &g_loopwatch;
    if (op == 1) w->n_lwlock++;
    else if (op == 2) w->n_lwunlock++;
    else if (op == 3) w->n_lwtry++;
    else w->n_lwfast++;
    lw_mtx_t* m = &w->mtx[(mutex >> 2) & 255u];
    if (m->mutex != mutex) { m->mutex = mutex; m->hits = 0; m->nlock = m->nunlock = m->ntry = m->nfast = 0; }
    m->hits++; m->seq = w->seq;
    if (op == 1) m->nlock++;
    else if (op == 2) m->nunlock++;
    else if (op == 3) m->ntry++;
    else m->nfast++;
    lw_mring_t* r = &w->mring[w->mring_pos & 255u];
    r->op = (uint32_t)op; r->mutex = mutex; r->tid = (uint32_t)ctx->thread_id;
    r->seq32 = (uint32_t)w->seq;
    w->mring_pos++;
}

#endif /* PPU_LOOPWATCH_H */
