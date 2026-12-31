/* [75x38] Quadro do meio (60 quadros): a parte sem D3D12. Dados os desenhos de dois quadros seguidos, casa cada
 * desenho com o do quadro anterior e poe na media as constantes do programa de vertice (camera, ossos, posicao).
 * O jogo continua a 30: nada aqui le ou grava a memoria dele. */
#ifndef PS3RECOMP_RSX_QUADRO_MEIO_H
#define PS3RECOMP_RSX_QUADRO_MEIO_H
#include <emmintrin.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define QM_NIVEIS 5                 /* 0 = mesma malha e tudo igual, 1 = sem a contagem, 2 = sem o endereco do programa de pixel;
                                     * 3 e 4 = sem a malha (vertices que mudam de lugar), com e sem a contagem */
#define QM_OSSO0  104u              /* ossos: 3 vetores cada, a partir de c104 (indexados por a7 no programa de vertice) */
#define QM_OSSO1  464u
#define QM_TAB    32768u            /* potencia de 2, bem acima do maximo de desenhos */
#define QM_VEC    514u              /* 512 constantes + escala e deslocamento da janela */

typedef struct { unsigned long long k[QM_NIVEIS]; int vale, ossos; } qm_chave;
typedef struct { unsigned pares, sem_par, saltos, cortes, com_camera, ossos_ruins, nivel[QM_NIVEIS]; } qm_conta;

static unsigned long long qm_mistura(unsigned long long h, unsigned v)
{
    h ^= v; h *= 1099511628211ull; h ^= h >> 29;
    return h;
}

typedef struct { unsigned long long k; int ant, atu, prim; } qm_grupo;
static qm_grupo* qm_acha(qm_grupo* t, unsigned long long k)
{
    unsigned i = (unsigned)(k ^ (k >> 32)) & (QM_TAB - 1u);
    while (t[i].k && t[i].k != k) i = (i + 1u) & (QM_TAB - 1u);
    return &t[i];
}

/* Diferenca entre as constantes de dois desenhos (matriz, posicao e, se houver, os primeiros ossos). */
static float qm_soma(const float* a, const float* b, unsigned v)
{
    const __m128 sinal = _mm_set1_ps(-0.0f); __m128 s = _mm_setzero_ps(); float f[4];
    for (unsigned i = 0; i < v; i++) s = _mm_add_ps(s, _mm_andnot_ps(sinal, _mm_sub_ps(_mm_loadu_ps(a + i * 4), _mm_loadu_ps(b + i * 4))));
    _mm_storeu_ps(f, s);
    return f[0] + f[1] + f[2] + f[3];
}
static float qm_dist(const float* a, const float* b, int ossos)
{
    return qm_soma(a, b, 32) + (ossos ? qm_soma(a + QM_OSSO0 * 4, b + QM_OSSO0 * 4, 48) : 0.0f);
}

/* par[i] = desenho do quadro anterior que corresponde ao i, ou -1. ca/cb = constantes (QM_VEC vetores por desenho).
 * tab: QM_TAB grupos; prox: um int por desenho anterior; usado: um byte por desenho anterior. */
static void qm_casa(const qm_chave* a, unsigned na, const float* ca, const qm_chave* b, unsigned nb, const float* cb,
                    int* par, unsigned char* certo, qm_grupo* tab, int* prox, unsigned char* usado, unsigned* por_nivel)
{
    memset(usado, 0, na);
    for (unsigned i = 0; i < nb; i++) { par[i] = -1; certo[i] = 0; }
    for (int n = 0; n < QM_NIVEIS; n++) {
        unsigned falta = 0;
        for (unsigned i = 0; i < nb; i++) falta += b[i].vale && par[i] < 0;
        if (!falta) return;
        memset(tab, 0, QM_TAB * sizeof *tab);
        for (unsigned j = na; j-- > 0;) {               /* de tras para a frente: a lista sai na ordem do quadro */
            if (!a[j].vale || usado[j]) continue;
            qm_grupo* g = qm_acha(tab, a[j].k[n]);
            if (!g->k) { g->k = a[j].k[n]; g->prim = -1; }
            prox[j] = g->prim; g->prim = (int)j; g->ant++;
        }
        for (unsigned i = 0; i < nb; i++)
            if (b[i].vale && par[i] < 0) { qm_grupo* g = qm_acha(tab, b[i].k[n]); if (g->k) g->atu++; }
        for (unsigned i = 0; i < nb; i++) {
            if (!b[i].vale || par[i] >= 0) continue;
            qm_grupo* g = qm_acha(tab, b[i].k[n]);
            if (!g->k || g->prim < 0) continue;
            /* Pecas do corpo dividem cor, programa e camera (o contorno escuro inteiro e' assim): sem a malha, so' com
             * um unico candidato. Trocar uma peca pela outra mistura os ossos das duas e a peca pisca fora do lugar. */
            if (b[i].ossos && n >= 3 && (n > 3 || g->ant != 1 || g->atu != 1)) continue;
            int* liga = &g->prim;
            if (g->ant != g->atu || (b[i].ossos && g->ant > 1)) {      /* entrou ou saiu um, ou a mesma malha 2 vezes: o mais parecido */
                float melhor = 1e30f; int* onde = NULL; int olhados = 0;
                for (int* l = &g->prim; *l >= 0 && olhados < 64; l = &prox[*l], olhados++) {
                    const float d = qm_dist(ca + (size_t)*l * QM_VEC * 4, cb + (size_t)i * QM_VEC * 4, b[i].ossos);
                    if (d < melhor) { melhor = d; onde = l; if (d == 0.0f) break; }
                }
                if (!onde) continue;                    /* so' com numero invalido nas constantes */
                liga = onde;
            }
            const int j = *liga;
            *liga = prox[j]; par[i] = j; usado[j] = 1; por_nivel[n]++;
            certo[i] = n < 3 && g->ant == 1 && g->atu == 1;             /* [75x43] uma malha so': o par nao tem como estar trocado */
        }
    }
}

/* c0 a c3 = matriz do desenho (clip = linha . posicao). 1 = o desenho deu um salto que nao e' movimento:
 * troca de camera, objeto que reapareceu longe ou par errado. *camera = 1 se a matriz tem perspectiva. */
static int qm_salto(const float* a, const float* b, int* camera)
{
    const float na = a[12] * a[12] + a[13] * a[13] + a[14] * a[14], nb = b[12] * b[12] + b[13] * b[13] + b[14] * b[14];
    *camera = na > 1e-8f && nb > 1e-8f;
    if (!*camera) return (na > 1e-8f) != (nb > 1e-8f);
    const float d = (a[12] * b[12] + a[13] * b[13] + a[14] * b[14]) / sqrtf(na * nb);
    if (!(d > 0.85f)) return 1;                         /* a direcao da vista virou mais de 32 graus */
    if (a[15] > 0.01f && b[15] > 0.01f) {               /* centro do objeto na tela, -1 a 1 */
        const float x = a[3] / a[15] - b[3] / b[15], y = a[7] / a[15] - b[7] / b[15], r = a[15] / b[15];
        if (fabsf(x) > 0.7f || fabsf(y) > 0.7f || r > 2.0f || r < 0.5f)
            return fabsf(b[3]) < 2.0f * b[15] || fabsf(a[3]) < 2.0f * a[15];     /* fora da tela nao conta */
    }
    return 0;
}

/* [75x43] Desenho i sem par: outro do MESMO quadro, ja' com par, com os mesmos ossos (a mesma peca em outra camada). -1 = nao ha'.
 * Sem isto a camada fica na pose do quadro real e o corpo na do meio: contorno e brilho vazam por cima dele. */
static int qm_irma(const qm_chave* b, unsigned nb, const float* cb, const int* par, unsigned i)
{
    const float* x = cb + (size_t)i * QM_VEC * 4 + QM_OSSO0 * 4;
    for (unsigned j = 0; j < nb; j++)
        if (par[j] >= 0 && b[j].ossos && !memcmp(x, cb + (size_t)j * QM_VEC * 4 + QM_OSSO0 * 4, (QM_OSSO1 - QM_OSSO0) * 16)) return (int)j;
    return -1;
}
/* x = constantes que o desenho teria no quadro anterior: as da irma onde os dois sao iguais agora, as dele no resto. */
static void qm_da_irma(float* x, const float* eu, const float* irma, const float* irma_ant)
{
    for (unsigned v = 0; v < QM_VEC; v++) memcpy(x + v * 4, memcmp(eu + v * 4, irma + v * 4, 16) ? eu + v * 4 : irma_ant + v * 4, 16);
}

/* 1 = mais de 40% dos ossos viraram acima do angulo de cosseno lim: 0.8 (37 graus) = paleta de outra peca, se o par nao e' certo;
 * [75x43] 0 (90 graus) = giro que a media nao representa. */
static int qm_ossos_ruins(const float* a, const float* b, float lim)
{
    unsigned muda = 0, ruim = 0;
    for (unsigned i = QM_OSSO0; i < QM_OSSO1; i += 3) {
        const float* x = a + i * 4; const float* y = b + i * 4;
        if (!memcmp(x, y, 48)) continue;
        muda++;
        for (int l = 0; l < 3; l++, x += 4, y += 4) {
            const float nx = x[0] * x[0] + x[1] * x[1] + x[2] * x[2], ny = y[0] * y[0] + y[1] * y[1] + y[2] * y[2];
            if (!(x[0] * y[0] + x[1] * y[1] + x[2] * y[2] >= lim * sqrtf(nx * ny))) { ruim++; break; }
        }
    }
    return ruim * 5 > muda * 2;
}

/* dst (memoria de envio, so' escrita) = media de a e b. Um vetor que salta sem ser rotacao (textura que da' a volta de 1
 * para 0, contador) fica com o valor de b; nos ossos (volta = 0) isso nao se aplica. */
static void qm_media(float* dst, const float* a, const float* b, unsigned vetores, int volta)
{
    const __m128 meio = _mm_set1_ps(0.5f), sinal = _mm_set1_ps(-0.0f);
    for (unsigned i = 0; i < vetores; i++, a += 4, b += 4, dst += 4) {
        const __m128 va = _mm_loadu_ps(a), vb = _mm_loadu_ps(b);
        const __m128i ig = _mm_cmpeq_epi32(_mm_castps_si128(va), _mm_castps_si128(vb));
        __m128 r = vb;
        if (_mm_movemask_epi8(ig) != 0xFFFF) {
            const __m128 dif = _mm_andnot_ps(sinal, _mm_sub_ps(va, vb));
            r = _mm_mul_ps(_mm_add_ps(va, vb), meio);
            if (volta && _mm_movemask_ps(_mm_cmpgt_ps(dif, meio))) {
                const float la = a[0] * a[0] + a[1] * a[1] + a[2] * a[2], lb = b[0] * b[0] + b[1] * b[1] + b[2] * b[2];
                int pequeno = 1;                        /* tudo entre -1 e 1: pode ser volta de textura */
                for (int k = 0; k < 4; k++) if (!(fabsf(a[k]) <= 1.001f && fabsf(b[k]) <= 1.001f)) pequeno = 0;
                if (pequeno && fabsf(la - lb) > 0.02f) r = vb;
            }
            /* numero invalido ou enorme de um dos lados: fica b */
            if (_mm_movemask_ps(_mm_cmplt_ps(_mm_andnot_ps(sinal, r), _mm_set1_ps(1e20f))) != 0xF) r = vb;
        }
        _mm_store_ps(dst, r);
    }
}
#endif
