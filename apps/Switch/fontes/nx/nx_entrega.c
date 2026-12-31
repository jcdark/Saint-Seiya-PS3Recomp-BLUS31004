/* Entregas de comandos a' GPU: conta e troca o tamanho do bloco do driver (NX_BLOCO=KB; padrao 4096; 0 = original, 512 KB). Usa --wrap na ligacao. */
#include <switch.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include <nouveau.h>
u32 nx_entregas;                       /* desde a ultima leitura */
Result __real_nvGpuChannelKickoff(NvGpuChannel* c);
Result __wrap_nvGpuChannelKickoff(NvGpuChannel* c) { __atomic_add_fetch(&nx_entregas, 1, __ATOMIC_RELAXED); return __real_nvGpuChannelKickoff(c); }
int __real_nouveau_pushbuf_new(struct nouveau_client*, struct nouveau_object*, int, uint32_t, bool, struct nouveau_pushbuf**);
int __wrap_nouveau_pushbuf_new(struct nouveau_client* c, struct nouveau_object* o, int nr, uint32_t t, bool im, struct nouveau_pushbuf** p)
{
    const char* e = getenv("NX_BLOCO"); const uint32_t n = e ? (atoi(e) > 0 ? (uint32_t)atoi(e) << 10 : t) : 4096u << 10;
    const int r = __real_nouveau_pushbuf_new(c, o, nr, n, im, p); fprintf(stderr, "[gl] bloco de comandos: %u x %u KB (original %u), retorno %d\n", nr, n >> 10, t >> 10, r); return r;
}
