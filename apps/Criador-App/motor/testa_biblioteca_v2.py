# -*- coding: utf-8 -*-
"""Conferência do motor, sem abrir o jogo: python testa_biblioteca_v2.py [PARTE DE]
PARTE DE (ex.: 0 4) encaixa só um quarto das animações, para rodar as quatro partes ao mesmo tempo."""
import collections, os, sys, tempfile, time
import numpy as np
import biblioteca_v2 as L, bravos_golpes as B

PARTE, DE = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (0, 1)
m = L.abre_modelo('tenma_v1'); ema = L.origem('SEY').b
# 1. animação do próprio dono: igual ao cálculo já usado nas conferências do projeto
pior = 0
for a in ('BAS_STAND', 'BAS_RUN', 'ATK_L05', 'ATK_H02', 'SPA_RYUSEI'):
    if a not in L.origem('SEY').anims: print('  sem', a); continue
    dur, S = m.encaixa('SEY', a)
    for q in (0, dur // 2, dur):
        W = B.matrizes(ema, 'SEY_' + a, q)
        for i, k in enumerate(m.nos):
            if k in W: pior = max(pior, abs((m.R0[i] @ np.c_[S[q, i].T, [0, 0, 0, 1]]) - W[k]).max())
print('proprio dono: maior diferenca', pior); assert pior < 1e-4
# 2. corpo de um, animação de todos: sem estouro, e os pés parados perto do chão
t = time.time(); chao = {}; n = 0; ruim = []
meus = set() if 'resto' in sys.argv else set(L.lutadores()[PARTE::DE])      # por lutador: abrir cada um custa uns 2 s, então nenhum pode cair em duas partes
for x in [x for x in L.indice() if x['l'] in meus]:
    try: dur, S = m.encaixa(x['l'], x['a'])
    except Exception as e: ruim.append((x['l'], x['a'], repr(e)[:80])); continue
    n += 1
    if not np.isfinite(S).all(): ruim.append((x['l'], x['a'], 'nao finito'))
    if x['a'] == 'BAS_STAND': i = [m.nos.index(k) for k in ('RFoot', 'LFoot')]; chao[x['l']] = min((np.r_[m.R0[j][3, :3], 1] @ S[0, j].T)[1] for j in i)
    m.cache.clear()
print(n, 'animacoes encaixadas em %.0f s; falhas:' % (time.time() - t), ruim); assert not ruim
print('altura do pe parado:', {k: round(float(v), 3) for k, v in chao.items()})
print('PASSOU encaixe', PARTE); c = collections.Counter(x['a'][:3] for x in L.indice()); print('por tipo', dict(c), 'lutadores', len(L.lutadores()))
if PARTE or 'encaixe' in sys.argv: sys.exit(print('PASSOU parte', PARTE))
# 3. efeitos
p = L.primeiros(); assert p['SEY']['L'] == 1 and p['IOSp']['L'] == 0
print('efeitos', {k: len(L.origem(k[0]).efeitos(k[1])) for k in (('SEY', 'SPA_RYUSEI'), ('IOSp', 'SPA_ARROW'), ('MUUx', 'SPA_CRYSTALWALL'))}); print(L.origem('SEY').efeitos('SPA_RYUSEI')[:3])
P = L.com_particula(); c = collections.Counter(x['l'][:3] if '_' in x['l'] else 'jogo' for x in P); print('especiais com particula', dict(c))      # o índice já leu os de todos os lutadores
assert min(c['jogo'], c['BS_'], c['AO_']) > 200
for a, b, g in (('BS_AFR', 'AO_AFG', 'SPA_DEMONROSE'), ('BS_SIT', 'AO_SIG', 'SPA_RYUSEI'), ('BS_AFR', 'AO_AFR', 'SPA_DEMONROSE')):      # uma de cada tamanho de linha: mesmos projéteis e ossos
    x, y = [{(e['nome'], e['osso']) for e in L.origem(k).efeitos(g) if e['tipo'] == 'projétil'} for k in (a, b)]; print('projeteis', a, b, x, y); assert x & y
assert not [e for k in L.lutadores() if k.startswith('AO_') and k[3:] in ('AFG', 'DOG', 'SIG', 'XHY', 'SRG') for g in L.origem(k).ordem for e in L.origem(k).efeitos(g) if not e['nome'].replace('_', '').isalnum()]
# 4. salvar, abrir e nunca sobrescrever
with tempfile.TemporaryDirectory() as d:
    f = dict(nome='Teste Ação', grupo='Bronze', movimentos={'BAS_RUN': 'IOSp:BAS_RUN'}); a = L.salva(m, f, b'png', d); b = L.salva(m, f, None, d); assert a != b
    m2, g, r = L.abre(a); assert g['movimentos'] == f['movimentos'] and r == b'png' and np.array_equal(m2.P, m.P) and m2.arq == m.arq; print('cosmo', os.path.basename(a), os.path.getsize(a) // 1024, 'KB')
for k in L.modelos(): x = L.abre_modelo(k); x.encaixa('SEY', 'BAS_RUN'); print('modelo', k, x.base, len(x.T), 'triangulos')
print('PASSOU')
