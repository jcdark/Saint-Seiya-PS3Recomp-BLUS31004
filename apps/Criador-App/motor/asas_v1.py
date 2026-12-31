# -*- coding: utf-8 -*-
"""Ossos de asa: Back, LWing1-3 e RWing1-3 acrescentados no FIM do esqueleto da base (a ordem dos outros não muda), com os nomes e os movimentos do Aiolos.
O jogo liga modelo e animação pelo nome do osso. A pose parada do Aiolos corresponde à asa como ela veio no modelo."""
import struct, zlib
import numpy as np
import biblioteca_v2 as L, juntas_v1 as JV      # a biblioteca primeiro: é ela que acha os leitores do jogo
from poseidon_golpes import ema_nos, ema_anims, ema_escreve, trilhas, monta_anim, curvas
from formatos import esqueleto, no, u, h, grupos
OSSOS = ['Back'] + [l + 'Wing%d' % i for l in 'LR' for i in (1, 2, 3)]; PAI = dict(Back='Chest', **{l + 'Wing%d' % i: l + 'Wing%d' % (i - 1) if i > 1 else 'Back' for l in 'LR' for i in (1, 2, 3)})

_aiolos = lambda: L.origem('IOS')
def locais(chest, pts):
    """-> {osso: matriz local 4x4}. chest: matriz do peito em repouso; pts: {raiz, topo, meio} do lado esquerdo, no espaço do jogo"""
    io = _aiolos(); _, P = io.curvas('BAS_STAND'); P = {k: v[:1] for k, v in P.items()}; W, r = {'Chest': chest}, {}
    for k in OSSOS:
        m = L.local_quadros(io.local[k], P, k, 1, io.local[k], 1.)[0] if k in io.local else np.eye(4)
        if k != 'Back': p = np.array(pts[('raiz', 'topo', 'meio')[int(k[-1]) - 1]], float) * [1 if k[0] == 'L' else -1, 1, 1]; w = W[PAI[k]]; m[3, :3] = (p - w[3, :3]) @ np.linalg.inv(w[:3, :3])
        r[k] = m; W[k] = m @ W[PAI[k]]
    return r
def bloco(b, s, fim, nomes, loc, inversas, novos=OSSOS, pais=PAI):
    """bloco do esqueleto b[s:fim] com os ossos novos no fim -> bytes"""
    n, q = len(nomes), len(novos); assert not set(novos) & set(nomes); todos = nomes + list(novos); c = list(struct.unpack_from('>16I', b, s)); T, N, I, K = c[6], c[3], c[7], c[8]; assert c[2] == 0x40 and T == 0x40 + 80 * n and N == T + 8 * n and (I > 0) == inversas
    pos = bytearray(b[s + 0x40:s + T]); g = lambda i, k: struct.unpack_from('>h', pos, 80 * i + 2 * k)[0]
    for k in novos: pos += struct.pack('>8h', todos.index(pais[k]), -1, -1, -1, -1, 0 if inversas else 1, 0, 0) + loc[k].astype('>f4').tobytes()
    for k in novos:                                         # 0 pai, 1 primeiro filho, 2 irmão
        i, a = todos.index(k), todos.index(pais[k])
        if g(a, 1) < 0: struct.pack_into('>h', pos, 80 * a + 2, i); continue
        x = g(a, 1)
        while g(x, 2) >= 0: x = g(x, 2)
        struct.pack_into('>h', pos, 80 * x + 4, i)
    out = bytearray(64) + pos; c[6] = len(out); out += b[s + T:s + N] + struct.pack('>II', 0, 0xffff0000) * q; c[3] = len(out); ini = len(out) + 4 * (n + q); tx = b''; p = []
    for k in todos: p.append(ini + len(tx)); tx += k.encode('latin1') + b'\0'
    out += struct.pack('>%dI' % len(p), *p) + tx; out += bytes(-len(out) % 16)
    if inversas:
        W = {}
        def w(i):
            if i not in W: m = np.frombuffer(bytes(pos), '>f4', 16, 80 * i + 16).reshape(4, 4).astype(float); a = g(i, 0); W[i] = m if a < 0 else m @ w(a)
            return W[i]
        c[7] = len(out); out += b[s + I:s + I + 64 * n] + b''.join(np.linalg.inv(w(n + i)).astype('>f4').tobytes() for i in range(q))
    c[8] = len(out); out += b[s + K:fim]; c[0] = (n + q) << 16 | c[0] & 0xffff; c[14] = zlib.crc32(bytes(pos)); c[15] = zlib.crc32(tx)      # c[14:16]: identidade do esqueleto; repetida, o jogo poderia usar a do Seiya
    struct.pack_into('>16I', out, 0, *c); return bytes(out)
def no_emo(b, pts):
    """modelo da base com os ossos de asa"""
    from modelo_externo_v2 import repouso
    return poe_nos(b, locais(np.array(repouso(b)[esqueleto(b).index('Chest')], float), pts), PAI)
def poe_nos(b, loc, pais):
    """.emo com ossos a mais no fim do esqueleto"""
    n = esqueleto(b); s, v = u(b, 16), u(b, 20); novos = list(loc); x = bloco(b, s, v, n, loc, True, novos, pais); x += bytes(-(len(x) - (v - s)) % 256); d = len(x) - (v - s); r = bytearray(b[:s] + x + b[v:]); struct.pack_into('>I', r, 20, v + d)
    for m in {m for _, _, w in grupos(b) for _, ms in w.values() for m in ms}: struct.pack_into('>I', r, m + 20, u(b, m + 20) + d)
    r = bytes(r); assert esqueleto(r) == n + novos and all(no(r, i)[1] == no(b, i)[1] for i in range(len(n))); return r

def doador(a, tem):
    """movimento do Aiolos que move a asa no movimento `a`, ou None: asa parada"""
    s = a[:-2] if a.endswith('_S') else a
    for x in (a, s, s.replace('01_B', '00_B'), dict(L04='ATK_L01', L05='ATK_L03').get(s[4:]) if s[:4] == 'ATK_' else None, 'SPA_ATOMIC' if s in ('SPA_RYUSEI', 'SPA_SUISEI', 'SPA_ROLLING') else None):
        if x in tem: return x
def movimento(a, dur):
    """-> {(osso, 1, eixo): ângulo em cada quadro}, o do Aiolos esticado para `dur` quadros"""
    io = _aiolos(); d = doador(a, io.anims)
    if not d or not dur: return {}
    n, R = io.curvas(d); j = np.bartlett(11)[1:-1]; j /= j.sum()
    def liso(v): v = np.interp(np.linspace(0, n, dur + 1), np.arange(n + 1), np.unwrap(v, period=360)); return np.convolve(np.pad(v, 4, 'edge'), j, 'valid')      # ele tem chicotadas de um quadro, casadas com o giro do corpo dele: aqui viravam tremida
    return {k: liso(v) for k, v in R.items() if k[0] in OSSOS and k[1] == 1}
def no_ema(b, emo):
    """animações da base com os ossos novos e o movimento das asas. emo: o modelo já com eles, de onde vem o repouso"""
    n = ema_nos(b); ne = esqueleto(emo); loc = {k: np.array(no(emo, ne.index(k))[1], float).reshape(4, 4) for k in OSSOS}; A = ema_anims(b); assert ema_escreve(b, [x for *_, x in A]) == b; bl = []
    for k, _, x in A:
        dur, Tr, V = trilhas(x); V = list(V); T = []
        for o, t, f, ns, q, ix in Tr: bits = 30 if f & 64 else 14; T.append((o, t, f, ns, q, [(i >> bits, i & (1 << bits) - 1) for i in ix]))
        for (o, t, e), v in sorted(movimento(k[4:], dur).items()):
            Q = [0, dur] if np.ptp(v) < .05 else sorted({*range(0, dur, 2), dur}); T.append((len(n) + OSSOS.index(o), t, e, len(Q), struct.pack('>%d%s' % (len(Q), 'H' if dur > 255 else 'B'), *Q), [(0, len(V) + i) for i in range(len(Q))])); V += [struct.pack('>f', float(v[i])) for i in Q]
        T.sort(key=lambda z: z[0]); bl.append(monta_anim(dur, T, V) if len(T) > len(Tr) else x)
    r = ema_escreve(b, bl); s = u(r, 12); fim = min(a + u(r, a + 12) for _, a, _ in ema_anims(r)); x = bloco(r, s, fim, n, loc, False); d = len(x) - (fim - s); y = bytearray(r[:s] + x + r[fim:])
    for _, a, _ in ema_anims(r): struct.pack_into('>I', y, a + 12, u(r, a + 12) + d)
    y = bytes(y); assert ema_nos(y) == n + OSSOS; N = {k: z for k, _, z in ema_anims(y)}; assert list(N) == list({k: 0 for k, *_ in A})
    for k, _, x in A:                                       # relido: o que é da base não mudou
        (d0, R0), (d1, R1) = curvas(x, n), curvas(N[k], n + OSSOS); assert d0 == d1 and all(R1[c][0] == R0[c][0] and R1[c][1] == R0[c][1] for c in R0), k
    return y

def palpite(V, T, J):
    """pontos da asa esquerda na malha, ou None se não há asa"""
    m = JV.asas(V, T, J) & (V[:, 0] > 0)
    if m.sum() < 15: return None
    A = V[m]; topo = A[A[:, 1] >= np.quantile(A[:, 1], .97)].mean(0); d = np.linalg.norm(A - topo, axis=1); ponta = A[d >= np.quantile(d, .985)].mean(0); f = A[abs(A[:, 1] - (topo[1] * .62 + ponta[1] * .38)) < .05]; meio = f.mean(0) if len(f) else (topo + ponta) / 2
    r = A[(A[:, 0] < .14) & (abs(A[:, 1] - J['ombro'][1]) < .12)]; raiz = r.mean(0) if len(r) else np.array([.07, J['ombro'][1] - .02, topo[2]]); return {'asa_' + k: v.round(4).tolist() for k, v in zip(('raiz', 'topo', 'meio', 'ponta'), (raiz, topo, meio, ponta))}
PADRAO = dict(asa_raiz=[.07, .74, -.06], asa_topo=[.15, .92, -.08], asa_meio=[.18, .65, -.08], asa_ponta=[.32, .25, -.14])      # quando a asa não foi reconhecida
def mascara(V, T, J):
    """vértices de asa para os pontos do editor. Sem asa reconhecida, vale o que está atrás do corpo e perto dos pontos"""
    m = JV.asas(V, T, J)
    if m.any(): return m
    Q = np.c_[abs(V[:, 0]), V[:, 1:]]; b = [J[k] for k in ('Middle_b', 'pulso', 'cotovelo', 'ombro')]; c = [J[k] for k in JV.ASA]; perto = lambda x: np.min([JV.dist_osso(Q, i, j) for i, j in zip(x, x[1:])], 0); m = (perto(c) < .1) & (perto(b) > .055) & (Q[:, 0] > .05) & (V[:, 2] < J['ombro'][2] - .03)
    for k, n in (('asa_topo', 'Asa: topo'), ('asa_meio', 'Asa: meio'), ('asa_ponta', 'Asa: ponta')):
        if (m & (np.linalg.norm(Q - J[k], axis=1) < .1)).sum() < 3: raise ValueError('não há asa na malha perto do ponto "%s". Ponha os pontos sobre a asa ou escolha o esqueleto Comum' % n)
    return m
def pesos(V, T, asa, pts):
    """peso de cada ponto da asa nos três ossos do lado dele, alisado para a pena não quebrar -> [ponto, OSSOS]"""
    W = np.zeros((len(V), len(OSSOS))); Q = np.c_[abs(V[:, 0]), V[:, 1:]]; c = [np.array(pts['asa_' + k], float) for k in ('raiz', 'topo', 'meio', 'ponta')]
    w = np.stack([1 / (JV.dist_osso(Q, a, b) + .01) ** 4 for a, b in zip(c, c[1:])], 1); w /= w.sum(1)[:, None]
    A = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); A = A[asa[A].all(1)]
    for _ in range(12):
        s, g = np.zeros_like(w), np.zeros(len(V))
        for i, j in ((0, 1), (1, 0)): np.add.at(s, A[:, i], w[A[:, j]]); np.add.at(g, A[:, i], 1)
        w = np.where(g[:, None] > 0, (w + s / np.maximum(g, 1)[:, None]) / 2, w)
    for l, x in ((1, V[:, 0] > 0), (4, V[:, 0] <= 0)): W[np.ix_(asa & x, range(l, l + 3))] = w[asa & x]
    return W
