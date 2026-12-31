/* Traduz para GLSL 4.30 o HLSL que os decompiladores de shader do runtime escrevem.
 * Nao e' um tradutor geral: cobre so' o que rsx_vp_decompiler.c e rsx_fp_decompiler.c emitem. */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include "hlsl_glsl.h"

typedef struct { char* p; size_t n, cap; } Buf;
static void poe(Buf* b, const char* s, size_t n)
{
    if (b->n + n + 1 > b->cap) { b->cap = (b->n + n + 1) * 2 + 4096; b->p = (char*)realloc(b->p, b->cap); }
    memcpy(b->p + b->n, s, n); b->n += n; b->p[b->n] = 0;
}
static void diz(Buf* b, const char* s) { poe(b, s, strlen(s)); }
#define FMT(b, ...) do { char t_[512]; snprintf(t_, sizeof t_, __VA_ARGS__); diz(b, t_); } while (0)

typedef struct { char tipo[16], nome[32], sem[32]; } Membro;
typedef struct { Membro m[40]; int n; } Estrutura;
typedef struct { Estrutura vsin, vsout, psin, psout; int tem_psout; } Ctx;

static int ident(char c) { return isalnum((unsigned char)c) || c == '_'; }
static const char* pula(const char* s, const char* e)
{
    for (;;) {
        while (s < e && isspace((unsigned char)*s)) s++;
        if (e - s > 1 && s[0] == '/' && s[1] == '*') { const char* f = strstr(s + 2, "*/"); s = f ? f + 2 : e; continue; }
        if (e - s > 1 && s[0] == '/' && s[1] == '/') { while (s < e && *s != '\n') s++; continue; }
        return s;
    }
}
static const char* fecha(const char* s, const char* e)      /* s no abre; devolve depois do fecha */
{
    int d = 0;
    for (; s < e; s++) {
        if (*s == '(' || *s == '[' || *s == '{') d++;
        else if (*s == ')' || *s == ']' || *s == '}') { if (--d == 0) return s + 1; }
    }
    return e;
}
static int eh_tipo(const char* s, size_t n)
{
    static const char* T[] = { "float", "float2", "float3", "float4", "int", "int2", "int3", "int4", "uint", "uint2", "uint3", "uint4" };
    for (unsigned i = 0; i < sizeof T / sizeof *T; i++) if (strlen(T[i]) == n && !memcmp(T[i], s, n)) return 1;
    return 0;
}
/* "(tipo)" em s: devolve depois do ')' */
static const char* molde(const char* s, const char* e, const char** t, size_t* n)
{
    if (s >= e || *s != '(') return NULL;
    const char* a = pula(s + 1, e); const char* b = a;
    while (b < e && ident(*b)) b++;
    if (!eh_tipo(a, (size_t)(b - a))) return NULL;
    const char* c = pula(b, e);
    if (c >= e || *c != ')') return NULL;
    *t = a; *n = (size_t)(b - a); return c + 1;
}
static const char* operando(const char* s, const char* e)   /* fim do operando unario que comeca em s */
{
    const char* t; size_t n;
    s = pula(s, e);
    while (s < e && (*s == '-' || *s == '+' || *s == '!')) s = pula(s + 1, e);
    const char* c = molde(s, e, &t, &n);
    if (c) return operando(c, e);
    if (*s == '(') s = fecha(s, e);
    else if (isdigit((unsigned char)*s) || *s == '.') {
        while (s < e && (ident(*s) || *s == '.' || ((*s == '+' || *s == '-') && (s[-1] == 'e' || s[-1] == 'E')))) s++;
        return s;
    } else while (s < e && ident(*s)) s++;
    for (;;) {
        const char* q = pula(s, e);
        if (q < e && (*q == '(' || *q == '[')) s = fecha(q, e);
        else if (q < e && *q == '.' ) { s = q + 1; while (s < e && ident(*s)) s++; }
        else return s;
    }
}
/* operador de comparacao fora de parenteses em [s,e) */
static const char* compara(const char* s, const char* e, const char** nome, int* tam)
{
    for (int d = 0; s < e; s++) {
        if (*s == '(' || *s == '[') d++;
        else if (*s == ')' || *s == ']') d--;
        else if (!d) {
            if (*s == '?') return NULL;
            const int ig = s + 1 < e && s[1] == '=';
            if (*s == '<') { *nome = ig ? "nx_le" : "nx_lt"; *tam = 1 + ig; return s; }
            if (*s == '>') { *nome = ig ? "nx_ge" : "nx_gt"; *tam = 1 + ig; return s; }
            if ((*s == '=' || *s == '!') && ig) { *nome = *s == '=' ? "nx_eq" : "nx_ne"; *tam = 2; return s; }
        }
    }
    return NULL;
}
static void conv(Ctx* c, Buf* o, const char* s, const char* e);
static void compara_vetor(Ctx* c, Buf* o, const char* s, const char* e)    /* [s,e) = A op B, ou expressao comum */
{
    const char* nome; int tam; const char* op = compara(s, e, &nome, &tam);
    if (!op) { conv(c, o, s, e); return; }
    FMT(o, "%s(vec4(", nome); conv(c, o, s, op); diz(o, "),vec4("); conv(c, o, op + tam, e); diz(o, "))");
}
static const char* virgula(const char* s, const char* e)
{
    for (int d = 0; s < e; s++) {
        if (*s == '(' || *s == '[') d++;
        else if (*s == ')' || *s == ']') d--;
        else if (*s == ',' && !d) return s;
    }
    return e;
}
static void le_estrutura(Ctx* c, Buf* o, const char* nome, size_t nn, const char* s, const char* e)
{
    Estrutura* E = !strncmp(nome, "VSInput", nn) ? &c->vsin : !strncmp(nome, "VSOutput", nn) ? &c->vsout
                 : !strncmp(nome, "PSInput", nn) ? &c->psin : &c->psout;
    if (E == &c->psout) c->tem_psout = 1;
    E->n = 0;
    diz(o, "struct "); poe(o, nome, nn); diz(o, " {\n");
    while ((s = pula(s, e)) < e && E->n < 40) {
        if (*s == '#') { const char* f = strstr(s, "#endif"); s = f && f < e ? f + 6 : e; continue; }      /* tamanho de ponto: nao usado */
        Membro* m = &E->m[E->n++]; memset(m, 0, sizeof *m); int k;
        for (k = 0; s < e && ident(*s); s++) if (k < 15) m->tipo[k++] = *s;
        s = pula(s, e);
        for (k = 0; s < e && ident(*s); s++) if (k < 31) m->nome[k++] = *s;
        s = pula(s, e);
        if (s < e && *s == ':') { s = pula(s + 1, e); for (k = 0; s < e && ident(*s); s++) if (k < 31) m->sem[k++] = *s; }
        while (s < e && *s != ';') s++;
        s++;
        FMT(o, "    %s %s;\n", m->tipo, m->nome);
    }
    diz(o, "}");
}
static void conv(Ctx* c, Buf* o, const char* s, const char* e)
{
    while (s < e) {
        const char* t; size_t n;
        if (e - s > 1 && s[0] == '/' && (s[1] == '*' || s[1] == '/')) { s = pula(s, e); diz(o, "\n"); continue; }
        if (*s == '#') { const char* f = memchr(s, '\n', (size_t)(e - s)); f = f ? f : e;      /* linha do preprocessador */
            /* so' o corpo muda de nome: as macros usam parametros simples */
            poe(o, s, (size_t)(f - s)); s = f; continue; }
        if (*s == '[' && s + 1 < e && (!strncmp(s, "[unroll]", 8) || !strncmp(s, "[loop]", 6) || !strncmp(s, "[branch]", 8))) { s = strchr(s, ']') + 1; continue; }
        if (*s == '(' && (o->n == 0 || !ident(o->p[o->n - 1]))) {
            const char* a = molde(s, e, &t, &n);
            if (a) {
                a = pula(a, e); const char* f = operando(a, e);
                poe(o, t, n); diz(o, "(");
                if (*a == '(' && fecha(a, e) == f && n == 6 && !memcmp(t, "float4", 6)) compara_vetor(c, o, a + 1, f - 1);
                else conv(c, o, a, f);
                diz(o, ")"); s = f; continue;
            }
        }
        if (!ident(*s)) { poe(o, s++, 1); continue; }
        const char* f = s; while (f < e && ident(*f)) f++;
        n = (size_t)(f - s);
        if (isdigit((unsigned char)*s)) { poe(o, s, n); s = f; continue; }
#define EH(x) (n == sizeof x - 1 && !memcmp(s, x, n))
        if (EH("input")) { diz(o, "inp_"); s = f; continue; }
        if (EH("struct")) {
            const char* a = pula(f, e); const char* b = a; while (b < e && ident(*b)) b++;
            const char* k = pula(b, e); const char* z = fecha(k, e);
            le_estrutura(c, o, a, (size_t)(b - a), k + 1, z - 1); s = z; continue;
        }
        if (EH("cbuffer")) {
            const char* a = pula(f, e); const char* b = a; while (b < e && ident(*b)) b++;
            const char* r = strstr(b, "register(b"); const char* k = strchr(b, '{');
            FMT(o, "layout(std140, binding=%d) uniform %.*s ", r && r < k ? atoi(r + 10) : 0, (int)(b - a), a); s = k; continue;
        }
        if (EH("SamplerState")) { s = strchr(s, ';') + 1; continue; }
        if (EH("Texture2D") || EH("TextureCube") || EH("Texture3D")) {
            const char* tp = EH("Texture2D") ? "sampler2D" : EH("Texture3D") ? "sampler3D" : "samplerCube";
            const char* a = pula(f, e); const char* b = a; while (b < e && ident(*b)) b++;
            const char* z = strchr(b, ';'); const char* r = strstr(b, "register(t"); int reg = r && r < z ? atoi(r + 10) : 0;
            if (*b == '[') { int q = atoi(b + 1); for (int i = 0; i < q; i++) FMT(o, "layout(binding=%d) uniform %s %.*s%d;\n", reg + i, tp, (int)(b - a), a, i); }
            else FMT(o, "layout(binding=%d) uniform %s %.*s;", reg, tp, (int)(b - a), a);
            s = z + 1; continue;
        }
        if (EH("main")) {
            const char* p = fecha(pula(f, e), e);
            diz(o, "hlsl_main"); conv(c, o, f, p); s = pula(p, e);
            if (s < e && *s == ':') { s = pula(s + 1, e); while (s < e && ident(*s)) s++; }
            continue;
        }
        if (EH("any")) {
            const char* a = pula(f, e); const char* z = fecha(a, e);
            diz(o, "nx_any("); compara_vetor(c, o, a + 1, z - 1); diz(o, ")"); s = z; continue;
        }
        if ((n > 7 && !memcmp(s, "rsx_tex", 7)) || (n > 8 && !memcmp(s, "rsx_vtex", 8)) || EH("rsx_tex")) {
            char obj[48]; const char* q = f; int k = snprintf(obj, sizeof obj, "%.*s", (int)n, s);
            if (q < e && *q == '[') { snprintf(obj + k, sizeof obj - (size_t)k, "%d", atoi(q + 1)); q = strchr(q, ']') + 1; }
            if (q < e && *q == '.') {
                const char* mt = q + 1; const char* mf = mt; while (mf < e && ident(*mf)) mf++;
                const size_t mn = (size_t)(mf - mt); const char* a = pula(mf, e); const char* z = fecha(a, e); a++; z--;
#define MET(x) (mn == sizeof x - 1 && !memcmp(mt, x, mn))
                if (MET("GetDimensions")) {
                    const char* v = virgula(a, z);
                    FMT(o, "{ ivec2 nx_s = textureSize(%s, 0); %.*s = uint(nx_s.x); %.*s = uint(nx_s.y); }", obj, (int)(v - a), a, (int)(z - v - 1), v + 1);
                } else if (MET("Load")) { FMT(o, "nx_load(%s, ", obj); conv(c, o, a, z); diz(o, ")"); }
                else {
                    const char* v = virgula(a, z);
                    FMT(o, "%s(%s, ", MET("SampleLevel") ? "textureLod" : MET("SampleGrad") ? "textureGrad" : "texture", obj);
                    conv(c, o, v + 1, z); diz(o, ")");
                }
                s = z + 1; continue;
            }
            diz(o, obj); s = q; continue;
        }
        poe(o, s, n); s = f;
    }
}
static const char CABECA[] =
"#version 430 core\n"
"#extension GL_ARB_gpu_shader5 : enable\n"
"#define float2 vec2\n#define float3 vec3\n#define float4 vec4\n#define int2 ivec2\n#define int3 ivec3\n#define int4 ivec4\n"
"#define uint2 uvec2\n#define uint3 uvec3\n#define uint4 uvec4\n#define frac fract\n#define lerp mix\n#define ddx dFdx\n#define ddy dFdy\n"
"#define rsqrt inversesqrt\n#define asfloat uintBitsToFloat\n#define asuint floatBitsToUint\n#define saturate(x) clamp(x, 0.0, 1.0)\n"
"#define f32tof16(x) packHalf2x16(vec2(x, 0.0))\n#define f16tof32(x) unpackHalf2x16(x).x\n"
"vec4 nx_lt(vec4 a, vec4 b) { return vec4(lessThan(a, b)); }\nvec4 nx_le(vec4 a, vec4 b) { return vec4(lessThanEqual(a, b)); }\n"
"vec4 nx_gt(vec4 a, vec4 b) { return vec4(greaterThan(a, b)); }\nvec4 nx_ge(vec4 a, vec4 b) { return vec4(greaterThanEqual(a, b)); }\n"
"vec4 nx_eq(vec4 a, vec4 b) { return vec4(equal(a, b)); }\nvec4 nx_ne(vec4 a, vec4 b) { return vec4(notEqual(a, b)); }\n"
"bool nx_any(vec4 a) { return any(notEqual(a, vec4(0.0))); }\n"
"vec4 nx_nan0(vec4 v) { return mix(v, vec4(0.0), isnan(v)); }\n"
"float nx_sel(float p, float a, float b) { return p != 0.0 ? a : b; }\nvec2 nx_sel(vec2 p, vec2 a, vec2 b) { return mix(b, a, notEqual(p, vec2(0.0))); }\n"
"vec3 nx_sel(vec3 p, vec3 a, vec3 b) { return mix(b, a, notEqual(p, vec3(0.0))); }\nvec4 nx_sel(vec4 p, vec4 a, vec4 b) { return mix(b, a, notEqual(p, vec4(0.0))); }\n";
static const char SO_PS[] = "#define RSX_FRAGCOORD_W_IS_RCP 1\nvec4 nx_load(sampler2D t, ivec3 p) { return texelFetch(t, p.xy, p.z); }\n";

int nx_glsl_local;      /* 1: layout(location=N) nas variaveis entre estagios, para compilar cada shader sozinho (deko3d) */
static const char* lugar(const char* sem)
{
    static char b[40]; if (!nx_glsl_local) return "";
    const int n = !strncmp(sem, "COLOR", 5) ? atoi(sem + 5) & 1 : !strncmp(sem, "TEXCOORD", 8) ? 3 + atoi(sem + 8) : 2;
    snprintf(b, sizeof b, "layout(location=%d) ", n); return b;
}
char* nx_hlsl_glsl(const char* hlsl, int pixel, const signed char* slot, unsigned alvos)
{
    Ctx* c = (Ctx*)calloc(1, sizeof *c); Buf o = {0};
    diz(&o, CABECA); if (pixel) diz(&o, SO_PS);
    conv(c, &o, hlsl, hlsl + strlen(hlsl));
    diz(&o, "\n");
    if (!pixel) {
        Estrutura* I = &c->vsin; Estrutura* S = &c->vsout; int corte = 0;
        for (int i = 0; i < I->n; i++) if (!strncmp(I->m[i].sem, "ATTR", 4)) {
            const int a = atoi(I->m[i].sem + 4), l = slot ? slot[a] : a;
            if (l >= 0) FMT(&o, "layout(location=%d) in vec4 nx_a%d;\n", l, a);
        }
        for (int i = 0; i < S->n; i++) {
            if (!strncmp(S->m[i].sem, "SV_Clip", 7)) corte += !strcmp(S->m[i].tipo, "float4") ? 4 : !strcmp(S->m[i].tipo, "float3") ? 3 : !strcmp(S->m[i].tipo, "float2") ? 2 : 1;
            else if (strncmp(S->m[i].sem, "SV_", 3)) FMT(&o, "%sout %s nx_%s;\n", lugar(S->m[i].sem), S->m[i].tipo, S->m[i].sem);
        }
        if (corte) FMT(&o, "out float gl_ClipDistance[%d];\n", corte);
        diz(&o, "void main() {\n    VSInput i;\n");
        for (int i = 0; i < I->n; i++) {
            Membro* m = &I->m[i];
            if (!strcmp(m->sem, "SV_VertexID")) FMT(&o, "    i.%s = uint(gl_VertexID);\n", m->nome);
            else if (!strncmp(m->sem, "ATTR", 4)) { const int a = atoi(m->sem + 4); if (!slot || slot[a] >= 0) FMT(&o, "    i.%s = nx_a%d;\n", m->nome, a); else FMT(&o, "    i.%s = vec4(0.0, 0.0, 0.0, 1.0);\n", m->nome); }
        }
        diz(&o, "    VSOutput s = hlsl_main(i);\n"); corte = 0;
        for (int i = 0; i < S->n; i++) {
            Membro* m = &S->m[i];
            if (!strcmp(m->sem, "SV_Position")) FMT(&o, "    gl_Position = s.%s;\n", m->nome);
            else if (!strncmp(m->sem, "SV_Clip", 7)) { const int q = !strcmp(m->tipo, "float") ? 1 : atoi(m->tipo + 5); for (int k = 0; k < q; k++) FMT(&o, q > 1 ? "    gl_ClipDistance[%d] = s.%s.%c;\n" : "    gl_ClipDistance[%d] = s.%s;\n", corte++, m->nome, "xyzw"[k]); }
            else FMT(&o, "    nx_%s = s.%s;\n", m->sem, m->nome);
        }
        diz(&o, "}\n");
    } else {
        Estrutura* I = &c->psin;
        for (int i = 0; i < I->n; i++) if (strncmp(I->m[i].sem, "SV_", 3)) FMT(&o, "%sin %s nx_%s;\n", lugar(I->m[i].sem), I->m[i].tipo, I->m[i].sem);
        if (!c->tem_psout) diz(&o, "layout(location=0) out vec4 nx_o0;\n");
        else for (int i = 0; i < c->psout.n; i++) if (!strncasecmp(c->psout.m[i].sem, "SV_TARGET", 9)) FMT(&o, "layout(location=%d) out vec4 nx_o%d;\n", atoi(c->psout.m[i].sem + 9), atoi(c->psout.m[i].sem + 9));
        diz(&o, "void main() {\n    PSInput i;\n");
        for (int i = 0; i < I->n; i++) {
            Membro* m = &I->m[i];
            if (!strcasecmp(m->sem, "SV_POSITION")) FMT(&o, "    i.%s = gl_FragCoord;\n", m->nome);
            else if (!strcmp(m->sem, "SV_IsFrontFace")) FMT(&o, "    i.%s = gl_FrontFacing;\n", m->nome);
            else FMT(&o, "    i.%s = nx_%s;\n", m->nome, m->sem);
        }
        if (!c->tem_psout) diz(&o, "    nx_o0 = hlsl_main(i);\n");
        else {
            diz(&o, "    PSOutput s = hlsl_main(i);\n");
            for (int i = 0; i < c->psout.n; i++) {
                Membro* m = &c->psout.m[i];
                if (!strcmp(m->sem, "SV_Depth")) FMT(&o, "    gl_FragDepth = s.%s;\n", m->nome);
                else FMT(&o, "    nx_o%d = s.%s;\n", atoi(m->sem + 9), m->nome);
            }
        }
        diz(&o, "}\n");
    }
    (void)alvos; free(c);
    return o.p;
}
