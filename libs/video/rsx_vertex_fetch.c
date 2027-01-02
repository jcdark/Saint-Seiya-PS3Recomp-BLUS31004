/*
 * ps3recomp - RSX guest vertex fetch (see rsx_vertex_fetch.h)
 */
#include "rsx_vertex_fetch.h"
#include "rsx_vertex_formats.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

float rsx_rd_bef(const u8* p)
{
    u32 w; memcpy(&w, p, 4);
    w = ((w >> 24) & 0xFFu) | ((w >> 8) & 0xFF00u) |
        ((w << 8) & 0xFF0000u) | ((w << 24) & 0xFF000000u);
    float f; memcpy(&f, &w, 4); return f;
}

float rsx_rd_half_be(const u8* p)
{
    u16 h = (u16)((p[0] << 8) | p[1]);
    u32 sgn = (h >> 15) & 1u, exp = (h >> 10) & 0x1Fu, man = h & 0x3FFu, f;
    if (exp == 0)        f = sgn << 31;
    else if (exp == 31)  f = (sgn << 31) | 0x7F800000u | (man << 13);
    else                 f = (sgn << 31) | ((exp - 15u + 127u) << 23) | (man << 13);
    float o; memcpy(&o, &f, 4); return o;
}

void rsx_fetch_attrib(const rsx_state* st, int idx, u32 vi, float out[4]);
/* [75x68] Plano de leitura de um lote: tipo, passo e endereco de cada atributo ligado ficam prontos, e cada vertice so' converte. Mesmos valores de
 * rsx_fetch_attrib, que segue atendendo os casos raros (divisor, meia precisao, normais compactadas, menos de 4 bytes). */
#if defined(__x86_64__) || defined(_M_X64)
#include <smmintrin.h>
extern u32 cellGcmResolveIO(u32 offset);
#define VF_SSE __attribute__((target("sse4.1")))
VF_SSE void rsx_plano_prepara(const rsx_state* st, const int* en, int nen, rsx_plano* pl)
{
    static int on = -1; if (on < 0) { const char* e = getenv("RSX_PLANO"); on = !(e && *e == '0'); }
    for (int i = 0; i < nen; i++) {
        const rsx_vertex_attrib* a = &st->vertex_attribs[en[i]]; rsx_plano* p = &pl[i]; u32 n = a->size ? a->size : 4; if (n > 4) n = 4;
        p->off = a->offset & 0x7FFFFFFFu; p->passo = a->stride; p->principal = (a->offset & 0x80000000u) != 0; p->pag = 0xFFFFFFFFu; p->idx = en[i]; p->base = 0; p->modo = 0;
        if (on && vm_base && rsx_vertex_freq_plain(a->frequency, (st->frequency_divider_op >> en[i]) & 1u)) {
            if (a->type == 2) p->modo = n;                                                       /* 1 a 4: float */
            else if (n == 4 && (a->type == 4 || a->type == 7)) p->modo = a->type == 4 ? 5 : 6;   /* bytes, 0..1 ou inteiros */
            else if (n == 4 && (a->type == 1 || a->type == 5)) p->modo = a->type == 1 ? 7 : 8;   /* 16 bits, -1..1 ou inteiros */
        }
        for (u32 k = 0; k < 4; k++) { p->fixo[k] = k < n && p->modo ? 0.0f : st->vertex_data4f[en[i]][k]; }
        if (!p->principal && p->modo) p->base = vm_base + cellGcmResolveLocated(1, 0);
    }
}
VF_SSE void rsx_plano_le(const rsx_state* st, rsx_plano* pl, int nen, u32 vi, float* saida /* 16 x 4 */)
{
    const __m128i sw4 = _mm_set_epi8(12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3), sw2 = _mm_set_epi8(-1, -1, -1, -1, -1, -1, -1, -1, 6, 7, 4, 5, 2, 3, 0, 1);
    for (int i = 0; i < nen; i++) {
        rsx_plano* p = &pl[i]; float* o = saida + p->idx * 4; const u8* q; __m128i x; __m128 f;
        if (!p->modo) { rsx_fetch_attrib(st, p->idx, vi, o); continue; }
        const u32 off = p->off + vi * p->passo;
        if (!p->principal) q = vm_base + (u32)((u32)(p->base - vm_base) + off);
        else {
            if ((off >> 20) != p->pag) { const u32 e = cellGcmResolveIO(off & ~0xFFFFFu); if (!e) { rsx_fetch_attrib(st, p->idx, vi, o); continue; } p->pag = off >> 20; p->base = vm_base + e; }
            q = p->base + (off & 0xFFFFFu);
        }
        switch (p->modo) {
        case 4: f = _mm_castsi128_ps(_mm_shuffle_epi8(_mm_loadu_si128((const __m128i*)q), sw4)); break;
        case 3: x = _mm_insert_epi32(_mm_loadl_epi64((const __m128i*)q), *(const int*)(q + 8), 2); f = _mm_or_ps(_mm_castsi128_ps(_mm_shuffle_epi8(x, sw4)), _mm_loadu_ps(p->fixo)); break;
        case 2: f = _mm_or_ps(_mm_castsi128_ps(_mm_shuffle_epi8(_mm_loadl_epi64((const __m128i*)q), sw4)), _mm_loadu_ps(p->fixo)); break;
        case 1: f = _mm_or_ps(_mm_castsi128_ps(_mm_shuffle_epi8(_mm_cvtsi32_si128(*(const int*)q), sw4)), _mm_loadu_ps(p->fixo)); break;
        case 5: f = _mm_div_ps(_mm_cvtepi32_ps(_mm_cvtepu8_epi32(_mm_cvtsi32_si128(*(const int*)q))), _mm_set1_ps(255.0f)); break;
        case 6: f = _mm_cvtepi32_ps(_mm_cvtepu8_epi32(_mm_cvtsi32_si128(*(const int*)q))); break;
        default: f = _mm_cvtepi32_ps(_mm_cvtepi16_epi32(_mm_shuffle_epi8(_mm_loadl_epi64((const __m128i*)q), sw2))); if (p->modo == 7) f = _mm_div_ps(f, _mm_set1_ps(32767.0f)); break;
        }
        _mm_storeu_ps(o, f);
    }
}
#else
void rsx_plano_prepara(const rsx_state* st, const int* en, int nen, rsx_plano* pl) { (void)st; for (int i = 0; i < nen; i++) pl[i].idx = en[i]; }
void rsx_plano_le(const rsx_state* st, rsx_plano* pl, int nen, u32 vi, float* saida) { for (int i = 0; i < nen; i++) rsx_fetch_attrib(st, pl[i].idx, vi, saida + pl[i].idx * 4); }
#endif

void rsx_fetch_attrib(const rsx_state* st, int idx, u32 vi, float out[4])
{
    /* A disabled attribute array feeds the CONSTANT vertex attribute register
     * (NV4097_SET_VERTEX_DATA4F_M), not zero -- same rule as glColor4f with
     * the colour array off. Defaulting these to black multiplied Rubber
     * Ducky's duck texture away in the fragment program. Components the array
     * does not supply (size < 4) keep the register's value too. */
    out[0] = st->vertex_data4f[idx][0];
    out[1] = st->vertex_data4f[idx][1];
    out[2] = st->vertex_data4f[idx][2];
    out[3] = st->vertex_data4f[idx][3];

    const rsx_vertex_attrib* a = &st->vertex_attribs[idx];
    if (!a->enabled || a->stride == 0 || !vm_base) return;

    /* Vertex frequency divisor (instancing). An ordinary array
     * (rsx_vertex_freq_plain: freq 0, or 1 with DIVIDE) is per-vertex.
     * Otherwise the element index is either vertex/freq (DIVIDE: per-instance
     * data advances once per freq verts) or vertex%freq (MODULO: a mesh
     * repeats every freq verts). NV4097_SET_FREQUENCY_DIVIDER_OPERATION's
     * per-attribute bit selects MODULO. DeferredShading's cube rings need
     * this: the shared cube mesh is MODULO, the per-instance transform in
     * attrib9 is DIVIDE -- without it attrib9 advanced every vertex and the
     * instanced cubes drew with garbage transforms (only the baseplate,
     * which isn't instanced, survived). */
    u32 ei = vi;
    if (!rsx_vertex_freq_plain(a->frequency,
                               (st->frequency_divider_op >> idx) & 1u)) {
        static int nofreq = -1;                 /* VP_NOFREQ: instancing kill-switch */
        if (nofreq < 0) nofreq = getenv("VP_NOFREQ") ? 1 : 0;
        if (!nofreq)
            ei = (st->frequency_divider_op & (1u << idx))
                     ? (vi % a->frequency)      /* MODULO: repeat mesh */
                     : (vi / a->frequency);     /* DIVIDE: per-instance */
    }

    /* Bit 31 of the vertex-array OFFSET selects the context DMA: 0 = LOCAL
     * (VRAM), 1 = MAIN (IO-mapped system memory). Resolve LOCAL as local --
     * routing it through cellGcmResolveOffset lets the IO table win for any
     * offset whose page the IO region also covers. One title's vertex arrays
     * sit at offsets like 0x4480, shadowed by its 1MB IO window at 0x11100000:
     * the array was uploaded to VRAM 0xC0004480 but resolved to main
     * 0x11104480, which is empty -- so every INDEXED mesh fetched zeros and
     * collapsed to the origin, while non-indexed geometry whose arrays lie
     * outside the shadowed pages drew fine. */
    u32 off = (a->offset & 0x7FFFFFFFu) + ei * a->stride;
    const u8* p = vm_base + ((a->offset & 0x80000000u)
        ? cellGcmResolveLocated(0, off)   /* MAIN:  IO offset table          */
        : cellGcmResolveLocated(1, off)); /* LOCAL: VRAM, never the IO table */

    u32 n = a->size ? a->size : 4; if (n > 4) n = 4;
    switch (a->type) {
    case 2: /* CELL_GCM_VERTEX_F: float32 BE */
        for (u32 k = 0; k < n; k++) out[k] = rsx_rd_bef(p + k * 4);
        break;
    case 3: /* SF: half float BE */
        for (u32 k = 0; k < n; k++) out[k] = rsx_rd_half_be(p + k * 2);
        break;
    case 4: /* UB: u8 normalized [0,1] */
        for (u32 k = 0; k < n; k++) out[k] = p[k] / 255.0f;
        break;
    case 1: /* S1: s16 normalized [-1,1] */
        for (u32 k = 0; k < n; k++) {
            s16 s = (s16)((p[k*2] << 8) | p[k*2+1]);
            out[k] = (float)s / 32767.0f;
        }
        break;
    case 5: /* S32K: s16 integer */
        for (u32 k = 0; k < n; k++)
            out[k] = (float)(s16)((p[k*2] << 8) | p[k*2+1]);
        break;
    case 6: /* CMP: one big-endian word, x and y signed 11 bits, z signed 10,
             * normalized. It fell to the float default, so a mesh with
             * compressed normals was lit from garbage. Same decode as
             * rsx_vertex_compact.c and rsx_live_draw.c. */
        {
            const u32 w = ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3];
            s32 x = (s32)(w & 0x7FF);          if (x & 0x400) x -= 0x800;
            s32 y = (s32)((w >> 11) & 0x7FF); if (y & 0x400) y -= 0x800;
            s32 z = (s32)((w >> 22) & 0x3FF); if (z & 0x200) z -= 0x400;
            out[0] = (float)x / 1023.0f;
            out[1] = (float)y / 1023.0f;
            out[2] = (float)z / 511.0f;
            out[3] = 1.0f;
            n = 4;
        }
        break;
    case 7: /* UB256: u8 unnormalized */
        for (u32 k = 0; k < n; k++) out[k] = (float)p[k];
        break;
    default:
        { static int t = -1; if (t < 0) t = getenv("VTX_TYPEDBG") ? 1 : 0;
          if (t) { static u32 seen = 0;
              if (!(seen & (1u << (a->type & 31)))) { seen |= 1u << (a->type & 31);
                  fprintf(stderr, "[VTXTYPE] UNHANDLED type=%u attr=%d size=%u stride=%u\n",
                          a->type, idx, a->size, a->stride); } } }
        for (u32 k = 0; k < n; k++) out[k] = rsx_rd_bef(p + k * 4);
        break;
    }

    /* When an attribute array is enabled with fewer than 4 components,
     * missing components expand according to standard graphics hardware rules:
     * missing y,z = 0.0, missing w = 1.0. A game may clear the constant
     * register vertex_data4f to all zeros; leaving w=0 on a 3-component position
     * array drops translation in the vertex shader and produces clip-space w=0,
     * which causes the hardware clipper to discard every vertex. */
    if (n < 4) out[3] = 1.0f;
    if (n < 3) out[2] = 0.0f;
    if (n < 2) out[1] = 0.0f;
}
