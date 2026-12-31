/* Video do port no Switch em deko3d: a mesma interface rsx_draw_backend do rsx_gl_backend.c. Escolhido por NX_VIDEO=deko3d.
 * Os shaders vem prontos do PC: shaders_dk/<hash do GLSL>.dksh. O que faltar e' gravado em shaders_falta/ para converter
 * com ferramentas/converte_dksh_v2.py. Tudo roda na linha do relogio de quadros; linha 0 dos alvos no topo. */
#define u128 nx_u128
#define s128 nx_s128
#include <arm_neon.h>
#include <switch.h>
#undef u128
#undef s128
#include <deko3d.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <malloc.h>
#include <sys/stat.h>
#include <unistd.h>
#include <dirent.h>
#include "rsx_draw_engine.h"
#include "hlsl_glsl.h"

#define LOG(...) fprintf(stderr, "[dk] " __VA_ARGS__)
#define W 1280
#define H 720
#define NQ 3                    /* quadros em voo */
extern int nx_glsl_local;       /* hlsl_glsl.c: numera as variaveis entre os estagios */

static DkDevice s_dev; static DkQueue s_fila; static DkSwapchain s_sc; static DkCmdBuf s_c;
static u32 s_q = NQ;            /* quadro atual */
static u32 s_draws, s_quadros, s_ped, s_barr, s_sincr, s_faltam; static u64 s_tdes, s_tesp, s_tsobe, s_env;
static void erro(void* u, const char* ctx, DkResult r, const char* m) { static u32 n; if (n++ < 60) LOG("ERRO %s: %d %s\n", ctx, (int)r, m ? m : ""); }
/* [dk54] A memoria vem do heap com o que havia antes; depois da reabertura automatica, com restos da partida anterior. Tudo nasce zerado. */
static struct { DkMemBlock m; void* p; } s_dono[512];
static DkMemBlock bloco_mem(u32 n, u32 f)
{
    n = (n + 0xFFF) & ~0xFFFu; u32 k = 0; while (k < 512 && s_dono[k].m) k++;
    u8* p = k < 512 ? memalign(0x1000, n) : NULL; if (!p) { LOG("sem memoria: %u KB\n", n >> 10); return NULL; }
    static int suja = -1; if (suja < 0) { const char* e = getenv("NX_SUJA"); suja = e ? atoi(e) : 0; }
    if (suja & (f & DkMemBlockFlags_Image ? 1 : 2)) { u32 v = 2463534242u; for (u32 i = 0; i < n / 4; i++) { v ^= v << 13; v ^= v >> 17; v ^= v << 5; ((u32*)p)[i] = v; } } else memset(p, 0, n);
    armDCacheFlush(p, n);
    DkMemBlockMaker m; dkMemBlockMakerDefaults(&m, s_dev, n); m.flags = f; m.storage = p; DkMemBlock b = dkMemBlockCreate(&m); if (!b) { free(p); LOG("sem memoria: %u KB\n", n >> 10); return NULL; }
    s_dono[k].m = b; s_dono[k].p = p; return b;
}
static void solta_bloco(DkMemBlock m) { void* p = NULL; for (u32 k = 0; k < 512; k++) if (s_dono[k].m == m) { p = s_dono[k].p; s_dono[k].m = NULL; } dkMemBlockDestroy(m); free(p); }

/* ---- memoria das imagens: blocos de 32 MB divididos por lista de livres ---- */
#define PT (32u << 20)
#define NLIV 2048
typedef struct { DkMemBlock m; u32 n; struct { u32 o, t; } l[NLIV]; } Poco;
static Poco* s_poco[96]; static u32 s_npoco; static u64 s_usoimg;
typedef struct { DkMemBlock m; u32 o, t; int poco; } Fatia;
static int pega_fatia(Fatia* f, u32 t, u32 al)
{
    if (al < 512) al = 512; t = (t + 511) & ~511u; f->t = t; s_usoimg += t;
    if (t > PT / 2) { f->poco = -1; f->o = 0; f->m = bloco_mem(t, DkMemBlockFlags_GpuCached | DkMemBlockFlags_Image); return f->m != NULL; }
    for (u32 p = 0; p < 96; p++) {
        if (p == s_npoco) {
            Poco* P = calloc(1, sizeof *P); if (!P) return 0;
            if (!(P->m = bloco_mem(PT, DkMemBlockFlags_GpuCached | DkMemBlockFlags_Image))) { free(P); return 0; }
            P->n = 1; P->l[0].t = PT; s_poco[s_npoco++] = P;
        }
        Poco* P = s_poco[p];
        for (u32 i = 0; i < P->n; i++) {
            const u32 o = P->l[i].o, a = (o + al - 1) & ~(al - 1), fim = o + P->l[i].t; if (a + t > fim) continue;
            if (a > o && a + t < fim) { if (P->n == NLIV) continue; P->l[i].t = a - o; P->l[P->n].o = a + t; P->l[P->n++].t = fim - a - t; }
            else if (a > o) P->l[i].t = a - o;
            else if (a + t < fim) { P->l[i].o = a + t; P->l[i].t = fim - a - t; }
            else P->l[i] = P->l[--P->n];
            f->m = P->m; f->o = a; f->poco = p; return 1;
        }
    }
    return 0;
}
static void solta_fatia(Fatia* f)
{
    if (!f->m) return; s_usoimg -= f->t;
    if (f->poco < 0) { solta_bloco(f->m); f->m = NULL; return; }
    Poco* P = s_poco[f->poco]; u32 o = f->o, t = f->t; f->m = NULL;
    for (u32 i = 0; i < P->n;) { if (P->l[i].o + P->l[i].t == o) { o = P->l[i].o; t += P->l[i].t; } else if (o + t == P->l[i].o) t += P->l[i].t; else { i++; continue; } P->l[i] = P->l[--P->n]; }
    if (P->n < NLIV) { P->l[P->n].o = o; P->l[P->n++].t = t; } else LOG("lista de livres cheia\n");
}

/* ---- memoria de cada quadro: comandos e dados de envio ---- */
#define CT (1u << 20)
#define DT (8u << 20)
#define ND 24
typedef struct { DkMemBlock dad[ND]; u32 ndad, udad, pos; } Fluxo;      /* 0 = geral, 1 = indices, 2 = vertices reservados; 1 e 2 so' voltam ao comeco na virada do quadro */
typedef struct { DkMemBlock cmd[64]; u32 ncmd, ucmd; Fluxo f[3]; DkFence cerca; int usada; DkCmdBuf c; } Ctx;
static Ctx s_x[NQ];
#define X (&s_x[s_q % NQ])
static void mais_cmd(void* u, DkCmdBuf c, size_t min)
{
    Ctx* x = u; if (x->ucmd == x->ncmd) { if (x->ncmd == 64) { LOG("comandos demais no quadro\n"); return; } x->cmd[x->ncmd++] = bloco_mem(min > CT ? min : CT, DkMemBlockFlags_CpuUncached | DkMemBlockFlags_GpuCached); }
    DkMemBlock m = x->cmd[x->ucmd++]; dkCmdBufAddMemory(c, m, 0, dkMemBlockGetSize(m));
}
static u8* aloca_em(int fl, u32 n, u32 al, DkGpuAddr* g)       /* so' a CPU escreve; vale ate' o fim do quadro */
{
    Fluxo* x = &X->f[fl]; u32 p = (x->pos + al - 1) & ~(al - 1);
    if (!x->udad || p + n > dkMemBlockGetSize(x->dad[x->udad - 1])) {
        while (x->udad < x->ndad && dkMemBlockGetSize(x->dad[x->udad]) < n) x->udad++;
        if (x->udad == x->ndad) { if (x->ndad == ND || !(x->dad[x->ndad] = bloco_mem(n > (fl == 1 ? DT / 4 : DT) ? n : fl == 1 ? DT / 4 : DT, DkMemBlockFlags_CpuUncached | DkMemBlockFlags_GpuCached))) { LOG("dados demais no quadro\n"); return NULL; } x->ndad++; }
        x->udad++; p = 0;
    }
    DkMemBlock m = x->dad[x->udad - 1]; x->pos = p + n; *g = dkMemBlockGetGpuAddr(m) + p; s_env += n; return (u8*)dkMemBlockGetCpuAddr(m) + p;
}
static u8* aloca(u32 n, DkGpuAddr* g) { return aloca_em(0, n, 256, g); }

/* ---- objetos ---- */
typedef struct { u8 tipo; DkImageType dim; DkImageFormat f; u32 bpp, w, h, mips, dep; int bc; DkImage im; Fatia mem; u32 mae, remap, rfmt; u32 esc, lido; } Obj;
enum { NADA, TEX, COR, PROF, VISTA, MORTO };
#define NOBJ 16384
static Obj s_o[NOBJ]; static u32 s_prox = 1, s_ep = 1;      /* s_ep: muda a cada barreira */
static DkImageDescriptor* s_di; static DkSamplerDescriptor* s_ds; static DkMemBlock s_mdesc; static int s_desc_novo;
#define NAMO 512
static struct { u64 k; } s_amo[NAMO]; static u32 s_namo;
static struct { u32 id, q; } s_lixo[NOBJ]; static u32 s_nlixo;
static Obj* pega(u32 h, int tipo) { return h && h < NOBJ && s_o[h].tipo == tipo ? &s_o[h] : NULL; }
static Obj* dono(Obj* o) { return o->tipo == VISTA ? &s_o[o->mae] : o; }
static u32 novo(void)
{
    for (u32 k = 0; k < NOBJ; k++) { u32 i = s_prox++; if (s_prox >= NOBJ) s_prox = 1; if (i && !s_o[i].tipo) { memset(&s_o[i], 0, sizeof s_o[i]); return i; } }
    LOG("sem espaco para objetos\n"); return 0;
}
static void recolhe(int tudo)       /* devolve o que a GPU ja' nao usa */
{
    u32 n = 0;
    for (u32 i = 0; i < s_nlixo; i++) if (tudo || s_lixo[i].q + NQ <= s_q) { Obj* o = &s_o[s_lixo[i].id]; solta_fatia(&o->mem); o->tipo = NADA; } else s_lixo[n++] = s_lixo[i];
    s_nlixo = n;
}

typedef struct { int uso; DkShader *v, *p; rsx_be_render_state rs; u32 nslots, passo, nrt; DkRasterizerState ras; DkColorState cor; DkColorWriteState mas; DkBlendState mis; DkDepthStencilState ds; } Pipe;
#define NPIPE 8192
static Pipe s_p[NPIPE]; static u32 s_np;
static struct { u64 h; DkShader s; int ok; } s_sh[4096]; static u32 s_nsh; static DkMemBlock s_cod; static u32 s_codpos;
#define CODT (16u << 20)
static DkShader s_pcena; static int s_tem_cena;
enum { P_COR, P_PROF, P_D16, P_D24, P_MOSTRA, P_N }; static DkShader s_pv, s_pf[P_N];

static struct {
    u32 rt[4], nrt, z, pipe; u32 tex[RSX_BE_MAX_TEXTURES], mtex; u32 amo[RSX_BE_MAX_TEXTURES];
    u32 vtex[RSX_BE_MAX_VERTEX_TEXTURES], mvtex; u32 vamo[RSX_BE_MAX_VERTEX_TEXTURES];
    float vp[4]; u32 sc[4]; u32 sref; float db[2], bias[2], cor[4];
} E;
static struct { u32 pipe, rt[4], z, zult, nslots, sref; int alvo, vale; float vp[4], db[2], bias[2], cor[4]; u32 sc[4], tam; DkResHandle tf[32], tv[32]; } A;  /* ja' aplicado */
static struct { DkGpuAddr g; u32 n; } s_u[2]; static int s_ubo_sujo[2];
static int s_dma, s_trab;       /* copia feita / trabalho pedido desde a ultima barreira completa */
static void junta_solta(void); static void mistura(const DkBlendState* m);

/* ---- barreiras e entregas ---- */
static void barra(DkBarrier b, u32 inv) { dkCmdBufBarrier(s_c, b, inv); s_ep++; s_barr++; if (b == DkBarrier_Full) s_dma = s_trab = 0; }
static void abre_lista(void)
{
    barra(DkBarrier_Full, DkInvalidateFlags_Image | DkInvalidateFlags_Shader | DkInvalidateFlags_Descriptors | DkInvalidateFlags_Zcull | DkInvalidateFlags_L2Cache);
    const DkGpuAddr g = dkMemBlockGetGpuAddr(s_mdesc); dkCmdBufBindImageDescriptorSet(s_c, g, NOBJ); dkCmdBufBindSamplerDescriptorSet(s_c, g + NOBJ * 32, NAMO); s_desc_novo = 0;
    memset(&A, 0, sizeof A); s_ubo_sujo[0] = s_ubo_sujo[1] = 1;
}
static void sincroniza(void)        /* entrega e espera a GPU terminar tudo */
{
    dkQueueSubmitCommands(s_fila, dkCmdBufFinishList(s_c)); const u64 t = armGetSystemTick(); dkQueueWaitIdle(s_fila); s_tesp += armGetSystemTick() - t; s_sincr++; abre_lista();
}
/* [dk44] Hora em que a placa termina cada etapa. Uma marca por troca de alvo; a ultima e' o fim do quadro. */
#define NMARCA 128
static struct { DkMemBlock m; u32 n; struct { u16 w, h; u32 f, d; } e[NMARCA]; } s_mg[NQ]; static u64 s_gfim, s_gsoma, s_gmax, s_tcerca; static u32 s_gq; static char s_gdiz[1400];
static u32 s_draws;
static void marca_gpu(u32 w, u32 h, u32 f, int fim)
{
    typeof(&s_mg[0]) g = &s_mg[s_q % NQ]; if (!g->m || (!fim && g->n >= NMARCA - 1)) return;
    g->e[g->n].w = w; g->e[g->n].h = h; g->e[g->n].f = f; g->e[g->n].d = s_draws; dkCmdBufReportCounter(s_c, DkCounter_Timestamp, dkMemBlockGetGpuAddr(g->m) + 16 * g->n++);
}
static void le_marcas(void)     /* a cerca deste quadro ja' chegou */
{
    typeof(&s_mg[0]) g = &s_mg[s_q % NQ]; if (!g->m) { g->m = bloco_mem(16 * NMARCA, DkMemBlockFlags_CpuUncached | DkMemBlockFlags_GpuCached); return; }
    if (g->n < 2) { g->n = 0; return; }
    const volatile u64* t = (const volatile u64*)dkMemBlockGetCpuAddr(g->m); const u32 n = g->n; const u64 a = t[1] > s_gfim ? t[1] : s_gfim, b = t[2 * n - 1]; g->n = 0;
    if (b <= a) return;
    const u64 v = dkTimestampToNs(b - a); s_gsoma += v; s_gq++; s_gfim = b; if (v <= s_gmax) return;
    s_gmax = v; u32 p = 0; s_gdiz[0] = 0;       /* o quadro mais pesado da janela, etapa por etapa (so' as de 0,3 ms ou mais) */
    for (u32 i = 0; i + 1 < n && p < sizeof s_gdiz - 60; i++) { const double ms = t[2 * i + 3] > t[2 * i + 1] ? dkTimestampToNs(t[2 * i + 3] - t[2 * i + 1]) / 1e6 : 0; if (ms >= 0.3) p += snprintf(s_gdiz + p, sizeof s_gdiz - p, " %u:%ux%u/f%u/%dd=%.1f", i, g->e[i].w, g->e[i].h, g->e[i].f, g->e[i + 1].d - g->e[i].d, ms); }
}
static void abre_quadro(void)
{
    Ctx* x = X; if (x->usada) { const u64 t = armGetSystemTick(); if (dkFenceWait(&x->cerca, 5000000000ll) != DkResult_Success) LOG("cerca do quadro nao chegou\n"); s_tesp += armGetSystemTick() - t; s_tcerca += armGetSystemTick() - t; x->usada = 0; le_marcas(); }
    recolhe(0); s_c = x->c; dkCmdBufClear(s_c); x->ucmd = 0; for (int i = 0; i < 3; i++) x->f[i].udad = x->f[i].pos = 0; abre_lista(); if (!s_mg[s_q % NQ].m) le_marcas(); s_mg[s_q % NQ].n = 0; marca_gpu(0, 0, 0, 0);
}
static void antes_copia(void) { junta_solta(); if (s_trab) barra(DkBarrier_Full, DkInvalidateFlags_Image | DkInvalidateFlags_L2Cache); }

/* ---- formatos ---- */
static int formato(rsx_be_format f, Obj* o)
{
    switch (f) {
#define F(n, D, B, C) case RSX_BE_FMT_##n: o->f = DkImageFormat_##D; o->bpp = B; o->bc = C; return 1;
    F(R8, R8_Unorm, 1, 0) F(R8G8, RG8_Unorm, 2, 0) F(R8G8B8A8, RGBA8_Unorm, 4, 0) F(R16, R16_Unorm, 2, 0) F(R16G16, RG16_Unorm, 4, 0) F(R16G16F, RG16_Float, 4, 0)
    F(R16G16B16A16F, RGBA16_Float, 8, 0) F(R32F, R32_Float, 4, 0) F(R32G32B32A32F, RGBA32_Float, 16, 0) F(BC1, RGBA_BC1, 8, 1) F(BC2, RGBA_BC2, 16, 1) F(BC3, RGBA_BC3, 16, 1)
#undef F
    default: return 0;
    }
}
static DkImageSwizzle sel(u8 s) { return s < 4 ? DkImageSwizzle_Red + s : s == RSX_REMAP_ONE ? DkImageSwizzle_One : DkImageSwizzle_Zero; }
static void descreve(u32 k, const DkImage* im, int remapeia, u32 remap, u32 rfmt)
{
    DkImageView v; dkImageViewDefaults(&v, im);
    if (remapeia == 1) { u8 s[4]; rsx_texture_component_remap(remap, rfmt & 0x9Fu, s); v.swizzle[0] = sel(s[1]); v.swizzle[1] = sel(s[2]); v.swizzle[2] = sel(s[3]); v.swizzle[3] = sel(s[0]); }
    else if (remapeia == 2) { v.swizzle[1] = v.swizzle[2] = DkImageSwizzle_Zero; v.swizzle[3] = DkImageSwizzle_One; }     /* profundidade: so' o vermelho */
    dkImageDescriptorInitialize(&s_di[k], &v, false, false); s_desc_novo = 1;
}
static int cria_imagem(Obj* o, u32 uso)
{
    DkImageLayoutMaker m; dkImageLayoutMakerDefaults(&m, s_dev); m.type = o->dim; m.flags = uso; m.format = o->f; m.dimensions[0] = o->w; m.dimensions[1] = o->h; if (o->dim == DkImageType_3D) m.dimensions[2] = o->dep; m.mipLevels = o->mips;
    DkImageLayout l; dkImageLayoutInitialize(&l, &m);
    if (!pega_fatia(&o->mem, (u32)dkImageLayoutGetSize(&l), dkImageLayoutGetAlignment(&l))) { LOG("sem memoria para imagem %ux%u\n", o->w, o->h); return 0; }
    dkImageInitialize(&o->im, &l, o->mem.m, o->mem.o); return 1;
}

/* ---- texturas ---- */
static u32 cria(rsx_be_format f, u32 w, u32 h, u32 dep, u32 mips, DkImageType dim, u32 remap, u32 rfmt)
{
    Obj q; memset(&q, 0, sizeof q); if (!formato(f, &q) || !w || !h) { LOG("formato de textura %d recusado\n", (int)f); return 0; }
    const u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; *o = q; o->dim = dim; o->w = w; o->h = h; o->dep = dep; u32 mx = 1, l = w > h ? w : h; if (dim == DkImageType_3D && dep > l) l = dep; while (l >>= 1) mx++; o->mips = !mips ? 1 : mips > mx ? mx : mips;
    if (!cria_imagem(o, 0)) return 0;
    o->tipo = TEX; descreve(k, &o->im, 1, remap, rfmt); return k;
}
static u32 g_tex(void* u, rsx_be_format f, u32 w, u32 h, u32 mips, u32 faces, u32 remap, u32 rfmt) { return cria(f, w, h, 1, mips, faces == 6 ? DkImageType_Cubemap : DkImageType_2D, remap, rfmt); }
static u32 g_tex3(void* u, rsx_be_format f, u32 w, u32 h, u32 d, u32 mips, u32 remap, u32 rfmt) { return cria(f, w, h, d, mips, DkImageType_3D, remap, rfmt); }
/* NX_RITMO=1: ritmo dos quadros (ver g_mostra) */
static int s_ritmo; static u64 s_marca; static u32 s_ngr;
static void marca(const u8* p, u32 passo, u32 h) { if (h < 128) return; u64 m = s_marca; for (u32 y = 0; y < h; y += 7) for (u32 x = 0; x + 8 <= passo; x += 72) { u64 v; memcpy(&v, p + (u64)y * passo + x, 8); m = (m ^ v) * 0x100000001B3ull; } s_marca = m; s_ngr++; }
static void amostra_video(u32 id, u32 w, u32 h, u32 passo, u32 linhas, u32 fmt, const u8* p)
{
    static FILE* f; static u32 n; if (w < 500 || linhas < 200 || n > 6000) return; if (!f) f = fopen("amostra.bin", "wb"); if (!f) return;
    n++; const u32 c[8] = { (u32)(armTicksToNs(armGetSystemTick()) / 1000000), id, w, h, passo, linhas, fmt, 0 }; fwrite(c, 4, 8, f); u8 b[64 * 36];
    for (u32 y = 0; y < 36; y++) for (u32 x = 0; x < 64; x++) b[y * 64 + x] = p[(u64)(y * linhas / 36) * passo + x * passo / 64]; fwrite(b, 1, sizeof b, f); if (!(n & 15)) fflush(f);
}
static void sobe(Obj* o, u32 x, u32 y, u32 z, u32 mip, u32 w, u32 h, const void* src, u32 passo)
{
    if (mip >= o->mips) return;
    const u64 t0 = armGetSystemTick(); junta_solta();
    if (X->f[0].udad > 14) { sincroniza(); X->f[0].udad = X->f[0].pos = 0; recolhe(1); s_u[0].n = s_u[1].n = 0; }        /* carga grande: reaproveita a memoria de envio */
    const u32 lin = o->bc ? (w + 3) / 4 * o->bpp : w * o->bpp, nl = o->bc ? (h + 3) / 4 : h; DkGpuAddr g; u8* p = aloca(lin * nl, &g); if (!p) return;
    if (passo == lin) memcpy(p, src, lin * nl); else for (u32 i = 0; i < nl; i++) memcpy(p + i * lin, (const u8*)src + i * passo, lin);
    antes_copia(); DkImageView v; dkImageViewDefaults(&v, &o->im); v.mipLevelOffset = mip; v.mipLevelCount = 1;
    const DkImageRect r = { x, y, z, w, h, 1 }; const DkCopyBuf b = { g, 0, 0 }; dkCmdBufCopyBufferToImage(s_c, &b, &v, &r, 0); s_dma = 1; o->esc = s_ep; s_tsobe += armGetSystemTick() - t0;
}
static void g_sobe(void* u, u32 h, u32 face, u32 mip, u32 w, u32 hh, const void* src, u32 passo, u32 linhas) { Obj* o = pega(h, TEX); if (s_ritmo && src) { marca(src, passo, linhas); amostra_video(h, w, hh, passo, linhas, o ? (u32)o->f : 0, src); } if (o && src) sobe(o, 0, 0, o->dim == DkImageType_Cubemap ? face : 0, mip, w, hh, src, passo); }
static void g_sobe3(void* u, u32 h, u32 z, u32 mip, u32 w, u32 hh, const void* src, u32 passo) { Obj* o = pega(h, TEX); if (o && src) sobe(o, 0, 0, z, mip, w, hh, src, passo); }
static void solta(void* u, u32 h)
{
    if (!h || h >= NOBJ || !s_o[h].tipo || s_o[h].tipo == MORTO) return;
    junta_solta(); Obj* o = &s_o[h];
    if (o->tipo == COR) for (u32 i = 1; i < NOBJ; i++) if (s_o[i].tipo == VISTA && s_o[i].mae == h) solta(u, i);
    for (int i = 0; i < 4; i++) if (A.rt[i] == h) A.alvo = 0;
    if (A.z == h) A.alvo = 0;
    if (A.zult == h) A.zult = 0;
    o->tipo = MORTO; s_lixo[s_nlixo].id = h; s_lixo[s_nlixo++].q = s_q;
}

/* ---- alvos ---- */
static int usa_alvos(const u32* rt, u32 n, u32 z)
{
    u32 k[4] = {0}; for (u32 i = 0; i < n && i < 4; i++) k[i] = rt[i];
    if (A.alvo && !memcmp(A.rt, k, sizeof k) && A.z == z) return 1;
    DkImageView v[4], vz; const DkImageView* p[4]; u32 nb = 0; Obj* Z = pega(z, PROF); int lido = 0;
    for (u32 i = 0; i < 4; i++) { Obj* o = pega(k[i], COR); if (!o) break; dkImageViewDefaults(&v[i], &o->im); p[i] = &v[i]; nb = i + 1; lido |= o->lido == s_ep; }
    if (Z) { dkImageViewDefaults(&vz, &Z->im); lido |= Z->lido == s_ep; }
    if (!nb && !Z) return 0;
    if (Z && A.zult != z) { barra(DkBarrier_Full, DkInvalidateFlags_Image | DkInvalidateFlags_Zcull | DkInvalidateFlags_L2Cache); A.zult = z; } else if (s_dma) barra(DkBarrier_Full, DkInvalidateFlags_Image | DkInvalidateFlags_L2Cache); else if (lido) barra(DkBarrier_Fragments, 0);
    dkCmdBufBindRenderTargets(s_c, p, nb, Z ? &vz : NULL); memcpy(A.rt, k, sizeof k); A.z = z; A.alvo = 1; { const Obj* m = nb && k[0] ? &s_o[k[0]] : &s_o[z]; marca_gpu(m->w, m->h, nb && k[0] ? (u32)m->f : 1000u + (u32)m->f, 0); } return 1;
}
static void corta(u32 x, u32 y, u32 w, u32 h, const Obj* o)
{
    if (!w) { x = y = 0; w = o->w; h = o->h; }
    if (x >= o->w || y >= o->h) w = h = 0; else { if (w > o->w - x) w = o->w - x; if (h > o->h - y) h = o->h - y; }
    const DkScissor s = { x, y, w, h }; dkCmdBufSetScissors(s_c, 0, &s, 1); A.vale = 0; s_trab = 1;
}
static void limpa_cor(u32 s, const float c[4], u32 x, u32 y, u32 w, u32 h)
{ junta_solta(); Obj* o = pega(s, COR); if (!o || !usa_alvos(&s, 1, 0)) return; corta(x, y, w, h, o); dkCmdBufClearColorFloat(s_c, 0, DkColorMask_RGBA, c[0], c[1], c[2], c[3]); o->esc = s_ep; }
static void limpa_prof(u32 z, u32 f, float d, u8 st, u32 x, u32 y, u32 w, u32 h)
{ junta_solta(); Obj* o = pega(z, PROF); if (!o || !(f & 3) || !usa_alvos(NULL, 0, z)) return; corta(x, y, w, h, o); dkCmdBufClearDepthStencil(s_c, (f & RSX_BE_CLEAR_DEPTH) != 0, d, f & RSX_BE_CLEAR_STENCIL ? 0xFF : 0, st); o->esc = s_ep; }
static void g_limpa(void* u, u32 s, const float c[4]) { limpa_cor(s, c, 0, 0, 0, 0); }
static void g_limpa_r(void* u, u32 s, const float c[4], u32 x, u32 y, u32 w, u32 h) { limpa_cor(s, c, x, y, w, h); }
static void g_limpa_z(void* u, u32 z, u32 f, float d, u8 st) { limpa_prof(z, f, d, st, 0, 0, 0, 0); }
static void g_limpa_zr(void* u, u32 z, u32 f, float d, u8 st, u32 x, u32 y, u32 w, u32 h) { limpa_prof(z, f, d, st, x, y, w, h); }
static u32 alvo_cor(DkImageFormat fo, u32 bpp, u32 w, u32 h)
{
    const u32 k = novo(); if (!k) return 0; Obj* o = &s_o[k]; o->dim = DkImageType_2D; o->f = fo; o->bpp = bpp; o->w = w; o->h = h; o->mips = 1;
    if (!cria_imagem(o, DkImageFlags_UsageRender | DkImageFlags_Usage2DEngine)) return 0;
    o->tipo = COR; descreve(k, &o->im, 0, 0, 0); return k;
}
static u32 g_cor(void* u, rsx_be_format f, u32 w, u32 h, const void* semente, u32 passo)
{
    Obj q; memset(&q, 0, sizeof q); if (!formato(f, &q) || q.bc || !w || !h) return 0;
    junta_solta(); const u32 k = alvo_cor(q.f, q.bpp, w, h); if (!k) return 0;
    if (semente && passo) sobe(&s_o[k], 0, 0, 0, 0, w, h, semente, passo); else { const float zero[4] = {0}; limpa_cor(k, zero, 0, 0, 0, 0); }
    return k;
}
static u32 alvo_prof(u32 w, u32 h)
{
    const u32 k = novo(); if (!k || !w || !h) return 0; Obj* o = &s_o[k]; o->dim = DkImageType_2D; o->f = DkImageFormat_Z24S8; o->bpp = 4; o->w = w; o->h = h; o->mips = 1;
    if (!cria_imagem(o, DkImageFlags_UsageRender)) return 0;
    o->tipo = PROF; descreve(k, &o->im, 2, 0, 0); return k;
}
static u32 g_prof(void* u, u32 w, u32 h) { junta_solta(); const u32 k = alvo_prof(w, h); if (k) limpa_prof(k, 3, 1.0f, 0, 0, 0, 0, 0); return k; }
static u32 g_vista(void* u, u32 s, u32 remap, u32 rfmt)
{
    if (!pega(s, COR)) return 0;
    for (u32 i = 1; i < NOBJ; i++) if (s_o[i].tipo == VISTA && s_o[i].mae == s && s_o[i].remap == remap && s_o[i].rfmt == rfmt) return i;
    const u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; o->tipo = VISTA; o->mae = s; o->remap = remap; o->rfmt = rfmt; o->w = s_o[s].w; o->h = s_o[s].h; descreve(k, &s_o[s].im, 1, remap, rfmt); return k;
}

/* ---- passes de tela cheia: copias e conversoes feitas como desenho ---- */
static u32 amostrador(const DkSampler* s, u64 k)
{
    for (u32 i = 0; i < s_namo; i++) if (s_amo[i].k == k) return i;
    if (s_namo == NAMO) { LOG("amostradores demais\n"); return 0; }
    dkSamplerDescriptorInitialize(&s_ds[s_namo], s); s_amo[s_namo].k = k; s_desc_novo = 1; return s_namo++;
}
static void prepara_leitura(Obj* o)     /* o vai ser amostrado agora */
{
    o = dono(o);
    if (s_dma) barra(DkBarrier_Full, DkInvalidateFlags_Image | DkInvalidateFlags_L2Cache); else if (o->esc == s_ep) barra(DkBarrier_Fragments, DkInvalidateFlags_Image);
    o->lido = s_ep;
}
static void passe_ja(int qual, u32 src, u32 amo, const s32 d[4], const float f[4], u32 x, u32 y, u32 w, u32 h)     /* alvo ja' ligado */
{
    DkGpuAddr g; u8* p = aloca(32, &g); if (!p) return; memcpy(p, d, 16); memcpy(p + 16, f, 16);
    if (s_desc_novo) { barra(DkBarrier_None, DkInvalidateFlags_Descriptors); s_desc_novo = 0; }
    DkRasterizerState r; dkRasterizerStateDefaults(&r); r.cullMode = DkFace_None; DkColorState c; dkColorStateDefaults(&c); DkColorWriteState m; dkColorWriteStateDefaults(&m);
    DkDepthStencilState z; dkDepthStencilStateDefaults(&z); z.depthTestEnable = z.depthWriteEnable = qual == P_PROF; z.depthCompareOp = DkCompareOp_Always;
    const DkShader* sh[2] = { &s_pv, &s_pf[qual] }; dkCmdBufBindShaders(s_c, DkStageFlag_GraphicsMask, sh, 2);
    dkCmdBufBindRasterizerState(s_c, &r); dkCmdBufBindColorState(s_c, &c); dkCmdBufBindColorWriteState(s_c, &m); dkCmdBufBindDepthStencilState(s_c, &z); dkCmdBufSetDepthBounds(s_c, false, 0, 1);
    dkCmdBufBindVtxAttribState(s_c, NULL, 0); dkCmdBufBindTexture(s_c, DkStage_Fragment, 0, dkMakeTextureHandle(src, amo)); dkCmdBufBindUniformBuffer(s_c, DkStage_Fragment, 0, g, 256);
    const DkViewport v = { 0, 0, x + w, y + h, 0, 1 }; const DkScissor s = { x, y, w, h }; dkCmdBufSetViewports(s_c, 0, &v, 1); dkCmdBufSetScissors(s_c, 0, &s, 1);
    dkCmdBufDraw(s_c, DkPrimitive_Triangles, 3, 1, 0, 0); A.vale = 0; A.pipe = 0; A.nslots = ~0u; A.tf[0] = 0; s_trab = 1;
}
static const float F0[4]; static const s32 D0[4]; static u32 s_perto, s_linear;
/* [dk27] Imagens da tela de cenario (ppu_recomp_001.cpp): 0 = fundo BC1, 1 = fila RGBA. So' sobem quando a versao muda. */
extern const unsigned char* volatile g_port_cena_fundo; extern const unsigned char* volatile g_port_cena_camada; extern volatile unsigned g_port_cena_ver;
static int g_cena(void* u, int k, u32 alvo)
{
    static u32 tex[2]; static unsigned ver[2]; const unsigned v = g_port_cena_ver; const unsigned char* p = k ? g_port_cena_camada : g_port_cena_fundo; Obj* d = pega(alvo, COR);
    if (!s_tem_cena || !p || !v || !d) return 0;
    junta_solta();
    if (!tex[k]) { tex[k] = cria(k ? RSX_BE_FMT_R8G8B8A8 : RSX_BE_FMT_BC1, W, H, 1, 1, DkImageType_2D, 0, 0); if (!tex[k]) return 0; descreve(tex[k], &s_o[tex[k]].im, 0, 0, 0); ver[k] = 0; }
    if (ver[k] != v) { sobe(&s_o[tex[k]], 0, 0, 0, 0, W, H, p, k ? W * 4 : W / 4 * 8); ver[k] = v; }
    prepara_leitura(&s_o[tex[k]]); if (!usa_alvos(&alvo, 1, 0)) return 0;
    DkGpuAddr g; u8* q = aloca(32, &g); if (!q) return 0; const float f[8] = { 0, 0, 0, 0, 1.0f / d->w, 1.0f / d->h, 0, 0 }; memcpy(q, f, 32);
    if (s_desc_novo) { barra(DkBarrier_None, DkInvalidateFlags_Descriptors); s_desc_novo = 0; }
    DkRasterizerState r; dkRasterizerStateDefaults(&r); r.cullMode = DkFace_None; DkColorState c; dkColorStateDefaults(&c); dkColorStateSetBlendEnable(&c, 0, k); DkColorWriteState m; dkColorWriteStateDefaults(&m);
    DkDepthStencilState z; dkDepthStencilStateDefaults(&z); z.depthTestEnable = z.depthWriteEnable = 0;
    DkBlendState b; dkBlendStateDefaults(&b); dkBlendStateSetFactors(&b, DkBlendFactor_SrcAlpha, DkBlendFactor_InvSrcAlpha, DkBlendFactor_One, DkBlendFactor_InvSrcAlpha); if (k) mistura(&b);
    const DkShader* sh[2] = { &s_pv, &s_pcena }; dkCmdBufBindShaders(s_c, DkStageFlag_GraphicsMask, sh, 2);
    dkCmdBufBindRasterizerState(s_c, &r); dkCmdBufBindColorState(s_c, &c); dkCmdBufBindColorWriteState(s_c, &m); dkCmdBufBindDepthStencilState(s_c, &z); dkCmdBufSetDepthBounds(s_c, false, 0, 1);
    dkCmdBufBindVtxAttribState(s_c, NULL, 0); dkCmdBufBindTexture(s_c, DkStage_Fragment, 0, dkMakeTextureHandle(tex[k], s_linear)); dkCmdBufBindUniformBuffer(s_c, DkStage_Fragment, 0, g, 256);
    const DkViewport vp = { 0, 0, d->w, d->h, 0, 1 }; const DkScissor s = { 0, 0, d->w, d->h }; dkCmdBufSetViewports(s_c, 0, &vp, 1); dkCmdBufSetScissors(s_c, 0, &s, 1);
    dkCmdBufDraw(s_c, DkPrimitive_Triangles, 3, 1, 0, 0); A.vale = 0; A.pipe = 0; A.nslots = ~0u; A.tf[0] = 0; s_trab = 1; d->esc = s_ep; return 1;
}
static int passe(int qual, u32 src, u32 dst, u32 sx, u32 sy, u32 dx, u32 dy, u32 w, u32 h)
{
    Obj* d = &s_o[dst]; if (src != dst) prepara_leitura(&s_o[src]);
    if (!usa_alvos(d->tipo == COR ? &dst : NULL, d->tipo == COR, d->tipo == PROF ? dst : 0)) return 0;
    const s32 k[4] = { (s32)sx - (s32)dx, (s32)sy - (s32)dy, 0, 0 }; passe_ja(qual, src, s_perto, k, F0, dx, dy, w, h); d->esc = s_ep; return 1;
}
static u32 g_copia_prof_em(void* u, u32 z, u32 dst) { junta_solta(); Obj* p = pega(z, PROF); Obj* d = pega(dst, PROF); if (!p || !d) return 0; return passe(P_PROF, z, dst, 0, 0, 0, 0, d->w < p->w ? d->w : p->w, d->h < p->h ? d->h : p->h) ? dst : 0; }
static u32 g_copia_prof(void* u, u32 z, u32 w, u32 h)
{
    junta_solta(); Obj* p = pega(z, PROF); if (!p) return 0; if (w > p->w) w = p->w;
    if (h > p->h) h = p->h;
    const u32 k = alvo_prof(w, h); return k ? g_copia_prof_em(u, z, k) : 0;
}
static u32 g_copia_cor(void* u, u32 s) { junta_solta(); Obj* t = pega(s, COR); if (!t) return 0; const u32 k = alvo_cor(t->f, t->bpp, t->w, t->h); if (k) passe(P_COR, s, k, 0, 0, 0, 0, t->w, t->h); return k; }
static int g_copia(void* u, u32 a, u32 sx, u32 sy, u32 b, u32 dx, u32 dy, u32 w, u32 h)
{
    junta_solta(); Obj* s = pega(a, COR); Obj* d = pega(b, COR); if (!s || !d || s->f != d->f || a == b || sx + w > s->w || sy + h > s->h || dx + w > d->w || dy + h > d->h) return 0;
    return passe(P_COR, a, b, sx, sy, dx, dy, w, h);
}
static u32 g_prof_cor(void* u, u32 z, u32 w, u32 h, u32 rfmt)
{
    const u32 f = rfmt & 0x9F; const int d16 = f == 0x92; junta_solta(); Obj* p = pega(z, PROF); if (!p || (f != 0x85 && !d16) || !w || !h || w > p->w || h > p->h) return 0;
    const u32 k = alvo_cor(d16 ? DkImageFormat_R16_Unorm : DkImageFormat_RGBA8_Unorm, d16 ? 2 : 4, w, h); if (k) passe(d16 ? P_D16 : P_D24, z, k, 0, 0, 0, 0, w, h); return k;
}
static void g_escreve(void* u, u32 s, u32 x, u32 y, u32 w, u32 h, const void* l, u32 passo) { Obj* o = pega(s, COR); if (!o || o->f != DkImageFormat_RGBA8_Unorm || !l || x + w > o->w || y + h > o->h) return; sobe(o, x, y, 0, 0, w, h, l, passo); }
static DkMemBlock s_vol; static u32 s_volt;
static void le(const DkImage* im, u32 bpp, u32 x, u32 y, u32 w, u32 h, void* out, u32 passo)
{
    const u32 n = w * h * bpp; if (n > s_volt) { if (s_vol) solta_bloco(s_vol); s_volt = (n + 0xFFFFF) & ~0xFFFFFu; s_vol = bloco_mem(s_volt, DkMemBlockFlags_CpuCached | DkMemBlockFlags_GpuCached); if (!s_vol) { s_volt = 0; return; } }
    barra(DkBarrier_Full, DkInvalidateFlags_Image | DkInvalidateFlags_L2Cache); DkImageView v; dkImageViewDefaults(&v, im); const DkImageRect r = { x, y, 0, w, h, 1 }; const DkCopyBuf b = { dkMemBlockGetGpuAddr(s_vol), 0, 0 };
    dkCmdBufCopyImageToBuffer(s_c, &v, &r, &b, 0); s_dma = 1; barra(DkBarrier_Full, DkInvalidateFlags_L2Cache); sincroniza();
    const u8* p = dkMemBlockGetCpuAddr(s_vol); armDCacheFlush((void*)p, n); for (u32 i = 0; i < h; i++) memcpy((u8*)out + i * passo, p + i * w * bpp, w * bpp);
}
static void g_le(void* u, u32 s, u32 x, u32 y, u32 w, u32 h, void* out, u32 passo) { junta_solta(); Obj* o = pega(s, COR); if (!o || !out || !w || !h || x + w > o->w || y + h > o->h) return; le(&o->im, o->bpp, x, y, w, h, out, passo); }
static int g_le_prof(void* u, u32 z, u32 x, u32 y, u32 w, u32 h, float* out, u32 passo)
{
    junta_solta(); Obj* o = pega(z, PROF); if (!o || !out || !w || !h || x + w > o->w || y + h > o->h) return -1;
    const u32 k = alvo_cor(DkImageFormat_R32_Float, 4, w, h); if (!k) return -1; passe(P_COR, z, k, x, y, 0, 0, w, h); le(&s_o[k].im, 4, 0, 0, w, h, out, passo); solta(u, k); return 0;
}

/* ---- shaders ---- */
static u64 fnv(const void* p, size_t n, u64 h) { const u8* b = p; while (n--) h = (h ^ *b++) * 1099511628211ull; return h; }
static int carrega(DkShader* s, const char* nome)
{
    FILE* f = fopen(nome, "rb"); if (!f) return 0; fseek(f, 0, SEEK_END); const u32 n = ftell(f); rewind(f);
    if (!n || s_codpos + n + DK_SHADER_CODE_UNUSABLE_SIZE > CODT) { LOG("sem espaco para shaders\n"); fclose(f); return 0; }
    const u32 o = s_codpos; void* t = malloc(n); const int ok = t && fread(t, 1, n, f) == n; fclose(f); if (ok) memcpy((u8*)dkMemBlockGetCpuAddr(s_cod) + o, t, n); free(t); if (!ok) return 0;
    s_codpos += (n + DK_SHADER_CODE_ALIGNMENT - 1) & ~(DK_SHADER_CODE_ALIGNMENT - 1); DkShaderMaker m; dkShaderMakerDefaults(&m, s_cod, o); dkShaderInitialize(s, &m); return dkShaderIsValid(s);
}
static void le_todos(void)
{
    const u64 t0 = armGetSystemTick(); DIR* p = opendir("shaders_dk"); if (!p) return;
    for (struct dirent* e; (e = readdir(p)) && s_nsh < 4096;) {
        char* f; const u64 h = strtoull(e->d_name, &f, 16); if (f != e->d_name + 16 || strcmp(f, ".dksh")) continue;
        char d[80]; snprintf(d, sizeof d, "shaders_dk/%s", e->d_name); if (carrega(&s_sh[s_nsh].s, d)) { s_sh[s_nsh].h = h; s_sh[s_nsh++].ok = 1; }
    }
    closedir(p); LOG("%u shaders lidos do cartao em %llu ms\n", s_nsh, (unsigned long long)(armTicksToNs(armGetSystemTick() - t0) / 1000000));
}
static DkShader* shader(const char* hlsl, int ps, const s8* slot, u32 n)
{
    char* t = nx_hlsl_glsl(hlsl, ps, (const signed char*)slot, n); if (!t) return NULL; const u64 h = fnv(t, strlen(t), 1469598103934665603ull); u32 i;
    for (i = 0; i < s_nsh; i++) if (s_sh[i].h == h) break;
    if (i == s_nsh && s_nsh < 4096) {
        s_nsh++; s_sh[i].h = h; char d[80]; snprintf(d, sizeof d, "shaders_dk/%016llx.dksh", (unsigned long long)h); s_sh[i].ok = carrega(&s_sh[i].s, d);
        if (!s_sh[i].ok) { s_faltam++; mkdir("shaders_falta", 0777); snprintf(d, sizeof d, "shaders_falta/%016llx.%s", (unsigned long long)h, ps ? "frag" : "vert"); FILE* f = fopen("shaders_falta/novo.tmp", "wb"); if (f) { fputs(t, f); fclose(f); rename("shaders_falta/novo.tmp", d); } LOG("falta o shader %s\n", d);
            if (getenv("NX_COLHE")) { snprintf(d, sizeof d, "shaders_dk/%016llx.dksh", (unsigned long long)h); for (int k = 0; k < 300 && !s_sh[i].ok; k++) { svcSleepThread(50000000ll); if (!access(d, 0)) s_sh[i].ok = carrega(&s_sh[i].s, d); } if (s_sh[i].ok) { s_faltam--; LOG("  convertido na hora\n"); } } }
    }
    free(t); return i < s_nsh && s_sh[i].ok ? &s_sh[i].s : NULL;
}
static DkBlendFactor fator(u32 f)
{
    static const u8 T[] = { DkBlendFactor_SrcColor, DkBlendFactor_InvSrcColor, DkBlendFactor_SrcAlpha, DkBlendFactor_InvSrcAlpha, DkBlendFactor_DstAlpha, DkBlendFactor_InvDstAlpha, DkBlendFactor_DstColor, DkBlendFactor_InvDstColor, DkBlendFactor_SrcAlphaSaturate };
    if (!f) return DkBlendFactor_Zero;
    return f >= 0x300 && f <= 0x308 ? T[f - 0x300] : f == 0x8001 ? DkBlendFactor_ConstColor : f == 0x8002 ? DkBlendFactor_InvConstColor : f == 0x8003 ? DkBlendFactor_ConstAlpha : f == 0x8004 ? DkBlendFactor_InvConstAlpha : DkBlendFactor_One;
}
static DkBlendOp conta(u32 e) { return e == 0x8007 ? DkBlendOp_Min : e == 0x8008 ? DkBlendOp_Max : e == 0x800A ? DkBlendOp_Sub : e == 0x800B ? DkBlendOp_RevSub : DkBlendOp_Add; }
static DkCompareOp teste(u32 f) { return f >= 0x200 && f <= 0x207 ? DkCompareOp_Never + (f - 0x200) : DkCompareOp_Always; }
static DkStencilOp opst(u32 o) { switch (o) { case 0: return DkStencilOp_Zero; case 0x1E01: return DkStencilOp_Replace; case 0x1E02: return DkStencilOp_Incr; case 0x1E03: return DkStencilOp_Decr; case 0x150A: return DkStencilOp_Invert; case 0x8507: return DkStencilOp_IncrWrap; case 0x8508: return DkStencilOp_DecrWrap; default: return DkStencilOp_Keep; } }
static u32 g_pipe(void* u, const char* vs, const char* ps, const rsx_be_render_state* r, const rsx_vertex_layout_plan* l, u32 passo, rsx_be_format f, u32 nrt)
{
    if (s_np >= NPIPE) { LOG("pipelines demais\n"); return 0; }
    DkShader* a = shader(vs, 0, l->slot_by_attr, nrt); DkShader* b = shader(ps, 1, l->slot_by_attr, nrt); if (!a || !b) return 0;
    Pipe* q = &s_p[s_np++]; q->uso = 1; q->v = a; q->p = b; q->rs = *r; q->nslots = l->count; q->passo = passo; q->nrt = nrt;
    dkRasterizerStateDefaults(&q->ras); static int inv = -1; if (inv < 0) inv = getenv("NX_FACE") != NULL;
    q->ras.cullMode = !r->cull_enable ? DkFace_None : r->cull_face == 0x404 ? DkFace_Front : r->cull_face == 0x408 ? DkFace_FrontAndBack : DkFace_Back; if (r->cull_enable && r->cull_face == 0x408) q->ras.cullMode = DkFace_Front;     /* igual ao OpenGL */
    q->ras.frontFace = ((r->front_face == 0x901) ^ inv) ? DkFrontFace_CCW : DkFrontFace_CW; q->ras.depthClampEnable = r->depth_clamp != 0; q->ras.depthBiasEnableMask = DkPolygonFlag_Fill;
    dkColorStateDefaults(&q->cor); q->mas.masks = 0;
    for (u32 i = 0; i < nrt && i < 4; i++) {
        int R = !!(r->color_mask >> 16 & 255), G = !!(r->color_mask >> 8 & 255), B = !!(r->color_mask & 255), Al = !!(r->color_mask >> 24 & 255), m = r->blend_enable != 0;
        if (i) { const u32 n = r->color_mask_mrt >> (i * 4) & 15; Al = n & 1; R = n >> 1 & 1; G = n >> 2 & 1; B = n >> 3 & 1; m = r->blend_mrt >> i & 1; }
        dkColorWriteStateSetMask(&q->mas, i, R | G << 1 | B << 2 | Al << 3); dkColorStateSetBlendEnable(&q->cor, i, m);
    }
    dkBlendStateDefaults(&q->mis); dkBlendStateSetOps(&q->mis, conta(r->eq_rgb), conta(r->eq_a)); dkBlendStateSetFactors(&q->mis, fator(r->sf_rgb), fator(r->df_rgb), fator(r->sf_a), fator(r->df_a));
    if (r->color_mask == 0x03030303u) {     /* silhueta da selecao do Versus */
        for (u32 i = 0; i < nrt && i < 4; i++) dkColorStateSetBlendEnable(&q->cor, i, true);
        const bool m = r->blend_enable != 0; dkBlendStateSetOps(&q->mis, DkBlendOp_Add, m ? conta(r->eq_a) : DkBlendOp_Add);
        dkBlendStateSetFactors(&q->mis, DkBlendFactor_Zero, m ? fator(r->df_rgb) : DkBlendFactor_Zero, m ? fator(r->sf_a) : DkBlendFactor_One, m ? fator(r->df_a) : DkBlendFactor_Zero);
    }
    DkDepthStencilState* d = &q->ds; dkDepthStencilStateDefaults(d); d->depthTestEnable = r->depth_test != 0; d->depthWriteEnable = r->depth_test && r->depth_write; d->depthCompareOp = teste(r->depth_func); d->stencilTestEnable = r->stencil_enable != 0;
    d->stencilFrontFailOp = opst(r->s_fail); d->stencilFrontDepthFailOp = opst(r->s_zfail); d->stencilFrontPassOp = opst(r->s_zpass); d->stencilFrontCompareOp = teste(r->s_func); const int t = r->stencil_two_sided != 0;
    d->stencilBackFailOp = opst(t ? r->bs_fail : r->s_fail); d->stencilBackDepthFailOp = opst(t ? r->bs_zfail : r->s_zfail); d->stencilBackPassOp = opst(t ? r->bs_zpass : r->s_zpass); d->stencilBackCompareOp = teste(t ? r->bs_func : r->s_func);
    return s_np;
}
static void g_solta_pipe(void* u, u32 p) { if (p && p <= s_np) { junta_solta(); s_p[p - 1].uso = 0; } }

/* A biblioteca 0.5.0 usa dstColorBlendFactor tambem no registro FuncAlphaDst: regrava so' esse, com o fator certo, quando os dois diferem. */
static void mistura(const DkBlendState* m)
{
    const DkBlendState b[4] = { *m, *m, *m, *m }; dkCmdBufBindBlendStates(s_c, 0, b, 4); if (m->dstAlphaBlendFactor == m->dstColorBlendFactor) return;
    const u32 f = m->dstAlphaBlendFactor, v = (f & 0x20 ? 0xC000 : 0) | (f & 0x1F); u32 w[8]; for (u32 i = 0; i < 4; i++) { w[i * 2] = 1u << 29 | 1u << 16 | (0x786 + i * 8); w[i * 2 + 1] = v; } dkCmdBufReplayCmds(s_c, w, 8);
}

/* ---- estado ---- */
static DkWrapMode volta(u32 w, int borda3) { switch (w & 15) { case 1: return DkWrapMode_Repeat; case 2: return DkWrapMode_MirroredRepeat; case 4: return borda3 ? DkWrapMode_ClampToEdge : DkWrapMode_ClampToBorder; default: return DkWrapMode_ClampToEdge; } }
static u32 amostra(const rsx_be_sampler_desc* d)
{
    u32 a, b; memcpy(&a, &d->min_lod, 4); memcpy(&b, &d->max_lod, 4);
    const u64 k = 1ull << 63 | d->min_linear | d->mag_linear << 1 | d->mip_linear << 2 | d->mip_present << 3 | (d->wrap_s & 15) << 4 | (d->wrap_t & 15) << 8 | (d->wrap_r & 15) << 12 | (u64)(a >> 16) << 16 | (u64)(b >> 16) << 32 | (u64)(d->border & 3) << 60;
    static u64 uk; static u32 ui; if (uk == k) return ui;
    DkSampler s; dkSamplerDefaults(&s); const int m = d->mip_present; s.magFilter = d->mag_linear ? DkFilter_Linear : DkFilter_Nearest; s.minFilter = d->min_linear ? DkFilter_Linear : DkFilter_Nearest;
    s.mipFilter = d->mip_linear && m ? DkMipFilter_Linear : DkMipFilter_Nearest; s.wrapMode[0] = volta(d->wrap_s, d->border == 3); s.wrapMode[1] = volta(d->wrap_t, d->border == 3); s.wrapMode[2] = volta(d->wrap_r, d->border == 3);
    s.lodClampMin = d->min_lod; s.lodClampMax = m && d->max_lod > d->min_lod ? d->max_lod : d->min_lod;
    for (int i = 0; i < 3; i++) s.borderColor[i].value_f = d->border == 2;
    s.borderColor[3].value_f = d->border != 0; uk = k; return ui = amostrador(&s, k);
}
static u32 s_nesp; static void g_espera(void* u, u32 por_que) { s_nesp++; junta_solta(); }
static void g_alvos(void* u, const u32* s, u32 n, u32 z) { E.nrt = n > 4 ? 4 : n; for (u32 i = 0; i < 4; i++) E.rt[i] = i < E.nrt ? s[i] : 0; E.z = z; }
static void g_usa(void* u, u32 p) { E.pipe = p; }
static u8 s_cc[2][16384];
static void constantes(int b, const void* d, u32 n)
{
    if (!d || !n || n > sizeof s_cc[b] || (s_u[b].n == n && !memcmp(s_cc[b], d, n))) return;
    junta_solta(); memcpy(s_cc[b], d, n); s_u[b].n = n; s_ubo_sujo[b] = 2;       /* 2: ainda por enviar */
}
static void g_cvs(void* u, const void* d, u32 n) { constantes(0, d, n); }
static void g_cvs_faixa(void* u, const void* d, u32 n, u32 de, u32 ate, u32 cauda)
{
    const u8* p = d; if (s_u[0].n != n) { constantes(0, d, n); return; }       /* quadro novo: tudo de novo */
    const int fim = memcmp(s_cc[0] + cauda, p + cauda, n - cauda) != 0; if (ate <= de && !fim) return;
    junta_solta(); if (ate > de) memcpy(s_cc[0] + de, p + de, ate - de); if (fim) memcpy(s_cc[0] + cauda, p + cauda, n - cauda); s_ubo_sujo[0] = 2;
}
static void g_cps(void* u, const void* d, u32 n) { constantes(1, d, n); }
static void g_texs(void* u, const u32* t, const rsx_be_sampler_desc* s, u32 m) { E.mtex = m; for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if (m >> i & 1) { E.tex[i] = t[i]; E.amo[i] = amostra(&s[i]); } else E.tex[i] = 0; }
static void g_vtexs(void* u, const u32* t, const rsx_be_sampler_desc* s, u32 m) { E.mvtex = m; for (u32 i = 0; i < RSX_BE_MAX_VERTEX_TEXTURES; i++) if (m >> i & 1) { E.vtex[i] = t[i]; E.vamo[i] = amostra(&s[i]); } }
static void g_vp(void* u, float x, float y, float w, float h) { E.vp[0] = x; E.vp[1] = y; E.vp[2] = w; E.vp[3] = h; }
static void g_sc(void* u, u32 x, u32 y, u32 w, u32 h) { E.sc[0] = x; E.sc[1] = y; E.sc[2] = w; E.sc[3] = h; }
static void g_sref(void* u, u32 r) { E.sref = r; }
static void g_lim(void* u, float a, float b) { E.db[0] = a < 0 ? 0 : a > 1 ? 1 : a; E.db[1] = b < 0 ? 0 : b > 1 ? 1 : b; }
static void g_vies(void* u, float s, float n, u32 bits) { E.bias[0] = s; E.bias[1] = bits == 16 ? n * 256.0f : n; }
static void g_mist(void* u, const float c[4]) { memcpy(E.cor, c, 16); }
static int amostravel(u32 h) { return h && h < NOBJ && s_o[h].tipo != NADA && s_o[h].tipo != MORTO; }
static void prende(DkStage e, DkResHandle* a, u32 un, u32 h, u32 amo) { if (!amostravel(h)) return; const DkResHandle k = dkMakeTextureHandle(h, amo); if (a[un] != k) { dkCmdBufBindTexture(s_c, e, un, k); a[un] = k; } }
volatile int nx_foto_pede; static int s_foto_pad;      /* [dk54] os dois analogicos apertados juntos: foto e estado do quadro */
static FILE* s_diz; static u32 s_dizn, s_dizt, s_dizz;
static struct { u64 h; int ok[8]; DkShader s[8]; } s_vr[32]; static u32 s_nvr, s_var, s_piso; static int s_provaj;      /* versoes dos shaders do piso, so' para achar o defeito */
static void le_versoes(void)
{
    DIR* p = opendir("shaders_var6"); if (!p) return;
    for (struct dirent* e; (e = readdir(p));) {
        char* f; const u64 h = strtoull(e->d_name, &f, 16); const int k = f == e->d_name + 16 && *f == '_' ? f[1] - '0' : 0; if (k < 1 || k > 7) continue;
        u32 i = 0; while (i < s_nvr && s_vr[i].h != h) i++; if (i == 32) continue; if (i == s_nvr) s_vr[s_nvr++].h = h;
        char d[80]; snprintf(d, sizeof d, "shaders_var6/%.40s", e->d_name); s_vr[i].ok[k] = carrega(&s_vr[i].s[k], d);
    }
    closedir(p); LOG("%u shaders do piso com versoes de prova\n", s_nvr);
}
static const DkShader* versao(const DkShader* s)
{
    if (!s_nvr) return s;
    const u64 h = s_sh[((const u8*)s - (const u8*)&s_sh[0].s) / sizeof s_sh[0]].h; for (u32 i = 0; i < s_nvr; i++) if (s_vr[i].h == h) { s_piso = 1; return s_var && s_provaj && s_vr[i].ok[s_var] ? &s_vr[i].s[s_var] : s; }
    return s;
}
static u64 hsh(const DkShader* s) { return s_sh[((const u8*)s - (const u8*)&s_sh[0].s) / sizeof s_sh[0]].h; }
static void diz(const Pipe* P, int top, const float* v, u32 nv, u32 ni, u32 passo)
{
    const rsx_be_render_state* r = &P->rs; const Obj* c = &s_o[E.rt[0]]; FILE* f = s_diz;
    fprintf(f, "D %u v=%016llx p=%016llx alvo=%u/%u %ux%u prof=%u top=%d nv=%u ni=%u zt=%d zw=%d zf=%x mistura=%d %x %x mascara=%x vies=%g,%g", s_dizt++, (unsigned long long)hsh(P->v), (unsigned long long)hsh(P->p), E.rt[0], E.nrt, c->w, c->h, E.z, top, nv, ni,
        (int)r->depth_test, (int)r->depth_write, (unsigned)r->depth_func, (int)r->blend_enable, (unsigned)r->sf_rgb, (unsigned)r->df_rgb, (unsigned)r->color_mask, E.bias[0], E.bias[1]);
    for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if (E.mtex >> i & 1) { const Obj* o = &s_o[E.tex[i]]; fprintf(f, " t%u=%u:%u:%u:%ux%u:%016llx", i, E.tex[i], o->tipo, (unsigned)o->f, o->w, o->h, (unsigned long long)s_amo[E.amo[i]].k); }
    fprintf(f, "\n"); static int todas = -1; if (todas < 0) todas = getenv("NX_DIZ") != NULL; if (!todas && !s_foto_pad && !(E.mtex >> 7 & 1)) return;
    if (pega(E.tex[7], PROF)) s_dizz = E.tex[7];
    fprintf(f, " V"); for (u32 i = 0; i < passo / 4; i++) fprintf(f, " %g", v[i]);
    for (int k = 0; k < 2; k++) { const float* q = (const float*)s_cc[k]; fprintf(f, "\n %s", k ? "P" : "C"); for (u32 i = 0; i < s_u[k].n / 16; i++) if (k || q[i * 4] || q[i * 4 + 1] || q[i * 4 + 2] || q[i * 4 + 3]) fprintf(f, " %u:%g,%g,%g,%g", i, q[i * 4], q[i * 4 + 1], q[i * 4 + 2], q[i * 4 + 3]); }
    fprintf(f, "\n");
}
static void desenha_ja(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni, DkGpuAddr gv, DkGpuAddr gi)       /* gv, gi: ja' na memoria da placa */
{
    static const u8 T[] = { 0, DkPrimitive_Points, DkPrimitive_Lines, DkPrimitive_LineStrip, DkPrimitive_Triangles, DkPrimitive_TriangleStrip };
    if (!E.pipe || !v || !nv || top < RSX_TOPOLOGY_POINTS || top > RSX_TOPOLOGY_TRIANGLE_STRIP) return;
    Pipe* P = &s_p[E.pipe - 1]; Obj* c = pega(E.rt[0], COR); if (!P->uso || !c || passo != P->passo) return;
    Obj* z = pega(E.z, PROF); const rsx_be_render_state* r = &P->rs;
    for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if ((E.mtex >> i & 1) && amostravel(E.tex[i])) prepara_leitura(&s_o[E.tex[i]]);
    for (u32 i = 0; i < RSX_BE_MAX_VERTEX_TEXTURES; i++) if ((E.mvtex >> i & 1) && amostravel(E.vtex[i])) prepara_leitura(&s_o[E.vtex[i]]);
    if (!usa_alvos(E.rt, E.nrt, z ? E.z : 0)) return;
    if (s_desc_novo) { barra(DkBarrier_None, DkInvalidateFlags_Descriptors); s_desc_novo = 0; }
    if (A.pipe != E.pipe) {
        const DkShader* sh[2] = { P->v, versao(P->p) }; dkCmdBufBindShaders(s_c, DkStageFlag_GraphicsMask, sh, 2); dkCmdBufBindRasterizerState(s_c, &P->ras); dkCmdBufBindColorState(s_c, &P->cor); dkCmdBufBindColorWriteState(s_c, &P->mas);
        mistura(&P->mis); dkCmdBufBindDepthStencilState(s_c, &P->ds);
        if (A.nslots != P->nslots + 1 || A.vale == 0) { DkVtxAttribState a[16]; memset(a, 0, sizeof a); const u32 n = P->nslots > 16 ? 16 : P->nslots; for (u32 i = 0; i < n; i++) { a[i].offset = i * 16; a[i].size = DkVtxAttribSize_4x32; a[i].type = DkVtxAttribType_Float; } dkCmdBufBindVtxAttribState(s_c, a, n); A.nslots = P->nslots + 1; }
        const DkVtxBufferState vb = { passo, 0 }; dkCmdBufBindVtxBufferState(s_c, &vb, 1); if (!r->depth_bounds_test) dkCmdBufSetDepthBounds(s_c, false, 0, 1);
    }
    const int np = A.pipe != E.pipe || !A.vale; const u32 tam = c->w << 16 | c->h; A.pipe = E.pipe;
    if (r->stencil_enable && (np || A.sref != E.sref)) { A.sref = E.sref; dkCmdBufSetStencil(s_c, DkFace_FrontAndBack, r->s_write_mask & 255, E.sref & 255, r->s_func_mask & 255); }
    if (r->depth_bounds_test && (np || memcmp(A.db, E.db, 8))) { memcpy(A.db, E.db, 8); dkCmdBufSetDepthBounds(s_c, true, E.db[0], E.db[1] < E.db[0] ? E.db[0] : E.db[1]); }
    if (!A.vale || memcmp(A.bias, E.bias, 8)) { memcpy(A.bias, E.bias, 8); dkCmdBufSetDepthBias(s_c, E.bias[1], 0, E.bias[0]); }
    if (!A.vale || memcmp(A.cor, E.cor, 16)) { memcpy(A.cor, E.cor, 16); dkCmdBufSetBlendConst(s_c, E.cor[0], E.cor[1], E.cor[2], E.cor[3]); }
    if (!A.vale || A.tam != tam || memcmp(A.vp, E.vp, 16)) { memcpy(A.vp, E.vp, 16); const DkViewport vp = { E.vp[0], E.vp[1], E.vp[2] > 0 ? E.vp[2] : c->w, E.vp[3] > 0 ? E.vp[3] : c->h, 0, 1 }; dkCmdBufSetViewports(s_c, 0, &vp, 1); }
    if (!A.vale || A.tam != tam || memcmp(A.sc, E.sc, 16)) { memcpy(A.sc, E.sc, 16); corta(E.sc[0], E.sc[1], E.sc[2], E.sc[3], c); if (!E.sc[2]) { const DkScissor s = { 0, 0, 0, 0 }; dkCmdBufSetScissors(s_c, 0, &s, 1); } }
    A.vale = 1; A.tam = tam;
    for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if (E.mtex >> i & 1) prende(DkStage_Fragment, A.tf, i, E.tex[i], E.amo[i]);
    for (u32 i = 0; i < RSX_BE_MAX_VERTEX_TEXTURES; i++) if (E.mvtex >> i & 1) prende(DkStage_Vertex, A.tv, 16 + i, E.vtex[i], E.vamo[i]);
    for (int b = 0; b < 2; b++) if (s_ubo_sujo[b] && s_u[b].n) {
        const u32 n = (s_u[b].n + 255) & ~255u; if (s_ubo_sujo[b] == 2 || !s_u[b].g) { u8* p = aloca(n, &s_u[b].g); if (!p) return; memcpy(p, s_cc[b], s_u[b].n); }
        dkCmdBufBindUniformBuffer(s_c, b ? DkStage_Fragment : DkStage_Vertex, b, s_u[b].g, n); s_ubo_sujo[b] = 0;
    }
    if (s_diz) diz(P, top, v, nv, ni, passo);
    if (!gv) { u8* p = aloca(nv * passo, &gv); if (!p) return; memcpy(p, v, nv * passo); } dkCmdBufBindVtxBuffer(s_c, 0, gv, nv * passo);
    if (ind && ni) { if (!gi) { u8* p = aloca(ni * 4, &gi); if (!p) return; memcpy(p, ind, ni * 4); } dkCmdBufBindIdxBuffer(s_c, DkIdxFormat_Uint32, gi); dkCmdBufDrawIndexed(s_c, T[top], ni, 1, 0, 0, 0); }
    else dkCmdBufDraw(s_c, T[top], nv, 1, 0, 0);
    for (u32 i = 0; i < E.nrt; i++) { Obj* o = pega(E.rt[i], COR); if (o) o->esc = s_ep; }
    if (z && r->depth_test && (r->depth_write || r->stencil_enable)) z->esc = s_ep;
    s_trab = 1; s_draws++;
}

/* ---- juncao de desenhos vizinhos com o mesmo estado ---- */
#define JV (4u << 20)
#define JI (1u << 18)
static struct { __typeof__(E) e; u32 nv, ni, passo; u8* v; u32* i; DkGpuAddr gv, gi; } J;     /* gv != 0: vertices e indices ja' na placa */
static u8* s_jv; static u32* s_ji;      /* area de juncao em memoria comum, para o caminho antigo */
/* Vertices direto na memoria da placa (NX_DIRETO=0 desliga; NX_ALTERNA=5 alterna): o motor escreve em `p` e devolve o mesmo ponteiro no desenho. */
static struct { u8* p; DkGpuAddr g; u32 n; } R;
static void* g_reserva(void* u, u32 n)
{
    static int on = -1, alt; extern volatile int nx_alterna; if (on < 0) { const char* e = getenv("NX_DIRETO"); const char* a = getenv("NX_ALTERNA"); on = !(e && *e == '0'); alt = a && *a == '5'; }
    R.p = NULL; if (!on || (alt && !nx_alterna)) return NULL;
    R.p = aloca_em(2, n, 16, &R.g); R.n = n; return R.p;
}
/* Geometria guardada entre quadros: blocos de 4 MB preenchidos em sequencia. Um bloco so' e' reaproveitado depois que a placa
 * terminou o ultimo quadro que o usou; se todos estiverem em uso, esvazia tudo (no maximo a cada 300 quadros). */
#define GB (4u << 20)
#define NG 24
static struct { DkMemBlock m; u32 ger, uso, pos; } s_g[NG]; static u32 s_gat, s_gvez, s_gusos, s_gvazio;
static void* g_guarda(void* u, u32 n, rsx_be_keep* k)
{
    n = (n + 255) & ~255u; if (n > GB) return NULL;
    if (!s_g[s_gat].m || s_g[s_gat].pos + n > GB) {
        int b = -1; for (int i = 0; i < NG; i++) { if (!s_g[i].m) { b = i; break; } if (s_g[i].uso + NQ <= s_q && (b < 0 || s_g[i].uso < s_g[b].uso)) b = i; }
        if (b < 0) { if (s_q - s_gvez > 300) { s_gvez = s_q; s_gvazio++; for (int i = 0; i < NG; i++) s_g[i].ger++; } return NULL; }
        if (!s_g[b].m && !(s_g[b].m = bloco_mem(GB, DkMemBlockFlags_CpuUncached | DkMemBlockFlags_GpuCached))) return NULL;
        s_g[b].ger++; s_g[b].pos = 0; s_gat = b;
    }
    const u32 p = s_g[s_gat].pos; s_g[s_gat].pos += n; s_g[s_gat].uso = s_q; s_env += n;
    k->block = s_gat; k->generation = s_g[s_gat].ger; k->gpu = dkMemBlockGetGpuAddr(s_g[s_gat].m) + p; return k->cpu = (u8*)dkMemBlockGetCpuAddr(s_g[s_gat].m) + p;
}
static int g_guarda_vale(void* u, const rsx_be_keep* k) { if (s_g[k->block].ger != k->generation) return 0; s_g[k->block].uso = s_q; return 1; }
static void soma_indices(u32* __restrict d, const u32* __restrict f, u32 ni, u32 so) { u32 k = 0; const uint32x4_t q = vdupq_n_u32(so); for (; k + 4 <= ni; k += 4) vst1q_u32(d + k, vaddq_u32(vld1q_u32(f + k), q)); for (; k < ni; k++) d[k] = f[k] + so; }
static void junta_solta(void)
{
    if (!J.ni) return;
    const u32 nv = J.nv, ni = J.ni; J.nv = J.ni = 0; const __typeof__(E) g = E; E = J.e; desenha_ja(NULL, RSX_TOPOLOGY_TRIANGLES, J.v, nv, J.passo, J.i, ni, J.gv, J.gi); E = g;
}
static int mesmo_estado(void)
{
    const __typeof__(E) *a = &J.e, *b = &E;
    if (a->pipe != b->pipe || a->nrt != b->nrt || a->z != b->z || a->mtex != b->mtex || a->mvtex != b->mvtex || a->sref != b->sref || memcmp(a->rt, b->rt, sizeof a->rt)
        || memcmp(a->vp, b->vp, 16) || memcmp(a->sc, b->sc, 16) || memcmp(a->db, b->db, 8) || memcmp(a->bias, b->bias, 8) || memcmp(a->cor, b->cor, 16)) return 0;
    for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if ((a->mtex >> i & 1) && (a->tex[i] != b->tex[i] || a->amo[i] != b->amo[i])) return 0;
    for (u32 i = 0; i < RSX_BE_MAX_VERTEX_TEXTURES; i++) if ((a->mvtex >> i & 1) && (a->vtex[i] != b->vtex[i] || a->vamo[i] != b->vamo[i])) return 0;
    return 1;
}
static void desenha(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni)
{
    s_ped++;
    const DkGpuAddr gv = v && v == R.p && nv * passo <= R.n ? R.g : 0; R.p = NULL;
    if (top != RSX_TOPOLOGY_TRIANGLES || !ind || !ni || !v || !nv || nv > 1024 || ni > 6144) { junta_solta(); desenha_ja(u, top, v, nv, passo, ind, ni, gv, 0); return; }
    if (gv) {       /* junta so' se vertices e indices ficaram logo depois dos anteriores */
        DkGpuAddr gi; u32* d = (u32*)aloca_em(1, ni * 4, 4, &gi); if (!d) return;
        if (J.ni && (!J.gv || J.passo != passo || gv != J.gv + (u64)J.nv * passo || gi != J.gi + (u64)J.ni * 4 || J.ni + ni > JI || !mesmo_estado())) junta_solta();
        if (!J.ni) { J.e = E; J.passo = passo; J.v = (u8*)v; J.i = d; J.gv = gv; J.gi = gi; }
        soma_indices(d, ind, ni, J.nv); J.nv += nv; J.ni += ni; return;
    }
    if (J.ni && (J.gv || J.passo != passo || (J.nv + nv) * passo > JV || J.ni + ni > JI || !mesmo_estado())) junta_solta();
    if (!J.ni) { J.e = E; J.passo = passo; J.v = s_jv; J.i = s_ji; J.gv = J.gi = 0; }
    memcpy(J.v + J.nv * passo, v, nv * passo); soma_indices(J.i + J.ni, ind, ni, J.nv);
    J.nv += nv; J.ni += ni;
}
static void g_desenha(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni) { const u64 t = armGetSystemTick(); desenha(u, top, v, nv, passo, ind, ni); s_tdes += armGetSystemTick() - t; }
static void g_desenha_guardado(void* u, rsx_topology top, const rsx_be_keep* k, u32 nv, u32 passo, u32 ii, u32 ni)
{
    const u64 t = armGetSystemTick(); s_ped++; s_gusos++; junta_solta(); s_g[k->block].uso = s_q;
    desenha_ja(u, top, k->cpu, nv, passo, ni ? (const u32*)((u8*)k->cpu + ii) : NULL, ni, k->gpu, k->gpu + ii); s_tdes += armGetSystemTick() - t;
}

/* ---- apresentacao ---- */
static DkImage s_tela[NQ]; static DkMemBlock s_mtela;
static void diz_fim(void)
{
    if (!s_diz) return;
    Obj* o = pega(s_dizz, PROF);
    if (o) {
        const u32 w = o->w, h = o->h; float* p = malloc(w * h * 4);
        if (p && !g_le_prof(NULL, s_dizz, 0, 0, w, h, p, w * 4)) {
            float a = 2, b = -1; double m = 0; for (u32 i = 0; i < w * h; i++) { if (p[i] < a) a = p[i]; if (p[i] > b) b = p[i]; m += p[i]; }
            fprintf(s_diz, "SOMBRA %u %ux%u min %g max %g media %g\n", s_dizz, w, h, a, b, m / (w * h));
            char n[40]; snprintf(n, sizeof n, "sombra_%03u.u16", s_dizn); FILE* f = fopen(n, "wb"); if (f) { for (u32 y = 0; y < h; y += 4) for (u32 x = 0; x < w; x += 4) { const u16 k = p[y * w + x] * 65535.0f; fwrite(&k, 2, 1, f); } fclose(f); }
        }
        free(p);
    }
    fclose(s_diz); s_diz = NULL;
}
static void foto(const DkImage* im)
{
    static int cada = -1, n; if (cada < 0) { const char* e = getenv("NX_FOTO"); cada = e ? atoi(e) : 0; }
    static u64 ult; const u64 ag = armTicksToNs(armGetSystemTick()) / 1000000; static int pede = -1; if (pede < 0) pede = getenv("NX_PEDE") != NULL;
    s_foto_pad = 0; if (nx_foto_pede) { nx_foto_pede = 0; s_foto_pad = 1; s_var = 0; } else if (pede && !(s_quadros & 7) && !access("foto.ped", 0)) { remove("foto.ped"); s_var = getenv("NX_DIZ") ? 0 : s_var; } else {      /* [dk40] uma rajada so': 4 s depois de aparecer o chao, 8 fotos (versoes 0 a 7), uma por segundo; depois nada mais e' gravado */
        static u64 viu; if (!cada || !s_nvr || !s_piso) return;
        if (!viu) { viu = ag; return; }
        if (ag - viu < 4000 || ag - ult < 1000) return;
        if (!s_provaj) { s_provaj = 1; return; }
    }
    s_provaj = 0; ult = ag; char nome[40]; do snprintf(nome, sizeof nome, "tela_%03d.rgba", n++); while (!access(nome, 0));
    u8* b = malloc(W * H * 4); if (!b) return; le(im, 4, 0, 0, W, H, b, W * 4);
    for (int y = 0; y < H / 2; y++) for (int x = 0; x < W; x++) { u32* p = (u32*)b + y * W + x, * q = (u32*)b + (H - 1 - y) * W + x, v = *p; *p = *q; *q = v; }
    FILE* f = fopen(nome, "wb"); if (f) { setvbuf(f, NULL, _IONBF, 0); fwrite(b, 1, W * H * 4, f); fclose(f); LOG("tela gravada: %s (quadro %u)\n", nome, s_quadros); } free(b); LOG("versao do piso nesta foto: %u, piso na tela %u\n", s_var, s_piso); ult = armTicksToNs(armGetSystemTick()) / 1000000; const int diz = s_var == 0; if (++s_var > 7) { s_var = 0; cada = 0; } s_dizn = n - 1; s_dizt = s_dizz = 0; snprintf(nome, sizeof nome, "quadro_%03u.txt", s_dizn); s_diz = diz ? fopen(nome, "w") : NULL;    /* de baixo para cima, como no OpenGL */
}
static void g_mostra(void* u, u32 s)
{
    junta_solta(); diz_fim(); Obj* o = pega(s, COR); u64 t = armGetSystemTick(); const int k = dkQueueAcquireImage(s_fila, s_sc); s_tesp += armGetSystemTick() - t;
    if (o) prepara_leitura(o);
    DkImageView v; dkImageViewDefaults(&v, &s_tela[k]); const DkImageView* pv = &v; dkCmdBufBindRenderTargets(s_c, &pv, 1, NULL); A.alvo = 0; marca_gpu(1, 1, 0, 0);
    const DkScissor sc = { 0, 0, W, H }; dkCmdBufSetScissors(s_c, 0, &sc, 1); dkCmdBufClearColorFloat(s_c, 0, DkColorMask_RGBA, 0, 0, 0, 1);
    if (o) { const float f[4] = { 1.0f / W, 1.0f / H, 0, 0 }; passe_ja(P_MOSTRA, s, s_linear, D0, f, 0, 0, W, H); }
    foto(&s_tela[k]);
    marca_gpu(0, 0, 0, 1); Ctx* x = X; dkCmdBufSignalFence(s_c, &x->cerca, true); x->usada = 1; dkQueueSubmitCommands(s_fila, dkCmdBufFinishList(s_c)); t = armGetSystemTick(); dkQueuePresentImage(s_fila, s_sc, k); s_tesp += armGetSystemTick() - t;
    { extern volatile int nx_video_para, nx_video_parado; if (nx_video_para) { dkQueueWaitIdle(s_fila); nx_video_parado = 1; for (;;) svcSleepThread(100000000); } }      /* [dk53] reabrindo: para aqui, sem trava na mao */
    if (s_ritmo) {
        static struct { u32 t, d; u16 esp; u8 novo, n; } R[512]; static u32 nr; static u64 ant, m0, e0; const u64 us = armTicksToNs(armGetSystemTick()) / 1000;
        R[nr].t = us; R[nr].d = ant ? us - ant : 0; R[nr].esp = armTicksToNs(s_tesp > e0 ? s_tesp - e0 : 0) / 1000 > 65535 ? 65535 : armTicksToNs(s_tesp > e0 ? s_tesp - e0 : 0) / 1000; R[nr].n = s_ngr; R[nr].novo = s_ngr && s_marca != m0; if (s_ngr) m0 = s_marca; s_marca = 0; s_ngr = 0; ant = us; e0 = s_tesp;
        if (++nr == 512) { FILE* f = fopen("ritmo.txt", "a"); if (f) { for (u32 i = 0; i < nr; i++) fprintf(f, "%u %u %u %u %u\n", R[i].t, R[i].d, R[i].novo, R[i].n, R[i].esp); fclose(f); } nr = 0; }
    }
    s_quadros++; s_q++; s_u[0].n = s_u[1].n = 0; s_u[0].g = s_u[1].g = 0; abre_quadro();
    static u64 t0; static u32 q0; const u64 ag = armTicksToNs(armGetSystemTick()) / 1000000;
    if (ag - t0 > 5000) {
        const double q = s_quadros - q0 ? s_quadros - q0 : 1;
        if (t0) LOG("%.1f quadros/s, %.0f desenhos por quadro (%.0f pedidos), %u shaders (%u faltam), %u pipelines\n[dk]    por quadro: %.2f MB enviados, %.1f barreiras, %.1f esperas completas; ms: desenhar %.2f, subir %.2f, esperar %.2f; imagens %u MB; fila com erro %d; %.0f desenhos guardados, esvaziou %u\n",
            q * 1000.0 / (ag - t0), s_draws / q, s_ped / q, s_nsh, s_faltam, s_np, s_env / q / 1048576, s_barr / q, s_sincr / q, armTicksToNs(s_tdes) / 1e6 / q, armTicksToNs(s_tsobe) / 1e6 / q, armTicksToNs(s_tesp) / 1e6 / q, (u32)(s_usoimg >> 20), dkQueueIsInErrorState(s_fila), s_gusos / q, s_gvazio);
        if (t0 && s_gq) LOG("placa de video: %.1f ms por quadro, o mais pesado %.1f ms; esperou a placa %.1f ms e a tela %.1f ms por quadro | etapas do mais pesado:%s\n", s_gsoma / 1e6 / s_gq, s_gmax / 1e6, armTicksToNs(s_tcerca) / 1e6 / q, armTicksToNs(s_tesp - s_tcerca) / 1e6 / q, s_gdiz);
        s_gsoma = s_gmax = s_tcerca = 0; s_gq = 0;
        s_gusos = 0; t0 = ag; q0 = s_quadros; s_draws = s_ped = s_barr = s_sincr = 0; s_env = s_tdes = s_tsobe = s_tesp = 0;
    }
}
static int g_ini(void* u, u32 w, u32 h) { return 0; }
static void g_fim(void* u) { if (s_fila) dkQueueWaitIdle(s_fila); }
static const rsx_draw_backend s_be = {
    .init = g_ini, .shutdown = g_fim, .submit_and_wait = g_espera, .texture_create = g_tex, .texture_upload = g_sobe, .color_copy = g_copia, .texture_release = solta,
    .color_target_create = g_cor, .color_target_release = solta, .color_target_write = g_escreve, .surface_view = g_vista, .depth_target_create = g_prof, .depth_target_release = solta,
    .depth_snapshot = g_copia_prof, .depth_as_color = g_prof_cor, .depth_snapshot_into = g_copia_prof_em, .color_snapshot = g_copia_cor, .pipeline_create = g_pipe, .pipeline_release = g_solta_pipe,
    .bind_targets = g_alvos, .bind_pipeline = g_usa, .bind_vs_constants = g_cvs, .bind_vs_constants_faixa = g_cvs_faixa, .bind_ps_constants = g_cps, .bind_textures = g_texs, .bind_vertex_textures = g_vtexs,
    .set_viewport = g_vp, .set_scissor = g_sc, .set_stencil_ref = g_sref, .set_depth_bounds = g_lim, .set_blend_color = g_mist, .set_depth_bias = g_vies, .draw = g_desenha,
    .clear_color = g_limpa, .clear_color_rect = g_limpa_r, .clear_depth_stencil = g_limpa_z, .clear_depth_stencil_rect = g_limpa_zr, .present = g_mostra, .readback = g_le, .depth_readback = g_le_prof,
    .texture_create_3d = g_tex3, .texture_upload_3d = g_sobe3, .reserve_vertices = g_reserva, .port_image = g_cena, .keep_reserve = g_guarda, .keep_valid = g_guarda_vale, .keep_draw = g_desenha_guardado, .texture_upload_ordered = 1,
};
int nx_dk_inicia(u32 w, u32 h)
{
    nx_glsl_local = 1; { const char* e = getenv("NX_RITMO"); s_ritmo = e && *e == '1'; if (s_ritmo) remove("ritmo.txt"); } DkDeviceMaker dm; dkDeviceMakerDefaults(&dm); dm.cbDebug = erro; s_dev = dkDeviceCreate(&dm); if (!s_dev) { LOG("dispositivo recusado\n"); return -1; }
    DkImageLayoutMaker lm; dkImageLayoutMakerDefaults(&lm, s_dev); lm.flags = DkImageFlags_UsageRender | DkImageFlags_UsagePresent | DkImageFlags_HwCompression; lm.format = DkImageFormat_RGBA8_Unorm; lm.dimensions[0] = W; lm.dimensions[1] = H;
    DkImageLayout la; dkImageLayoutInitialize(&la, &lm); const u32 al = dkImageLayoutGetAlignment(&la), tam = (dkImageLayoutGetSize(&la) + al - 1) & ~(al - 1); s_mtela = bloco_mem(NQ * tam, DkMemBlockFlags_GpuCached | DkMemBlockFlags_Image);
    const DkImage* im[NQ]; for (int i = 0; i < NQ; i++) { dkImageInitialize(&s_tela[i], &la, s_mtela, i * tam); im[i] = &s_tela[i]; }
    DkSwapchainMaker sm; dkSwapchainMakerDefaults(&sm, s_dev, nwindowGetDefault(), im, NQ); s_sc = dkSwapchainCreate(&sm); { const char* e = getenv("NX_VSYNC"); dkSwapchainSetSwapInterval(s_sc, e ? atoi(e) : 2); }
    DkQueueMaker qm; dkQueueMakerDefaults(&qm, s_dev); qm.flags = DkQueueFlags_Graphics; s_fila = dkQueueCreate(&qm);
    s_cod = bloco_mem(CODT, DkMemBlockFlags_CpuUncached | DkMemBlockFlags_GpuCached | DkMemBlockFlags_Code);
    le_todos(); le_versoes();
    s_mdesc = bloco_mem(NOBJ * 32 + NAMO * 32, DkMemBlockFlags_CpuUncached | DkMemBlockFlags_GpuCached); if (!s_sc || !s_fila || !s_cod || !s_mdesc) { LOG("nao iniciou\n"); return -1; }
    s_di = dkMemBlockGetCpuAddr(s_mdesc); s_ds = (DkSamplerDescriptor*)(s_di + NOBJ);
    static const char* N[] = { "cor", "prof", "d16", "d24", "mostra" }; char d[64]; int ok = carrega(&s_pv, "shaders_dk/passe.dksh"); for (int i = 0; i < P_N; i++) { snprintf(d, sizeof d, "shaders_dk/%s.dksh", N[i]); ok &= carrega(&s_pf[i], d); }
    if (!ok) { LOG("faltam os passes em shaders_dk/\n"); return -1; }
    s_tem_cena = carrega(&s_pcena, "shaders_dk/cena.dksh"); if (!s_tem_cena) LOG("sem shaders_dk/cena.dksh: a tela de cenario sai sem as imagens\n");
    DkSampler s; dkSamplerDefaults(&s); for (int i = 0; i < 3; i++) s.wrapMode[i] = DkWrapMode_ClampToEdge; s_perto = amostrador(&s, 1); s.minFilter = s.magFilter = DkFilter_Linear; s_linear = amostrador(&s, 2);
    s_jv = malloc(JV); s_ji = malloc(JI * 4); if (!s_jv || !s_ji) return -1;
    for (int i = 0; i < NQ; i++) { DkCmdBufMaker cm; dkCmdBufMakerDefaults(&cm, s_dev); cm.userData = &s_x[i]; cm.cbAddMem = mais_cmd; s_x[i].c = dkCmdBufCreate(&cm); }
    abre_quadro(); LOG("deko3d pronto\n");
    rsx_draw_engine_set_backend(&s_be); rsx_draw_engine_set_default(1);
    if (!rsx_draw_engine_enabled() || rsx_draw_engine_init(w, h)) { LOG("motor de desenho nao iniciou\n"); return -1; }
    return 0;
}
