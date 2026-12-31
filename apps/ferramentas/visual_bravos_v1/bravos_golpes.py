# -*- coding: utf-8 -*-
"""Personagens do Bravos que nao existem no Batalha, a partir do segundo (o Poseidon continua em poseidon_golpes.py).
  python bravos_golpes.py HDS [pasta nova]      converte, confere e, com a pasta, grava para olhar
Cada personagem e' uma entrada em CFG. Golpes normais: dano e botoes da base, tempo do Bravos (igual ao Poseidon).
Especiais: animacao, colisores presos ao corpo (evento tipo 0), projeteis (.vst) e efeitos do Bravos; so' os numeros de dano sao da base.
Arma: ossos de brilho sem uso da base viram a arma e a ponta dela, no .emo e em todos os .ema."""
from contextlib import contextmanager
import poseidon_golpes as pg
from poseidon_golpes import *

# osso: (osso do Bravos, osso da base que vira ele, pai na base). Ordem: pai antes do filho.
# vst: linhas da .vst que acertam; as outras do mesmo numero so' aparecem, para o dano nao passar do da base.
# especiais: {golpe da base: (golpe do Bravos, quadro do disparo na base, no Bravos, dano dos colisores do corpo, dano do projetil)}
CFG = {
    'HDS': dict(base='IOR', letra='p', esq=1.0, vfx='HDS',
        ossos=[('RWeapon', 'VFXBright_04', 'RhandRot'), ('Weapon_Top', 'VFXBright_00', 'VFXBright_04'), ('Weapon_Bottom', 'VFXBright_02', 'VFXBright_04')],
        # numero de osso da arma na .vst/.vpm do Bravos (51 ponta, 52 meio, 53 base) -> (numero no Batalha, quanto somar no z). Os acertos do corpo tem outra tabela: osso_corpo()
        som={0: 4, 1: 5, 2: 3, 3: 3}, som_ev={4: 0, 5: 1, 12: 2}, voz_ev={38: 46, 40: 44, 41: 49},      # 12 do Bravos e' mono e nao cabe: vai o 3, corte da espada; o 3 da base toca na corrida
        num={51: (24, 0), 52: (24, -.4), 53: (26, 0)},
        especiais={'SPA_PLASMA': ('SPA_INFERNO', 53, 69, 50, 50), 'SPA_PLASMA_S': ('SPA_INFERNO_S', 52, 69, 50, 50),    # 60 = armadilha de varios toques do Aiolia: golpe de corpo com esse tipo nao fere (teste do dono, 28/12)
                   'SPA_BOLT': ('SPA_GRIMM', 40, 39, 50, 50), 'SPA_BOLT_S': ('SPA_GRIMM_S_A', 33, 9, 50, 50)},
        troca={'ATK_DL00_B': 'ATK_L00_B', 'ATK_DH00_B': 'ATK_H00_B', 'ATK_L02_S': 'ATK_L02_S_A', 'ATK_H00_S': 'ATK_H00_S_A'},
        acertam={'HDS_Inf_Swd'}, anda={'SPA_BOLT_S': (9, 28, -8.0)}),       # investida no ar: o Bravos move por codigo; aqui vai na animacao
    'ATG': dict(base='SHK', letra='p', esq=1 / 1.191, vfx='ATN',            # esqueleto do Shaka encolhido para o tamanho da Atena
        ossos=[('RWeapon', 'VFXBright_04', 'RhandRot'), ('Weapon_Top', 'VFXBright_03', 'VFXBright_04'), ('LShield', 'VFXBright_00', 'LArm2')],
        som={1: 14, 10: 13}, som_ev={14: 1, 13: 10}, voz_ev={44: 46, 47: 53},
        num={51: (27, 0)},
        especiais={'SPA_RIKUDOU': ('SPA_SEIJYO', 92, 50, 50, 50), 'SPA_RIKUDOU_S': ('SPA_SEIJYO_S', 92, 20, 50, 50),
                   'SPA_TENBUHOURIN': ('SPA_INOCHI', 130, 40, 64, 60), 'SPA_TENBUHOURIN_S': ('SPA_INOCHI_S', 130, 20, 64, 60),
                   'SPA_TENMA': ('SPA_SEIJYO', 41, 50, 74, 74), 'SPA_TENMA_S': ('SPA_SEIJYO_S', 41, 20, 74, 74)},
        troca={'ATK_DL00_B': 'ATK_L00_B', 'ATK_DH00_B': 'ATK_H00_B'},
        acertam={'LS_Dome', 'LS_Dome_s', 'SeiJo', 'SeiJo_L', 'SeiJo_R', 'SeiJo_S', 'SeiJo_2_S'}, anda={})}
FOLGA = .8                       # raio do Bravos -> Batalha: os golpes normais que existem nos dois tem de 0,8 a 1,2 a mais no Batalha
DIRECAO = {22: 16, 5: 10}        # direcoes que o Batalha nao tem -> frente com mira, frente
F4 = lambda r, p: struct.unpack_from('>f', r, p)[0]
# S103: os acertos do corpo (evento tipo 0) usam outra tabela de ossos, lida do executavel do Batalha (ponteiros em 0x12ADD68). No Bravos e no Alma ela tem um osso
# a mais no comeco (o numero deles e' o do Batalha + 1; conferido nos socos e chutes de 15 lutadores) e a arma no fim: 53 cabo, 55 ponta, 56 meio, 57 base.
CORPO = ('Waist Head RhandRot LhandRot RFoot LFoot Stomach Neck RShoulderArm LShoulderArm RClavicle LClavicle RElbow LElbow RKnee LKnee Chest Face_REye Face_LEye HEN RHN LHN WAN LFN RFN LND '
         + ' '.join('VFXBright_%02d' % i for i in range(5)) + ' ' + ' '.join('chain_%s_%02d' % (l, i) for l in 'LR' for i in range(1, 11)) + ' TRS RWeapon SCD_00_08_ironball').split()
def osso_corpo(C, o):
    """osso do acerto no Bravos/Alma -> (osso do acerto no Batalha, quanto somar no z)"""
    ar = {a: b for a, b, _ in C['ossos']}; ix = lambda *k: next((CORPO.index(ar[x]) for x in k if ar.get(x) in CORPO), CORPO.index('RhandRot'))
    if o == 53: return ix('RWeapon'), 0
    if o == 55: return ix('Weapon_Top', 'RWeapon'), 0
    if o == 56: return (ix('Weapon_Center'), 0) if 'Weapon_Center' in ar else (ix('Weapon_Top', 'RWeapon'), -.4 * ('Weapon_Top' in ar))
    if o == 57: return ix('Weapon_Bottom', 'RWeapon'), 0
    assert o < 55, o; return max(o - 1, 0), 0
nome16 = lambda r: r[:16].split(b'\0')[0].decode()

@contextmanager
def como(D, sombra):
    """poseidon_golpes.golpes() com os nomes deste personagem"""
    C = CFG[D]; novo = dict(DE=D, BASE=C['base'], LETRA=C['letra'], ESCALA=1.0, pe=sombra, DISPARO={k: v[1:3] for k, v in C['especiais'].items()},
                            TROCA={**C['troca'], **{k: v[0] for k, v in C['especiais'].items()}}); velho = {k: getattr(pg, k) for k in novo}
    vars(pg).update(novo)
    try: yield
    finally: vars(pg).update(velho)

# ---- ossos da arma
def locais(o1, C):
    """-> [(osso da base, pai na base, matriz local do Bravos)]; RWeapon1 e' sempre identidade"""
    n = esqueleto(o1); m = lambda k: np.array(no(o1, n.index(k))[1]).reshape(4, 4); r = []
    if 'RWeapon1' in n: assert np.allclose(m('RWeapon1'), np.eye(4), atol=2e-2)
    return [(b, p, m(a)) for a, b, p in C['ossos']]
def esqueleto_novo(b, s, nomes, L, f, inversas):
    """esqueleto que comeca em s: posicoes x f, ossos de L com pai e matriz novos"""
    r = bytearray(b); ix = nomes.index; o = lambda i: s + 0x40 + 0x50 * i; g = lambda i, k: struct.unpack_from('>h', r, o(i) + 2 * k)[0]
    pos = lambda i, k, v: struct.pack_into('>h', r, o(i) + 2 * k, v)
    for i in range(len(nomes)): struct.pack_into('>3f', r, o(i) + 64, *(x * f for x in struct.unpack_from('>3f', b, o(i) + 64)))
    for k, pai, M, *so in L:                                  # 0 pai, 1 primeiro filho, 2 irmao
        i, a = ix(k), ix(pai); p = g(i, 0)                 # p2: osso NATIVO reusado (RWeapon do IOS p/ TOR/ALB) pode ter filho (VFXBright_04), contanto que ja' penda do pai certo
        assert i > a and (g(i, 1) == -1 or p == a), (k, pai); x = g(p, 1)
        if so: pass                                        # osso do corpo, que ja' pende do pai certo: so' troca a matriz
        elif x == i: pos(p, 1, g(i, 2))
        else:
            while g(x, 2) != i: x = g(x, 2)
            pos(x, 2, g(i, 2))
        if not so: pos(i, 0, a); pos(i, 2, g(a, 1)); pos(a, 1, i)
        struct.pack_into('>16f', r, o(i) + 16, *M.ravel())
    if inversas:
        W = {}; t = s + u(r, s + 28)
        def w(i):
            if i not in W: p = g(i, 0); m = np.array(struct.unpack_from('>16f', r, o(i) + 16)).reshape(4, 4); W[i] = m if p < 0 else m @ w(p)
            return W[i]
        mexidos = {ix(k) for k, *_ in L}
        for i in range(len(nomes)):                        # e quem pende deles
            if f != 1 or g(i, 0) in mexidos: mexidos.add(i)
        for i in mexidos: struct.pack_into('>16f', r, t + 64 * i, *np.linalg.inv(w(i)).ravel())
        for i in range(len(nomes)): assert abs(np.array(struct.unpack_from('>16f', r, t + 64 * i)).reshape(4, 4) @ w(i) - np.eye(4)).max() < 2e-4, nomes[i]
    vis = set(); v = [0]
    while v: i = v.pop(); assert i not in vis; vis.add(i); v += [g(i, k) for k in (1, 2) if g(i, k) >= 0]
    assert len(vis) == len(nomes), 'osso solto'; return bytes(r)
def corpo(D, o0, o1):
    """para montar.py: modelo da base com o esqueleto do personagem"""
    C = CFG[D]; return esqueleto_novo(o0, u(o0, 16), esqueleto(o0), locais(o1, C), C['esq'], True)

# ---- animacoes
def refaz(x, mapa, f):
    """animacao com ossos renumerados e posicoes x f"""
    v, pg.ESCALA = pg.ESCALA, f
    try: return converte_anim(x, mapa)
    finally: pg.ESCALA = v
def fixa(x, C6, sobre=False):
    """poe curvas paradas {(osso, tipo, eixo): (bandeiras, valor)} nos ossos que a animacao nao mexe"""
    dur, L, V = trilhas(x); V = list(V); tem = {b for b, *_ in L}; T = []
    for b, t, f, ns, q, ix in L: bits = 30 if f & 64 else 14; T.append((b, t, f, ns, q, [(i >> bits, i & (1 << bits) - 1) for i in ix]))
    q = struct.pack('>2H' if dur > 255 else '>2B', 0, dur)
    for (b, t, e), (f, v) in sorted(C6.items()):
        if b not in tem: T.append((b, t, f, 2, q, [(0, len(V))] * 2)); V.append(struct.pack('>f', v))
    T.sort(key=lambda z: z[0]); return monta_anim(dur, T, V)
def anda(x, nomes, a, b, z):
    """soma z ao avanco do corpo entre os quadros a e b (TRS e Waist, como nas investidas do chao)"""
    dur, L, V = trilhas(x); V = list(V); T = []; _, R = curvas(x, nomes); feito = 0; Qs = list(range(0, dur + 1)); assert dur < 256
    for bn, t, f, ns, q, ix in L:
        bits = 30 if f & 64 else 14; y = [(i >> bits, i & (1 << bits) - 1) for i in ix]
        if t == 0 and f & 3 == 2 and nomes[bn] in ('TRS', 'Waist'):
            k = R[nomes[bn], 0, 2]; val = np.interp(Qs, list(k[0]), [v[0] for v in k[1]]) + np.interp(Qs, [a, b], [0, z]); feito += 1
            q, ns, y = bytes(Qs), len(Qs), [(0, len(V) + i) for i in Qs]; V += [struct.pack('>f', float(v)) for v in val]
        T.append((bn, t, f, ns, q, y))
    assert feito == 2; return monta_anim(dur, T, V)
def parado(bs, D, ni):
    """pose parada da arma -> {(osso na base, tipo, eixo): (bandeiras, valor)}; ossos sem curva no Bravos ficam no repouso"""
    C = CFG[D]; q = bs.le(ANIM(D, 'ema')); _, R = curvas(next(x for n, _, x in ema_anims(q) if n == D + '_BAS_STAND'), ema_nos(q)); r = {}
    for a, b, _ in C['ossos']: r.update({(ni.index(b), t, e): (R[a, t, e][2], R[a, t, e][1][0][0]) for t in (0, 1) for e in range(3) if (a, t, e) in R})
    assert r; return r
def cena(orig, bs, D):
    """Big Bang, entrada e rosto: os da base, no tamanho novo e com a arma na mao"""
    C = CFG[D]; n = ema_nos(orig); A = ema_anims(orig); assert ema_escreve(orig, [x for *_, x in A]) == orig
    if not all(b in n for _, b, _ in C['ossos']): return ema_escreve(orig, [refaz(x, range(len(n)), C['esq']) for *_, x in A]) if C['esq'] != 1 else orig
    P = parado(bs, D, n); r = ema_escreve(orig, [fixa(refaz(x, range(len(n)), C['esq']), P) for *_, x in A])
    return esqueleto_novo(r, u(r, 12), n, locais(bs.le('resource/chara/%s/%s_00.emo' % (D, D)), C), C['esq'], False)
def animacoes(sb, bs, D):
    C = CFG[D]; B0 = C['base']; I, Qe = sb.le(ANIM(B0, 'ema')), bs.le(ANIM(D, 'ema')); ni, nq = ema_nos(I), ema_nos(Qe); A, B = ema_anims(I), {n: x for n, _, x in ema_anims(Qe)}
    assert ema_escreve(I, [x for *_, x in A]) == I; ar = {a: b for a, b, _ in C['ossos']}; P = parado(bs, D, ni); T = {**C['troca'], **{k: v[0] for k, v in C['especiais'].items()}}
    fora = lambda n: n not in ar and (n not in ni or 'hair' in n.lower() or n.startswith(('SCD', 'VFX')))
    mapa = [None if fora(n) else ni.index(ar.get(n, n)) for n in nq]; bl, feito = [], {}
    for n, _, x in A:
        k = D + '_' + T.get(n[4:], n[4:])
        if k in B:
            x = refaz(B[k], mapa, C.get('escala', 1.0)); feito[n] = k
            if n[4:] in C['anda']: x = anda(x, ni, *C['anda'][n[4:]])
        else: x = refaz(x, range(len(ni)), C['esq'])
        bl.append(fixa(x, P))
    out = ema_escreve(I, bl); out = esqueleto_novo(out, u(out, 12), ni, locais(bs.le('resource/chara/%s/%s_00.emo' % (D, D)), C), C['esq'], False); velho = {n: x for n, _, x in A}
    for n, _, x in ema_anims(out):                          # relido do arquivo pronto e comparado curva a curva
        (d, r) = curvas(x, ni); novo = n in feito; d0, r0 = curvas(B[feito[n]] if novo else velho[n], nq if novo else ni); f = C.get('escala', 1.0) if novo else C['esq']
        r0 = {(ar.get(k[0], k[0]) if novo else k[0], k[1], k[2]): v for k, v in r0.items() if not (novo and fora(k[0]))}; assert d == d0 and r0.keys() <= r.keys() and {ni.index(k[0]) for k in r.keys() - r0.keys()} <= {k[0] for k in P}, n
        for k in r0:
            if n[4:] in C['anda'] and k[0] in ('TRS', 'Waist') and k[1:] == (0, 2): continue
            assert r[k][0] == r0[k][0] and all(len(a) == len(b) and np.allclose(a, np.array(b) * (f if k[1] == 0 else 1), atol=1e-4) for a, b in zip(r[k][1], r0[k][1])), (n, k)
    return out, feito

# ---- efeitos
def rastro(y, troca, tex):
    """rastro de arma do Bravos (.etr versao 2) -> Batalha (versao 1): sai a tabela de pontos intermediarios, entram dois fatores 1,0 por trecho.
    Conferido: 28 rastros que existem nos dois jogos saem iguais, byte a byte (rastro_teste_v1.py). Textura animada nao e' convertida: para no assert."""
    I, V0, V1 = 0x18, 0xb0, 0xb8; n, m = h(y, 12), h(y, 14); assert (u(y, 8), u(y, 16)) == (0x20000, I); E = [I + V0 * i for i in range(n)]
    ini, fim = I + V0 * n, min(e + u(y, e + 0x70) for e in E); cam = min(e + u(y, e + u(y, e + 0x70)) for e in E); assert len(y) - cam == 28 * m, 'textura animada'
    d = 8 * n; nova = fim + d; out = bytearray(y[:I]); struct.pack_into('>I', out, 8, 0x10000); struct.pack_into('>I', out, 20, nova)
    for i, e in enumerate(E):
        z = I + V1 * i; nm = y[e:e + 32].split(b'\0')[0].decode(); assert y[e + 0x9c:e + 0xa0] == bytes(4)
        r = bytearray(troca.get(nm, nm).encode().ljust(32, b'\0') + y[e + 32:e + 0x9c] + struct.pack('>2f', 1, 1) + y[e + 0x9c:e + V0]); a, b = u(y, e + 0xa4), u(y, e + 0xac)
        for p, v in ((0x70, u(y, e + u(y, e + 0x70)) + e - cam + nova - z), (0x74, 0), (0xac, a and a + e + d - z), (0xb4, b and b + e + d - z - 8)): struct.pack_into('>I', r, p, v)
        out += r
    out += y[ini:fim]
    for i in range(m): c = y[cam + 28 * i:cam + 28 * i + 28]; assert c[3] == 0x22; out += bytes([c[0], tex(c[1]), c[2], 0x11]) + c[4:]
    return bytes(out)
class Efeitos:
    """tabelas dos dois jogos e os numeros novos; faz o papel de poseidon_efeitos dentro de golpes()"""
    SOMA = pe.SOMA
    def __init__(s, sb, bs, D):
        C = s.C = CFG[D]; s.D = D; s.ossos = ema_nos(sb.le(ANIM(C['base'], 'ema'))); B, V = C['base'], C['vfx']; ab = lambda c, a: dict(emb(c.le('resource/vfx/CHARA/Vfx%s.emb' % a)))
        s.nome = 'resource/vfx/CHARA/Vfx%sEfct.emb' % B; s.bruto = sb.le(s.nome); s.A = emb(s.bruto); s.I = dict(s.A); s.P, s.X = ab(bs, V + 'Efct'), ab(bs, V + 'EfctTex')
        s.pb, s.pv = dict(emb(s.I[B + 'Param.emb'])), dict(emb(s.P[V + 'Param.emb'])); s.vst0 = pe.linhas(s.pb[B + '.vst'], 224); s.vpm0 = pe.linhas(s.pb[B + '.vpm'], 128)
        s.T = {}; [s.T.setdefault(h(r, 76), []).append(r) for r in pe.linhas(s.pv[V + '.vpm'], 128) if h(r, 66) in (0, 1, 3)]
        s.vst = pe.linhas(s.pv[V + '.vst'], 224); s.tiro = {h(r, 20) for r in s.vst} - {0xffff}; s.N = pe.numeros(s.T); s.usados = set(); s.novos = {}
        s.do_base = {h(r, p) for r in s.vst0 for p in (20, 22)} - {0xffff}
        ocup = {h(r, p) for r in s.vst0 for p in (20, 22, 168)} | {h(r, p) for r in s.vpm0 for p in (76, 78, 80)}
        s.livre = iter([x for x in range(0x40, 0x64) if x not in ocup])
    def do_projetil(s, sb): return s.do_base
    def visual(s, F):
        r = [x[:8] + struct.pack('>H', h(x, 8) + pe.SOMA) + x[10:] for x in F.get(2, []) if x[3] == 1 and h(x, 8) in s.N]; s.usados |= {h(x, 8) - pe.SOMA for x in r}; return r
    def eventos(s, sb, bs, E, F, especial, quadro):
        r = [struct.pack('>H', quadro(Q(x))) + x[2:] for x in E.get(2, []) if h(x, 8) in s.do_base or h(x, 8) >= 0x3e8 or x[3] != 1]
        return sorted(r + ([] if especial else s.visual(F)), key=Q)
    def tiros(s, F, dano):
        """eventos que soltam os projeteis do Bravos, com numero novo por (numero, dano)"""
        r = []
        for x in F.get(2, []):
            k = h(x, 8)
            if x[3] == 1 and k in s.tiro:
                if (k, dano) not in s.novos: s.novos[k, dano] = next(s.livre)
                r.append(x[:8] + struct.pack('>H', s.novos[k, dano]) + x[10:])
        return r

def especial(D, ef, F, alvo, dur, N):
    """troca acertos, projeteis e efeitos de um especial pelos do Bravos. N = eventos da base ja' no tempo novo"""
    C = CFG[D]; _, _, _, dc, dp = C['especiais'][alvo]; at = {}; L = []
    for x in sorted(F.get(0, []), key=lambda x: (x[2], x[3])):
        at.setdefault(x[3], []).append(x)
    todos = F.get(0, []); ini = min([Q(x) for x in todos if x[2]], default=0); b = max([Q(x) for x in todos if not x[2]], default=0)
    for p, R in at.items():                                 # uma janela so', do primeiro quadro ligado ao ultimo desligado: o dano nao dobra
        a = min((x for x in R if x[2]), key=Q); o = h(a, 14); n, dz = osso_corpo(C, o)
        if Q(a) > ini: continue
        z = struct.unpack('>b', a[19:20])[0] + round(dz * 10); raio = round(a[16] + FOLGA * 10); assert -128 <= z < 128
        for q, liga in ((Q(a), 1), (min(b, dur - 1), 0)): L.append(struct.pack('>HBB', q, liga, p) + a[4:10] + struct.pack('>HHHB', dc, 0, n, raio) + a[17:19] + struct.pack('>b', z))
    assert all(len(x) == 20 for x in L); N = dict(N); N.pop(0, None)
    if L: N[0] = sorted(L, key=lambda x: (Q(x), -x[2]))
    N[7] = []                                               # sons e falas: os do Bravos, no quadro dele, com o numero que a onda recebe no banco da base
    for x in F.get(7, []):
        t, c = x[3], h(x, 10); m = {2: C['som_ev'], 3: C['voz_ev']}.get(t, {}).get(c)
        if m is not None: N[7].append(x[:10] + struct.pack('>H', m) + x[12:])
    assert N[7], alvo
    N[2] = sorted([x for x in N.get(2, []) if h(x, 8) not in ef.do_base] + ef.visual(F) + ef.tiros(F, dp), key=Q); return N

def normal(D, F, E):
    """golpe comum: dano, vez e quadros da base; lugar do acerto (osso e deslocamento) do Bravos, na mesma ordem. Raio: o maior dos dois"""
    C = CFG[D]; B = {}; [B.setdefault(Q(x), x) for x in sorted(F.get(0, []), key=lambda x: (Q(x), x[3])) if x[2]]; B = [B[q] for q in sorted(B)]
    if not B or not E.get(0) or {x[3] for x in E[0]} != {0}: return E
    r = []; k = -1
    for x in sorted(E[0], key=lambda x: (Q(x), x[2])):     # no mesmo quadro, desliga antes de ligar
        k += x[2]; y = B[min(max(k, 0), len(B) - 1)]; n, dz = osso_corpo(C, h(y, 14)); z = struct.unpack('>b', y[19:20])[0] + round(dz * 10)
        r.append(x[:14] + struct.pack('>HB', n, max(x[16], round(y[16] + FOLGA * 10))) + y[17:19] + struct.pack('>b', z))
    return {**E, 0: r}

def golpes_novos(orig, sb, bs, D, ef):
    with como(D, ef): r, rel = pg.golpes(orig, sb, bs)
    C = CFG[D]; fd = sb.le(ANIM(C['base'], 'fdm')); L = fma_le(r, TAM); B = fma_le(bs.le(ANIM(D, 'fma')), TAM_B); an, aq = ema_anims(sb.le(ANIM(C['base'], 'ema'))), ema_anims(bs.le(ANIM(D, 'ema'))); nq = [x[0] for x in aq]; out = []; cont = {}
    for i, (w, E) in enumerate(L):
        a = w[0] & 0xffff if w[0] >> 16 == 4 else 0xffff; n = an[a][0][4:] if a < len(an) else ''
        if n not in C['especiais']:
            k = D + '_' + C['troca'].get(n, n); ref = [q for q, (v, _) in enumerate(B) if k in nq and v[0] == 4 << 16 | nq.index(k)]
            out.append((w, normal(D, B[i if i in ref else ref[0]][1], E) if ref else E)); continue
        j = nq.index(D + '_' + C['especiais'][n][0]); ref = [q for q, (v, _) in enumerate(B) if v[0] == 4 << 16 | j]; m = cont[n] = cont.get(n, -1) + 1; F = B[ref[min(m, len(ref) - 1)]][1]
        dur = h(aq[j][2], 0); N = especial(D, ef, F, n, dur, E)
        for x in N.get(0, []): q = 16 + (len(fd) - 16) // u(fd, 8) * h(x, 10); assert (h(fd, q + 14), h(fd, q + 18)) != (1, 20), ('dano de armadilha em golpe de corpo: nao fere', n, h(x, 10))
        out.append((w, N)); ini = 0 if w[2] == 0xffffffff else w[2] >> 16
        sai = [Q(x) for x in N.get(0, []) if x[2]] + [Q(x) for x in N[2] if h(x, 8) in ef.novos.values()]; rel.append('%d %s <- %s: comeca em %d, acertos do corpo e tiros nos quadros %s' % (i, n, nq[j], ini, sorted(set(sai))))
        assert any(ini <= q < dur for q in sai), ('especial que nao solta nada', i, n)
    x = fma_escreve(orig, out); assert [(w[:15], E) for w, E in fma_le(x, TAM)] == [(w[:15], E) for w, E in out]; return x, rel

def arquivo_efeitos(ef, sb):
    """-> VfxXXXpEfct.emb: tudo da base, mais o que os golpes novos soltam"""
    C = ef.C; B, V = C['base'], C['vfx']; I, P, X = ef.I, ef.P, ef.X; rel = []; ig = lambda d, k: next(x for x in d if x.lower() == k.lower())
    KE, KM, KO, KT, KP, KR, KS, KU = (ig(I, B + x) for x in ('Eme.ep.emb', 'Emm.ep.emb', 'Obj.eo.emb', '.ep.tex.emb', 'Param.emb', 'Etr.et.emb', 'EtrEmm.et.emb', '.et.tex.emb'))
    eme, emm, obj = (emb(P[ig(P, V + x)]) for x in ('Eme.ep.emb', 'Emm.ep.emb', 'Obj.eo.emb')); tex = emb(X[ig(X, V + '.ep.tex.emb')]); otex = {k.lower(): x for k, x in emb(X[ig(X, V + 'Obj.eo.tex.emb')])}
    R = [r for c in sorted(ef.usados) for r in ef.T.get(c, [])]; W = [(r, k, d, n) for (k, d), n in sorted(ef.novos.items()) for r in ef.vst if h(r, 20) == k]
    vagas = lambda r: [struct.unpack_from('>8H', r, 32 + 16 * i) for i in range(6 if h(r, 18) not in (99,) else 0)]
    serve = lambda q: q[0] == 1 and q[1] in (0, 1) and q[2] == 1 and q[4] <= 16
    S = [q for r, *_ in W for q in vagas(r) if serve(q)]
    qe = sorted({h(r, 70) for r in R if h(r, 66) == 0} | {q[3] for q in S if q[1] == 0}); qo = sorted({h(r, 70) for r in R if h(r, 66) == 1} | {q[3] for q in S if q[1] == 1})
    qt = sorted({eme[i][1][p] for i in qe for p in pe.texturas(eme[i][1])}); N = {k: emb(I[k]) for k in (KE, KM, KO, KT, KR, KS, KU)}; nr = len(N[KR]); assert nr == len(N[KS]); ne, no_, nt = len(N[KE]), len(N[KO]), len(N[KT]); assert nt + len(qt) < 256
    for i in qe:
        k, x = eme[i]; x = bytearray(x)
        for p in pe.texturas(eme[i][1]): x[p] = nt + qt.index(x[p])
        assert emm[i][0][:-1] == k[:-1]; N[KE].append((k, bytes(x))); N[KM].append(emm[i])
    N[KT] += [('', tex[i][1]) for i in qt]; mold = N[KO][0][1]; mod = [q.rpartition('.eo.')[2] for q, _ in emb(mold)]
    for i in qo:
        k, x = obj[i]; t = emb(otex[(k[:-4] + '.tex.emb').lower()]); L_ = emb(x) + t; tipos = [q.rpartition('.eo.')[2] for q, _ in L_]
        assert tipos == mod and len(t) == 1, (k, tipos, mod)
        for _, _, v in grupos(L_[1][1]):
            for _, ms in v.values(): assert all((h(L_[1][1], m), h(L_[1][1], m + 18)) == (0x47, 36) for m in ms), k
        N[KO].append((k, pe.grava_lista(mold, L_)))
    qr = sorted({h(r, 70) for r in R if h(r, 66) == 3})                    # rastros de arma
    if qr:
        etr, etm, ett = emb(P[ig(P, V + 'Etr.et.emb')]), emb(P[ig(P, V + 'EtrEmm.et.emb')]), emb(X[ig(X, V + '.et.tex.emb')]); troca = {a: b for a, b, _ in C['ossos']}; nu = len(N[KU]); usa = []
        def tex_(i): usa.append(i) if i not in usa else None; return nu + usa.index(i)
        for i in qr:
            k, x = etr[i]; assert etm[i][0][:-3] == k[:-3]; y = rastro(x, troca, tex_); N[KR].append((k, y)); N[KS].append(etm[i])
            for j in range(h(y, 12)): assert y[0x18 + 0xb8 * j:][:32].split(b'\0')[0].decode() in ef.ossos, (k, y[0x18 + 0xb8 * j:][:16])
        N[KU] += [('', ett[i][1]) for i in usa]
    osso = lambda o: C['num'][o] if o in C['num'] else (o, 0); novas, tiros = [], []
    for r in R:
        r = bytearray(r); k = h(r, 66); struct.pack_into('>H', r, 70, {0: ne, 1: no_, 3: nr}[k] + {0: qe, 1: qo, 3: qr}[k].index(h(r, 70)))
        for p in (76, 78, 80):
            if h(r, p) != 0xffff: struct.pack_into('>H', r, p, h(r, p) + pe.SOMA)
        n, dz = osso(u(r, 96)); struct.pack_into('>f', r, 24, F4(r, 24) + dz)
        for p in (96, 100): o = osso(u(r, p))[0]; assert o < 51, u(r, p); struct.pack_into('>I', r, p, o)
        novas.append(bytes(r)); rel.append('%s em %#x' % (nome16(r), h(r, 76)))
    TB = {h(r, 18) for r in ef.vst0}; feitos = {}
    for r0, k, d, n in W:
        nm = nome16(r0); r = bytearray(r0); limite = 1 if d == 74 else 4; bate = nm in C['acertam'] and feitos.get(n, 0) < limite; feitos[n] = feitos.get(n, 0) + bate
        a, b = osso(u(r, 24))[0], osso(u(r, 28))[0]
        if nm == 'HDS_Inf_Swd': a, b = 26, 24               # da base para a ponta da espada
        if h(r, 18) > 35: struct.pack_into('>H', r, 18, 1)
        struct.pack_into('>2H', r, 20, n, 0xffff); struct.pack_into('>2I', r, 24, a, b); assert a < 51 and b < 51
        if h(r, 168) != 0xffff: struct.pack_into('>H', r, 168, 0xffff)
        for i, q in enumerate(vagas(r0)):
            if serve(q): z = struct.pack('>8H', 1, q[1], 1, no_ + qo.index(q[3]) if q[1] else ne + qe.index(q[3]), q[4], DIRECAO.get(q[5], q[5]), q[6] if q[6] in (0, 1, 2, 3) else 1, q[7] & 0x19d)
            else: z = pe.SEM_FIM if i == 3 else pe.VAZIO
            r[32 + 16 * i:48 + 16 * i] = z
        for p in (140, 160): struct.pack_into('>f', r, p, F4(r0, p) + FOLGA if bate else 0.0)
        struct.pack_into('>4H', r, 152, *(d + i for i in range(4))); assert len(r) == 224 and serve(vagas(r)[0]), nm
        tiros.append(bytes(r)); rel.append('projetil %s em %#x, dano %d, %s' % (nm, n, d, 'acerta' if bate else 'so\' aparece'))
    par = [(k, x[:8] + struct.pack('>I', u(x, 8) + len(m)) + x[12:16 + z * u(x, 8)] + b''.join(m) + x[16 + z * u(x, 8):]) if m is not None else (k, x) for k, x in emb(I[KP])
           for m, z in [(novas, 128) if k.endswith('.vpm') else (tiros, 224) if k.endswith('.vst') else (None, 0)]]
    N[KP] = par
    for k in N: assert emb(pe.grava_lista(I[k], emb(I[k]))) == emb(I[k])
    out = pe.grava_lista(ef.bruto, [(k, pe.grava_lista(x, N[k]) if k in N else x) for k, x in ef.A])
    G = dict(emb(out)); assert list(G) == list(I); g = lambda k: emb(G[k]); E, O, T = len(g(KE)), len(g(KO)), len(g(KT)); assert E == len(g(KM))      # relido do arquivo pronto
    for k, n in ((KE, ne), (KM, ne), (KO, no_), (KT, nt), (KR, nr), (KS, nr)): assert g(k)[:n] == emb(I[k])
    for _, x in g(KE): assert all(x[p] < T for p in pe.texturas(x))
    p = dict(g(KP)); v1, v2 = pe.linhas(p[B + '.vst'], 224), pe.linhas(p[B + '.vpm'], 128); assert v1[:len(ef.vst0)] == ef.vst0 and v2[:len(ef.vpm0)] == ef.vpm0
    dan = {x for r in ef.vst0 for x in struct.unpack_from('>4H', r, 152)}
    for r in v1[len(ef.vst0):]:
        assert set(struct.unpack_from('>4H', r, 152)) <= dan, 'dano que a base nao tem'
        for q in vagas(r): assert not q[0] or q[3] < (E, O)[q[1]]
    for r in v2[len(ef.vpm0):]: assert u(r, 96) < 51 and u(r, 100) < 51 and h(r, 70) < {0: E, 1: O, 3: len(g(KR))}[h(r, 66)]
    assert set(ef.novos.values()) <= {h(r, 20) for r in v1}; return out, rel

def alcance(ema_, fma, efe, base, D):
    """onde cada especial acerta, com o adversario parado na frente: [(golpe, quadro, distancias)]"""
    import alcance_teste_v2 as at
    NB = at.ossos(); C = CFG[D]; A = ema_anims(ema_); V = pe.linhas(dict(emb(dict(emb(efe))[base + 'Param.emb']))[base + '.vst'], 224); num = {h(r, 20) for r in V}; R = []; DD = [.5, 1, 2, 3, 4, 5, 6, 8, 10, 12, 14]; vi = set()
    for i, (w, E) in enumerate(fma_le(fma, TAM)):
        a = w[0] & 0xffff if w[0] >> 16 == 4 else 0xffff; nm = A[a][0][4:] if a < len(A) else ''
        if nm not in C['especiais'] or nm in vi: continue
        vi.add(nm); ar = nm.endswith('_S'); alt = 0 if ar else 1.04; dur = h(A[a][2], 0); hits = set()
        lig = [(x, min(Q(y) for y in E[0] if not y[2] and y[3] == x[3])) for x in E.get(0, []) if x[2]]
        for q in sorted({q for x, f in lig for q in range(Q(x), f + 1, 2)}):
            M = matrizes(ema_, A[a][0], q)
            for x, f in lig:
                if Q(x) <= q <= f:
                    p = (np.array([*(v / 10 for v in struct.unpack('>3b', x[17:20])), 1]) @ M[CORPO[h(x, 14)]])[:3]
                    for d in DD:
                        if any(np.linalg.norm(p - np.array([0, alt + y, -d])) <= x[16] / 10 + .35 for y in (-.6, 0, .5)): hits.add(d)
        if lig: R.append((nm, 'corpo %d-%d' % (Q(lig[0][0]), lig[0][1]), sorted(hits)))
        for q, k in sorted({(Q(x), h(x, 8)) for x in E.get(2, []) if h(x, 8) in num}):
            P = {k_: m[3, :3] for k_, m in matrizes(ema_, A[a][0], q).items()}
            for r in V:
                if h(r, 20) == k and F4(r, 140) > 0:
                    if h(r, 40) == 3: r = r[:136] + bytes(4) + r[140:]          # movimento 3 = area parada, qualquer que seja a velocidade
                    R.append((nm, 'tiro %d %s' % (q, nome16(r)), [d for d in DD if at.voo(r, P, NB, np.array([0, alt, -float(d)]))]))
    return R
def matrizes(ema, anim, t, _c={}):
    """-> {osso: matriz no mundo}; o avanco esta' na TRS e de novo na Waist, e o jogo tira a TRS para mover o lutador"""
    ch = (id(ema), anim)
    if ch not in _c: n = ema_nos(ema); _c[ch] = n, *curvas(next(x for k, _, x in ema_anims(ema) if k == anim), n)
    n, dur, R = _c[ch]; s = u(ema, 12); W = {}
    def valor(k): q, V, _ = R[k]; q = list(q) if dur <= 255 else list(struct.unpack('>%dH' % (len(q) // 2), q)); return float(np.interp(t, q, [v[0] for v in V]))
    def w(i):
        if i in W: return W[i]
        m = np.array(struct.unpack_from('>16f', ema, s + 0x50 + 0x50 * i)).reshape(4, 4).copy(); k = n[i]; r = [(k, 1, e) in R for e in range(3)]
        if any(r):
            a, b, c = [np.radians(valor((k, 1, e)) if r[e] else 0) for e in range(3)]; C, S = np.cos, np.sin
            m[:3, :3] = np.array([[1, 0, 0], [0, C(a), S(a)], [0, -S(a), C(a)]]) @ np.array([[C(b), 0, -S(b)], [0, 1, 0], [S(b), 0, C(b)]]) @ np.array([[C(c), S(c), 0], [-S(c), C(c), 0], [0, 0, 1]])
        if k != 'TRS':
            for e in range(3):
                if (k, 0, e) in R: m[3, e] = valor((k, 0, e))
        p = struct.unpack_from('>h', ema, s + 0x40 + 0x50 * i)[0]; W[i] = m if p < 0 else m @ w(p); return W[i]
    return {k: w(i) for i, k in enumerate(n)}

# Falas: numero na base -> numero no Bravos/Alma. 0 a 36 pelo golpe que chama cada uma nos .fma dos dois jogos (a dor da Atena comeca em 21, nao em 15); o resto pelo texto (fichas/falas_*).
VOZES = {
    'HDS': {**{i: i for i in range(25)}, 25: 35, 26: 35, 27: 27, 28: 32, 29: 45, 30: 12, 31: 64, 32: 59, 33: 58, 34: 34, 35: 35, 36: 36, 37: 60, 38: 46, 39: 45, 40: 30, 41: 61, 42: 57, 43: 48,
            44: 40, 45: 39, 46: 38, 47: 41, 48: 41, 49: 41, 70: 102, 71: 99, 72: 106,
            100: 54, 101: 64, 102: 49, 103: 43, 104: 73, 105: 37, 106: 104, 107: 86, 108: 60, 109: 53, 110: 58, 111: 62, 112: 83, 114: 106, 115: 63, 116: 56, 118: 55, 119: 55, 120: 36},
    'ATG': {0: 0, 1: 3, 2: 4, 3: 5, 4: 1, 5: 2, 6: 11, 7: 8, 8: 19, 9: 12, 10: 9, 11: 10, 12: 16, 13: 13, 14: 14, **{i: i + 6 for i in range(15, 25)}, 25: 30, 26: 30, 27: 27, 28: 38, 29: 39, 30: 53, 31: 66, 32: 59, 33: 35, 34: 34, 35: 35, 36: 36, 37: 62, 38: 39, 39: 50, 40: 27, 41: 46, 42: 54, 43: 58,
            **{i: 44 for i in range(44, 53)}, 53: 47, **{i: 45 for i in range(54, 59)}, 59: 49, 70: 102, 71: 101, 72: 40,
            100: 68, 101: 104, 102: 106, 103: 103, 104: 105, 105: 82, 106: 107, 107: 13, 108: 102, 109: 97, 110: 84, 111: 98, 112: 83, 114: 40, 115: 105, 116: 104, 118: 96, 119: 96, 120: 97}}
def bancos(sb, bs, D):
    """-> (sons, falas em japones, falas em portugues, relatorio)"""
    C = CFG[D]; S, T = 'resource/sound_sa/BT_' + C['base'], 'resource/sound_sa/BT_' + C['base'] + C['letra']; al = Cpk(os.path.join(ALMA, 'localize.cpk')); R, W = regravador(); rel = []
    a, e, k = banco(sb.le(S + '_SE.acb'), None, bs.le('resource/sound/BT_%s_SE.acb' % D), C['som']); assert not e; rel.append('sons que continuam os da base: %s' % k); v = []
    A = cues(R, W, sb.le(S + '_VC.acb')); junta = {}
    for c, o in A.items(): junta.setdefault(o[0], []).append(c)
    mapa = {c: p for c, p in VOZES[D].items() if len(junta[A[c][0]]) == 1}          # as falas que dividem uma onda sao mudas
    for p in ('', 'BR/'):
        x, w, k = banco(sb.le(S + '_VC.acb'), sb.le(S + '_VC.awb'), al.le('resource/sound/%sBT_%s_VC.acb' % (p, D)), mapa); v.append({T + '_VC.acb': x, T + '_VC.awb': w})
        rel.append('falas da base com som sem par: %s' % [c for c in k if len(junta[A[c][0]]) == 1])
    return {T + '_SE.acb': a}, *v, rel

def arquivos(sb, bs, D):
    """-> ({nome: bytes} dos dois pacotes, japones, portugues, relatorio)"""
    C = CFG[D]; B, T = C['base'], C['base'] + C['letra']; c = lambda x: 'resource/chara/%s/%s' % (B, x); com, rel = {}, []
    com[c(T + '.ema')], f = animacoes(sb, bs, D); rel.append('animacoes: ' + ', '.join('%s<-%s' % x for x in f.items())); ef = Efeitos(sb, bs, D)
    for s in ('', '_BOSS'): com[c(T + s + '.fma')], r = golpes_novos(sb.le(c(B + s + '.fma')), sb, bs, D, ef); rel += r if not s else []
    com['resource/vfx/CHARA/Vfx%sEfct.emb' % T], r = arquivo_efeitos(ef, sb); rel += r
    for n in sorted(sb.f):
        m = re.fullmatch(re.escape(c(B)) + r'\.(bba|fce|dem\d+)\.ema', n)
        if m and (m[1] != 'fce' or C['esq'] != 1): com[c(T) + '.%s.ema' % m[1]] = cena(sb.le(n), bs, D)
    rel += ['alcance %s, %s: %s' % x for x in alcance(com[c(T + '.ema')], com[c(T + '.fma')], com['resource/vfx/CHARA/Vfx%sEfct.emb' % T], B, D)]
    s, j, p, r = bancos(sb, bs, D); com.update(s); return com, j, p, rel + r

if __name__ == '__main__':
    sb, bs = (Cpk(os.path.join(p, 'resource.cpk')) for p in (JOGO, BRAVOS)); com, j, p, r = arquivos(sb, bs, sys.argv[1])
    assert not (set(com) | set(j)) & set(sb.f); print('\n'.join(x[:260] for x in r)); [print(k, len(d)) for m in (com, j, p) for k, d in m.items()]
    if sys.argv[2:]:
        for n, m in (('jp', {**com, **j}), ('br', {**com, **p})):
            for k, d in m.items(): q = os.path.join(sys.argv[2], n, *k.split('/')); assert not os.path.exists(q); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(d)
