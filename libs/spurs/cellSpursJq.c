/*
 * ps3recomp - cellSpursJq HLE implementation
 *
 * SPURS Job Queue — manages job submission and tracking.
 * Cada push carrega um CellSpursJobHeader cujo eaBinary aponta para o job
 * binary liftado do titulo: o job e executado de verdade (sincrono, na
 * thread do push) via spu_workload_dispatch_job, e em seguida marcado como
 * completo para o Wait/TryWait do modulo.
 */

#include "cellSpursJq.h"
#include "../../runtime/ppu/ppu_memory.h"   /* GUEST_PTR, vm_write e vm_read: EA -> host */
#include "../../runtime/spu/spu_workload.h" /* spu_workload_dispatch_job, spu_elf_image_size */
#include <stdio.h>
#include <string.h>

/* Internal state */

typedef struct {
    int in_use;
    u32 maxJobs;
    u32 jobCount;       /* number of pending (not-yet-completed) jobs */
    u32 nextJobId;
    u32 submitCount;    /* total jobs submitted over lifetime */
    u32 completeCount;  /* total jobs completed over lifetime */
    /*
     * Per-job completion ring: tracks the last CELL_SPURS_JQ_MAX_JOBS
     * job IDs that have completed.  Wait/TryWait check this.
     */
    u32 completedIds[CELL_SPURS_JQ_MAX_JOBS];
    u32 completedHead;  /* next write position in the ring */
} JqState;

static JqState s_queues[CELL_SPURS_JQ_MAX_QUEUES];

/* Check whether a job ID has completed in the given queue */
static int jq_is_completed(const JqState* q, CellSpursJobId id)
{
    /* Job ID 0 is invalid / never assigned */
    if (id == 0) return 0;

    for (int i = 0; i < CELL_SPURS_JQ_MAX_JOBS; i++) {
        if (q->completedIds[i] == id)
            return 1;
    }
    return 0;
}

/* Record a job as completed */
static void jq_mark_completed(JqState* q, CellSpursJobId id)
{
    q->completedIds[q->completedHead] = id;
    q->completedHead = (q->completedHead + 1) % CELL_SPURS_JQ_MAX_JOBS;
    q->completeCount++;
    if (q->jobCount > 0)
        q->jobCount--;
}

static int jq_alloc(void)
{
    for (int i = 0; i < CELL_SPURS_JQ_MAX_QUEUES; i++) {
        if (!s_queues[i].in_use) return i;
    }
    return -1;
}

/* API */

s32 cellSpursJobQueueAttributeInitialize(CellSpursJobQueueAttribute* attr)
{
    attr = GUEST_PTR(attr, CellSpursJobQueueAttribute*);
    if (!attr) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    memset(attr, 0, sizeof(*attr));
    attr->maxJobs = 64;
    attr->maxGrab = 1;
    /* Default priority: normal on all SPUs */
    for (int i = 0; i < 8; i++)
        attr->priorities[i] = CELL_SPURS_JQ_PRIORITY_NORMAL;

    return CELL_OK;
}

s32 cellSpursJobQueueAttributeSetMaxGrab(CellSpursJobQueueAttribute* attr, u32 maxGrab)
{
    attr = GUEST_PTR(attr, CellSpursJobQueueAttribute*);
    if (!attr) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;
    attr->maxGrab = maxGrab;
    return CELL_OK;
}

s32 cellSpursCreateJobQueue(void* spurs, CellSpursJobQueue* jq,
                            const CellSpursJobQueueAttribute* attr,
                            void* buffer, u32 bufferSize)
{
    attr = GUEST_PTR(attr, const CellSpursJobQueueAttribute*);
    jq = GUEST_PTR(jq, CellSpursJobQueue*);
    (void)spurs; (void)buffer; (void)bufferSize;
    printf("[cellSpursJq] CreateJobQueue()\n");

    if (!jq || !attr) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    int slot = jq_alloc();
    if (slot < 0) return (s32)CELL_SPURS_JQ_ERROR_OUT_OF_MEMORY;

    memset(&s_queues[slot], 0, sizeof(JqState));
    s_queues[slot].in_use = 1;
    /* O layout do atributo do jogo pode divergir do nosso; maxJobs=0 travaria
     * todo push com QUEUE_FULL. Default generico nesse caso. */
    s_queues[slot].maxJobs = attr->maxJobs ? attr->maxJobs : (u32)CELL_SPURS_JQ_MAX_JOBS;
    printf("[cellSpursJq] CreateJobQueue: slot=%d maxJobs(attr)=%u -> %u\n",
           slot, attr->maxJobs, s_queues[slot].maxJobs);
    s_queues[slot].jobCount = 0;
    s_queues[slot].nextJobId = 1;
    s_queues[slot].submitCount = 0;
    s_queues[slot].completeCount = 0;
    s_queues[slot].completedHead = 0;

    *jq = (u32)slot;
    return CELL_OK;
}

s32 cellSpursDestroyJobQueue(CellSpursJobQueue* jq)
{
    jq = GUEST_PTR(jq, CellSpursJobQueue*);
    if (!jq) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    u32 slot = *jq;
    if (slot >= CELL_SPURS_JQ_MAX_QUEUES || !s_queues[slot].in_use)
        return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    printf("[cellSpursJq] DestroyJobQueue(%u)\n", slot);
    s_queues[slot].in_use = 0;
    return CELL_OK;
}

/* Host-pointer core. cellSpursJobQueuePort2PushSync reads the queue id out of
 * the port into a LOCAL and pushes with its address, so it cannot go through
 * the entry point -- that translates its argument as a guest EA and would
 * resolve a host stack address to a nonsense queue slot. Same shape as
 * cellHttpUtil's escape core. */
static s32 jq_push_host(const u32* jq, const void* job,
                        u32 jobSize, u32 tag, u32* id_ea)
{
    (void)job; (void)jobSize; (void)tag;

    if (!jq) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    u32 slot = *jq;
    if (slot >= CELL_SPURS_JQ_MAX_QUEUES || !s_queues[slot].in_use)
        return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    JqState* q = &s_queues[slot];

    if (q->jobCount >= q->maxJobs)
        return (s32)CELL_SPURS_JQ_ERROR_QUEUE_FULL;

    u32 jobId = q->nextJobId++;
    q->jobCount++;
    q->submitCount++;

    if (id_ea) vm_write32((u32)(uintptr_t)id_ea, jobId);

    /*
     * Job is immediately "complete" since we don't execute SPU code,
     * but we now record completion so Wait/TryWait can track it.
     */
    jq_mark_completed(q, jobId);

    return CELL_OK;
}

s32 cellSpursJobQueuePush(CellSpursJobQueue* jq, const void* job,
                          u32 jobSize, u32 tag, CellSpursJobId* id)
{
    return jq_push_host(GUEST_PTR(jq, const u32*), job, jobSize, tag, id);
}

s32 cellSpursJobQueuePushJob(CellSpursJobQueue* jq, const CellSpursJob256* job,
                             u32 tag, CellSpursJobId* id)
{
    return cellSpursJobQueuePush(jq, job, sizeof(CellSpursJob256), tag, id);
}

s32 cellSpursJobQueuePort2Create(CellSpursJobQueue* jq, CellSpursJobQueuePort* port)
{
    port = GUEST_PTR(port, CellSpursJobQueuePort*);
    jq = GUEST_PTR(jq, CellSpursJobQueue*);
    if (!jq || !port) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;
    *port = *jq; /* Port is just a reference to the queue */
    return CELL_OK;
}

s32 cellSpursJobQueuePort2Destroy(CellSpursJobQueuePort* port)
{
    (void)port;
    return CELL_OK;
}

s32 cellSpursJobQueuePort2PushSync(CellSpursJobQueuePort* port,
                                   const void* job, u32 jobSize,
                                   u32 tag, CellSpursJobId* id)
{
    port = GUEST_PTR(port, CellSpursJobQueuePort*);
    if (!port) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;
    CellSpursJobQueue jq = *port;
    return jq_push_host((const u32*)&jq, job, jobSize, tag, id);
}

s32 cellSpursJobQueueSendSignal(CellSpursJobQueue* jq, CellSpursJobId id)
{
    (void)jq; (void)id;
    /* No-op: jobs are already complete */
    return CELL_OK;
}

s32 cellSpursJobQueueWait(CellSpursJobQueue* jq, CellSpursJobId id)
{
    jq = GUEST_PTR(jq, CellSpursJobQueue*);
    if (!jq) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    u32 slot = *jq;
    if (slot >= CELL_SPURS_JQ_MAX_QUEUES || !s_queues[slot].in_use)
        return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    const JqState* q = &s_queues[slot];

    /*
     * If no jobs have ever been submitted, treat as an error —
     * nothing can complete if nothing was pushed.
     */
    if (q->submitCount == 0)
        return (s32)CELL_SPURS_JQ_ERROR_JOB_NOT_FOUND;

    if (!jq_is_completed(q, id))
        return (s32)CELL_SPURS_JQ_ERROR_JOB_NOT_FOUND;

    return CELL_OK;
}

s32 cellSpursJobQueueTryWait(CellSpursJobQueue* jq, CellSpursJobId id)
{
    jq = GUEST_PTR(jq, CellSpursJobQueue*);
    if (!jq) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    u32 slot = *jq;
    if (slot >= CELL_SPURS_JQ_MAX_QUEUES || !s_queues[slot].in_use)
        return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    const JqState* q = &s_queues[slot];

    /* No jobs submitted yet — return BUSY */
    if (q->submitCount == 0)
        return (s32)CELL_SPURS_JQ_ERROR_BUSY;

    if (!jq_is_completed(q, id))
        return (s32)CELL_SPURS_JQ_ERROR_BUSY;

    return CELL_OK;
}

s32 cellSpursJobQueueGetCount(CellSpursJobQueue* jq, u32* count)
{
    jq = GUEST_PTR(jq, CellSpursJobQueue*);
    if (!jq || !count) return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    u32 slot = *jq;
    if (slot >= CELL_SPURS_JQ_MAX_QUEUES || !s_queues[slot].in_use)
        return (s32)CELL_SPURS_JQ_ERROR_INVALID_ARGUMENT;

    vm_write32((u32)(uintptr_t)count, s_queues[slot].jobCount);
    return CELL_OK;
}

s32 cellSpursJobQueueSemaphoreTryAcquire(CellSpursJobQueue* jq)
{
    (void)jq;
    return CELL_OK;
}

/* ------------------------------------------------------------------------
 * Variantes importadas pelo BLUS31004: o CRI Server Manager usa Job Queue
 * logo no boot (log: [hle] UNRESOLVED NID 0x983BE7FC/0xCF89F218/0xC39173A4/
 * 0xFACB3CED). O body do push e um CellSpursJobHeader real (SDK
 * job_descriptor.h) cujo eaBinary aponta para jobchain binaries crus
 * embutidos no EBOOT (0x113B700/0x1153E80/0x1150000 confirmados no boot 14,
 * tamanhos no sizeBinary u16 @0x08). O trabalho e real (CRI decripta/
 * decomprime): le o descriptor, procura o binario no registry de workloads
 * liftados e executa SINCRONAMENTE na thread do push -- um jobchain roda ate
 * acabar e volta ao manager, e a ordem de push e a ordem do chain.
 * Os binarios nao liftados sao dumpados pelo proprio runtime
 * (SPU_DUMP_MISS=<dir>) para o ciclo wrap->lift->registro.
 * O jogo cria o port sem Port2Create (slot_em_port=0): aceita incondicional
 * e o Sync dele e incondicional, igual antes; o bookkeeping interno do
 * modulo continua marcando cada job como completo no momento do push.
 * ---------------------------------------------------------------------- */
static s32 jq_log_push(const char* quem, CellSpursJobQueuePort* port_ea,
                       const void* jobBody, u32 jobSize)
{
    const u32* slot = GUEST_PTR(port_ea, const u32*);
    u32 valor = slot ? *slot : 0xFFFFFFFFu;

    static unsigned long long push_n = 0, run_n = 0;
    ++push_n;

    u32 body_ea = (u32)(uintptr_t)jobBody;
    if (body_ea && jobSize >= 0x10) {
        u32 ea_hi    = vm_read32(body_ea);              /* u64 eaBinary: word alto */
        u32 ea_bin   = vm_read32(body_ea + 4) & ~1u;    /* word baixo; bit 0 = cache-inhibit */
        u32 size_bin = ((u32)vm_read16(body_ea + 8)) << 4; /* u16 sizeBinary, bytes>>4 */
        if (ea_hi == 0 && ea_bin >= 0x10000 && ea_bin < 0x2000000 &&
            size_bin >= 0x40 && size_bin <= 0x30000) {
            const uint8_t* img = GUEST_PTR((const void*)(uintptr_t)ea_bin, const uint8_t*);
            int rodou = spu_workload_dispatch_job(img, size_bin, body_ea, jobSize);
            if (rodou) ++run_n;
            if (push_n <= 24 || push_n % 4096 == 0)
                printf("[cellSpursJq] %s port=%p slot=%u job=%08x bin=%08x+%u -> %s (push #%llu, rodados %llu)\n",
                       quem, (const void*)(uintptr_t)port_ea, valor, body_ea,
                       ea_bin, size_bin, rodou ? "EXECUTADO" : "nao liftado",
                       push_n, run_n);
            return CELL_OK;
        }
    }
    if (push_n <= 24 || push_n % 4096 == 0)
        printf("[cellSpursJq] %s port=%p slot=%u size=%u -> sem descriptor no body (push #%llu)\n",
               quem, (const void*)(uintptr_t)port_ea, valor, jobSize, push_n);
    return CELL_OK;
}

s32 _cellSpursCreateJobQueueWithJobDescriptorPool(void* spurs, CellSpursJobQueue* jq,
                                                  const CellSpursJobQueueAttribute* attr,
                                                  const void* jobDescriptorPool, u32 poolSize)
{
    (void)jobDescriptorPool; (void)poolSize;
    /* buffer/bufferSize do CreateJobQueue sao ignorados pelo modulo */
    s32 rc = cellSpursCreateJobQueue(spurs, jq, attr, 0, 0);
    const u32* jqv = GUEST_PTR(jq, const u32*);
    printf("[cellSpursJq] CreateJQWithPool spurs=%p jq_ea=%p slot_em_jq=%s -> rc=%d\n",
           spurs, (const void*)(uintptr_t)jq, jqv ? "valido" : "nulo", (int)rc);
    return rc;
}

s32 _cellSpursJobQueuePort2PushJobBody(CellSpursJobQueuePort* port, const void* jobBody,
                                       u32 jobSize)
{
    return jq_log_push("PushJobBody", port, jobBody, jobSize);
}

s32 _cellSpursJobQueuePort2CopyPushJobBody(CellSpursJobQueuePort* port, const void* jobBody,
                                           u32 jobSize, u32 copySize)
{
    (void)copySize; /* sem execucao em SPU, copiar ou nao e equivalente */
    return jq_log_push("CopyPushJobBody", port, jobBody, jobSize);
}

s32 cellSpursJobQueuePort2Sync(CellSpursJobQueuePort* port)
{
    (void)port; /* todo job ja esta completo no momento do push */
    return CELL_OK;
}
