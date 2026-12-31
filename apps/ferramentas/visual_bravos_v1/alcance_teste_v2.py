# -*- coding: utf-8 -*-
"""Alcance dos especiais de um personagem montado sobre um lutador do Batalha, fora do jogo.
  python alcance_teste_v2.py patch_data.cpk IOS p SPA_ATOMIC=perto SPA_ARROW=longe
Le do pacote a animacao (.ema), os golpes (.fma) e os projeteis (.vst do VfxXXXpEfct.emb). Para cada golpe: solta o projetil? de que osso, para
que lado, ate' onde vai? Depois anda quadro a quadro com o adversario a varias distancias (3D: no chao e um pouco acima; 2.5D: so' na linha).
perto = tem de acertar ate' 2 e errar de 6 em diante; longe = tem de acertar de 2 a 14. Sai com erro se nao cumprir.
v2: confere TODOS os acertos do golpe (disparo e fim do efeito), nao so' o primeiro, e ignora projetil de raio 0, que o jogo nao registra.
shortcut: adversario parado e sem defesa, e o Batalha mede colisao com o corpo inteiro; serve para achar golpe trocado, nao substitui o jogo."""
from poseidon_golpes import *
def ossos():
    """nomes dos 51 ossos pelo numero usado na .vst (tabela no executavel)"""
    e = open(os.path.join(RAIZ, 'Port', 'EBOOT.elf'), 'rb').read(); o, n = struct.unpack('>Q', e[32:40])[0], h(e, 56)
    S = [struct.unpack('>IIQQQQQQ', e[o + 56 * i:o + 56 * i + 56]) for i in range(n)]
    va = lambda a: next(p[2] + a - p[3] for p in S if p[0] == 1 and p[3] <= a < p[3] + p[5])
    return [e[va(u(e, va(0x12AD42C + 4 * i))):].split(b'\0', 1)[0].decode() for i in range(51)]
def pose(ema, anim, t):
    """-> {osso: posicao} no quadro t (frente do lutador = -z)"""
    n = ema_nos(ema); dur, R = curvas(next(x for k, _, x in ema_anims(ema) if k == anim), n); s = u(ema, 12); W = {}
    def valor(k):
        q, V, _ = R[k]; q = list(q) if dur <= 255 else list(struct.unpack('>%dH' % (len(q) // 2), q)); return float(np.interp(t, q, [v[0] for v in V]))
    def mundo(i):
        if i in W: return W[i]
        m = np.array(struct.unpack_from('>16f', ema, s + 0x50 + 0x50 * i)).reshape(4, 4).copy(); k = n[i]; r = [(k, 1, e) in R for e in range(3)]
        if any(r):
            (a, b, c) = [np.radians(valor((k, 1, e)) if r[e] else 0) for e in range(3)]; C, S = np.cos, np.sin
            m[:3, :3] = np.array([[1, 0, 0], [0, C(a), S(a)], [0, -S(a), C(a)]]) @ np.array([[C(b), 0, -S(b)], [0, 1, 0], [S(b), 0, C(b)]]) @ np.array([[C(c), S(c), 0], [-S(c), C(c), 0], [0, 0, 1]])
        for e in range(3):
            if (k, 0, e) in R: m[3, e] = valor((k, 0, e))
        p = struct.unpack_from('>h', ema, s + 0x40 + 0x50 * i)[0]; W[i] = m if p < 0 else m @ mundo(p); return W[i]
    return {k: mundo(i)[3, :3] for i, k in enumerate(n)}
F = lambda r, p: struct.unpack_from('>f', r, p)[0]
def segmento(p, q, c):
    d = q - p; t = 0 if not d @ d else min(1, max(0, (c - p) @ d / (d @ d))); return np.linalg.norm(p + t * d - c)
def voo(r, P, NB, alvo):
    """-> acertou? anda o projetil da linha r a partir da pose P contra alvo (cintura; corpo = 3 esferas de 0,35)"""
    a, b, modo = u(r, 24), u(r, 28), h(r, 42); ini = P[NB[a]]; frente = np.array([0, 0, -1.0]); ang = F(r, 148)
    if 0x19 <= modo <= 0x1c or modo == 0xb: d = P[NB[b]] - ini; d = d / np.linalg.norm(d)
    elif modo == 0x12: w = np.radians(ang); d = np.array([np.sin(w), 0, -np.cos(w)])
    else: d = frente
    if modo == 0x10 or 0x19 <= modo <= 0x1c:                # cone de mira: passa a apontar para o adversario se ele estiver dentro
        v = alvo - ini; v = v / np.linalg.norm(v); d = v if d @ v > 1 - min(1, abs(ang) / 90) else d
    p, vida = ini, int(F(r, 128))
    for q in range(vida):
        n = p + d * F(r, 136)
        if F(r, 140) <= 0: return False
        raio = F(r, 140) + (F(r, 160) - F(r, 140)) * q / max(1, vida - 1)
        if any(segmento(p, n, alvo + [0, y, 0]) <= raio + .35 for y in (-.6, 0, .5)): return True
        p = n
    return False
def main(cpk, base, letra, *regras):
    c = Cpk(cpk) if isinstance(cpk, str) else cpk; N = base + letra; fma, ema_ = c.le('resource/chara/%s/%s.fma' % (base, N)), c.le('resource/chara/%s/%s.ema' % (base, N)); NB = ossos(); ruim = []
    V = pe.linhas(dict(emb(dict(emb(c.le('resource/vfx/CHARA/Vfx%sEfct.emb' % N)))[base + 'Param.emb']))[base + '.vst'], 224); A = ema_anims(ema_); num = {h(r, p) for r in V for p in (20, 22)} - {0xffff}
    for i, (w, E) in enumerate(fma_le(fma, TAM)):
        a = w[0] & 0xffff if w[0] >> 16 == 4 else 0xffff
        if a >= len(A): continue
        nome = A[a][0]; tipo = next((x.split('=')[1] for x in regras if nome[4:] in (x.split('=')[0], x.split('=')[0] + '_S')), None)
        if not tipo: continue
        T = [(Q(x), h(x, 8)) for x in E.get(2, []) if h(x, 8) in num]; sai = alcanca(w, E, h(A[a][2], 0), num); ini = 0 if w[2] == 0xffffffff else w[2] >> 16
        if not sai:                                       # parte final de um golpe do ar comeca depois do tiro de proposito: o fim de outro golpe tem de ser o comeco dele
            ok = any(x[3] == w[2] for x, _ in fma_le(fma, TAM) if x[0] == w[0]); print('%3d %-16s comeca em %d, tiro em %s: %s' % (i, nome, ini, T, 'so\' a descida' if ok else 'NAO SAI')); ruim += [] if ok else [i]; continue
        V_ = [(Q_, K_) for Q_, K_ in T if ini <= Q_ < (999 if w[3] == 0xffffffff else w[3] >> 16)]
        for q, k in V_:
            P = pose(ema_, nome, q); no_ar = nome.endswith('_S'); L = [r for r in V if k in (h(r, 20), h(r, 22))]
            # P2 (BAD): quadro sem nenhum colisor real nao e' tiro (todas as linhas do numero com raio 0 nos
            # dois campos, ex. os RDM1-3 e o 'test' do SVR: linhas-fantasma que o jogo nao registra) — pula.
            if not any(F(r, 140) > 0 or F(r, 160) > 0 for r in L): continue
            for vista, alturas in (('3D', (1.04, 1.8)), ('2.5D', (1.04,))):
                for y in alturas:
                    y -= 1.04 * no_ar                         # animacao do ar: a origem e' a cintura do lutador
                    D = [d for d in (1, 2, 3, 4, 5, 6, 8, 10, 12, 14) if any(voo(r, P, NB, np.array([0, y, -float(d)])) for r in L)]
                    ok = {1, 2} <= set(D) and not [d for d in D if d >= 6] if tipo == 'perto' else {2, 3, 4, 5, 6, 8, 10, 12, 14} <= set(D)
                    print('%3d %-16s tiro no quadro %d %s altura %+.2f %s: acerta a %s %s' % (i, nome, q, vista, y, tipo, D, 'ok' if ok else 'ERRADO')); ruim += [] if ok else [i]
    return ruim
if __name__ == '__main__': sys.exit(('ERRADOS: %s' % sorted(set(r))) if (r := main(*sys.argv[1:])) else 0)
