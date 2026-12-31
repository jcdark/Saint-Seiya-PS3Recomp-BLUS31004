"""Confere uma pasta convertida com partes que balançam: python testa_partes_v1.py PASTA
Física legível, todo osso dela existe no modelo, fios em ordem, prévia sem estouro e emendas sem rasgo."""
import sys, numpy as np, biblioteca_v2 as L, partes_v1 as P
m = L.abre_pasta(sys.argv[1]); G = P.le_2ry(next(v for k, v in m.arq.items() if k.endswith('.2ry'))); assert G
for nome, g in G:
    e = P.PARTES[nome]['elos'] + 1; f = len(g['raiz']); assert len(g['ponto']) == e * f and set(g['nomes']) <= set(m.nos), nome
    for q in range(f): n = [m.nos.index(x) for x in g['nomes'][q * e:q * e + e]]; assert all(m.pai[b] == a for a, b in zip(n, n[1:])), nome
usados = {m.nos[i] for i in np.nonzero(m.W.sum(0))[0]}; assert all(any(x.endswith('_x' + n) for x in usados) for n, _ in G), 'parte sem malha'
A = np.concatenate([m.T[:, [0, 1]], m.T[:, [1, 2]], m.T[:, [2, 0]]]); L0 = np.linalg.norm(m.P[A[:, 0]] - m.P[A[:, 1]], axis=1); H = np.c_[m.P, np.ones(len(m.P))]; pior = 0
for a in ('BAS_STAND', 'BAS_RUN', 'ATK_L01', 'ATK_H02', 'BAS_FUKKI'):
    d, M = m.encaixa(m.base, a); assert np.isfinite(M).all(), a
    for q in range(0, d, 4): X = np.einsum('vk,kij,vj->vi', m.W, M[q], H); pior = max(pior, float((np.linalg.norm(X[A[:, 0]] - X[A[:, 1]], axis=1) - L0).max()))
print(m.nos.__len__(), 'ossos;', ', '.join('%s: %d fios' % (n, len(g['raiz'])) for n, g in G), '; maior esticada %.2f m' % pior); assert len(m.nos) <= P.LIMITE and pior < .6; print('PARTES PASSOU')
