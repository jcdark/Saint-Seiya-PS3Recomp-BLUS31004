// swapcontext/setcontext do Switch: guarda x19-x30, d8-d15 e a pilha.
    .text
    .global swapcontext
    .type swapcontext,%function
swapcontext:
    stp x19,x20,[x0,#0]
    stp x21,x22,[x0,#16]
    stp x23,x24,[x0,#32]
    stp x25,x26,[x0,#48]
    stp x27,x28,[x0,#64]
    stp x29,x30,[x0,#80]
    stp d8,d9,[x0,#96]
    stp d10,d11,[x0,#112]
    stp d12,d13,[x0,#128]
    stp d14,d15,[x0,#144]
    mov x9,sp
    str x9,[x0,#160]
    mov x0,x1
    .global setcontext
    .type setcontext,%function
setcontext:
    ldp x19,x20,[x0,#0]
    ldp x21,x22,[x0,#16]
    ldp x23,x24,[x0,#32]
    ldp x25,x26,[x0,#48]
    ldp x27,x28,[x0,#64]
    ldp x29,x30,[x0,#80]
    ldp d8,d9,[x0,#96]
    ldp d10,d11,[x0,#112]
    ldp d12,d13,[x0,#128]
    ldp d14,d15,[x0,#144]
    ldr x9,[x0,#160]
    mov sp,x9
    mov x0,#0
    ret
    .global nx_fibra_entra
    .type nx_fibra_entra,%function
nx_fibra_entra:
    mov x0,x19
    b nx_fibra_corpo
