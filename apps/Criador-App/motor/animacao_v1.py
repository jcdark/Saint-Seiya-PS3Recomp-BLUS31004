# -*- coding: utf-8 -*-
"""Animação de fora -> esqueleto do jogo. Entra o giro de cada osso em relação ao repouso do arquivo (blender_anim_v1.py); sai, por quadro, o ângulo de cada osso do jogo e a posição da cintura.
Matrizes em linha (v' = v @ M), como no jogo; os giros D do arquivo vêm em coluna."""
import re
import numpy as np
import biblioteca_v2 as L
DED = ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'); T_ = lambda m: np.swapaxes(m, -1, -2); un = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)

def menor_giro(a, b):
    """matriz em coluna que leva a direção a até b pelo caminho mais curto (aceita vários quadros)"""
    a, b = np.broadcast_arrays(un(np.asarray(a, float)), un(np.asarray(b, float))); v = np.cross(a, b); c = (a * b).sum(-1)[..., None, None]; X = np.zeros(v.shape + (3,)); X[..., 0, 1], X[..., 0, 2], X[..., 1, 0], X[..., 1, 2], X[..., 2, 0], X[..., 2, 1] = -v[..., 2], v[..., 1], v[..., 2], -v[..., 0], -v[..., 1], v[..., 0]
    return np.eye(3) + X + X @ X / np.maximum(1 + c, 1e-6)
def vetor(R):
    """giro em coluna -> eixo vezes ângulo"""
    w = np.sqrt(np.maximum(0, 1 + np.trace(R, axis1=-2, axis2=-1))) / 2; v = np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1) / (4 * np.maximum(w, 1e-4))[..., None]; s = np.linalg.norm(v, axis=-1); return v * (2 * np.arctan2(s, w) / np.maximum(s, 1e-9))[..., None]
def giro(v):
    a = np.linalg.norm(v, axis=-1); k = v / np.maximum(a, 1e-12)[..., None]; X = np.zeros(v.shape + (3,)); X[..., 0, 1], X[..., 0, 2], X[..., 1, 0], X[..., 1, 2], X[..., 2, 0], X[..., 2, 1] = -k[..., 2], k[..., 1], k[..., 2], -k[..., 0], -k[..., 1], k[..., 0]
    return np.eye(3) + np.sin(a)[..., None, None] * X + (1 - np.cos(a))[..., None, None] * (X @ X)

_c = []
def corpo():
    """esqueleto do Seiya: repouso, postura das mãos e quanto as placas da saia seguem as coxas"""
    if _c: return _c[0]
    o = L.origem('SEY'); b = L.DISCO.le('resource/chara/SEY/SEY_00.emo'); g = [L.no(b, i) for i in range(len(L.esqueleto(b)))]; nos = L.esqueleto(b); R0 = np.array(L.mundo(nos, [p for p, _ in g], {k: np.array(m, float).reshape(4, 4) for k, (_, m) in zip(nos, g)})); R0 = {k: R0[nos.index(k)] for k in o.nos}
    def mundo(an):
        d, R = o.curvas(an); W = {}
        for i, k in enumerate(o.nos): m = L.local_quadros(o.local[k], R, k, d + 1, o.local[k], 1.); W[k] = m if o.pai[i] < 0 else m @ W[o.nos[o.pai[i]]]
        return W
    S = [mundo(a) for a in ('BAS_RUN', 'ATK_L01', 'ATK_L02', 'ATK_H01', 'BAS_JUMP_A', 'GRD_KAMAE_A', 'BAS_STEP_F') if a in o.anims]; W = {k: np.concatenate([s[k][::3] for s in S])[:, :3, :3] for k in o.nos}
    G = lambda k: T_(np.linalg.inv(R0[k][:3, :3]) @ W[k]); rel = lambda k: vetor(T_(G('Waist')) @ G(k)); A = np.c_[rel('LLeg1'), rel('RLeg1'), np.ones(len(W['Waist']))]
    saia = {k: np.linalg.lstsq(A, rel(k), rcond=None)[0] for k in o.nos if 'Hanging' in k}; p = mundo('BAS_STAND'); mao = {k: (p[k][0] @ np.linalg.inv(p[o.nos[o.pai[i]]][0]))[:3, :3] for i, k in enumerate(o.nos) if re.fullmatch('[LR](RH|CH|LH|TU|(%s)[123])' % '|'.join(DED), k)}
    _c.append((o, R0, saia, mao)); return _c[0]

def converte(z, ini=0, fim=None, vel=1., parado=False):
    """z: um N.npz do blender_anim_v1 -> (quadros, {(osso, 0 posição ou 1 ângulo, eixo): valores})"""
    o, R0, saia, mao = corpo(); K = [str(k) for k in z['K']]; n = len(z['D']); fim = n - 1 if fim is None else min(int(fim), n - 1); ini = max(0, int(ini)); vel = float(vel)
    if not (fim > ini and .1 <= vel <= 10): raise ValueError('trecho ou velocidade inválidos')
    q = np.arange(ini, fim + 1e-6, vel).round().astype(int); q = q if len(q) > 1 else np.array([ini, fim]); N = len(q); P0 = dict(zip(K, z['P0'].astype(float))); D = {}
    for k, d in zip(K, z['D'][q].astype(float).transpose(1, 0, 2, 3)): D[k] = d
    H = z['H'][q].astype(float); J = {k: m[3, :3] for k, m in R0.items()}; I = np.eye(3); C = {}
    def alinha(osso, a, b, sa, sb): C[osso] = menor_giro(J[b] - J[a], P0[sb] - P0[sa]) if sa in P0 and sb in P0 else I
    alvo = {'Waist': 'Quadril', 'Stomach': 'Barriga', 'Chest': 'Peito' if 'Peito' in D else 'Barriga', 'Neck': 'Pescoco', 'Head': 'Cabeca'}
    for l in 'LR':
        alvo.update({l + 'Shoulder': l + 'Clav', l + 'Arm1': l + 'Arm1', l + 'Arm2': l + 'Arm2', l + 'handRot': l + 'Mao', l + 'Leg1': l + 'Leg1', l + 'Leg2': l + 'Leg2', l + 'Foot': l + 'Pe', l + 'Toe': l + 'Dedao'}); alvo.update({l + d + i: l + d + i for d in DED for i in '123'})
        alinha(l + 'Arm1', l + 'Arm1', l + 'Arm2', l + 'Arm1', l + 'Arm2'); alinha(l + 'Leg1', l + 'Leg1', l + 'Leg2', l + 'Leg1', l + 'Leg2')
        for a, b, f in ((l + 'Arm2', l + 'handRot', l + 'Mao'), (l + 'Leg2', l + 'Foot', l + 'Pe')):
            if f in P0: alinha(a, a, b, a, f)
            else: C[a] = C[a[:-1] + '1']
        C[l + 'handRot'] = C[l + 'Arm2']
        if l + 'Middle1' in P0: alinha(l + 'handRot', l + 'handRot', l + 'Middle1', l + 'Mao', l + 'Middle1')
        for d in DED: C.update({l + d + i: C[l + 'handRot'] for i in '123'})
        if l + 'Dedao' in P0:                                # o pé: só o rumo no chão; a inclinação do osso muda de um esqueleto para outro
            f = lambda v: v * [1, 0, 1]; C[l + 'Foot'] = C[l + 'Toe'] = menor_giro(f(J[l + 'Toe'] - J[l + 'Foot']), f(P0[l + 'Dedao'] - P0[l + 'Pe']))
    G = {b: D[k] @ C.get(b, I) for b, k in alvo.items() if k in D}; W, R = {}, {}; W3 = lambda b: R0[b][:3, :3] @ T_(G[b])
    rel = lambda b: vetor(T_(G['Waist']) @ G[b])
    A = np.c_[rel('LLeg1'), rel('RLeg1'), np.ones(N)]
    for k, c in saia.items(): G[k] = G['Waist'] @ giro(A @ c)
    for l in 'LR':
        for a, b, m in ((l + 'Arm1', l + 'Arm2', l + 'Elbow'), (l + 'Leg1', l + 'Leg2', l + 'Knee')): G[m] = G[a] @ giro(vetor(T_(G[a]) @ G[b]) / 2)
        if l + 'handRot' in G: e = un(G[l + 'Arm2'] @ (J[l + 'handRot'] - J[l + 'Arm2'])); v = vetor(G[l + 'handRot'] @ T_(G[l + 'Arm2'])); G[l + 'handXR'] = giro(e * (v * e).sum(-1, keepdims=True)) @ G[l + 'Arm2']      # um osso só gira, o outro só dobra
    perna = [np.linalg.norm(P0['LLeg2'] - P0['LLeg1']), np.linalg.norm(P0['LPe'] - P0['LLeg2']) if 'LPe' in P0 else 0]; jogo = [np.linalg.norm(J['LLeg2'] - J['LLeg1']), np.linalg.norm(J['LFoot'] - J['LLeg2']) if perna[1] else 0]; f = sum(jogo) / sum(perna)
    pos = (H - H[0]) * f; pos[:, 1] = H[:, 1] * f
    if parado: pos[:, [0, 2]] -= np.linspace(0, 1, N)[:, None] * pos[-1, [0, 2]]
    for i, k in enumerate(o.nos):
        pai = o.nos[o.pai[i]] if o.pai[i] >= 0 else None; m = np.repeat(o.local[k][None], N, 0)
        if k in mao: m[:, :3, :3] = mao[k]
        if k in G: x = W3(k); m[:, :3, :3] = x if pai is None else x @ np.linalg.inv(W[pai][:, :3, :3])
        for l in 'LR':                                       # rumo do braço e da coxa, sem o giro em volta deles
            for a, b, c in ((l + 'ArmDir', l + 'Arm1', l + 'Arm2'), (l + 'LegDir', l + 'Leg1', l + 'Leg2')):
                if k == a: p_ = T_(np.linalg.inv(R0[pai][:3, :3]) @ W[pai][:, :3, :3]); e = J[c] - J[b]; g = menor_giro(p_ @ e, G[b] @ e) @ p_; m[:, :3, :3] = R0[k][:3, :3] @ T_(g) @ np.linalg.inv(W[pai][:, :3, :3])
        if k == 'Waist': m[:, 3, :3] = pos
        W[k] = m if pai is None else m @ W[pai]
        if k in G or k in mao or k.endswith('Dir'):
            a = np.arctan2(m[:, 1, 2], m[:, 2, 2]), -np.arcsin(np.clip(m[:, 0, 2], -1, 1)), np.arctan2(m[:, 0, 1], m[:, 0, 0])
            for e in range(3): R[k, 1, e] = np.degrees(np.unwrap(a[e]))
    pe = min(W[l + 'Foot'][:, 3, 1].min() for l in 'LR'); de = min(W[l + 'Toe'][:, 3, 1].min() for l in 'LR'); pos[:, 1] += max(.09 - pe, .0 - de)      # encosta o pé mais baixo no chão
    for e in range(3): R['Waist', 0, e] = pos[:, e]
    return N - 1, R
