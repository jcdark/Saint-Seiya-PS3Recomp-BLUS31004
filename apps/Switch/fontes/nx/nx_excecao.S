// [dk29] Leitura ou escrita em pedaco vazio da janela do jogo. No PC (vm_commit_veh) e no Eden isso vale zero e o jogo conta com isso; o console encerra o programa.
// Aqui o pedaco e' criado zerado (nx_buraco, em nx_host.c) e a instrucao roda de novo. Outro tipo de falha segue para o tratador normal da libnx.
// Fica em .text.unlikely, logo depois da entrada (em .crt0 ela cairia ANTES do _start e o programa nem abriria): um desvio longo passaria por um atalho do ligador que estraga x16/x17 do codigo interrompido.
// Na entrada: w0 = tipo, x1 = quadro do sistema (x0-x8, lr, sp, pc, pstate, afsr0, afsr1, esr, far). O sistema so' devolve esses; o resto e' guardado aqui.
    .section .text.unlikely.nx_exc, "ax", %progbits
    .global __wrap___libnx_exception_entry
    .type __wrap___libnx_exception_entry, %function
    .balign 16
__wrap___libnx_exception_entry:
    cbz x1, 9f
    cmp w0, #0x101
    b.ne 9f
    ldr w2, [x1, #108]
    lsr w2, w2, #26
    cmp w2, #0x24                       // falha de dados
    b.ne 9f
    adrp x3, nx_pilha_exc
    add x3, x3, :lo12:nx_pilha_exc
    add x3, x3, #0x8000
    mov x4, sp
    mov sp, x3
    stp x0, x1, [sp, #-16]!
    mrs x5, fpsr
    stp x4, x5, [sp, #-16]!
    stp x9, x10, [sp, #-16]!
    stp x11, x12, [sp, #-16]!
    stp x13, x14, [sp, #-16]!
    stp x15, x16, [sp, #-16]!
    stp x17, x18, [sp, #-16]!
    stp q0, q1, [sp, #-32]!
    stp q2, q3, [sp, #-32]!
    stp q4, q5, [sp, #-32]!
    stp q6, q7, [sp, #-32]!
    stp q8, q9, [sp, #-32]!
    stp q10, q11, [sp, #-32]!
    stp q12, q13, [sp, #-32]!
    stp q14, q15, [sp, #-32]!
    stp q16, q17, [sp, #-32]!
    stp q18, q19, [sp, #-32]!
    stp q20, q21, [sp, #-32]!
    stp q22, q23, [sp, #-32]!
    stp q24, q25, [sp, #-32]!
    stp q26, q27, [sp, #-32]!
    stp q28, q29, [sp, #-32]!
    stp q30, q31, [sp, #-32]!
    ldr x0, [x1, #112]
    ldr x1, [x1, #88]
    bl nx_buraco
    mov w6, w0
    ldp q30, q31, [sp], #32
    ldp q28, q29, [sp], #32
    ldp q26, q27, [sp], #32
    ldp q24, q25, [sp], #32
    ldp q22, q23, [sp], #32
    ldp q20, q21, [sp], #32
    ldp q18, q19, [sp], #32
    ldp q16, q17, [sp], #32
    ldp q14, q15, [sp], #32
    ldp q12, q13, [sp], #32
    ldp q10, q11, [sp], #32
    ldp q8, q9, [sp], #32
    ldp q6, q7, [sp], #32
    ldp q4, q5, [sp], #32
    ldp q2, q3, [sp], #32
    ldp q0, q1, [sp], #32
    ldp x17, x18, [sp], #16
    ldp x15, x16, [sp], #16
    ldp x13, x14, [sp], #16
    ldp x11, x12, [sp], #16
    ldp x9, x10, [sp], #16
    ldp x4, x5, [sp], #16
    msr fpsr, x5
    ldp x0, x1, [sp], #16
    mov sp, x4
    cbnz w6, 9f
    mov w0, wzr
    svc 0x28                            // svcReturnFromException(0): repete a instrucao
9:  b __real___libnx_exception_entry
    .size __wrap___libnx_exception_entry, . - __wrap___libnx_exception_entry

// int nx_prova_buraco(void* vazio): 0 = a leitura voltou e nenhum registrador mudou
    .section .text.nx_prova_buraco, "ax", %progbits
    .global nx_prova_buraco
    .type nx_prova_buraco, %function
    .balign 16
nx_prova_buraco:
    stp x18, x30, [sp, #-16]!
    .irp r, 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18
    mov x\r, #(0x1100 + \r)
    .endr
    .irp r, 0,1,2,3,4,5,6,7,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    movi v\r\().16b, #(0x40 + \r)
    .endr
    mov x30, #0x77
    cmp x1, x1                          // Z ligado antes da falha
    ldr x0, [x0]
    b.ne 81f
    cbnz x0, 82f
    .irp r, 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18
    mov x0, #(0x1100 + \r)
    cmp x\r, x0
    mov w0, #(0x100 + \r)
    b.ne 7f
    .endr
    cmp x30, #0x77
    b.ne 83f
    .irp r, 0,1,2,3,4,5,6,7,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    mov x1, v\r\().d[0]
    mov x2, v\r\().d[1]
    mov w3, #(0x40 + \r)
    dup v0.16b, w3
    mov x3, v0.d[0]
    cmp x1, x3
    mov w0, #(0x200 + \r)
    b.ne 7f
    cmp x2, x3
    b.ne 7f
    .endr
    mov w0, #0
    b 7f
81: mov w0, #0x300
    b 7f
82: mov w0, #0x301
    b 7f
83: mov w0, #0x302
7:  ldp x18, x30, [sp], #16
    ret
    .size nx_prova_buraco, . - nx_prova_buraco

    .section .bss.nx_pilha_exc, "aw", %nobits
    .balign 16
    .global nx_pilha_exc
nx_pilha_exc: .skip 0x8000
    .section .note.GNU-stack, "", %progbits
