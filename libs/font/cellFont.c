/*
 * ps3recomp - cellFont HLE implementation
 *
 * Font system with optional stb_truetype.h backend for actual TTF rendering.
 * Without stb_truetype, returns valid (but empty) glyph data so games
 * don't crash.
 */

#include "cellFont.h"
#include "../../runtime/ppu/ppu_memory.h"   /* GUEST_PTR, vm_read/vm_write: guest EA -> host */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

/* Try to include stb_truetype */
#if __has_include("stb_truetype.h")
  #define FONT_HAS_STB 1
  #ifndef STB_TRUETYPE_IMPLEMENTATION
    #define STB_TRUETYPE_IMPLEMENTATION
  #endif
  #include "stb_truetype.h"
#elif defined(PS3RECOMP_HAS_STB_TRUETYPE)
  #define FONT_HAS_STB 1
  #include "stb_truetype.h"
#else
  #define FONT_HAS_STB 0
#endif

/* ---------------------------------------------------------------------------
 * Internal state
 * -----------------------------------------------------------------------*/

typedef struct {
    int     in_use;
    u32     type;
    float   scale_x;
    float   scale_y;
    float   pt_x, pt_y;     /* FIX dia 75n: tamanho em pontos + DPI. O pixel e'
                             * pt * dpi / 72 (SetScalePoint / SetResolutionDpi) */
    u32     dpi_h, dpi_v;
    float   effect_weight;
    float   effect_slant;
    u32     renderer;       /* bound renderer index, or 0xFFFFFFFF */
    /* Font data */
    u8*     font_data;      /* TTF file data (owned if loaded from file) */
    u32     font_data_size;
    int     font_data_owned;
#if FONT_HAS_STB
    stbtt_fontinfo stb_info;
    int     stb_valid;
#endif
} FontSlot;

typedef struct {
    int in_use;
} RendererSlot;

static int          s_font_initialized = 0;
static u32          s_open_mode = CELL_FONT_OPEN_MODE_DEFAULT;
static FontSlot     s_fonts[CELL_FONT_MAX_OPENED];
static RendererSlot s_renderers[CELL_FONT_MAX_RENDERERS];

/* ---------------------------------------------------------------------------
 * Helpers
 * -----------------------------------------------------------------------*/

static FontSlot* font_alloc_slot(void)
{
    for (int i = 0; i < CELL_FONT_MAX_OPENED; i++) {
        if (!s_fonts[i].in_use) {
            memset(&s_fonts[i], 0, sizeof(FontSlot));
            s_fonts[i].in_use = 1;
        s_fonts[i].scale_x = 1.0f;
        s_fonts[i].scale_y = 1.0f;
        s_fonts[i].pt_x = 1.0f;
        s_fonts[i].pt_y = 1.0f;
        s_fonts[i].dpi_h = 72;
        s_fonts[i].dpi_v = 72;
        s_fonts[i].renderer = 0xFFFFFFFF;
            return &s_fonts[i];
        }
    }
    return NULL;
}


/* ---------------------------------------------------------------------------
 * Guest struct marshalling
 *
 * The structs in cellFont.h are HOST layout and are not what the title has in
 * memory: CellFontRenderSurface and CellFontGlyphImage lead with an 8-byte host
 * pointer where the guest has 4, and every u32/float field is big-endian on the
 * guest side. So a pointer translation alone is not enough -- casting a guest EA
 * to CellFontGlyphMetrics* and storing floats through it writes little-endian
 * values at the wrong offsets, which is how a title reads a glyph advance of
 * 4.6e-41 and lays every string out on top of itself.
 *
 * The render/metrics bodies keep working on host structs; these move them in and
 * out. Offsets are the guest ABI, listed explicitly so they cannot drift with a
 * host compiler's padding.
 * -----------------------------------------------------------------------*/
enum {
    /* CellFont no convidado, na ordem da SDK: stFont, type{type, map},
     * ScalePointX/Y, ScalePixelX/Y, efeito, transformacao, renderSurface,
     * renderer. FIX dia 75o: a escala era gravada em +8/+12 -- sobrescrevia
     * type.map e deixava ScalePixelX/Y (+20/+24), que o jogo le para
     * dimensionar o atlas de glifos, com lixo (widthByte de 287 MB no boot
     * 260, seguido de um loop infinito lendo NULL). */
    FONT_O_STFONT = 0,  FONT_O_TYPE = 4,  FONT_O_MAP = 8,
    FONT_O_POINTX = 12, FONT_O_POINTY = 16,
    FONT_O_PIXELX = 20, FONT_O_PIXELY = 24,
    FONT_O_EFFECTW = 28, FONT_O_EFFECTS = 32,
    FONT_O_XFORM = 36,                          /* float[2][4] */
    FONT_O_RSURFACE = 68, FONT_O_RENDERER = 72,
    SURF_O_BUFFER = 0,  SURF_O_WIDTHBYTE = 4, SURF_O_PIXELSIZE = 8,
    SURF_O_WIDTH  = 12, SURF_O_HEIGHT = 16,
    /* CellFontGlyphImage na ordem que o BLUS31004 LE (fix dia 75t): o laco de
     * copia do glifo (0x1AD280) faz src[widthByte*i + j] com i < campo +0xC e
     * j < campo +8, 1 byte por pixel -- ou seja {buffer, widthByte, largura,
     * altura}, e nao {.., pixelSizeByte, width, height}. Com a ordem antiga a
     * "largura" da textura virava pixelSizeByte (4 px) e a altura virava a
     * largura do glifo: cada letra saia como uma caixinha estreita. */
    IMG_O_BUFFER  = 0,  IMG_O_WIDTHBYTE = 4,
    IMG_O_WIDTH   = 8,  IMG_O_HEIGHT = 12,
    LAY_O_BASELINEY = 0, LAY_O_LINEHEIGHT = 4, LAY_O_EFFECTHEIGHT = 8
};

#define FONT_EA(p) ((u32)(uintptr_t)(p))

/* CellFontGlyphMetrics is eight consecutive floats in guest order. */
static void font_metrics_store(CellFontGlyphMetrics* guest_ea,
                               const CellFontGlyphMetrics* h)
{
    u32 ea = FONT_EA(guest_ea);
    if (!ea) return;
    vm_write_f32(ea +  0, h->width);
    vm_write_f32(ea +  4, h->height);
    vm_write_f32(ea +  8, h->h_bearing_x);
    vm_write_f32(ea + 12, h->h_bearing_y);
    vm_write_f32(ea + 16, h->h_advance);
    vm_write_f32(ea + 20, h->v_bearing_x);
    vm_write_f32(ea + 24, h->v_bearing_y);
    vm_write_f32(ea + 28, h->v_advance);
}

static void font_surface_load(CellFontRenderSurface* h,
                              const CellFontRenderSurface* guest_ea)
{
    u32 ea = FONT_EA(guest_ea);
    memset(h, 0, sizeof(*h));
    if (!ea) return;
    u32 buf = vm_read32(ea + SURF_O_BUFFER);
    h->buffer        = buf ? (u8*)(vm_base + buf) : NULL;
    h->widthByte     = (s32)vm_read32(ea + SURF_O_WIDTHBYTE);
    h->pixelSizeByte = (s32)vm_read32(ea + SURF_O_PIXELSIZE);
    h->width         = (s32)vm_read32(ea + SURF_O_WIDTH);
    h->height        = (s32)vm_read32(ea + SURF_O_HEIGHT);
}

/* Descritor do glifo como o jogo le: 1 byte por pixel, linhas de "widthByte"
 * bytes. buffer e' um endereco do convidado dentro da superficie do jogo. */
static void font_image_store(CellFontGlyphImage* guest_ea, u32 buf,
                             s32 widthByte, s32 w, s32 hgt)
{
    u32 ea = FONT_EA(guest_ea);
    if (!ea) return;
    vm_write32(ea + IMG_O_BUFFER,    buf);
    vm_write32(ea + IMG_O_WIDTHBYTE, (u32)widthByte);
    vm_write32(ea + IMG_O_WIDTH,     (u32)w);
    vm_write32(ea + IMG_O_HEIGHT,    (u32)hgt);
}

/* Preenche o CellFont do convidado como a SDK faz ao abrir: identidade nos
 * efeitos, escala 1 pt = 1 px, sem renderer. */
static void font_store(CellFont* guest_ea, u32 handle, u32 type, u32 map)
{
    u32 ea = FONT_EA(guest_ea);
    if (!ea) return;
    vm_write32(ea + FONT_O_STFONT, handle);
    vm_write32(ea + FONT_O_TYPE,   type);
    vm_write32(ea + FONT_O_MAP,    map);
    vm_write_f32(ea + FONT_O_POINTX, 1.0f);
    vm_write_f32(ea + FONT_O_POINTY, 1.0f);
    vm_write_f32(ea + FONT_O_PIXELX, 1.0f);
    vm_write_f32(ea + FONT_O_PIXELY, 1.0f);
    vm_write_f32(ea + FONT_O_EFFECTW, 1.0f);
    vm_write_f32(ea + FONT_O_EFFECTS, 0.0f);
    for (int i = 0; i < 8; i++)
        vm_write_f32(ea + FONT_O_XFORM + (u32)(i * 4), (i == 0 || i == 5) ? 1.0f : 0.0f);
    vm_write32(ea + FONT_O_RSURFACE, 0);
    vm_write32(ea + FONT_O_RENDERER, 0);
}

/* Espelha no CellFont do convidado a escala guardada no slot: o jogo
 * dimensiona o atlas e o texto por ScalePixelX/Y do struct, nao por aquilo
 * que ele mesmo passou nas chamadas. */
static void font_sync_scale(CellFont* guest_ea, const FontSlot* slot)
{
    u32 ea = FONT_EA(guest_ea);
    if (!ea) return;
    vm_write_f32(ea + FONT_O_POINTX, slot->pt_x);
    vm_write_f32(ea + FONT_O_POINTY, slot->pt_y);
    vm_write_f32(ea + FONT_O_PIXELX, slot->scale_x);
    vm_write_f32(ea + FONT_O_PIXELY, slot->scale_y);
}

static FontSlot* font_get_slot(CellFont* font)
{
    /* font is a guest EA; the handle is the big-endian word at +0. */
    u32 ea = FONT_EA(font);
    if (!ea)
        return NULL;
    u32 handle = vm_read32(ea + FONT_O_STFONT);
    if (handle >= CELL_FONT_MAX_OPENED)
        return NULL;
    FontSlot* slot = &s_fonts[handle];
    if (!slot->in_use)
        return NULL;
    return slot;
}

#if FONT_HAS_STB
/* 1 ponto-virado-pixel = 1 EM da fonte (e' o "tamanho" da fonte na SDK), nos
 * dois eixos. FIX dia 75o: era a altura ascendente+descendente, ~10% menor. */
static float font_get_stb_sx(const FontSlot* slot)
{
    return (slot->stb_valid && slot->scale_x > 0.f)
        ? stbtt_ScaleForMappingEmToPixels(&slot->stb_info, slot->scale_x) : 0.0f;
}
static float font_get_stb_sy(const FontSlot* slot)
{
    return (slot->stb_valid && slot->scale_y > 0.f)
        ? stbtt_ScaleForMappingEmToPixels(&slot->stb_info, slot->scale_y) : 0.0f;
}
#endif

/* ---------------------------------------------------------------------------
 * Rastreio e fonte de sistema (FIX dia 75n)
 *
 * FONT_DBG=<N>: registra as primeiras N chamadas do modulo. Sem isso a falha
 * da fonte era invisivel: o log do menu mostrava so' dois "[cellFont] Init()"
 * e nenhuma chamada depois -- o jogo desistia da fonte e nao rasterizava
 * glifo nenhum (menu, legendas e mensagens do narrador sem texto).
 * -----------------------------------------------------------------------*/
static int s_font_dbg = -1;
#define FONT_LOG(...) do { if (s_font_dbg < 0) { const char* e_ = getenv("FONT_DBG"); \
    s_font_dbg = e_ ? atoi(e_) : 0; } \
    if (s_font_dbg > 0) { s_font_dbg--; fprintf(stderr, "[FONTDBG] " __VA_ARGS__); fputc(10, stderr); } } while (0)

/* O fontset de sistema do PS3 (Rodin & cia.) nao existe no recomp. No lugar
 * dele entra um TTF da propria maquina: PS3_FONT_FILE=<caminho> escolhe; sem
 * isso, a primeira destas que abrir. O arquivo so' e' lido em tempo de
 * execucao -- nada e' copiado para dentro do runtime. */
static u8*  s_sysfont_data;
static u32  s_sysfont_size;
static char s_sysfont_path[512];
static int  s_sysfont_tried;

#if FONT_HAS_STB
static int font_load_sysfont(void)
{
    if (s_sysfont_data) return 1;
    if (s_sysfont_tried) return 0;
    s_sysfont_tried = 1;
    const char* windir = getenv("WINDIR");
    if (!windir || !*windir) windir = "C:\\Windows";
    /* sem serifa, na ordem de preferencia (Rodin e' uma sans-serif) */
    const char* names[] = { "SCE-PS3-VR-R-LATIN.TTF", "arial.ttf", "segoeui.ttf",
                            "calibri.ttf", "tahoma.ttf", "verdana.ttf" };
    char p[512];
    for (int i = -1; i < (int)(sizeof names / sizeof names[0]); i++) {
        if (i < 0) {
            const char* e = getenv("PS3_FONT_FILE");
            if (!e || !*e) continue;
            snprintf(p, sizeof p, "%s", e);
        } else {
            snprintf(p, sizeof p, "%s\\Fonts\\%s", windir, names[i]);
        }
        FILE* f = fopen(p, "rb");
        if (!f) continue;
        fseek(f, 0, SEEK_END);
        long sz = ftell(f);
        fseek(f, 0, SEEK_SET);
        if (sz <= 0 || sz > (64L << 20)) { fclose(f); continue; }
        u8* d = (u8*)malloc((size_t)sz);
        if (!d) { fclose(f); continue; }
        size_t got = fread(d, 1, (size_t)sz, f);
        fclose(f);
        if (got != (size_t)sz || stbtt_GetFontOffsetForIndex(d, 0) < 0) { free(d); continue; }
        s_sysfont_data = d;
        s_sysfont_size = (u32)sz;
        strncpy(s_sysfont_path, p, sizeof s_sysfont_path - 1);
        s_sysfont_path[sizeof s_sysfont_path - 1] = 0;
        printf("[cellFont] fonte no lugar do fontset de sistema: %s (%u B)%c",
               s_sysfont_path, s_sysfont_size, 10);
        return 1;
    }
    printf("[cellFont] nenhuma fonte encontrada (PS3_FONT_FILE ou WINDIR/Fonts) -- glifos vazios%c", 10);
    return 0;
}
#else
static int font_load_sysfont(void) { return 0; }
#endif

/* Escala efetiva em pixels a partir dos pontos e do DPI (72 dpi = 1:1). */
static void font_apply_scale(FontSlot* slot)
{
    slot->scale_x = slot->pt_x * (float)slot->dpi_h / 72.0f;
    slot->scale_y = slot->pt_y * (float)slot->dpi_v / 72.0f;
}

/* ---------------------------------------------------------------------------
 * API implementations
 * -----------------------------------------------------------------------*/

s32 cellFontInit(const CellFontConfig* config)
{
    (void)config;
    printf("[cellFont] Init()\n");

    if (s_font_initialized)
        return CELL_FONT_ERROR_ALREADY_INITIALIZED;

    memset(s_fonts, 0, sizeof(s_fonts));
    memset(s_renderers, 0, sizeof(s_renderers));
    s_font_initialized = 1;
    return CELL_OK;
}

/* cellFontInitializeWithRevision(revisionFlags, config): the entry point titles built with a newer SDK use instead of
 * cellFontInit (NID 0xF03DCC29). Without it every later cellFont call returns CELL_FONT_ERROR_UNINITIALIZED, which
 * a title that ignores the result never notices. */
s32 cellFontInitializeWithRevision(u64 revisionFlags, const CellFontConfig* config)
{
    (void)revisionFlags;
    FONT_LOG("InitializeWithRevision(config=0x%X) ja_inicializado=%d", FONT_EA(config), s_font_initialized);
    return cellFontInit(config);
}

s32 cellFontEnd(void)
{
    printf("[cellFont] End()\n");

    if (!s_font_initialized)
        return CELL_FONT_ERROR_UNINITIALIZED;

    for (int i = 0; i < CELL_FONT_MAX_OPENED; i++) {
        if (s_fonts[i].in_use && s_fonts[i].font_data_owned && s_fonts[i].font_data)
            free(s_fonts[i].font_data);
        s_fonts[i].in_use = 0;
    }

    s_font_initialized = 0;
    return CELL_OK;
}

s32 cellFontOpenFontFile(CellFont* font, const char* fontPath, u32 subNum, s32 uniqueId)
{
    (void)subNum;
    (void)uniqueId;
    fontPath = GUEST_PTR(fontPath, const char*);
    printf("[cellFont] OpenFontFile(%s)\n", fontPath ? fontPath : "(null)");

    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!font || !fontPath)  return CELL_FONT_ERROR_INVALID_PARAMETER;

    FontSlot* slot = font_alloc_slot();
    if (!slot) return CELL_FONT_ERROR_ALLOCATION_FAILED;

    /* Load TTF file */
    FILE* f = fopen(fontPath, "rb");
    if (!f) {
        slot->in_use = 0;
        printf("[cellFont] Cannot open font file: %s\n", fontPath);
        return CELL_FONT_ERROR_OPEN_FAILED;
    }

    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);

    slot->font_data = (u8*)malloc((size_t)size);
    if (!slot->font_data) {
        fclose(f);
        slot->in_use = 0;
        return CELL_FONT_ERROR_ALLOCATION_FAILED;
    }

    slot->font_data_size = (u32)fread(slot->font_data, 1, (size_t)size, f);
    slot->font_data_owned = 1;
    fclose(f);

#if FONT_HAS_STB
    if (stbtt_InitFont(&slot->stb_info, slot->font_data,
                       stbtt_GetFontOffsetForIndex(slot->font_data, 0))) {
        slot->stb_valid = 1;
    } else {
        printf("[cellFont] stbtt_InitFont failed for: %s\n", fontPath);
        slot->stb_valid = 0;
    }
#endif

    font_store(font, (u32)(slot - s_fonts), 0, 0);
    font_sync_scale(font, slot);

    return CELL_OK;
}

s32 cellFontOpenFontMemory(CellFont* font, const void* data, u32 dataSize, u32 subNum, s32 uniqueId)
{
    (void)subNum;
    (void)uniqueId;
    printf("[cellFont] OpenFontMemory(size=%u)\n", dataSize);

    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!font || !data || dataSize == 0) return CELL_FONT_ERROR_INVALID_PARAMETER;

    FontSlot* slot = font_alloc_slot();
    if (!slot) return CELL_FONT_ERROR_ALLOCATION_FAILED;

    slot->font_data = GUEST_PTR(data, u8*); /* borrowed guest buffer */
    slot->font_data_size = dataSize;
    slot->font_data_owned = 0;

#if FONT_HAS_STB
    if (stbtt_InitFont(&slot->stb_info, slot->font_data,
                       stbtt_GetFontOffsetForIndex(slot->font_data, 0))) {
        slot->stb_valid = 1;
    } else {
        slot->stb_valid = 0;
    }
#endif

    font_store(font, (u32)(slot - s_fonts), 0, 0);
    font_sync_scale(font, slot);

    return CELL_OK;
}

s32 cellFontOpenFontset(CellFontLibrary lib, CellFontType* fontType, CellFont* font)
{
    (void)lib;
    u32 want_type = fontType ? vm_read32(FONT_EA(fontType)) : 0;
    printf("[cellFont] OpenFontset(type=0x%X)\n", want_type);

    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!font) return CELL_FONT_ERROR_INVALID_PARAMETER;

    FontSlot* slot = font_alloc_slot();
    if (!slot) return CELL_FONT_ERROR_ALLOCATION_FAILED;

    slot->type = want_type;
    { int real = 0;   /* FIX dia 75n: no lugar do fontset de sistema (que nao
                      * existe no recomp) entra um TTF da propria maquina -- sem
                      * ele os glifos saem vazios e o texto some. */
      if (font_load_sysfont()) {
        slot->font_data = s_sysfont_data;      /* emprestado: nunca liberado por CloseFont */
        slot->font_data_size = s_sysfont_size;
        slot->font_data_owned = 0;
#if FONT_HAS_STB
        slot->stb_valid = stbtt_InitFont(&slot->stb_info, slot->font_data,
                                         stbtt_GetFontOffsetForIndex(slot->font_data, 0)) ? 1 : 0;
        real = slot->stb_valid;
        printf("[cellFont] OpenFontset: glifos reais=%d (%s)%c", real, s_sysfont_path, 10);
#endif
      }
      FONT_LOG("OpenFontset(lib=%u, type=0x%X, map=0x%X) -> fonte 0x%X glifos_reais=%d",
               lib, want_type, fontType ? vm_read32(FONT_EA(fontType) + 4) : 0u,
               FONT_EA(font), real); }

    font_store(font, (u32)(slot - s_fonts), slot->type,
               fontType ? vm_read32(FONT_EA(fontType) + 4) : 0u);
    font_sync_scale(font, slot);

    return CELL_OK;
}

s32 cellFontCloseFont(CellFont* font)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;

    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;

    if (slot->font_data_owned && slot->font_data)
        free(slot->font_data);

    slot->in_use = 0;
    return CELL_OK;
}

s32 cellFontSetFontOpenMode(u32 openMode)
{
    s_open_mode = openMode;
    return CELL_OK;
}

s32 cellFontCreateRenderer(CellFontLibrary lib, const void* config, CellFontRenderer* renderer)
{
    /* TRES argumentos (lib, config, renderer), conferido no codigo do jogo
     * (0x1ACB30): config e' um struct local e o handle sai no terceiro. FIX
     * dia 75p: a assinatura tinha dois -- o handle era gravado dentro do
     * config e o campo do jogo ficava sem valor (o BindRenderer seguinte
     * falhava calado). */
    (void)lib;
    (void)config;
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!renderer) return CELL_FONT_ERROR_INVALID_PARAMETER;

    for (u32 i = 0; i < CELL_FONT_MAX_RENDERERS; i++) {
        if (!s_renderers[i].in_use) {
            s_renderers[i].in_use = 1;
            vm_write32(FONT_EA(renderer), i);
            FONT_LOG("CreateRenderer(lib=%u, config=0x%X) -> renderer %u em 0x%X",
                     lib, FONT_EA(config), i, FONT_EA(renderer));
            return CELL_OK;
        }
    }

    return CELL_FONT_ERROR_ALLOCATION_FAILED;
}

s32 cellFontDestroyRenderer(CellFontRenderer* renderer)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!renderer) return CELL_FONT_ERROR_INVALID_PARAMETER;
    const u32 rid = vm_read32(FONT_EA(renderer));     /* FIX dia 75q: recebe o ENDERECO do handle */
    if (rid >= CELL_FONT_MAX_RENDERERS) return CELL_FONT_ERROR_INVALID_PARAMETER;

    s_renderers[rid].in_use = 0;
    return CELL_OK;
}

s32 cellFontBindRenderer(CellFont* font, CellFontRenderer* renderer)
{
    /* O jogo passa o ENDERECO do handle (r4 = this+0x148, onde CreateRenderer
     * gravou), nao o valor. FIX dia 75q: a assinatura antiga tratava esse
     * endereco como o indice e recusava ("renderer invalido"). */
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!renderer) return CELL_FONT_ERROR_INVALID_PARAMETER;
    const u32 rid = vm_read32(FONT_EA(renderer));

    FontSlot* slot = font_get_slot(font);
    if (!slot) { FONT_LOG("BindRenderer(font=0x%X, renderer@0x%X=%u): fonte invalida", FONT_EA(font), FONT_EA(renderer), rid);
                 return CELL_FONT_ERROR_INVALID_PARAMETER; }
    if (rid >= CELL_FONT_MAX_RENDERERS || !s_renderers[rid].in_use) {
        FONT_LOG("BindRenderer(font=0x%X, renderer@0x%X=%u): renderer invalido (abertos: %d%d%d%d)",
                 FONT_EA(font), FONT_EA(renderer), rid, s_renderers[0].in_use, s_renderers[1].in_use,
                 s_renderers[2].in_use, s_renderers[3].in_use);
        return CELL_FONT_ERROR_INVALID_PARAMETER;
    }

    if (slot->renderer != 0xFFFFFFFF) {
        FONT_LOG("BindRenderer(font=0x%X, renderer@0x%X=%u): ja ligado a %u", FONT_EA(font), FONT_EA(renderer), rid, slot->renderer);
        return CELL_FONT_ERROR_RENDERER_ALREADY_BIND;
    }

    slot->renderer = rid;
    vm_write32(FONT_EA(font) + FONT_O_RENDERER, FONT_EA(renderer));   /* como a SDK: o ponteiro do renderer */
    FONT_LOG("BindRenderer(font=0x%X, renderer@0x%X=%u)", FONT_EA(font), FONT_EA(renderer), rid);
    return CELL_OK;
}

s32 cellFontUnbindRenderer(CellFont* font)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;

    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;

    slot->renderer = 0xFFFFFFFF;
    vm_write32(FONT_EA(font) + FONT_O_RENDERER, 0);
    return CELL_OK;
}

s32 cellFontSetScalePixel(CellFont* font, float w, float h)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;

    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;

    /* em pixel: ponto = pixel (72 dpi) */
    slot->pt_x = w;
    slot->pt_y = h;
    slot->dpi_h = 72;
    slot->dpi_v = 72;
    slot->scale_x = w;
    slot->scale_y = h;
    font_sync_scale(font, slot);

    return CELL_OK;
}

s32 cellFontSetEffectWeight(CellFont* font, float weight)
{
    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;
    slot->effect_weight = weight;
    vm_write_f32(FONT_EA(font) + FONT_O_EFFECTW, weight);
    return CELL_OK;
}

s32 cellFontSetEffectSlant(CellFont* font, float slant)
{
    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;
    slot->effect_slant = slant;
    vm_write_f32(FONT_EA(font) + FONT_O_EFFECTS, slant);
    return CELL_OK;
}

s32 cellFontGetHorizontalLayout(CellFont* font, CellFontHorizontalLayout* layout)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    if (!layout) return CELL_FONT_ERROR_INVALID_PARAMETER;

    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;

#if FONT_HAS_STB
    if (slot->stb_valid) {
        float scale = font_get_stb_sy(slot);     /* metricas verticais da fonte */
        int ascent, descent, lineGap;
        stbtt_GetFontVMetrics(&slot->stb_info, &ascent, &descent, &lineGap);
        float base = (float)ascent * scale;
        float line = (float)(ascent - descent + lineGap) * scale;
        float eff  = (float)(ascent - descent) * scale;
        vm_write_f32(FONT_EA(layout) + LAY_O_BASELINEY, base);
        vm_write_f32(FONT_EA(layout) + LAY_O_LINEHEIGHT, line);
        vm_write_f32(FONT_EA(layout) + LAY_O_EFFECTHEIGHT, eff);
        FONT_LOG("GetHorizontalLayout(font=0x%X, escala %.2f px) base=%.2f linha=%.2f efeito=%.2f",
                 FONT_EA(font), (double)scale, (double)base, (double)line, (double)eff);
        return CELL_OK;
    }
#endif

    /* Fallback: reasonable defaults based on scale */
    vm_write_f32(FONT_EA(layout) + LAY_O_BASELINEY,    slot->scale_y * 0.8f);
    vm_write_f32(FONT_EA(layout) + LAY_O_LINEHEIGHT,   slot->scale_y * 1.2f);
    vm_write_f32(FONT_EA(layout) + LAY_O_EFFECTHEIGHT, slot->scale_y);
    return CELL_OK;
}

/* Fills a HOST metrics struct. cellFontGetRenderCharGlyphMetrics is the
 * marshalling wrapper; cellFontRenderCharGlyphImage wants the host copy
 * anyway and would otherwise write the guest struct then read it back. */
static s32 font_metrics_host(CellFont* font, u32 code,
                             CellFontGlyphMetrics* metrics)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;

    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;

    memset(metrics, 0, sizeof(CellFontGlyphMetrics));

    /* Avanco vertical: a biblioteca real (FreeType) sintetiza 1 EM para fontes
     * sem metricas verticais. O BLUS31004 usa o v_advance DO GLIFO '\n' como
     * altura da linha (entrada do cache +0x14 -> funcao de layout 0x1B0F70:
     * linha = entrada[+0x14] * escala + espacamento); com v_advance = 0 as
     * linhas da descricao do menu caian umas sobre as outras (fix dia 75u). */
    const float v_adv = slot->scale_y;

#if FONT_HAS_STB
    if (slot->stb_valid) {
        const float sx = font_get_stb_sx(slot), sy = font_get_stb_sy(slot);
        int glyph = stbtt_FindGlyphIndex(&slot->stb_info, (int)code);
        if (glyph == 0) {
            /* Glyph not found -- return space-like metrics */
            metrics->h_advance = slot->scale_x * 0.5f;
            metrics->v_advance = v_adv;
            return CELL_OK;
        }

        int advanceWidth, leftSideBearing;
        stbtt_GetGlyphHMetrics(&slot->stb_info, glyph, &advanceWidth, &leftSideBearing);

        int x0, y0, x1, y1;
        stbtt_GetGlyphBitmapBox(&slot->stb_info, glyph, sx, sy, &x0, &y0, &x1, &y1);

        metrics->width       = (float)(x1 - x0);
        metrics->height      = (float)(y1 - y0);
        metrics->h_bearing_x = (float)leftSideBearing * sx;
        metrics->h_bearing_y = (float)(-y0);
        metrics->h_advance  = (float)advanceWidth * sx;
        metrics->v_bearing_x = (metrics->h_advance - metrics->width) * 0.5f;
        metrics->v_bearing_y = metrics->h_bearing_y;
        metrics->v_advance  = v_adv;

        return CELL_OK;
    }
#endif

    /* Fallback: monospace-like metrics */
    metrics->width       = slot->scale_x * 0.6f;
    metrics->height      = slot->scale_y * 0.8f;
    metrics->h_bearing_x = 0.0f;
    metrics->h_bearing_y = slot->scale_y * 0.7f;
    metrics->h_advance   = slot->scale_x * 0.6f;
    metrics->v_advance   = v_adv;

    return CELL_OK;
}

s32 cellFontGetRenderCharGlyphMetrics(CellFont* font, u32 code,
                                       CellFontGlyphMetrics* metrics)
{
    if (!metrics) return CELL_FONT_ERROR_INVALID_PARAMETER;
    CellFontGlyphMetrics h;
    s32 rc = font_metrics_host(font, code, &h);
    if (rc == (s32)CELL_OK) font_metrics_store(metrics, &h);
    return rc;
}

/* A mesma medida, na escala da propria fonte (aqui a fonte e o desenhista usam a mesma escala). [75x68] faltava: o jogo mede com ela as
 * letras dos numeros e recebia lixo da pilha. */
s32 cellFontGetCharGlyphMetrics(CellFont* font, u32 code, CellFontGlyphMetrics* metrics)
{
    return cellFontGetRenderCharGlyphMetrics(font, code, metrics);
}

s32 cellFontGetRenderCharGlyphMetricsVertical(CellFont* font, u32 code,
                                               CellFontGlyphMetrics* metrics)
{
    /* Vertical metrics: use horizontal metrics as base, swap axes */
    if (!metrics) return CELL_FONT_ERROR_INVALID_PARAMETER;
    CellFontGlyphMetrics h;
    s32 rc = font_metrics_host(font, code, &h);
    if (rc != (s32)CELL_OK) return rc;

    /* Swap horizontal/vertical bearings for vertical layout */
    float tmp;
    tmp = h.h_bearing_x; h.h_bearing_x = h.v_bearing_x; h.v_bearing_x = tmp;
    tmp = h.h_bearing_y; h.h_bearing_y = h.v_bearing_y; h.v_bearing_y = tmp;
    tmp = h.h_advance;   h.h_advance   = h.v_advance;   h.v_advance   = tmp;

    font_metrics_store(metrics, &h);
    return CELL_OK;
}

s32 cellFontRenderCharGlyphImage(CellFont* font, u32 code,
                                  CellFontRenderSurface* surface,
                                  float x, float y,
                                  CellFontGlyphMetrics* metrics,
                                  CellFontGlyphImage* image)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;

    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;

    /* Work from a host copy; hand the title its own if it asked. */
    CellFontGlyphMetrics hm;
    font_metrics_host(font, code, &hm);
    if (metrics) font_metrics_store(metrics, &hm);

    CellFontRenderSurface hs;
    font_surface_load(&hs, surface);
    u32 surf_ea = 0;
    if (surface) surf_ea = vm_read32(FONT_EA(surface) + SURF_O_BUFFER);
#if FONT_HAS_STB
    const int stb_ok = slot->stb_valid;
#else
    const int stb_ok = 0;
#endif
    FONT_LOG("RenderCharGlyphImage(font=0x%X, U+%04X, surf=0x%X %dx%d passo=%d px=%d buf=0x%X, x=%.1f y=%.1f) glifos_reais=%d",
             FONT_EA(font), code, FONT_EA(surface), hs.width, hs.height, hs.widthByte,
             hs.pixelSizeByte, surf_ea, (double)x, (double)y, stb_ok);

    /* FIX dia 75t: o jogo copia o glifo como 1 BYTE por pixel (laco 0x1AD280,
     * unico ponto de chamada do jogo) e so' le o descritor -- nunca interpreta
     * a superficie. Entao o glifo e' gravado compacto (linhas de "bw" bytes) a
     * partir do canto superior esquerdo da caixa em (x, y): o jogo passa 0,0
     * para todos os glifos e posiciona o quadrado pelas metricas. Antes o glifo
     * era lancado pela linha de base (y - h_bearing_y < 0) e caia fora da
     * superficie: nada era desenhado. A superficie (128x128x4 = 64 KB) serve
     * so' de rascunho. */
    int vazio = 1, bw = 1, bh = 1, stride = 1;
    const s32 cap = (hs.buffer && hs.widthByte > 0 && hs.height > 0)
                        ? hs.widthByte * hs.height : 0;
    const int dx = (int)x, dy = (int)y;
    u32 base = (dx >= 0 && dy >= 0) ? (u32)(dy * hs.width + dx) : 0;

#if FONT_HAS_STB
    if (slot->stb_valid && cap > 0) {
        const float sx = font_get_stb_sx(slot), sy = font_get_stb_sy(slot);
        int glyph = stbtt_FindGlyphIndex(&slot->stb_info, (int)code);
        if (glyph != 0) {
            int bx, by;
            u8* bitmap = stbtt_GetGlyphBitmap(&slot->stb_info, sx, sy,
                                               glyph, &bw, &bh, &bx, &by);
            if (bitmap && bw > 0 && bh > 0 && (s32)base + (s32)bw <= cap) {
                vazio = 0;
                stride = bw;
                for (int row = 0; row < bh; row++) {
                    const u32 off = base + (u32)(row * stride);
                    if ((s32)off + bw > cap) break;
                    memcpy(hs.buffer + off, bitmap + (size_t)row * bw, (size_t)bw);
                }
            }
            stbtt_FreeBitmap(bitmap, NULL);
        }
    }
#endif

    if (vazio) {
        /* Glifo sem desenho (espaco, codigo fora da fonte, fora da superficie):
         * um pixel transparente, para a textura do jogo nunca ficar 0x0. */
        if (cap > 0 && (s32)base < cap) hs.buffer[base] = 0;
        stride = bw = bh = 1;
    }

    if (image)
        font_image_store(image, (cap > 0) ? surf_ea + base : 0, stride, bw, bh);

    return CELL_OK;
}

s32 cellFontSetupRenderScalePixel(CellFont* font, float w, float h)
{
    return cellFontSetScalePixel(font, w, h);
}

/* ------------------------------------------------------------------------
 * Pontes para imports do BLUS31004 ausentes no modulo:
 *  - SetScalePoint: trata 1 pt como 1 px (escala 1:1; ajustar com a DPI
 *    real se o tamanho do texto divergir);
 *  - InitLibraryFreeTypeWithRevision: repassa para a inicializacao com
 *    revisao ja existente;
 *  - SetResolutionDpi: sem efeito, o modulo escala direto em pixel;
 *  - RenderSurfaceInit: preenche o descritor de superficie.
 * ---------------------------------------------------------------------- */
/* FIX dia 75n: a versao anterior delegava para cellFontInitializeWithRevision,
 * que devolve "ja inicializado" (o jogo chama as duas). Com o erro, o jogo
 * abortava a inicializacao da fonte: nada depois dos dois Init() no log. Na
 * SDK esta chamada cria uma biblioteca FreeType PROPRIA e devolve CELL_OK. */
s32 cellFontInitLibraryFreeTypeWithRevision(u32 revision, const CellFontConfig* config,
                                            CellFontLibrary* library)
{
    /* os handlers HLE recebem EA de convidado: gravar em big-endian */
    static u32 s_lib_next = 0;
    if (!s_font_initialized) {
        memset(s_fonts, 0, sizeof(s_fonts));
        memset(s_renderers, 0, sizeof(s_renderers));
        s_font_initialized = 1;
    }
    const u32 lib_id = ++s_lib_next;
    library = GUEST_PTR(library, CellFontLibrary*);
    if (library) vm_write32(FONT_EA(library), lib_id);
    FONT_LOG("InitLibraryFreeTypeWithRevision(rev=%u, config=0x%X) -> biblioteca %u",
             revision, FONT_EA(config), lib_id);
    return CELL_OK;
}

s32 cellFontSetScalePoint(CellFont* font, float w, float h)
{
    /* Ponto -> pixel: pt * dpi / 72 (72 dpi = 1:1). FIX dia 75n: guardava o
     * valor direto e ignorava o DPI que o jogo configura em seguida. */
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;
    slot->pt_x = w;
    slot->pt_y = h;
    font_apply_scale(slot);
    font_sync_scale(font, slot);
    FONT_LOG("SetScalePoint(font=0x%X, %.2f x %.2f pt, dpi %u/%u) -> %.2f x %.2f px",
             FONT_EA(font), (double)w, (double)h, slot->dpi_h, slot->dpi_v,
             (double)slot->scale_x, (double)slot->scale_y);
    return CELL_OK;
}

s32 cellFontSetResolutionDpi(CellFont* font, u32 dpi)
{
    if (!s_font_initialized) return CELL_FONT_ERROR_UNINITIALIZED;
    FontSlot* slot = font_get_slot(font);
    if (!slot) return CELL_FONT_ERROR_INVALID_PARAMETER;
    /* horizontal em [15:0], vertical em [31:16]. FIX dia 75o: o jogo passa 0
     * (nao define); metade em zero mantem o padrao (72 dpi = 1:1). Com o
     * zero a escala virava 0 e o texto nao teria tamanho. */
    if (dpi & 0xFFFFu)          slot->dpi_h = dpi & 0xFFFFu;
    if ((dpi >> 16) & 0xFFFFu)  slot->dpi_v = (dpi >> 16) & 0xFFFFu;
    font_apply_scale(slot);
    font_sync_scale(font, slot);
    FONT_LOG("SetResolutionDpi(font=0x%X, %u/%u)", FONT_EA(font), slot->dpi_h, slot->dpi_v);
    return CELL_OK;
}

s32 cellFontRenderSurfaceInit(CellFontRenderSurface* surface, void* buffer, u32 widthByte,
                              u32 pixelSizeByte, u32 width, u32 height)
{
    /* SEIS argumentos, conferidos no codigo do jogo (0x1ACB84): (superficie,
     * buffer, widthByte, pixelSizeByte, largura, altura) -- o buffer e' um
     * atlas de 64 KB que o jogo aloca logo antes (128x128x4). FIX dia 75o: a
     * assinatura antiga tinha 4 (superficie, widthByte, height, pixelSize); o
     * ponteiro do buffer era tomado como widthByte e a superficie ficava com
     * buffer NULL. Tudo no layout do CONVIDADO (ponteiro de 4 bytes, campos
     * big-endian). */
    u32 ea = FONT_EA(surface);
    if (!ea) return CELL_OK;
    vm_write32(ea + SURF_O_BUFFER,    FONT_EA(buffer));
    vm_write32(ea + SURF_O_WIDTHBYTE, widthByte);
    vm_write32(ea + SURF_O_PIXELSIZE, pixelSizeByte);
    vm_write32(ea + SURF_O_WIDTH,     width);
    vm_write32(ea + SURF_O_HEIGHT,    height);
    FONT_LOG("RenderSurfaceInit(surface=0x%X, buffer=0x%X, widthByte=%u, pixelSize=%u, %ux%u)",
             ea, FONT_EA(buffer), widthByte, pixelSizeByte, width, height);
    return CELL_OK;
}

/* ------------------------------------------------------------------------
 * Wrappers de CONTEXTO (FIX dia 75n). O despachante generico dos imports so'
 * repassa os registradores inteiros (gpr[3..10]); no ABI do PPU os argumentos
 * float viajam nos registradores de ponto flutuante (f1, f2, ...). Chamado
 * pelo caminho generico, cellFontSetScalePoint recebia lixo no tamanho e
 * cellFontRenderCharGlyphImage recebia lixo na posicao do glifo. Estes dois
 * sao registrados com ps3_hle_register_ctx (game/build_opt/ppu_hle_nids.cpp)
 * e leem eles mesmos o contexto: gpr[32] em +0, fpr[32] em +256 (layout de
 * runtime/ppu/ppu_context.h). Retorno em gpr[3], como o despachante faz.
 * ---------------------------------------------------------------------- */
typedef struct {
    u64    gpr[32];
    double fpr[32];
} FontHleCtx;

void cellFontSetScalePoint_hle(FontHleCtx* ctx)
{
    s32 rc = cellFontSetScalePoint((CellFont*)(uintptr_t)ctx->gpr[3],
                                   (float)ctx->fpr[1], (float)ctx->fpr[2]);
    ctx->gpr[3] = (u64)(s64)rc;
}

void cellFontRenderCharGlyphImage_hle(FontHleCtx* ctx)
{
    /* (font, code, surface, x, y, metrics, image). NO ABI DE IMPORT DO PS3 um
     * argumento float ocupa TAMBEM o registrador de uso geral da sua posicao
     * (alem de f1/f2): r3 font, r4 code, r5 surface, r6 = x, r7 = y, r8 metrics,
     * r9 image. FIX dia 75s: o wrapper lia metrics/image em r6/r7, que valem o
     * que sobrou das chamadas anteriores -- as metricas eram gravadas em cima
     * do no' sentinela do cache de glifos do jogo (0x110DE8C0 no boot 264:
     * "[ww-hle] 0x110DE8C0 <- 0x0 ..." logo depois do BindRenderer), e a
     * insercao seguinte entrava em loop (tela preta na abertura). */
    s32 rc = cellFontRenderCharGlyphImage((CellFont*)(uintptr_t)ctx->gpr[3], (u32)ctx->gpr[4],
                                          (CellFontRenderSurface*)(uintptr_t)ctx->gpr[5],
                                          (float)ctx->fpr[1], (float)ctx->fpr[2],
                                          (CellFontGlyphMetrics*)(uintptr_t)ctx->gpr[8],
                                          (CellFontGlyphImage*)(uintptr_t)ctx->gpr[9]);
    ctx->gpr[3] = (u64)(s64)rc;
}
