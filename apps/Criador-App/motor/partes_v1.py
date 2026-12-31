# -*- coding: utf-8 -*-
"""Partes que balançam: roupa longa, capa, cabelo, caudas, corrente, cachecol e enfeite do elmo. Cada uma é um ou mais fios de ossos presos a um osso do corpo.
Quem os move na luta é a física do próprio jogo, lida do arquivo .2ry; os números vieram dos lutadores que já têm a parte. Os ossos não precisam existir nas animações.
Nomes como nos originais: SCDD_fio_00 (preso ao corpo) > SCDH_fio_00 > SCD_fio_01 > ... com o eixo X apontando para o osso seguinte."""
import re, struct
import numpy as np
import juntas_v1 as JV

PERNAS = [('LLeg2', 'LFoot', .11, (0, 0, 0), (0, 0, .035)), ('RLeg2', 'RFoot', .11, (0, 0, 0), (0, 0, .035)), ('LLeg1', 'LLeg2', .1, (0, 0, 0), (0, 0, 0)), ('RLeg1', 'RLeg2', .1, (0, 0, 0), (0, 0, 0))]
BRACOS = [('LArm1', 'LArm2', .06, (0, .02, 0), (0, -.003, 0)), ('RArm1', 'RArm2', .06, (0, .02, 0), (0, -.003, 0))]; TRONCO = [('Neck', 'Waist', .15, (0, -.06, -.021), (0, -.016, .012))]
CORDA = ('raiz', 'meio', 'ponta', 'largura')
# pai: osso a que prende. forca: gravidade e atrito do bloco. ponto: os quatro números de cada osso. giro: (dureza, limite na raiz, limite no resto, em radianos). De quem veio está no fim da linha
PARTES = dict(
    roupa=dict(nome='Roupa longa', pai='Waist', pts=('cintura', 'barra'), elos=3, forca=(20., 20.), ponto=(10., 4., 0., 0.), raio=.05, mola=20., giro=(50., .524, .524), bate=[(a, b, r + .02, p, q) for a, b, r, p, q in PERNAS]),      # Grande Mestre
    capa=dict(nome='Capa', pai='Chest', pts=CORDA, elos=4, leque=True, forca=(20., 20.), ponto=(10., 4., 0., 0.), raio=.04, mola=20., giro=(50., .524, .698), bate=PERNAS + TRONCO),      # o pano do Grande Mestre, preso ao peito
    cabelo=dict(nome='Cabelo', pai='Head', pts=CORDA, elos=4, leque=True, forca=(9.8, 10.), ponto=(25., 2., 0., 0.), raio=.023, mola=10., giro=(30., .698, .698), bate=BRACOS + TRONCO),      # Grande Mestre
    cauda=dict(nome='Caudas', pai='Chest', pts=CORDA, elos=4, forca=(9.8, 10.), ponto=(5., 2., 0., 0.), raio=.03, mola=10., giro=(30., .873, 1.309), bate=PERNAS + BRACOS + TRONCO),      # Ikki
    corrente=dict(nome='Corrente', pai='LArm2', pts=CORDA, elos=6, forca=(20., 10.), ponto=(1., 1., .3, .1), raio=.02, mola=1., giro=(10., 1.047, 1.047), bate=PERNAS + TRONCO),      # chicote do soldado: a corrente do Shun é animada golpe a golpe
    cachecol=dict(nome='Cachecol', pai='Neck', pts=CORDA, elos=3, forca=(9.8, 10.), ponto=(1., 2., 0., .15), raio=.03, mola=1., giro=(10., 1.571, 1.571), bate=PERNAS + BRACOS + TRONCO),      # Marin
    elmo=dict(nome='Enfeite do elmo', pai='Head', pts=CORDA, elos=3, forca=(9.8, 10.), ponto=(2., 2., 0., 0.), raio=.03, mola=10., giro=(30., .436, .436), bate=BRACOS + TRONCO))      # Milo
PONTOS = {k: [k + '_' + p for p in v['pts']] for k, v in PARTES.items()}; LIMITE = 293      # o maior esqueleto que o jogo já usa (Aiolos)
tem = lambda J: [k for k in PARTES if k + '_' + PARTES[k]['pts'][0] in J]
n_ = JV.n_

def confere(J):
    for k in tem(J):
        P = {p: np.array(J[k + '_' + p], float) for p in PARTES[k]['pts']}; N = PARTES[k]['nome']
        if k == 'roupa':
            if P['cintura'][1] - P['barra'][1] < .06: raise ValueError('Roupa longa: a barra precisa ficar abaixo da cintura')
        else:
            if min(np.linalg.norm(P['raiz'] - P['meio']), np.linalg.norm(P['meio'] - P['ponta'])) < .015: raise ValueError(N + ': raiz, meio e ponta estão muito juntos')
            if largura(P) < .008: raise ValueError(N + ': afaste o ponto da largura')
def curva(P, t):
    """curva suave que passa pelos três pontos"""
    a, m, b = P['raiz'], P['meio'], P['ponta']; c = 2 * m - (a + b) / 2; t = np.asarray(t, float)[:, None]; return (1 - t) ** 2 * a + 2 * t * (1 - t) * c + t * t * b
def largura(P): return float(np.linalg.norm(curva(P, np.linspace(0, 1, 40)) - P['largura'], axis=1).min())
def palpite(J, V=None, T=None):
    """pontos de partida das partes, pelas juntas do corpo; com a malha, a roupa e o cabelo já vão até onde ela vai"""
    q, o, c, p = (np.array(J[k], float) for k in ('queixo', 'ombro', 'quadril', 'pulso')); z = o[2]; y = lambda a: float(a); m = np.array(J['Middle_b'], float)
    r = dict(roupa_cintura=[.10, c[1] + .06, z], roupa_barra=[.17, J['joelho'][1], z],
        capa_raiz=[0, o[1] - .01, z - .09], capa_meio=[0, (o[1] + .18) / 2, z - .13], capa_ponta=[0, .15, z - .16], capa_largura=[.15, (o[1] + .18) / 2, z - .13],
        cabelo_raiz=[0, q[1] + .06, z - .05], cabelo_meio=[0, q[1] - .09, z - .10], cabelo_ponta=[0, q[1] - .24, z - .12], cabelo_largura=[.09, q[1] - .09, z - .10],
        cauda_raiz=[.03, c[1] + .12, z - .07], cauda_meio=[.06, .38, z - .12], cauda_ponta=[.09, .14, z - .16], cauda_largura=[.10, .38, z - .12],
        corrente_raiz=[p[0], p[1], p[2]], corrente_meio=[p[0] + .01, p[1] - .16, p[2]], corrente_ponta=[p[0] + .01, p[1] - .32, p[2]], corrente_largura=[p[0] + .045, p[1] - .16, p[2]],
        cachecol_raiz=[.03, q[1] - .03, z - .05], cachecol_meio=[.05, q[1] - .16, z - .09], cachecol_ponta=[.06, q[1] - .30, z - .11], cachecol_largura=[.09, q[1] - .16, z - .09],
        elmo_raiz=[0, q[1] + .16, z - .03], elmo_meio=[0, q[1] + .10, z - .12], elmo_ponta=[0, q[1] - .04, z - .15], elmo_largura=[.035, q[1] + .10, z - .12])
    if V is not None:
        asa = _asas(V, T, J); m = escolhe('roupa', V, T, {**J, **r})[0] & ~asa
        if m.sum() > 60: r['roupa_barra'][1] = min(np.quantile(V[m, 1], .02), r['roupa_cintura'][1] - .08)
        m = escolhe('cabelo', V, T, {**J, **r})[0] & ~asa
        if m.sum() > 60:
            f = min(V[m, 1].min(), r['cabelo_raiz'][1] - .06); t = r['cabelo_raiz'][1]
            for n, h in (('raiz', t), ('meio', (t + f) / 2), ('ponta', f)):
                p = m & (abs(V[:, 1] - h) < .03) & (abs(V[:, 0]) < .06); r['cabelo_' + n][1] = h; r['cabelo_' + n][2] = np.quantile(V[p, 2], .2) + .01 if p.sum() > 3 else r['cabelo_' + n][2]
            r['cabelo_largura'] = [float(np.clip(np.quantile(abs(V[m, 0]), .97), .04, .16)), *r['cabelo_meio'][1:]]
    return {k: [round(float(x), 4) for x in v] for k, v in r.items()}

def _perna(Q, J):
    """distância até o eixo da perna mais próxima e a grossura esperada dela ali. Q: pontos com x sempre positivo"""
    a, b, c = (np.array(J[k], float) for k in ('quadril', 'joelho', 'tornozelo')); return np.minimum(JV.dist_osso(Q, a, b), JV.dist_osso(Q, b, c)), np.interp(Q[:, 1], [c[1], b[1], a[1]], [.055, .07, .09])
def _setores(V, m, J, n=16, k=12):
    """raio da malha em volta do corpo, por direção e altura"""
    a, b = J['roupa_barra'][1], J['roupa_cintura'][1]; zc = np.interp(V[:, 1], [J['tornozelo'][1], J['quadril'][1]], [J['tornozelo'][2], J['quadril'][2]]); x, z = V[:, 0], V[:, 2] - zc; i = ((np.arctan2(x, z) / (2 * np.pi) + 1) * n + .5).astype(int) % n; j = ((V[:, 1] - a) / (b - a) * k).astype(int).clip(0, k - 1); r = np.hypot(x, z)
    R = np.zeros((n, k)); np.maximum.at(R, (i[m], j[m]), r[m]); return r, R[i, j], R, zc
def _tronco(V, J):
    """costas do corpo: o que está encostado no eixo do tronco não é pano nem cabelo"""
    z = np.interp(V[:, 1], [J['quadril'][1], J['ombro'][1]], [J['quadril'][2], J['ombro'][2]]); return (V[:, 1] < J['ombro'][1] + .01) & (V[:, 1] > J['quadril'][1] - .05) & (np.hypot(V[:, 0] * .55, V[:, 2] - z) < .088)
def _asas(V, T, J):
    """asas de verdade ficam fora das outras partes; capa ou vestido largo, que a conta também acha, não"""
    if 'asa_raiz' in J: import asas_v1 as AS; return AS.mascara(V, T, J)
    m = JV.asas(V, T, J); return m if (m & (abs(V[:, 0]) > .16) & (V[:, 1] > J['ombro'][1] + .03)).any() else np.zeros(len(V), bool)
def escolhe(k, V, T, J, braco=None):
    """vértices da malha que pertencem à parte k -> (máscara, posição ao longo do fio de 0 a 1). braco: vértices que seguem o braço"""
    c = PARTES[k]; P = {p: np.array(J[k + '_' + p], float) for p in c['pts']}; Q = np.c_[abs(V[:, 0]), V[:, 1:]]; mao = [np.array(J[x], float) for x in ('ombro', 'cotovelo', 'pulso', 'Middle_b')]
    if braco is None: braco = np.min([JV.dist_osso(Q, a, b) for a, b in zip(mao, mao[1:])], 0) < .05; braco |= JV.dist_osso(Q, mao[2], mao[3]) < .075
    if k == 'roupa':
        t = (P['cintura'][1] - V[:, 1]) / (P['cintura'][1] - P['barra'][1]); m = (t > 0) & (t < 1.03) & ~braco; r, fora, _, _ = _setores(V, m, J); d, g = _perna(Q, J); return m & ((d > g) | ((r > fora - .035) & (d > .75 * g))), t.clip(0, 1)
    s = np.linspace(-.1, 1.1, 61); C = curva(P, s); par = not c.get('leque') and P['ponta'][0] > .02; X = Q if par else V; raio = largura(P)
    d = np.stack([((X - p) * ([1, 1, 1] if not c.get('leque') else [0, 1, 1])) for p in C], 1); D = np.linalg.norm(d, axis=2); i = D.argmin(1); t = s[i]; d = D.min(1); m = (t > 0) & (t < 1.09)
    if c.get('leque'): m &= (abs(V[:, 0]) < np.interp(V[:, 1], sorted((P['ponta'][1], P['raiz'][1])), (P['largura'][0] * 1.15,) * 2)) & (d < .07)      # na largura toda, mas só perto da folha de pano ou cabelo
    else: m &= d < raio
    if k == 'corrente': m &= np.min([JV.dist_osso(Q, a, b) for a, b in zip(mao[1:], mao[2:])], 0) > .035
    else: m &= ~braco
    if k in ('cabelo', 'elmo'): m &= (V[:, 1] > P['ponta'][1] - .03) & (V[:, 2] < np.interp(V[:, 1], [J['queixo'][1], J['queixo'][1] + .02], [J['ombro'][2] - .02, J['queixo'][2] + .02]))      # o rosto e o peito ficam
    if k in ('capa', 'cauda', 'cabelo', 'cachecol'): m &= ~_tronco(V, J)
    if k == 'capa': d, g = _perna(Q, J); m &= (V[:, 2] < J['ombro'][2] - .04) & ((V[:, 1] > J['quadril'][1]) | (d > g))
    return m, t.clip(0, 1)
def fios(k, V, m, J):
    """caminho de cada fio, da raiz à ponta, nas medidas da malha -> [fio, elos + 1, 3]"""
    c = PARTES[k]; P = {p: np.array(J[k + '_' + p], float) for p in c['pts']}; t = np.linspace(0, 1, c['elos'] + 1)
    if k != 'roupa':
        C = curva(P, t)
        if c.get('leque'): a = P['largura'][0] * .7; return np.stack([C + [x, 0, 0] for x in (0, a, -a)])
        return np.stack([C, C * [-1, 1, 1]]) if P['ponta'][0] > .02 else (C * [0, 1, 1])[None]
    ys = P['cintura'][1] + t * (P['barra'][1] - P['cintura'][1]); r, _, _, zc = _setores(V, m, J); ang = np.arctan2(V[:, 0], V[:, 2] - zc); sai = []
    for i in range(8):
        a = i * np.pi / 4; q = m & (abs((ang - a + np.pi) % (2 * np.pi) - np.pi) < .42)
        if q.sum() < 6: continue                             # abertura na saia: sem pano, sem fio
        A = np.c_[np.ones(q.sum()), V[q, 1]]; w = np.linalg.lstsq(A, r[q], rcond=None)[0]; R = (w[0] + w[1] * ys).clip(.04, .6); z0 = np.interp(ys, [J['tornozelo'][1], J['quadril'][1]], [J['tornozelo'][2], J['quadril'][2]]); sai.append(np.c_[np.sin(a) * R, ys, z0 + np.cos(a) * R])
    return np.array(sai)
def nomes(k, i, elos): return ['SCDD_%02d_00_x%s' % (i, k), 'SCDH_%02d_00_x%s' % (i, k)] + ['SCD_%02d_%02d_x%s' % (i, j, k) for j in range(1, elos + 1)]
def pai_de(k, i, F, J):
    """osso do corpo a que o fio prende"""
    if k == 'corrente': return 'LArm2' if F[i][0][0] > 0 else 'RArm2'
    if k in ('cauda', 'cachecol'): y = F[i][0][1]; return 'Waist' if y < (J['quadril'][1] * 2 + J['ombro'][1]) / 3 else 'Chest' if y < J['ombro'][1] + .02 or k == 'cauda' else 'Neck'
    return PARTES[k]['pai']

def plano(V, T, J, feito={}, erros=None):
    """tudo que o personagem ganha -> [{k, m, t, F, pai, nomes}]; recusa parte sem malha, dizendo qual. feito: {parte: (máscara, posição)} já escolhidas, para o modelo de braços abaixados usar a escolha feita na pose original. erros: lista que recebe as recusas, em vez de parar na primeira"""
    r = []; asa = _asas(V, T, J) if not feito else np.zeros(len(V), bool); ordem = [k for k in ('corrente', 'elmo', 'cachecol', 'cabelo', 'cauda', 'capa', 'roupa') if k in tem(J)]; M = {k: feito.get(k) or escolhe(k, V, T, J) for k in ordem}; ocupado = asa.copy()      # onde duas disputam a malha, a mais fina fica com ela
    if ordem and not feito:                                  # peça solta da malha vai inteira para a parte que pega mais dela: dividida, rasgaria
        from modelo_externo_v2 import ilhas
        c = ilhas(len(V), T); n = np.bincount(c, minlength=len(V)); voto = np.array([np.bincount(c[M[k][0] & ~asa], minlength=len(V)) for k in ordem]); dono = voto.argmax(0); inteira = (voto.max(0) > .5 * n) & (n < .5 * len(V))
        for i, k in enumerate(ordem): M[k] = np.where(inteira[c], dono[c] == i, M[k][0]) & ~asa, M[k][1]
    for k in ordem:
        m, t = M[k]; m = m & ~ocupado; F = fios(k, V, m, J) if m.sum() >= 12 else ()
        if not len(F):
            e = '%s: não há malha perto dos pontos. Ponha os pontos sobre a parte ou desmarque a caixa.' % PARTES[k]['nome']
            if erros is None: raise ValueError(e)
            erros.append(e); continue
        ocupado |= m; r.append(dict(k=k, m=m, t=t, F=F, pai=[pai_de(k, i, F, J) for i in range(len(F))], nomes=[nomes(k, i, PARTES[k]['elos']) for i in range(len(F))]))
    return r
def pesos(V, T, W, na, pl):
    """entrega a malha das partes aos ossos novos. Começa em zero na raiz e cresce, para não rasgar onde a parte sai do corpo"""
    W = W.copy(); mex = np.zeros(len(V), bool)
    for p in pl:
        k, e = p['k'], PARTES[p['k']]['elos']; ii = np.nonzero(p['m'])[0]; X = V[ii]; D = []; L_ = []
        for C in p['F']:                                     # distância ao fio e posição nele
            d = np.stack([np.linalg.norm(X - a - (s := np.clip((X - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1))[:, None] * (b - a), axis=1) for a, b in zip(C, C[1:])], 1); j = d.argmin(1); a, b = C[j], C[j + 1]; s = np.clip(((X - a) * (b - a)).sum(1) / ((b - a) ** 2).sum(1), 0, 1); D.append(d.min(1)); L_.append(j + s)
        D, L_ = np.array(D).T, np.array(L_).T; g = 1 / (D + .01) ** 4; o = np.argsort(-g, 1)[:, :2]; w = np.zeros((len(ii), len(na)))
        for q in range(o.shape[1]):
            f = o[:, q]; peso = g[np.arange(len(ii)), f]; pos = (L_[np.arange(len(ii)), f] - .5).clip(0, e - 1); j = np.minimum(pos.astype(int), e - 2); s = pos - j
            for d, x in ((0, 1 - s), (1, s)): np.add.at(w, (np.arange(len(ii)), [na.index(p['nomes'][a][1 + b + d]) for a, b in zip(f, j)]), peso * x)
        w /= w.sum(1)[:, None]; r = JV.degrau(p['t'][ii] * e, 0, .6)[:, None]; W[ii] = W[ii] * (1 - r) + w * r; mex[ii] = True
    A = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); A = np.r_[A, A[:, ::-1]]; b = np.zeros(len(V), bool); b[A[mex[A[:, 0]] != mex[A[:, 1]]].ravel()] = True
    for _ in range(2): b[A[b[A[:, 0]], 1]] = True            # três fileiras em volta da divisa
    for _ in range(5): s = np.zeros_like(W); g = np.zeros(len(V)); q = b[A[:, 0]]; np.add.at(s, A[q, 0], W[A[q, 1]]); np.add.at(g, A[q, 0], 1); i = b & (g > 0); W[i] = (W[i] + s[i] / g[i][:, None]) / 2
    j = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, j, 0, 1); W[W < .02] = 0; return W / W.sum(1)[:, None]

def locais(R, pl, leva):
    """-> ({osso: matriz local}, {osso: pai}). R: {osso do corpo: matriz em repouso}; leva(pai, pontos) põe os pontos da malha no espaço do jogo"""
    loc, pai = {}, {}
    for p in pl:
        for C, a, N in zip(p['F'], p['pai'], p['nomes']):
            C = leva(a, C); x = n_(C[1] - C[0]); z = np.array([0, 0, 1.]) if abs(x[2]) < .8 else np.array([0, 1., 0]); y = n_(np.cross(z, x)); w = np.eye(4); w[:3, :3] = [x, y, np.cross(x, y)]; w[3, :3] = C[0]; loc[N[0]] = w @ np.linalg.inv(R[a]); pai[N[0]] = a; loc[N[1]] = np.eye(4); pai[N[1]] = N[0]
            for i in range(1, len(C)):
                v = w.copy(); v[3, :3] = C[i]
                if i + 1 < len(C): v[:3, :3] = w[:3, :3] @ entre(w[0, :3], n_(C[i + 1] - C[i]))
                loc[N[i + 1]] = v @ np.linalg.inv(w); pai[N[i + 1]] = N[i]; w = v
    return loc, pai
def entre(a, b):
    """menor giro que leva a em b, para multiplicar à direita (vetores em linha). Aceita [..., 3]"""
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); v = np.cross(a, b); c = (a * b).sum(-1)[..., None, None]; K = np.zeros(v.shape[:-1] + (3, 3)); K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = v[..., 2], -v[..., 1], v[..., 0]; K = K - np.swapaxes(K, -1, -2); return np.eye(3) + K + K @ K / np.maximum(1 + c, 1e-6)

# ---------- o arquivo de física ----------
def le_2ry(b):
    """-> [(nome, bloco)] ; bloco: forca, raiz, ponto, junta, bate (bytes), nomes"""
    txt = lambda o: b[o:b.index(0, o)].decode('latin1'); I = lambda o, n=1: struct.unpack('>%dI' % n, b[o:o + 4 * n]); n, _, _, no = I(16, 4); r = []; t = 24 + no
    for i, o in enumerate(I(32, n)):
        p = 32 + o; assert b[p:p + 4] == b'#SCD'; q = [I(p + 16 + 8 * k, 2) for k in range(6)]; e = [p + 16 + 8 * k + q[k][1] for k in range(5)]; corta = lambda k, t: [b[e[k] + t * j:e[k] + t * j + t] for j in range(q[k][0])]
        r.append((b[t + I(t + 4 * i)[0]:].split(b' ')[0].split(b'\0')[0].decode('latin1'), dict(forca=struct.unpack('>2f', b[p + 8:p + 16]), raiz=list(I(e[0], q[0][0])), ponto=corta(1, 48), junta=corta(2, 48), bate=corta(3, 192), nomes=[txt(e[4] + x) for x in I(e[4], q[4][0])])))
    return r
def grava_2ry(G):
    n = len(G); cheio = lambda b: b + bytes(16 - len(b) % 16)      # como no jogo: já redondo, ganha mais 16
    def tabela(T):
        c = cheio(bytes(4 * len(T))); o = []; s = b''
        for t in T: o.append(len(c) + len(s)); s += t.encode('latin1') + b'\0'
        return struct.pack('>%dI' % len(T), *o).ljust(len(c), b'\0') + s
    corpo = b''; ini = []; base = len(cheio(bytes(4 * n)))
    for _, g in G:
        ini.append(base + len(corpo)); L_ = [cheio(struct.pack('>%dI' % len(g['raiz']), *g['raiz'])), b''.join(g['ponto']), b''.join(g['junta']), b''.join(g['bate']), tabela(g['nomes'])]; o = 64; c = b''
        for k, (x, q) in enumerate(zip(L_, ('raiz', 'ponto', 'junta', 'bate', 'nomes'))): c += struct.pack('>2I', len(g[q]), o - 16 - 8 * k); o += len(x)
        corpo += cheio(b'#SCD' + struct.pack('>I2f', 64 + sum(map(len, L_[:4])), *g['forca']) + c + b'\xff' * 8 + b''.join(L_))
    corpo = struct.pack('>%dI' % n, *ini).ljust(base, b'\0') + corpo; return bytes.fromhex('23325259fffe00020000000000000000') + struct.pack('>4I', n, 16, n, 8 + len(corpo)) + corpo + _titulos([a for a, _ in G])
def _titulos(T):
    c = 4 * len(T); c += 16 - c % 16; o = []; s = b''
    for t in T: o.append(c + len(s)); s += t.encode('latin1') + b' '
    return struct.pack('>%dI' % len(T), *o).ljust(c, b'\0') + s[:-1]      # nos originais, separados por espaço e sem zero no fim
def fisica(pl, no_corpo):
    """arquivo .2ry das partes. no_corpo: nomes dos ossos do modelo"""
    G = []
    for p in pl:
        c = PARTES[p['k']]; e = c['elos'] + 1; ns = [n for N in p['nomes'] for n in N[1:]]; pts, jt = [], []; dur, r0, r1 = c['giro']
        for f in range(len(p['F'])):
            for i in range(e): a = f * e + i; pts.append(b'#PTC' + struct.pack('>Iii8f', a, a - 1 if i else -1, a + 1 if i < e - 1 else -1, 1., c['raio'], *c['ponto'], 0, 0))
            for i in range(e - 1): a = (f * e + i) << 16 | f * e + i + 1; jt += [b'#JNT' + struct.pack('>II9f', a, 0, 1., 1.01, .99, c['mola'], 1., 0, 0, 0, 0), b'#JNT' + struct.pack('>II9f', a, 1, dur, 1., 0., r1 if i else r0, 0, 0, 0, 0, 0)]
        if c.get('leque'): jt += [b'#JNT' + struct.pack('>II9f', i << 16 | f * e + i, 0, 1., 1.1, .9, c['mola'], 1., 0, 0, 0, 0) for f in (1, 2) for i in range(1, e)]      # os fios do lado acompanham o do meio
        ba = []
        for a, b, r, u, v in c['bate']:
            if a in no_corpo and b in no_corpo: i = len(ns); ns += [a, b]; ba.append((b'#COL' + struct.pack('>II', 1, 0)).ljust(144, b'\0') + struct.pack('>IIff3ff3f', i, i + 1, r, 0, *u, 0, *v) + bytes(4))
        G.append((p['k'], dict(forca=c['forca'], raiz=[f * e for f in range(len(p['F']))], ponto=pts, junta=jt, bate=ba, nomes=ns)))
    return grava_2ry(G)

# ---------- prévia: a mesma ideia da física do jogo, em contas próprias. Serve para ver o caimento, não é a conta exata do jogo ----------
def balanca(nos, W, ciclo=False, qps=30, passos=3):
    """W: [osso] -> matrizes [quadro, 4, 4] (linhas) do corpo já animado. Troca, no lugar, as dos ossos das partes"""
    fi = {}
    for i, n in enumerate(nos):
        if m := re.fullmatch(r'SCD([DH]?)_(\d+)_(\d+)_x(\w+)', n): fi.setdefault((m[4], int(m[2])), {})[-1 if m[1] == 'D' else int(m[3])] = i
    for k in {a for a, _ in fi}:
        c = PARTES[k]; I = np.array([[x[j] for j in range(-1, c['elos'] + 1)] for (a, _), x in sorted(fi.items()) if a == k]); Z = np.stack([np.stack([W[i] for i in l]) for l in I]); n = Z.shape[2]; loc = Z[:, 1:, 0] @ np.linalg.inv(Z[:, :-1, 0])      # repouso: [fio, osso, 4, 4]
        cap = [(W[nos.index(a)], W[nos.index(b)], r, np.array(u), np.array(v)) for a, b, r, u, v in c['bate'] if a in nos and b in nos]; comp = np.linalg.norm(loc[:, 1:, 3, :3], axis=2); lim = [c['giro'][1]] + [c['giro'][2]] * (c['elos'] - 1); g = np.array([0, -c['forca'][0], 0]) / (qps * passos) ** 2; P = V0 = None; freio = 1 - c['forca'][1] / (qps * passos); volta = 1 - c['giro'][0] / 1000      # corrida e pose parada: começa já embalado
        ponta = lambda M, r, u: u @ M[:3, :3] + M[3, :3]
        for q in range(-20, n):
            f = q % n if ciclo else max(q, 0); f0 = max(f - 1, 0)
            for s in range(passos):
                h = (s + 1) / passos; D = Z[:, 0, f0] * (1 - h) + Z[:, 0, f] * h; M = loc[:, 0] @ D; R = M[:, :3, :3]; R = R / np.linalg.norm(R, axis=2, keepdims=True); o = M[:, 3, :3]
                if P is None: P = Z[:, 2:, 0, 3, :3].copy(); V0 = np.zeros_like(P)
                S = [(ponta(A[f], r, u), ponta(B[f], r, v), r) for A, B, r, u, v in cap]; novo = P + V0 * freio + g; giros = [R]
                for i in range(c['elos']):
                    d0 = R[:, 0]; x = novo[:, i]
                    for a, b, r in S:
                        ab = b - a; t = np.clip((x - a) @ ab / (ab @ ab + 1e-9), 0, 1); v = x - a - t[:, None] * ab; l = np.linalg.norm(v, axis=1, keepdims=True); x = np.where(l < r, x + v / (l + 1e-9) * (r - l), x)
                    d = x - o; d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; an = np.arccos(np.clip((d * d0).sum(1), -1, 1)); k_ = np.minimum(volta, lim[i] / np.maximum(an, 1e-6))[:, None]; d = d0 * np.sin((1 - k_) * an[:, None]) + d * np.sin(k_ * an[:, None]); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
                    R = R @ entre(d0, d); giros[i] = R; o = o + d * comp[:, i:i + 1]; novo[:, i] = o; R = loc[:, i + 1, :3, :3] @ R; giros.append(R)
                V0 = (novo - P).clip(-.08, .08); P = novo
            if q >= 0:
                org = np.concatenate([M[:, None, 3, :3], P], 1)
                for i in range(c['elos'] + 1): Z[:, i + 1, f, :3, :3] = giros[i]; Z[:, i + 1, f, 3, :3] = org[:, i]
        for a, l in enumerate(I):
            for b, i in enumerate(l): W[i] = Z[a, b]
