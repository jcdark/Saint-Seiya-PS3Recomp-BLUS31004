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
static struct { int est, casa, cur, quem, traje, dito; uint32_t fam, obj, ant, cena, jcena, mem, j1; double t, pisca, caido, preso; float jan, fecha, luz, sim, ult[2][2]; bool solto, visto; char16_t tx[P2_CEL][32]; } s_p2 = { 0, -1, 0, -1 };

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
    for (int k = 0, n = 0; k < 5 && P2_QUEM[s_p2.casa][k] >= 0; k++)        /* quem o jogador 1 esta' usando nao entra na lista */
        if (P2_QUEM[s_p2.casa][k] != (int32_t)vm_read32(fam + 0x3C) && n++ == i) return P2_QUEM[s_p2.casa][k];
    return -1;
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
    const bool segue = casa >= 0 && casa == s_p2.casa && s_p2.quem >= 0 && s_p2.est == P2_JOGANDO && (int32_t)vm_read32(c + 0x1C) < 0 && s_p2.quem != (int32_t)vm_read32(c + 0x18);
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

/* quanto ja' chegou nas duas beiras (0 longe, 1 nela), e n = para que lado do chao cada uma fica: [0] borda da tela, pelos lados ou por baixo; [1] colado
 * na camera, tapando a tela. v = camera que esta' valendo */
static void p2_borda(uint32_t v, uint32_t ator, float w[2], float n[2][2])
{
    PPU_MM_SNAP
    float f[3], r[3];
    for (int i = 0; i < 3; i++) {
        const float o = tel_f(v + 0x90 + i * 4);
        f[i] = tel_f(v + 0xA0 + i * 4) - o; r[i] = tel_f(ator + 0xD0 + i * 4) + (i == 1 ? 0.7f : 0) - o;
    }
    const float h = sqrtf(f[0] * f[0] + f[2] * f[2]), m = sqrtf(h * h + f[1] * f[1]), tg = tanf(tel_f(v + 0xD8) / 2);
    if (!(h > 0.01f) || !(tg > 0.01f)) return;
    const float wx = f[0] / h, wz = f[2] / h, plano = r[0] * wx + r[2] * wz, lado = r[2] * wx - r[0] * wz;
    const float fundo = (plano * h + r[1] * f[1]) / m, cima = (r[1] * h - f[1] * plano) / m, l = fabsf(lado) + 0.7f;
    n[0][0] = n[1][0] = -wx; n[0][1] = n[1][1] = -wz;
    w[1] = fmaxf(0, fminf(1, (2 - fundo) / 0.4f));
    if (fundo < 0.5f) return;
    w[0] = fmaxf(0, fminf(1, (fmaxf(l * 9 / 16, -cima) / (fundo * tg) - 0.88f) / 0.12f));
    if (l * 9 / 16 > -cima) {
        const float a = lado < 0 ? -fundo : fundo, b = l * h / m, t = sqrtf(a * a + b * b);
        n[0][0] = (-wz * a - wx * b) / t; n[0][1] = (wx * a - wz * b) / t;
    }
}
/* Corpos: um nao atravessa nem ocupa o lugar do outro. s = passo de cada um no quadro; perde so' a parte que entra no outro, entao da' para contornar.
 * Quem ja' comeca encostado (entrada, queda em cima do outro) e' afastado aos poucos. */
static void p2_corpo(float s[2][2], float dt)
{
    const float P2_CORPO = 0.9f;
    const float rx = s_p2.ult[1][0] - s_p2.ult[0][0], rz = s_p2.ult[1][1] - s_p2.ult[0][1], r = sqrtf(rx * rx + rz * rz);
    const float ux = r > 0.05f ? rx / r : 1, uz = r > 0.05f ? rz / r : 0;
    const float mx = s[1][0] - s[0][0], mz = s[1][1] - s[0][1], m2 = mx * mx + mz * mz;
    const float k = m2 > 1e-8f ? fmaxf(0, fminf(1, -(rx * mx + rz * mz) / m2)) : 0;
    if (sqrtf((rx + mx * k) * (rx + mx * k) + (rz + mz * k) * (rz + mz * k)) >= P2_CORPO) return;      /* passa ao lado */
    const float a0 = fmaxf(s[0][0] * ux + s[0][1] * uz, 0), a1 = fmaxf(-s[1][0] * ux - s[1][1] * uz, 0);
    const float sobra = -(mx * ux + mz * uz) - fmaxf(r - P2_CORPO, 0);
    if (sobra > 0 && a0 + a1 > 0) {
        const float q = fminf(1, sobra / (a0 + a1));
        s[0][0] -= ux * a0 * q; s[0][1] -= uz * a0 * q; s[1][0] += ux * a1 * q; s[1][1] += uz * a1 * q;
    }
    const float fx = rx + s[1][0] - s[0][0], fz = rz + s[1][1] - s[0][1], f = sqrtf(fx * fx + fz * fz);
    if (f > P2_CORPO - 0.01f) return;
    const float e = fminf(P2_CORPO - f, 3 * dt) / 2, dx = f > 0.05f ? fx / f : ux, dz = f > 0.05f ? fz / f : uz;
    s[0][0] -= dx * e; s[0][1] -= dz * e; s[1][0] += dx * e; s[1][1] += dz * e;
}
/* Os dois ficam a no maximo P2_LIMITE um do outro, ou menos quando um deles ja' esta' na borda da tela: no limite, cada um perde so' a parte do passo
 * que afasta. O jogador 2 so' e' levado para perto quando uma cena muda o jogador 1 de lugar, quando cai da fase, ou quando algo fecha o caminho entre
 * os dois (3 s tentando ir ate' o jogador 1 sem sair do lugar). */
static void p2_limite(ppu_context* ctx, uint32_t p, uint32_t a, float x, float y, float z, uint32_t fp, unsigned b, double dt)
{
    PPU_MM_SNAP
    enum { P2_LIMITE = 11, P2_LONGE = 18 };
    const uint32_t quem[2] = { p, a }, gc = vm_read32(s_p2.fam + 0x13C), v = gc ? p2_metodo(ctx, gc, 0x0C, 0, 0, 0) : 0, e = (uint32_t)ctx->gpr[1] - 0x40;
    const float d = sqrtf(x * x + z * z);
    float anda[2], s[2][2], n[2][2][2] = {}, w[2][2] = {};
    for (int i = 0; i < 2; i++) {
        for (int c = 0; c < 2; c++) s[i][c] = tel_f(quem[i] + 0xD0 + c * 8) - s_p2.ult[i][c];
        anda[i] = sqrtf(s[i][0] * s[i][0] + s[i][1] * s[i][1]);
    }
    const bool cena = (fp & P2_PARADO) != 0;
    bool leva = y > 12 || y < -12 || (d > P2_LONGE && (!s_p2.solto || anda[0] > 6)), barrado = false;
    if (!cena && !leva && s_p2.solto) {
        for (int j = 0; j < 2 && v && d > 1; j++) {                               /* so' conta quem esta' mais para fora do que o outro */
            p2_borda(v, quem[j], w[j], n[j]);
            for (int k = 0; k < 2; k++) w[j][k] *= fmaxf(0, fminf(1, (x * n[j][k][0] + z * n[j][k][1]) * (j ? 1 : -1) - 1));
        }
        float soma = 0, fora[2], novo[2][2];
        for (int i = 0; i < 2; i++) soma += fora[i] = d > 1 ? fmaxf((s[i][0] * x + s[i][1] * z) / (i ? d : -d), 0) : 0;      /* quanto este se afastou do outro */
        for (int i = 0; i < 2; i++) {
            float* t = novo[i]; t[0] = s[i][0]; t[1] = s[i][1];
            if (d > P2_LIMITE && fora[i] > 0) { const float q = fora[i] * fminf(1, (d - P2_LIMITE) / soma) / (i ? d : -d); t[0] -= x * q; t[1] -= z * q; }
            for (int q = 0; q < 4; q++) {
                const int j = q / 2; const float* m = n[j][q % 2];
                const float c = (t[0] * m[0] + t[1] * m[1]) * w[j][q % 2];     /* passo que poe o jogador j para fora da tela: a camera fica entre os dois */
                if (i == j ? c > 0 : c < 0) { t[0] -= m[0] * c; t[1] -= m[1] * c; }
            }
            barrado |= i == 1 && fabsf(t[0] - s[i][0]) + fabsf(t[1] - s[i][1]) > 0.0005f;
        }
        if (fabsf(y) < 1.5f && !(s_p2.caido > 0)) p2_corpo(novo, (float)dt);      /* por cima da' para saltar; quem esta' caido nao atrapalha */
        for (int i = 0; i < 2; i++) {
            const float* t = novo[i];
            if (fabsf(t[0] - s[i][0]) + fabsf(t[1] - s[i][1]) < 0.0005f) continue;
            tel_fw(e, s_p2.ult[i][0] + t[0]); tel_fw(e + 4, tel_f(quem[i] + 0xD4)); tel_fw(e + 8, s_p2.ult[i][1] + t[1]); tel_fw(e + 12, 1);
            idi_chama(ctx, func_000E7814, quem[i], e, 0, 0);
        }
    }
    const float cima = (b & 0x10 ? 1.0f : 0) - (b & 0x40 ? 1.0f : 0), lado = (b & 0x20 ? 1.0f : 0) - (b & 0x80 ? 1.0f : 0);      /* direcional, na direcao da camera */
    const float cx = v ? tel_f(v + 0xA0) - tel_f(v + 0x90) : 0, cz = v ? tel_f(v + 0xA8) - tel_f(v + 0x98) : 0;
    const bool vai = (cx * cima + cz * lado) * -x + (cz * cima - cx * lado) * -z > 0.5f * d * sqrtf(cx * cx + cz * cz);
    s_p2.preso = !cena && !barrado && vai && d > 5 && !(b & ~0xF0u) && anda[1] < 0.3f * (float)dt ? s_p2.preso + dt : 0;
    leva |= s_p2.preso > 3;
    if (!cena && leva) { fprintf(stderr, "[P2] levado para perto: distancia %.1f, altura %.1f, preso %.1f s\n", d, y, s_p2.preso); p2_perto(ctx, p, a); s_p2.preso = 0; }
#ifdef P2_TESTE
    { static double tt; static int nv; static float md = 99; md = fminf(md, hypotf(tel_f(a + 0xD0) - tel_f(p + 0xD0), tel_f(a + 0xD8) - tel_f(p + 0xD8)));
      if (v && nv++ % 30 == 0) fprintf(stderr, "[P2VIS] v %08X pos %.1f %.1f %.1f alvo %.1f %.1f %.1f fov %.2f\n", v, tel_f(v + 0x90), tel_f(v + 0x94), tel_f(v + 0x98), tel_f(v + 0xA0), tel_f(v + 0xA4), tel_f(v + 0xA8), tel_f(v + 0xD8));
      if ((tt += dt) > 0.12) { tt = 0; fprintf(stderr, "[P2DIST] menor %.2f", md); md = 99; fprintf(stderr, " dt %.3f d %.2f alt %.1f anda %.2f %.2f vai %d borda %.2f %.2f n %.2f %.2f / %.2f %.2f p1 %.2f %.2f p2 %.2f %.2f cena %d\n", dt, d, y, anda[0], anda[1], vai, w[0][0], w[0][1], w[1][0], w[1][1], n[0][0][0], n[0][0][1], tel_f(p + 0xD0), tel_f(p + 0xD8), tel_f(a + 0xD0), tel_f(a + 0xD8), cena); } }
#endif
    s_p2.solto = !cena;
    for (int i = 0; i < 2; i++) { s_p2.ult[i][0] = tel_f(quem[i] + 0xD0); s_p2.ult[i][1] = tel_f(quem[i] + 0xD8); }
}

static void p2_som(ppu_context* ctx, int s) { ctx->gpr[7] = ctx->gpr[8] = 0; idi_chama(ctx, func_001B872C, 0, s, 0, 0); }     /* dos menus: 0 move, 1 volta, 2 confirma, 4 abre */
/* A janela de escolha, chamada do desenho porque a fase esta' parada. As animacoes andam a 60 por segundo. */
static void p2_janela_tick(ppu_context* ctx, uint32_t fam)
{
    PPU_MM_SNAP
    const float q = tel_f(0x012AB724u) * 60;                /* tempo do quadro */
    if (s_p2.fecha > 0 && (s_p2.fecha += q) > 10) s_p2.fecha = 0;
    if (s_p2.est != P2_MENU) return;
    const unsigned b = ps3_pad_estado(1), novo = b & ~s_p2.ant;
    s_p2.ant = b; s_p2.jan += q; s_p2.luz += q;
    int n = 0; while (p2_lista(fam, n) >= 0) n++;
    const bool volta = s_p2.sim < 0 && (novo & (0x2000 | 8) || !n);
    if (s_p2.sim >= 0) s_p2.sim += q;
    else if (novo & 0x50 && n > 1) { s_p2.cur = (s_p2.cur + (novo & 0x10 ? n - 1 : 1)) % n; s_p2.luz = 0; p2_som(ctx, 0); }
    else if (novo & 0x4000) { s_p2.sim = 0; p2_som(ctx, 2); }
    if (!volta && s_p2.sim <= 15) return;
    vm_write32(fam + 0x18, vm_read32(fam + 0x18) & ~1u);
    s_p2.fecha = 0.01f;
    if (volta) { s_p2.est = P2_CONVITE; p2_som(ctx, 1); } else p2_escolhe(ctx, fam);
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
    const bool visto = s_p2.visto; s_p2.visto = false;       /* o convite esta' na tela? */
    switch (s_p2.est) {
    case P2_CONVITE:
        if (novo & 8 && vm_read32(fam + 0x148) == 1 && visto) {
            s_p2.cur = 0; s_p2.jan = s_p2.luz = s_p2.fecha = 0; s_p2.sim = -1; s_p2.est = P2_MENU;
            vm_write32(fam + 0x18, vm_read32(fam + 0x18) | 1);      /* a fase para, como na pausa do jogo */
            p2_som(ctx, 4);
        }
        break;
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
        p2_limite(ctx, p, a, x, y, z, fp, b, dt);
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
    const float cai = (py - ty) / d, baixo = tanf(fminf(atanf(cai) + fov * 0.4f, 1.4f));       /* inclinacao da camera e da borda de baixo da tela */
    float quer = d, lat[2], frente[2], alto[2];
    const bool cena = (vm_read32(ator[0] + 0x7C) & P2_PARADO) != 0;
    for (int i = 0; i < 2; i++) {
        const float x = tel_f(ator[i] + 0xD0) - tx, z = tel_f(ator[i] + 0xD8) - tz;
        frente[i] = (x * dx + z * dz) / d; lat[i] = fabsf(z * dx - x * dz) / d + 0.5f;
        alto[i] = ty - tel_f(ator[i] + 0xD4) - 0.5f;        /* do joelho ao alvo da camera */
        quer = fmaxf(quer, fmaxf(fmaxf(lat[i] / tg, 3.0f) - frente[i], d * (alto[i] - frente[i] * baixo) / (d * baixo - (py - ty))));
    }
    const float passo = 1 - expf(-5 * (float)dt);
    const float alvo = cena ? 0 : fminf(quer, 13) - d;
    rec += (alvo - rec) * passo;
    float k = 1 + fmaxf(rec, 0) / d;
    if (k > 1.01f) {
        const uint32_t s = (uint32_t)ctx->gpr[1] - 0x40, mundo = vm_read32(0x015DD778u + 4);
        tel_fw(s, tx); tel_fw(s + 4, ty); tel_fw(s + 8, tz); tel_fw(s + 12, 1);
        tel_fw(s + 16, tx - dx * k); tel_fw(s + 20, ty + (py - ty) * k); tel_fw(s + 24, tz - dz * k); tel_fw(s + 28, 1);
        if (const uint32_t m = mundo && vm_read32(0x015DD778u + 8) > mundo ? vm_read32(mundo) : 0) {
            ctx->gpr[7] = s + 32;
            if (idi_chama(ctx, func_0017E100, vm_read32(m + 0x3C), s, s + 16, 0x16)) {
                const float x = tel_f(s + 32) - tx, z = tel_f(s + 40) - tz;
                const float ate = fmaxf(1, (sqrtf(x * x + z * z) - 0.4f) / d);
                k = fminf(k, ate);
            }
        }
        tel_fw(v + 0x90, tx - dx * k); tel_fw(v + 0x94, ty + (py - ty) * k); tel_fw(v + 0x98, tz - dz * k);
        vm_write32(v + 0xDC, vm_read32(v + 0xDC) | 7);
    }
    float t = 0;
    for (int i = 0; i < 2; i++) {
        const float h = fmaxf(d * k + frente[i], 1);
        t = fmaxf(t, fmaxf(lat[i] / h / 1.5f, tanf(fminf(fmaxf(atanf((alto[i] + (py - ty) * k) / h) - atanf(cai), 0) * 1.25f, 1.4f))));
    }
    const float abre_alvo = cena ? 0 : fmaxf(fminf(2 * atanf(t), 1.15f) - fov, 0);
    abre += (abre_alvo - abre) * passo;
#ifdef P2_TESTE
    { static int c; if (c++ % 15 == 0) fprintf(stderr, "[P2CAM] v %08X d %.2f k %.2f quer %.1f abre %.2f/%.2f cai %.2f alto %.1f %.1f frente %.1f %.1f lat %.1f %.1f\n", v, d, k, quer, abre, abre_alvo, cai, alto[0], alto[1], frente[0], frente[1], lat[0], lat[1]); }
#endif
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
        idi_chama(ctx, func_00242040, cel, w, 2, k ? 3 : 2);
        tel_fw(cel + 0x50, 1.0f);
    }
    tel_fw(cel + 0x40, k ? x : x - 640); tel_fw(cel + 0x44, k ? y : y - 176);      /* elemento 0 de navi_HUD: centro em 640,176 */
    idi_chama(ctx, func_00242D04, cel, 0, 0, 0);
}
/* peca da cena das janelas do jogo (WINDOW), com a posicao somada 'a dela. quadro = ponto da animacao; brilho < 0 = como a peca vem */
static void p2_peca(ppu_context* ctx, uint32_t cena, int pag, float quadro, float brilho, float x, float y)
{
    PPU_MM_SNAP
    const uint32_t v = (uint32_t)ctx->gpr[1] - 0x40, o = p2_metodo(ctx, vm_read32(cena + 0x20C), 0x0C, pag, 0, 0), m = o ? p2_metodo(ctx, o, 0x4C, 0, 0, 0) : 0;
    if (!m) return;
    tel_fw(m + 0x18, 1); tel_fw(m + 0x1C, 1);
    tel_fw(v, x); tel_fw(v + 4, y); vm_write32(v + 8, 0); vm_write32(v + 12, 0);
    vm_write64((uint32_t)ctx->gpr[1] - 0x90, 0);            /* ultimo argumento de func_0018E500, na pilha */
    ctx->fpr[1] = quadro; ctx->fpr[2] = ctx->fpr[3] = ctx->fpr[4] = -1; ctx->gpr[9] = v; ctx->gpr[10] = 0;
    if (brilho >= 0) { ctx->fpr[1] = s_p2.jan; ctx->fpr[2] = brilho; ctx->fpr[5] = quadro; ctx->gpr[10] = v; }
    idi_chama(ctx, brilho < 0 ? func_0018DDE0 : func_0018E500, cena, pag, 0, 0);
}
static uint32_t p2_cena_janela(ppu_context* ctx) { const uint32_t g = idi_chama(ctx, func_00240FC4, 0, 0, 0, 0); return g ? idi_chama(ctx, func_002418C8, g, 1, 0, 0) : 0; }
static void p2_janela(ppu_context* ctx, uint32_t fam, int l, const char16_t* titulo)
{
    PPU_MM_SNAP
    const uint32_t jan = p2_cena_janela(ctx);
    int n = 0; while (p2_lista(fam, n) >= 0) n++;
    if (jan && jan != s_p2.jcena) {
        for (int k = 1; k < P2_CEL; k++) idi_chama(ctx, func_00241DE8, s_p2.mem + k * 0x140, jan, 0x2B, 0);
        s_p2.jcena = jan; memset(s_p2.tx[1], 0, sizeof s_p2.tx - sizeof s_p2.tx[0]);
    }
    if (!jan) return;
    const int tam = n < 4 ? 0 : 1;                          /* dois tamanhos de moldura: pecas 9 (linhas 12 a 14) e 10 (linhas 15 a 17) */
    const float X = 640, Y = 334, L = 49;                   /* centro da janela e distancia entre as linhas */
    const bool menu = s_p2.est == P2_MENU;
    const float q = menu ? fminf(s_p2.jan, 10) : 100 + s_p2.fecha, luz = menu ? q / 10 : 1 - s_p2.fecha / 10;      /* abre de 0 a 10, fecha de 100 a 110 */
    p2_peca(ctx, jan, 0, q, -1, 0, 0);                      /* escurece o fundo, como nos menus */
    p2_peca(ctx, jan, 9 + tam, q, -1, 0, 0);
    for (int i = 0; i <= n; i++) {
        const float y = Y + (i - n * 0.5f) * L;
        const bool c = i == s_p2.cur + 1;
        if (i) p2_peca(ctx, jan, 12 + tam * 3 + c, c ? fminf(s_p2.luz, 10) : q, luz, X, y);
        if (c && s_p2.sim >= 0) p2_peca(ctx, jan, 14 + tam * 3, fminf(s_p2.sim, 15), luz, X, y);
        ctx->fpr[1] = q; idi_chama(ctx, func_00242818, s_p2.mem + (1 + i) * 0x140, 0, 0, 0);
        p2_escreve(ctx, 1 + i, i ? p2_nome(p2_lista(fam, i - 1), l) : titulo, 1, X, y);
    }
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
        for (int k = 0; k < P2_CEL; k++) idi_chama(ctx, func_00241B5C, s_p2.mem + k * 0x140, 0, 0, 0);
        idi_chama(ctx, func_00241DE8, s_p2.mem, cena, 0, 0);
        s_p2.jcena = 0;
        memset(s_p2.tx, 0, sizeof s_p2.tx);
        s_p2.cena = cena;
    }
    int l = (int32_t)vm_read32(IDI_VAR); l = l < 1 || l > 5 ? 0 : l - 1;
    static const char16_t* const CONVITE[5] = { u"Press START P2", u"Appuyez sur START P2", u"Pulsa START P2", u"Pressione START P2", u"Premi START P2" };
    static const char16_t* const ESCOLHA[5] = { u"Player 2", u"Joueur 2", u"Jugador 2", u"Jogador 2", u"Giocatore 2" };
    static const char16_t* const CARGA[5] = { u"Loading...", u"Chargement...", u"Cargando...", u"Carregando...", u"Caricamento..." };
    const float X = 1120, Y = 60;
    s_p2.visto = p2_cena_janela(ctx) != 0;
    p2_janela_tick(ctx, fam);
    if (s_p2.est == P2_MENU || s_p2.fecha > 0) { p2_janela(ctx, fam, l, ESCOLHA[l]); return; }
    if (vm_read32(fam + 0x18) & 1) return;                  /* pausa do jogo */
    if (s_p2.est != P2_CONVITE) p2_escreve(ctx, 0, CARGA[l], 0.8f, X, Y);
    else if (fmod(s_p2.pisca, 1.0) < 0.6) p2_escreve(ctx, 0, CONVITE[l], 0.8f, X, Y);
}
