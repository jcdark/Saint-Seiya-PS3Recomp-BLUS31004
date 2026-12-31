# -*- coding: utf-8 -*-
"""Modelo do Saint Seiya EX (FBX com varias pecas e texturas separadas, sem esqueleto) como forma nova de um personagem do Batalha.
  python modelo_ex_v3.py NOME PASTA_DE_SAIDA      converte e confere, sem mexer nos pacotes; a pasta nao pode existir
  python modelo_ex_v3.py NOME PASTA_DE_SAIDA grava   faz o mesmo e poe a forma nos dois pacotes de visuais/preparo_tenma (os anteriores vao para antigos/)
Usa a versao leve do arquivo (pecas sem "_mi_"), que tem o tamanho dos lutadores do Batalha. Encaixe e gravacao sao os do modelo_externo_v1.py.
v2: a mao fica do tamanho original (a v1 esticava os dedos ate' os ossos do jogo) e as mechas da frente seguem o peito, sem entrar no ombro.
v3: punho dobra aos poucos; ombros alargados ate' a articulacao do jogo antes do encaixe (a v2 esticava so' a pele entre o vestido e o braco)."""
import modelo_externo_v1 as X
from modelo_externo_v1 import *

FBX = os.path.expanduser('~/Downloads/Saint Seiya EX - FBX')
# juntas do lado esquerdo, em metros do modelo (frente = +z, esquerda dela = +x). escala e fundo: tamanho e recuo no jogo.
MODELOS = {'saori': {
    'fbx': 'saori/saori.fbx', 'tex': 'saori/textures/saori_0_%s_bm.png', 'molde': 'SHK/SHK_00p', 'cod': 'SHK', 'letra': 'q', 'dono': 'ATG', 'nomes': ('Saori', 'Saori'), 'grupo': 'SHARE_body',
    'corpo': ('saori_0_body_0', 'metal'), 'pele': ('saori_0_body_1', 'Simplify'), 'rosto': ('saori_0_face_0', 'face'), 'arma': ('saori_0_weapon_0', 'weapon'),
    'escala': .955, 'fundo': -.0525, 'cintura': 1.0993, 'pescoco': 1.3579, 'cabeca': 1.4815,
    'ombro': (.141, 1.322, -.0855), 'alarga': .039, 'cotovelo': (.258, 1.160, -.090), 'pulso': (.372, .965, -.050),
    'quadril': (.055, .955, -.065), 'joelho': (.058, .530, -.060), 'tornozelo': (.058, .100, -.105), 'ponta_pe': (.058, .015, .030),
    'dedos': {'Index': ((.425, .912, -.030), (.464, .840, -.022)), 'Middle': ((.426, .915, -.045), (.460, .828, -.040)), 'Ring': ((.423, .915, -.058), (.441, .839, -.055)),
              'Pinky': ((.414, .918, -.070), (.422, .853, -.067)), 'Thumb': ((.374, .950, -.032), (.394, .879, -.002))}, 'polegar2': (.386, .920, -.019),
    'arma_escala': .815, 'arma_x': -.69}}
SOMBRA = (None, .72, .74, .60)                      # quanto da cor sobra na sombra
CLASSES = ('metal', 'pele', 'branco', 'cabelo')
LUGAR = {'metal': (0, 0, 1024), 'Simplify': (1024, 0, 512), 'face': (1536, 0, 512), 'weapon': (1024, 512, 512)}      # onde cada textura vai na folha de 2048 x 1024

def le(c):
    """-> {peca: (vertices, triangulos, uv por canto, normal por canto)}, com y para cima; pontos repetidos nas emendas juntados"""
    b = open(c, 'rb').read(); ob = next(x for x in X.nos_fbx(b) if x[0] == 'Objects')[2]; R = {}; f = lambda n, q: next(x for x in q[2] if x[0] == n)
    G = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    for g in ob:
        if g[0] != 'Geometry': continue
        nome = g[1][1].split(b'\0')[0].decode(); V = f('Vertices', g)[1][0].reshape(-1, 3); I = f('PolygonVertexIndex', g)[1][0].copy(); assert (I[2::3] < 0).all() and (I[::3] >= 0).all(), 'exportar com triangulos'; I[2::3] = ~I[2::3]
        U, N = f('LayerElementUV', g), f('LayerElementNormal', g); uv = f('UV', U)[1][0].reshape(-1, 2)[f('UVIndex', U)[1][0]] * [1, -1] + [0, 1]; n = f('Normals', N)[1][0].reshape(-1, 3)[f('NormalsIndex', N)[1][0]]
        P, k = np.unique((V @ G).round(5), axis=0, return_inverse=True); T = k.reshape(-1)[I.reshape(-1, 3)]; ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2]); R[nome] = (P, T[ok], uv.reshape(-1, 3, 2)[ok], (n @ G).reshape(-1, 3, 3)[ok])
    return R

def junta(C):
    """as quatro pecas numa malha so', nas coordenadas do jogo (z trocado) -> V, T, uv na folha, normais, peca de cada triangulo, folha de textura"""
    R = le(os.path.join(FBX, C['fbx'])); folha = Image.new('RGB', (2048, 1024)); Vs, Ts, Us, Ns, K = [], [], [], [], []; n = 0
    for k, parte in enumerate(('corpo', 'pele', 'rosto', 'arma')):
        peca, t = C[parte]; V, T, uv, N = R[peca]; x, y, l = LUGAR[t]; im = Image.open(os.path.join(FBX, C['tex'] % t)).convert('RGB').resize((l, l), Image.LANCZOS)
        # os triangulos repetem a textura: cada um volta para a primeira copia
        uv = uv - np.floor(uv.mean(1, keepdims=True)); folha.paste(im, (x, y)); uv = (uv.clip(.5 / l, 1 - .5 / l) * l + [x, y]) / [2048, 1024]
        if parte == 'rosto': V, N = V * [-1, 1, -1], N * [-1, 1, -1]          # o rosto vem no espaco do osso, virado para tras
        Vs.append(V * [1, 1, -1]); Ns.append(N * [1, 1, -1]); Ts.append(T + n); Us.append(uv); K.append(np.full(len(T), k)); n += len(V)
    return np.concatenate(Vs), np.concatenate(Ts), np.concatenate(Us), np.concatenate(Ns), np.concatenate(K), folha

def alarga(C, V, quais):
    """o ombro do arquivo e' mais estreito que o do jogo: abre o alto do tronco aos poucos e leva o braco inteiro junto -> C com as juntas do braco no lugar novo, V"""
    d = C['alarga']; x = abs(V[:, 0]); t = (1.345 - V[:, 1]).clip(0) * .4; V = V.copy(); V[:, 0] += np.sign(V[:, 0]) * d * degrau(x, .045 + t, .125 + t) * (quais & (V[:, 1] > .8) & (V[:, 1] < 1.45)); m = lambda p: (p[0] + d, *p[1:])
    return {**C, **{k: m(C[k]) for k in ('ombro', 'cotovelo', 'pulso', 'polegar2')}, 'dedos': {k: (m(a), m(b)) for k, (a, b) in C['dedos'].items()}}, V

def mao_original(C, o, na, S):
    """dedos no tamanho do arquivo, presos onde a palma termina; so' as juntas e a direcao vem do jogo"""
    J = dict(zip(na, repouso(o)[:, 3, :3])); S = list(S); e = C['escala']; n = lambda v: v / np.linalg.norm(v)
    def poe(osso, m, a, A): c = Mapa((0, 0, 0), (0, 0, 0)); c.L, c.N, c.a, c.A = m.L, m.N, a, A; S[na.index(osso)] = c
    for l, s in (('L', 1), ('R', -1)):
        H = S[na.index(l + 'handXR')]; q = lambda p: np.array([p[0] * s, p[1], -p[2]])
        for d, (a, b) in C['dedos'].items():
            a, b = q(a), q(b)
            if d == 'Thumb': k = q(C['polegar2']); K = H.vai(k); K = K + (J[l + 'Thumb2'] - K) * .3; poe(l + 'Thumb1', H, a, H.vai(a)); D = n(n(H.vai(b) - H.vai(k)) * .25 + n(J[l + 'Thumb3'] - J[l + 'Thumb2']) * .75); c = np.linalg.norm(b - k) * e; m = Mapa(k, K, b, K + D * c, e); poe(l + 'Thumb2', m, k, K); poe(l + 'Thumb3', m, k + (b - k) * .5, K + D * c * .5); continue
            A = H.vai(a); D = n((H.vai(b) - A) * [1, 0, 1]); c = np.linalg.norm(b - a) * e; m = Mapa(a, A, b, A + D * c, e)
            for i, x in enumerate((0, *(min(np.linalg.norm(J[l + d + str(i)] - J[l + d + '1']), f * c) for i, f in ((2, .5), (3, .8))))): poe(l + d + str(i + 1), m, a + n(b - a) * x / e, A + D * x)
    return S

def punho(C, V, W, ix, quem):
    """handXR so' gira e handRot dobra: a palma inteira e' de handRot, como no modelo do jogo (meio a meio, a palma dobrava so' metade e os dedos inteiros)"""
    for l, s in (('L', 1), ('R', -1)):
        e = np.array([s, 1, -1]); p = np.array(C['pulso']) * e; k = (np.array(C['dedos']['Middle'][0]) + C['dedos']['Ring'][0]) / 2 * e; x = (V - p) @ ((k - p) / np.linalg.norm(k - p)); a, b = ix[l + 'handXR'], ix[l + 'handRot']
        q = np.nonzero(quem & (V[:, 0] * s > C['cotovelo'][0]) & (x > -.065))[0]; w = W[q].copy(); mao = w[:, a] + w[:, b]; w[:, [a, b]] = 0; m, r = degrau(x[q], -.065, -.02), degrau(x[q], -.035, .008)
        antes = x[q] < -.012; f = w.sum(1); w[antes] *= ((1 - m) / np.maximum(f, 1e-9))[antes, None]; mao = np.where(antes, np.where(f > 1e-6, m, 1), mao); w[:, a] = mao * (1 - r); w[:, b] = mao * r; W[q] = w

def pesos(C, V, T, peca, tipo, o, na, S):
    """tipo: classe de cada triangulo (CLASSES). Roupa, cabelo, corpo e pernas copiam a Atena que ja' esta' no jogo; joias seguem a pele; cabeca e baculo sao rigidos"""
    base = partes_da_base(o); ix = {n: i for i, n in enumerate(na)}; W = np.zeros((len(V), len(na))); I = ilhas(len(V), T); feito = np.zeros(len(V), bool); y = V[:, 1]; so = np.eye(len(na))
    pv = np.zeros(len(V), int); pv[T] = peca[:, None]; tv = np.zeros(len(V), int); tv[T] = tipo[:, None]
    volta = {g: (sum(w[:, [i]] * S[i].volta(p) for i in np.unique(np.nonzero(w)[1])), w) for g, (p, w) in base.items()}
    reto = lambda p: p
    def roda(p): a = np.arctan2(p[:, 0], p[:, 2] - .065); return np.c_[p[:, 1], .3 * np.cos(a), .3 * np.sin(a)]      # saia mais larga que a da base: vale altura e direcao, nao a distancia
    def copia(quem, gs, k=4, f=reto, sem=()):
        p = np.concatenate([volta[g][0] for g in gs]); w = np.concatenate([volta[g][1] for g in gs]); ok = w[:, [ix[s] for s in sem]].sum(1) < .01; p, w = f(p[ok]), w[ok]; q = np.nonzero(quem)[0]; feito[q] = True
        for q in np.array_split(q, len(q) // 500 + 1):
            d = np.linalg.norm(f(V[q])[:, None] - p[None], axis=2); z = np.argsort(d, 1)[:, :k]; g = 1 / (np.take_along_axis(d, z, 1) + 2e-3) ** 2; W[q] = (w[z] * g[..., None]).sum(1) / g.sum(1)[:, None]
    lim = {i: (V[I == i].min(0), V[I == i].max(0), (I == i).sum(), pv[I == i][0], tv[I == i][0]) for i in np.unique(I)}; de = lambda f: np.isin(I, [i for i in lim if f(*lim[i])]); rig = lambda q, n: (W.__setitem__(q, so[ix[n]]), feito.__setitem__(q, True))
    pend = [n for n in na if 'Hanging' in n]; asas = [n for n in na if n in ('VFXBright_02',)]
    pele = de(lambda a, b, n, p, c: p == 1 and c == 1 and b[1] > 1.4); saia = de(lambda a, b, n, p, c: p == 1 and c == 2 and n > 300 and b[1] - a[1] > .8); cab = de(lambda a, b, n, p, c: p == 1 and c == 3)
    copia(saia, ['CLOTH_west_S', 'CLOTH_pad'], f=roda); copia(cab, ['PARTS_hair']); copia(pele, ['SHARE_leg', 'CLOTH_arms', 'CLOTH_body'], sem=pend + asas)
    copia(de(lambda a, b, n, p, c: p == 1 and b[1] < 1.1 and a[1] < .03 and b[1] > .5 and not (c == 2 and n > 300 and b[1] - a[1] > .99)) & ~saia, ['SHARE_body', 'CLOTH_legs', 'CLOTH_west_F'])
    copia(de(lambda a, b, n, p, c: p == 1 and b[1] < .2), ['CLOTH_west_F', 'CLOTH_legs']); copia(de(lambda a, b, n, p, c: (p == 1 and a[1] > 1.1 and 1.3 < b[1] < 1.45 and c != 3) or (p == 0 and n > 100 and b[1] < 1.3 and a[1] < 1.1)), ['CLOTH_body', 'SHARE_leg'], sem=pend + asas)
    # pescoco: entre o peito e a cabeca; nada da pele acima da clavicula fica com os ombros
    t = pele & (abs(V[:, 0]) < .075); a, b = degrau(y, 1.365, 1.400), degrau(y, 1.425, 1.460); W[t] *= (1 - a[t])[:, None]; W[t, ix['Neck']] += (a * (1 - b))[t]; W[t, ix['Head']] += (a * b)[t]
    maos(C, V, W, ix, S, na, pele & (y < 1.05)); punho(C, V, W, ix, pele & (y < 1.1))
    # mechas da frente: da clavicula para baixo andam com o peito que esta' atras delas, sem os bracos; soltas na cabeca, entravam no busto e no ombro
    f = np.isin(I, [i for i in lim if lim[i][3] == 1 and lim[i][4] == 3 and lim[i][0][1] < 1.3 and lim[i][0][2] < -.03]) & (V[:, 2] < .06); r = np.nonzero(feito & ~cab & ~saia & (abs(V[:, 0]) < .13) & (y > 1.05) & (y < 1.36))[0]
    w = W[r].copy(); w[:, [i for i, n in enumerate(na) if n[0] in 'LR' and any(s in n for s in ('Arm', 'hand', 'Shoulder'))]] = 0; ok = w.sum(1) > .5; r, w = r[ok], w[ok] / w[ok].sum(1)[:, None]; q = np.nonzero(f)[0]
    d = np.linalg.norm(V[q][:, None] - V[r][None], axis=2); z = np.argsort(d, 1)[:, :12]; g = 1 / (np.take_along_axis(d, z, 1) + .02); w = (w[z] * g[..., None]).sum(1) / g.sum(1)[:, None]; m = 1 - degrau(y[q], 1.33, 1.50); W[q] = W[q] * (1 - m)[:, None] + w * m[:, None]
    viz = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    def alisa(liso, vezes):
        for _ in range(vezes):
            s_, g = np.zeros_like(W), np.zeros(len(V))
            for a, b in ((0, 1), (1, 0)): np.add.at(s_, viz[:, a], W[viz[:, b]]); np.add.at(g, viz[:, a], 1)
            W[liso] = (W[liso] + s_[liso] / np.maximum(g[liso], 1)[:, None]) / 2
    alisa(saia | cab, 4); alisa(feito & ~saia & ~cab & (y > .1) & ~(pele & (y < 1.0)), 2)
    for i, (a, b, n, p, c) in lim.items():
        q = I == i
        if p == 3: rig(q, 'VFXBright_04')
        elif p == 2 or (p == 0 and b[1] > 1.45 and a[1] > 1.45): rig(q, 'Head')
        elif not feito[q].any():                       # joia ou enfeite: inteira com a media da pele logo abaixo
            r = np.nonzero(feito & (pv == 1) & ~cab)[0]; d = np.linalg.norm(V[r][:, None] - V[q][None], axis=2).argmin(0); W[q] = W[r[d]].mean(0); feito[q] = True
    assert feito.all(), 'parte sem dono: %s' % [lim[i] for i in np.unique(I[~feito])]
    z = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, z, 0, 1); W[W < .01] = 0; return W / W.sum(1)[:, None], I, saia

def classe_ex(folha, uv, T, peca, n):
    """material pela cor mais comum em cada peca solta: joia e baculo sao metal, rosto e' pele; no resto decide a textura"""
    t = np.asarray(folha); b = np.array([(i / 6, j / 6, 1 - (i + j) / 6) for i in range(1, 6) for j in range(1, 6 - i)]); p = np.einsum('sk,tkc->tsc', b, uv); c = t[(p[..., 1] * 1024).astype(int).clip(0, 1023), (p[..., 0] * 2048).astype(int).clip(0, 2047)].astype(float)
    r, g, z = np.moveaxis(c, 2, 0); q = np.where((z > g + 45) & (z > 200), 3, np.where((r > z + 25) & (r > 200), 1, 2)); I = ilhas(n, T)[T[:, 0]]; k = np.zeros(len(T), int)
    for i in np.unique(I): k[I == i] = np.bincount(q[I == i].ravel(), minlength=4).argmax()
    k[peca == 2] = 1; k[(peca == 0) | (peca == 3)] = 0; return k, c, q

def converte(nome, ex):
    C = MODELOS[nome]; x = M.Cpk(os.path.join(TF.SAIDA, 'todos', 'patch_data.cpk')); ml = 'resource/chara/' + C['molde']; o, mat = x.le(ml + '.emo'), x.le(ml + '.emm'); tm = [d for _, d in emb(x.le(ml + '.emb'))]
    V, T, uv, N, peca, folha = junta(C); cl, amostra, tipo = classe_ex(folha, uv, T, peca, len(V)); import cores_anime_v2; folha = Image.fromarray(cores_anime_v2.cores(nome, np.asarray(folha), uv, cl)); amostra = classe_ex(folha, uv, T, peca, len(V))[1]; corpo = np.zeros(len(V), bool); corpo[T[(peca < 2) & (cl != 3)]] = True; C, V = alarga(C, V, corpo); na, S = mapas(C, o); S = mao_original(C, o, na, S); W, I, saia = pesos(C, V, T, peca, cl, o, na, S)
    # o baculo do molde fica deitado na mao: a ponta para a frente
    ar = np.isin(I, np.unique(I[T[peca == 3]])); iv = na.index('VFXBright_04'); J = repouso(o)[iv, 3, :3]; e = C['arma_escala']; b = Mapa((0, 0, 0), (0, 0, 0)); b.L = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]) * e; b.N = b.L / e
    b.a = np.array([C['arma_x'], V[ar, 1].min(), 0]); b.A = np.array([J[0], J[1], .88]); S = list(S); S[iv] = b
    usa = np.unique(np.nonzero(W)[1]); P = sum(W[:, [i]] * S[i].vai(V) for i in usa); Nc = sum(W[T][..., [i]] * (N @ S[i].N) for i in usa); Nc /= np.linalg.norm(Nc, axis=2, keepdims=True)
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); fav = ((f[:, None] * Nc).sum(-1) > 0).mean(); assert fav > .95, 'triangulos ao contrario: %.3f' % fav
    med = {k: np.median(amostra[(tipo == k) & (cl == k)[:, None]], 0) for k in (1, 2, 3)}; L = []; rel = ['%s: %d triangulos, cor %s' % (c, (cl == k).sum(), med[k].round().astype(int).tolist() if k else '-') for k, c in enumerate(CLASSES)]
    # a saia e' uma folha so': o lado de dentro e' a mesma malha virada
    q = np.nonzero(saia[T].all(1))[0]; Td, uvd, Nd, cd = np.r_[T, T[q][:, ::-1]], np.r_[uv, uv[q][:, ::-1]], np.r_[Nc, -Nc[q][:, ::-1]], np.r_[cl, cl[q]]
    refs = {0: ('cloth_gold', [(0, 0, 0x22), (5, 0, 0x22), (6, 0, 0x22)]), **{k: ('body_skin', [(0, 0, 0x22), (k, 0x22, 0x22)]) for k in (1, 2, 3)}}
    for k in range(4):
        q = np.nonzero(cd == k)[0]
        for _, tr in pedacos(Td[q], W):
            tr = q[tr]; ch = {}; ti = [[ch.setdefault((int(Td[i, j]), *uvd[i, j].round(5), *Nd[i, j].round(1)), (len(ch), i, j))[0] for j in range(3)] for i in tr]; c = sorted(ch.values()); i_, j_ = np.array([x[1] for x in c]), np.array([x[2] for x in c]); v = Td[i_, j_]
            L.append(submalha(P[v], Nd[i_, j_], uvd[i_, j_], W[v], np.array(ti), *refs[k])); rel.append('  peca %s: %d vertices, %d ossos' % (CLASSES[k], len(c), len({*np.nonzero(W[v])[1]})))
    Np = np.zeros_like(P)
    for j in range(3): np.add.at(Np, T[:, j], f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-12))
    Np /= np.linalg.norm(Np, axis=1, keepdims=True) + 1e-12; Np[np.linalg.norm(Np, axis=1) < .5] = (0, 1, 0)
    for _, tr in pedacos(T, W): v, ti = np.unique(T[tr], return_inverse=True); L.append(submalha(P[v], Np[v], np.zeros((len(v), 2)), W[v], ti.reshape(-1, 3)[:, ::-1], 'edge', [(4, 0, 0x22)]))
    cont = {g: {k: [submodelo(o, m, range(len(na)), str, True) for m in ms] for k, (_, ms) in v.items()} for g, _, v in grupos(o)}; alvo = next(v for g, _, v in grupos(o) if g == C['grupo']); assert desloca(o, alvo) is None; cont[C['grupo']][0] = L
    O = bytearray(grava_emo(o, cont, len(materiais(mat)))); D = [grava_tex(ex, folha)] + [grava_tex(ex, rampa(tm[12], med[k], SOMBRA[k]), True) for k in (1, 2, 3)] + [tm[4], grava_tex(ex, Image.new('RGB', (32, 32), (128, 128, 255)), True), tm[7]]
    for p in TF.usos(O): O[p] = O[p] if O[p] < len(D) else 0
    O = bytes(O); E = TF.monta_emb(x.le(ml + '.emb'), D); confere(o, O, mat, E, L, P, W, Td, na, C['grupo'], borda=len(T)); rel.append('normais a favor %.3f; %d vertices com o contorno; textura %.1f MB' % (fav, sum(len(v) // 64 for _, v in L), len(E) / 1e6))
    return C, O, mat, E, dict(P=P, W=W, T=Td, uv=uvd, tex=np.asarray(folha), cl=cd), rel

if __name__ == '__main__':
    nome, saida = sys.argv[1:3]; assert not os.path.exists(saida), saida + ' ja existe'
    with ProcessPoolExecutor(min(12, os.cpu_count() - 2)) as ex: C, O, mat, E, G, rel = converte(nome, ex)
    print('\n'.join(rel)); os.makedirs(saida)
    nome_ = C['cod'] + '_00' + C['letra']; novos = {nome_ + '.emo': O, nome_ + '.emm': mat, nome_ + '.emb': E}
    for n, d in novos.items(): open(os.path.join(saida, n), 'wb').write(d)
    np.savez(os.path.join(saida, 'malha.npz'), **G)
    if sys.argv[3:] == ['grava']: X.poe(C, {'resource/chara/%s/%s' % (C['cod'], n): d for n, d in novos.items()}, M.Cpk(os.path.join(M.JOGO, 'resource.cpk')))
