// Funcoes que no PC moram no backend D3D12 ou no sistema, refeitas para o Switch.
#include <switch.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "nx_host.h"
void ps3_sampler_start(void) {}
extern "C" {
const unsigned char* volatile g_port_aviso = 0;             // [75x28] avisos do Versus (posto pelo codigo convertido)
const unsigned char* volatile g_port_folhas[3] = {0, 0, 0}; // [75x34] folhas de textura do Poseidon
const unsigned char* volatile g_port_cena_fundo = 0; const unsigned char* volatile g_port_cena_camada = 0; volatile unsigned g_port_cena_ver = 0;     // [75x40] tela de cenario
unsigned char* volatile g_port_foto = 0;                    // [75x42] a foto do cenario e' tirada no PC
int ps3_quadros_ler(void) { return 0; }                     // [75x38] o quadro do meio ainda nao existe em deko3d
void ps3_quadros_salvar(int) { /* [dk55] sem opcao no menu: sempre 30 */ }
int posix_memalign(void** p, size_t a, size_t n) { *p = memalign(a, n); return *p ? 0 : 12; }
int timespec_get(struct timespec* t, int base) { clock_gettime(CLOCK_REALTIME, t); return base; }
int pipe(int*) { return -1; }
void ps3_reiniciar_jogo(void)
{
    // [dk31] Encerra o processo (nx_fim). [dk53] Antes disso tenta reabrir pelo carregador (nx_reabrir); se nao der, so' fecha.
    extern int nx_reabrir(void); const int r = nx_reabrir();
    fprintf(stderr, "[nx] reinicio pedido pelo jogo: %s\n", r ? "vai reabrir" : "so' fecha"); fflush(stderr);
    exit(0);
}
int ps3_render_nivel(void)
{
    return 1;      // [dk54] a cena no Switch e' sempre 1280x720: mostrar outra coisa no menu enganava
}
void ps3_render_salvar(int n)
{
    fprintf(stderr, "[OPCOES] render %d pedido no menu: no Switch fica em 720p\n", n);
}
void rsx_d3d12_backend_blit_record(unsigned, unsigned, unsigned, unsigned) {}   // o motor GL cuida das copias
}

extern "C" void nx_pag_inicia(void);
void nx_pag_liga(void) { nx_pag_inicia(); }   /* tabela de paginas especiais (lift/nx_mem.h) */
