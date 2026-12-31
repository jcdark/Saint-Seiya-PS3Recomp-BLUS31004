/* spurs_job.c — stage and enter a SPURS jobchain job the way Sony's jm2 does.
 *
 * A job binary is not an SPU ELF and not a policy module: it is a raw image
 * built by the SDK's job_elf-to-bin, linked against Sony's job_start_w_crt.o.
 * That CRT is what every job entry actually runs first — it saves r3/r4, runs
 * the ctors, and calls
 *
 *     void cellSpursJobMain2(CellSpursJobContext2 *jobContext,   // r3
 *                            CellSpursJob256      *job);         // r4
 *
 * (target/spu/include/cell/spurs/job_chain.h). Both are LOCAL STORE pointers,
 * so the manager must have laid the whole working set out in LS before entry.
 * Entering a job without that context is what left LBP's job parked with zero
 * DMA traffic: it reads its ioBuffer pointer out of a zeroed context and stalls.
 *
 * The layout is pinned by _cellSpursCheckJob() in
 * target/common/include/cell/spurs/job_descriptor.h, which sums the exact LS a
 * job consumes. For a jobchain it runs with align = 1024, isScratchStackUnified
 * = 1, maxUsableMemorySize = CELL_SPURS_MAX_SIZE_JOB_MEMORY (234 KB):
 *
 *     align1024(sizeBinary<<4)                                   binary + bss
 *   + align1024(sizeInOrInOut)                                   ioBuffer
 *   + align1024(sizeOut)                                         oBuffer
 *   + align1024((sizeScratch<<4) + (sizeStack ? sizeStack<<4 : 8192))
 *                                                                scratch + stack
 *   + per cache entry: align1024(size)                           cacheBuffer[0..3]
 *
 * We reproduce that arithmetic rather than invent a layout, so a job that
 * range-checks its own buffers sees what it would on hardware.
 *
 * Load address: the job binary is position-independent (job_start_w_crt derives
 * its load delta with a brsl-to-next / subtract-link-time-address idiom), so jm2
 * may place it anywhere. We place it at LS 0 — the lifted C is keyed to
 * link-time addresses, which makes the delta zero and the lifted branch targets
 * exact.
 */

#include "spu_coherency.h"
#include "spu_workload.h"
#include "spu_context.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>   /* FIX dia 74: [jobstat] (time()) */
#include "ps3emu/log_first.h"
#include "ps3emu/ps3_env_once.h"   /* ps3_env_once: each switch looked up once */

extern uint8_t* vm_base;
extern int spu_run_with_halt(void (*)(spu_context*), spu_context*);
#include "spu_jobx.h"   /* dia 74l: rastro por execucao do mix final (PS3_JOB_X) */
#ifdef __cplusplus
extern "C" {
#endif
struct ps3_jobx g_ps3_jobx;   /* dia 74l: armazenamento do rastro */
#ifdef __cplusplus
}
#endif

/* ---- guest reads (big-endian) ------------------------------------------ */
static uint32_t g32(uint32_t ea)
{
    const uint8_t* p = vm_base + ea;
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8)  | (uint32_t)p[3];
}
static uint16_t g16(uint32_t ea)
{
    const uint8_t* p = vm_base + ea;
    return (uint16_t)(((uint32_t)p[0] << 8) | (uint32_t)p[1]);
}
static uint64_t g64(uint32_t ea)
{
    return ((uint64_t)g32(ea) << 32) | (uint64_t)g32(ea + 4);
}

/* ---- local-store writes (big-endian) ----------------------------------- */
static void ls32(uint8_t* ls, uint32_t o, uint32_t v)
{
    ls[o] = (uint8_t)(v >> 24); ls[o+1] = (uint8_t)(v >> 16);
    ls[o+2] = (uint8_t)(v >> 8); ls[o+3] = (uint8_t)v;
}
static void ls16(uint8_t* ls, uint32_t o, uint16_t v)
{
    ls[o] = (uint8_t)(v >> 8); ls[o+1] = (uint8_t)v;
}
static uint32_t lsr32(const uint8_t* ls)
{
    return ((uint32_t)ls[0] << 24) | ((uint32_t)ls[1] << 16) |
           ((uint32_t)ls[2] << 8)  | (uint32_t)ls[3];
}

/* CellSpursJobHeader, 48 B — job_descriptor.h */
enum {
    JH_EA_BINARY           = 0x00,   /* be u64; low bit = CACHE_INHIBIT flag */
    JH_SIZE_BINARY         = 0x08,   /* be u16; bytes >> 4                   */
    JH_SIZE_DMA_LIST       = 0x0A,   /* be u16; input list size in BYTES     */
    JH_EA_HIGH_INPUT       = 0x0C,
    JH_USE_INOUT_BUFFER    = 0x10,
    JH_SIZE_IN_OR_INOUT    = 0x14,
    JH_SIZE_OUT            = 0x18,
    JH_SIZE_STACK          = 0x1C,   /* be u16; quadwords */
    JH_SIZE_SCRATCH        = 0x1E,   /* be u16; quadwords */
    JH_EA_HIGH_CACHE       = 0x20,
    JH_SIZE_CACHE_DMA_LIST = 0x24,   /* be u32; bytes */
    JH_JOB_TYPE            = 0x2C,
    JH_SIZE                = 0x30,
};

/* CellSpursJobContext2, 48 B — job_context_types.h. SPU pointers are 32-bit LS
 * offsets and the struct lives in local store, so every field is big-endian. */
enum {
    JC_IO_BUFFER          = 0x00,
    JC_CACHE_BUFFER       = 0x04,   /* void *cacheBuffer[4] */
    JC_SIZE_JOB_DESC      = 0x14,   /* sizeJobDescriptor:4 + pad:28 */
    JC_NUM_IO_BUFFER      = 0x18,
    JC_NUM_CACHE_BUFFER   = 0x1A,
    JC_O_BUFFER           = 0x1C,
    JC_S_BUFFER           = 0x20,
    JC_DMA_TAG            = 0x24,
    JC_EA_JOB_DESCRIPTOR  = 0x28,   /* be u64 */
    JC_SIZE               = 0x30,
};

#define ALIGN1024(x)  (((x) + 1023u) & ~1023u)
#define JOB_DMA_TAG   20u          /* "one of: {20,21}" — job_context_types.h */
#define JOB_STACK_DEFAULT 8192u    /* _cellSpursCheckJob's sizeStack==0 default */

/* Local store of the most recent job, kept alive past the run.
 *
 * A title can poll the SPU that runs a job chain with sys_spu_thread_read_LS,
 * identifying it by the CHAIN HANDLE rather than an lv2 thread id -- Tokyo
 * Jungle reads its bus counts that way, 45k polls of offset 0 in a 45 s run.
 * The job context is a stack local, so by the time the PPU looks there is
 * nothing to read and every poll fails. Retain the store and let the syscall
 * resolve a chain handle to it. */
static uint8_t  s_job_ls[SPU_LS_SIZE];
static int      s_job_ls_valid;
uint32_t        g_spurs_job_ls_handle;   /* set by the chain walker */

const uint8_t* spurs_job_ls_for_handle(uint32_t handle)
{
    if (!s_job_ls_valid || !handle || handle != g_spurs_job_ls_handle) return 0;
    return s_job_ls;
}

/* Last outbound mailbox posted by a finished job (see below). */
/* THREAD-LOCAL. A job's answer is read back by the completion event that
 * follows it, and jc_execute signals immediately after each job -- but the walk
 * runs on whichever guest thread drives the chain, and more than one can be in
 * flight. As plain globals these were clobbered between a job finishing and its
 * own completion being pushed, so a query could be answered with an unrelated
 * job's mailbox. Per-thread keeps each job paired with its own answer. */
/* __declspec(thread) for MSVC only: MinGW GCC ignores it, which would make
 * these process-wide. spurs_job.c and cellSpurs.c must agree. */
#if defined(_MSC_VER)
#  define SPURS_JOB_TLS __declspec(thread)
#else
#  define SPURS_JOB_TLS __thread
#endif
SPURS_JOB_TLS uint32_t g_spurs_job_mbox, g_spurs_job_mbox_intr;
/* The command this job ran, read from its own command block. Only a query
 * expects an answer back through the completion event. */
SPURS_JOB_TLS uint32_t g_spurs_job_cmd;
SPURS_JOB_TLS int g_spurs_job_mbox_valid;
/* The SPU number a job sees (cellSpursGetCurrentSpuId, kernel LS 0x1C8). A host
 * thread that runs jobs concurrently with others must claim its own: titles
 * key per-SPU resources on it (Edge output rings, one RSX label per SPU), and
 * two jobs that both think they are SPU 0 corrupt each other's ring. */
SPURS_JOB_TLS uint32_t g_spurs_job_spu_num;
void spurs_job_set_spu_num(uint32_t n) { g_spurs_job_spu_num = n; }

int spu_run_spurs_job(spu_lifted_entry_fn entry, int image_id,
                      uint32_t job_ea, uint32_t job_desc_size)
{
    if (!entry || !job_ea) return -1;

    /* ---- descriptor ---------------------------------------------------- */
    uint32_t ea_bin   = (uint32_t)(g64(job_ea + JH_EA_BINARY) & ~1ull);
    uint32_t size_bin = (uint32_t)g16(job_ea + JH_SIZE_BINARY) << 4;
    uint32_t n_dma    = (uint32_t)g16(job_ea + JH_SIZE_DMA_LIST) / 8u;
    uint32_t use_io   = g32(job_ea + JH_USE_INOUT_BUFFER);
    uint32_t size_io  = g32(job_ea + JH_SIZE_IN_OR_INOUT);
    uint32_t size_out = g32(job_ea + JH_SIZE_OUT);
    uint32_t size_stk = (uint32_t)g16(job_ea + JH_SIZE_STACK) << 4;
    uint32_t size_scr = (uint32_t)g16(job_ea + JH_SIZE_SCRATCH) << 4;
    uint32_t n_cache  = g32(job_ea + JH_SIZE_CACHE_DMA_LIST) / 8u;

    if (n_cache > 4) n_cache = 4;                    /* jm2 caps at 4 */
    if (!size_stk) size_stk = JOB_STACK_DEFAULT;
    if (!size_bin || size_bin > SPU_LS_SIZE) {
        fprintf(stderr, "[spurs-job] job 0x%08X: bad sizeBinary=%u -- not run\n",
                job_ea, size_bin);
        return -1;
    }

    uint8_t* ls = (uint8_t*)calloc(1, SPU_LS_SIZE);
    if (!ls) return -1;

    /* ---- binary at LS 0 (PIC, so delta 0 keeps the lifted addresses) ---- */
    memcpy(ls, vm_base + ea_bin, size_bin);

    /* ---- regions, following _cellSpursCheckJob's own arithmetic --------- */
    uint32_t p         = ALIGN1024(size_bin);
    /* Same rule as the scratch pointer: these are REGION BASES and stay valid
     * when the region is empty. NULL invites the job to dereference 0 -- and
     * since the job binary loads at LS 0, reading through a null base returns
     * the job's OWN INSTRUCTION WORDS. That is exactly what Tokyo Jungle's
     * wedged jobs were doing: each spun DMAing to the word at offset 0x64 of
     * its own image, which is why the addresses were misaligned and looked
     * like floats -- they were opcodes. */
    uint32_t io_ls     = p;                p += ALIGN1024(size_io);
    uint32_t out_ls    = p;                p += ALIGN1024(size_out);
    if (use_io && !out_ls) out_ls = io_ls;    /* in-out: output shares ioBuffer */
    uint32_t ss_size   = ALIGN1024(size_scr + size_stk);
    /* The scratch pointer is the BASE OF THE SCRATCH+STACK BLOCK, and it is
     * valid even when sizeScratch is 0 -- a zero-length buffer still has an
     * address. Handing the job a NULL here meant it dereferenced 0 and read
     * ITS OWN CODE as data: every wedged job in Tokyo Jungle was loading a
     * word from LS 0x64 and using that SPU instruction word as a DMA address,
     * which is why the addresses looked like misaligned floats. */
    uint32_t s_ls      = p;
    uint32_t stack_top = p + ss_size;
    p += ss_size;

    /* ---- cache-hinted read-only inputs ---------------------------------- */
    uint32_t dma_base   = job_ea + JH_SIZE;          /* input list ... */
    uint32_t cache_base = dma_base + n_dma * 8u;     /* ... then cache list */
    uint32_t cache_ls[4] = { 0, 0, 0, 0 };
    for (uint32_t i = 0; i < n_cache; i++) {
        uint64_t e   = g64(cache_base + i * 8u);
        uint32_t sz  = (uint32_t)(e >> 32);
        uint32_t eal = (uint32_t)e;
        if (!sz || !eal) continue;
        if (p + sz > SPU_LS_SIZE) break;
        cache_ls[i] = p;
        memcpy(ls + p, vm_base + eal, sz);
        p += ALIGN1024(sz);
    }

    /* ---- input DMA list -> ioBuffer, each entry 16-byte aligned ---------- */
    uint32_t io_cur = io_ls, io_used = 0;
    for (uint32_t i = 0; i < n_dma; i++) {
        uint64_t e   = g64(dma_base + i * 8u);
        uint32_t sz  = (uint32_t)((e >> 32) & 0x7FFFu);
        uint32_t eal = (uint32_t)e;
        if (!sz || !eal) continue;
        if (!io_ls || io_cur + sz > SPU_LS_SIZE) break;
        memcpy(ls + io_cur, vm_base + eal, sz);
        io_cur  += (sz + 15u) & ~15u;
        io_used += (sz + 15u) & ~15u;
    }

    /* ---- context + descriptor, parked above the job's memory region ------
     * jm2 keeps these in its own bss (outside job memory); we load the job at
     * LS 0, so the top of LS is the equivalent free space. */
    uint32_t desc_ls = SPU_LS_SIZE - 0x400;     /* descriptors are <= 1024 B */
    uint32_t ctx_ls  = desc_ls - 0x40;          /* CellSpursJobContext2, 48 B */
    uint32_t dsz     = job_desc_size ? job_desc_size : 256u;
    if (dsz > 0x400) dsz = 0x400;
    if (p > ctx_ls)
        fprintf(stderr, "[spurs-job] job 0x%08X: WARNING regions reach 0x%X, "
                        "past the context at 0x%X\n", job_ea, p, ctx_ls);
    memcpy(ls + desc_ls, vm_base + job_ea, dsz);

    ls32(ls, ctx_ls + JC_IO_BUFFER, io_ls);
    for (int i = 0; i < 4; i++)
        ls32(ls, ctx_ls + JC_CACHE_BUFFER + (uint32_t)i * 4u, cache_ls[i]);
    /* sizeJobDescriptor:4 is the first bitfield of a big-endian u32, so it
     * occupies the TOP 4 bits. 0 means 64 bytes, otherwise n*128. */
    /* The low 28 bits are not padding to a "JOBCRT Ver13" crt (WWS/Edge jobs,
     * Twisted Metal's JobQueue jobs): jm2 parks an LS pointer to its kernel
     * block there, and the crt returns 0x80410A11 and STOPs before main when
     * it is 0 -- so the job never runs and never clears its completion
     * counter. Hand it the free 16 bytes after the context (zeroed); the crt
     * only stashes the pointer and clears the field again. */
    /* FIX dia 54: o crt do jm2 existe em varias versoes. Os 4 jobs do CRI Atom
     * do BLUS31004 (0x0112BB00, 0x0113B700, 0x01150000, 0x01153E80) sao
     * "JOBCRT Ver14" e reprovavam no memcmp do Ver13: com jm_iface = 0 o crt
     * devolve 0x80410A11 e faz STOP ANTES do main (boot 208: ~450 mil execucoes
     * do job da fila sem um unico DMA -- audio mudo). Aceita qualquer
     * "JOBCRT Ver". Leitura estatica do crt Ver14 (dia 54): ele so le do bloco
     * do kernel LS 0x170 (flag de trace em +4), 0x1C0 (spuNum em +8) e 0x210
     * (buffer de trace) -- o mesmo overlay de baixo; o resto do protocolo e
     * identico (guarda o ponteiro na propria area de dados e zera os 28 bits
     * baixos de ctx+0x14). */
    uint32_t jm_iface = memcmp(ls + 0x30, "JOBCRT Ver", 10) == 0 ? ctx_ls + 0x30 : 0;
    { static int _f54v = -1; static unsigned _f54n[32];
      if (_f54v < 0) _f54v = ps3_env_once("SPURS_JOB_IODUMP") ? 1 : 0;
      if (_f54v && jm_iface && image_id >= 0 && image_id < 32 &&
          (++_f54n[image_id] <= 4u || (_f54n[image_id] % 8192u) == 0))
          fprintf(stderr, "[fl54-crt] job 0x%08X img=%d run=%u: \"%c%c%c%c%c%c%c%c%c%c%c%c\" -> jm2 iface 0x%05X\n",
                  job_ea, image_id, _f54n[image_id], ls[0x30], ls[0x31], ls[0x32], ls[0x33],
                  ls[0x34], ls[0x35], ls[0x36], ls[0x37], ls[0x38], ls[0x39], ls[0x3A], ls[0x3B], jm_iface); }
    /* The same crt also reads the SPURS kernel context with ABSOLUTE loads
     * (lqa): spuNum at 0x1C8 (cellSpursGetCurrentSpuId), the trace buffer at
     * 0x210, a trace-enable byte at 0x175. On hardware the kernel owns
     * 0x100-0x2FF; here the job is loaded at 0, so those reads returned the
     * job's own instruction words and it indexed per-SPU tables with an opcode
     * and halted. The lifted code never reads those bytes as data, so overlay
     * the kernel's view: SPU 0, our DMA tag, tracing off. */
    if (jm_iface) {
        memset(ls + 0x170, 0, 0x10);
        memset(ls + 0x1C0, 0, 0x10);
        ls32(ls, 0x1C8, g_spurs_job_spu_num);
        ls32(ls, 0x1CC, JOB_DMA_TAG);
        memset(ls + 0x210, 0, 0x10);
    }
    ls32(ls, ctx_ls + JC_SIZE_JOB_DESC,
         ((dsz == 64 ? 0u : (dsz / 128u) & 0xFu) << 28) | jm_iface);
    ls16(ls, ctx_ls + JC_NUM_IO_BUFFER,    (uint16_t)n_dma);
    ls16(ls, ctx_ls + JC_NUM_CACHE_BUFFER, (uint16_t)n_cache);
    ls32(ls, ctx_ls + JC_O_BUFFER, out_ls);
    ls32(ls, ctx_ls + JC_S_BUFFER, s_ls);
    ls32(ls, ctx_ls + JC_DMA_TAG,  JOB_DMA_TAG);
    ls32(ls, ctx_ls + JC_EA_JOB_DESCRIPTOR,     0);
    ls32(ls, ctx_ls + JC_EA_JOB_DESCRIPTOR + 4, job_ea);

    { static int _n = 0;
      if (PS3_LOG_FIRST(_n, 4))
          fprintf(stderr,
              "[spurs-job] job 0x%08X: bin 0x%08X+%u -> LS 0 | io=0x%05X(%u, %u dma, %u used)"
              " out=0x%05X(%u) scratch=0x%05X(%u) stack_top=0x%05X(%u) cache=%u"
              " ctx=0x%05X desc=0x%05X(%u)\n",
              job_ea, ea_bin, size_bin, io_ls, size_io, n_dma, io_used,
              out_ls, size_out, s_ls, size_scr, stack_top, size_stk, n_cache,
              ctx_ls, desc_ls, dsz); }

    /* SPURS_JOB_DESCDUMP=1: hexdump the guest job descriptor. The SPU derives
     * its DMA and atomic EAs from these words, so when a job spins on a
     * lock-line address that is not backed, this is what to read first. */
    { static int _d = 0;
      if (ps3_env_once("SPURS_JOB_DESCDUMP") && PS3_LOG_FIRST(_d, 4)) {
          fprintf(stderr, "[spurs-job] desc @0x%08X (%u bytes):", job_ea, dsz);
          for (uint32_t o = 0; o < dsz && o < 128; o += 4) {
              if ((o & 31) == 0) fprintf(stderr, "\n    +%02X:", o);
              fprintf(stderr, " %08X", g32(job_ea + o));
          }
          fprintf(stderr, "\n");
          /* SPURS_JOB_DESCDUMP=2: follow plausible guest EAs in the job user
           * data (past JH_SIZE) and dump what they point at. The job reads its
           * parameters from there, so a wild DMA/atomic address usually
           * originates in one of these blocks. */
          if (atoi(ps3_env_once("SPURS_JOB_DESCDUMP")) >= 2) {
              for (uint32_t o = JH_SIZE; o < dsz && o < 128; o += 4) {
                  uint32_t v = g32(job_ea + o);
                  if (v < 0x10000u || v >= 0xD0000000u) continue;
                  fprintf(stderr, "[spurs-job]   user+0x%02X -> 0x%08X:", o, v);
                  for (uint32_t q = 0; q < 8; q++)
                      fprintf(stderr, " %08X", g32(v + q * 4));
                  fprintf(stderr, "\n");
              }
          }
      } }

    /* LBP job protocol probe (SPURS_JOB_DUMP): the game's one shared job binary
     * ("JOBCRT Ver13" crt + main @0x1570) reads a be u64 EA out of the
     * descriptor's USER DATA at +0x30, GETs a 128-byte command block from it,
     * then jump-tables on the command TYPE (word1 of the block, cases 0..5).
     * The header's input-DMA-list/io fields are legitimately zero for it. Dump
     * the user data + that command block so the bail path is attributable. */
    uint32_t dump_cmd = 0;
    if (ps3_env_once("SPURS_JOB_DUMP")) {
        uint64_t ud  = g64(job_ea + JH_SIZE);        /* desc+0x30 */
        uint32_t cmd = (uint32_t)ud;                 /* low word = EA */
        fprintf(stderr, "[spurs-job] job 0x%08X userdata: %016llX %016llX %016llX %016llX\n",
                job_ea, (unsigned long long)ud,
                (unsigned long long)g64(job_ea + JH_SIZE + 8),
                (unsigned long long)g64(job_ea + JH_SIZE + 16),
                (unsigned long long)g64(job_ea + JH_SIZE + 24));
        if (cmd && cmd < 0x50000000u) {
            dump_cmd = cmd;
            fprintf(stderr, "[spurs-job]   cmdblock @0x%08X:", cmd);
            for (int o = 0; o < 64; o += 4) {
                if ((o & 15) == 0) fprintf(stderr, "\n      +%02X:", o);
                fprintf(stderr, " %08X", g32(cmd + o));
            }
            fprintf(stderr, "\n");
            /* cmdblock+0x1C points at a 2048-byte WORK-ITEM table the type-0/1
             * handler GETs (pc=0x1A78) before entering its per-item worker with
             * count = cmdblock+0x24. Dump its head: all-zero means the game
             * never filled the items (upstream/ordering); real entries mean the
             * SPU worker mishandles them. */
            uint32_t tbl = g32(cmd + 0x1C);
            if (tbl && tbl < 0x50000000u) {
                fprintf(stderr, "[spurs-job]   worktable @0x%08X (n=%u):", tbl, g32(cmd + 0x24));
                for (int o = 0; o < 96; o += 4) {
                    if ((o & 15) == 0) fprintf(stderr, "\n      +%02X:", o);
                    fprintf(stderr, " %08X", g32(tbl + o));
                }
                fprintf(stderr, "\n");
            }
        }
        fflush(stderr);
    }

    /* ---- enter the job -------------------------------------------------- */
    spu_context ctx;
    spu_context_init(&ctx, 0);
    ctx.image_id = image_id;
#ifdef __SWITCH__   /* [dk51] ctx ja' esta' zerado: copia so' o que foi escrito em ls */
    { uint32_t fim = p > io_cur ? p : io_cur; static unsigned vistas, ruins;
      if (fim >= ctx_ls) memcpy(ctx.ls, ls, SPU_LS_SIZE);
      else { memcpy(ctx.ls, ls, fim); memcpy(ctx.ls + ctx_ls, ls + ctx_ls, SPU_LS_SIZE - ctx_ls); }
      if (vistas < 3000) { if (memcmp(ctx.ls, ls, SPU_LS_SIZE)) { ruins++; memcpy(ctx.ls, ls, SPU_LS_SIZE); }
          if (++vistas == 3000) fprintf(stderr, "[prova] copia curta das tarefas de som: %u diferentes em 3000 (tem de dar 0); ultima %u de %u bytes\n", ruins, fim, (unsigned)SPU_LS_SIZE); } }
#else
    memcpy(ctx.ls, ls, SPU_LS_SIZE);
#endif
    /* SPU stack grows down. A function saves its link register in its
     * caller's frame, at 16($sp), so the entry's first store lands 16 bytes
     * above $sp. The cache buffers start right at stack_top: with $sp at
     * stack_top - 16 that save overwrote the first quadword of
     * cacheBuffer[0] (Twisted Metal's Edge jobs read their viewport there and
     * got width = height = 0). Leave the caller's 32-byte frame inside the
     * stack. */
    uint32_t sp = (stack_top - 32u) & ~15u;
    uint32_t stk_base = s_ls + size_scr;
    ctx.gpr[1]._u32[0] = sp;
    /* SPU ABI: word 1 of $sp holds available stack bytes for -mstack-check
     * guards (ai $sp,$sp,-N; xswd $t,$sp; heqi $t,-1). Leaving it 0 causes
     * jobs compiled with stack checks to HALT-ASSERT on their first frame. */
    ctx.gpr[1]._u32[1] = (sp > stk_base) ? (sp - stk_base) : 0u;
    /* Link register: where the job returns when it is done. The job manager
     * would pass an address inside itself; 0 makes the job re-enter its own
     * entry at LS 0 and run a bogus second lap. */
    ctx.gpr[0]._u32[0] = 0x3FF00u;                   /* SPU_JOB_RETURN_LS */
    ctx.gpr[3]._u32[0] = ctx_ls;                     /* CellSpursJobContext2* */
    ctx.gpr[4]._u32[0] = desc_ls;                    /* CellSpursJob256*      */

    { static int _n = 0;
      if (PS3_LOG_FIRST(_n, 4))
          fprintf(stderr, "[spurs-job] ENTER r3=%08X r4=%08X r1=%08X entry-fn image=%d\n",
                  ctx.gpr[3]._u32[0], ctx.gpr[4]._u32[0], ctx.gpr[1]._u32[0],
                  image_id); }
    /* NOTE: after its work the job's runtime jumps to LS 0 ("return to the
     * jm2 kernel" -- real layout has the kernel at 0, jobs above; we load the
     * job at 0). That second lap re-enters the job's crt with dead registers
     * and trips its parameter guard, which HALTS -- ending the run. So the
     * HALT-ASSERT heqi 0x1650 seen once per jm2 job is NORMAL COMPLETION
     * noise, not a failure: the job's real work finished before the jump. */
    /* SPURS_JOB_IODUMP=1 (dia 53): retrato dos jobs do CRI Atom do BLUS31004
     * -- lista DMA de entrada e cabeca do ioBuffer ANTES da execucao; DEPOIS
     * do run os nao-zeros e o peak do ioBuffer/outBuffer em LS. Primeiras 4
     * execucoes de cada imagem e depois a cada 8192. O job de audio da fila
     * (bin 0x01150000) roda ~880x/s e o port 0 do cellAudio fica mudo: isto
     * diz se ele le algo diferente de zero e se produz algo alem de zero. */
    static unsigned _f53_ion[32];
    int _f53_dump = 0;
    { static int _io = -1; if (_io < 0) _io = ps3_env_once("SPURS_JOB_IODUMP") ? 1 : 0;
      if (_io && image_id >= 0 && image_id < 32 &&
          (++_f53_ion[image_id] <= 4u || (_f53_ion[image_id] % 8192u) == 0)) _f53_dump = 1; }
    if (_f53_dump) {
        fprintf(stderr, "[fl53-job] img=%d bin=%08X+%u job=%08X run=%u dma:", image_id, ea_bin, size_bin, job_ea, _f53_ion[image_id]);
        for (uint32_t i = 0; i < n_dma && i < 8u; i++) {
            uint64_t e = g64(dma_base + i * 8u);
            fprintf(stderr, " [%08X+%u]", (uint32_t)e, (uint32_t)((e >> 32) & 0x7FFFu)); }
        fprintf(stderr, " io=0x%05X(%u) out=0x%05X(%u) cache=%u\n", io_ls, io_used, out_ls, size_out, n_cache);
        for (uint32_t o = 0; o < io_used && o < 0x80u; o += 4u) {
            if ((o & 15u) == 0) fprintf(stderr, "  io+%02X:", o);
            fprintf(stderr, " %08X", lsr32(ls + io_ls + o)); }
        fprintf(stderr, "\n"); fflush(stderr); }

    /* dia 74l (PS3_JOB_X=1): arma o registro das transferencias DESTA execucao do
     * mix final (imagem 2). So' uma execucao por vez registra; a impressao fica logo
     * apos o bloco do [jobpcm]. Custo zero sem a variavel. */
    int _jx_own = 0;
    { static int _jx_on = 0;
      if (!_jx_on) _jx_on = ps3_env_once("PS3_JOB_X") ? 1 : -1;
      g_ps3_jobx.on = (_jx_on > 0);
      if (_jx_on > 0 && image_id == 2 && !g_ps3_jobx.arm) {
          g_ps3_jobx.arm = 1; g_ps3_jobx.n = 0; g_ps3_jobx.nch = 0; _jx_own = 1; } }
    spu_run_with_halt(entry, &ctx);

    /* Capture the job's outbound mailbox. These are LS POINTERS TO STRINGS for
     * the SPU printf service, NOT query results -- value 0x83C0 from the sound
     * job points at " compressor, 1/n..." inside its own image. An earlier
     * comment here claimed they carried the title's bus counts; they do not,
     * and feeding them into the completion event turned 0x40000000 into a 1 GB
     * allocation request. Kept because the printf service needs them. */
#ifdef __SWITCH__   /* [dk51] ninguem consegue ler esta copia sem o identificador da cadeia */
    if (g_spurs_job_ls_handle)
#endif
    memcpy(s_job_ls, ctx.ls, SPU_LS_SIZE);   /* keep the store readable */
    /* FIX dia 74 (PS3_JOBSTATS=<s>): por imagem de job, a cada s segundos de
     * parede: execucoes, com saida nao-zero (e pico maximo) e com entrada
     * nao-zero. Diz qual job do CRI Atom trabalha em cada tela (ex.: titulo =
     * so' BGM) sem o volume do IODUMP. Custo zero sem a variavel. */
    { static int _j74_on = 0; static time_t _j74_t0, _j74_ts;
      static unsigned long _j74_n[32], _j74_o[32], _j74_i[32];
      static float _j74_pk[32]; static uint32_t _j74_bin[32];
      if (!_j74_on) {
          const char *_e = ps3_env_once("PS3_JOBSTATS");
          if (_e) { int _s = atoi(_e);
                    _j74_on = 1; _j74_t0 = _j74_ts = time(NULL);
                    fprintf(stderr, "[jobstat] ligado: periodo=%d s\n", _s > 0 ? _s : 1); } }
      if (_j74_on && image_id >= 0 && image_id < 32) {
          const char *_pe = ps3_env_once("PS3_JOBSTATS");
          int _per = _pe ? atoi(_pe) : 1; if (_per < 1) _per = 1;
          _j74_n[image_id]++; _j74_bin[image_id] = ea_bin;
          uint32_t _on = 0, _in = 0, _osz = size_out;
          if ((uint64_t)out_ls + _osz > SPU_LS_SIZE) _osz = (out_ls < SPU_LS_SIZE) ? (uint32_t)(SPU_LS_SIZE - out_ls) : 0u;
          for (uint32_t _q = 0; _q + 4u <= _osz && _q < 0x8000u; _q += 4u) {
              uint32_t _w = lsr32(ctx.ls + out_ls + _q) & 0x7FFFFFFFu; if (!_w) continue; _on++;
              float _f; memcpy(&_f, &_w, 4); if (_f < 0) _f = -_f;
              if (_f > _j74_pk[image_id]) _j74_pk[image_id] = _f; }
          if ((uint64_t)io_ls + io_used <= SPU_LS_SIZE)
              for (uint32_t _q = 0; _q + 4u <= io_used && _q < 0x2000u; _q += 4u)
                  if (lsr32(ls + io_ls + _q) & 0x7FFFFFFFu) _in++;
          if (_on) _j74_o[image_id]++; if (_in) _j74_i[image_id]++;
          time_t _now = time(NULL);
          if (_now - _j74_t0 >= (time_t)_per) {
              _j74_t0 = _now;
              fprintf(stderr, "[jobstat] t=%llds", (long long)(_now - _j74_ts));
              for (int _i = 0; _i < 32; _i++)
                  if (_j74_n[_i]) {
                      fprintf(stderr, " | img%d(%08X) run=%lu out=%lu pk=%.3f in=%lu", _i, _j74_bin[_i],
                              _j74_n[_i], _j74_o[_i], (double)_j74_pk[_i], _j74_i[_i]);
                      _j74_n[_i] = _j74_o[_i] = _j74_i[_i] = 0; _j74_pk[_i] = 0.0f; }
              fprintf(stderr, "\n"); fflush(stderr);
          }
      }
    }
    /* FIX dia 74d (PS3_JOB_PCM=1): o que os jobs de audio do CRI Atom DEVOLVEM.
     * O [jobstat] so' le os primeiros 32 KB da saida e so' como float. O decoder
     * (a imagem do job do tick, saida de 0x19000 B = 16 tracks) e os efeitos
     * (comando com 8 ponteiros de saida de 0x900 B em io+0x28..0x44) entregam
     * PCM que ninguem mediu. Por periodo (PS3_JOBPCM_SEC, 2 s): pico float (so'
     * valores plausiveis) e pico int16 de cada parte de 16 KB da saida e de cada
     * um dos 8 buffers dos efeitos; nas execucoes do IODUMP, as primeiras
     * palavras. Custo zero sem a variavel. */
    { static int _j74d_on = 0; static time_t _j74d_t0, _j74d_ts;
      static uint32_t _j74d_f[32][8], _j74d_bf[32][8]; static int _j74d_i[32][8], _j74d_bi[32][8];
      if (!_j74d_on) {
          if (ps3_env_once("PS3_JOB_PCM")) { _j74d_on = 1; _j74d_t0 = _j74d_ts = time(NULL);
              fprintf(stderr, "[jobpcm] ligado: pico float/int16 por parte de 16 KB da saida e pelos 8 buffers dos efeitos\n"); } }
      if (_j74d_on && image_id >= 0 && image_id < 32) {
          uint32_t _osz = size_out;
          if ((uint64_t)out_ls + _osz > SPU_LS_SIZE) _osz = (out_ls < SPU_LS_SIZE) ? (uint32_t)(SPU_LS_SIZE - out_ls) : 0u;
          if (_osz > 0x20000u) _osz = 0x20000u;
          for (uint32_t _q = 0; _q + 4u <= _osz; _q += 4u) {
              uint32_t _w = lsr32(ctx.ls + out_ls + _q), _k = _q >> 14; if (_k > 7u) break;
              uint32_t _a = _w & 0x7FFFFFFFu;   /* modulo do float, por bits */
              if (_a > 0x30000000u && _a < 0x4A000000u && _a > _j74d_f[image_id][_k]) _j74d_f[image_id][_k] = _a;
              int _h0 = (int)(int16_t)(_w >> 16), _h1 = (int)(int16_t)_w;
              if (_h1 < 0) _h1 = -_h1; if (_h0 < 0) _h0 = -_h0;
              if (_h0 > _j74d_i[image_id][_k]) _j74d_i[image_id][_k] = _h0;
              if (_h1 > _j74d_i[image_id][_k]) _j74d_i[image_id][_k] = _h1;
          }
          if (io_used >= 0x48u && (uint64_t)io_ls + 0x48u <= SPU_LS_SIZE)
              for (uint32_t _k = 0; _k < 8u; _k++) {
                  uint32_t _ea = lsr32(ctx.ls + io_ls + 0x28u + _k * 4u);
                  if (_ea < 0x10000000u || _ea >= 0x80000000u) continue;
                  for (uint32_t _q = 0; _q + 4u <= 0x900u; _q += 4u) {
                      uint32_t _w = g32(_ea + _q), _a = _w & 0x7FFFFFFFu;
                      if (_a > 0x30000000u && _a < 0x4A000000u && _a > _j74d_bf[image_id][_k]) _j74d_bf[image_id][_k] = _a;
                      int _h0 = (int)(int16_t)(_w >> 16), _h1 = (int)(int16_t)_w;
                      if (_h1 < 0) _h1 = -_h1; if (_h0 < 0) _h0 = -_h0;
                      if (_h0 > _h1) _h1 = _h0;
                      if (_h1 > _j74d_bi[image_id][_k]) _j74d_bi[image_id][_k] = _h1;
                  }
              }
          if (_f53_dump) {
              fprintf(stderr, "  pcm-dump: out=0x%05X(%u):", out_ls, _osz);
              for (uint32_t _p2 = 0; _p2 < 8u && (_p2 << 14) < _osz; _p2++) {
                  fprintf(stderr, " p%u:", _p2);
                  for (uint32_t _q = 0; _q < 24u; _q += 4u) fprintf(stderr, " %08X", lsr32(ctx.ls + out_ls + (_p2 << 14) + _q));
              }
              if (_osz > 0x10000u) {
                  fprintf(stderr, " | +10000:");
                  for (uint32_t _q = 0x10000u; _q < 0x10020u; _q += 4u) fprintf(stderr, " %08X", lsr32(ctx.ls + out_ls + _q));
              }
              fprintf(stderr, "\n");
          }
          /* dia 74i2: no mix final, quantas execucoes da janela tiveram saida
           * (além do cabecalho) e os primeiros picos -- o padrao tick a tick
           * de quando a musica passa pelo mixer */
          if (image_id == 2) {
              static unsigned _j74d_nz, _j74d_tr; static float _j74d_px[24]; static int _j74d_npx; static time_t _j74d_t3;
              const char *_pe3 = ps3_env_once("PS3_JOBPCM_SEC");
              int _pr3 = _pe3 ? atoi(_pe3) : 2; if (_pr3 < 1) _pr3 = 1;
              time_t _nw3 = time(NULL);
              uint32_t _mx = 0;
              for (uint32_t _q = 0x100; _q + 4u <= _osz && _q < 0x8000u; _q += 4u) {
                  uint32_t _a = lsr32(ctx.ls + out_ls + _q) & 0x7FFFFFFFu; if (_a > _mx) _mx = _a; }
              _j74d_tr++;
              if (_mx > 0x3A83126Eu) {       /* > 0.001 */
                  _j74d_nz++;
                  if (_j74d_npx < 24) { memcpy(&_j74d_px[_j74d_npx++], &_mx, 4); }
              }
              if (_nw3 - _j74d_t3 >= (time_t)_pr3) {
                  _j74d_t3 = _nw3;
                  extern unsigned long long ps3_ms_now(void);
                  fprintf(stderr, "[jobtick] at=%llu t=%llds mix: %u de %u execucoes com saida; picos:", ps3_ms_now(), (long long)(_nw3 - _j74d_ts), _j74d_nz, _j74d_tr);
                  for (int _k = 0; _k < _j74d_npx; _k++) fprintf(stderr, " %.3g", (double)_j74d_px[_k]);
                  fprintf(stderr, "\n");
                  _j74d_nz = _j74d_tr = _j74d_npx = 0; }
          }
          const char *_pe2 = ps3_env_once("PS3_JOBPCM_SEC");
          int _per2 = _pe2 ? atoi(_pe2) : 2; if (_per2 < 1) _per2 = 1;
          time_t _now2 = time(NULL);
          if (_now2 - _j74d_t0 >= (time_t)_per2) {
              _j74d_t0 = _now2;
              fprintf(stderr, "[jobpcm] t=%llds img%d(%08X) out=%u f=", (long long)(_now2 - _j74d_ts), image_id, ea_bin, _osz);
              for (uint32_t _k = 0; _k < 8u; _k++) {
                  float _v = 0.0f; memcpy(&_v, &_j74d_f[image_id][_k], 4);
                  fprintf(stderr, "%s%.4g", _k ? "," : "", (double)_v); }
              fprintf(stderr, " i16=");
              for (uint32_t _k = 0; _k < 8u; _k++) fprintf(stderr, "%s%d", _k ? "," : "", _j74d_i[image_id][_k]);
              if (io_used >= 0x48u) {
                  fprintf(stderr, " | bus f=");
                  for (uint32_t _k = 0; _k < 8u; _k++) {
                      float _v = 0.0f; memcpy(&_v, &_j74d_bf[image_id][_k], 4);
                      fprintf(stderr, "%s%.4g", _k ? "," : "", (double)_v); }
                  fprintf(stderr, " i16=");
                  for (uint32_t _k = 0; _k < 8u; _k++) fprintf(stderr, "%s%d", _k ? "," : "", _j74d_bi[image_id][_k]);
              }
              fprintf(stderr, "\n"); fflush(stderr);
              for (uint32_t _k = 0; _k < 8u; _k++) {
                  _j74d_f[image_id][_k] = _j74d_bf[image_id][_k] = 0u; _j74d_i[image_id][_k] = _j74d_bi[image_id][_k] = 0; }
          }
      }
    }
    /* dia 74l (PS3_JOB_X=1): fim da execucao do mix final -- pico da saida e a
     * lista do que ESTA execucao leu (G) e escreveu (P), na ordem: endereco, tamanho,
     * pico float do bloco; blocos de ate' 64 B trazem as 2 primeiras palavras e os de
     * parametro mostram com "!" as palavras que mudaram desde a leitura anterior do
     * mesmo endereco. Imprime a 1a execucao de cada trecho (mudo -> com som e ao
     * contrario), as 300 primeiras de cada trecho com som e depois 1 em 100.
     * Resposta a "o que o mixer leu no tick em que a musica passou e no tick em que
     * ele a zerou". */
    if (_jx_own) {
        g_ps3_jobx.arm = 0;
        uint32_t _xo = size_out, _xm = 0;
        if ((uint64_t)out_ls + _xo > SPU_LS_SIZE) _xo = (out_ls < SPU_LS_SIZE) ? (uint32_t)(SPU_LS_SIZE - out_ls) : 0u;
        if (_xo > 0x8000u) _xo = 0x8000u;   /* FIX: o resto do buffer guarda lixo de bit (NaN) e dominava o pico */
        for (uint32_t _q = 0x100; _q + 4u <= _xo; _q += 4u) {
            uint32_t _a = lsr32(ctx.ls + out_ls + _q) & 0x7FFFFFFFu; if (_a > _xm) _xm = _a; }
        static unsigned _jx_st[2]; static int _jx_cur = -1, _jx_seq = 0;
        int _xk = _xm > 0x3C23D70Au ? 1 : 0;      /* saida acima de 0.01 */
        int _xfor = (_xk != _jx_cur);
        if (_xfor) { _jx_cur = _xk; _jx_st[_xk] = 0; }
        _jx_st[_xk]++;
        /* ioBuffer do job (conteudo de ANTES do run): imprime quando muda em
         * relacao a execucao anterior. Teto de 40 linhas por segundo para o rastro
         * nao engolir o log (as transicoes mudo <-> som passam sempre). */
        static uint32_t _jx_io[32]; static unsigned long long _jx_tw; static unsigned _jx_np;
        int _iochg = 0; uint32_t _ioany = 0;
        if ((uint64_t)io_ls + 0x80u <= SPU_LS_SIZE) {
            for (uint32_t _q = 0; _q < 32u; _q++) {
                uint32_t _w = lsr32(ls + io_ls + _q * 4u); _ioany |= _w;
                if (_w != _jx_io[_q]) { _jx_io[_q] = _w; _iochg = 1; } } }
        _iochg &= (_ioany != 0u);
        extern unsigned long long ps3_ms_now(void);
        unsigned long long _xnow = ps3_ms_now();
        if (_xnow - _jx_tw >= 1000u) { _jx_tw = _xnow; _jx_np = 0; }
        int _ximp = _xfor || (_xk && _jx_st[_xk] <= 300u) || (_jx_st[_xk] % 100u) == 0u || g_ps3_jobx.nch || _iochg;
        if (_ximp && (_xfor || _jx_np < 40u)) {
            _jx_np++;
            float _xf = 0.0f; memcpy(&_xf, &_xm, 4);
            fprintf(stderr, "[jobx] at=%llu seq=%d pk=%.4g st=%u h:", _xnow, _jx_seq++, (double)_xf, _jx_st[_xk]);
            for (uint32_t _q = 0; _q < 0x40u && out_ls + _q + 4u <= SPU_LS_SIZE; _q += 4u)
                fprintf(stderr, " %08X", lsr32(ctx.ls + out_ls + _q));
            if (_iochg) { fprintf(stderr, " io:");
                for (uint32_t _q = 0; _q < 16u; _q++) fprintf(stderr, " %08X", _jx_io[_q]); }
            fprintf(stderr, " |");
            for (int _i = 0; _i < g_ps3_jobx.n; _i++) {
                const struct ps3_jobx_rec *_xr = &g_ps3_jobx.r[_i];
                float _pf = 0.0f; memcpy(&_pf, &_xr->pk, 4);
                fprintf(stderr, " %c%08X/%u/%.3g", _xr->put ? 'P' : 'G', _xr->ea, _xr->sz, (double)_pf);
                if (!_xr->put && _xr->sz == 1536u) fprintf(stderr, "~%08X", _xr->cs);
                if (_xr->sz <= 64u) fprintf(stderr, "{%08X %08X}", _xr->w0, _xr->w1);
                for (int _c = 0; _c < _xr->nch; _c++) fprintf(stderr, "!%u=%g", _xr->ci[_c], (double)_xr->cv[_c]);
            }
            if (g_ps3_jobx.n >= PS3_JOBX_N) fprintf(stderr, " (+transferencias nao registradas)");
            fprintf(stderr, "\n");
        }
        g_ps3_jobx.n = 0; g_ps3_jobx.nch = 0;
    }
    /* FIX dia 54 (SPURS_JOB_INOUT_WB=1): com useInOutBuffer = 1 o buffer de
     * entrada do job tambem e de saida -- o jm2 o devolve a memoria pelos
     * MESMOS elementos da lista DMA depois da execucao. O HLE carregava a lista
     * e jogava o buffer fora: o que o job escrevesse ali nunca chegava ao PPU
     * (o job de audio do CRI Atom, bin 0x01150000, tem useInOutBuffer = 1).
     * Devolve so os elementos que o job alterou (16 em 16 bytes, como a lista
     * foi carregada); `ls` ainda guarda o conteudo de ANTES do run. */
    unsigned _f54_wb = 0;
    { static int _f54wb = -1; if (_f54wb < 0) _f54wb = ps3_env_once("SPURS_JOB_INOUT_WB") ? 1 : 0;
      if (_f54wb && use_io && io_used) {
          uint32_t _cur = io_ls;
          for (uint32_t i = 0; i < n_dma; i++) {
              uint64_t e  = g64(dma_base + i * 8u);
              uint32_t sz = (uint32_t)((e >> 32) & 0x7FFFu), eal = (uint32_t)e;
              if (!sz || !eal) continue;
              uint32_t _rsz = (sz + 15u) & ~15u;
              if (_cur + _rsz > SPU_LS_SIZE) break;
              if (memcmp(ctx.ls + _cur, ls + _cur, _rsz) != 0) {
                  memcpy(vm_base + eal, ctx.ls + _cur, sz); _f54_wb++; }
              _cur += _rsz; } } }
    /* TEMP SPURS_JOB_LSWORD=<img>:<lsa>: after a job of that image, print the
     * LS word at lsa and every other LS offset holding the same value. */
    { static int img = -2; static uint32_t lsa; static int n = 0;
      if (img == -2) { const char* e = ps3_env_once("SPURS_JOB_LSWORD"); img = -1;
          if (e) { img = atoi(e); const char* c = strchr(e, ':'); lsa = c ? (uint32_t)strtoul(c + 1, 0, 16) : 0; } }
      if (img == image_id && n++ < 3) {
          const uint8_t* q = ctx.ls + (lsa & 0x3FFFC);
          uint32_t v = ((uint32_t)q[0] << 24) | ((uint32_t)q[1] << 16) | ((uint32_t)q[2] << 8) | q[3];
          fprintf(stderr, "[lsword] img=%d job=0x%08X LS[0x%05X]=0x%08X io=0x%05X also at:", image_id, job_ea, lsa, v, io_ls);
          for (uint32_t o = 0; o + 4 <= SPU_LS_SIZE; o += 4) {
              const uint8_t* p = ctx.ls + o;
              if (o != (lsa & 0x3FFFC) && ((uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]) == v)
                  fprintf(stderr, " 0x%05X", o);
          }
          fprintf(stderr, "\n");
      } }
    s_job_ls_valid = 1;

    g_spurs_job_mbox      = spu_channel_has_data(&ctx.ch_out_mbox)
                          ? ctx.ch_out_mbox.value : 0;
    g_spurs_job_mbox_intr = spu_channel_has_data(&ctx.ch_out_intr_mbox)
                          ? ctx.ch_out_intr_mbox.value : 0;
    g_spurs_job_mbox_valid = g_spurs_job_mbox || g_spurs_job_mbox_intr;
    { uint32_t _cb = g32(job_ea + 0x4C);
      g_spurs_job_cmd = _cb ? (g32(_cb) >> 16) : 0; }
    if (_f53_dump) {
        uint32_t _nz = 0, _cnt = 0, _inz = 0, _icnt = 0; float _pk = 0.0f;
        for (uint32_t o = 0; o + 4u <= size_out && o < 0x8000u; o += 4u) {
            uint32_t _w = lsr32(ctx.ls + out_ls + o); _cnt++;
            if (_w & 0x7FFFFFFFu) { _nz++; uint32_t _a = _w & 0x7FFFFFFFu; float _f;
                memcpy(&_f, &_a, 4); if (_f < 0) _f = -_f; if (_f > _pk) _pk = _f; } }
        for (uint32_t o = 0; o + 4u <= io_used && o < 0x2000u; o += 4u) {
            _icnt++; if (lsr32(ctx.ls + io_ls + o) & 0x7FFFFFFFu) _inz++; }
        fprintf(stderr, "  pos: io nz=%u/%u | out nz=%u/%u pk=%.5f | status=0x%X stop=0x%X pc=0x%05X mbox=0x%08X\n",
                _inz, _icnt, _nz, _cnt, (double)_pk, ctx.status, ctx.stop_code,
                (uint32_t)ctx.pc, g_spurs_job_mbox);
        /* dia 54: o que sobrou do contexto depois do crt (ele guarda o ponteiro
         * da interface e zera os 28 bits baixos de +0x14), quantas palavras o
         * job mudou no buffer de entrada/saida, quantos elementos foram
         * devolvidos a memoria e o numero de passos do lift. */
        { uint32_t _dif = 0;
          for (uint32_t o = 0; o + 4u <= io_used && o < 0x2000u; o += 4u)
              if (lsr32(ctx.ls + io_ls + o) != lsr32(ls + io_ls + o)) _dif++;
          fprintf(stderr, "  ctx pos: +10=%08X +14=%08X +18=%08X +1C=%08X +20=%08X +24=%08X steps=%u | io mudou=%u palavras | inout devolvidos=%u elementos\n",
                  lsr32(ctx.ls + ctx_ls + 0x10), lsr32(ctx.ls + ctx_ls + 0x14),
                  lsr32(ctx.ls + ctx_ls + 0x18), lsr32(ctx.ls + ctx_ls + 0x1C),
                  lsr32(ctx.ls + ctx_ls + 0x20), lsr32(ctx.ls + ctx_ls + 0x24),
                  ctx.steps, _dif, _f54_wb); }
        for (uint32_t o = 0; o < io_used && o < 0x80u; o += 4u) {
            if ((o & 15u) == 0) fprintf(stderr, "  ioPos+%02X:", o);
            fprintf(stderr, " %08X", lsr32(ctx.ls + io_ls + o)); }
        fprintf(stderr, "\n"); fflush(stderr); }
    { static int s_t = -1; if (s_t < 0) s_t = ps3_env_once("SPURS_JOB_MBOX") ? 1 : 0;
      static int n = 0;
      if (s_t && PS3_LOG_FIRST(n, 16) && g_spurs_job_mbox_valid)
          fprintf(stderr, "[spurs-job] job 0x%08X posted mbox=0x%08X intr=0x%08X\n",
                  job_ea, g_spurs_job_mbox, g_spurs_job_mbox_intr); }

    if (ps3_env_once("SPURS_JOB_DUMP")) {
        fprintf(stderr, "[spurs-job] job 0x%08X exit: status=0x%X stop=0x%X pc=0x%05X\n",
                job_ea, ctx.status, ctx.stop_code, ctx.pc);
        /* Post-run view of the same command block: the game polls result/status
         * fields the job writes back -- a before/after diff shows whether the
         * handler delivered its completion or the PPU waits on stale state. */
        if (dump_cmd) {
            fprintf(stderr, "[spurs-job]   cmdblock @0x%08X AFTER:", dump_cmd);
            for (int o = 0; o < 64; o += 4) {
                if ((o & 15) == 0) fprintf(stderr, "\n      +%02X:", o);
                fprintf(stderr, " %08X", g32(dump_cmd + o));
            }
            fprintf(stderr, "\n");
        }
        fflush(stderr);
    }

    spu_mfc_release(&ctx);
    spu_coh_unregister(&ctx);   /* stack local: out of the reserver set */
    { extern void spu_mfc_release(spu_context*); spu_mfc_release(&ctx); }
    free(ls);
    return 0;
}
