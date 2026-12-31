/* [dk46] Compilacao guiada pelo uso: na versao que mede (constroi_pgo_v1.py mede), grava os contadores do codigo do jogo em pgo_NNN.cnt
 * quando aparece o arquivo pgo.ped. Na versao comum os contadores nao existem e isto nao faz nada. Leitura: ferramentas/pgo_junta_v1.py */
#include <stdio.h>
#include <unistd.h>
#include <stdint.h>
int __llvm_profile_runtime;
extern uint64_t __start___llvm_prf_cnts[] __attribute__((weak)), __stop___llvm_prf_cnts[] __attribute__((weak));
void nx_pgo_confere(void)
{
    static int n; if (!__start___llvm_prf_cnts || access("pgo.ped", 0)) return;
    char s[24]; snprintf(s, sizeof s, "pgo_%03d.cnt", n++); FILE* f = fopen(s, "wb"); if (!f) return;
    const size_t k = __stop___llvm_prf_cnts - __start___llvm_prf_cnts, g = fwrite(__start___llvm_prf_cnts, 8, k, f); const int e = fclose(f);
    remove("pgo.ped"); fprintf(stderr, "[pgo] %s: %u contadores%s\n", s, (unsigned)k, g == k && !e ? "" : " (ERRO ao gravar)");
}
