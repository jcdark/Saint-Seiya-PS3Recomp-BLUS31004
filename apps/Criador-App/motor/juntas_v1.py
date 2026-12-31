# -*- coding: utf-8 -*-
"""Juntas de um modelo de fora do jogo: palpite inicial, e a troca de braço aberto (pose T) para braço caído, que é o que o conversor espera.
Medidas com altura 1, y para cima, frente +z, esquerda do personagem +x. Só o lado esquerdo; o direito é o espelho."""
import numpy as np
PONTOS = ['queixo', 'ombro', 'cotovelo', 'pulso', 'quadril', 'joelho', 'tornozelo', 'polegar2'] + [d + n for d in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb') for n in ('_a', '_b')]
PADRAO = dict(queixo=(0, .818, .02), ombro=(.092, .775, -.02), cotovelo=(.170, .650, -.018), pulso=(.258, .555, -.002), quadril=(.046, .528, 0), joelho=(.065, .310, 0), tornozelo=(.075, .064, -.003), polegar2=(.263, .518, .037),
    Index_a=(.295, .520, .020), Index_b=(.313, .472, .025), Middle_a=(.296, .520, .005), Middle_b=(.324, .464, .007), Ring_a=(.296, .520, -.012), Ring_b=(.319, .467, -.012), Pinky_a=(.294, .520, -.026), Pinky_b=(.308, .476, -.027), Thumb_a=(.262, .540, .021), Thumb_b=(.268, .490, .040))
ASA = ['asa_raiz', 'asa_topo', 'asa_meio', 'asa_ponta']      # só nos modelos com ossos de asa: ou os quatro, ou nenhum
BRACO = ['cotovelo', 'pulso', 'polegar2'] + PONTOS[8:]
n_ = lambda v: v / (np.linalg.norm(v) + 1e-12)
degrau = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

def meio(V, p, eixo=2, raio=.03):
    """centro da malha perto de p, no eixo pedido"""
    o = [i for i in range(3) if i != eixo]; q = V[(np.abs(V[:, o] - p[o]) < raio).all(1), eixo]; return (q.min() + q.max()) / 2 if len(q) > 3 else p[eixo]
def eixo_z(V):
    """profundidade do corpo, medida nas canelas: asas e capa puxam o centro do arquivo para trás"""
    q = V[(V[:, 1] > .17) & (V[:, 1] < .35) & (abs(V[:, 0]) > .02) & (abs(V[:, 0]) < .12), 2]; z = (np.quantile(q, .02) + np.quantile(q, .98)) / 2 if len(q) > 20 else 0.; return z if abs(z) > .03 else 0.
def palpite(V, ossos=None):
    dz = 0. if ossos else eixo_z(V)
    if dz: J = palpite_(V - [0, 0, dz]); return {k: [v[0], v[1], round(float(v[2] + dz), 4)] for k, v in J.items()}
    return palpite_(V, ossos)
def palpite_(V, ossos=None):
    V = V[~((abs(V[:, 0]) > .1) & (V[:, 2] < -.085))]        # sem as asas, que ficam atrás do braço
    J = {k: np.array(v, float) for k, v in PADRAO.items()}; o = {k: np.array(v, float) for k, v in (ossos or {}).items()}; tem = lambda *k: all(x in o for x in k)
    if tem('LArm1', 'LArm2', 'LLeg1', 'LLeg2'):              # o arquivo já traz esqueleto
        for k, n in dict(ombro='LArm1', cotovelo='LArm2', pulso='LMao', quadril='LLeg1', joelho='LLeg2', tornozelo='LPe').items():
            if n in o: J[k] = o[n]
        if 'LMao' not in o: J['pulso'] = J['cotovelo'] + (J['cotovelo'] - J['ombro']) * .95
        if 'Cabeca' in o: J['queixo'][1] = o['Cabeca'][1] - .012
        if 'LPe' not in o: J['tornozelo'] = np.array([J['joelho'][0], .064, 0])
    else:
        b = V[(V[:, 1] > .38) & (V[:, 1] < .9) & (V[:, 0] > .12) & (V[:, 0] - J['ombro'][0] > .32 * (J['ombro'][1] - V[:, 1]))]      # a ponta da saia fica mais longe do ombro que a mão, mas quase na vertical
        if len(b):                                           # ponta da mão: o ponto mais longe do ombro
            d = np.linalg.norm(b[:, :2] - J['ombro'][:2], axis=1); p = b[d >= np.quantile(d, .985)].mean(0); a, B = J['ombro'], PADRAO['Middle_b']; u, v = np.array(B[:2]) - a[:2], p[:2] - a[:2]; k = np.linalg.norm(v) / np.linalg.norm(u)
            if .5 < k < 1.8:
                c, s = (u @ v) / (u @ u), (u[0] * v[1] - u[1] * v[0]) / (u @ u); R = np.array([[c, -s], [s, c]])
                for x in BRACO: J[x] = np.r_[a[:2] + R @ (J[x][:2] - a[:2]), J[x][2]]
        t = V[(V[:, 1] < .08) & (V[:, 0] > 0)]
        if len(t): J['tornozelo'][0] = (t[:, 0].min() + t[:, 0].max()) / 2; J['joelho'][0] = (J['quadril'][0] + J['tornozelo'][0]) / 2
        for x in ('cotovelo', 'joelho', 'pulso'):
            z = meio(V, J[x]); q = z - J[x][2]
            for y in ([x] if x != 'pulso' else BRACO[1:]): J[y] = J[y] + [0, 0, q]
    a, b = J['pulso'], None; d = n_(J['pulso'] - J['cotovelo']); P = {k: np.array(v) for k, v in PADRAO.items()}
    if ossos and tem('LArm1', 'LArm2'):                      # dedos: os do arquivo ou o desenho padrão levado para a mão
        d0 = n_(P['pulso'] - P['cotovelo']); f = np.array([0, 0, 1.]); b1 = np.stack([n_(d0 - f * d0[2]), np.cross(f, n_(d0 - f * d0[2])), f]); e = n_(d - f * d[2]); b2 = np.stack([e, np.cross(f, e), f]); M = b1.T @ b2
        for x in BRACO[2:]: J[x] = a + (P[x] - P['pulso']) @ M
        for dd in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'):
            if tem('L%s1' % dd, 'L%s3' % dd): J[dd + '_a'] = o['L%s1' % dd]; J[dd + '_b'] = o['L%s3' % dd] + (o['L%s3' % dd] - o['L%s2' % dd] if 'L%s2' % dd in o else 0)
        if 'LThumb2' in o: J['polegar2'] = o['LThumb2']
        elif tem('LThumb1', 'LThumb3'): J['polegar2'] = (J['Thumb_a'] + J['Thumb_b']) / 2
    J['queixo'][0] = 0; return {k: J[k].round(4).tolist() for k in PONTOS}

def de_regras(C, x):
    """entrada de MODELOS -> juntas da tela. x = largura do ombro usada até hoje (a do osso do jogo)"""
    J = {k: C[k] for k in ('cotovelo', 'pulso', 'quadril', 'joelho', 'tornozelo', 'polegar2')}; J.update(queixo=(0, C['queixo'], .02), ombro=(x, *C['ombro']))
    for d, (a, b) in C['dedos'].items(): J[d + '_a'], J[d + '_b'] = a, b
    return {k: [float(v) for v in J[k]] for k in PONTOS}
def para_regras(J):
    confere(J); t = {k: tuple(J[k]) for k in PONTOS}
    return dict(queixo=t['queixo'][1], ombro=t['ombro'][1:], ombro_x=t['ombro'][0], **{k: t[k] for k in ('cotovelo', 'pulso', 'quadril', 'joelho', 'tornozelo', 'polegar2')}, dedos={d: (t[d + '_a'], t[d + '_b']) for d in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb')})
def confere(J):
    """recusa esqueleto impossível, dizendo o que corrigir"""
    import partes_v1 as PV
    if set(J) - set(ASA if 'asa_raiz' in J else ()) != {*PONTOS, *(x for k in PV.tem(J) for x in PV.PONTOS[k])} or not set(ASA) & set(J) in (set(), set(ASA)) or not all(len(v) == 3 and np.isfinite(v).all() and np.abs(v).max() < 2 for v in J.values()): raise ValueError('esqueleto incompleto')
    y = lambda k: J[k][1]
    for a, b in (('queixo', 'ombro'), ('ombro', 'quadril'), ('quadril', 'joelho'), ('joelho', 'tornozelo')):
        if y(a) - y(b) < .01: raise ValueError('o ponto "%s" precisa ficar acima de "%s"' % (a, b))
    for a, b in (('ombro', 'cotovelo'), ('cotovelo', 'pulso'), ('pulso', 'Middle_a'), *((d + '_a', d + '_b') for d in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'))):
        if np.linalg.norm(np.subtract(J[a], J[b])) < .008: raise ValueError('os pontos "%s" e "%s" estão no mesmo lugar' % (a, b))
    for a, b in zip(ASA, ASA[1:]):
        if a in J and np.linalg.norm(np.subtract(J[a], J[b])) < .02: raise ValueError('os pontos "%s" e "%s" estão no mesmo lugar' % (a, b))
    PV.confere(J)
    if any(J[k][0] < 0 or J[k][0] == 0 and k in (*PONTOS, *ASA) for k in J if k != 'queixo'): raise ValueError('todos os pontos ficam no lado esquerdo do personagem; o direito é o espelho')

def dist_osso(P, a, b):
    a, b = np.array(a, float), np.array(b, float); t = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); return np.linalg.norm(P - a - t[:, None] * (b - a), axis=1)
def asas(V, T, J):
    """vértices de asa: atrás do corpo, longe do braço e ligados a uma parte bem para fora. Vão inteiros com o peito. Capa larga também entra"""
    ax = abs(V[:, 0]); z = V[:, 2] - (J['ombro'][2] + .02); Q = np.c_[ax, V[:, 1:]]; m = [J['Middle_b'], J['pulso'], J['cotovelo'], J['ombro']]; d = np.min([dist_osso(Q, a, b) for a, b in zip(m, m[1:])], 0)
    pode = (z < -.05) & (ax > .05) & (d > .055) & ~((ax < .1) & (V[:, 1] > J['queixo'][1] - .01)) & ~((ax < .13) & (V[:, 1] < J['quadril'][1] + .1)) & (V[:, 1] > J['tornozelo'][1] + .09); certo = pode & (ax > .16) & (z < -.09)
    if certo.sum() < 30: return np.zeros(len(V), bool)
    A = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); A = A[pode[A].all(1)]; m = certo.copy()
    while True:
        n = m.copy(); n[A[m[A[:, 0]], 1]] = True; n[A[m[A[:, 1]], 0]] = True
        if (n == m).all(): break
        m = n
    # pena que só se liga ao resto pela asa: sem isto ela ia com o quadril e flutuava na corrida
    A = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); A = A[~m[A].any(1)]; c = np.arange(len(V))
    while True:
        n = c.copy(); np.minimum.at(n, A[:, 0], c[A[:, 1]]); np.minimum.at(n, A[:, 1], c[A[:, 0]])
        if (n == c).all(): break
        c = n
    corpo = np.bincount(c[~m]).argmax(); toca = np.zeros(len(V), bool); q = T[m[T].any(1)]; toca[c[q[~m[q]]]] = True; return m | (toca[c] & (c != corpo))

def abaixa_bracos(V, J, alvo=52):
    """pose T -> braço caído em `alvo` graus: gira o braço inteiro em volta do ombro. Já caído, não mexe"""
    J = {k: np.array(v, float) for k, v in J.items()}; o, p = J['ombro'], J['pulso']; ang = np.degrees(np.arctan2(o[1] - p[1], p[0] - o[0])); V = V.copy()
    if ang >= 38: return V, {k: v.tolist() for k, v in J.items()}, 0.
    g = np.radians(ang - alvo); d = n_((p - o)[:2])
    def gira(P, m, s): a = g * m; x, y = P[:, 0] * s - o[0], P[:, 1] - o[1]; P = P.copy(); P[:, 0] = s * (o[0] + np.cos(a) * x - np.sin(a) * y); P[:, 1] = o[1] + np.sin(a) * x + np.cos(a) * y; return P
    for s in (1, -1):
        u = (V[:, 0] * s - o[0]) * d[0] + (V[:, 1] - o[1]) * d[1]; w = np.abs(-(V[:, 0] * s - o[0]) * d[1] + (V[:, 1] - o[1]) * d[0]); V = gira(V, degrau(u, -.03, .05) * (1 - degrau(w, .13, .20)), s)
    for k in BRACO: J[k] = gira(J[k][None], 1., 1)[0]
    return V, {k: v.tolist() for k, v in J.items()}, float(ang)
