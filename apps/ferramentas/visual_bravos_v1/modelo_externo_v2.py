# -*- coding: utf-8 -*-
"""Modelo de gerador 3D (FBX em pose A, corpo e armadura numa malha SO', cor + metallic) como forma nova de um lutador.
  python modelo_externo_v2.py NOME PASTA_DE_SAIDA      converte e confere; nao mexe nos pacotes. A pasta nao pode existir
O v1 separa as partes pelas pecas soltas da malha; aqui elas vem coladas, entao quem separa e' o metallic, a cor e a posicao. Gravar: grava_modelos_v1.py. Passos em GUIA-MODELO-EXTERNO_v4.md."""
import re, modelo_externo_v1 as X, modelo_ex_v3 as E3, bravos_golpes as B
from modelo_externo_v1 import *

ARTE = os.path.join(M.RAIZ, 'arte/modelos_externos'); MOLDE = ARTE + '/molde_SEY_00l/SEY_00l'          # materiais e tabelas de luz (forma l do Tenma)
# medidas com altura 1, frente +z, esquerda dele +x (modelo_externo_ver_v2.py mede). ombro: o x vem do osso do jogo.
# pad: ombreira rigida. ante: metal que segue o antebraco. saia: tecido ou placas que pendem da cintura. cabelo: cor (r, g, b de 0 a 255). gola: altura ate' onde o metal ainda e' do peito.
MODELOS = {
    'tenma_v1': dict(rosto=True, cod='SEY', letra='s', dono='TNM', nomes=('Tenma V1', 'Tenma V1'), base='SEY/SEY_00', corpo='SEY/SEY_00j', escala=1.73, queixo=.818, quadril=(.045, .520, 0),
        ombro=(.765, -.015), cotovelo=(.152, .642, -.018), pulso=(.214, .533, -.008), joelho=(.066, .295, -.002), tornozelo=(.073, .055, -.005), polegar2=(.2115, .500, .033),
        dedos={'Index': ((.241, .497, .018), (.254, .446, .0235)), 'Middle': ((.244, .497, .003), (.262, .441, .0065)), 'Ring': ((.244, .497, -.0125), (.256, .446, -.0125)), 'Pinky': ((.242, .497, -.0265), (.246, .459, -.0275)), 'Thumb': ((.210, .522, .025), (.2125, .472, .040))},
        pad=lambda x, y, z: (y > .742) & (x > .040), ante=lambda x, y, z: x > .13, saia=lambda x, y, z: (y > .43) & (y < .60) & (x < .14), saia_metal=True, coxa=.428, gola=.83, cabelo=lambda r, g, b: (r < 125) & (r > b + 8) & (r < 2.6 * g + 25)),
    'tenma_v2': dict(cod='SEY', letra='t', dono='TNM', nomes=('Tenma V2', 'Tenma V2'), base='SEY/SEY_00', corpo='SEY/SEY_00j', escala=1.73, queixo=.808, quadril=(.045, .520, -.005),
        ombro=(.775, -.028), cotovelo=(.170, .640, -.027), pulso=(.275, .547, -.018), joelho=(.066, .300, -.008), tornozelo=(.075, .062, -.010), polegar2=(.2775, .502, .018),
        dedos={'Index': ((.313, .507, .0094), (.328, .465, .011)), 'Middle': ((.313, .507, -.006), (.341, .459, -.005)), 'Ring': ((.313, .507, -.0224), (.337, .460, -.021)), 'Pinky': ((.312, .507, -.037), (.332, .467, -.0366)), 'Thumb': ((.269, .530, .010), (.281, .480, .0204))},
        pad=lambda x, y, z: (x > .06) & (y > np.maximum(.705, .685 + (x - .06) * .55)), ante=lambda x, y, z: x > .13, saia=lambda x, y, z: (y < .60) & (x < .16) & (((x > .058) & (y > .485)) | ((x > .104) & (y > .46))), saia_metal=True, coxa=.48, gola=.825, cabelo=lambda r, g, b: (r < 125) & (r > b + 5) & (r < 2.6 * g + 25)),
    'seiya_tekaihen': dict(cod='SEY', letra='u', dono='', nomes=('Tekaihen', 'Tekaihen'), base='SEY/SEY_00', corpo='SEY/SEY_00j', escala=1.73, queixo=.813, quadril=(.045, .530, 0),
        ombro=(.780, -.018), cotovelo=(.172, .655, -.015), pulso=(.281, .552, .0064), joelho=(.060, .313, .000), tornozelo=(.067, .065, .003), polegar2=(.287, .510, .047),
        dedos={'Index': ((.320, .518, .0344), (.344, .4725, .041)), 'Middle': ((.320, .518, .020), (.352, .4655, .0244)), 'Ring': ((.320, .518, .0044), (.350, .4685, .005)), 'Pinky': ((.318, .518, -.010), (.348, .474, -.0104)), 'Thumb': ((.278, .540, .035), (.2886, .4885, .054))},
        pad=lambda x, y, z: (x > .05) & (y > np.maximum(.737, .715 + (x - .06) * .45)), ante=lambda x, y, z: x > .183 + (.74 - y).clip(0) * .28 - (y < .665) * .06, saia=lambda x, y, z: (y < .645) & (x < .12) & (((x > .05) & (y > .495)) | ((x < .05) & (y > .52))), saia_metal=True, coxa=.48, gola=.835, cabelo=lambda r, g, b: (r < 125) & (r > b + 8) & (r < 2.6 * g + 25)),
    'hyoga_midgar': dict(rosto_de='HYG/HYG_00l', corte=.46, cod='HYG', letra='m', dono='', nomes=('Midgar', 'Midgar'), base='HYG/HYG_00', emm='HYG/HYG_00g', corpo='HYG/HYG_00l', escala=1.82, queixo=.825, quadril=(.048, .530, -.002),
        ombro=(.785, -.005), cotovelo=(.186, .660, -.003), pulso=(.278, .567, .0106), joelho=(.066, .317, .010), tornozelo=(.078, .063, .010), polegar2=(.279, .520, .056),
        dedos={'Index': ((.318, .527, .043), (.342, .4785, .0504)), 'Middle': ((.318, .527, .028), (.3506, .4735, .0316)), 'Ring': ((.318, .527, .011), (.348, .475, .012)), 'Pinky': ((.316, .527, -.0056), (.344, .4845, -.0056)), 'Thumb': ((.276, .550, .040), (.280, .4945, .063))},
        pad=None, ante=lambda x, y, z: (x > .2) | ((x > .165) & (y < .69)), saia=lambda x, y, z: (y < .632) & (x < .12) & (((x > .05) & (y > .505)) | ((x > .09) & (y > .495))), saia_metal=False, coxa=.505, gola=.835, cabelo=lambda r, g, b: (r > 150) & (g > .68 * r) & (b < .62 * g)),
    'siegfried_sem_armadura': dict(cod='IKI', letra='q', dono='SFD', nomes=('Sem Armadura', 'Sin Armadura'), base='IKI/IKI_00p', emm='IKI/IKI_00p', corpo='IKI/IKI_00j', escala=1.727, queixo=.867, quadril=(.045, .555, 0),
        ombro=(.800, -.015), cotovelo=(.197, .663, -.010), pulso=(.277, .586, .011), joelho=(.063, .333, .000), tornozelo=(.070, .060, .007), polegar2=(.288, .542, .050),
        dedos={'Index': ((.320, .553, .038), (.342, .503, .044)), 'Middle': ((.321, .553, .0256), (.3456, .498, .029)), 'Ring': ((.320, .553, .012), (.339, .500, .013)), 'Pinky': ((.316, .553, -.001), (.328, .508, -.0024)), 'Thumb': ((.278, .564, .036), (.296, .519, .053))},
        pad=None, ante=None, saia=lambda x, y, z: (y > .527) & (y < .655) & (x < .14), saia_metal=False, coxa=.525, gola=.0, cabelo=lambda r, g, b: (abs(r - g) < 32) & (r > 95) & (r < 205) & (b > g - 8)),
    'giste_v1': dict(cod='SNA', letra='f', dono='GST', nomes=('Giste', 'Giste'), base='SNA/SNA_00', corpo='SNA/SNA_00d', escala=1.76, queixo=.815, quadril=(.050, .525, -.012),
        ombro=(.765, -.036), cotovelo=(.168, .657, -.046), pulso=(.250, .550, -.026), joelho=(.076, .325, -.005), tornozelo=(.114, .075, -.012), polegar2=(.2475, .503, .013),
        dedos={'Index': ((.290, .506, .003), (.299, .465, .0045)), 'Middle': ((.297, .506, -.014), (.310, .4535, -.0155)), 'Ring': ((.297, .506, -.031), (.309, .456, -.034)), 'Pinky': ((.294, .506, -.045), (.303, .468, -.049)), 'Thumb': ((.250, .525, .010), (.244, .481, .0235))},
        pad=lambda x, y, z: (x > .053) & (y > np.maximum(.733, .803 - (x - .053) * 2.2)), ante=lambda x, y, z: x > .15, saia=lambda x, y, z: (y < .605) & (y > .449) & (x < .125), saia_metal=True, coxa=.47, gola=.835, cabelo=lambda r, g, b: r < 0),
    'shoko_v1': dict(rosto=True, cod='SEY', letra='w', dono='SHO', nomes=('Shoko', 'Shoko'), base='SEY/SEY_00', corpo='SEY/SEY_00j', escala=1.70, queixo=.835, quadril=(.048, .530, .007),
        ombro=(.778, .006), cotovelo=(.190, .672, .025), pulso=(.272, .592, .055), joelho=(.056, .325, .008), tornozelo=(.073, .075, -.006), polegar2=(.288, .550, .094),
        dedos={'Index': ((.322, .552, .0865), (.344, .521, .0865)), 'Middle': ((.322, .552, .0735), (.352, .5185, .0735)), 'Ring': ((.322, .552, .060), (.349, .520, .060)), 'Pinky': ((.319, .552, .0465), (.338, .528, .0465)), 'Thumb': ((.280, .568, .090), (.293, .526, .096))},
        pad=lambda x, y, z: (x > .06) & (y > .752), ante=lambda x, y, z: x > .17, saia=lambda x, y, z: (y < .625) & (y > .435) & (x < .14), saia_metal=False, saia_pele=False, coxa=.44, gola=.84, cabelo=lambda r, g, b: (r > 1.7 * g) & (r > 1.5 * b) & (r > 60)),
    'cassius_pegasus': dict(cod='ARD', letra='y', dono='CSO', ema='x', nomes=('Pégaso', 'Pegaso'), base='ARD/ARD_00x', corpo='ARD/ARD_00x', escala=2.52, queixo=.822, quadril=(.060, .530, -.015),
        ombro=(.765, -.028), cotovelo=(.195, .630, -.020), pulso=(.272, .545, .040), joelho=(.092, .290, -.012), tornozelo=(.130, .070, -.020), polegar2=(.262, .498, .105),
        dedos={'Index': ((.304, .503, .0935), (.304, .456, .106)), 'Middle': ((.309, .497, .078), (.313, .443, .097)), 'Ring': ((.314, .492, .062), (.3145, .443, .081)), 'Pinky': ((.3165, .490, .0465), (.311, .447, .061)), 'Thumb': ((.263, .520, .098), (.2605, .477, .112))},
        pad=lambda x, y, z: (x > .070 + (.80 - y).clip(0) * .6) & (y > .755), ante=lambda x, y, z: x > .17, saia=lambda x, y, z: y < 0, saia_metal=False, coxa=.45, gola=.80, cabelo=lambda r, g, b: (r > 120) & (abs(r - b) < 30))}

def le(nome):
    """-> V (altura 1), T, uv por canto, cor, metallic; o reduzido, se houver"""
    d = os.path.join(ARTE, nome); red = os.path.exists(d + '/reduzido_v2.npz')
    if red: z = np.load(d + '/reduzido_v2.npz'); V, T, uv = z['V'].astype(float), z['T'].astype(int), z['uv'].astype(float)
    else: V, T, uv, _ = fbx(d + '/modelo.fbx')
    i = lambda n, m: np.asarray(Image.open(d + '/' + n).convert(m)); V = V / np.ptp(V[:, 1]); V[:, 1] -= V[:, 1].min(); return V, T, uv, i('reduzido_v2.png' if red else 'basecolor.png', 'RGB'), i('reduzido_v2_metal.png' if red else 'metallic.png', 'L')

def amostras(im, uv):
    a, l = im.shape[:2]; b = np.array([(i / 6, j / 6, 1 - (i + j) / 6) for i in range(1, 6) for j in range(1, 6 - i)]); p = np.einsum('sk,tkc->tsc', b, uv); return im[(p[..., 1] * a).astype(int).clip(0, a - 1), (p[..., 0] * l).astype(int).clip(0, l - 1)].astype(float)

def vizinhos(T):
    ar = {}
    for i, t in enumerate(T):
        for j in range(3): ar.setdefault(frozenset((t[j], t[(j + 1) % 3])), []).append(i)
    return [[j for a in range(3) for j in ar[frozenset((t[a], t[(a + 1) % 3]))] if j != i] for i, t in enumerate(T)]

def classes(C, V, T, uv, tex, met):
    """classe de cada triangulo: 0 metal, 1 pele, 2 cabelo, 3 em diante cores da roupa. O rosto inteiro e' pele: olhos e boca nao viram outra peca"""
    c = amostras(tex, uv); m = np.median(c, 1); r, g, b = m.T; metal = (amostras(met, uv) > 110).mean(1) > .5; ce = V[T].mean(1); x, y, z = abs(ce[:, 0]), ce[:, 1], ce[:, 2]; q = C['queixo']; viz = vizinhos(T)
    cab = C['cabelo'](r, g, b) & (y > q - .15) & ~metal & (x < .13); pele = (r > 135) & (r > g + 18) & (g > b + 4) & (b > .5 * r) & ~cab & ~metal; k = np.where(metal, 0, np.where(cab, 2, np.where(pele, 1, 3)))
    rosto = (y > q) & (y < q + .085) & (x < .045) & (z > .02) & ~metal
    for _ in range(4):                                     # triangulo solto no meio de outra classe
        n = k.copy()
        for i, v in enumerate(viz):
            w = [k[j] for j in v]
            if rosto[i] and w.count(1) >= 1 and k[i] == 3: n[i] = 1
            elif len(w) == 3 and w.count(k[i]) == 0 and w.count(w[0]) >= 2: n[i] = w[0]
            elif rosto[i] and k[i] == 2 and w.count(1) >= 2: n[i] = 1
        k = n
    s = np.nonzero(k == 3)[0]
    if len(s):                                             # cores da roupa: ate' 4 grupos
        p = m[s]; ce_ = [p[abs(p - np.median(p, 0)).sum(1).argmin()]]
        while len(ce_) < 4 and (d := np.min([((p - a) ** 2).sum(1) for a in ce_], 0)).max() > 55 ** 2: ce_.append(p[np.argsort(d)[int(len(d) * .97)]] if len(d) > 60 else p[d.argmax()])
        ce_ = np.array(ce_)
        for _ in range(12): z_ = ((p[:, None] - ce_[None]) ** 2).sum(2).argmin(1); ce_ = np.array([p[z_ == i].mean(0) if (z_ == i).any() else ce_[i] for i in range(len(ce_))])
        k[s] = 3 + z_
    u = {v: i for i, v in enumerate(sorted({0, 1, 2} | set(k)))}; return np.array([u[v] for v in k]), c, metal

def mapas2(C, o):
    """mapas do v1 com o tronco numa escala so', do quadril ao pescoco, e o ombro na articulacao do jogo; a mao fica do tamanho do arquivo"""
    J = dict(zip(esqueleto(o), repouso(o)[:, 3, :3])); e = C['escala']; ca = C['queixo'] + .035 / e * J['Head'][1] / .535; pe = ca - (J['Head'][1] - J['Neck'][1]) / e; qy = C['quadril'][1]
    D = {**C, 'ombro': (J['LArm1'][0] / e, *C['ombro']), 'cabeca': ca, 'pescoco': pe, 'cintura': qy, 'fundo': C['ombro'][1] * e * .7, 'ponta_pe': (.08, .012, .07)}
    na, S = X.mapas(D, o); S = list(S); k = J['Neck'][1] / (pe - qy); t = Mapa((0, qy, 0), (0, 0, D['fundo']), e=e); t.L = np.diag([e, k, e]); t.N = np.diag([1 / e, 1 / k, 1 / e]); velho = S[na.index('Waist')]
    return D, na, E3.mao_original(D, o, na, [t if s is velho else s for s in S]), k / e

alto = lambda o: dict(zip(esqueleto(o), repouso(o)[:, 3, 1]))['Head']          # altura do osso da cabeca: o corpo de onde vem os pesos pode ter outro tamanho

PECAS = {'SEY': ('SHARE_body1', 'SHARE_leg', 'polymsh'), 'HYG': ('SHARE_body', 'SHARE_leg', 'SHARE_finger'), 'IKI': ('SHARE_body', 'SHARE_leg', 'SHARE_finger'), 'SNA': ('PARTS_body', 'SHARE_legs', 'SHARE_arm'), 'ARD': ('body22', 'polymsh93', 'SHARE_finger')}
FORA = re.compile('face|hair|tooth|tongue|hide|scaf|wing|tail|horn|helm|met$|hat$|chain|glass|neck|cape|mant|skirt|waist|west|buckle|sphere', re.I)
def pecas(C, x, arq, acha=None):
    """grupos do modelo do jogo que servem de fonte de pesos. Sem 'acha': tudo o que e' corpo (ou placa presa a ele)"""
    g = list(partes_da_base(x.le('resource/chara/%s.emo' % arq))); return [n for n in g if (re.search(acha, n, re.I) if acha else not FORA.search(n))]

def pesos2(C, V, T, k, o, na, S, x):
    """copia os pesos do corpo do jogo por regiao; placas rigidas onde o jogo tambem usa placas. x: pacote de onde vem o corpo"""
    ix = {n: i for i, n in enumerate(na)}; e_ = C['escala']; ax, y, z = abs(V[:, 0]), V[:, 1], -V[:, 2]; W = np.zeros((len(V), len(na))); so = np.eye(len(na)); q = C['queixo']; pe = C['pescoco']
    def voto(sel): n = np.zeros(len(V)); t = np.zeros(len(V)); np.add.at(n, T.ravel(), np.repeat(sel, 3)); np.add.at(t, T.ravel(), 1); return n / np.maximum(t, 1) >= .5
    metal, cab, pele = voto(k == 0), voto(k == 2), voto(k == 1);
    def fonte(arq, gs, sem=()):
        b = x.le('resource/chara/%s.emo' % arq); nb = esqueleto(b); assert nb == na, arq; Sb = S if (repouso(b) == repouso(o)).all() else mapas2({**C, 'ombro': C['ombro'][1:], 'escala': e_ * alto(b) / alto(o)}, b)[2]; p = partes_da_base(b); P = np.concatenate([p[g][0] for g in gs]); w = np.concatenate([p[g][1] for g in gs])
        ruim = [i for i, n in enumerate(na) if any(s in n for s in sem)]; ok = w[:, ruim].sum(1) < .02; P, w = P[ok], w[ok].copy(); w[:, ruim] = 0; w /= w.sum(1)[:, None]; return sum(w[:, [i]] * Sb[i].volta(P) for i in np.unique(np.nonzero(w)[1])), w
    def copia(quem, f, n=6):
        P, w = f
        for r in np.array_split(np.nonzero(quem)[0], quem.sum() // 500 + 1):
            if len(r): d = np.linalg.norm(V[r][:, None] - P[None], axis=2); j = np.argsort(d, 1)[:, :n]; g = 1 / (np.take_along_axis(d, j, 1) + 3e-3) ** 2; W[r] = (w[j] * g[..., None]).sum(1) / g.sum(1)[:, None]
    tronco_perna_resto = list(PECAS.get(C['cod']) or pecas(C, x, C['corpo'])); mais = ['SHARE_body', 'SHARE_leg2', 'PARTS_shoes', 'CLOTH_globe', 'modelOPT'] * (C['cod'] == 'SNA') + ['body23', 'polymsh91', 'body24', 'body21', 'CLOTH_globe'] * (C['cod'] == 'ARD'); sem = ('Hanging', 'SCD', 'Face', 'Weapon', 'VFX')
    Pc, Wc = fonte(C['corpo'], tronco_perna_resto + mais, sem); e_braco = [i for i, n in enumerate(na) if n[0] in 'LR' and any(s in n for s in ('Arm', 'hand', 'ARoll', 'Elbow', 'Index', 'Middle', 'Ring', 'Pinky', 'Thumb', 'LH', 'RH'))]; e_perna = [i for i, n in enumerate(na) if n[0] in 'LR' and any(s in n for s in ('Leg', 'Foot', 'Toe', 'Knee', 'Hip'))]
    b_, p_ = Wc[:, e_braco].sum(1), Wc[:, e_perna].sum(1)
    # braco: do lado de fora da axila; a mao fica ao lado da coxa, entao a altura nao basta
    om, co, pu = (np.array(C[n]) for n in ('ombro', 'cotovelo', 'pulso')); reta = lambda h: np.interp(h, [pu[1], co[1], om[1]], [pu[0], co[0], om[0]]); braco = ax > reta(y) - .045; braco &= (y > C['dedos']['Middle'][1][1] - .02) & (ax > .085); asa = C.get('asas', np.zeros(len(V), bool)); braco &= ~asa; solta = np.zeros(len(V), bool)
    if C['cod'] == 'IKI': solta = ~voto(k == 1) & (y > .69) & (y < pe + .04) & ~cab; braco &= ~solta          # tunica solta: fica com o tronco, nao com o braco ao lado
    fora = braco & (y < om[1] - .06); copia(fora, (Pc[b_ > .5], Wc[b_ > .5])); copia(~fora & (y > C['quadril'][1] + .05), (Pc[p_ < .3], Wc[p_ < .3])); copia(~fora & (y <= C['quadril'][1] + .05), (Pc[b_ < .1], Wc[b_ < .1]))
    copia(solta & (y <= .775), (Pc[(b_ < .1) & (p_ < .3)], Wc[(b_ < .1) & (p_ < .3)])); copia(solta & (y > .775), (Pc[(b_ < .75) & (p_ < .3)], Wc[(b_ < .75) & (p_ < .3)]))
    if C['ante']:                                          # placa do antebraco inteira com ele, mesmo a ponta que passa do cotovelo
        a = metal & fora & C['ante'](ax, y, z); ga = ['body22', 'CLOTH_globe'] if C['cod'] == 'ARD' else ['CLOTH_arm'] if C['cod'] in PECAS else pecas(C, x, C['base'], '^CLOTH_(arm|hand)')
        if ga:
            f = fonte(C['base'], ga, ('Hanging', 'Shoulder', 'Arm1', 'ArmDir', 'Clavicle', 'Elbow'))
            if len(f[0]): copia(a, f)
    saia = C['saia'](ax, y, z) & ~fora & (metal | (not C['saia_metal']))
    if not C.get('saia_pele', True): saia &= ~pele      # a coxa por baixo da saia segue a perna
    if C['cod'] == 'HYG': saia &= ~voto(k == C['_amarelo'])      # a calca amarela entre as placas e' corpo
    if C['cod'] in ('SNA', 'ARD'):                         # os golpes da Shina nao mexem ossos de saia: a barra das placas do lado acompanha um pouco a coxa
        for l, s in (('L', 1), ('R', -1)): m = saia & (V[:, 0] * s >= 0); f = .55 * degrau(ax[m], .035, .075) * (1 - degrau(y[m], .49, .59)); W[m] = f[:, None] * so[ix[l + 'Leg1']] + (1 - f)[:, None] * so[ix['Waist']]
    elif saia.any():
        g = {'SEY': ['CLOTH_skirt'], 'HYG': ['CLOTH_skirt'], 'IKI': ['CLOTH_legs']}.get(C['cod']) or pecas(C, x, C['base'], 'skirt|waist|west')
        if g: copia(saia, fonte(C['base'], g, ()), 4)          # sem saia no modelo dele: a barra segue a coxa
    ombreira = np.zeros(len(V), bool)
    if C['pad']:
        ombreira = (~pele if C['cod'] == 'ARD' else metal) & C['pad'](ax, y, z) & (y < q + .03)
        for l, s in (('L', 1), ('R', -1)): W[ombreira & (V[:, 0] * s > 0)] = so[ix[l + 'Clavicle']]
    for l, s in (('L', 1), ('R', -1)): W[(ax > .1) & (y > (.085 if C['cod'] in ('SNA', 'ARD') else .045)) & (y < .2) & (V[:, 0] * s > 0)] = so[ix[l + 'Leg2']]          # asas do tornozelo; a canela ali tambem e' Leg2
    # cabeca: cabelo e elmo rigidos, pele pelo pescoco; mechas compridas passam para o peito abaixo da clavicula
    perto = (ax < .13) & ~ombreira; gola = metal & (y < C['gola']) & ~((ax < .042) & (V[:, 2] < -.02) & (y > q)); t = perto & ~gola & ~cab & (y > pe) & (ax < .1) & (metal | pele | (y > q + .02)); r = y - .6 * V[:, 2] - (q - .818); c = degrau(r, .812, .842); c = np.where(metal, 1, c); n_ = degrau(y, pe + .012, pe + .042)
    if C['cod'] == 'IKI': t |= perto & ~cab & (y > pe + .01) & (ax < .05)
    W[t] *= (1 - n_[t])[:, None]; W[t, ix['Neck']] += (n_ * (1 - c))[t]; W[t, ix['Head']] += (n_ * c)[t]
    m = 1 - degrau(y, pe - .015, q + .015); m = np.where(cab & perto, m, 0) * .9; alvo = so[ix['Chest']]; W[cab & perto] = m[cab & perto][:, None] * alvo + (1 - m[cab & perto])[:, None] * so[ix['Head']]
    X.maos({**C}, V, W, ix, S, na, fora & (ax > co[0]))
    W[asa] = so[ix['Chest']]                             # asas rigidas com o peito
    viz = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); mao = fora & (y < pu[1] + .01); liso = ~(asa | cab | ombreira | mao | (y > pe + .005))
    if C['ante']: liso &= ~a
    for _ in range(4):
        s_, g = np.zeros_like(W), np.zeros(len(V))
        for a_, b in ((0, 1), (1, 0)): np.add.at(s_, viz[:, a_], W[viz[:, b]]); np.add.at(g, viz[:, a_], 1)
        W[liso] = (W[liso] + s_[liso] / np.maximum(g[liso], 1)[:, None]) / 2
    j = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, j, 0, 1); W[W < .02] = 0; assert (W.sum(1) > .5).all(), ("ponto sem osso", V[W.sum(1) <= .5][:5], W.sum(1).min()); return W / W.sum(1)[:, None], np.select([asa | ombreira, cab, saia, metal], [1, 2, 3, 4], 0)

def estica(em, na, R0, o, P, W, A):
    """quanto cada aresta estica no pior quadro das animacoes, em fracao da altura do corpo"""
    L0 = np.linalg.norm(P[A[:, 0]] - P[A[:, 1]], axis=1); pior = np.zeros(len(A)); Ph = np.c_[P, np.ones(len(P))]; us = np.unique(np.nonzero(W)[1]); inv = {i: np.linalg.inv(R0[i]) for i in range(len(na))}
    for an in [k for k, _, _ in B.ema_anims(em) if any(s in k for s in ('_ATK_', '_BAS_', '_GRD'))]:
        for q in (4, 12, 24):
            try: m = B.matrizes(em, an, float(q))
            except (KeyError, IndexError): continue        # animacao sem esse quadro
            V = np.zeros_like(P)
            for i in us:
                j = i
                while na[j] not in m: j = X.no(o, j)[0]
                V += W[:, [i]] * (Ph @ (inv[j] @ m[na[j]])[:, :3])
            pior = np.maximum(pior, np.linalg.norm(V[A[:, 0]] - V[A[:, 1]], axis=1) - L0)
    return pior / np.ptp(P[:, 1])

def acerta(em, na, o, P, W, T, parte, solda=False):
    """a malha vem colada: ponto solto passa a seguir os vizinhos, e o triangulo que liga cabelo, ombreira ou saia ao resto e estica nos golpes sai. -> W, triangulos que ficam"""
    R0 = repouso(o); A = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); a, b = np.sort(parte[A], 1).T; W = W.copy()      # 1 ombreira, 2 cabelo, 3 saia, 4 outro metal, 0 pele e roupa
    igual = (a == b) | ((a == 0) & (b == 4)); limite = np.where(igual | (solda & ((a == 1) | (b == 1))), .09, np.where((a == 1) & (b == 4), .06, np.where((a == 2) | (b == 2), .04, .025)))      # ombreira presa no peitoral fica: cortar abre buraco
    for _ in range(6):
        e = estica(em, na, R0, o, P, W, A); r = (e > .03) & igual; m = np.unique(A[r]); m = m[parte[m] != 1]
        if not len(m): break
        s, g = np.zeros_like(W), np.zeros(len(W))
        for a, b in ((0, 1), (1, 0)): k = igual; np.add.at(s, A[k, a], W[A[k, b]]); np.add.at(g, A[k, a], 1)
        m = m[g[m] > 0]; W[m] = (W[m] + 2 * s[m] / g[m][:, None]) / 3; j = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, j, 0, 1); W[W < .02] = 0; W /= W.sum(1)[:, None]
    e = estica(em, na, R0, o, P, W, A); ch = {tuple(a): x for a, x, k in zip(A.tolist(), e, limite) if x > k}
    return W, np.array([not any(tuple(sorted((t[i], t[(i + 1) % 3]))) in ch for i in range(3)) for t in T.tolist()])

def pontos(V, T, uv, n):
    """ponto do corpo de cada pixel da cabeca na textura n x n (altura 1, frente = -z); fora dela, 9"""
    pos = np.full((n, n, 3), 9.)
    for tr, t in zip(T[(V[T][:, :, 1] > .8).all(1)], uv[(V[T][:, :, 1] > .8).all(1)] % 1 * n):
        a, b = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int); X, Y = np.meshgrid(np.arange(a[0], min(b[0] + 1, n)), np.arange(a[1], min(b[1] + 1, n)))
        M = np.c_[t, np.ones(3)]
        if abs(np.linalg.det(M)) < 1e-6: continue
        w = np.stack([X + .5, Y + .5, np.ones(X.shape)], -1) @ np.linalg.inv(M); ok = (w > -.15).all(-1); pos[Y[ok], X[ok]] = w[ok] @ V[tr]
    return pos

def nariz(tex, V, T, uv, q):
    """sombra pequena embaixo do nariz: a luz lisa do rosto apaga o nariz de frente"""
    r = V[(V[:, 1] > q + .008) & (V[:, 1] < q + .055) & (abs(V[:, 0]) < .01)]; p = r[r[:, 2].argmin()]; pos = pontos(V, T, uv, tex.shape[0]); x, y = pos[..., 0] - p[0], pos[..., 1] - p[1]
    d = np.sqrt((x / (.0044 + .5 * np.clip(y, -.005, 0))) ** 2 + ((y + .0012) / .0026) ** 2); w = np.clip((1.25 - d) / .6, 0, 1) * (pos[..., 2] < p[2] + .02); return (tex * (1 - w[..., None] * np.array([.17, .25, .30]))).round().astype('u1')

def troca_ref(s, mais):
    """soma 'mais' ao numero de cada textura citada na peca"""
    for i in range(h(s, 4)):
        q = u(s, u(s, 12) + 4 * i)
        for j in range(h(s, q)): s[q + 5 + 12 * j] += mais

def sem_lascas(P, T, alto):
    """depois de tirar o cabelo: fora as pecas soltas pequenas e, acima de 'alto', as pontas presas por um lado so' -> mascara dos triangulos que ficam"""
    _, ix = np.unique(P.round(4), axis=0, return_inverse=True); Q = ix.reshape(-1)[T]; I = ilhas(int(ix.max()) + 1, Q)[Q[:, 0]]; fica = np.bincount(I)[I] >= 40; topo = P[T][:, :, 1].mean(1) > alto
    while True:
        q = np.nonzero(fica)[0]; A = np.sort(np.stack([Q[q][:, [0, 1]], Q[q][:, [1, 2]], Q[q][:, [2, 0]]], 1), 2); _, inv, n = np.unique(A.reshape(-1, 2), axis=0, return_inverse=True, return_counts=True)
        sai = q[((n[inv.reshape(-1)] == 1).reshape(-1, 3).sum(1) >= 2) & topo[q]]
        if not len(sai): return fica
        fica[sai] = False

def sem_tinta(tex, uv, k, alto, cor):
    """a tinta amarela do cabelo que sobrou no metal vermelho dos ombros vira a cor do metal, com a mesma luz"""
    import cores_anime_v2
    m = np.isin(cores_anime_v2.mapa_classes(uv, np.where(alto & np.isin(k, (0, 5)), 1, 0), tex.shape[:2]), 1); t = tex.astype(float); q = m & (t[..., 0] > 110) & (t[..., 1] > .42 * t[..., 0]); t[q] = np.array(cor) * (t[q].max(1, keepdims=True) / 250)
    return t.clip(0, 255).round().astype('u1')

def converte(nome, ex, x=None, o=None):
    C = dict(MODELOS[nome]); x = x or M.Cpk(os.path.join(TF.SAIDA, 'todos', 'patch_data.cpk')); r = M.Cpk(os.path.join(M.JOGO, 'resource.cpk'))
    class Dois:                                            # o pacote em uso e, por baixo, o disco
        le = staticmethod(lambda n: x.le(n) if n in x.f else r.le(n))
    o = Dois.le('resource/chara/%s.emo' % C['base']); mat = Dois.le('resource/chara/%s.emm' % C['emm']) if 'emm' in C else open(MOLDE + '.emm', 'rb').read(); eb = open(MOLDE + '.emb', 'rb').read(); tm = [d for _, d in emb(eb)]
    V, T, uv, tex, met = le(nome); k, am, metal = classes(C, V, T, uv, tex, met); K = k.max() + 1; med = [np.median(np.median(am[k == i], 1), 0) if (k == i).any() else np.array([128.] * 3) for i in range(K)]
    C['_amarelo'] = min(range(3, K), key=lambda i: med[i][2] - med[i][0]) if K > 3 else -1
    V = V * [1, 1, -1]; T, uv, am = T[:, ::-1], uv[:, ::-1], am; C, na, S, kt = mapas2(C, o); W, parte = pesos2(C, V, T, k, o, na, S, Dois); em = Dois.le('resource/chara/%s/%s%s.ema' % (C['cod'], C['cod'], C.get('ema', 'p' if C['dono'] == 'SFD' else '')))
    W, fica = acerta(em, na, o, sum(W[:, [i]] * S[i].vai(V) for i in np.unique(np.nonzero(W)[1])), W, T, parte, C['cod'] == 'ARD'); fora_ = (~fica).sum(); T, uv, am, k = T[fica], uv[fica], am[fica], k[fica]
    import cores_anime_v1, cores_anime_v2                  # depois de classes(), que le as cores do arquivo
    tex = cores_anime_v1.cores(tex, uv, k, V, T) if nome == 'tenma_v1' else cores_anime_v2.cores(nome, tex, uv, k); am = amostras(tex, uv); med = [np.median(np.median(am[k == i], 1), 0) if (k == i).any() else med[i] for i in range(K)]
    usa = np.unique(np.nonzero(W)[1]); P = sum(W[:, [i]] * S[i].vai(V) for i in usa); f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); f0 = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); ce = V[T].mean(1); assert (f0 * ce).sum() > 0, 'triangulos ao contrario'
    if C.get('rosto_de'):                                    # a cabeca do arquivo sai; entra a de outro traje do jogo, com as expressoes
        import costura_v1                                    # [furos] a ombreira sobe acima do corte e fica inteira; as bordas que o corte e o cabelo deixam sao costuradas com a cor do metal
        y, x_ = P[T][:, :, 1].mean(1), abs(P[T][:, :, 0]).mean(1); fica = ~((k == 2) | ((y > C['corte']) & (x_ < .13) & (k != 0)) | ((y > C['corte'] + .07) & ((x_ < .15) | ~np.isin(k, (0, 5)))))
        q = np.nonzero(fica)[0]; fica[q[~sem_lascas(P, T[q], C['corte'] - .12)]] = False; nv, _ = costura_v1.fecha(P, T, fica, lambda c: c[1] > C['corte'] - .13 and abs(c[0]) < .3); T, uv, am, k = (a[fica] for a in (T, uv, am, k))
        tex = sem_tinta(tex, uv, k, P[T][:, :, 1].mean(1) > C['corte'] - .2, med[0]); am = amostras(tex, uv); q = np.nonzero(k == 0)[0]; q = q[abs(am[q] - med[0]).max((1, 2)).argmin()]; m = len(nv)      # q = o triangulo mais liso do metal
        T, uv, am, k = np.r_[T, nv], np.r_[uv, np.repeat(np.repeat(uv[q].mean(0)[None, None], 3, 1), m, 0)], np.r_[am, np.repeat(am[[q]], m, 0)], np.r_[k, np.zeros(m, k.dtype)]
        f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); f0 = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); ce = V[T].mean(1)
    if C.get('rosto'): tex = nariz(tex, V, T, uv, C['queixo'])
    # normal suave por ponto, com quina onde as faces passam de 50 graus
    fn = f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-12); Np = np.zeros_like(P)
    for j in range(3): np.add.at(Np, T[:, j], f)
    Np /= np.linalg.norm(Np, axis=1, keepdims=True) + 1e-12; Np[np.linalg.norm(Np, axis=1) < .5] = (0, 1, 0); inc = [[] for _ in V]
    for i, t in enumerate(T):
        for v in t: inc[v].append(i)
    Nc = np.empty((len(T), 3, 3))
    for i, t in enumerate(T):
        for j, v in enumerate(t): q = [a for a in inc[v] if fn[a] @ fn[i] > .64] or [i]; n = f[q].sum(0); Nc[i, j] = n / (np.linalg.norm(n) + 1e-12) if np.linalg.norm(n) > 1e-12 else Np[v]
    if C.get('rosto'):                                     # a sombra do jogo e' em degrau: com triangulo grande vira risco reto na bochecha e no nariz
        q = C['queixo']; cr = np.array([0, q + .055, 0]); Ro = np.linalg.inv(S[na.index('Head')].vai(np.r_[np.zeros((1, 3)), np.eye(3)])[1:] - S[na.index('Head')].vai(np.zeros((1, 3))))
        for i in np.nonzero(k != 0)[0]:
            for j, v in enumerate(T[i]):
                p = V[v]; no_rosto = np.clip((p[1] - q + .012) / .02, 0, 1) * np.clip((-p[2] - .005) / .02, 0, 1) * (W[v, na.index('Head')] > .5) * (k[i] == 1)
                if no_rosto > 0: n = Ro @ ((p - cr) / np.array([.075, .125, .070]) ** 2); n = n / np.linalg.norm(n) * no_rosto + Nc[i, j] * (1 - no_rosto); Nc[i, j] = n / np.linalg.norm(n)
    L, rel = [], ['%d triangulos (%d ligacoes cortadas); tronco %.2f da escala' % (len(T), fora_, kt)] + ['classe %d: %d triangulos, cor %s' % (i, (k == i).sum(), med[i].round().astype(int).tolist()) for i in range(K)]
    nt = K - 1; i_som, i_rel, i_ref = nt + 1, nt + 2, nt + 3; refs = [('cloth_white', [(0, 0, 0x22), (i_rel, 0, 0x22), (i_ref, 0, 0x22)])] + [('body_skins', [(0, 0, 0x22), (i, 0x22, 0x22)]) for i in range(1, K)]
    for i in range(K):
        q = np.nonzero(k == i)[0]
        for _, tr in (pedacos(T[q], W) if len(q) else []):
            tr = q[tr]; ch = {}; ti = [[ch.setdefault((int(T[a, j]), *uv[a, j].round(5), *Nc[a, j].round(1)), (len(ch), a, j))[0] for j in range(3)] for a in tr]; c = sorted(ch.values()); i_, j_ = np.array([v[1] for v in c]), np.array([v[2] for v in c]); v = T[i_, j_]
            L.append(submalha(P[v], Nc[i_, j_], uv[i_, j_], W[v], np.array(ti), *refs[i]))
    for _, tr in pedacos(T, W): v, ti = np.unique(T[tr], return_inverse=True); L.append(submalha(P[v], Np[v], np.zeros((len(v), 2)), W[v], ti.reshape(-1, 3)[:, ::-1], 'edge', [(i_som, 0, 0x22)]))
    G = grupos(o); alvo = next(g for g in ('SHARE_body1', 'SHARE_body', 'body22', 'polymsh', 'CLOTH_body') if g in [a for a, _, _ in G]); nm_ = {n for n, _, _ in materiais(mat)}; cont = {g: {a: [submodelo(o, m, range(len(na)), lambda s: s if s in nm_ else 'cloth_white', True) for m in ms] for a, (_, ms) in v.items()} for g, _, v in G}; assert desloca(o, next(v for g, _, v in G if g == alvo)) is None; cont[alvo][0] = L; Dc = []; tom = {}
    if C.get('rosto_de'):
        oc = Dois.le('resource/chara/%s.emo' % C['rosto_de']); Dc = [d for _, d in emb(Dois.le('resource/chara/%s.emb' % C['rosto_de']))]; assert esqueleto(oc) == na and (repouso(oc) == repouso(o)).all(); tom = {1: Dc[11]}      # a pele do corpo usa a mesma tabela de luz do rosto
        for g, _, v in grupos(oc):
            if g in ('face', 'SHARE_Utooth', 'SHARE_Dtooth', 'SHARE_Tongue', 'PARTS_hair', 'PARTS_neck'): cont[g] = {a: [submodelo(oc, m, range(len(na)), str) for m in ms] for a, (_, ms) in v.items()}; [troca_ref(b, K + 3) for z in cont[g].values() for b, _ in z]
    somb = lambda i: .72 if i == 1 else .62; O = bytearray(grava_emo(o, cont, len(materiais(mat)))); D = [grava_tex(ex, sangra(tex, uv))] + [tom.get(i) or grava_tex(ex, rampa(tm[9], med[i], somb(i)), True) for i in range(1, K)] + [tm[3], grava_tex(ex, Image.new('RGB', (32, 32), (128, 128, 255)), True), tm[5]] + Dc; assert len(D) == K + 3 + len(Dc)
    for p in TF.usos(O): O[p] = O[p] if O[p] < len(D) else 0
    O = bytes(O); E = TF.monta_emb(eb, D); presentes = {tuple(a[0] for a in refs[i][1]) for i in range(K) if (k == i).any()} | {(i_som,)}
    confere(o, O, mat, E, L, P, W, T, na, alvo, presentes); rel.append('%d pecas, %d vertices com o contorno; textura %.1f MB' % (len(L), sum(len(v) // 64 for _, v in L), len(E) / 1e6))
    return C, O, mat, E, dict(P=P, W=W, T=T, uv=uv, tex=tex, cl=k, V=V), rel

if __name__ == '__main__':
    nome, saida = sys.argv[1:3]; assert not os.path.exists(saida), saida + ' ja existe'
    with ProcessPoolExecutor(min(12, os.cpu_count() - 2)) as ex: C, O, mat, E, G, rel = converte(nome, ex)
    print(nome, '\n  '.join(rel)); os.makedirs(saida); b = os.path.join(saida, '%s_00%s' % (C['cod'], C['letra']))
    for e, d in (('.emo', O), ('.emm', mat), ('.emb', E)): open(b + e, 'wb').write(d)
    np.savez(os.path.join(saida, 'malha.npz'), **G)
