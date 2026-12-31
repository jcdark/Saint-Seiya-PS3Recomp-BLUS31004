/* Switch: so' o necessario para cellFiber (troca de pilha) e para os tipos dos tratadores de sinal. */
#ifndef NX_UCONTEXT_H
#define NX_UCONTEXT_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct { uint64_t regs[31], sp, pc, pstate, fault_address; } mcontext_t;
typedef struct { void* ss_sp; int ss_flags; size_t ss_size; } nx_stack_t;
typedef struct ucontext_t {
    uint64_t r[12];      /* x19-x30 */
    uint64_t d[8];       /* d8-d15 */
    uint64_t sp;
    void (*fn)(void);
    struct ucontext_t* uc_link;
    nx_stack_t uc_stack;
    mcontext_t uc_mcontext;
} ucontext_t;
int  getcontext(ucontext_t* u);
int  setcontext(const ucontext_t* u);
void makecontext(ucontext_t* u, void (*fn)(void), int argc, ...);
int  swapcontext(ucontext_t* de, const ucontext_t* para);
#ifdef __cplusplus
}
#endif
#endif
