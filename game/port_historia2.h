/* [75x68] Segundo jogador no Modo Historia. Incluido no fim do bloco do Versus em ppu_recomp_001.cpp (usa idi_chama, tel_f, tel_fw e NOVOS).
 *
 * Em cada casa, na subida e na luta com o cavaleiro, START no controle 2 abre um menu no canto de cima 'a direita; quem for escolhido entra ao
 * lado do jogador 1, sem parar a fase, e fica ate' o fim da casa. A entrada refaz, no meio da fase, o que o jogo faz ao montar uma luta do
 * cooperativo: func_000C3E8C (carregador), func_000C4140/4360 (arquivos, vozes, efeitos) e func_000C5188 (lutador, comandos, barra). */

#define P2_LUTADOR(fam)   ((fam) + 0x150)
#define P2_CARGA(fam)     ((fam) + 0x10C)
#define P2_COMANDO(fam)   ((fam) + 0x158)
enum { P2_PARADO = 0x00100000, P2_CAIDO = 8, P2_CEL = 7, P2_TXT = 0x60, P2_CSO = 100 };
enum { P2_CONVITE, P2_MENU, P2_ARQ1, P2_ARQ2, P2_JOGANDO };

/* fases 0 a 28 de stage_spec.fst (historia): a casa de cada uma. As historias paralelas (100 em diante) nao entram. */
static const int8_t P2_CASA[29] = { 0, 1, 1, 2, 2, 6, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 12, 12, 12 };
static const int8_t P2_QUEM[13][5] = {                       /* ids do jogo; P2_CSO = o Cassius, que usa a base do Aldebaran */
    { 0, 2, 3, 1, -1 }, { 0, 2, 3, 1, -1 }, { 0, 2, 3, 1, -1 },     /* Aries, Touro, Gemeos */
    { 0, 1, -1 }, { 0, P2_CSO, -1 }, { 3, 0, 1, 4, -1 },            /* Cancer, Leao, Virgem */
    { 0, 3, 1, -1 }, { 0, 1, 2, -1 }, { 0, 1, 2, 3, -1 },           /* Libra, Escorpiao, Sagitario */
    { 0, 1, 2, 3, -1 }, { 0, 2, 3, -1 }, { 0, 3, -1 }, { 0, 5, -1 } };   /* Capricornio, Aquario, Peixes, salao do Mestre */
static struct { int est, casa, cur, quem, traje, dito; uint32_t fam, obj, ant, cena, mem, j1; double t, pisca, caido; float longe, px, pz; char16_t tx[P2_CEL][32]; } s_p2 = { 0, -1, 0, -1 };

extern "C" unsigned ps3_pad_estado(unsigned porta);         /* cellPad.c: botoes do controle, com o direcional esquerdo virando setas */
/* Fase 24: o jogo monta Seiya e Marin, deixa um escondido em +0x150 e o roteiro troca os dois (func_000C0960, so' com +0xA0). Quem esta' escondido, ou -1. */
static int p2_reserva(uint32_t fam)
{
    PPU_MM_SNAP
    if (!fam || !vm_read32(fam + 0xA0) || vm_read32(fam + 0x148) != 1 || !vm_read32(P2_LUTADOR(fam))) return -1;
    return (int32_t)vm_read32(fam + (vm_read32(fam + 0x14C) == s_p2.j1 ? 0x40 : 0x3C));
}
/* i-esimo da lista da casa; depois da troca da fase 24, so' quem ficou escondido (o outro ocupa a vaga de arquivos do jogador 2) */
static int p2_lista(uint32_t fam, int i)
{
    PPU_MM_SNAP
    const int r = p2_reserva(fam);
    if (r >= 0 && vm_read32(fam + 0x14C) != s_p2.j1) return i ? -1 : r;
    return i < 5 ? P2_QUEM[s_p2.casa][i] : -1;
}
static int p2_ativo(void) { return !s_vs && s_p2.est == P2_JOGANDO; }
static int p2_cso(void) { int k = s_novos; while (k-- > 0 && strcmp(NOVOS[k].cod, "CSO")) {} return k; }
static uint32_t p2_aloca(ppu_context* ctx, uint32_t n) { return idi_chama(ctx, func_0046C30C, idi_chama(ctx, func_00D09088, 0, 0, 0, 0), n, 0, -1); }
/* metodo virtual de um objeto do jogo; f = argumento em f1 */
static uint32_t p2_metodo(ppu_context* ctx, uint32_t obj, uint32_t des, uint32_t a, int b, double f)
{
    PPU_MM_SNAP
    const uint64_t lr = ctx->lr, r1 = ctx->gpr[1], r2 = ctx->gpr[2];
    const uint32_t d = vm_read32(vm_read32(obj) + des);
    vm_write64(r1 - 0x100, r1); ctx->gpr[1] = r1 - 0x100;
    ctx->gpr[3] = obj; ctx->gpr[4] = a; ctx->gpr[5] = (uint64_t)(int64_t)b; ctx->fpr[1] = f;
    ctx->gpr[2] = vm_read32(d + 4); ctx->ctr = vm_read32(d);
    ps3_indirect_call(ctx); DRAIN_TRAMPOLINE(ctx);
    ctx->gpr[1] = r1; ctx->gpr[2] = r2; ctx->lr = lr;
    return (uint32_t)ctx->gpr[3];
}

static const char16_t* p2_nome(int q, int l)
{
    static const char16_t* const N[6][5] = {                /* EN FR ES PT IT */
        { u"Seiya", u"Seiya", u"Seiya", u"Seiya", u"Pegasus" }, { u"Shiryu", u"Shiryu", u"Shiryu", u"Shiryu", u"Sirio" },
        { u"Hyoga", u"Hyoga", u"Hyoga", u"Hyoga", u"Crystal" }, { u"Shun", u"Shun", u"Shun", u"Shun", u"Andromeda" },
        { u"Ikki", u"Ikki", u"Ikki", u"Ikki", u"Phoenix" }, { u"Marin", u"Marine", u"Marin", u"Marin", u"Castalia" } };
    return q == P2_CSO ? novo_nome(p2_cso(), l) : q >= 0 && q < 6 ? N[q][l] : u"";
}

static void p2_menu(void) { s_p2.casa = s_p2.quem = -1; s_p2.est = P2_CONVITE; s_p2.cena = 0; s_p2_novo = 0; g_port_folhas[2] = 0; }
/* PS3_TESTE_FASE=id: a historia abre nesta fase (so' para testes) */
extern "C" void port_teste_fase(ppu_context* ctx)
{
    static const char* const e = getenv("PS3_TESTE_FASE"); static int feito;
    if (!e || !*e || (int32_t)ctx->gpr[4] != 0 || feito++) return;
    fprintf(stderr, "[TESTE] fase %d -> %s\n", (int)ctx->gpr[5], e);
    ctx->gpr[5] = atoi(e);
}

/* func_00012F04, config da luta. Modo 0 = historia, +14 = fase. */
static void p2_config(uint32_t c)
{
    PPU_MM_SNAP
    const int m = (int32_t)vm_read32(c + 0x14), casa = (int32_t)vm_read32(c) == 0 && m >= 0 && m < 29 ? P2_CASA[m] : -1;
    const bool segue = casa >= 0 && casa == s_p2.casa && s_p2.quem >= 0 && s_p2.est == P2_JOGANDO && (int32_t)vm_read32(c + 0x1C) < 0;
    s_p2.fam = 0; s_p2.obj = 0; s_p2.cena = 0; s_p2.t = 0; s_p2.dito = 0;
    if (!segue) { s_p2.est = P2_CONVITE; s_p2.quem = -1; s_p2_novo = 0; s_p2.cur = 0; }
    s_p2.casa = casa;
    if (casa < 0) return;
    vm_write32(c + 8, 2);                                   /* golpes de um nao pegam no outro */
    if (segue) { vm_write32(c + 0x1C, s_p2.quem == P2_CSO ? 9 : s_p2.quem); vm_write32(c + 0x24, s_p2.traje); }
    fprintf(stderr, "[P2] fase %d, casa %d, jogador 1 = %d, parceiro = %d%s\n", m, casa, (int)vm_read32(c + 0x18), (int)vm_read32(c + 0x1C), segue ? " (segue da fase anterior)" : "");
}

static void p2_perto(ppu_context* ctx, uint32_t p, uint32_t j2)     /* poe o J2 ao lado do jogador 1 */
{
    const uint32_t v = (uint32_t)ctx->gpr[1] - 0x40;
    for (int i = 0; i < 12; i += 4) tel_fw(v + i, tel_f(p + 0xD0 + i) + (i == 4 ? 0.05f : 0));
    tel_fw(v + 12, 1);
    idi_chama(ctx, func_000E7814, j2, v, 0, 0);
}

static void p2_monta(ppu_context* ctx, uint32_t fam, int id)      /* dois jogadores: regras, recomeco, barras */
{
    PPU_MM_SNAP
    vm_write32(fam + 0xA0, 0);
    vm_write32(fam + 0x2C, 2);
    vm_write32(fam + 0x40, id); vm_write32(fam + 0x48, s_p2.traje);      /* um recomeco da fase ja' monta os dois */
    for (int i = 0; i < 0x88; i += 4) vm_write32(0x01593760u + i, vm_read32(fam + 0x24 + i));
    vm_write32(fam + 0x148, 2);
    if (const uint32_t hud = vm_read32(fam + 0x174)) {      /* duas barras. O painel refeito espera a abertura da fase fora da tela (+100) e apagado (+110) */
        uint32_t v[5];
        const uint32_t x = vm_read32(hud + 0x100), alfa = vm_read32(hud + 0x110);
        for (int i = 0; i < 5; i++) v[i] = vm_read32(hud + 4 + i * 4) ? vm_read32(vm_read32(hud + 4 + i * 4) + 0x224) : 0;
        idi_chama(ctx, func_00091F98, hud, 0, 0, 0);
        for (int i = 0; i < 5; i++) if (const uint32_t c = vm_read32(hud + 4 + i * 4)) vm_write32(c + 0x224, v[i]);
        for (int i = 0; i < 2; i++) { vm_write32(hud + 0x100 + i * 0x180, x); vm_write32(hud + 0x110 + i * 0x180, alfa); }
    }
    if (!s_p2_novo || !novo_barras()) g_port_folhas[2] = 0; /* nome do personagem novo sob a barra */
    s_p2.est = P2_JOGANDO;
}
static void p2_assume(ppu_context* ctx, uint32_t fam, int id)     /* fase 24: o escondido entra em campo, como em func_000C0960 */
{
    PPU_MM_SNAP
    const uint32_t a = vm_read32(P2_LUTADOR(fam)), p = vm_read32(fam + 0x14C), cmd = vm_read32(P2_COMANDO(fam));
    const bool trocado = p != s_p2.j1;
    idi_chama(ctx, func_00096F68, cmd, a, 0, 0);
    vm_write32(a + 0x58, cmd);
    vm_write32(a + 0x7C, vm_read32(a + 0x7C) & ~P2_PARADO);
    idi_chama(ctx, func_000E8D20, a, 0xFFFFFFFFu, 0, 0);
    p2_metodo(ctx, a, 0x5C, 0, 0, 0);
    idi_chama(ctx, func_00102D30, a, vm_read32(fam + (trocado ? 0x108 : 0x10C)), 0x00400000, 0);
    if (const uint32_t v = vm_read32(a + 0x6F0)) vm_write32(v, 0);          /* visivel */
    p2_perto(ctx, p, a);
    p2_metodo(ctx, a, 0x0C, 0, 0, 0);
    p2_metodo(ctx, a, 0x44, 0, 0, 0);
    vm_write32(p2_metodo(ctx, a, 0x2C, 0, 0, 0) + 0x184, 0x3F800000u);
    p2_metodo(ctx, a, 0x10, 0, 0, 0);
    if (trocado) { const uint32_t x = vm_read32(fam + 0x3C); vm_write32(fam + 0x3C, vm_read32(fam + 0x40)); id = (int)x; }
    s_p2.quem = id; s_p2.traje = 0; s_p2_novo = 0;
    p2_monta(ctx, fam, id);
    fprintf(stderr, "[P2] assumiu %d, que o jogo ja' tinha montado\n", id);
}

static void p2_cria(ppu_context* ctx, uint32_t fam)
{
    PPU_MM_SNAP
    const int id = s_p2.quem == P2_CSO ? 9 : s_p2.quem;
    const uint32_t p = vm_read32(fam + 0x14C), obj = s_p2.obj;
    const uint32_t a = p2_aloca(ctx, 0x1180), cmd = p2_aloca(ctx, 0x480);
    if (!a || !cmd) { fprintf(stderr, "[P2] sem memoria para o lutador\n"); s_p2.est = P2_CONVITE; return; }
    const int lado = port_vs_lado(1);
    idi_chama(ctx, func_00011054, obj, 1, 0, 0);            /* movimentos e golpes da segunda carga: ponteiros no lugar */
    idi_chama(ctx, func_00104338, a, 1, 0, 0);
    vm_write32(P2_LUTADOR(fam), a);
    idi_chama(ctx, func_00096B9C, cmd, 1, 0, 0);
    vm_write32(P2_COMANDO(fam), cmd);
    idi_chama(ctx, func_00096F68, cmd, a, 0, 0);
    vm_write32(a + 0x58, cmd);
    idi_chama(ctx, func_000C3488, fam, 1, 0, 0);
    idi_chama(ctx, func_00102D30, a, obj, -1, 0);
    p2_perto(ctx, p, a);
    p2_metodo(ctx, a, 0x08, id, s_p2.traje, 0);
    if (vm_read32(fam + 0x28) == 2) idi_chama(ctx, func_00107B48, a, 1, 0, 0);
    if (const uint32_t f = idi_chama(ctx, func_0026EEF8, 0x015DDA80u, id, 0, 0)) idi_chama(ctx, func_00104BE0, a, f + 0x24, 0, 0);
    p2_metodo(ctx, a, 0x0C, 0, 0, 0);
    p2_metodo(ctx, a, 0x44, 0, 0, 0);
    vm_write32(p2_metodo(ctx, a, 0x2C, 0, 0, 0) + 0x184, 0x3F800000u);
    p2_metodo(ctx, a, 0x10, 0, 0, 0);
    vm_write32(a + 0x184, vm_read32(p + 0x184));            /* o chefe, se ja' estiver em campo */
    p2_monta(ctx, fam, id);
    port_vs_lado(lado);
    fprintf(stderr, "[P2] entrou: personagem %d%s, traje %d, em %.1f %.1f %.1f, vida %.0f/%.0f\n", id, s_p2_novo ? " (Cassius)" : "", s_p2.traje,
            tel_f(a + 0xD0), tel_f(a + 0xD4), tel_f(a + 0xD8), tel_f(a + 0x2C0), tel_f(a + 0x2C4));
}

static void p2_escolhe(ppu_context* ctx, uint32_t fam)
{
    PPU_MM_SNAP
    s_p2.quem = p2_lista(fam, s_p2.cur);
    if (const int r = p2_reserva(fam); r >= 0 && r == s_p2.quem) { p2_assume(ctx, fam, r); return; }
    s_p2_novo = s_p2.quem == P2_CSO ? p2_cso() + 1 : 0; s_p2.traje = 0;
    const int id = s_p2.quem == P2_CSO ? 9 : s_p2.quem;
    const uint32_t obj = p2_aloca(ctx, 0x64);
    if (!obj) { s_p2.est = P2_CONVITE; return; }
    const int lado = port_vs_lado(1);
    idi_chama(ctx, func_00010634, obj, id, s_p2.traje, 0);
    vm_write32(P2_CARGA(fam), obj); s_p2.obj = obj;
    idi_chama(ctx, func_00010AF0, obj, 2, 0, 0);
    port_vs_lado(lado);
    s_p2.est = P2_ARQ1; s_p2.t = 0;
    fprintf(stderr, "[P2] escolheu %d; carregando\n", s_p2.quem);
}

/* Quem cai volta com metade da vida se o companheiro ficar P2_VOLTA segundos de pe'. Sem as bandeiras de caido, o proprio jogo toca o levantar. */
static void p2_volta(ppu_context* ctx, uint32_t p, uint32_t a, double dt)
{
    PPU_MM_SNAP
    enum { P2_VOLTA = 8 };
    const auto caiu = [](uint32_t x) { PPU_MM_SNAP return (vm_read32(x + 0x7C) & P2_CAIDO) && tel_f(x + 0x2C0) <= 0; };
    const bool c1 = caiu(p), c2 = caiu(a);
    if (c1 == c2) { s_p2.caido = 0; return; }
    if ((s_p2.caido += dt) < P2_VOLTA) return;
    const uint32_t x = c1 ? p : a;
    s_p2.caido = 0;
    tel_fw(x + 0x2C0, tel_f(x + 0x2C4) * 0.5f);
    vm_write32(x + 0x7C, vm_read32(x + 0x7C) & ~(P2_CAIDO | P2_PARADO | 0x02000000u));
    fprintf(stderr, "[P2] o jogador %d voltou\n", c1 ? 1 : 2);
}

static void p2_tick(ppu_context* ctx, uint32_t fam, double dt)
{
    PPU_MM_SNAP
    if (s_p2.casa < 0) return;
    const uint32_t p = vm_read32(fam + 0x14C);
    if (!p) return;
    if (s_p2.fam != fam) { s_p2.fam = fam; s_p2.j1 = p; s_p2.ant = ~0u; if (s_p2.est > P2_MENU && s_p2.est < P2_JOGANDO) s_p2.est = P2_CONVITE; }
    s_p2.pisca += dt;
    const unsigned b = ps3_pad_estado(1), novo = b & ~s_p2.ant;
    s_p2.ant = b;
    switch (s_p2.est) {
    case P2_CONVITE:
        if (novo & 8 && vm_read32(fam + 0x148) == 1) {
            s_p2.cur = p2_lista(fam, 1) >= 0 && p2_lista(fam, 0) == (int32_t)vm_read32(fam + 0x3C);      /* comeca em quem nao e' o do jogador 1 */
            s_p2.est = P2_MENU;
        }
        break;
    case P2_MENU: {
        int n = 0; while (p2_lista(fam, n) >= 0) n++;
        if (s_p2.cur >= n) s_p2.cur = 0;
        if (novo & 0x10) s_p2.cur = (s_p2.cur + n - 1) % n;
        if (novo & 0x40) s_p2.cur = (s_p2.cur + 1) % n;
        if (novo & (0x2000 | 8)) s_p2.est = P2_CONVITE;
        else if (novo & 0x4000) p2_escolhe(ctx, fam);
        break; }
    case P2_ARQ1: case P2_ARQ2: {
        s_p2.t += dt;
        if (!idi_chama(ctx, func_00010F80, s_p2.obj, 0, 0, 0)) break;
        const int id = s_p2.quem == P2_CSO ? 9 : s_p2.quem, lado = port_vs_lado(1);
        if (s_p2.est == P2_ARQ1) {
            idi_chama(ctx, func_00011054, s_p2.obj, 1, 0, 0);
            idi_chama(ctx, func_000112EC, s_p2.obj, 7, 0, 0);       /* vozes e efeitos sonoros, nas vagas do segundo jogador */
            idi_chama(ctx, func_00011384, s_p2.obj, 8, 0, 0);
            idi_chama(ctx, func_00010AF0, s_p2.obj, 0xFFFFFFFDu, 0, 0);
            idi_chama(ctx, func_00031FB4, idi_chama(ctx, func_000316E8, 0, 0, 0, 0), 1, id, s_p2.traje);
            s_p2.est = P2_ARQ2;
        } else {
            const uint32_t ef = vm_read32(idi_chama(ctx, func_000316E8, 0, 0, 0, 0) + 0xF4 + 0x390);
            if (!(vm_read32(p + 0x7C) & (P2_PARADO | P2_CAIDO)) && (!ef || idi_chama(ctx, func_00278440, ef, 0, 0, 0))) {       /* entra quando o jogador 1 puder andar */ fprintf(stderr, "[P2] arquivos em %.2f s\n", s_p2.t); p2_cria(ctx, fam); }
        }
        port_vs_lado(lado);
        break; }
    case P2_JOGANDO: {
        const uint32_t a = vm_read32(P2_LUTADOR(fam));
        if (!a) break;
        p2_volta(ctx, p, a, dt);
        const float x = tel_f(a + 0xD0) - tel_f(p + 0xD0), y = tel_f(a + 0xD4) - tel_f(p + 0xD4), z = tel_f(a + 0xD8) - tel_f(p + 0xD8);
        const uint32_t fp = vm_read32(p + 0x7C), fa = vm_read32(a + 0x7C);
        if ((fp ^ fa) & P2_PARADO && !(fa & P2_CAIDO)) vm_write32(a + 0x7C, (fa & ~P2_PARADO) | (fp & P2_PARADO));     /* para e anda junto com o jogador 1 nas cenas */
        const float d = x * x + z * z, antes = s_p2.longe;
        s_p2.longe = d;
        if (fp & (P2_PARADO | P2_CAIDO) || fa & P2_CAIDO) break;
        if (d > 18 * 18 || y > 12 || y < -12) {             /* a camera do cooperativo enquadra os dois ate' ai' */
            p2_perto(ctx, p, a); s_p2.longe = 0;
        } else if (d > 11 * 11 && d > antes) {              /* o jogador 2 nao se afasta mais que isso */
            const float k = 11 / sqrtf(d); const uint32_t v = (uint32_t)ctx->gpr[1] - 0x40;
            if (s_p2.px != tel_f(p + 0xD0) || s_p2.pz != tel_f(p + 0xD8)) { s_p2.px = tel_f(p + 0xD0); s_p2.pz = tel_f(p + 0xD8); break; }
            tel_fw(v, tel_f(p + 0xD0) + x * k); tel_fw(v + 4, tel_f(a + 0xD4)); tel_fw(v + 8, tel_f(p + 0xD8) + z * k); tel_fw(v + 12, 1);
            idi_chama(ctx, func_000E7814, a, v, 0, 0);
        }
        break; }
    }
}

/* A camera da subida mira o meio dos dois, mas fica sempre 'a mesma distancia: aqui ela recua ate' caberem os dois. O raio e' o mesmo que ela
 * usa contra o cenario (func_0017E100); onde a parede nao deixa recuar, abre um pouco o angulo. */
extern "C" void port_p2_camera(ppu_context* ctx, uint32_t cam, double dt)
{
    PPU_MM_SNAP
    static float rec, abre;
    const uint32_t fam = p2_ativo() ? vm_read32(VS_FAM) : 0, v = vm_read32(cam + 4);
    if (!fam || !v || vm_read32(fam + 0x148) != 2) { rec = abre = 0; return; }
    const uint32_t ator[2] = { vm_read32(fam + 0x14C), vm_read32(P2_LUTADOR(fam)) };
    if (!ator[0] || !ator[1]) return;
    const float px = tel_f(v + 0x90), py = tel_f(v + 0x94), pz = tel_f(v + 0x98), tx = tel_f(v + 0xA0), ty = tel_f(v + 0xA4), tz = tel_f(v + 0xA8), fov = tel_f(v + 0xD8);
    const float dx = tx - px, dz = tz - pz, d = sqrtf(dx * dx + dz * dz);
    if (!(d > 0.5f) || !(fov > 0.1f)) return;
    const float tg = tanf(fov / 2) * 1.5f;                  /* metade da largura visivel a 1 de distancia (16:9), com folga */
    float quer = d, lat[2], frente[2];
    const bool cena = (vm_read32(ator[0] + 0x7C) & P2_PARADO) != 0;
    for (int i = 0; i < 2; i++) {
        const float x = tel_f(ator[i] + 0xD0) - tx, z = tel_f(ator[i] + 0xD8) - tz;
        frente[i] = (x * dx + z * dz) / d; lat[i] = fabsf(z * dx - x * dz) / d + 0.5f;
        quer = fmaxf(quer, fmaxf(lat[i] / tg, 3.0f) - frente[i]);
    }
    const float passo = 1 - expf(-5 * (float)dt);
    rec += ((cena ? 0 : fminf(quer, 13) - d) - rec) * passo;
    float k = 1 + fmaxf(rec, 0) / d;
    if (k > 1.01f) {
        const uint32_t s = (uint32_t)ctx->gpr[1] - 0x40, mundo = vm_read32(0x015DD778u + 4);
        tel_fw(s, tx); tel_fw(s + 4, ty); tel_fw(s + 8, tz); tel_fw(s + 12, 1);
        tel_fw(s + 16, tx - dx * k); tel_fw(s + 20, ty + (py - ty) * k); tel_fw(s + 24, tz - dz * k); tel_fw(s + 28, 1);
        if (const uint32_t m = mundo && vm_read32(0x015DD778u + 8) > mundo ? vm_read32(mundo) : 0) {
            ctx->gpr[7] = s + 32;
            if (idi_chama(ctx, func_0017E100, vm_read32(m + 0x3C), s, s + 16, 0x16)) {
                const float x = tel_f(s + 32) - tx, z = tel_f(s + 40) - tz;
                k = fmaxf(1, fminf(k, (sqrtf(x * x + z * z) - 0.4f) / d));
            }
        }
        tel_fw(v + 0x90, tx - dx * k); tel_fw(v + 0x94, ty + (py - ty) * k); tel_fw(v + 0x98, tz - dz * k);
        vm_write32(v + 0xDC, vm_read32(v + 0xDC) | 7);
    }
    float t = 0;
    for (int i = 0; i < 2; i++) t = fmaxf(t, lat[i] / fmaxf(d * k + frente[i], 2));
    abre += ((cena ? 0 : fmaxf(fminf(2 * atanf(t / 1.5f), 1.15f) - fov, 0)) - abre) * passo;
    if (abre > 0.005f) { tel_fw(v + 0xD8, fov + abre); vm_write32(v + 0xDC, vm_read32(v + 0xDC) | 7); }
}

/* ---- texto ---- */
static void p2_escreve(ppu_context* ctx, int k, const char16_t* s, float escala, float x, float y)
{
    PPU_MM_SNAP
    const uint32_t cel = s_p2.mem + k * 0x140, w = s_p2.mem + P2_CEL * 0x140 + k * P2_TXT;
    if (memcmp(s_p2.tx[k], s, sizeof s_p2.tx[k])) {
        memcpy(s_p2.tx[k], s, sizeof s_p2.tx[k]);
        uint32_t n = 0;
        for (; n < 31 && s[n]; n++) vm_write16(w + 28 + n * 2, (uint16_t)s[n]);
        vm_write16(w + 28 + n * 2, 0);
        vm_write32(w, 0); vm_write32(w + 4, w + 28); vm_write32(w + 0x14, n); vm_write32(w + 0x18, 31);
        tel_fw(cel + 0x104, escala); tel_fw(cel + 0x108, escala);
        idi_chama(ctx, func_00242040, cel, w, 2, 2);
        tel_fw(cel + 0x50, 1.0f);
    }
    tel_fw(cel + 0x40, x - 640); tel_fw(cel + 0x44, y - 176);      /* elemento 0 de navi_HUD: centro em 640,176 */
    idi_chama(ctx, func_00242D04, cel, 0, 0, 0);
}
static void p2_desenha(ppu_context* ctx)                    /* func_000CD25C, junto da barra de vida */
{
    PPU_MM_SNAP
    if (s_p2.casa < 0 || s_p2.est == P2_JOGANDO) return;
    const uint32_t fam = vm_read32(VS_FAM), hud = fam ? vm_read32(fam + 0x174) : 0, cena = hud ? vm_read32(hud + 0xC) : 0;
    if (!cena) return;
    if (!s_p2.mem && !(s_p2.mem = p2_aloca(ctx, P2_CEL * 0x140 + P2_CEL * P2_TXT + 16))) return;
    if (cena != s_p2.cena) {
        /* shortcut: como em vs_celulas, os objetos de texto da fase anterior (7 x 0x130 bytes) ficam para tras */
        for (int k = 0; k < P2_CEL; k++) {
            idi_chama(ctx, func_00241B5C, s_p2.mem + k * 0x140, 0, 0, 0);
            idi_chama(ctx, func_00241DE8, s_p2.mem + k * 0x140, cena, 0, 0);
        }
        memset(s_p2.tx, 0, sizeof s_p2.tx);
        s_p2.cena = cena;
    }
    int l = (int32_t)vm_read32(IDI_VAR); l = l < 1 || l > 5 ? 0 : l - 1;
    static const char16_t* const CONVITE[5] = { u"Press START P2", u"Appuyez sur START P2", u"Pulsa START P2", u"Pressione START P2", u"Premi START P2" };
    static const char16_t* const ESCOLHA[5] = { u"Player 2", u"Joueur 2", u"Jugador 2", u"Jogador 2", u"Giocatore 2" };
    static const char16_t* const CARGA[5] = { u"Loading...", u"Chargement...", u"Cargando...", u"Carregando...", u"Caricamento..." };
    char16_t b[32];
    const auto poe = [&](const char16_t* a, const char16_t* c, const char16_t* d) { int n = 0; memset(b, 0, sizeof b); for (const char16_t* s : { a, c, d }) while (*s && n < 31) b[n++] = *s++; return (const char16_t*)b; };
    const float X = 1120, Y = 60;
    if (s_p2.est == P2_CONVITE) { if (fmod(s_p2.pisca, 1.0) < 0.6) p2_escreve(ctx, 0, poe(CONVITE[l], u"", u""), 0.8f, X, Y); return; }
    if (s_p2.est != P2_MENU) { p2_escreve(ctx, 1, poe(CARGA[l], u"", u""), 0.8f, X, Y); return; }
    p2_escreve(ctx, 1, poe(ESCOLHA[l], u"", u""), 0.8f, X, Y);
    for (int i = 0; i < 5 && p2_lista(fam, i) >= 0; i++) {
        const bool c = i == s_p2.cur;
        p2_escreve(ctx, 2 + i, poe(c ? u"> " : u"", p2_nome(p2_lista(fam, i), l), c ? u" <" : u""), c ? 0.9f : 0.75f, X, Y + 34 + i * 30);
    }
}
