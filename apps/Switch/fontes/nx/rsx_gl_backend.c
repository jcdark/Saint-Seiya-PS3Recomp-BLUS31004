/* Video do port no Switch: rsx_draw_backend em OpenGL 4.3 (Mesa/nouveau), sobre a janela do sistema.
 * Tudo roda na linha do relogio de quadros; os alvos guardam a linha 0 no topo, como no D3D12. */
#define u128 nx_u128      /* libnx e runtime definem os dois tipos */
#define s128 nx_s128
#include <switch.h>
#undef u128
#undef s128
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <glad/glad.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include "rsx_draw_engine.h"
#include "hlsl_glsl.h"

#define LOG(...) fprintf(stderr, "[gl] " __VA_ARGS__)
#ifndef GL_CLIP_ORIGIN
#define GL_UPPER_LEFT 0x8CA2
#define GL_ZERO_TO_ONE 0x935F
#endif
#ifndef GL_DEPTH_BOUNDS_TEST_EXT
#define GL_DEPTH_BOUNDS_TEST_EXT 0x8890
#endif
#ifndef GL_COMPRESSED_RGBA_S3TC_DXT1_EXT
#define GL_COMPRESSED_RGBA_S3TC_DXT1_EXT 0x83F1
#define GL_COMPRESSED_RGBA_S3TC_DXT3_EXT 0x83F2
#define GL_COMPRESSED_RGBA_S3TC_DXT5_EXT 0x83F3
#endif
static void (*p_clip)(GLenum, GLenum); static void (*p_bounds)(double, double);

static EGLDisplay s_d; static EGLSurface s_s; static EGLContext s_x; static Handle s_dono;
static u32 s_w, s_h;                                    /* janela */

typedef struct { u8 tipo; GLenum alvo, fi, f, t; u32 bpp, w, h, mips, dep; GLuint id; u32 mae, remap, rfmt; } Obj;
enum { NADA, TEX, COR, PROF, VISTA };
#define NOBJ 16384
static Obj s_o[NOBJ]; static u32 s_prox = 1;
static Obj* pega(u32 h, int tipo) { return h && h < NOBJ && s_o[h].tipo == tipo ? &s_o[h] : NULL; }
static u32 novo(void)
{
    for (u32 k = 0; k < NOBJ; k++) { u32 i = s_prox++; if (s_prox >= NOBJ) s_prox = 1; if (i && !s_o[i].tipo) { memset(&s_o[i], 0, sizeof s_o[i]); return i; } }
    LOG("sem espaco para objetos\n"); return 0;
}
typedef struct { int uso; GLuint prog; rsx_be_render_state rs; u32 nslots, passo, nrt; } Pipe;
#define NPIPE 8192
static Pipe s_p[NPIPE]; static u32 s_np;
typedef struct { u64 h; GLuint prog; } Prog;
static Prog s_prog[NPIPE]; static u32 s_nprog;
#define NFBO 192
static struct { u32 rt[4], z; GLuint id; } s_fbo[NFBO]; static u32 s_nfbo;
static struct { u64 k; GLuint id; } s_amo[128]; static u32 s_namo;

static struct {
    u32 rt[4], nrt, z, pipe; u32 tex[RSX_BE_MAX_TEXTURES], mtex; GLuint amo[RSX_BE_MAX_TEXTURES];
    u32 vtex[RSX_BE_MAX_VERTEX_TEXTURES], mvtex; GLuint vamo[RSX_BE_MAX_VERTEX_TEXTURES];
    float vp[4]; u32 sc[4]; u32 sref; float db[2], bias[2], cor[4];
} E;
static struct { GLuint pipe_ok; u32 pipe; GLuint fbo; GLuint tex[32], amo[32]; u32 nslots; int vale; } A;     /* ja aplicado */
static u32 s_draws, s_quadros, s_novos, s_zd, s_zv;

static void junta_solta(void);
static u32 s_ped;       /* desenhos pedidos pelo jogo */
/* ---- aneis de envio ---- */
/* Memoria mapeada o tempo todo; dividida em 4 partes, cada uma com uma cerca que diz se a GPU ja' terminou de ler. */
typedef struct { GLuint id; GLenum alvo; u32 cap, pos, parte; u8* p; u32 uq[4]; /* ultimo quadro que usou cada parte */ } Anel;
static Anel s_av = { 0, GL_ARRAY_BUFFER, 64u << 20 }, s_ai = { 0, GL_COPY_WRITE_BUFFER, 16u << 20 }, s_au = { 0, GL_UNIFORM_BUFFER, 64u << 20 };
static void (*p_storage)(GLenum, GLsizeiptr, const void*, GLbitfield); static u64 s_env[3]; static u32 s_esp;
static int anel_cria(Anel* a)
{
    const GLbitfield f = GL_MAP_WRITE_BIT | 0x40 /* PERSISTENT */ | 0x80 /* COHERENT */; const GLbitfield g = f | 0x100 /* DYNAMIC_STORAGE */;
    glGenBuffers(1, &a->id); glBindBuffer(a->alvo, a->id); p_storage(a->alvo, a->cap, NULL, g); a->p = glMapBufferRange(a->alvo, 0, a->cap, f); return a->p != NULL;
}
#define NCERCA 8
static GLsync s_cerca[NCERCA]; static u32 s_qa = 1;     /* quadro atual, contado a partir de 1 */
static void espera_quadro(u32 q)
{
    GLsync* c = &s_cerca[q % NCERCA]; if (!q || q + NCERCA <= s_qa || !*c) return;
    if (glClientWaitSync(*c, 0, 0) == GL_TIMEOUT_EXPIRED) { s_esp++; glClientWaitSync(*c, GL_SYNC_FLUSH_COMMANDS_BIT, 2000000000ull); }
    glDeleteSync(*c); *c = 0;
}
static void fecha_quadro(void)      /* chamar com todos os desenhos do quadro ja' feitos */
{
    s_cerca[s_qa % NCERCA] = glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0); s_qa++;
    GLsync* c = &s_cerca[s_qa % NCERCA]; if (*c) { glClientWaitSync(*c, GL_SYNC_FLUSH_COMMANDS_BIT, 2000000000ull); glDeleteSync(*c); *c = 0; }
}
static u8* reserva(Anel* a, u32 n, u32 al, u32* onde)
{
    const u32 q = a->cap / 4; u32 pos = (a->pos + al - 1) & ~(al - 1);
    if (n > a->cap) { *onde = 0; return NULL; }
    if (pos + n > a->cap) pos = 0;
    const u32 ini = pos / q, fim = n ? (pos + n - 1) / q : ini;
    if (a->parte != ini || a->uq[ini] != s_qa || fim != ini)
        for (u32 k = ini; k <= fim && k < 4; k++) {
            if (k == a->parte) { a->uq[k] = s_qa; continue; }                                /* continua na parte em que ja' estava */
            if (a->uq[k] == s_qa) { static u32 av; if (av++ < 5) LOG("anel pequeno: o quadro deu a volta (%u MB)\n", a->cap >> 20); glFinish(); }
            else espera_quadro(a->uq[k]);
            a->uq[k] = s_qa; a->parte = k;
        }
    a->pos = pos + n; *onde = pos; return a->p + pos;
}
static u32 envia(Anel* a, const void* d, u32 n, u32 al) { static int min = -1; if (min < 0) { const char* e = getenv("NX_ALINHA"); min = e ? atoi(e) : 0; LOG("alinhamento do envio: %d\n", min); } if (al < (u32)min) al = min; u32 r; u8* p = reserva(a, n, al, &r); static int modo = -1; if (modo < 0) { const char* e = getenv("NX_ENVIO"); modo = e ? atoi(e) : 0; LOG("modo de envio: %d\n", modo); }
    if (p && modo) { glBindBuffer(a->alvo, a->id); glBufferSubData(a->alvo, r, n, d); } else if (p) memcpy(p, d, n); s_env[a == &s_av ? 0 : a == &s_ai ? 1 : 2] += n; return r; }

/* ---- formatos ---- */
static int formato(rsx_be_format f, Obj* o)
{
    switch (f) {
#define F(n, I, FF, T, B) case RSX_BE_FMT_##n: o->fi = I; o->f = FF; o->t = T; o->bpp = B; return 1;
    F(R8, GL_R8, GL_RED, GL_UNSIGNED_BYTE, 1) F(R8G8, GL_RG8, GL_RG, GL_UNSIGNED_BYTE, 2) F(R8G8B8A8, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE, 4)
    F(R16, GL_R16, GL_RED, GL_UNSIGNED_SHORT, 2) F(R16G16, GL_RG16, GL_RG, GL_UNSIGNED_SHORT, 4) F(R16G16F, GL_RG16F, GL_RG, GL_HALF_FLOAT, 4)
    F(R16G16B16A16F, GL_RGBA16F, GL_RGBA, GL_HALF_FLOAT, 8) F(R32F, GL_R32F, GL_RED, GL_FLOAT, 4) F(R32G32B32A32F, GL_RGBA32F, GL_RGBA, GL_FLOAT, 16)
    F(BC1, GL_COMPRESSED_RGBA_S3TC_DXT1_EXT, 0, 0, 8) F(BC2, GL_COMPRESSED_RGBA_S3TC_DXT3_EXT, 0, 0, 16) F(BC3, GL_COMPRESSED_RGBA_S3TC_DXT5_EXT, 0, 0, 16)
#undef F
    default: return 0;
    }
}
static GLint sel(u8 s) { return s == 0 ? GL_RED : s == 1 ? GL_GREEN : s == 2 ? GL_BLUE : s == 3 ? GL_ALPHA : s == RSX_REMAP_ONE ? GL_ONE : GL_ZERO; }
static void troca_canais(GLenum alvo, u32 remap, u32 rfmt)
{
    u8 s[4]; rsx_texture_component_remap(remap, rfmt & 0x9Fu, s);
    const GLint v[4] = { sel(s[1]), sel(s[2]), sel(s[3]), sel(s[0]) };
    glTexParameteriv(alvo, GL_TEXTURE_SWIZZLE_RGBA, v);
}
static void unidade31(GLenum alvo, GLuint id) { glActiveTexture(GL_TEXTURE31); glBindTexture(alvo, id); }

/* ---- texturas ---- */
static u32 cria(rsx_be_format f, u32 w, u32 h, u32 dep, u32 mips, GLenum alvo, u32 remap, u32 rfmt)
{
    Obj q; memset(&q, 0, sizeof q);
    if (!formato(f, &q) || !w || !h) { LOG("formato de textura %d recusado\n", (int)f); return 0; }
    u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; *o = q; o->tipo = TEX; o->alvo = alvo; o->w = w; o->h = h; o->mips = mips ? mips : 1; o->dep = dep;
    glGenTextures(1, &o->id); unidade31(alvo, o->id);
    if (alvo == GL_TEXTURE_3D) glTexStorage3D(alvo, o->mips, o->fi, w, h, dep); else glTexStorage2D(alvo, o->mips, o->fi, w, h);
    troca_canais(alvo, remap, rfmt);
    return k;
}
static u32 g_tex(void* u, rsx_be_format f, u32 w, u32 h, u32 mips, u32 faces, u32 remap, u32 rfmt) { return cria(f, w, h, 1, mips, faces == 6 ? GL_TEXTURE_CUBE_MAP : GL_TEXTURE_2D, remap, rfmt); }
static u32 g_tex3(void* u, rsx_be_format f, u32 w, u32 h, u32 d, u32 mips, u32 remap, u32 rfmt) { return cria(f, w, h, d, mips, GL_TEXTURE_3D, remap, rfmt); }
static void sobe(Obj* o, GLenum face, int z, u32 mip, u32 w, u32 h, const void* src, u32 passo)
{ junta_solta();
    unidade31(o->alvo, o->id); glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    if (!o->f) {
        const u32 lin = (w + 3) / 4 * o->bpp, nl = (h + 3) / 4; u8* t = NULL;
        if (passo != lin) { t = malloc(lin * nl); for (u32 y = 0; y < nl; y++) memcpy(t + y * lin, (const u8*)src + y * passo, lin); src = t; }
        if (z >= 0) glCompressedTexSubImage3D(o->alvo, mip, 0, 0, z, w, h, 1, o->fi, lin * nl, src);
        else glCompressedTexSubImage2D(face, mip, 0, 0, w, h, o->fi, lin * nl, src);
        free(t);
    } else {
        glPixelStorei(GL_UNPACK_ROW_LENGTH, passo / o->bpp);
        if (z >= 0) glTexSubImage3D(o->alvo, mip, 0, 0, z, w, h, 1, o->f, o->t, src);
        else glTexSubImage2D(face, mip, 0, 0, w, h, o->f, o->t, src);
        glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
    }
}
static void g_sobe(void* u, u32 h, u32 face, u32 mip, u32 w, u32 hh, const void* src, u32 passo, u32 linhas)
{ Obj* o = pega(h, TEX); if (o && src) sobe(o, o->alvo == GL_TEXTURE_CUBE_MAP ? GL_TEXTURE_CUBE_MAP_POSITIVE_X + face : o->alvo, -1, mip, w, hh, src, passo); }
static void g_sobe3(void* u, u32 h, u32 z, u32 mip, u32 w, u32 hh, const void* src, u32 passo) { Obj* o = pega(h, TEX); if (o && src) sobe(o, 0, (int)z, mip, w, hh, src, passo); }

static void solta(void* u, u32 h)
{ junta_solta();
    if (!h || h >= NOBJ || !s_o[h].tipo) return;
    Obj* o = &s_o[h];
    if (o->tipo == COR) for (u32 i = 1; i < NOBJ; i++) if (s_o[i].tipo == VISTA && s_o[i].mae == h) solta(u, i);
    if (o->tipo == COR || o->tipo == PROF) for (u32 i = 0; i < s_nfbo;) {
        int tem = s_fbo[i].z == h; for (int k = 0; k < 4; k++) tem |= s_fbo[i].rt[k] == h;
        if (tem) { glDeleteFramebuffers(1, &s_fbo[i].id); s_fbo[i] = s_fbo[--s_nfbo]; A.fbo = ~0u; } else i++;
    }
    for (int i = 0; i < 32; i++) if (A.tex[i] == o->id) A.tex[i] = 0;
    glDeleteTextures(1, &o->id); o->tipo = NADA;
}

/* ---- alvos ---- */
static GLuint quadro(const u32* rt, u32 n, u32 z)
{
    u32 k[4] = {0}; for (u32 i = 0; i < n && i < 4; i++) k[i] = rt[i];
    for (u32 i = 0; i < s_nfbo; i++) if (!memcmp(s_fbo[i].rt, k, sizeof k) && s_fbo[i].z == z) return s_fbo[i].id;
    if (s_nfbo == NFBO) { for (u32 i = 0; i < NFBO; i++) glDeleteFramebuffers(1, &s_fbo[i].id); s_nfbo = 0; A.fbo = ~0u; }
    GLuint id; glGenFramebuffers(1, &id); glBindFramebuffer(GL_FRAMEBUFFER, id); A.fbo = ~0u;
    GLenum b[4]; u32 nb = 0;
    for (u32 i = 0; i < 4; i++) { Obj* o = pega(k[i], COR); b[i] = o ? GL_COLOR_ATTACHMENT0 + i : GL_NONE; if (o) { glFramebufferTexture2D(GL_FRAMEBUFFER, b[i], GL_TEXTURE_2D, o->id, 0); nb = i + 1; } }
    Obj* p = pega(z, PROF); if (p) glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_STENCIL_ATTACHMENT, GL_TEXTURE_2D, p->id, 0);
    if (nb) glDrawBuffers(nb, b); else { glDrawBuffer(GL_NONE); glReadBuffer(GL_NONE); }
    GLenum e = glCheckFramebufferStatus(GL_FRAMEBUFFER); if (e != GL_FRAMEBUFFER_COMPLETE) LOG("alvo incompleto: %x\n", e);
    memcpy(s_fbo[s_nfbo].rt, k, sizeof k); s_fbo[s_nfbo].z = z; s_fbo[s_nfbo++].id = id;
    return id;
}
static void usa_quadro(GLuint id) { if (A.fbo != id) { glBindFramebuffer(GL_FRAMEBUFFER, id); A.fbo = id; } }
static u32 g_cor(void* u, rsx_be_format f, u32 w, u32 h, const void* semente, u32 passo)
{ junta_solta();
    Obj q; memset(&q, 0, sizeof q);
    if (!formato(f, &q) || !q.f || !w || !h) return 0;
    u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; *o = q; o->tipo = COR; o->alvo = GL_TEXTURE_2D; o->w = w; o->h = h; o->mips = 1;
    glGenTextures(1, &o->id); unidade31(GL_TEXTURE_2D, o->id); glTexStorage2D(GL_TEXTURE_2D, 1, o->fi, w, h);
    if (semente && passo) sobe(o, GL_TEXTURE_2D, -1, 0, w, h, semente, passo);
    else { usa_quadro(quadro(&k, 1, 0)); glDisable(GL_SCISSOR_TEST); glColorMask(1, 1, 1, 1); const float zero[4] = {0}; glClearBufferfv(GL_COLOR, 0, zero); A.pipe = 0; }
    return k;
}
static u32 g_prof(void* u, u32 w, u32 h)
{ junta_solta();
    u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; o->tipo = PROF; o->alvo = GL_TEXTURE_2D; o->fi = GL_DEPTH24_STENCIL8; o->w = w; o->h = h; o->bpp = 4; o->mips = 1;
    glGenTextures(1, &o->id); unidade31(GL_TEXTURE_2D, o->id); glTexStorage2D(GL_TEXTURE_2D, 1, o->fi, w, h);
    usa_quadro(quadro(NULL, 0, k)); glDisable(GL_SCISSOR_TEST); glDepthMask(1); glStencilMask(0xFF); glClearBufferfi(GL_DEPTH_STENCIL, 0, 1.0f, 0); A.pipe = 0;
    return k;
}
static u32 g_vista(void* u, u32 s, u32 remap, u32 rfmt)
{
    Obj* t = pega(s, COR); if (!t) return 0;
    for (u32 i = 1; i < NOBJ; i++) if (s_o[i].tipo == VISTA && s_o[i].mae == s && s_o[i].remap == remap && s_o[i].rfmt == rfmt) return i;
    u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; *o = *t; o->tipo = VISTA; o->mae = s; o->remap = remap; o->rfmt = rfmt;
    glGenTextures(1, &o->id); glTextureView(o->id, GL_TEXTURE_2D, t->id, t->fi, 0, 1, 0, 1); unidade31(GL_TEXTURE_2D, o->id); troca_canais(GL_TEXTURE_2D, remap, rfmt);
    return k;
}
static u32 g_copia_prof_em(void* u, u32 z, u32 dst)
{ junta_solta();
    Obj* p = pega(z, PROF); Obj* d = pega(dst, TEX); if (!p || !d) return 0;
    glCopyImageSubData(p->id, GL_TEXTURE_2D, 0, 0, 0, 0, d->id, GL_TEXTURE_2D, 0, 0, 0, 0, d->w < p->w ? d->w : p->w, d->h < p->h ? d->h : p->h, 1);
    return dst;
}
static u32 g_copia_prof(void* u, u32 z, u32 w, u32 h)
{ junta_solta();
    Obj* p = pega(z, PROF); if (!p) return 0;
    if (w > p->w) w = p->w;
    if (h > p->h) h = p->h;
    u32 k = novo(); if (!k || !w || !h) return 0;
    Obj* o = &s_o[k]; o->tipo = TEX; o->alvo = GL_TEXTURE_2D; o->fi = GL_DEPTH24_STENCIL8; o->w = w; o->h = h; o->mips = 1;
    glGenTextures(1, &o->id); unidade31(GL_TEXTURE_2D, o->id); glTexStorage2D(GL_TEXTURE_2D, 1, o->fi, w, h);
    return g_copia_prof_em(u, z, k);
}
static u32 g_copia_cor(void* u, u32 s)
{ junta_solta();
    Obj* t = pega(s, COR); if (!t) return 0;
    u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; *o = *t;
    glGenTextures(1, &o->id); unidade31(GL_TEXTURE_2D, o->id); glTexStorage2D(GL_TEXTURE_2D, 1, o->fi, o->w, o->h);
    glCopyImageSubData(t->id, GL_TEXTURE_2D, 0, 0, 0, 0, o->id, GL_TEXTURE_2D, 0, 0, 0, 0, o->w, o->h, 1);
    return k;
}
static int g_copia(void* u, u32 a, u32 sx, u32 sy, u32 b, u32 dx, u32 dy, u32 w, u32 h)
{ junta_solta();
    Obj* s = pega(a, COR); Obj* d = pega(b, COR); if (!s || !d || s->fi != d->fi) return 0;
    glCopyImageSubData(s->id, GL_TEXTURE_2D, 0, sx, sy, 0, d->id, GL_TEXTURE_2D, 0, dx, dy, 0, w, h, 1); return 1;
}
/* Tempo gasto por tipo de trabalho, mostrado a cada 5 s. */
enum { M_LE, M_SOBE, M_DES, M_SHADER, M_TROCA, M_N }; static u64 s_t[M_N]; static u32 s_c[M_N];
#define MEDE(k, x) do { const u64 t_ = armGetSystemTick(); x; s_t[k] += armGetSystemTick() - t_; s_c[k]++; } while (0)
static void g_escreve(void* u, u32 s, u32 x, u32 y, u32 w, u32 h, const void* l, u32 passo)
{ junta_solta();
    Obj* o = pega(s, COR); if (!o || o->fi != GL_RGBA8 || !l || x + w > o->w || y + h > o->h) return;
    unidade31(GL_TEXTURE_2D, o->id); glPixelStorei(GL_UNPACK_ALIGNMENT, 1); glPixelStorei(GL_UNPACK_ROW_LENGTH, passo / 4);
    glTexSubImage2D(GL_TEXTURE_2D, 0, x, y, w, h, o->f, o->t, l); glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
}
static void g_le(void* u, u32 s, u32 x, u32 y, u32 w, u32 h, void* out, u32 passo)
{ junta_solta();
    Obj* o = pega(s, COR); if (!o || !out || x + w > o->w || y + h > o->h) return;
    usa_quadro(quadro(&s, 1, 0)); glReadBuffer(GL_COLOR_ATTACHMENT0); glPixelStorei(GL_PACK_ALIGNMENT, 1); glPixelStorei(GL_PACK_ROW_LENGTH, passo / o->bpp);
    MEDE(M_LE, glReadPixels(x, y, w, h, o->f, o->t, out)); glPixelStorei(GL_PACK_ROW_LENGTH, 0);
}
static int g_le_prof(void* u, u32 z, u32 x, u32 y, u32 w, u32 h, float* out, u32 passo)
{ junta_solta();
    Obj* o = pega(z, PROF); if (!o || !out || x + w > o->w || y + h > o->h) return -1;
    usa_quadro(quadro(NULL, 0, z)); glPixelStorei(GL_PACK_ALIGNMENT, 1); glPixelStorei(GL_PACK_ROW_LENGTH, passo / 4);
    MEDE(M_LE, glReadPixels(x, y, w, h, GL_DEPTH_COMPONENT, GL_FLOAT, out)); glPixelStorei(GL_PACK_ROW_LENGTH, 0); return 0;
}
static void recorte(u32 x, u32 y, u32 w, u32 h) { if (w) { glEnable(GL_SCISSOR_TEST); glScissor(x, y, w, h); } else glDisable(GL_SCISSOR_TEST); }
static void limpa_cor(u32 s, const float c[4], u32 x, u32 y, u32 w, u32 h)
{ junta_solta(); if (!pega(s, COR)) return; usa_quadro(quadro(&s, 1, 0)); recorte(x, y, w, h); glColorMask(1, 1, 1, 1); glClearBufferfv(GL_COLOR, 0, c); A.pipe = 0; }
static void limpa_prof(u32 z, u32 f, float d, u8 st, u32 x, u32 y, u32 w, u32 h)
{ junta_solta();
    if (!pega(z, PROF)) return;
    usa_quadro(quadro(NULL, 0, z)); recorte(x, y, w, h); glDepthMask(1); glStencilMask(0xFF); const GLint si = st;
    if (f == 3u) glClearBufferfi(GL_DEPTH_STENCIL, 0, d, st); else if (f & RSX_BE_CLEAR_DEPTH) glClearBufferfv(GL_DEPTH, 0, &d); else if (f & RSX_BE_CLEAR_STENCIL) glClearBufferiv(GL_STENCIL, 0, &si);
    A.pipe = 0;
}
static void g_limpa(void* u, u32 s, const float c[4]) { limpa_cor(s, c, 0, 0, 0, 0); }
static void g_limpa_r(void* u, u32 s, const float c[4], u32 x, u32 y, u32 w, u32 h) { limpa_cor(s, c, x, y, w, h); }
static void g_limpa_z(void* u, u32 z, u32 f, float d, u8 st) { limpa_prof(z, f, d, st, 0, 0, 0, 0); }
static void g_limpa_zr(void* u, u32 z, u32 f, float d, u8 st, u32 x, u32 y, u32 w, u32 h) { limpa_prof(z, f, d, st, x, y, w, h); }

/* ---- shaders ---- */
/* Profundidade lida como cor: os mesmos bytes que o jogo veria na memoria, feitos por um passe na GPU. */
static GLuint s_vao, s_vao0;
static u32 g_prof_cor(void* u, u32 z, u32 w, u32 h, u32 rfmt)
{ junta_solta();
    const u32 f = rfmt & 0x9F; const int d16 = f == 0x92; static GLuint prog[2], amo;
    Obj* p = pega(z, PROF); if (!p || (f != 0x85 && !d16) || !w || !h || w > p->w || h > p->h) return 0;
    if (!prog[d16]) {
        const char* vs = "#version 430 core\nvoid main() { gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.5, 1.0); }\n";
        const char* fs = d16 ? "#version 430 core\nlayout(binding=31) uniform sampler2D t; layout(location=0) out vec4 o;\nvoid main() { float d = texelFetch(t, ivec2(gl_FragCoord.xy), 0).r; o = vec4(roundEven(d * 65535.0) / 65535.0, 0.0, 0.0, 1.0); }\n"
            : "#version 430 core\nlayout(binding=31) uniform sampler2D t; layout(location=0) out vec4 o;\nvoid main() { uint k = uint(roundEven(texelFetch(t, ivec2(gl_FragCoord.xy), 0).r * 16777215.0)); o = vec4(float(k >> 8 & 255u), float(k & 255u), 0.0, float(k >> 16 & 255u)) / 255.0; }\n";
        GLuint a = glCreateShader(GL_VERTEX_SHADER), b = glCreateShader(GL_FRAGMENT_SHADER); glShaderSource(a, 1, &vs, 0); glShaderSource(b, 1, &fs, 0); glCompileShader(a); glCompileShader(b);
        GLuint q = glCreateProgram(); glAttachShader(q, a); glAttachShader(q, b); glLinkProgram(q); GLint ok = 0; glGetProgramiv(q, GL_LINK_STATUS, &ok); glDeleteShader(a); glDeleteShader(b);
        if (!ok) { LOG("passe de profundidade recusado\n"); return 0; }
        prog[d16] = q;
    }
    if (!amo) { glGenSamplers(1, &amo); glSamplerParameteri(amo, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glSamplerParameteri(amo, GL_TEXTURE_MAG_FILTER, GL_NEAREST); }
    u32 k = novo(); if (!k) return 0;
    Obj* o = &s_o[k]; formato(d16 ? RSX_BE_FMT_R16 : RSX_BE_FMT_R8G8B8A8, o); o->tipo = COR; o->alvo = GL_TEXTURE_2D; o->w = w; o->h = h; o->mips = 1;
    glGenTextures(1, &o->id); unidade31(GL_TEXTURE_2D, o->id); glTexStorage2D(GL_TEXTURE_2D, 1, o->fi, w, h);
    usa_quadro(quadro(&k, 1, 0)); unidade31(GL_TEXTURE_2D, p->id); glBindSampler(31, amo);
    glUseProgram(prog[d16]); glBindVertexArray(s_vao0);
    glDisable(GL_SCISSOR_TEST); glDisable(GL_DEPTH_TEST); glDisable(GL_STENCIL_TEST); glDisable(GL_CULL_FACE); glDisablei(GL_BLEND, 0); if (p_bounds) glDisable(GL_DEPTH_BOUNDS_TEST_EXT);
    glColorMask(1, 1, 1, 1); glViewport(0, 0, w, h); glDrawArrays(GL_TRIANGLES, 0, 3);
    glBindVertexArray(s_vao); glBindSampler(31, 0); A.pipe = 0; return k;
}
static void g_sobe_m(void* u, u32 h, u32 face, u32 mip, u32 w, u32 hh, const void* src, u32 passo, u32 l) { MEDE(M_SOBE, g_sobe(u, h, face, mip, w, hh, src, passo, l)); }
static void g_desenha(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni);
static void g_desenha_m(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni) { MEDE(M_DES, g_desenha(u, top, v, nv, passo, ind, ni)); }
static u64 fnv(const void* p, size_t n, u64 h) { const u8* b = p; while (n--) h = (h ^ *b++) * 1099511628211ull; return h; }
static GLuint compila(const char* hlsl, int ps, const s8* slot, u32 n, u64 id)
{
    char* t = nx_hlsl_glsl(hlsl, ps, (const signed char*)slot, n); const char* ct = t;
    GLuint s = glCreateShader(ps ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER); glShaderSource(s, 1, &ct, NULL); glCompileShader(s);
    GLint ok = 0; glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
    if (getenv("NX_SHADERS")) { static int k; char q[64]; snprintf(q, sizeof q, "sh_%016llx_%03d.%s", (unsigned long long)id, k++, ps ? "frag" : "vert"); FILE* f = fopen(q, "wb"); if (f) { fputs(t, f); fclose(f); } }
    static int falhas;
    if (!ok && falhas++ < 20) {
        char m[1500] = ""; glGetShaderInfoLog(s, sizeof m, NULL, m); LOG("shader %s %016llx recusado: %s\n", ps ? "de pixel" : "de vertice", (unsigned long long)id, m);
        char nome[64]; snprintf(nome, sizeof nome, "shader_ruim_%016llx_%s.txt", (unsigned long long)id, ps ? "ps" : "vs");
        FILE* f = fopen(nome, "wb"); if (f) { fputs(t, f); fputs("\n/* ---- HLSL ----\n", f); fputs(hlsl, f); fputs("\n*/\n", f); fclose(f); }
    }
    free(t); if (!ok) { glDeleteShader(s); return 0; }
    return s;
}
static u32 g_pipe(void* u, const char* vs, const char* ps, const rsx_be_render_state* rs, const rsx_vertex_layout_plan* l, u32 passo, rsx_be_format f, u32 nrt)
{
    if (s_np >= NPIPE) { LOG("pipelines demais\n"); return 0; }
    u64 h = fnv(vs, strlen(vs), 1469598103934665603ull); h = fnv(ps, strlen(ps), h); h = fnv(l->slot_by_attr, sizeof l->slot_by_attr, h);
    GLuint p = 0; u32 i;
    for (i = 0; i < s_nprog; i++) if (s_prog[i].h == h) { p = s_prog[i].prog; break; }
    if (i == s_nprog) {
        const u64 t0 = armGetSystemTick();
        GLuint a = compila(vs, 0, l->slot_by_attr, nrt, h), b = compila(ps, 1, l->slot_by_attr, nrt, h);
        if (a && b) {
            p = glCreateProgram(); glAttachShader(p, a); glAttachShader(p, b); glLinkProgram(p); GLint ok = 0; glGetProgramiv(p, GL_LINK_STATUS, &ok);
            if (!ok) { char m[800] = ""; glGetProgramInfoLog(p, sizeof m, NULL, m); LOG("programa %016llx nao ligou: %s\n", (unsigned long long)h, m); glDeleteProgram(p); p = 0; }
        }
        if (a) glDeleteShader(a);
        if (b) glDeleteShader(b);
        if (s_nprog < NPIPE) { s_prog[s_nprog].h = h; s_prog[s_nprog++].prog = p; }
        s_novos++; const u64 ms = armTicksToNs(armGetSystemTick() - t0) / 1000000; if (ms > 40) LOG("programa %u levou %llu ms\n", s_nprog, (unsigned long long)ms);
    }
    if (!p) return 0;
    Pipe* q = &s_p[s_np++]; q->uso = 1; q->prog = p; q->rs = *rs; q->nslots = l->count; q->passo = passo; q->nrt = nrt;
    return s_np;
}
static void g_solta_pipe(void* u, u32 p) { if (p && p <= s_np) s_p[p - 1].uso = 0; }

/* ---- estado ---- */
static GLenum fator(u32 f) { return f >= 0x8001 && f <= 0x8004 ? f : f <= 1 || (f >= 0x300 && f <= 0x308) ? f : GL_ONE; }
static GLenum conta(u32 e) { return e == 0x8007 || e == 0x8008 || e == 0x800A || e == 0x800B ? e : GL_FUNC_ADD; }
static GLenum teste(u32 f) { return f >= 0x200 && f <= 0x207 ? f : GL_ALWAYS; }
static GLenum opst(u32 o) { return o == 0 || o == 0x1E01 || o == 0x1E02 || o == 0x1E03 || o == 0x150A || o == 0x8507 || o == 0x8508 ? o : GL_KEEP; }
static void liga(GLenum c, int v) { if (v) glEnable(c); else glDisable(c); }
static void aplica(const Pipe* P)
{
    const rsx_be_render_state* r = &P->rs;
    glUseProgram(P->prog);
    glBlendFuncSeparate(fator(r->sf_rgb), fator(r->df_rgb), fator(r->sf_a), fator(r->df_a)); glBlendEquationSeparate(conta(r->eq_rgb), conta(r->eq_a));
    for (u32 i = 0; i < P->nrt; i++) {
        int R = !!(r->color_mask >> 16 & 255), G = !!(r->color_mask >> 8 & 255), B = !!(r->color_mask & 255), Al = !!(r->color_mask >> 24 & 255), b = r->blend_enable != 0;
        if (i) { const u32 n = r->color_mask_mrt >> (i * 4) & 15; Al = n & 1; R = n >> 1 & 1; G = n >> 2 & 1; B = n >> 3 & 1; b = r->blend_mrt >> i & 1; }
        glColorMaski(i, R, G, B, Al); if (b) glEnablei(GL_BLEND, i); else glDisablei(GL_BLEND, i);
    }
    liga(GL_DEPTH_TEST, r->depth_test != 0); glDepthMask(r->depth_test && r->depth_write); glDepthFunc(teste(r->depth_func));
    liga(GL_CULL_FACE, r->cull_enable != 0); glCullFace(r->cull_face == 0x404 || r->cull_face == 0x408 ? GL_FRONT : GL_BACK); glFrontFace(r->front_face == 0x901 ? GL_CCW : GL_CW);
    liga(GL_DEPTH_CLAMP, r->depth_clamp != 0); if (p_bounds) liga(GL_DEPTH_BOUNDS_TEST_EXT, r->depth_bounds_test != 0);
    liga(GL_STENCIL_TEST, r->stencil_enable != 0); glStencilMask(r->s_write_mask & 255);
    glStencilOpSeparate(GL_FRONT, opst(r->s_fail), opst(r->s_zfail), opst(r->s_zpass));
    if (r->stencil_two_sided) glStencilOpSeparate(GL_BACK, opst(r->bs_fail), opst(r->bs_zfail), opst(r->bs_zpass)); else glStencilOpSeparate(GL_BACK, opst(r->s_fail), opst(r->s_zfail), opst(r->s_zpass));
    if (A.nslots != P->nslots) { for (u32 i = 0; i < 16; i++) if (i < P->nslots) glEnableVertexAttribArray(i); else glDisableVertexAttribArray(i); A.nslots = P->nslots; }
}
static GLenum volta(u32 w, int borda3) { switch (w & 15) { case 1: return GL_REPEAT; case 2: return GL_MIRRORED_REPEAT; case 4: return borda3 ? GL_CLAMP_TO_EDGE : GL_CLAMP_TO_BORDER; default: return GL_CLAMP_TO_EDGE; } }
static GLuint amostra(const rsx_be_sampler_desc* d)
{
    u32 a, b; memcpy(&a, &d->min_lod, 4); memcpy(&b, &d->max_lod, 4);
    const u64 k = 1ull << 63 | d->min_linear | d->mag_linear << 1 | d->mip_linear << 2 | d->mip_present << 3 | (d->wrap_s & 15) << 4 | (d->wrap_t & 15) << 8 | (d->wrap_r & 15) << 12 | (u64)(a >> 16) << 16 | (u64)(b >> 16) << 32 | (u64)(d->border & 3) << 60;
    for (u32 i = 0; i < s_namo; i++) if (s_amo[i].k == k) return s_amo[i].id;
    if (s_namo == 128) { junta_solta(); for (u32 i = 0; i < 128; i++) glDeleteSamplers(1, &s_amo[i].id); s_namo = 0; memset(A.amo, 0, sizeof A.amo); }
    GLuint s; glGenSamplers(1, &s); const int m = d->mip_present;
    glSamplerParameteri(s, GL_TEXTURE_MAG_FILTER, d->mag_linear ? GL_LINEAR : GL_NEAREST);
    glSamplerParameteri(s, GL_TEXTURE_MIN_FILTER, d->min_linear ? (d->mip_linear && m ? GL_LINEAR_MIPMAP_LINEAR : GL_LINEAR_MIPMAP_NEAREST) : (d->mip_linear && m ? GL_NEAREST_MIPMAP_LINEAR : GL_NEAREST_MIPMAP_NEAREST));
    glSamplerParameteri(s, GL_TEXTURE_WRAP_S, volta(d->wrap_s, d->border == 3)); glSamplerParameteri(s, GL_TEXTURE_WRAP_T, volta(d->wrap_t, d->border == 3)); glSamplerParameteri(s, GL_TEXTURE_WRAP_R, volta(d->wrap_r, d->border == 3));
    glSamplerParameterf(s, GL_TEXTURE_MIN_LOD, d->min_lod); glSamplerParameterf(s, GL_TEXTURE_MAX_LOD, m && d->max_lod > d->min_lod ? d->max_lod : d->min_lod);
    const float c[4] = { d->border == 2, d->border == 2, d->border == 2, d->border != 0 }; glSamplerParameterfv(s, GL_TEXTURE_BORDER_COLOR, c);
    s_amo[s_namo].k = k; s_amo[s_namo++].id = s; return s;
}
static u32 s_nesp;
static void g_espera(void* u, u32 por_que) { static int m = -1; if (m < 0) { const char* e = getenv("NX_FLUSH"); m = e ? atoi(e) : 0; } s_nesp++; junta_solta(); if (m) glFlush(); }
static void g_alvos(void* u, const u32* s, u32 n, u32 z) { E.nrt = n > 4 ? 4 : n; for (u32 i = 0; i < 4; i++) E.rt[i] = i < E.nrt ? s[i] : 0; E.z = z; }
static void g_usa(void* u, u32 p) { E.pipe = p; }
static u8 s_cc[2][16384]; static u32 s_cn[2]; static int s_junta = -1;     /* ultimas constantes enviadas */
static void bloco(int b, const void* d, u32 n) { if (d && n) {
    if (s_junta < 0) { const char* e = getenv("NX_JUNTA"); s_junta = e ? atoi(e) : 1; LOG("juntar desenhos: %d\n", s_junta); }
    if (s_junta) { if (s_cn[b] == n && !memcmp(s_cc[b], d, n)) return; junta_solta(); s_cn[b] = 0; if (n <= sizeof s_cc[b]) { memcpy(s_cc[b], d, n); s_cn[b] = n; } }
    const u32 p = envia(&s_au, d, n, 256); glBindBufferRange(GL_UNIFORM_BUFFER, b, s_au.id, p, n); } }
static void g_cvs(void* u, const void* d, u32 n) { bloco(0, d, n); }
static void g_cps(void* u, const void* d, u32 n) { bloco(1, d, n); }
static void g_texs(void* u, const u32* t, const rsx_be_sampler_desc* s, u32 m) { E.mtex = m; for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if (m >> i & 1) { E.tex[i] = t[i]; E.amo[i] = amostra(&s[i]); } else E.tex[i] = 0; }
static void g_vtexs(void* u, const u32* t, const rsx_be_sampler_desc* s, u32 m) { E.mvtex = m; for (u32 i = 0; i < RSX_BE_MAX_VERTEX_TEXTURES; i++) if (m >> i & 1) { E.vtex[i] = t[i]; E.vamo[i] = amostra(&s[i]); } }
static void g_vp(void* u, float x, float y, float w, float h) { E.vp[0] = x; E.vp[1] = y; E.vp[2] = w; E.vp[3] = h; }
static void g_sc(void* u, u32 x, u32 y, u32 w, u32 h) { E.sc[0] = x; E.sc[1] = y; E.sc[2] = w; E.sc[3] = h; }
static void g_sref(void* u, u32 r) { E.sref = r; }
static void g_lim(void* u, float a, float b) { E.db[0] = a < 0 ? 0 : a > 1 ? 1 : a; E.db[1] = b < 0 ? 0 : b > 1 ? 1 : b; }
static void g_vies(void* u, float s, float n, u32 bits) { E.bias[0] = s; E.bias[1] = bits == 16 ? n * 256.0f : n; }
static void g_mist(void* u, const float c[4]) { memcpy(E.cor, c, 16); }
static void prende(u32 un, u32 h, GLuint amo)
{
    if (!h || h >= NOBJ || !s_o[h].tipo || s_o[h].tipo == PROF) return;
    if (A.tex[un] != s_o[h].id) { glActiveTexture(GL_TEXTURE0 + un); glBindTexture(s_o[h].alvo, s_o[h].id); A.tex[un] = s_o[h].id; }
    if (A.amo[un] != amo) { glBindSampler(un, amo); A.amo[un] = amo; }
}
static FILE* s_desp;   /* registro: DESE n top nv passo ni pipe primeira_textura, vertices, indices */
static void barreira(void)
{
    static int modo = -1; static void (*f)(void);
    if (modo < 0) {
        const char* e = getenv("NX_BARREIRA"); modo = e ? atoi(e) : 0;
        f = (void*)eglGetProcAddress("glTextureBarrier"); if (!f) f = (void*)eglGetProcAddress("glTextureBarrierNV");
        LOG("barreira por desenho: %d, funcao %s\n", modo, f ? "sim" : "NAO");
    }
    if (modo && f) f();
    if (modo == 2) glFlush(); else if (modo == 3) glFinish();
}
static void desenha_ja(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni)
{
    static const GLenum T[] = { 0, GL_POINTS, GL_LINES, GL_LINE_STRIP, GL_TRIANGLES, GL_TRIANGLE_STRIP };
    if (!E.pipe || !v || !nv || top < RSX_TOPOLOGY_POINTS || top > RSX_TOPOLOGY_TRIANGLE_STRIP) return;
    Pipe* P = &s_p[E.pipe - 1]; Obj* c = pega(E.rt[0], COR); if (!P->uso || !c || passo != P->passo) return;
    Obj* z = pega(E.z, PROF);
    usa_quadro(quadro(E.rt, E.nrt, z ? E.z : 0));
    if (!A.pipe) A.vale = 0;                                       /* limpeza ou copia mexeu no estado */
    if (A.pipe != E.pipe) { aplica(P); A.pipe = E.pipe; }
    const rsx_be_render_state* r = &P->rs;
    static __typeof__(E.vp) uvp; static __typeof__(E.sc) usc; static float ub[2], ud[2], uc[4]; static u32 us = ~0u, upipe, utam; static u32 ulim;
    const u32 tam = c->w << 16 | c->h; const int novo_p = upipe != E.pipe || !A.vale; upipe = E.pipe;
    if (r->stencil_enable && (novo_p || us != E.sref)) { us = E.sref; glStencilFuncSeparate(GL_FRONT, teste(r->s_func), E.sref & 255, r->s_func_mask & 255); glStencilFuncSeparate(GL_BACK, teste(r->stencil_two_sided ? r->bs_func : r->s_func), E.sref & 255, r->s_func_mask & 255); }
    if (r->depth_bounds_test && p_bounds && (novo_p || memcmp(ud, E.db, 8))) { memcpy(ud, E.db, 8); p_bounds(E.db[0], E.db[1] < E.db[0] ? E.db[0] : E.db[1]); }
    if (!A.vale || memcmp(ub, E.bias, 8)) { memcpy(ub, E.bias, 8); liga(GL_POLYGON_OFFSET_FILL, E.bias[0] != 0 || E.bias[1] != 0); glPolygonOffset(E.bias[0], E.bias[1]); }
    if (!A.vale || memcmp(uc, E.cor, 16)) { memcpy(uc, E.cor, 16); glBlendColor(E.cor[0], E.cor[1], E.cor[2], E.cor[3]); }
    if (!A.vale || utam != tam || memcmp(uvp, E.vp, 16)) { memcpy(uvp, E.vp, 16); utam = tam; glViewportIndexedf(0, E.vp[0], E.vp[1], E.vp[2] > 0 ? E.vp[2] : c->w, E.vp[3] > 0 ? E.vp[3] : c->h); }
    if (!A.vale || memcmp(usc, E.sc, 16)) { memcpy(usc, E.sc, 16); glEnable(GL_SCISSOR_TEST); glScissor(E.sc[0], E.sc[1], E.sc[2], E.sc[3]); }
    A.vale = 1; (void)ulim;
    for (u32 i = 0; i < RSX_BE_MAX_TEXTURES; i++) if (E.mtex >> i & 1) prende(i, E.tex[i], E.amo[i]);
    for (u32 i = 0; i < RSX_BE_MAX_VERTEX_TEXTURES; i++) if (E.mvtex >> i & 1) prende(16 + i, E.vtex[i], E.vamo[i]);
    { u32 z = 0; for (u32 i = 0; i < nv; i++) { u32 k[4]; memcpy(k, (const u8*)v + (size_t)i * passo, 16); z += !((k[0] | k[1] | k[2]) & 0x7FFFFFFF); }
      if (z && z < nv) { s_zd++; s_zv += z; } }                     /* desenho com parte dos vertices em 0,0,0 */
    if (s_desp && nv <= 4000) { const u32 k[8] = { 0x45534544, s_draws, top, nv, passo, ind ? ni : 0, E.pipe, E.tex[0] }; fwrite(k, 4, 8, s_desp); fwrite(v, passo, nv, s_desp); if (ind) fwrite(ind, 4, ni, s_desp); }
    const u32 pv = envia(&s_av, v, nv * passo, 16); glBindVertexBuffer(0, s_av.id, pv, passo);
    if (ind && ni) { const u32 pi = envia(&s_ai, ind, ni * 4, 16); barreira(); glDrawElements(T[top], ni, GL_UNSIGNED_INT, (void*)(uintptr_t)pi); }
    else { barreira(); glDrawArrays(T[top], 0, nv); }
    s_draws++;
}

/* ---- juncao ---- */
#define JV (4u << 20)
#define JI (1u << 18)
static struct { __typeof__(E) e; u32 nv, ni, passo; u8* v; u32* i; } J;
static void junta_solta(void)
{
    if (!J.ni) return;
    const u32 nv = J.nv, ni = J.ni; J.nv = J.ni = 0; const __typeof__(E) g = E; E = J.e; desenha_ja(NULL, RSX_TOPOLOGY_TRIANGLES, J.v, nv, J.passo, J.i, ni); E = g;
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
static void g_desenha(void* u, rsx_topology top, const void* v, u32 nv, u32 passo, const u32* ind, u32 ni)
{
    s_ped++;
    if (s_junta <= 0 || top != RSX_TOPOLOGY_TRIANGLES || !ind || !ni || !v || !nv || nv > 1024 || ni > 6144) { junta_solta(); desenha_ja(u, top, v, nv, passo, ind, ni); return; }
    if (!J.v) { J.v = malloc(JV); J.i = malloc(JI * 4); if (!J.v || !J.i) { free(J.v); free(J.i); J.v = NULL; J.i = NULL; s_junta = 0; desenha_ja(u, top, v, nv, passo, ind, ni); return; } }
    if (J.ni && (J.passo != passo || (J.nv + nv) * passo > JV || J.ni + ni > JI || !mesmo_estado())) junta_solta();
    if (!J.ni) { J.e = E; J.passo = passo; }
    memcpy(J.v + J.nv * passo, v, nv * passo); for (u32 k = 0; k < ni; k++) J.i[J.ni + k] = ind[k] + J.nv;
    J.nv += nv; J.ni += ni;
}

/* ---- conferencia dos aneis ---- */
static u32 s_ini[3];    /* onde o quadro atual comecou em cada anel */
static void confere(void)
{
    static int sim = -1; if (sim < 0) sim = getenv("NX_CONFERE") != NULL; if (!sim) return;
    Anel* a[3] = { &s_av, &s_ai, &s_au }; static const char* N[] = { "vertices", "indices", "constantes" };
    for (int i = 0; i < 3; i++) {
        const u32 ini = s_ini[i], fim = a[i]->pos; if (fim <= ini) { LOG("confere %s: quadro deu a volta (%x..%x)\n", N[i], ini, fim); continue; }
        const u32 n = (fim - ini) & ~3u; u8* m = malloc(n); if (!m) continue;
        GLuint b; glGenBuffers(1, &b); glBindBuffer(GL_COPY_READ_BUFFER, a[i]->id); glBindBuffer(GL_PIXEL_PACK_BUFFER, b); glBufferData(GL_PIXEL_PACK_BUFFER, n, NULL, GL_STREAM_READ);
        glCopyBufferSubData(GL_COPY_READ_BUFFER, GL_PIXEL_PACK_BUFFER, ini, 0, n); glFinish(); memset(m, 0xCD, n); glGetBufferSubData(GL_PIXEL_PACK_BUFFER, 0, n, m);
        glBindBuffer(GL_PIXEL_PACK_BUFFER, 0); glDeleteBuffers(1, &b);
        const u32 *x = (const u32*)m, *y = (const u32*)(a[i]->p + ini); u32 dif = 0, pri = 0, ult = 0, zero = 0, pag = 0, up = ~0u;
        for (u32 k = 0; k < n / 4; k++) if (x[k] != y[k]) { const u32 o = ini + k * 4; if (!dif) pri = o; ult = o; dif++; zero += !x[k]; if (o >> 12 != up) { up = o >> 12; pag++; } }
        LOG("confere %s: %x..%x, %u palavras, diferentes %u (zeradas %u) em %u paginas, primeira %x ultima %x\n", N[i], ini, fim, n / 4, dif, zero, pag, pri, ult); free(m);
    }
}
static void vira_quadro(void)
{
    static int modo = -1; if (modo < 0) { const char* e = getenv("NX_QUADRO"); modo = e ? atoi(e) : 0; LOG("parte fixa por quadro: %d\n", modo); }
    Anel* a[3] = { &s_av, &s_ai, &s_au };
    for (int i = 0; i < 3; i++) { if (modo) { const u32 q = a[i]->cap / 4; u32 p = (a[i]->pos + q - 1) / q * q; if (p >= a[i]->cap) p = 0; a[i]->pos = p; } s_ini[i] = a[i]->pos; }
}

/* ---- apresentacao ---- */
static void foto(void)
{
    static int cada = -1, n; if (cada < 0) { const char* e = getenv("NX_FOTO"); cada = e ? atoi(e) : 0; }
    static int desp = -1, vez; if (desp < 0) desp = getenv("NX_DESPEJO") != NULL;
    static u64 ult; const u64 ag = armTicksToNs(armGetSystemTick()) / 1000000; if (!cada || (!s_desp && ag - ult < (u64)cada)) return;
    if (desp && !s_desp) { char d[40]; do snprintf(d, sizeof d, "desp_%03d.bin", vez++); while (!access(d, 0)); s_desp = fopen(d, "wb"); if (s_desp) { static char buf[1 << 20]; setvbuf(s_desp, buf, _IOFBF, sizeof buf); return; } }
    if (s_desp) { fclose(s_desp); s_desp = NULL; n = vez - 1; }
    ult = ag; char nome[40]; do snprintf(nome, sizeof nome, "tela_%03d.rgba", n++); while (!access(nome, 0));
    u8* b = malloc(s_w * s_h * 4); if (!b) return;
    glBindFramebuffer(GL_READ_FRAMEBUFFER, 0); glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, s_w, s_h, GL_RGBA, GL_UNSIGNED_BYTE, b);
    FILE* f = fopen(nome, "wb"); if (f) { fwrite(b, 4, s_w * s_h, f); fclose(f); LOG("tela gravada: %s (quadro %u)\n", nome, s_quadros); } free(b); confere();
}
extern u32 nx_entregas; static u32 s_ent, s_entmax;
static void g_mostra(void* u, u32 s)
{ junta_solta();
    Obj* o = pega(s, COR);
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0); glDisable(GL_SCISSOR_TEST); glColorMask(1, 1, 1, 1); glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT);
    if (o) { glBindFramebuffer(GL_READ_FRAMEBUFFER, quadro(&s, 1, 0)); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0); glBindFramebuffer(GL_READ_FRAMEBUFFER, quadro(&s, 1, 0)); glReadBuffer(GL_COLOR_ATTACHMENT0); glBlitFramebuffer(0, 0, o->w, o->h, 0, s_h, s_w, 0, GL_COLOR_BUFFER_BIT, GL_LINEAR); }
    { static int fim = -1; if (fim < 0) { const char* e = getenv("NX_FIM"); fim = e ? atoi(e) : 0; LOG("espera por quadro: %d\n", fim); } if (fim) glFinish(); }
    { const u32 k = __atomic_exchange_n(&nx_entregas, 0, __ATOMIC_RELAXED); s_ent += k; if (k > s_entmax) s_entmax = k; }
    foto(); fecha_quadro(); MEDE(M_TROCA, eglSwapBuffers(s_d, s_s)); A.fbo = ~0u; A.pipe = 0; s_quadros++; s_cn[0] = s_cn[1] = 0; vira_quadro();
    static u64 t0; static u32 q0, d0; const u64 ag = armTicksToNs(armGetSystemTick()) / 1000000;
    if (ag - t0 > 5000) { if (t0) LOG("%.1f quadros/s, %u desenhos por quadro, %u programas, %u pipelines, erro %x\n", (s_quadros - q0) * 1000.0 / (ag - t0), (s_draws - d0) / (s_quadros - q0 ? s_quadros - q0 : 1), s_nprog, s_np, glGetError());
        if (t0) { const double q = s_quadros - q0 ? (s_quadros - q0) * 1048576.0 : 1; fprintf(stderr, "[gl]    MB por quadro: vertices %.2f indices %.2f constantes %.2f; esperas da GPU %u\n", s_env[0] / q, s_env[1] / q, s_env[2] / q, s_esp); s_env[0] = s_env[1] = s_env[2] = 0; s_esp = 0; fprintf(stderr, "[gl]    vertices zerados vindos da CPU: %u desenhos, %u vertices\n", s_zd, s_zv); s_zd = s_zv = 0; fprintf(stderr, "[gl]    desenhos pedidos pelo jogo: %.0f por quadro\n", s_ped * 1048576.0 / q); s_ped = 0; fprintf(stderr, "[gl]    entregas no meio do quadro: %.1f por quadro, maximo %u; pedidos de espera do motor %u\n", s_ent * 1048576.0 / q, s_entmax, s_nesp); s_nesp = 0; s_ent = s_entmax = 0; }
        if (t0) { static const char* N[] = { "ler", "subir", "desenhar", "shader", "troca" }; for (int i = 0; i < M_N; i++) if (s_c[i]) fprintf(stderr, "[gl]    %s %u vezes %llu ms\n", N[i], s_c[i], (unsigned long long)(armTicksToNs(s_t[i]) / 1000000)); }
        memset(s_t, 0, sizeof s_t); memset(s_c, 0, sizeof s_c); t0 = ag; q0 = s_quadros; d0 = s_draws; }
}
static int g_ini(void* u, u32 w, u32 h) { return 0; }
static void g_fim(void* u) {}
static const rsx_draw_backend s_be = {
    .init = g_ini, .shutdown = g_fim, .submit_and_wait = g_espera, .texture_create = g_tex, .texture_upload = g_sobe_m, .color_copy = g_copia, .texture_release = solta,
    .color_target_create = g_cor, .color_target_release = solta, .color_target_write = g_escreve, .surface_view = g_vista, .depth_target_create = g_prof, .depth_target_release = solta,
    .depth_snapshot = g_copia_prof, .depth_as_color = g_prof_cor, .depth_snapshot_into = g_copia_prof_em, .color_snapshot = g_copia_cor, .pipeline_create = g_pipe, .pipeline_release = g_solta_pipe,
    .bind_targets = g_alvos, .bind_pipeline = g_usa, .bind_vs_constants = g_cvs, .bind_ps_constants = g_cps, .bind_textures = g_texs, .bind_vertex_textures = g_vtexs,
    .set_viewport = g_vp, .set_scissor = g_sc, .set_stencil_ref = g_sref, .set_depth_bounds = g_lim, .set_blend_color = g_mist, .set_depth_bias = g_vies, .draw = g_desenha_m,
    .clear_color = g_limpa, .clear_color_rect = g_limpa_r, .clear_depth_stencil = g_limpa_z, .clear_depth_stencil_rect = g_limpa_zr, .present = g_mostra, .readback = g_le, .depth_readback = g_le_prof,
    .texture_create_3d = g_tex3, .texture_upload_3d = g_sobe3, .texture_upload_ordered = 1,
};
int nx_dk_inicia(u32 w, u32 h);      /* rsx_dk_backend.c */
int rsx_gl_backend_init(u32 w, u32 h, const char* titulo)
{
    { const char* v = getenv("NX_VIDEO"); if (v && !strcmp(v, "deko3d")) return nx_dk_inicia(w, h); }
    s_w = 1280; s_h = 720; s_dono = threadGetCurHandle();
    s_d = eglGetDisplay(EGL_DEFAULT_DISPLAY); eglInitialize(s_d, 0, 0); eglBindAPI(EGL_OPENGL_API);
    const EGLint C[] = { EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE }; EGLConfig cf; EGLint n = 0;
    eglChooseConfig(s_d, C, &cf, 1, &n); if (!n) { LOG("sem configuracao EGL\n"); return -1; }
    s_s = eglCreateWindowSurface(s_d, cf, nwindowGetDefault(), 0);
    const EGLint B[] = { EGL_CONTEXT_OPENGL_PROFILE_MASK_KHR, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT_KHR, EGL_CONTEXT_MAJOR_VERSION_KHR, 4, EGL_CONTEXT_MINOR_VERSION_KHR, 3, EGL_NONE };
    s_x = eglCreateContext(s_d, cf, EGL_NO_CONTEXT, B); if (!s_x || !eglMakeCurrent(s_d, s_s, s_s, s_x)) { LOG("contexto recusado: %x\n", eglGetError()); return -1; }
    gladLoadGL(); eglSwapInterval(s_d, 0);
    p_clip = (void*)eglGetProcAddress("glClipControl"); p_bounds = (void*)eglGetProcAddress("glDepthBoundsEXT");
    LOG("%s, clip control %s, limites de profundidade %s\n", glGetString(GL_VERSION), p_clip ? "sim" : "NAO", p_bounds ? "sim" : "nao");
    if (p_clip) p_clip(GL_UPPER_LEFT, GL_ZERO_TO_ONE);
    glGenVertexArrays(1, &s_vao0); glGenVertexArrays(1, &s_vao); glBindVertexArray(s_vao);
    for (int i = 0; i < 16; i++) { glVertexAttribFormat(i, 4, GL_FLOAT, 0, i * 16); glVertexAttribBinding(i, 0); }
    Anel* a[3] = { &s_av, &s_ai, &s_au };
    p_storage = (void*)eglGetProcAddress("glBufferStorage"); if (!p_storage) { LOG("sem glBufferStorage\n"); return -1; }
    for (int i = 0; i < 3; i++) if (!anel_cria(a[i])) { LOG("anel de envio %d nao abriu: %x\n", i, glGetError()); return -1; }
    glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, s_ai.id); glEnable(GL_TEXTURE_CUBE_MAP_SEAMLESS); A.fbo = ~0u; A.nslots = ~0u;
    rsx_draw_engine_set_backend(&s_be); rsx_draw_engine_set_default(1);
    if (!rsx_draw_engine_enabled() || rsx_draw_engine_init(w, h)) { LOG("motor de desenho nao iniciou\n"); return -1; }
    return 0;
}
void rsx_gl_backend_present(void) { rsx_draw_engine_present(); }
int rsx_gl_backend_pump_messages(void) { return appletMainLoop() ? 0 : -1; }
