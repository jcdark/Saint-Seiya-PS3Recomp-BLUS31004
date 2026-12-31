/* Partes da memoria do jogo que existem desde a partida. O resto vem de vm_commit (sys_memory, pilhas, audio). */
#include "../ps3recomp/runtime/memory/vm.h"
#include "nx_host.h"
int nx_janela_base(void)
{
    const struct { uint32_t ea, n; } FIXO[] = {
        /* O sistema so' da' 10 objetos de memoria por processo: faixas vizinhas vao num objeto so'. */
        { 0x00000000u, 0x1F000000u },               /* principal + TLS das linhas + sys_memory (213 MB) */
        { VM_HLE_INJECT_BASE, VM_HLE_INJECT_SIZE }, { VM_HLE_HEAP_BASE, VM_HLE_HEAP_SIZE + VM_AUDIO_SIZE },
        { 0xC0000000u, 0x10000000u },               /* memoria de video */
        { VM_STACK_BASE, 0x04000000u }, { VM_CB_STACK_BASE, VM_CB_STACK_REGION },
        { 0xE0000000u, 0x00800000u } };             /* + as pontas, abaixo */             /* janelas das SPU */
    for (unsigned i = 0; i < sizeof FIXO / sizeof FIXO[0]; i++) if (nx_compromete(FIXO[i].ea, FIXO[i].n)) return -1;
    if (nx_compromete(0xFFE00000ull, 0x400000)) return -1;      /* [dk31] o jogo le 8 bytes em FFFFFFFF: fim da janela e comeco da seguinte */
    nx_memoria("janela pronta"); { extern void nx_vigia_inicia(void); nx_vigia_inicia(); }
    return 0;
}
