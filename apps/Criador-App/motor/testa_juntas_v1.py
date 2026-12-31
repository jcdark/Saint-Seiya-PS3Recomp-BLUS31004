# -*- coding: utf-8 -*-
"""python testa_juntas_v1.py   juntas e asas nos modelos carregados: braço dentro da malha do braço, asa só em quem tem, pasta reconhecida"""
import numpy as np, juntas_v1 as JV, biblioteca_v2 as L
for n, p in L.importados().items():
    assert p.startswith(L.IMPORTADOS), 'o ajuste iria para a pasta errada: ' + p
    z = np.load(p + '/bruto.npz'); V, T = z['V'].astype(float), z['T']; J = JV.palpite(V); JV.confere(J); a = JV.asas(V, T, J); Q = np.c_[abs(V[:, 0]), V[:, 1:]]
    for k in ('cotovelo', 'pulso', 'Middle_a'): d = np.linalg.norm(Q[~a] - J[k], axis=1).min(); assert d < .05, (n, k, d)
    if a.any(): assert V[a, 2].max() < J['ombro'][2] and .02 < a.mean() < .6, n
    print(n, 'PASSOU; asa:', int(a.sum()), 'de', len(V), 'pontos')
