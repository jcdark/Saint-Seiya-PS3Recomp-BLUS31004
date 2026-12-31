# -*- coding: utf-8 -*-
"""confere os ossos de asa: posição pedida, animações da base intactas (no_ema confere sozinho) e asa do arquivo igual à da prévia"""
import struct, numpy as np, asas_v1 as AS, biblioteca_v2 as L
from formatos import esqueleto, no
from poseidon_golpes import ema_anims, ema_nos, curvas
ler = lambda n: (L.PACOTE if n in L.PACOTE.f else L.DISCO).le(n); pts = dict(raiz=(.1, .4, .1), topo=(.2, .6, .15), meio=(.3, .1, .2)); e = AS.no_emo(ler('resource/chara/SEY/SEY_00.emo'), pts); n = esqueleto(e); g = [no(e, i) for i in range(len(n))]
W = L.mundo(n, [p for p, _ in g], {k: np.array(m, float).reshape(4, 4) for k, (_, m) in zip(n, g)})
for i, k in enumerate(('raiz', 'topo', 'meio')):
    for l, s in (('L', 1), ('R', -1)): assert np.allclose(W[n.index('%sWing%d' % (l, i + 1))][3, :3], np.array(pts[k]) * [s, 1, 1], atol=1e-4), (l, k)
b = AS.no_ema(L.origem('SEY').b, e); ne = ema_nos(b); pior = passo = 0.
for k, _, x in ema_anims(b):
    d, R = curvas(x, ne)
    for c, v in AS.movimento(k[4:], d).items():
        q = list(R[c][0]) if d <= 255 else struct.unpack('>%dH' % (len(R[c][0]) // 2), R[c][0]); pior = max(pior, abs(np.interp(np.arange(d + 1), q, [z[0] for z in R[c][1]]) - v).max()); passo = max(passo, abs(np.diff(v)).max())
assert pior < 5, pior; print('ASAS PASSOU; prévia x arquivo: até %.1f graus; maior giro em um quadro: %.0f graus' % (pior, passo))
