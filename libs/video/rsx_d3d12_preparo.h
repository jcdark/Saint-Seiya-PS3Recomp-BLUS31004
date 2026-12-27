/* Preparo dos shaders (DIA 75sh2). Incluido so' por rsx_d3d12_backend.c, depois de vp_get_fp_pso.
 *
 * Os programas do jogo estao no disco em archive/adam_shader/{Ps,Vs}*.emz: cabecalho de 16 bytes ("#EMZ", tamanho
 * aberto em LE no byte 8, inicio em LE no byte 12), deflate sem cabecalho, e dentro CgBinaryProgram em big-endian.
 * Aqui cada um passa pelo mesmo gerador de HLSL dos desenhos; a chave do cache e' o HLSL, entao o jogo acha pronto.
 * Variante nao prevista (sombra diferente, cubo, coordenada em texels) continua sendo compilada na hora. */
typedef struct { const u8* uc; u32 len, bits, ctrl; u8 vs, sombra7; } prep_item;
#define PREP_MAX 4096
static prep_item s_prep[PREP_MAX];
static u32 s_prep_total;
static volatile LONG s_prep_prox, s_prep_feitos, s_prep_novos, s_prep_falhas, s_prep_ligado, s_prep_iniciado;
static double s_prep_t0;

static u32 prep_be(const u8* p) { return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3]; }
static u32 prep_le(const u8* p) { return ((u32)p[3] << 24) | ((u32)p[2] << 16) | ((u32)p[1] << 8) | p[0]; }

/* Abre um .emz inteiro; NULL se faltar ou nao conferir. A memoria fica com os itens ate' o fim do processo. */
static u8* prep_abrir(const char* nome, u32* tam)
{
    extern int stbi_zlib_decode_noheader_buffer(char*, int, const char*, int);
    const char* raiz = getenv("PS3_VFS_ROOT");
    extern char g_port_visual[512];             /* [75x22] o visual em uso pode trazer os seus (mesma regra de host_path) */
    char path[1200];
    FILE* f = NULL;
    if (g_port_visual[0] && snprintf(path, sizeof path, "%s/archive/adam_shader/%s", g_port_visual, nome) < (int)sizeof path) f = fopen(path, "rb");
    if (!f && (!raiz || snprintf(path, sizeof path, "%s/PS3_GAME/USRDIR/archive/adam_shader/%s", raiz, nome) >= (int)sizeof path)) return NULL;
    if (!f) f = fopen(path, "rb");
    if (!f) return NULL;
    u8 *z = NULL, *b = NULL;
    fseek(f, 0, SEEK_END); const long n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n > 16 && n < (16 << 20) && (z = (u8*)malloc((size_t)n)) && fread(z, 1, (size_t)n, f) == (size_t)n && !memcmp(z, "#EMZ", 4)) {
        const u32 t = prep_le(z + 8), ini = prep_le(z + 12);
        if (t > 32 && t < (64u << 20) && ini >= 16 && ini < (u32)n && (b = (u8*)malloc(t)) &&
            stbi_zlib_decode_noheader_buffer((char*)b, (int)t, (const char*)z + ini, (int)(n - (long)ini)) == (int)t) *tam = t;
        else { free(b); b = NULL; }
    }
    free(z); fclose(f);
    return b;
}

static void prep_por(const u8* uc, u32 len, u32 bits, u32 ctrl, int vs, int s7)
{
    if (s_prep_total >= PREP_MAX) { static int _n = 0; if (PS3_LOG_FIRST(_n, 1)) fprintf(stderr, "[PREP] lista cheia, resto fica para a hora do uso%c", 10); return; }
    prep_item* p = &s_prep[s_prep_total++];
    p->uc = uc; p->len = len; p->bits = bits; p->ctrl = ctrl; p->vs = (u8)vs; p->sombra7 = (u8)s7;
}

/* Lista os programas de um arquivo. raros: 0 = fragmento e desvios ja' vistos em jogo, 1 = os outros desvios. */
static void prep_listar(u8* b, u32 n, int raros)
{
    for (u32 o = 0; o + 32 <= n; o += 4) {
        const u32 perfil = prep_be(b + o), tot = prep_be(b + o + 8), prog = prep_be(b + o + 20), us = prep_be(b + o + 24), uo = prep_be(b + o + 28);
        if ((perfil != 0x1B5Bu && perfil != 0x1B5Cu) || prep_be(b + o + 4) != 6 || tot > n - o || us < 16 || (us & 15) || us >= tot || uo > tot - us) continue;
        u8* uc = b + o + uo;
        if (perfil == 0x1B5Cu) {
            if (raros || prog > tot - 22) continue;
            /* CgBinaryFragmentProgram: byte 19 = saida em h0, byte 20 = grava profundidade. */
            const u32 ctrl = (b[o + prog + 19] ? 0 : CELL_GCM_SHADER_CONTROL_32_BITS_EXPORTS) | (b[o + prog + 20] ? CELL_GCM_SHADER_CONTROL_DEPTH_EXPORT : 0);
            prep_por(uc, us, 0, ctrl, 0, 0);
            if (rsx_fp_texture_units(uc, us) & 0x80u) prep_por(uc, us, 0, ctrl, 0, 1);   /* unidade 7 = mapa de sombra */
            continue;
        }
        if (!raros)   /* o backend guarda o ucode de vertice em palavras do host */
            for (u32 i = 0; i < us; i += 4) { const u32 w = prep_be(uc + i); memcpy(uc + i, &w, 4); }
        u32 testados = 0;
        for (u32 i = 0; i < us; i += 16) {
            const u32 d1 = prep_le(uc + i + 4), d3 = prep_le(uc + i + 12), so = (d1 >> 27) & 31u;
            if (so == 0x11 || so == 0x12) testados |= 1u << ((d3 >> 23) & 31u);   /* BRB, CLB */
            if (d3 & 1u) break;
        }
        for (u32 s = testados;; s = (s - 1) & testados) {   /* toda combinacao dos bits testados */
            if (((s & ~0xB09u) != 0) == raros) prep_por(uc, us, s, 0, 1, 0);
            if (!s) break;
        }
    }
}

static DWORD WINAPI prep_thread(LPVOID arg)
{
    extern int rsx_vp_decompile(const uint8_t*, u32, char*, u32);
    extern void rsx_vp_set_branch_bits(u32);
    extern u32 rsx_vp_program_size_instrs(const u8*, u32);
    (void)arg;
    const size_t cap = RSX_FP_HLSL_BUFFER_SIZE > 262144 ? RSX_FP_HLSL_BUFFER_SIZE : 262144;
    char* hlsl = (char*)malloc(cap);
    if (!hlsl) return 0;
    for (;;) {
        while (!s_prep_ligado) Sleep(200);
        const LONG i = InterlockedIncrement(&s_prep_prox) - 1;
        if (i >= (LONG)s_prep_total) break;
        const prep_item* p = &s_prep[i];
        int n;
        if (p->vs) {
            const u32 ni = rsx_vp_program_size_instrs(p->uc, p->len);
            AcquireSRWLockExclusive(&s_dec_lock);
            rsx_vp_set_branch_bits(p->bits);
            n = rsx_vp_decompile(p->uc, ni ? ni * 16u : p->len, hlsl, 262144);
            ReleaseSRWLockExclusive(&s_dec_lock);
        } else {
            rsx_fp_shadow_desc sh[16]; static const u8 gm[16] = {0};
            memset(sh, 0, sizeof sh);
            if (p->sombra7) { sh[7].enabled = 1; sh[7].func = 4; sh[7].linear = 1; }   /* a unica vista em jogo */
            n = fp_hlsl(p->uc, p->len, p->ctrl, 0, sh, p->sombra7 ? 0x80u : 0, gm, 0, 0, 0, hlsl, RSX_FP_HLSL_BUFFER_SIZE);
        }
        ID3DBlob *b = NULL, *e = NULL; int hit = 0;
        if (n > 0 && SUCCEEDED(shc_obter(hlsl, "preparo", p->vs ? "vs_5_0" : "ps_5_0", &b, &e, &hit)) && b) { if (!hit) InterlockedIncrement(&s_prep_novos); }
        else InterlockedIncrement(&s_prep_falhas);
        if (b) b->lpVtbl->Release(b);
        if (e) e->lpVtbl->Release(e);
        if (InterlockedIncrement(&s_prep_feitos) == (LONG)s_prep_total)
            fprintf(stderr, "[PREP] fim: %u shaders, %ld compilados agora, %ld falhas, %.1f s%c", s_prep_total, s_prep_novos, s_prep_falhas, perf_now() - s_prep_t0, 10);
    }
    free(hlsl);
    return 0;
}

static DWORD WINAPI prep_principal(LPVOID arg)
{
    static const char* const nomes[4] = { "PsUserShader.emz", "PsBgShader.emz", "VsUserShader.emz", "VsBgShader.emz" };
    u8* b[4]; u32 n[4] = {0};
    (void)arg;
    s_prep_t0 = perf_now();
    for (int i = 0; i < 4; i++) { b[i] = prep_abrir(nomes[i], &n[i]); if (!b[i]) fprintf(stderr, "[PREP] %s nao abriu%c", nomes[i], 10); }
    for (int r = 0; r < 2; r++) for (int i = 0; i < 4; i++) if (b[i]) prep_listar(b[i], n[i], r);
    SYSTEM_INFO si; GetSystemInfo(&si);
    int t = (int)si.dwNumberOfProcessors / 4; if (t < 1) t = 1; if (t > 8) t = 8;
    fprintf(stderr, "[PREP] %u shaders, %d threads%c", s_prep_total, t, 10);
    for (int i = 0; i < t && s_prep_total; i++) {
        HANDLE h = CreateThread(NULL, 0, prep_thread, NULL, CREATE_SUSPENDED, NULL);
        if (h) { SetThreadPriority(h, THREAD_PRIORITY_LOWEST); ResumeThread(h); CloseHandle(h); }
    }
    return 0;
}

/* Liga ou pausa. Pausar deixa terminar so' o shader em curso de cada thread; ligar de novo continua dali. */
static void prep_ligar(int on)
{
    if (!shc_on()) on = 0;   /* sem cache em disco nao ha' onde guardar */
    InterlockedExchange(&s_prep_ligado, on);
    if (on && !InterlockedExchange(&s_prep_iniciado, 1)) {
        HANDLE h = CreateThread(NULL, 0, prep_principal, NULL, 0, NULL);
        if (h) CloseHandle(h); else InterlockedExchange(&s_prep_iniciado, 0);
    }
}

/* Texto da barra de titulo enquanto houver trabalho. */
static void prep_titulo(char* tb, size_t n)
{
    const LONG f = s_prep_feitos; const size_t k = strlen(tb);
    if (s_prep_ligado && s_prep_total && f < (LONG)s_prep_total && k < n)
        snprintf(tb + k, n - k, " | preparando shaders %ld/%u", f, s_prep_total);
}
