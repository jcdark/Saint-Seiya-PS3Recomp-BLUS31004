/* [75x38] 60 quadros: entre dois quadros do jogo, redesenha o lote com as constantes na media (rsx_quadro_meio.h) e
 * apresenta esse quadro ~16 ms antes do real. Ligado em Opcoes > Tela (quadros=60 em port_opcoes.ini) ou por
 * PS3_QUADROS=60. Incluido por rsx_d3d12_backend.c antes de vp_record_cb. */
#include "rsx_quadro_meio.h"
static void render_frame_1(void);
static int s_present_this_frame, s_comp_defer_pending;       /* definidas adiante */
static u32 s_composite_src;
static int s_q60 = -1;                      /* 1 = ligado; lido pela linha do video, gravado pelo menu */
static int s_meio;                          /* 1 = render_frame_1 esta' desenhando o quadro do meio */
static float* s_q60_c[2];                   /* constantes por desenho em memoria comum: quadro atual e anterior */
static qm_chave* s_q60_k[2];
static u32 s_q60_n[2];
static u32 s_q60_ini, s_q60_ix;             /* do pedido de desenho em curso: primeiro vertice ou indice, e 1 = com indices */
static int s_q60_a;                         /* qual dos dois e' o atual */
static int s_q60_tem;                       /* o anterior vale e foi o ultimo apresentado */
static ID3D12Resource* s_q60_cb; static void* s_q60_map;
static int* s_q60_par; static int* s_q60_prox; static unsigned char* s_q60_us; static qm_grupo* s_q60_tab;
static double s_q60_t;                      /* hora em que o quadro do meio foi apresentado, 0 = nenhum */
static double s_q60_pausa;                  /* sem quadro do meio ate' esta hora: a maquina nao deu conta */

int ps3_quadros_ler(void)
{
    if (s_q60 < 0) {
        const char* e = getenv("PS3_QUADROS");
        s_q60 = (e && *e ? atoi(e) : (int)GetPrivateProfileIntA("port", "quadros", 30, PORT_INI)) == 60;
        fprintf(stderr, "[Q60] quadros do meio %s%c", s_q60 ? "LIGADOS" : "desligados", 10);
    }
    return s_q60;
}
void ps3_quadros_salvar(int sessenta)
{
    const BOOL ok = WritePrivateProfileStringA("port", "quadros", sessenta ? "60" : "30", PORT_INI);
    s_q60 = sessenta != 0;                  /* vale na hora, sem reiniciar */
    fprintf(stderr, "[OPCOES] %d quadros escolhido no menu%s%c", sessenta ? 60 : 30, ok ? "" : " (NAO GRAVADO)", 10);
}

/* Memoria so' de quem liga. 0 = nao deu; fica em 30. */
static int q60_memoria(void)
{
    static int feito;                       /* 1 = pronta, -1 = falhou */
    if (feito) return feito > 0;
    feito = -1;
    const size_t c = (size_t)MAX_DRAWS * QM_VEC * 16;
    for (int i = 0; i < 2; i++) {
        s_q60_c[i] = (float*)VirtualAlloc(NULL, c, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
        s_q60_k[i] = (qm_chave*)calloc(MAX_DRAWS, sizeof(qm_chave));
        if (!s_q60_c[i] || !s_q60_k[i]) goto falhou;
    }
    s_q60_par = (int*)malloc(MAX_DRAWS * sizeof(int)); s_q60_prox = (int*)malloc(MAX_DRAWS * sizeof(int));
    s_q60_us = (unsigned char*)malloc(MAX_DRAWS); s_q60_tab = (qm_grupo*)malloc(QM_TAB * sizeof(qm_grupo));
    if (!s_q60_par || !s_q60_prox || !s_q60_us || !s_q60_tab) goto falhou;
    {
        D3D12_HEAP_PROPERTIES hp = {0}; hp.Type = D3D12_HEAP_TYPE_UPLOAD;
        D3D12_RESOURCE_DESC bd = {0};
        D3D12_RANGE nr = {0, 0};
        bd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        bd.Width = (u64)VP_CB_STRIDE * MAX_DRAWS;
        bd.Height = 1; bd.DepthOrArraySize = 1; bd.MipLevels = 1; bd.SampleDesc.Count = 1;
        bd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (FAILED(s_d3d.device->lpVtbl->CreateCommittedResource(s_d3d.device, &hp, D3D12_HEAP_FLAG_NONE, &bd,
                D3D12_RESOURCE_STATE_GENERIC_READ, NULL, &IID_ID3D12Resource, (void**)&s_q60_cb))) goto falhou;
        if (FAILED(s_q60_cb->lpVtbl->Map(s_q60_cb, 0, &nr, &s_q60_map)) || !s_q60_map) goto falhou;
    }
    feito = 1;
    return 1;
falhou:
    fprintf(stderr, "[Q60] sem memoria para os quadros do meio: fica em 30%c", 10);
    return 0;
}

/* Copia das constantes de um desenho, no momento em que o jogo o pede. A de envio (vp_cb) e' lenta para ler. */
static void q60_guarda(u32 slot, const rsx_state* st, const float* janela)
{
    if (s_q60 != 1 || slot >= MAX_DRAWS || !q60_memoria()) return;
    float* c = s_q60_c[s_q60_a] + (size_t)slot * QM_VEC * 4;
    memcpy(c, st->vertex_constants, 512 * 16);
    memcpy(c + 512 * 4, janela, 32);
    /* a malha: de onde o jogo manda ler vertices e indices. E' o que separa uma peca do corpo da outra. */
    qm_chave* k = &s_q60_k[s_q60_a][slot];
    unsigned long long h = qm_mistura(1469598103934665603ull, s_q60_ini);
    h = qm_mistura(h, s_q60_ix ? st->index_array_offset : 0xFFFFFFFFu);
    for (int i = 0; i < 16; i++) if (st->vertex_attribs[i].enabled) h = qm_mistura(qm_mistura(h, (u32)i), st->vertex_attribs[i].offset);
    k->k[0] = h;                            /* q60_chaves troca pela chave completa */
    k->ossos = st->vertex_attribs[7].enabled && st->vertex_attribs[7].stride;
}

static void q60_chaves(void)
{
    qm_chave* k = s_q60_k[s_q60_a];
    const u32 n = s_d3d.draw_count < MAX_DRAWS ? s_d3d.draw_count : MAX_DRAWS;
    for (u32 i = 0; i < n; i++) {
        const D3D12DrawRecord* d = &s_d3d.draws[i];
        k[i].vale = d->is_vp && !d->is_clear && !d->is_blit && d->cb_slot == i;
        if (!k[i].vale) continue;
        unsigned long long h = 1469598103934665603ull;
        h = qm_mistura(h, d->rt_off); h = qm_mistura(h, d->zeta_off); h = qm_mistura(h, (u32)d->vs_idx);
        h = qm_mistura(h, d->vp_w); h = qm_mistura(h, d->blend_key);
        h = qm_mistura(h, d->tex[0].raw); h = qm_mistura(h, d->tex[1].raw); h = qm_mistura(h, (u32)k[i].ossos);
        const u32 qtd = d->indexed ? d->index_count : d->vertex_count;
        const unsigned long long m = k[i].k[0], fp = qm_mistura(h, d->fp_addr);
        const unsigned long long fm = qm_mistura(qm_mistura(fp, (u32)m), (u32)(m >> 32));
        k[i].k[0] = qm_mistura(fm, qtd); k[i].k[1] = fm;
        k[i].k[2] = qm_mistura(qm_mistura(qm_mistura(h, (u32)m), (u32)(m >> 32)), qtd);
        k[i].k[3] = qm_mistura(fp, qtd); k[i].k[4] = fp;
    }
    s_q60_n[s_q60_a] = n;
}

static qm_conta s_q60_ct; static u32 s_q60_feitos, s_q60_reais; static double s_q60_ms;

/* Monta as constantes do meio. 0 = troca de cena ou de camera: so' o quadro real. */
static unsigned char s_q60_certo[MAX_DRAWS]; static u32 s_q60_irmas, s_q60_giros;
static int q60_monta(void)
{
    const int a = s_q60_a, p = a ^ 1;
    const u32 n = s_q60_n[a];
    u32 cam = 0, saltou = 0, pares = 0; int giro = 0;
    static float xi[QM_VEC * 4];
    qm_casa(s_q60_k[p], s_q60_n[p], s_q60_c[p], s_q60_k[a], n, s_q60_c[a], s_q60_par, s_q60_certo, s_q60_tab, s_q60_prox, s_q60_us, s_q60_ct.nivel);
    for (u32 i = 0; i < n; i++) {
        int tem = 0;
        if (s_q60_par[i] < 0) { s_q60_ct.sem_par += s_q60_k[a][i].vale != 0; continue; }
        const int s = qm_salto(s_q60_c[p] + (size_t)s_q60_par[i] * QM_VEC * 4, s_q60_c[a] + (size_t)i * QM_VEC * 4, &tem);
        cam += tem != 0; saltou += tem && s; pares++;
        const float* ca = s_q60_c[p] + (size_t)s_q60_par[i] * QM_VEC * 4; const float* cb = s_q60_c[a] + (size_t)i * QM_VEC * 4;
        if (s) s_q60_par[i] = -1;
        else if (s_q60_k[a][i].ossos && s_q60_certo[i] && qm_ossos_ruins(ca, cb, 0.0f)) giro = 1;      /* [75x43] o corpo todo, nunca so' uma peca */
        else if (s_q60_k[a][i].ossos && !s_q60_certo[i] && qm_ossos_ruins(ca, cb, 0.8f)) { s_q60_ct.ossos_ruins++; s_q60_par[i] = -1; }
    }
    if (giro) { s_q60_giros++; return 0; }
    u32 vale = 0;
    for (u32 i = 0; i < n; i++) vale += s_q60_k[a][i].vale != 0;
    s_q60_ct.pares += pares; s_q60_ct.saltos += saltou; s_q60_ct.com_camera += cam;
    if (!vale || pares * 2 < vale || (cam && saltou * 3 > cam)) { s_q60_ct.cortes++; return 0; }
    for (u32 i = 0; i < n; i++) {
        if (!s_q60_k[a][i].vale) continue;
        const float* b = s_q60_c[a] + (size_t)i * QM_VEC * 4;
        const float* x = s_q60_par[i] < 0 ? b : s_q60_c[p] + (size_t)s_q60_par[i] * QM_VEC * 4;
        if (s_q60_par[i] < 0 && s_q60_k[a][i].ossos) {      /* [75x43] */
            const int j = qm_irma(s_q60_k[a], n, s_q60_c[a], s_q60_par, i);
            if (j >= 0) { qm_da_irma(xi, b, s_q60_c[a] + (size_t)j * QM_VEC * 4, s_q60_c[p] + (size_t)s_q60_par[j] * QM_VEC * 4); x = xi; s_q60_irmas++; }
        }
        float* dst = (float*)((char*)s_q60_map + (size_t)i * VP_CB_STRIDE);
        const unsigned o0 = s_q60_k[a][i].ossos ? QM_OSSO0 : 512u, o1 = s_q60_k[a][i].ossos ? QM_OSSO1 : 512u;
        qm_media(dst, x, b, o0, 1);
        qm_media(dst + o0 * 4, x + o0 * 4, b + o0 * 4, o1 - o0, 0);
        qm_media(dst + o1 * 4, x + o1 * 4, b + o1 * 4, 512u - o1, 1);
        memcpy((char*)s_q60_map + (size_t)i * VP_CB_STRIDE + 512 * 16, b + 512 * 4, 32);
    }
    return 1;
}

/* O quadro real sai pelo menos 16 ms depois do quadro do meio, em qualquer monitor. */
static void q60_espera(void)
{
    if (s_q60_t <= 0.0) return;
    for (;;) {
        const double falta = s_q60_t + 0.016 - perf_now();
        if (falta <= 0.0 || falta > 0.05) break;
        if (falta > 0.002) Sleep(1); else YieldProcessor();
    }
    s_q60_t = 0.0;
}

static void q60_log(double agora)
{
    static double t0;
    if (t0 <= 0.0) t0 = agora;
    if (agora - t0 < 10.0) return;
    const double q = s_q60_reais ? (double)s_q60_reais : 1.0;
    fprintf(stderr, "[Q60] em %.0f s: %u quadros do jogo, %u do meio, %u cortes; por quadro: %.0f pares, %.0f sem par, %.0f saltos (%.0f com camera), %.1f ossos recusados, %.1f pela irma, %u giros; niveis %.0f/%.1f/%.1f/%.1f/%.1f; montar %.2f ms%s%c",
            agora - t0, s_q60_reais, s_q60_feitos, s_q60_ct.cortes, s_q60_ct.pares / q, s_q60_ct.sem_par / q, s_q60_ct.saltos / q,
            s_q60_ct.com_camera / q, s_q60_ct.ossos_ruins / q, s_q60_irmas / q, s_q60_giros, s_q60_ct.nivel[0] / q, s_q60_ct.nivel[1] / q, s_q60_ct.nivel[2] / q,
            s_q60_ct.nivel[3] / q, s_q60_ct.nivel[4] / q, s_q60_ms * 1000.0 / q, agora < s_q60_pausa ? " (em pausa: a maquina nao deu conta)" : "", 10);
    memset(&s_q60_ct, 0, sizeof s_q60_ct); s_q60_feitos = s_q60_reais = s_q60_irmas = s_q60_giros = 0; s_q60_ms = 0.0; t0 = agora;
}

static void render_frame(void)
{
    static double ant, soma; static int na;
    if (ps3_quadros_ler() != 1) { s_q60_tem = 0; render_frame_1(); return; }
    if (!s_present_this_frame) { render_frame_1(); return; }        /* so' texturas: nao aparece na tela */
    const double t = perf_now();
    int tela = 0, serve;
    for (u32 i = 0; i < s_d3d.draw_count && i < MAX_DRAWS && !tela; i++) tela = !s_d3d.draws[i].is_clear && s_d3d.draws[i].rt_off == 0;
    /* telas montadas em duas partes (composto guardado para a interface) seguem a 30 */
    serve = tela && !s_composite_src && !s_comp_defer_pending && s_d3d.vp_ready && q60_memoria();
    /* menos de 27 quadros do jogo por segundo com os do meio ligados: 3 s so' com os reais */
    if (ant > 0.0 && t - ant < 0.25) { soma += t - ant; na++; } else { soma = 0.0; na = 0; }
    ant = t;
    if (na >= 30) { if (soma / na > 0.037 && t >= s_q60_pausa) s_q60_pausa = t + 3.0; soma = 0.0; na = 0; }
    s_q60_reais++;
    if (serve) {
        q60_chaves();
        if (s_q60_tem && t >= s_q60_pausa) {
            const int bom = q60_monta();
            s_q60_ms += perf_now() - t;
            if (bom) {
                s_meio = 1; render_frame_1(); s_meio = 0;
                s_q60_t = perf_now(); s_q60_feitos++;
            }
        }
        s_q60_a ^= 1;                       /* o quadro que vem grava no outro lado */
    }
    s_q60_tem = serve;
    render_frame_1();
    q60_log(t);
}
