# -*- coding: utf-8 -*-
"""Modelo feito fora do jogo (FBX em pose A, uma malha e uma textura) como forma nova de um personagem do Batalha.
  python modelo_externo_v1.py NOME PASTA_DE_SAIDA         converte, confere e grava os tres arquivos e as imagens de conferencia na pasta (que nao pode existir)
  python modelo_externo_v1.py NOME PASTA_DE_SAIDA grava   faz o mesmo e poe a forma nos dois pacotes de visuais/preparo_tenma (os anteriores vao para antigos/)
O esqueleto, os golpes e as animacoes sao os da base. Passo a passo em GUIA-MODELO-EXTERNO_v1.md."""
import glob, io, os, struct, subprocess, sys, tempfile, zlib
from concurrent.futures import ProcessPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); sys.dont_write_bytecode = True
import montar as M
from converter import *
import tenma_formas_v1 as TF
import numpy as np
from PIL import Image

# Juntas medidas no modelo (altura 1, frente = +z, esquerda dele = +x), so' o lado esquerdo; o direito e' o espelho.
# dedos: comeco e ponta. faixas: onde comeca e termina cada parte (ver o guia).
MODELOS = {'seiya3d': {
    'pasta': 'arte/modelos_externos/seiya_pegaso_3d', 'base': 'SEY/SEY_00', 'molde': 'SEY/SEY_00l', 'letra': 'r', 'nomes': ('Tenma: Pégaso 3D', 'Tenma: Pegaso 3D'), 'dono': 'TNM',
    'escala': 1.73, 'cintura': .608, 'fundo': -.02,                  # altura do cinto = osso Stomach; fundo = quanto recuar no jogo
    'pescoco': .76, 'cabeca': .855,
    'ombro': (.108, .752, -.026), 'cotovelo': (.205, .668, -.026), 'pulso': (.310, .582, -.013),
    'quadril': (.045, .524, 0), 'joelho': (.063, .297, -.006), 'tornozelo': (.073, .052, -.02), 'ponta_pe': (.082, .012, .048),
    'dedos': {'Index': ((.350, .553, .008), (.386, .512, .016)), 'Middle': ((.352, .557, -.006), (.396, .512, -.003)), 'Ring': ((.351, .555, -.020), (.391, .512, -.019)),
              'Pinky': ((.344, .551, -.032), (.378, .517, -.034)), 'Thumb': ((.305, .570, 0), (.331, .521, .038))}}}
SOMBRA = {'pele': .70, 'vermelho': .62, 'cabelo': .60}                # quanto da cor sobra no lado da sombra
MAX_OSSOS = 24

def nos_fbx(b):
    """arvore do FBX binario: (nome, propriedades, filhos)"""
    assert b[:20] == b'Kaydara FBX Binary  '; F = ('<QQQB', 25) if struct.unpack_from('<I', b, 23)[0] >= 7500 else ('<IIIB', 13)
    def no_(p):
        fim, n, _, ln = struct.unpack_from(F[0], b, p); p += F[1]
        if not fim: return None, p
        nome = b[p:p + ln].decode(); p += ln; pr, f = [], []
        for _ in range(n):
            t = chr(b[p]); p += 1
            if t in 'YCIFDL': s = '<' + {'Y': 'h', 'C': '?', 'I': 'i', 'F': 'f', 'D': 'd', 'L': 'q'}[t]; pr.append(struct.unpack_from(s, b, p)[0]); p += struct.calcsize(s)
            elif t in 'SR': k, = struct.unpack_from('<I', b, p); pr.append(b[p + 4:p + 4 + k]); p += 4 + k
            else:
                k, e, z = struct.unpack_from('<III', b, p); d = b[p + 12:p + 12 + z]; p += 12 + z
                pr.append(np.frombuffer(zlib.decompress(d) if e else d, {'b': '?', 'l': '<i8', 'i': '<i4', 'f': '<f4', 'd': '<f8'}[t], k))
        while p < fim:
            x, p = no_(p)
            if not x: break
            f.append(x)
        return (nome, pr, f), fim
    p, R = 27, []
    while True:
        x, p = no_(p)
        if not x: break
        R.append(x)
    return R

def fbx(c):
    """-> (vertices, triangulos, uv por canto, normal por canto), com y para cima"""
    R = nos_fbx(open(c, 'rb').read())
    ob = next(x for x in R if x[0] == 'Objects')[2]; g, = [x for x in ob if x[0] == 'Geometry']; f = lambda n, q=g: next(x for x in q[2] if x[0] == n)
    V = f('Vertices')[1][0].reshape(-1, 3); I = f('PolygonVertexIndex')[1][0].copy(); assert (I[2::3] < 0).all() and (I[0::3] >= 0).all() and len(I) % 3 == 0, 'exportar com triangulos'
    I[2::3] = ~I[2::3]; U = f('LayerElementUV'); N = f('LayerElementNormal'); assert f('MappingInformationType', U)[1][0] == f('MappingInformationType', N)[1][0] == b'ByPolygonVertex'
    tira = lambda q, a, i, k: (lambda z: z[f(i, q)[1][0]] if f('ReferenceInformationType', q)[1][0] == b'IndexToDirect' else z)(f(a, q)[1][0].reshape(-1, k))
    uv = tira(U, 'UV', 'UVIndex', 2) * [1, -1] + [0, 1]; n = tira(N, 'Normals', 'NormalsIndex', 3)
    md, = [x for x in ob if x[0] == 'Model']; rot = next((x[1][4:7] for x in f('Properties70', md)[2] if x[1][0] == b'Lcl Rotation'), (0, 0, 0)); assert abs(rot[1]) + abs(rot[2]) < 1e-3
    a = np.radians(rot[0]); Rx = np.array([[1, 0, 0], [0, np.cos(a), np.sin(a)], [0, -np.sin(a), np.cos(a)]])
    return V @ Rx, I.reshape(-1, 3), uv.reshape(-1, 3, 2), (n @ Rx).reshape(-1, 3, 3)

class Mapa:
    """trecho a-b do modelo -> trecho A-B do jogo: estica no comprimento e aumenta por igual na largura"""
    def __init__(s, a, A, b=None, B=None, e=1.):
        s.a, s.A = np.array(a, float), np.array(A, float); s.L = s.N = np.eye(3) * e
        if b is None: s.N = np.eye(3); return
        d, D = np.array(b) - s.a, np.array(B) - s.A; k = np.linalg.norm(D) / np.linalg.norm(d); d, D = d / np.linalg.norm(d), D / np.linalg.norm(D)
        v = np.cross(d, D); X = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); R = (np.eye(3) + X + X @ X / (1 + d @ D)).T; q = np.outer(d, d)
        s.L = (e * (np.eye(3) - q) + k * q) @ R; s.N = ((np.eye(3) - q) / e + q / k) @ R
    def vai(s, x): return (x - s.a) @ s.L + s.A
    def volta(s, x): return (x - s.A) @ np.linalg.inv(s.L) + s.a

def repouso(b):
    n = len(esqueleto(b)); W = {}
    def w(i):
        if i not in W: p, m = no(b, i); m = np.array(m).reshape(4, 4); W[i] = m if p < 0 else m @ w(p)
        return W[i]
    return np.array([w(i) for i in range(n)])

def mapas(C, o):
    """osso do jogo -> Mapa. Coordenadas do modelo ja' com z trocado (o jogo usa a mao esquerda)"""
    na = esqueleto(o); J = dict(zip(na, repouso(o)[:, 3, :3])); e = C['escala']; f = C['fundo']; q = lambda p, s=1: np.array([p[0] * s, p[1], -p[2]]); mp = {}
    mp['Waist'] = Mapa((0, C['cintura'], 0), (0, J['Stomach'][1], f), e=e); mp[na[0]] = mp['Waist']
    t = Mapa((0, C['pescoco'], 0), (0, J['Neck'][1], f), e=e); k = (J['Head'][1] - J['Neck'][1]) / (C['cabeca'] - C['pescoco']); t.L = np.diag([e, k, e]); t.N = np.diag([1 / e, 1 / k, 1 / e]); mp['Neck'] = t
    mp['Head'] = Mapa((0, C['cabeca'], 0), (0, J['Head'][1], f), e=e)
    for l, s in (('L', 1), ('R', -1)):
        P = {k: q(C[k], s) for k in ('ombro', 'cotovelo', 'pulso', 'quadril', 'joelho', 'tornozelo', 'ponta_pe')}; D = {k: (q(a, s), q(b, s)) for k, (a, b) in C['dedos'].items()}
        for osso in ('Arm1', 'ArmDir', 'ShoulderArm'): mp[l + osso] = Mapa(P['ombro'], J[l + 'Arm1'], P['cotovelo'], J[l + 'Arm2'], e)
        mp[l + 'Arm2'] = Mapa(P['cotovelo'], J[l + 'Arm2'], P['pulso'], J[l + 'handXR'], e)
        mp[l + 'handXR'] = Mapa(P['pulso'], J[l + 'handXR'], (D['Middle'][0] + D['Ring'][0]) / 2, (J[l + 'Middle1'] + J[l + 'Ring1']) / 2, e)
        for d, (a, b) in D.items():
            j = [J[l + d + str(i)] for i in (1, 2, 3)]; j.append(j[2] + (j[2] - j[1]) * (1.2 if d == 'Thumb' else 1.35)); c = np.cumsum([0] + [np.linalg.norm(j[i + 1] - j[i]) for i in range(3)]); m = [a + (b - a) * x / c[3] for x in c]
            for i in range(3): mp[l + d + str(i + 1)] = Mapa(m[i], j[i], m[i + 1], j[i + 1], e)
        mp[l + 'Leg1'] = Mapa(P['quadril'], J[l + 'Leg1'], P['joelho'], J[l + 'Leg2'], e); mp[l + 'Leg2'] = Mapa(P['joelho'], J[l + 'Leg2'], P['tornozelo'], J[l + 'Foot'], e)
        t = mp[l + 'Leg2']; pe = Mapa(P['tornozelo'], J[l + 'Foot']); r = Mapa((0, 0, 0), (0, 0, 0), P['tornozelo'] - P['joelho'], J[l + 'Foot'] - J[l + 'Leg2'], 1.); d = P['tornozelo'] - P['joelho']; d /= np.linalg.norm(d)
        R = r.L @ np.eye(3); k = np.linalg.norm(J[l + 'Foot'] - J[l + 'Leg2']) / np.linalg.norm(P['tornozelo'] - P['joelho']); R = (np.eye(3) - np.outer(d, d) + np.outer(d, d) / k) @ R      # so' o giro da canela: o pe nao estica
        pe.L = R * e; pe.N = R; mp[l + 'Foot'] = pe
    S = []
    for i in range(len(na)):
        j = i
        while na[j] not in mp: j = no(o, j)[0]
        S.append(mp[na[j]])
    return na, S

def partes_da_base(o):
    """malha da base (vaga 0 de cada grupo): vertices e pesos por osso"""
    R, na = {}, esqueleto(o); W0 = repouso(o)
    for g, _, v in grupos(o):
        for m in v[min(v)][1]:
            n = h(o, m + 16); p = m + u(o, m + 20); f = np.frombuffer(o, '>f4', n * 16, p).reshape(n, 16).astype(float); id_ = np.frombuffer(o, 'u1', n * 64, p).reshape(n, 64)[:, 48:52][:, ::-1]; w = np.zeros((n, len(na)))
            for _, _, ix, os_ in tiras(o, m):
                for x in set(ix):
                    w[x] = 0; pe = [*f[x, 13:], max(0, 1 - f[x, 13:].sum())]
                    for j in range(4):
                        if pe[j] > 1e-4: w[x, os_[id_[x, j]]] += pe[j]
            R.setdefault(g, []).append((np.c_[f[:, :3], np.ones(n)] @ W0[v[min(v)][0]][:, :3], w))
    return {g: (np.concatenate([a for a, _ in x]), np.concatenate([b for _, b in x])) for g, x in R.items()}

degrau = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def ilhas(n, T):
    p = np.arange(n)
    while True:
        m = p[T].min(1); q = p.copy()
        for k in range(3): np.minimum.at(q, T[:, k], m)
        q = q[q]
        if (q == p).all(): return p
        p = q

def maos(C, V, W, ix, S, na, mao):
    """palma presa ao pulso; cada dedo pela faixa mais perto, passando de uma junta para a outra. mao: vertices que podem ser da mao"""
    pu = C['pulso']
    for l, s in (('L', 1), ('R', -1)):
        e = np.array([s, 1, -1]); p0 = np.array(pu) * e; D = {k: (np.array(a) * e, np.array(b) * e) for k, (a, b) in C['dedos'].items()}; k0 = (D['Middle'][0] + D['Ring'][0]) / 2; ei = (k0 - p0) / np.linalg.norm(k0 - p0)
        q = (V[:, 0] * s > C['cotovelo'][0]) & ((V - p0) @ ei > -.012) & mao; m = degrau((V - p0) @ ei, -.012, .008); W[q] *= (1 - m[q])[:, None]; r = degrau((V - p0) @ ei, -.025, .008)[q]; W[q, ix[l + 'handXR']] += m[q] * (1 - r); W[q, ix[l + 'handRot']] += m[q] * r      # handXR so' gira; quem dobra o punho e' handRot
        dist, pos = {}, {}
        for k, (a, b) in D.items(): f = b - a; c_ = np.linalg.norm(f); f = f / c_; x = (V - a) @ f; dist[k] = np.linalg.norm(V - a - np.clip(x, 0, c_)[:, None] * f, axis=1); pos[k] = x / c_
        K = list(D); perto = np.array([dist[k] for k in K]).argmin(0)
        for j, k in enumerate(K):
            z = q & (perto == j) & (pos[k] > -.15); x = pos[k][z]; js = [na_ for na_ in (l + k + '1', l + k + '2', l + k + '3')]; c = [S[ix[n]].a for n in js]; f = np.linalg.norm(D[k][1] - D[k][0]); b2, b3 = np.linalg.norm(c[1] - c[0]) / f, np.linalg.norm(c[2] - c[0]) / f
            x0 = degrau(x, .1, .4) if k == 'Thumb' else degrau(x, -.12, .12); x2 = degrau(x, b2 - .08, b2 + .08); x3 = degrau(x, b3 - .08, b3 + .08); W[z] *= (1 - x0)[:, None]; W[z, ix[js[0]]] += x0 * (1 - x2); W[z, ix[js[1]]] += x0 * x2 * (1 - x3); W[z, ix[js[2]]] += x0 * x3

def pesos(C, V, T, cor_v, o, na, S):
    """de qual osso cada vertice e'. Corpo, saia, pernas e bracos copiam a base; cabeca inteira e' rigida; dedos pela faixa de cada um"""
    base = partes_da_base(o); ix = {n: i for i, n in enumerate(na)}; W = np.zeros((len(V), len(na))); I = ilhas(len(V), T); A = np.abs(V[:, 0]); feito = np.zeros(len(V), bool)
    volta = {g: (sum(w[:, [i]] * S[i].volta(p) for i in np.unique(np.nonzero(w)[1])), w) for g, (p, w) in base.items()}
    def copia(quem, gs, k=4):
        P = np.concatenate([volta[g][0] for g in gs]); w = np.concatenate([volta[g][1] for g in gs]); q = np.nonzero(quem)[0]; feito[q] = True
        d = np.linalg.norm(V[q][:, None] - P[None], axis=2); z = np.argsort(d, 1)[:, :k]; f = 1 / (np.take_along_axis(d, z, 1) + 1e-3) ** 2; W[q] = (w[z] * f[..., None]).sum(1) / f.sum(1)[:, None]
    lim = {i: (V[I == i].min(0), V[I == i].max(0), (I == i).sum()) for i in np.unique(I)}; tronco = max(lim, key=lambda i: lim[i][2]); y = V[:, 1]; de = lambda f: np.isin(I, [i for i in lim if i != tronco and f(*lim[i])])
    pu = C['pulso']; ci = C['cintura']; saia = (I == tronco) & (y < ci + .004) & (A < .16); copia(saia, ['CLOTH_skirt', 'CLOTH_buckle'])
    copia((I == tronco) & ~saia, ['SHARE_body1'])
    copia(de(lambda a, b, n: b[1] < .56 and max(-a[0], b[0]) < .2 and n != 171), ['CLOTH_leg', 'SHARE_leg']); copia(de(lambda a, b, n: b[1] < .2 and min(abs(a[0]), abs(b[0])) > .085), ['CLOTH_legwing'])
    copia(de(lambda a, b, n: min(abs(a[0]), abs(b[0])) > .2), ['CLOTH_arm', 'SHARE_body1'])
    copia(de(lambda a, b, n: a[1] > .65 and b[1] < .8 and a[0] * b[0] < 0), ['CLOTH_chest'])
    pat = de(lambda a, b, n: a[1] > .74 and b[1] < .83 and a[0] * b[0] > 0); W[pat] = 0; feito[pat] = True
    for l, s in (('L', 1), ('R', -1)): W[pat & (V[:, 0] * s > 0), ix[l + 'Clavicle']] = 1
    cab = de(lambda a, b, n: a[1] > .84); W[cab, ix['Head']] = 1; feito[cab] = True; assert feito.all(), 'parte sem dono: %s' % [lim[i] for i in np.unique(I[~feito])]
    # pescoco e cabeca: o queixo e' mais baixo que a nuca, entao a divisa sobe para tras; cabelo e' sempre cabeca
    t = (I == tronco) & (y > .775) & (A < .1); r = y - .6 * V[:, 2]; c = np.where(cor_v & (y > .80), 1, degrau(r, .812, .842)); n_ = degrau(y, .775, .805); W[t] = W[t] * (1 - n_[t])[:, None]
    W[t, ix['Neck']] += (n_ * (1 - c))[t]; W[t] *= np.where(cor_v & (y > .8), 0, 1)[t][:, None] * 1.; W[t, ix['Head']] = 0; W[t, ix['Head']] = 1 - W[t].sum(1)
    maos(C, V, W, ix, S, na, y < .62)
    # alisa so' tronco, saia e pernas, que sao malhas continuas
    viz = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); liso = ((I == tronco) & (y < .8)) | de(lambda a, b, n: n > 600)
    for _ in range(2):
        s_, g = np.zeros_like(W), np.zeros(len(V))
        for a, b in ((0, 1), (1, 0)): np.add.at(s_, viz[:, a], W[viz[:, b]]); np.add.at(g, viz[:, a], 1)
        W[liso] = (W[liso] + s_[liso] / np.maximum(g[liso], 1)[:, None]) / 2
    z = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, z, 0, 1); W[W < .01] = 0; return W / W.sum(1)[:, None], I

def classe(tex, uv, T):
    """material de cada triangulo pela cor da textura"""
    a, l = tex.shape[:2]; b = np.array([(i / 6, j / 6, 1 - (i + j) / 6) for i in range(1, 6) for j in range(1, 6 - i)]); p = np.einsum('sk,tkc->tsc', b, uv); c = tex[np.clip((p[..., 1] * a).astype(int), 0, a - 1), np.clip((p[..., 0] * l).astype(int), 0, l - 1)].astype(float)
    r, g, z = np.moveaxis(c, 2, 0); q = np.where(z > r + 8, 0, np.where((r > 1.9 * g) & (r > 80), 2, np.where(r < 125, 3, 1))); k = np.array([np.bincount(x, minlength=4).argmax() for x in q]); ar = {}
    for i, t in enumerate(T):
        for j in range(3): ar.setdefault(frozenset((t[j], t[(j + 1) % 3])), []).append(i)
    for _ in range(3):                                                    # os olhos sao escuros como o cabelo, mas ficam no meio da pele
        v = [[k[j] for a_ in range(3) for j in ar[frozenset((t[a_], t[(a_ + 1) % 3]))] if j != i] for i, t in enumerate(T)]; k = np.array([1 if k[i] == 3 and v[i].count(1) >= 2 else k[i] for i in range(len(T))])
    return k, c, q
CLASSES = ('metal', 'pele', 'vermelho', 'cabelo')

def tira_de(T):
    """triangulos -> uma tira, com repeticoes nas emendas"""
    ar = {}
    for i, t in enumerate(T):
        for k in range(3): ar.setdefault((t[k], t[(k + 1) % 3]), []).append(i)
    usado = [False] * len(T); out = []
    for i0, t in enumerate(T):
        if usado[i0]: continue
        melhor = None
        for k in range(3):
            s = [t[k], t[(k + 1) % 3], t[(k + 2) % 3]]; v = {i0}
            while True:
                a, b = s[-2:]; ar_ = (a, b) if len(s) % 2 == 0 else (b, a)                # o sentido troca a cada triangulo
                j = next((j for j in ar.get(ar_, []) if not usado[j] and j not in v), None)
                if j is None: break
                v.add(j); s.append(next(x for x in T[j] if x != a and x != b))
            if melhor is None or len(s) > len(melhor[0]): melhor = s, v
        s, v = melhor
        for j in v: usado[j] = True
        if out: out += [out[-1], s[0]] + ([s[0]] if len(out) % 2 else [])
        out += s
    return out
def da_tira(ix): return [t if i % 2 == 0 else (t[1], t[0], t[2]) for i in range(len(ix) - 2) for t in [tuple(ix[i:i + 3])] if len(set(t)) == 3]

def pedacos(T, W):
    """divide os triangulos em grupos de ate' MAX_OSSOS ossos"""
    os_ = [frozenset(np.nonzero(W[t].sum(0))[0].tolist()) for t in T]; ordem = sorted(range(len(T)), key=lambda i: (int(W[T[i]].sum(0).argmax()), i)); P = []
    for i in ordem:
        c = [p for p in P if len(p[0] | os_[i]) <= MAX_OSSOS]
        if c: p = min(c, key=lambda p: len(os_[i] - p[0])); p[0] |= os_[i]; p[1].append(i)
        else: P.append([set(os_[i]), [i]])
    return P

def submalha(P, N, U, W, T, mat, refs):
    """-> (submodelo, vertices), no molde das pecas do jogo"""
    ossos = sorted({int(x) for x in np.nonzero(W)[1]}); assert len(ossos) <= MAX_OSSOS; loc = {b: i for i, b in enumerate(ossos)}; ix = tira_de([tuple(int(x) for x in t) for t in T]); assert len(ix) < 65536 and len(P) < 65536
    can = lambda t: min(t[i:] + t[:i] for i in range(3)); assert sorted(can(t) for t in da_tira(ix)) == sorted(can(tuple(int(x) for x in t)) for t in T)
    v = bytearray()
    for i in range(len(P)):
        q = np.argsort(-W[i], kind='stable')[:4]; w = W[i][q]; k = [loc[int(b)] if p > 0 else 0 for b, p in zip(q, w)]
        v += struct.pack('>3f3f2f', *P[i], *N[i], *U[i]) + tangente(tuple(N[i])) + struct.pack('>I4B3f', 0xff999999, *k[::-1], *w[:3])
    a, b = P.min(0), P.max(0); r = float(np.linalg.norm(b - a) / 2); nt = len(refs); lista = struct.pack('>HH', nt, 0) + b''.join(struct.pack('>4B2f', 0, *r_, 1, 1) for r_ in refs)
    pt = 0x54 + len(lista); st = al(pt + 4); s = bytearray(struct.pack('>HHHHIIHHIHHI', 0x2c7, 0, 1, 0, 0, 0x50, len(P), 64, 0, 1, 1, pt) + struct.pack('>12f', *((a + b) / 2), r, *a, r * r, *b, 2 * r) + struct.pack('>I', 0x54) + lista + struct.pack('>I', st)); s += bytes(st - len(s))
    s += struct.pack('>4fHHH', *P[T].mean((0, 1)), 1, 0, len(ix), len(ossos)) + mat.encode().ljust(32, b'\0') + struct.pack('>%dH' % (len(ix) + len(ossos)), *ix, *ossos); return s, bytes(v)

def grava_tex(ex, im, molde=None):
    """imagem opaca -> DXT1 do PS3 com niveis menores"""
    l, a = im.size; n = [(l, a)]
    while n[-1] != (1, 1): n.append(tuple(max(1, x // 2) for x in n[-1]))
    if molde: n = n[:1]
    out = b''
    for t in n:
        px = TF.blocos(im.convert('RGBA').resize(t, Image.BOX)); c = b''.join(ex.map(TF.bloco, [px[k:k + 2048] for k in range(0, len(px), 2048)])); out += b''.join(c[k + 8:k + 16] for k in range(0, len(c), 16))
    m = al(len(out), 128); return struct.pack('>6I4BI2H2H2I', 0x020200ff, m, 1, 0, 128, len(out), 0x86, len(n), 2, 0, 0xaae4, l, a, 1, 0, 0, 0).ljust(128, b'\0') + out.ljust(m, b'\0')
def abre_tex(d):
    l, a = struct.unpack_from('>HH', d, 32); return Image.open(io.BytesIO(b'DDS ' + struct.pack('<7I', 124, 0x1007, a, l, 0, 0, 1) + bytes(44) + struct.pack('<2I4s5I', 32, 4, {0x86: b'DXT1', 0x88: b'DXT5'}[d[24]], 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0) + d[128:])).convert('RGBA')

def sangra(tex, uv, passos=24):
    """estende a cor de cada pedaco sobre o preto em volta, para as versoes menores da textura nao puxarem preto"""
    a, l = tex.shape[:2]; from_ = Image.new('L', (l, a)); from PIL import ImageDraw; d = ImageDraw.Draw(from_)
    for t in uv: d.polygon([(x * l, y * a) for x, y in t], fill=255)
    m = np.asarray(from_) > 0; t = tex.astype(float).copy(); t[~m] = 0
    for _ in range(passos):
        s, n = np.zeros_like(t), np.zeros((a, l))
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)): s += np.roll(t * m[..., None], (dy, dx), (0, 1)); n += np.roll(m, (dy, dx), (0, 1))
        novo = ~m & (n > 0); t[novo] = s[novo] / n[novo][:, None]; m = m | novo
    t[~m] = t[m].mean(0); return Image.fromarray(t.round().astype('u1'))
def rampa(modelo, cor, sombra):
    """a tabela de luz e sombra do molde com a cor da peca: claro = a cor da textura, escuro = sombra vezes ela"""
    z = np.asarray(abre_tex(modelo)).astype(float); faixa = z[:22]; e, c = faixa[4, 2, :3], faixa[4, 250, :3]; t = np.clip(((faixa[..., :3] - e) @ (c - e)) / ((c - e) @ (c - e)), 0, 1)[..., None]; cor = np.array(cor, float)
    z[:22, :, :3] = cor * sombra * (1 - t) + cor * t; return Image.fromarray(z.round().clip(0, 255).astype('u1'))      # o resto da tabela (borda e brilho) fica igual ao molde

def converte(nome, ex):
    C = MODELOS[nome]; pasta = os.path.join(M.RAIZ, C['pasta']); sb = M.Cpk(os.path.join(M.JOGO, 'resource.cpk')); a = 'resource/chara/' + C['base']; o = sb.le(a + '.emo')
    x = M.Cpk(os.path.join(TF.SAIDA, 'todos', 'patch_data.cpk')); ml = 'resource/chara/' + C['molde']; mat, tm = x.le(ml + '.emm'), [d for _, d in emb(x.le(ml + '.emb'))]
    V, T, uv, N = fbx(glob.glob(pasta + '/*.fbx')[0]); tex = np.asarray(Image.open(glob.glob(pasta + '/*basecolor*')[0]).convert('RGB')); V = V * [1, 1, -1] / np.ptp(V[:, 1]); V[:, 1] -= V[:, 1].min(); N = N * [1, 1, -1]; T = T[:, ::-1]; uv = uv[:, ::-1]; N = N[:, ::-1]
    cl, amostra, tipo = classe(tex, uv, T); cor_v = np.zeros(len(V), bool); cor_v[T[cl == 3]] = True
    na, S = mapas(C, o); W, I = pesos(C, V, T, cor_v, o, na, S); usa = np.unique(np.nonzero(W)[1])
    P = sum(W[:, [i]] * S[i].vai(V) for i in usa); Nc = sum(W[T][..., [i]] * (N @ S[i].N) for i in usa); Nc /= np.linalg.norm(Nc, axis=2, keepdims=True)
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); fav = ((f[:, None] * Nc).sum(-1) > 0).mean(); assert fav > .97, 'triangulos ao contrario: %.3f' % fav
    # uma peca por material e por ate' 24 ossos; depois o contorno, com a normal media de cada ponto e o sentido trocado
    med = {k: np.median(amostra[(tipo == k) & (cl == k)[:, None]], 0) for k in range(4)}; L = []; rel = ['%s: %d triangulos, cor %s' % (c, (cl == k).sum(), med[k].round().astype(int).tolist()) for k, c in enumerate(CLASSES)]
    # numero da textura, como ela se repete nas bordas, 0x22. Texturas: 0 a do modelo, 1 a 3 luz e sombra, 4 contorno, 5 relevo liso, 6 reflexo
    refs = {0: ('cloth_white', [(0, 0, 0x22), (5, 0, 0x22), (6, 0, 0x22)]), **{k: ('body_skins', [(0, 0, 0x22), (k, 0x22, 0x22)]) for k in (1, 2, 3)}}
    for k in range(4):
        q = np.nonzero(cl == k)[0]
        for _, tr in pedacos(T[q], W):
            tr = q[tr]; ch = {}; ti = [[ch.setdefault((int(T[i, j]), *uv[i, j].round(5), *Nc[i, j].round(1)), (len(ch), i, j))[0] for j in range(3)] for i in tr]; c = sorted(ch.values()); i_, j_ = np.array([x[1] for x in c]), np.array([x[2] for x in c]); v = T[i_, j_]
            L.append(submalha(P[v], Nc[i_, j_], uv[i_, j_], W[v], np.array(ti), *refs[k])); rel.append('  peca %s: %d vertices, %d ossos' % (CLASSES[k], len(c), len({*np.nonzero(W[v])[1]})))
    Np = np.zeros_like(P)
    for j in range(3): np.add.at(Np, T[:, j], f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-12))
    Np /= np.linalg.norm(Np, axis=1, keepdims=True) + 1e-12; Np[np.linalg.norm(Np, axis=1) < .5] = (0, 1, 0)
    for _, tr in pedacos(T, W): v, ti = np.unique(T[tr], return_inverse=True); L.append(submalha(P[v], Np[v], np.zeros((len(v), 2)), W[v], ti.reshape(-1, 3)[:, ::-1], 'edge', [(4, 0, 0x22)]))
    cont = {g: {k: [submodelo(o, m, range(len(na)), str, True) for m in ms] for k, (_, ms) in v.items()} for g, _, v in grupos(o)}; alvo = next(v for g, _, v in grupos(o) if g == 'SHARE_body1'); assert desloca(o, alvo) is None; cont['SHARE_body1'][0] = L
    O = bytearray(grava_emo(o, cont, len(materiais(mat)))); D = [grava_tex(ex, sangra(tex, uv))] + [grava_tex(ex, rampa(tm[9], med[k], SOMBRA[CLASSES[k]]), True) for k in (1, 2, 3)] + [tm[3], grava_tex(ex, Image.new('RGB', (32, 32), (128, 128, 255)), True), tm[5]]
    for p in TF.usos(O): O[p] = O[p] if O[p] < len(D) else 0
    O = bytes(O); E = TF.monta_emb(x.le(ml + '.emb'), D); confere(o, O, mat, E, L, P, W, T, na); rel.append('normais a favor %.3f; %d vertices com o contorno; textura %.1f MB' % (fav, sum(len(v) // 64 for _, v in L), len(E) / 1e6))
    return C, a, o, O, mat, E, dict(P=P, W=W, T=T, uv=uv, tex=tex, cl=cl, na=na), rel, sb

def confere(o, O, mat, E, L, P, W, T, na, alvo='SHARE_body1', refs={(0, 5, 6), (0, 1), (0, 2), (0, 3), (4,)}, borda=None):
    """rele o arquivo pronto e compara com o que entrou"""
    assert esqueleto(O) == esqueleto(o) == na and (repouso(O) == repouso(o)).all() and [(g, k, set(v)) for g, k, v in grupos(O)] == [(g, k, set(v)) for g, k, v in grupos(o)]
    nm = {n for n, _, _ in materiais(mat)}; nt = len(emb(E)); ms = next(v for g, _, v in grupos(O) if g == alvo)[0][1]; assert len(ms) == len(L); tot = {True: 0, False: 0}; pts = np.sort((P * 1e4).round(), 0)
    for m in ms:
        (p, mt, ix, os_), = tiras(O, m); n = h(O, m + 16); f = np.frombuffer(O, '>f4', n * 16, m + u(O, m + 20)).reshape(n, 16).astype(float); id_ = np.frombuffer(O, 'u1', n * 64, m + u(O, m + 20)).reshape(n, 64)[:, 48:52]
        assert mt in nm and max(ix) < n and id_.max() < len(os_) <= MAX_OSSOS and np.isfinite(f[:, :11]).all() and (abs(np.linalg.norm(f[:, 3:6], axis=1) - 1) < 1e-3).all() and (f[:, 13:].sum(1) < 1.0001).all()
        d = np.linalg.norm(f[:, None, :3] - P[None], axis=2); j = d.argmin(1); assert d.min(1).max() < 1e-5
        w = np.zeros((n, len(na)))
        for k in range(4): np.add.at(w, (np.arange(n), np.array(os_)[id_[:, 3 - k]]), f[:, 13 + k] if k < 3 else 1 - f[:, 13:].sum(1))
        assert np.median(abs(w - W[j]).max(1)) < 1e-5; tot[mt == 'edge'] += len(da_tira(ix))
    assert tot == {True: len(T) if borda is None else borda, False: len(T)}, tot
    for _, _, v in grupos(O):
        for _, mz in v.values():
            for m in mz: assert {t[1] for t in tiras(O, m)} <= nm
    assert max(O[p] for p in TF.usos(O)) < nt; citadas = [[O[q + 5 + 12 * j] for j in range(h(O, q))] for m in ms for q in [m + u(O, m + u(O, m + 12))]]
    assert {tuple(x) for x in citadas} == refs, citadas

def poe(C, novos, sb):
    """acrescenta a forma aos dois pacotes do Tenma; os anteriores vao para antigos/ e tudo o que ja' havia e' conferido byte a byte"""
    cod = C.get('cod', 'SEY'); lin = cod + ';00;%s;%s;%s;%s\n' % (C['letra'], *C['nomes'], C['dono'])
    for p in ('todos', 'todos_ptbr'):
        assert 'SaintSeiyaRecomp' not in subprocess.run('tasklist', capture_output=True, text=True, errors='ignore').stdout, 'feche o jogo antes'
        d = os.path.join(TF.SAIDA, p); atual, lista = d + '/patch_data.cpk', d + '/formas.txt'; a = M.Cpk(atual); txt_ = open(lista, encoding='utf8').read(); velha = [x for x in txt_.splitlines(True) if x.startswith(cod + ';00;%s;' % C['letra'])]
        assert bool(velha) == bool(set(novos) & set(a.f)) and (not velha or velha[0].split(';')[3:] == lin.split(';')[3:]) and not set(novos) & set(sb.f), 'letra ja usada por outra forma'
        with tempfile.TemporaryDirectory(dir=TF.SAIDA, prefix='tmp_externo_') as tmp:
            fontes = {}
            for i, n in enumerate(sorted(set(a.f) | set(novos))):
                fontes[n] = '%s/%05d' % (tmp, i)
                with open(fontes[n], 'wb') as f: f.write(novos[n] if n in novos else a.le(n))
            sha = M.pacote(sb, fontes, tmp + '/saida/patch_data.cpk'); assert os.path.getsize(tmp + '/saida/patch_data.cpk') < 2**32; b = M.Cpk(tmp + '/saida/patch_data.cpk'); assert set(b.f) == set(a.f) | set(novos)
            for n in b.f: assert b.le(n) == (novos[n] if n in novos else a.le(n)), n
            k = 1
            while os.path.exists(g := os.path.join(TF.SAIDA, 'antigos', '%s_antes_externo_%d' % (p, k))): k += 1
            os.makedirs(g); os.rename(atual, g + '/patch_data.cpk'); os.rename(tmp + '/saida/patch_data.cpk', atual); os.rename(lista, g + '/formas.txt')
            with open(lista, 'w', encoding='utf8', newline='\n') as f: f.write(''.join(x for x in txt_.splitlines(True) if x not in velha).rstrip('\n') + '\n' + lin)
        print('%s: %d arquivos, sha256 %s; anterior em %s' % (p, len(b.f), sha, g), flush=True)

if __name__ == '__main__':
    nome, saida = sys.argv[1:3]; assert not os.path.exists(saida), saida + ' ja existe'
    with ProcessPoolExecutor(min(12, os.cpu_count() - 2)) as ex: C, a, o, O, mat, E, G, rel, sb = converte(nome, ex)
    print('\n'.join(rel)); os.makedirs(saida); base = os.path.join(saida, os.path.basename(a) + C['letra'])
    for e, d in (('.emo', O), ('.emm', mat), ('.emb', E)): open(base + e, 'wb').write(d)
    if sys.argv[3:] == ['grava']: poe(C, {a + C['letra'] + e: d for e, d in (('.emo', O), ('.emm', mat), ('.emb', E))}, sb)
    np.savez(os.path.join(saida, 'malha.npz'), **{k: v for k, v in G.items() if k != 'na'})
