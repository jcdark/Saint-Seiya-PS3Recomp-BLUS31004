/* [75x8] Opcoes escolhidas na barra da janela (rsx_d3d12_backend.c), gravadas em
 * port_opcoes.ini na pasta corrente, a mesma de ./gamedata. */
#ifndef PORT_OPCOES_H
#define PORT_OPCOES_H
#include <stdio.h>
#include <string.h>

#ifdef _WIN32
#include <math.h>
#include <time.h>

#define SAV_TAM  156312
#define SAV_TAB  0xD0      /* 26 registros de 0x64: id e o estado de 6 trajes, u32 big-endian */
#define SAV_BITS 0xBFC     /* avisos de "liberado" ja' ganhos, um bit por item */
#define SAV_FASE 0x249F0   /* 0x4C por fase: +0 id, +4 estado (3 = concluida), +0x3C nota */
#define SAV_AJU  0x94      /* brilho, legendas de filme, informacoes, posicao e volumes: 36 bytes */
#define LIB_TROFEUS 6      /* grupos: 0 personagens e trajes, 1 sagas, 2 dificuldades, 3 golpes, 4 galeria, 5 fases, 6 trofeus */

/* Liga o bit i (palavras u32 big-endian). 1 = estava desligado. */
static int lib_liga(unsigned char* d, int base, int i)
{
    unsigned char* b = d + base + (i >> 5) * 4 + 3 - ((i & 31) >> 3);
    const unsigned char m = (unsigned char)(1u << (i & 7));
    if (*b & m) return 0;
    *b |= m;
    return 1;
}

/* O arquivo (ou a memoria do jogo, que tem o mesmo desenho) e' o esperado? */
static int lib_valido(const unsigned char* d)
{
    for (int i = 0; i < 26 * 7; i++) {
        const unsigned char* p = d + SAV_TAB + (i / 7) * 0x64 + (i % 7) * 4;
        if (p[0] | p[1] | p[2] || p[3] > (i % 7 ? 3 : 0x44)) return 0;
    }
    for (int i = 0; i <= 0x1C; i++) {
        const unsigned char* p = d + SAV_FASE + i * 0x4C;
        if (p[0] | p[1] | p[2] | p[4] | p[5] | p[6] || p[3] != i || p[7] > 3) return 0;
    }
    return 1;
}

/* Libera um grupo do save em `d` como o jogo faria, sem tocar em DLC. Devolve quantos itens mudaram. */
static int lib_grupo(unsigned char* d, int g)
{
    static const signed char ITEM[][16] = {      /* bits de SAV_BITS; -1 fecha */
        { 38, 39, 40, 41, 42, 43, 44, 45, 47, 49, 52, 53, 54, 55, -1 }, { 31, 32, 33, 34, 35, -1 },
        { 36, 37, -1 }, { 46, 48, 50, 51, -1 }, { 56, 57, 58, -1 }, { -1 } };
    static const short FORA[4][24] = {           /* Galeria: titulos e itens de DLC */
        { 0, 230, 267, 276, -1 }, { 0, 55, 59, 60, 61, 62, 63, 64, 77, 95, 96, 97, 110, 111, 112, 113, 114, -1 },
        { 3, 4, 5, 6, 7, 11, 12, 16, 17, 21, 22, 26, 27, 30, 40, 47, 48, 49, -1 }, { 42, 51, 52, 53, 54, 68, -1 } };
    static const int GAL[4][3] = { { 0x261F0, 0x26218, 279 }, { 0x26240, 0x26250, 115 }, { 0x26260, 0x26270, 50 }, { 0x26280, 0x2628C, 70 } };
    int n = 0;
    for (const signed char* i = ITEM[g]; *i >= 0; i++) n += lib_liga(d, SAV_BITS, *i);
    if (g == 0) for (int i = 0; i < 26 * 6; i++) {
        unsigned char* p = d + SAV_TAB + (i / 6) * 0x64 + (i % 6) * 4 + 7;
        if (*p == 2) { *p = 1; n++; }            /* 0 = nao existe, 3 = DLC sem licenca */
    }
    if (g == 2) for (int b = 5; b <= 8; b++) n += lib_liga(d, 0xC18, b);
    if (g == 4) for (int k = 0; k < 4; k++) for (int i = 0; i < GAL[k][2]; i++) {
        const short* f = FORA[k];
        while (*f >= 0 && *f != i) f++;
        const unsigned char* visto = d + GAL[k][0] + (i >> 5) * 4 + 3 - ((i & 31) >> 3);
        if (*f < 0 && !(*visto >> (i & 7) & 1)) n += lib_liga(d, GAL[k][1], i);    /* entra como "novo" */
    }
    if (g == 5) for (int i = 0; i <= 0x1C; i++) {
        unsigned char* p = d + SAV_FASE + i * 0x4C;
        if (p[7] < 3) { p[7] = 3; p[0x3F] = 3; n++; }    /* nota baixa e pontos 0: 0 seria a melhor nota, e jogar de verdade substitui */
    }
    return n;
}

/* 50 trofeus no arquivo local do port, formato de sceNpTrophy.c; os ja' ganhos ficam com a data deles.
 * copia NULL = so' conta os que faltam. Devolve quantos faltavam, ou -1. */
static int lib_trofeus(const char* arq, const char* copia)
{
    unsigned long long q[50];
    char ln[256], novo[1100];
    int tem[50] = { 0 }, falta = 0, ok = 0;
    FILE* f = fopen(arq, "r");
    if (f) {
        while (fgets(ln, sizeof ln, f)) {
            unsigned id; unsigned long long ts = 0;
            const char* a = strstr(ln, "\"id\":"); const char* b = strstr(ln, "\"timestamp\":");
            if (strstr(ln, "\"trophies\"")) ok = 1;
            if (a && sscanf(a, "\"id\": %u", &id) == 1) {
                if (id >= 50) { fclose(f); return -1; }
                if (b) sscanf(b, "\"timestamp\": %llu", &ts);
                tem[id] = 1; q[id] = ts;
            }
        }
        fclose(f);
        if (!ok) return -1;
    }
    for (int i = 0; i < 50; i++) if (!tem[i]) { falta++; q[i] = (unsigned long long)time(NULL); }
    if (!copia || !falta) return falta;
    if (ok && !CopyFileA(arq, copia, TRUE)) return -1;
    snprintf(novo, sizeof novo, "%s.novo", arq);
    if (!(f = fopen(novo, "w"))) return -1;
    fprintf(f, "{\n  \"trophies\": [");
    for (int i = 0; i < 50; i++) fprintf(f, "%s\n    { \"id\": %d, \"timestamp\": %llu }", i ? "," : "", i, q[i]);
    fprintf(f, "\n  ]\n}\n");
    ok = !ferror(f);
    if (fclose(f) || !ok) return -1;
    return MoveFileExA(novo, arq, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) ? falta : -1;
}

static int lib_ajustes_ok(const unsigned char* a)
{
    float v[4];
    const int em[4] = { 0, 0x18, 0x1C, 0x20 };             /* brilho 0 a 100; volumes 0 a 1 */
    for (int i = 0; i < 4; i++) {
        const unsigned char* p = a + em[i];
        const unsigned u = (unsigned)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3];
        memcpy(&v[i], &u, 4);
        if (!isfinite(v[i]) || v[i] < 0 || v[i] > (i ? 1.0f : 100.0f)) return 0;
    }
    return a[4] <= 1 && a[5] <= 1;
}

/* Grupos 0 a 5 e, se nao for NULL, os 36 bytes de ajustes. Copia o save para `copia` antes de liberar.
 * Devolve quantos itens mudaram, ou -1 sem ter mexido no save. */
static int lib_save(const char* save, const char* copia, int grupos, const unsigned char* aj)
{
    static unsigned char d[SAV_TAM + 1];
    char novo[1100];
    int mudou = 0, grava = 0;
    FILE* f = fopen(save, "rb");
    if (!f) return -1;
    size_t n = fread(d, 1, sizeof d, f);
    fclose(f);
    if (n != SAV_TAM || memcmp(d, "#SAV", 4) || !lib_valido(d)) return -1;
    for (int g = 0; g < LIB_TROFEUS; g++) if (grupos >> g & 1) mudou += lib_grupo(d, g);
    if (mudou && !CopyFileA(save, copia, TRUE)) return -1;  /* TRUE: nunca sobrescrever uma copia */
    grava = mudou;
    if (aj && lib_ajustes_ok(aj) && memcmp(d + SAV_AJU, aj, 36)) { memcpy(d + SAV_AJU, aj, 36); grava = 1; }
    if (!grava) return 0;
    /* fora da pasta do save: o jogo lista os arquivos dela */
    snprintf(novo, sizeof novo, "%s.novo", copia);
    if (!(f = fopen(novo, "wb"))) return -1;
    n = fwrite(d, 1, SAV_TAM, f);
    if (fclose(f) || n != SAV_TAM) return -1;
    return MoveFileExA(novo, save, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) ? mudou : -1;
}

#define PORT_INI ".\\port_opcoes.ini"

static const char* lib_raiz(void)
{
    const char* r = getenv("PS3_GAMEDATA_ROOT");
    return r && *r ? r : "./gamedata";
}

/* Grupos que ainda tem algo bloqueado, um bit por grupo. mem = imagem do save na memoria do jogo; nao e' alterada. */
extern "C" int port_liberar_falta(const unsigned char* mem)
{
    static unsigned char d[SAV_TAM];
    char t[1024];
    int m = 0;
    memcpy(d, mem, SAV_TAM);
    if (lib_valido(d)) for (int g = 0; g < LIB_TROFEUS; g++) if (lib_grupo(d, g)) m |= 1 << g;
    snprintf(t, sizeof t, "%s/trophies/NPWR03500.json", lib_raiz());
    if (lib_trofeus(t, NULL) > 0) m |= 1 << LIB_TROFEUS;
    fprintf(stderr, "[OPCOES] liberar: grupos com algo bloqueado 0x%02X\n", m);
    return m;
}

/* Pedido feito na tela Liberar Conteudo; aplicado na proxima abertura. */
extern "C" void port_liberar_pedir(int grupos)
{
    char v[8];
    snprintf(v, sizeof v, "%d", grupos);
    const BOOL ok = WritePrivateProfileStringA("port", "liberar", v, PORT_INI);
    fprintf(stderr, "[OPCOES] liberar pedido 0x%02X%s\n", grupos, ok ? "" : " (NAO GRAVADO)");
}

/* Ajustes de Tela e Som em uso, para nao se perderem no reinicio: o jogo so' salva ao sair de Opcoes. */
extern "C" void port_ajustes_guardar(const unsigned char* a)
{
    char v[73];
    for (int i = 0; i < 36; i++) snprintf(v + i * 2, 3, "%02x", a[i]);
    if (!WritePrivateProfileStringA("port", "ajustes", v, PORT_INI)) fprintf(stderr, "[OPCOES] ajustes NAO GRAVADOS\n");
}

/* Pedidos feitos nos menus: aplicados aqui, antes de o jogo abrir o save. */
static void aplicar_pedidos_save(void)
{
    char save[1024], trof[1024], copia[1024], ct[1024], msg[1400], h[80];
    unsigned char aj[36];
    const int barra = GetPrivateProfileIntA("port", "liberar_personagens", 0, PORT_INI) != 0;      /* item Personagens da barra */
    const int m = (GetPrivateProfileIntA("port", "liberar", 0, PORT_INI) & 0x7F) | barra;
    int com_aj = GetPrivateProfileStringA("port", "ajustes", "", h, sizeof h, PORT_INI) == 72;
    for (int i = 0; com_aj && i < 36; i++) { unsigned x; com_aj = sscanf(h + i * 2, "%2x", &x) == 1; aj[i] = (unsigned char)x; }
    if (!m && !com_aj) return;
    WritePrivateProfileStringA("port", "liberar_personagens", NULL, PORT_INI);
    WritePrivateProfileStringA("port", "liberar", NULL, PORT_INI);
    WritePrivateProfileStringA("port", "ajustes", NULL, PORT_INI);
    SYSTEMTIME t;
    GetLocalTime(&t);
    snprintf(save, sizeof save, "%s/dev_hdd0/home/00000001/savedata/BLES00000-SAVEDATA0/SAVEDATA", lib_raiz());
    snprintf(trof, sizeof trof, "%s/trophies/NPWR03500.json", lib_raiz());
    snprintf(copia, sizeof copia, "%s/SAVEDATA_antes_%04d%02d%02d_%02d%02d%02d.bak", lib_raiz(),
             t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
    snprintf(ct, sizeof ct, "%s/TROFEUS_antes_%04d%02d%02d_%02d%02d%02d.bak", lib_raiz(),
             t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
    const int n = lib_save(save, copia, m, com_aj ? aj : NULL);
    const int nt = m >> LIB_TROFEUS & 1 ? lib_trofeus(trof, ct) : 0;
    fprintf(stderr, "[OPCOES] save: grupos 0x%02X, %d itens, ajustes %d (copia: %s); trofeus: %d (copia: %s)\n", m, n, com_aj, copia, nt, ct);
    const int ruim = ((m & 0x3F) && n < 0) || nt < 0;
    if (!ruim && !barra) return;
    if (ruim) snprintf(msg, sizeof msg, "Nao foi possivel liberar %s: arquivo ausente ou diferente do esperado. Ele nao foi alterado.",
                       nt < 0 ? "os trofeus" : "o conteudo do save");
    else if (!n) snprintf(msg, sizeof msg, "Os personagens que nao sao DLC ja estavam liberados.");
    else snprintf(msg, sizeof msg, "Personagens liberados.\nCopia do save anterior:\n%s", copia);
    MessageBoxA(NULL, msg, "Liberar", MB_OK | MB_SETFOREGROUND | (ruim ? MB_ICONWARNING : MB_ICONINFORMATION));
}
#endif

/* Indice de idioma do jogo (1 EN, 2 FR, 3 ES, 4 PT, 5 IT), ou -1 = automatico.
 * Chamada por func_0026C5F0 (lift). */
extern "C" int port_idioma_jogo(void)
{
#ifdef _WIN32
    const int i = (int)GetPrivateProfileIntA("port", "idioma", 0, PORT_INI);
    if (i >= 1 && i <= 5) { fprintf(stderr, "[OPCOES] idioma %d\n", i); return i; }
#endif
    return -1;
}

/* [75x10] Escolha feita no menu do jogo (lift). */
extern "C" void port_idioma_salvar(int idioma)
{
#ifdef _WIN32
    const char v[2] = { (char)('0' + idioma), 0 };
    const BOOL ok = WritePrivateProfileStringA("port", "idioma", v, PORT_INI);
    fprintf(stderr, "[OPCOES] idioma %d escolhido no menu%s\n", idioma, ok ? "" : " (NAO GRAVADO)");
#endif
}

/* [75x11] Chamada uma vez no boot (func_00020300). 1 = audio=1 e o pacote da dublagem existe.
 * PS3_PTBR_DIR troca a pasta; o padrao e' relativo a game/build_opt. */
extern "C" char g_port_ptbr[512];
extern "C" int port_audio_ler(void);
extern "C" int port_ptbr_ligar(void)
{
    if (!port_audio_ler()) return 0;
    const char* dir = getenv("PS3_PTBR_DIR");
    if (!dir || !*dir) dir = "../../../../dublagem/ptbr";
    char p[600], m[4] = "";
    snprintf(p, sizeof p, "%s/patch_data.cpk", dir);
    FILE* f = fopen(p, "rb");
    const bool ok = f && fread(m, 1, 4, f) == 4 && !memcmp(m, "CPK ", 4);
    if (f) fclose(f);
    if (ok) snprintf(g_port_ptbr, sizeof g_port_ptbr, "%s", dir);
    fprintf(stderr, "[OPCOES] audio pt-BR: %s%s\n", p, ok ? "" : " ausente ou invalido; segue em japones");
    return ok;
}

/* [75x14] Desenho dos botoes: 0 = PS3, 1 = Xbox. Para um controle novo, acrescente o nome aqui e o item no menu.
 * Chamada uma vez no boot, antes de o jogo abrir arquivos. */
extern "C" char g_port_botoes[512];
static void port_botoes_ligar(void)
{
#ifdef _WIN32
    static const char* const NOME[] = { "", "xbox" };
    const UINT i = GetPrivateProfileIntA("port", "botoes", 1, PORT_INI);
    if (i && i < sizeof NOME / sizeof NOME[0])
        snprintf(g_port_botoes, sizeof g_port_botoes, "../../../../arte/botoes/%s.pac", NOME[i]);
#endif
}

/* Audio: 0 = japones (padrao), 1 = portugues do Brasil. Vale na proxima abertura do jogo. */
extern "C" int port_audio_ler(void)
{
#ifdef _WIN32
    return GetPrivateProfileIntA("port", "audio", 0, PORT_INI) == 1;
#else
    return 0;
#endif
}
extern "C" void port_audio_salvar(int audio)
{
#ifdef _WIN32
    const BOOL ok = WritePrivateProfileStringA("port", "audio", audio ? "1" : "0", PORT_INI);
    fprintf(stderr, "[OPCOES] audio %d escolhido no menu%s\n", audio, ok ? "" : " (NAO GRAVADO)");
#endif
}
#endif
