/* ps3_jobx.h -- rastro POR EXECUCAO do mix final do CRI Atom (dia 74l).
 *
 * Definido a parte porque quem REGISTRA as transferencias e' spu_dma.h (compilado
 * em spu_channels.c) e quem IMPRIME no fim da execucao e' spurs_job.c: os dois
 * precisam do mesmo registro. Ativo so' com PS3_JOB_X=1; sem a variavel o custo
 * e' uma comparacao por transferencia. */

#ifndef SPU_JOBX_H
#define SPU_JOBX_H

#include <stdint.h>

#define PS3_JOBX_N 160      /* transferencias registradas por execucao */
#define PS3_JOBX_K 24       /* enderecos de blocos de parametro lembrados */
#define PS3_JOBX_W 400      /* palavras por bloco lembrado (1584 B = 396) */
#define PS3_JOBX_C 6        /* mudancas reportadas por leitura */

#ifdef __cplusplus
extern "C" {
#endif

struct ps3_jobx_rec {
    uint32_t ea, sz;        /* endereco e tamanho da transferencia */
    float pk;               /* pico float plausivel do bloco (0 se nao houver) */
    uint32_t cs;            /* soma das palavras: assinatura do conteudo do bloco */
    uint32_t w0, w1;        /* duas primeiras palavras (big-endian) */
    uint16_t put;           /* 1 = escrita, 0 = leitura */
    int16_t nch;            /* palavras que mudaram desde a leitura anterior */
    uint16_t ci[PS3_JOBX_C];/* indices das que mudaram */
    float cv[PS3_JOBX_C];   /* novos valores, lidos como float */
};

struct ps3_jobx {
    int on;                 /* PS3_JOB_X=1 */
    int arm;                /* 1 enquanto spurs_job.c executa a imagem 2 */
    int n;                  /* registros da execucao corrente */
    struct ps3_jobx_rec r[PS3_JOBX_N];
    int nch;                /* execucoes com mudanca em bloco de parametro */
    uint32_t kea[PS3_JOBX_K], ksz[PS3_JOBX_K];
    uint32_t kw[PS3_JOBX_K][PS3_JOBX_W];
};

extern struct ps3_jobx g_ps3_jobx;

#ifdef __cplusplus
}
#endif

#endif
