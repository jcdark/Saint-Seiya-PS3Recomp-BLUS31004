# -*- coding: utf-8 -*-
"""Animacoes do Poseidon (Bravos, PSD.ema) dentro do IOS.ema do Batalha -> IOSp.ema.
A lista, a ordem e os nomes continuam os do Aiolos. Os valores sao absolutos por osso; os dois corpos tem os mesmos eixos e
diferem 6% no tamanho, entao so' as posicoes mudam. Ossos que so' existem no Poseidon (cabelo, RWeapon1) ficam de fora."""
from montar import *
import poseidon_efeitos as pe
DE, BASE, LETRA = 'PSD', 'IOS', 'p'                       # quem vem do Bravos, sobre qual lutador do Batalha, letra dos arquivos novos
ESCALA = 1.06                                           # tamanho da base / tamanho de quem vem (ficha_personagem.py, secao 1)
ANIM = lambda c, e: 'resource/chara/%s/%s.%s' % (c, c, e)
# especiais: pares pelo ALCANCE, nao pela ordem. Trovao Atomico (perto) <- Tempest (area parada); Flecha (longe) <- Poseidon (projetil)
TROCA = {'SPA_ATOMIC': 'SPA_TEMPEST', 'SPA_ATOMIC_S': 'SPA_TEMPEST_S', 'SPA_ARROW': 'SPA_POSEIDON', 'SPA_ARROW_S': 'SPA_POSEIDON_S',
         'ATK_DL00_B': 'ATK_L00_B', 'ATK_JDL00_B': 'ATK_DL00_B_S', 'ATK_DH00_B': 'ATK_H00_B'}      # variacoes de corrida que o Poseidon nao tem

def ema_nos(b):
    s = u(b, 12); n = h(b, s)
    for i0 in range(2, 16):
        off = u(b, s + 4 * i0)
        try: r = [txt(b, s + u(b, s + off + 4 * i)) for i in range(n)]
        except (ValueError, struct.error): continue
        if all(re.fullmatch(r'[\w\-.]{2,40}', x) for x in r): return r
    raise ValueError('esqueleto da animacao nao reconhecido')

def ema_anims(b):
    """-> [(nome, inicio, bytes ate' a proxima)]"""
    p = [u(b, 32 + 4 * i) for i in range(h(b, 16))]; assert p == sorted(p) and all(p), 'ordem'
    r = []
    for a, f in zip(p, p[1:] + [u(b, 12)]):
        t = a + u(b, a + 12); r.append((b[t + 11:t + 11 + b[t + 10]].decode(), a, b[a:f]))
    return r

def ema_escreve(orig, blocos):
    n = len(blocos); ini = u(orig, 32); s0 = u(orig, 12); out = bytearray(orig[:ini])
    velhos = ema_anims(orig); assert n == len(velhos); pos = []
    for x in blocos: pos.append(len(out)); out += x
    s1 = len(out)
    for i, (p, (_, a, _)) in enumerate(zip(pos, velhos)):
        struct.pack_into('>I', out, 32 + 4 * i, p); struct.pack_into('>I', out, p + 12, a + u(orig, a + 12) - s0 + s1 - p)
    struct.pack_into('>I', out, 12, s1); return bytes(out + orig[s0:])

def trilhas(x):
    """bloco de animacao -> (quadros, [(osso, tipo, bandeiras, passos, bytes dos quadros, indices)], [valores brutos de 4 bytes])"""
    dur, nc, nv = struct.unpack_from('>HHI', x, 0); vo = u(x, 16); V = [x[vo + 4 * i:vo + 4 * i + 4] for i in range(nv)]; L = []
    for i in range(nc):
        c = u(x, 20 + 4 * i); b, t, f, ns, io = struct.unpack_from('>HBBHH', x, c)
        L.append((b, t, f, ns, x[c + 8:c + 8 + ns * (2 if dur > 255 else 1)], struct.unpack_from('>%d%s' % (ns, 'I' if f & 64 else 'H'), x, c + io)))
    return dur, L, V

def converte_anim(x, mapa):
    dur, L, V = trilhas(x); V = list(V); novos = {}; T = []
    for b, t, f, ns, q, ix in L:
        if mapa[b] is None: continue
        if t == 0:                                          # posicao: copia escalada do valor e da tangente
            bits = 30 if f & 64 else 14; y = []
            for i in ix:
                k = i & (1 << bits) - 1
                if (i, bits) not in novos:
                    novos[i, bits] = len(V); V += [struct.pack('>f', struct.unpack('>f', V[k + j])[0] * ESCALA) for j in range(1 + (i >> bits))]
                y.append((i >> bits, novos[i, bits]))
        else: y = [(i >> (30 if f & 64 else 14), i & (1 << (30 if f & 64 else 14)) - 1) for i in ix]
        T.append((mapa[b], t, f, ns, q, y))
    T.sort(key=lambda z: z[0]); return monta_anim(dur, T, V)
def monta_anim(dur, T, V):
    cab = 20 + 4 * len(T); corpo = bytearray(); of = []
    for b, t, f, ns, q, y in T:
        largo = max(k for _, k in y) >= 1 << 14; f = f & ~96 | 64 * largo | 32 * (dur > 255)      # 0x20: quadros de 2 bytes; trocada, o jogo trava
        while (cab + len(corpo)) % 4: corpo.append(0)
        of.append(cab + len(corpo)); al = 4 if largo else 2; io = 8 + len(q) + -(8 + len(q)) % al
        corpo += struct.pack('>HBBHH', b, t, f, ns, io) + q + bytes(io - 8 - len(q))
        corpo += struct.pack('>%d%s' % (ns, 'I' if largo else 'H'), *[a << (30 if largo else 14) | k for a, k in y])
    while (cab + len(corpo)) % 4: corpo.append(0)
    return struct.pack('>HHIIII', dur, len(T), len(V), 0, 0, cab + len(corpo)) + b''.join(struct.pack('>I', o) for o in of) + bytes(corpo) + b''.join(V)

def arma_parada(x, a, V6):
    """animacao do Aiolos com o tridente parado na mao: mesmos quadros, um so' valor por curva de posicao e giro do osso a"""
    dur, L, V = trilhas(x); V = list(V); T = []; feitas = set()
    for b, t, f, ns, q, ix in L:
        bits = 30 if f & 64 else 14; y = [(i >> bits, i & (1 << bits) - 1) for i in ix]
        if b == a and t < 2: feitas.add((t, f & 3)); y = [(0, len(V))] * ns; V.append(struct.pack('>f', V6[t, f & 3]))
        T.append((b, t, f, ns, q, y))
    if not feitas: return x
    assert len(feitas) == 6, feitas; return monta_anim(dur, T, V)

def curvas(x, nomes):
    """para conferir: {(osso, tipo, eixo): (quadros, [(valor, tangente)])}"""
    dur, L, V = trilhas(x); R = {}; g = lambda i: struct.unpack('>f', V[i])[0]
    for b, t, f, ns, q, ix in L:
        bits = 30 if f & 64 else 14
        R[nomes[b], t, f & 3] = (q, [tuple(g((i & (1 << bits) - 1) + j) for j in range(1 + (i >> bits))) for i in ix], f & ~64)
    return dur, R

def mao(bs):
    """-> (medidas do tridente, {(posicao ou giro, eixo): valor na pose parada do Poseidon})"""
    Q = bs.le(ANIM(DE, 'ema')); x = next(x for n, _, x in ema_anims(Q) if n == DE + '_BAS_STAND'); _, R = curvas(x, ema_nos(Q))
    return pe.medidas(bs.le('resource/chara/%s/%s_00.emo' % (DE, DE)), ESCALA), {(t, e): R[pe.ARMA, t, e][1][0][0] * (ESCALA if t == 0 else 1) for t in (0, 1) for e in range(3)}
def ema_cena(orig, bs):
    """animacoes de cena do Aiolos (Big Bang, entrada): as dele, com o tridente parado na mao"""
    n = ema_nos(orig); A = ema_anims(orig); med, V6 = mao(bs); assert ema_escreve(orig, [x for *_, x in A]) == orig
    r = ema_escreve(orig, [arma_parada(x, n.index(pe.ARMA), V6) for *_, x in A]); r = pe.arma(r, u(r, 12), n, med, False)
    for (k, _, x), (_, _, y) in zip(A, ema_anims(r)):
        (d, a), (e, b) = curvas(x, n), curvas(y, n); assert d == e and a.keys() == b.keys() and all(a[z] == b[z] for z in a if z[0] != pe.ARMA or z[1] == 2), k
    return r

def ema(sb, bs):
    """-> (IOSp.ema, {animacao do IOS: animacao do PSD})"""
    I, Q = sb.le(ANIM(BASE, 'ema')), bs.le(ANIM(DE, 'ema'))
    ni, nq = ema_nos(I), ema_nos(Q); A, B = ema_anims(I), {n: x for n, _, x in ema_anims(Q)}
    assert ema_escreve(I, [x for *_, x in A]) == I, 'reescrita do original'
    fora = lambda n: n not in ni or 'hair' in n.lower() or n.startswith(('SCD', 'VFX'))
    med, V6 = mao(bs)
    mapa = [None if fora(n) else ni.index(n) for n in nq]; feito = {}; bl = []
    for n, _, x in A:
        k = DE + '_' + TROCA.get(n[4:], n[4:])
        if k in B: x = converte_anim(B[k], mapa); feito[n] = k
        else: x = arma_parada(x, ni.index(pe.ARMA), V6)
        bl.append(x)
    out = ema_escreve(I, bl); out = pe.arma(out, u(out, 12), ni, med, False); velho = {m: y for m, _, y in A}
    for n, _, x in ema_anims(out):                         # relido do arquivo pronto e comparado curva a curva
        if n not in feito:                                  # so' a mao da arma muda
            (d, r), (d0, r0) = curvas(x, ni), curvas(velho[n], ni); assert d == d0 and r.keys() == r0.keys()
            for k in r: assert all(abs(v[0] - V6[k[1], k[2]]) < 1e-5 for v in r[k][1]) if k[0] == pe.ARMA and k[1] < 2 else r[k] == r0[k], (n, k)
            continue
        (d, r), (d0, r0) = curvas(x, ni), curvas(B[feito[n]], nq); r0 = {k: v for k, v in r0.items() if not fora(k[0])}
        assert d == d0 and r.keys() == r0.keys() and len(r) > 300, n
        for k in r:
            e = ESCALA if k[1] == 0 else 1
            assert r[k][0] == r0[k][0] and r[k][2] == r0[k][2] and all(len(a) == len(b) and np.allclose(a, np.array(b) * e, atol=1e-5) for a, b in zip(r[k][1], r0[k][1])), (n, k)
    return out, feito


# ---- golpes (.fma): cada entrada = animacao + listas de eventos (quadro nos 2 primeiros bytes)
TAM = {0: 20, 1: 36, 2: 40, 3: 16, 4: 16, 5: 8, 6: 12, 7: 16, 8: 12, 9: 12, 10: 8, 11: 8, 12: 12, 13: 8, 14: 12, 15: 12}      # Batalha
TAM_B = {**TAM, 15: 40, 16: 8, 17: 100, 18: 100, 19: 36, 20: 60, 21: 16}                                                        # Bravos
def fma_le(d, T):
    """-> [(17 palavras, {tipo: [registros]})]"""
    r = []
    for i in range(u(d, 4)):
        w = struct.unpack_from('>17I', d, 32 + 68 * i); E = {}
        for j in range(w[15]): t, n, o = struct.unpack_from('>HHI', d, w[16] + 8 * j); E[t] = [d[o + k * T[t]:o + k * T[t] + T[t]] for k in range(n)]
        r.append((w, E))
    return r
def fma_escreve(d, L):
    n = len(L); cab, vet = bytearray(), bytearray(); li = 32 + 68 * n; ve = li + 8 * sum(len(E) for _, E in L); out = bytearray(d[:32])
    for w, E in L:
        out += struct.pack('>17I', *w[:15], len(E), li + len(cab) if E else w[16])
        for t in sorted(E): cab += struct.pack('>HHI', t, len(E[t]), ve + len(vet)); vet += b''.join(E[t])
    return bytes(out + cab + vet)
Q = lambda x: h(x, 0)                                   # quadro do evento
def marcos(E, fim):
    """(primeiro acerto liga, ultimo acerto desliga, pode emendar outro golpe, deixa de poder) ou None no que faltar"""
    g, c = E.get(0, []), E.get(11, [])
    on, off = [Q(x) for x in g if x[2]], [Q(x) for x in g if not x[2]]; a, b = [Q(x) for x in c if x[2]], [Q(x) for x in c if not x[2]]
    return (min(on) if on else None, max(off) if off else None, min(a) if a else None, max(b) if b else None)
def tempos(E, F, dI, dP, disparo):
    """-> funcao quadro do Aiolos -> quadro do Poseidon, por trechos retos entre os marcos dos dois"""
    P = [(0, 0)]; a, b = marcos(E, dI), list(marcos(F, dP)); n = sum(1 for x in E.get(0, []) if x[2])
    if a[0] is not None and b[0] is not None:
        b[0] = max(b[0], 1)                                 # o Hades tem golpe que ja' comeca acertando
        b[1] = min((Q(x) for x in F[0] if not x[2] and Q(x) > b[0]), default=None)          # so' o primeiro acerto do Poseidon
        P += [(a[0], b[0]), (max(a[1] or 0, a[0] + 1), max(b[1] or 0, b[0] + 5 * n))]
        if a[2] is not None and b[2] is not None and a[2] > P[-1][0]: P.append((a[2], max(b[2], P[-1][1] + 1)))
    elif disparo: P.append(disparo)
    if dI > P[-1][0]: P.append((dI, max(dP, P[-1][1] + 1)))
    x, y = zip(*P); assert list(x) == sorted(set(x)) and list(y) == sorted(set(y)), P
    return lambda q: int(round(float(np.interp(q, x, y)))) + max(0, q - x[-1])
# quadro em que o especial sai: Aiolos -> Poseidon (som e efeito do disparo nos dois .fma)
DISPARO = {'SPA_ATOMIC': (83, 50), 'SPA_ATOMIC_S': (61, 44), 'SPA_ARROW': (157, 50), 'SPA_ARROW_S': (157, 39)}
def alcanca(w, E, dur, projetil):
    """acertos e projeteis que o golpe chega a soltar: os que ficam entre o quadro em que ele comeca, o quadro em que acaba e o fim da animacao"""
    a = 0 if w[2] == 0xffffffff else w[2] >> 16; b = dur if w[3] == 0xffffffff else min(dur, w[3] >> 16)
    return sorted([(0, x[2:]) for x in E.get(0, []) if x[2] and a <= Q(x) < b] + [(2, x[2:]) for x in E.get(2, []) if h(x, 8) in projetil and a <= Q(x) < b])
def golpes(orig, sb, bs):
    """Os golpes, danos e botoes continuam os do Aiolos; o quadro de cada evento passa para o tempo da animacao do Poseidon, com as
    velocidades (tipo 8) do Poseidon."""
    I, Qe = sb.le(ANIM(BASE, 'ema')), bs.le(ANIM(DE, 'ema')); L = fma_le(orig, TAM); B = fma_le(bs.le(ANIM(DE, 'fma')), TAM_B)
    x = fma_escreve(orig, L); assert [(w[:16], E) for w, E in fma_le(x, TAM)] == [(w[:16], E) for w, E in L] and len(x) == len(orig), 'reescrita'
    an, aq = ema_anims(I), ema_anims(Qe); nq = [n for n, *_ in aq]; dur = lambda x: h(x, 0); out, rel = [], []
    anim = lambda w: w[0] & 0xffff if w[0] >> 16 == 4 else -1; tiros = pe.do_projetil(sb)
    for i, (w, E) in enumerate(L):
        a = anim(w); n = an[a][0][4:] if 0 <= a < len(an) else ''; k = DE + '_' + TROCA.get(n, n)
        if k not in nq: out.append((w, E)); continue
        j = nq.index(k); ref = [q for q, (v, _) in enumerate(B) if anim(v) == j]
        if not ref: out.append((w, E)); rel.append('%d %s: sem golpe de referencia' % (i, n)); continue
        m = sum(anim(v) == a for v, _ in L[:i]) if n in DISPARO else 0      # mesma variante do especial (normal, rapida)
        F = B[i][1] if i in ref else B[ref[m if m < len(ref) else 0]][1]; g = tempos(E, F, dur(an[a][2]), dur(aq[j][2]), DISPARO.get(n)); N = {}
        # quadros em que o golpe comeca, acaba e recomeca (palavras 2 a 4) tambem sao do tempo do Aiolos. Sem isto a Flecha carregada comecava no quadro 152,
        # depois do tiro (53), e nao soltava nada
        w = w[:2] + tuple(x if x == 0xffffffff else g(x >> 16) << 16 | x & 0xffff for x in w[2:5]) + w[5:]
        for t, R in E.items():
            if t in (2, 8): continue
            N[t] = [struct.pack('>H', g(Q(x))) + x[2:] for x in R]
            if t == 0:                                  # janela de acerto nunca com menos de 2 quadros
                ab = {}
                for z, x in enumerate(N[t]):
                    if x[2]: ab[x[3]] = Q(x)
                    elif x[3] in ab and Q(x) < ab[x[3]] + 2: N[t][z] = struct.pack('>H', ab[x[3]] + 2) + x[2:]
            if t == 1 and 'ARROW' in n:                 # virar para o adversario: 14 quadros antes do tiro, como o cometa do Seiya (encolhida, a janela de 1 quadro era pulada)
                N[t][-2] = struct.pack('>H', max(Q(N[t][-1]) - 14, Q(N[t][-3]) + 1 if len(N[t]) > 2 else 0, *[(w[2] >> 16) + 1] * (Q(N[t][-1]) > w[2] >> 16 != 0xffff))) + N[t][-2][2:]
            N[t].sort(key=Q)
        if 8 in F: N[8] = F[8]
        v2 = pe.eventos(sb, bs, E, F, n in DISPARO, g)
        if v2 or 2 in E: N[2] = v2
        out.append((w, N)); m = marcos(N, 0); rel.append('%d %s <- %s: acerto %s-%s, emenda %s' % (i, n, k, m[0], m[1], m[2]))
    r = fma_escreve(orig, out); assert [(w[:15], E) for w, E in fma_le(r, TAM)] == [(w[:15], E) for w, E in out]
    for (w, E), (v, N) in zip(L, out):
        assert w[:2] + w[5:15] == v[:2] + v[5:15] and [x == 0xffffffff for x in w[2:5]] == [x == 0xffffffff for x in v[2:5]]
        a = anim(w); n = an[a][0][4:] if 0 <= a < len(an) else ''; k = DE + '_' + TROCA.get(n, n)
        if a >= 0 and a < len(an): assert alcanca(w, E, dur(an[a][2]), tiros) == alcanca(v, N, dur(aq[nq.index(k)][2] if k in nq else an[a][2]), tiros), ('golpe que deixou de sair', n)
        assert {t: len(x) for t, x in E.items() if t not in (2, 8)} == {t: len(x) for t, x in N.items() if t not in (2, 8)} and all(sorted(y[2:] for y in E[t]) == sorted(y[2:] for y in N[t]) for t in E if t not in (2, 8))
        for p in {x[3] for x in N.get(0, [])}:
            z = [(Q(x), x[2]) for x in N[0] if x[3] == p]; assert all(b[0] > a[0] for a, b in zip(z, z[1:]) if a[1] and not b[1]), z
    return r, rel

# ---- voz e sons: os nomes e numeros continuam os do BT_IOS_*, porque os golpes chamam por eles; so' a gravacao muda
VOZ = {**{i: i for i in range(25)},                      # golpes e dano: mesma ordem nos dois (VoiceId.vit e .fma do Bravos)
       25: 35, 26: 61, 27: 30, 28: 33, 29: 32, 30: 39, 31: 51, 32: 59, 33: 50, 34: 58, 35: 54, 36: 36, 37: 47, 38: 47, 39: 30, 40: 31, 41: 52, 42: 55, 43: 42,
       44: 38, 45: 39, 46: 42, 47: 53, 48: 40, 49: 40, 50: 41, 70: 106, 71: 101, 72: 113,
       100: 76, 101: 62, 102: 63, 103: 106, 104: 100, 105: 85, 106: 117, 107: 119, 108: 70, 109: 64, 110: 67, 111: 74, 112: 98, 113: 65, 114: 102, 115: 75,
       116: 88, 118: 110, 119: 109, 120: 108}
SOM = {0: 19, 1: 13, 2: 19, 3: 16}                       # preparo e disparo dos dois especiais
def regravador():
    sys.path.insert(0, os.path.join(RAIZ, 'dublagem', 'ferramentas_dublagem_v1')); import regrava, awb; return regrava, awb
def afs2(b):
    assert b[:4] == b'AFS2'; sz, ids, al = b[5], b[6], struct.unpack_from('<H', b, 12)[0]; n = struct.unpack_from('<I', b, 8)[0]; o = 16 + ids * n
    I = [int.from_bytes(b[16 + ids * i:16 + ids * i + ids], 'little') for i in range(n)]; O = [int.from_bytes(b[o + sz * i:o + sz * i + sz], 'little') for i in range(n + 1)]
    return {I[k]: b[O[k] + -O[k] % al:O[k + 1]] for k in range(n)}
def cues(R, W, acb):
    """-> {numero: [(streaming, id da onda)]}, seguindo cue > sequencia > trilha > sintese > onda"""
    a = R.Utf(acb); r = a.rows[0]; T = {k: R.Utf(r[k]) for k in ('CueTable', 'WaveformTable', 'SequenceTable', 'TrackTable', 'CommandTable', 'SynthTable') if r.get(k)}
    wf = T['WaveformTable']; out = {}
    def onda(t, j):
        if t == 1: return [j]
        if t == 2: return [k for x, y in struct.iter_unpack('>HH', T['SynthTable'].get('ReferenceItems', j)) for k in onda(x, y)]
        if t != 3: return []
        z = []
        for (q,) in struct.iter_unpack('>H', T['SequenceTable'].get('TrackIndex', j)):
            e = T['TrackTable'].get('EventIndex', q); c = T['CommandTable'].get('Command', e) if e != 65535 else b''; p = 0
            while p + 3 <= len(c):
                k, l = struct.unpack_from('>HB', c, p)
                if k in (2000, 2003): z += onda(*struct.unpack_from('>HH', c, p + 3))
                p += 3 + l
        return z
    C = T['CueTable']
    for i in range(len(C.rows)): out[C.get('CueId', i)] = [(wf.get('Streaming', k) or 0, wf.get('Id', k)) for k in onda(C.get('ReferenceType', i), C.get('ReferenceIndex', i))]
    return out
def hca13(R, novo, orig):
    """regrava.hca13 para qualquer numero de canais: cabecalho 1.2 ou 1.3 do Batalha, audio do Bravos sem recodificar. Exige os mesmos parametros."""
    from hinfo import info
    n, o = info(novo), info(orig); d, c = o['dec'], n['comp']
    assert o['ver'] in ('0x102', '0x103') and n['ver'] == '0x200' and n['hdr'] == o['hdr'] == 96 and (n['ch'], n['sr']) == (o['ch'], o['sr']), (n, o)
    assert c[:3] == d[:3] and c[5] - 1 == d[3] and c[6] == 128 and c[7] == 0 and o['ath'] == n.get('ath', 0) == 0 and o['ciph'] == n['ciph'] == 0, (n, o)
    x = bytearray(orig[:94]); p = x.index(b'fmt\0'); x[p + 8:p + 16] = novo[novo.index(b'fmt\0') + 8:][:8]
    return bytes(x) + struct.pack('>H', R.crc16(x)) + novo[96:]
def encaixa(R, novo, orig):
    """a onda no formato do banco da base: copia direta quando os parametros sao os mesmos; so' codifica de novo quando a taxa e' outra"""
    from hinfo import info
    n, o = info(novo), info(orig)
    if n['ver'] == o['ver'] and n.get('dec') == o['dec'] and (n['ch'], n['sr'], n['ath'], n['ciph']) == (o['ch'], o['sr'], o['ath'], o['ciph']): return novo
    if n['sr'] != o['sr']: import dublagem_batalha as db; return db.codifica([(db.limpo(novo, o['sr']), orig)])[0]
    return hca13(R, novo, orig)
def banco(acb, awb_, fonte, mapa):
    """troca as ondas de acb/awb pelas de fonte (acb do Poseidon), pelo mapa de numeros -> (acb, awb ou None, linhas)"""
    R, W = regravador(); a, b = cues(R, W, acb), cues(R, W, fonte); F = afs2(R.Utf(fonte).rows[0]['AwbFile']); q = R.Utf(acb).rows[0]['AwbFile']
    H = {0: W.awb(q) if q else {}, 1: W.awb(awb_) if awb_ else {}}; N = {0: {}, 1: {}}
    for c, p in mapa.items():
        (s, i), = a[c]; o = [x for x in b[p]][0][1]; x = encaixa(R, F[o], H[s][i]); assert N[s].get(i, x) == x, ('onda usada por duas falas', c); N[s][i] = x
    e = R.grava_awb(awb_, N[1]) if N[1] else None; t, _ = R.grava_acb(acb, N[0], e, N[1]); d = t.bytes(); z = cues(R, W, d); assert z == a
    M = {0: W.awb(R.Utf(d).rows[0]['AwbFile']), 1: W.awb(e) if e else {}}                 # relido do arquivo pronto
    for c, p in mapa.items(): (s, i), = z[c]; assert M[s][i][96:] == N[s][i][96:], c
    assert all(M[s][i] == H[s][i] for s in (0, 1) for i in H[s] if i not in N[s] and M[s])
    sobra = sorted(c for c, o in a.items() if o and not any(i in N[s] for s, i in o))
    return d, e, sobra

def arquivos(sb, bs):
    """-> ({nome: bytes} dos dois pacotes, {nome: bytes} japones, {nome: bytes} portugues, relatorio)"""
    al = Cpk(os.path.join(ALMA, 'localize.cpk')); C, S = 'resource/chara/%s/%s' % (BASE, BASE), 'resource/sound_sa/BT_' + BASE; N, T = C + LETRA, S + LETRA; com, rel = {}, []
    com[N + '.ema'], f = ema(sb, bs); rel.append('animacoes: ' + ', '.join('%s<-%s' % x for x in f.items()))
    for s in ('', '_BOSS'): com[N + s + '.fma'], r = golpes(sb.le(C + s + '.fma'), sb, bs); rel += r if not s else []
    us = {h(x, 8) for s in ('', '_BOSS') for _, E in fma_le(com[N + s + '.fma'], TAM) for x in E.get(2, []) if pe.SOMA <= h(x, 8) < 0x3e8}
    com['resource/vfx/CHARA/Vfx%sEfct.emb' % (BASE + LETRA)], f = pe.arquivo(sb, bs, us); rel.append('efeitos: ' + ', '.join(f))
    for s in ('.bba.ema', '.dem01.ema'):
        if C + s in sb.f: com[N + s] = ema_cena(sb.le(C + s), bs)
    com[T + '_SE.acb'], e, k = banco(sb.le(S + '_SE.acb'), None, bs.le('resource/sound/BT_%s_SE.acb' % DE), SOM); assert not k and not e
    v = []
    for p in ('', 'BR/'):
        a, w, k = banco(sb.le(S + '_VC.acb'), sb.le(S + '_VC.awb'), al.le('resource/sound/%sBT_%s_VC.acb' % (p, DE)), VOZ); v.append({T + '_VC.acb': a, T + '_VC.awb': w}); rel.append('falas sem troca: %s' % k)
    return com, *v, rel

if __name__ == '__main__':
    sb, bs = (Cpk(os.path.join(p, 'resource.cpk')) for p in (JOGO, BRAVOS)); c, j, p, r = arquivos(sb, bs)
    assert not (set(c) | set(j)) & set(sb.f); print('\n'.join(x[:300] for x in r)); [print(k, len(d)) for m in (c, j, p) for k, d in m.items()]
    if sys.argv[1:]:
        for n, m in (('jp', {**c, **j}), ('br', {**c, **p})):
            for k, d in m.items(): q = os.path.join(sys.argv[1], n, *k.split('/')); assert not os.path.exists(q); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(d)
