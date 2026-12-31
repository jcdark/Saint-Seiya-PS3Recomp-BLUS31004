/* Saida de som do Switch pelo servico audout: 48 kHz, estereo, 16 bits. */
#include <switch.h>
#include <malloc.h>
#include <stdio.h>
#include <string.h>
#define NB 24           /* pacotes em voo */
#define NQ 512          /* amostras por pacote (2 blocos do jogo) */
static AudioOutBuffer s_b[NB]; static s16* s_m; static u8 s_uso[NB]; static u32 s_mont, s_prox, s_voo; static int s_ok;
#define NC 3            /* colchao: pacotes de silencio postos quando a fila esvazia */
static AudioOutBuffer s_c[NC]; static s16* s_z; static u32 s_cv, s_vazia;
static void recolhe(void)
{
    for (;;) { AudioOutBuffer* r = NULL; u32 n = 0; if (R_FAILED(audoutGetReleasedAudioOutBuffer(&r, &n)) || !n || !r) return; const long i = r - s_b; if (i >= 0 && i < NB && s_uso[i]) { s_uso[i] = 0; s_voo--; } else if (r >= s_c && r < s_c + NC && s_cv) s_cv--; }
}
int nx_som_inicia(void)
{
    Result r = audoutInitialize(); if (R_SUCCEEDED(r)) r = audoutStartAudioOut();
    if (R_FAILED(r)) { fprintf(stderr, "[som] audout falhou: %x\n", r); return -1; }
    s_m = memalign(0x1000, NB * 0x1000); if (!s_m) return -1;
    memset(s_m, 0, NB * 0x1000); s_z = memalign(0x1000, 0x1000); if (!s_z) return -1; memset(s_z, 0, 0x1000); armDCacheFlush(s_z, 0x1000); s_ok = 1;
    fprintf(stderr, "[som] audout aberto: %u Hz, %u canais\n", audoutGetSampleRate(), audoutGetChannelCount()); return 0;
}
void nx_som_fecha(void) { if (s_ok) { s_ok = 0; audoutStopAudioOut(); audoutExit(); } }
void nx_som_envia(const float* f, unsigned n)
{
    if (!s_ok) return;
    static u32 fora, tot; static u64 t0; recolhe(); tot += n;
    { const u64 ag = armTicksToNs(armGetSystemTick()) / 1000000; if (ag - t0 > 5000) { if (t0) fprintf(stderr, "[som] %.1f%% do tempo real, fila vazia %u vezes, %u amostras descartadas\n", tot / 480.0 / ((ag - t0) / 1000.0), s_vazia, fora); t0 = ag; tot = s_vazia = fora = 0; } }
    while (n) {
        if (s_uso[s_prox]) { fora += n; return; }                                  /* cheio: descarta o excedente */
        s16* p = s_m + s_prox * 0x800; unsigned k = NQ - s_mont; if (k > n) k = n;
        for (unsigned i = 0; i < k * 2; i++) { float v = f[i] * 32767.0f; p[s_mont * 2 + i] = v > 32767.0f ? 32767 : v < -32768.0f ? -32768 : (s16)v; }
        f += k * 2; n -= k; s_mont += k;
        if (s_mont == NQ) {
            AudioOutBuffer* b = &s_b[s_prox]; b->next = NULL; b->buffer = p; b->buffer_size = 0x1000; b->data_size = NQ * 4; b->data_offset = 0;
            armDCacheFlush(p, 0x1000);
            recolhe(); if (!s_voo && !s_cv) { s_vazia++; for (int i = 0; i < NC; i++) { AudioOutBuffer* z = &s_c[i]; z->next = NULL; z->buffer = s_z; z->buffer_size = 0x1000; z->data_size = NQ * 4; z->data_offset = 0; if (R_SUCCEEDED(audoutAppendAudioOutBuffer(z))) s_cv++; } }
            if (R_SUCCEEDED(audoutAppendAudioOutBuffer(b))) { s_uso[s_prox] = 1; s_voo++; }
            s_prox = (s_prox + 1) % NB; s_mont = 0;
        }
    }
}
int nx_som_bruto(void) { if (!s_ok) return 0; recolhe(); return (int)((s_voo + s_cv) * NQ + s_mont); }      /* tudo que ainda vai tocar, com o colchao */
int nx_som_fila(void) { if (!s_ok) return -1; recolhe(); const int q = (int)((s_voo + s_cv) * NQ + s_mont) - NC * NQ; return q > 0 ? q : 0; }
