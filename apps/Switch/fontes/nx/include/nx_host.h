#ifndef NX_HOST_H
#define NX_HOST_H
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
void     nx_inicia(void);                       /* registro, ambiente.txt */
uint8_t* nx_janela(void);                       /* 4 GB + guarda, alinhada em 4 GB; nada comprometido */
int      nx_compromete(uint64_t ea, uint64_t n);/* 0 = ok; zera o que e' novo */
int      nx_janela_base(void);                  /* compromete o que a PS3 tem sempre */
void     nx_memoria(const char* onde);
unsigned GetPrivateProfileIntA(const char* sec, const char* k, int padrao, const char* arq);
int      WritePrivateProfileStringA(const char* sec, const char* k, const char* v, const char* arq);
#ifdef __cplusplus
}
#endif
#endif
