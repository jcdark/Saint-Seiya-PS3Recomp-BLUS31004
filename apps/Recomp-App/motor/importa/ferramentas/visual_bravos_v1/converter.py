# -*- coding: utf-8 -*-
"""Converte modelo, material e shaders do Bravos para o formato do Batalha. So devolve bytes; quem grava e' montar.py.
O esqueleto do Batalha sai intacto: golpes, animacoes, roupa e cabelo com fisica continuam os dele."""
import math, struct, zlib
from difflib import SequenceMatcher
from formatos import *

borda = lambda s: s.lower().startswith('edge')
# partes do Bravos sem o mesmo nome no Batalha: onde entram. O resto usa o nome mais parecido.
PARTES = {
    'SEY': {'SHARE_finger': 'polymsh', 'SHARE_body': 'SHARE_body1', 'CLOTH_skirt1': 'CLOTH_skirt'},
    'ARD': {'CLOTH_elbow': 'sphere8', 'CLOTH_knee': 'sphere9', 'CLOTH_upperleg': 'polymsh85', 'CLOTH_body': 'body23', 'CLOTH_head': 'polymsh90',
            'CLOTH_legs1': 'body24', 'CLOTH_arm': 'polymsh86', 'CLOTH_backhide': 'body25', 'CLOTH_arm1': 'polymsh87', 'CLOTH_frontwaist': 'alde_mae4',
            'CLOTH_legs': 'leg_cross2', 'CLOTH_upperarm': 'polymsh88', 'CLOTH_waist': 'polymsh91', 'CLOTH_shoes': 'body21', 'CLOTH_shoulder': 'polymsh94',
            'body_neck': 'polymsh95', 'body_arms': 'body22', 'body_leg': 'polymsh93'},
    'ATN': {'SHARE_arm': 'SHARE_arm1'}, 'IOR': {'PARTS_neck': 'PARTS_face'}, 'IOS': {'Arm': 'SHARE_body'}, 'JAB': {'SHARE_leg': 'SHARE_pants'},
    'JMN': {'face': 'polymsh', 'SHARE_body': 'polymsh', 'CLOTH_met': 'CLOTH_met1'}, 'KNN': {'PARTS_face': 'PARTS_neck', 'SHARE_body1': 'SHARE_body'},
    'MRN': {'CLOTH_helmet2': 'CLOTH_helmet', 'CLOTH_neck2': 'CLOTH_neck'},
    'MIR': {'PARTS_neck': 'PARTS_face', 'body': 'SHARE_body', 'arm': 'SHARE_body'}, 'ODN': {'Arm': 'SHARE_body'}, 'DTH': {'PARTS_neck': 'PARTS_face'},
    'SIT': {'SHARE_body': 'SHARE_body1', 'arm': 'SHARE_body1'}, 'SRE': {'PARTS_arm': 'SHARE_body'},
    'SRU': {'PARTS_neck': 'PARTS_face1', 'SHARE_leg1': 'SHARE_leg'},
    # Poseidon sobre o Aiolos. modelOPT e' o tridente: vai com as luvas, sempre visiveis (Hide_0 e Hide_1 sao o arco e a flecha, que somem).
    'PSD': {'modelOPT': 'CLOTH_globe', 'CLOTH_body': 'CLOTH_body2', 'CLOTH_met': 'CLOTH_helmet', 'CLOTH_waist_F': 'CLOTH_foots', 'CLOTH_waist_S': 'CLOTH_footsobj',
            'CLOTH_pat': 'CLOTH_shoulder1', 'CLOTH_arms': 'CLOTH_arms2', 'PARTS_neck': 'PARTS_face'},
    # Hades sobre o Aiolia, Atena sobre o Shaka. modelOPT e' a arma: vai com as luvas, sempre visiveis
    'HDS': {'modelOPT': 'CLOTH_globe', 'CLOTH_globe_2': 'CLOTH_globe', 'CLOTH_body_2': 'CLOTH_body', 'CLOTH_waist_B': 'CLOTH_waist', 'CLOTH_wings': 'CLOTH_body', 'PARTS_neck': 'PARTS_face'},
    'ATG': {'modelOPT': 'CLOTH_globe', 'CLOTH_wing': 'CLOTH_body'},
    # roupas comuns do Alma: chave com o traje, para nao mexer nas armaduras do mesmo codigo. Roupa vai com a pele, nunca em grupo de elmo ou armadura.
    'DSE_00': {'PARTS_body': 'SHARE_body1', 'PARTS_leg': 'SHARE_leg', 'PARTS_shoese': 'SHARE_leg', 'SHARE_hand': 'polymsh', 'SHARE_arm': 'polymsh'},
    'DSE_03': {'FACE_bandana': 'PARTS_hair1', 'PARTS_body': 'SHARE_body1', 'PARTS_belt': 'SHARE_body1', 'SHARE_body': 'SHARE_body1', 'PARTS_chest': 'SHARE_body1', 'SHARE_hand': 'polymsh', 'PARTS_shoes': 'SHARE_leg', 'PARTS_leg2': 'SHARE_leg', 'PARTS_leg3': 'SHARE_leg'},
    'DSR_00': {'PARTS_bodyneck': 'SHARE_body', 'PARTS_rope': 'SHARE_body', 'PARTS_chest': 'SHARE_body', 'PARTS_body': 'SHARE_body', 'PARTS_leg': 'SHARE_leg', 'PARTS_shoes': 'SHARE_leg'},
    'DHY_00': {'PARTS_shoes': 'SHARE_leg'},
    'DSY_00': {'PARTS_shoes': 'SHARE_leg'},
    'DIK_00': {'PARTS_shoes': 'SHARE_leg'},
    'DMU_00': {'SHARE_leg': 'SHARE_body', 'SHARE_skirt': 'SHARE_body', 'SHARE_skirt2': 'SHARE_body', 'SHARE_skirt3': 'SHARE_body', 'SHARE_west': 'SHARE_body', 'SHARE_body2': 'SHARE_body', 'SHARE_stole': 'SHARE_body', 'SHARE_boots': 'SHARE_body', 'SHARE_ribbon': 'SHARE_body'},
    'DKM_00': {'SHARE_hand': 'SHARE_finger', 'PARTS_shoes': 'SHARE_leg'},
    'DKN_00': {'PARTS_body': 'SHARE_body', 'PARTS_skirt': 'SHARE_body', 'PARTS_bodystring': 'SHARE_body', 'SHARE_arm': 'SHARE_body', 'PARTS_leg': 'SHARE_leg', 'PARTS_face': 'PARTS_neck'},
    'DIS_00': {'CLOTH_met': 'PARTS_hair'},
    'DIR_00': {'SHARE_hand': 'SHARE_finger', 'PARTS_neck': 'PARTS_face'},
    'DMR_01': {'SHARE_Utooth': 'SHARE_body', 'SHARE_Tongue': 'SHARE_body', 'SHARE_Dtooth': 'SHARE_body'},
    'DSN_00': {'PARTS_rope': 'PARTS_body', 'PARTS_rope2': 'PARTS_body', 'SHARE_legs2': 'SHARE_leg2'},
    'DSN_01': {'SHARE_Utooth': 'SHARE_body', 'SHARE_Tongue': 'SHARE_body', 'SHARE_Dtooth': 'SHARE_body', 'PARTS_rope': 'PARTS_body', 'PARTS_rope2': 'PARTS_body', 'SHARE_legs2': 'SHARE_leg2'},
    # os 9 de Asgard do Alma (alma_golpes.py): so' GRUPOS sem o mesmo nome na base e com destino ruim por
    # semelhanca (pele tem de ir a SHARE_*, arma a grupo sempre visivel); o resto sai do teste (relatorio por peca)
    'FNR': {}, 'SID': {},
    'BAD': {'SHARE_arm': 'SHARE_body'},
    'MIM': {'SHARE_arm': 'SHARE_body'},
    'HGN': {'CLOTH_leg': 'CLOTH_legs', 'SHARE_arm': 'SHARE_body'},
    'SFD': {'CLOTH_chest': 'CLOTH_body'},
    'TOR': {}, 'ALB': {},
    'HLD': {'SHARE_arm': 'SHARE_body', 'weapon': 'CLOTH_globe'},
    # os 12 do Bravos da S103: pele em grupo de pele, arma nas luvas (sempre visiveis), asas com a couraca
    'AIA': {'CLOTH_wing_a': 'CLOTH_wing1', 'CLOTH_wing_b': 'CLOTH_wing2', 'CLOTH_body_1': 'CLOTH_body', 'CLOTH_body_2': 'CLOTH_body', 'CLOTH_pat_a': 'CLOTH_pat', 'CLOTH_pat_b': 'CLOTH_pat', 'CLOTH_west': 'CLOTH_waist'},
    'AIZ': {'CLOTH_body': 'CLOTH_chest', 'CLOTH_shoulder': 'CLOTH_pat', 'CLOTH_waist': 'CLOTH_skirt', 'CLOTH_waist_F': 'CLOTH_buckle', 'CLOTH_wing': 'CLOTH_chest'},
    'BIA': {'CLOTH_arms': 'CLOTH_arm', 'CLOTH_helmet': 'CLOTH_body1', 'CLOTH_shoulders': 'CLOTH_pad', 'CLOTH_waist': 'CLOTH_skirt', 'CLOTH_waist_F': 'CLOTH_skirt', 'CLOTH_wing': 'CLOTH_back', 'PARTS_neck': 'PARTS_face'},
    'HDR': {'CLOTH_pat': 'CLOTH_pad', 'CLOTH_chest': 'CLOTH_body', 'CLOTH_wear': 'SHARE_body', 'CLOTH_shoulder': 'CLOTH_pad', 'CLOTH_met': 'CLOTH_body1', 'SHARE_arm': 'SHARE_body', 'PARTS_neck': 'PARTS_face', 'hair': 'PARTS_hair'},
    'HPN': {'CLOTH_body1': 'CLOTH_body', 'CLOTH_body_2': 'CLOTH_body', 'stopper': 'CLOTH_body', 'CLOTH_leg': 'CLOTH_legs', 'CLOTH_pad': 'CLOTH_shoulders', 'CLOTH_arm': 'CLOTH_arms', 'PARTS_neck': 'PARTS_face', **{'CLOTH_waist' + x: 'CLOTH_waist' for x in ('1', '2', '3', '4', '_FF')},
            **{'CLOTH_met' + x: 'CLOTH_helmet' for x in 'RCL'}, **{'CLOTH_wing' + x: 'CLOTH_body' for x in ('U', 'U1', 'U2', 'U3', 'U4', 'D', 'D1', 'D2')}},
    'IIO': {'CLOTH_arm': 'CLOTH_arms', 'CLOTH_back': 'CLOTH_body', 'CLOTH_elbow': 'CLOTH_arms', 'CLOTH_upper_arm': 'CLOTH_arms', 'CLOTH_knee': 'CLOTH_legs', 'CLOTH_leg': 'CLOTH_legs', 'CLOTH_leg1': 'CLOTH_legs', 'CLOTH_thigh': 'CLOTH_legs', 'CLOTH_shoulder': 'CLOTH_shoulders',
            'CLOTH_wing': 'CLOTH_body', 'CLOTH_head': 'CLOTH_helmet', 'CLOTH_head1': 'CLOTH_helmet', 'PARTS_neck': 'PARTS_face'},
    'KRS': {'modelOPT': 'CLOTH_globe', 'modelOPTedge': 'CLOTH_globe', 'CLOTH_pat': 'CLOTH_shoulders', 'CLOTH_leg': 'CLOTH_legs', 'CLOTH_chest': 'CLOTH_body', 'CLOTH_arm': 'CLOTH_arms', 'PARTS_neck': 'PARTS_face', **{'CLOTH_met' + x: 'CLOTH_helmet' for x in ('', '1', '2', '3', '4', '5')}},
    'KSA': {'CLOTH_arms': 'CLOTH_arm', 'CLOTH_met': 'CLOTH_body1', 'CLOTH_shoulders': 'CLOTH_pad', 'CLOTH_waist': 'CLOTH_skirt', 'CLOTH_waist_F': 'CLOTH_skirt', 'CLOTH_legs': 'CLOTH_leg', 'SHARE_arms': 'SHARE_body', 'PARTS_neck': 'PARTS_face'},
    'MNS': {'CLOTH_west': 'CLOTH_buckle', 'CLOTH_west_1': 'CLOTH_buckle', 'CLOTH_body_1': 'CLOTH_body', 'CLOTH_body_2': 'CLOTH_body', 'CLOTH_met': 'CLOTH_helmet', **{'CLOTH_pat' + x: 'CLOTH_body' for x in ('', '_1', '_2', '_3')}, **{'CLOTH_wing' + x: 'CLOTH_body' for x in ('', '_1', '_2', '_3', '_4')}},
    'ORF': {'modelOPT': 'CLOTH_globe', 'modelOPTedge': 'CLOTH_globe', 'CLOTH_arm': 'CLOTH_arms', 'CLOTH_shoulder': 'CLOTH_shoulders', 'CLOTH_leg': 'CLOTH_legs', 'SHARE_arm': 'SHARE_body', 'PARTS_neck': 'PARTS_face'},
    'SON': {},
    'TNT': {'CLOTH_body_1': 'CLOTH_body', 'CLOTH_west': 'CLOTH_waist', 'CLOTH_body_2': 'CLOTH_body', 'CLOTH_body_3': 'CLOTH_body', 'CLOTH_wings': 'CLOTH_body', 'CLOTH_leg': 'CLOTH_legs', 'CLOTH_pat': 'CLOTH_shoulders', 'CLOTH_arm': 'CLOTH_arms', 'CLOTH_west_B': 'CLOTH_waist', 'CLOTH_west_F_1': 'CLOTH_waist_F', 'CLOTH_west_F_2': 'CLOTH_waist_F',
            'PARTS_neck': 'PARTS_face', **{'CLOTH_met' + x: 'CLOTH_helmet' for x in ('', '1', '2')}}}
# ossos escolhidos a mao. O cabelo do Poseidon vai ate' a cintura e o do Aiolos para no ombro: a ponta segue o tronco, para nao balancar com a cabeca.
OSSOS = {'PSD': {'RWeapon1': 'RWeapon', **{'SCD_0%d_0%d_hair' % (i, j): 'Neck' if j == 1 else 'Chest' for i in range(3) for j in (1, 2, 3)}},
    'HDS': {'RWeapon': 'VFXBright_04', 'RScabbard': 'VFXBright_04', 'Weapon_Top': 'VFXBright_04', 'Weapon_Bottom': 'VFXBright_04', 'Weapon_Center': 'VFXBright_04'},
    'ATG': {'RWeapon': 'VFXBright_04', 'RWeapon1': 'VFXBright_04', 'Weapon_Top': 'VFXBright_04', 'LShield': 'VFXBright_00',
            **{a % p + s: p + 'Hanging' + s for p, s in [('B', ''), ('F', '')] + [(l, str(i)) for l in 'LR' for i in (1, 2, 3)] for a in ('SCDH_00_00_dress%sH', 'SCD_00_01_dress%sH')}},
    # os 9 de Asgard: so' o que o fallback por nome/nao-arma nao resolve. Osso do Alma -> osso da base que o corpo() virou
    'FNR': {'Mask_R': 'VFXBright_00', 'Mask_Reye': 'VFXBright_01', 'Mask_L': 'VFXBright_02', 'Mask_Leye': 'VFXBright_03'},
    'SID': {'RThumb_claw': 'VFXBright_04', 'RIndex_claw': 'VFXBright_03', 'RMiddle_claw': 'VFXBright_02', 'RRing_claw': 'VFXBright_01', 'RPinky_claw': 'VFXBright_00'},
    'BAD': {},
    'MIM': {},
    'HGN': {'Met_00': 'VFXBright_02', 'RThumb_craw': 'VFXBright_01', 'RIndex_craw': 'VFXBright_04', 'RMiddle_craw': 'VFXBright_03', 'RRing_craw': 'VFXBright_00'},
    'SFD': {},
    'TOR': {}, 'ALB': {},
    'HLD': {'RWeapon': 'VFXBright_03', 'Weapon_Top': 'VFXBright_03', 'Crown': 'VFXBright_01', 'Ring': 'VFXBright_00'},
    'AIA': {l + 'Wing' + i: 'Chest' for l in 'LR' for i in ('', *'123456')}, 'TNT': {'%s_belt%s' % (a, b): 'Chest' for a in ('SCDH_00_00', 'SCD_00_01') for b in ('left', 'right')},
    'HPN': {'%s_%s' % (a, b): 'Chest' for a in ('SCDH_00_00', 'SCD_00_01', 'SCD_00_02') for b in ['beltleft', 'beltright', 'BackWing', 'BackLWing', 'BackLWing1', 'BackRWing2', 'BackRWing3'] + ['Wing%s%s' % (l, i) for l in ('Left', 'Right') for i in ('', 1, 2, 3, 4)]},      # as seis asas nao balancam
    'KRS': {'RWeapon': 'VFXBright_04', 'RWeapon1': 'VFXBright_04', 'Weapon_Top': 'VFXBright_04', 'Weapon_Center': 'VFXBright_04', 'Weapon_Bottom': 'VFXBright_04'},
    'ORF': {'LWeapon': 'VFXBright_00'}}
ESCALA = {'PSD': 1.06, 'SFD': 0.738}       # SFD: do tamanho do Seiya (0,535 / 0,725 no osso da cabeca), ordem do dono; no Alma ele e' 35% maior. PSD: o corpo do Aiolos e' o do Poseidon 6% maior, em todos os ossos

def escalado(b, e):
    """o mesmo modelo com vertices e ossos multiplicados por e"""
    r = bytearray(b); f = lambda p: struct.pack_into('>3f', r, p, *(x * e for x in struct.unpack_from('>3f', b, p)))
    for i in range(len(esqueleto(b))): f(u(b, 16) + 0x40 + 0x50 * i + 16 + 48)
    for m in {m for _, _, v in grupos(b) for _, ms in v.values() for m in ms}:
        for i in range(h(b, m + 16)): f(m + u(b, m + 20) + i * h(b, m + 18))
    return bytes(r)

def nomes_mat(ref):
    """-> funcao que da' o nome do material do Bravos na grafia do Batalha (no_fight x nofight; EDGE e edge viram 'edge')"""
    igual = {n.lower().replace('_', ''): n for n in ref}
    return lambda s: s.lower() if borda(s) else s if s in ref else igual.get(s.lower().replace('_', ''), s.lower())   # o Bravos mistura Tongue e tongue

def corpo_da_borda(g):
    """nome da peca que o contorno acompanha; None = rosto"""
    if g.lower() == 'edge' or g.upper().startswith('EDGE_FACE') or g.startswith('FACE_'): return None
    m = re.fullmatch(r'Hidemodeledge_(\d+)', g)
    return 'Hide_' + m[1] if m else g[5:] if borda(g) else g[:-4] if g.endswith('edge') else g

def destino(nome, alvos, livres, fixo):
    if nome in fixo and fixo[nome] in alvos: return fixo[nome]
    if nome in alvos: return nome
    ve = lambda s: sorted(x for x in s if not x.startswith(('Hide_', 'modelOPT')))      # o jogo mostra e esconde estas pelo nome
    return max(ve(livres) or ve(alvos), key=lambda x: SequenceMatcher(None, nome.lower(), x.lower()).ratio())

def mundo(b):
    """posicao de repouso de cada osso"""
    W = {}
    def w(i):
        if i not in W:
            p, m = no(b, i); m = [m[4 * r:4 * r + 4] for r in range(4)]
            W[i] = m if p < 0 else [[sum(m[r][k] * w(p)[k][c] for k in range(4)) for c in range(4)] for r in range(4)]
        return W[i]
    return [w(i)[3][:3] for i in range(len(esqueleto(b)))]

fisica = lambda n: n.startswith(('SCD', 'Skirt'))
def de_fora(sb, g, k, vaga):
    """o que o Batalha nao tem onde por: expressao de rosto a mais (Marin e Shaina usam mascara) e peca Hide_, que so' aparece em cena"""
    G = grupos(sb); c = corpo_da_borda(g) or ''
    if g.startswith('modelOPT') and vaga: return True        # Hades: a vaga 0 e' a espada na mao; a 1, guardada
    if k == 17: return (5 if g.startswith('FACE_dmg_open') else vaga) not in next((v for _, q, v in G if q == 17), {vaga: 0})
    return c.startswith('Hide_') and c not in {x for x, _, _ in G}

def liga_ossos(sb, bs, mao={}):
    """osso do Bravos -> osso do Batalha. Mesmo nome; pano e cabelo com outro repouso vao ao osso de pano mais perto; o resto, ao pai."""
    na, nb = esqueleto(sb), esqueleto(bs); idx = {n: i for i, n in enumerate(na)}; A, B = mundo(sb), mundo(bs)
    usa = {o for _, _, v in grupos(sb) for _, ms in v.values() for m in ms for t in tiras(sb, m) for o in t[3]}
    saia = [i for i, n in enumerate(na) if 'dress' in n and n.startswith(('SCDH', 'SCD_'))]
    pano = [i for i in usa if fisica(na[i]) and i not in saia]; mapa = {}
    for i, n in enumerate(nb):
        if n in mao: mapa[i] = idx[mao[n]]; continue
        perto, limite = (saia, .3) if n.startswith('Skirt') else (pano, .12)
        if fisica(n) and perto and not (n in idx and math.dist(A[idx[n]], B[i]) < .03):
            j = min(perto, key=lambda p: math.dist(A[p], B[i]))
            if math.dist(A[j], B[i]) < limite: mapa[i] = j; continue
        j = i
        while nb[j] not in idx and no(bs, j)[0] >= 0: j = no(bs, j)[0]
        mapa[i] = idx.get(nb[j], 0)
    return mapa

def tangente(n):
    """O modelo do Bravos nao guarda tangente nas partes TOON, que nao a usam. Vai uma perpendicular 'a normal."""
    a = (0., 1., 0.) if abs(n[1]) < .9 else (1., 0., 0.)
    t = (a[1]*n[2]-a[2]*n[1], a[2]*n[0]-a[0]*n[2], a[0]*n[1]-a[1]*n[0]); m = math.sqrt(sum(x*x for x in t)) or 1.
    return struct.pack('>3f', *(x / m for x in t))

def submodelo(b, m, mapa, mat_nome, vazio=False):
    """-> (bytes sem os vertices, vertices de 64 bytes)"""
    fl, st, nv = h(b, m), h(b, m + 18), h(b, m + 16); v0 = m + u(b, m + 20); T = tiras(b, m)
    assert (fl, st) in ((0x2c7, 64), (0x247, 52)), 'vertice desconhecido %x/%d' % (fl, st)
    fim = max(p + 54 + 2 * len(ix) + 2 * len(os_) for p, _, ix, os_ in T); s = bytearray(b[m:fim])
    for p, mat, ix, os_ in T:
        q = p - m; assert max(ix) < nv
        if vazio: struct.pack_into('>%dH' % len(ix), s, q + 54, *(ix[0],) * len(ix))      # triangulos sem area: a peca existe e nao aparece
        s[q + 22:q + 54] = mat_nome(mat).encode().ljust(32, b'\0')
        struct.pack_into('>%dH' % len(os_), s, q + 54 + 2 * len(ix), *(mapa[o] for o in os_))
    v = b[v0:v0 + nv * st]
    if st == 52:
        v = b''.join(v[i:i + 32] + tangente(struct.unpack_from('>3f', v, i + 12)) + v[i + 32:i + 52] for i in range(0, len(v), 52))
    struct.pack_into('>H', s, 0, 0x2c7); struct.pack_into('>H', s, 18, 64)
    return s, v

def desloca(sb, v):
    """Algumas pecas do Batalha tem escala e posicao no no' da malha; no Bravos isso ja' vem nos vertices. -> funcao que desfaz, ou None"""
    p, m = no(sb, next(iter(v.values()))[0]); e, d = (m[0], m[5], m[10]), m[12:15]
    if all(abs(x - (i % 5 == 0)) < 1e-4 for i, x in enumerate(m)): return None
    assert no(sb, p)[0] < 0 and all(abs(m[i]) < 1e-4 for i in (1, 2, 4, 6, 8, 9)), 'no da malha com rotacao'
    return lambda x: struct.pack('>3f', *((c - k) / f for c, k, f in zip(struct.unpack('>3f', x), d, e)))

def grava_emo(sb, cont, nmat):
    """cont = {grupo: {vaga: [(submodelo sem vertices, vertices de 64 bytes)]}}, todos os grupos e vagas de sb; o esqueleto e' o de sb"""
    Gs = grupos(sb)
    out = bytearray(0x28 + 4 * len(Gs)); fx = []; vert = bytearray()
    for i, (g, k, v) in enumerate(Gs):
        assert set(cont[g]) <= set(v) and cont[g], 'grupo %s: vagas %s x %s' % (g, sorted(cont[g]), sorted(v))
        out += bytes(al(len(out)) - len(out)); a = len(out); struct.pack_into('>I', out, 0x28 + 4 * i, a - 0x20)
        out += struct.pack('>HH', k, 0) + bytes(4 * k)
        for vaga in sorted(cont[g], key=lambda x: v[x][1][0]):   # mesma ordem em disco do original
            ms = cont[g][vaga]; out += bytes(al(len(out) - a) - (len(out) - a)); e = len(out)
            struct.pack_into('>I', out, a + 4 + 4 * vaga, e - a)
            out += b'#EMG' + struct.pack('>HH', v[vaga][0], len(ms)) + bytes(4 * len(ms))
            for q, (s, vv) in enumerate(ms):
                out += bytes(al(len(out) - e) - (len(out) - e)); m = len(out); struct.pack_into('>I', out, e + 8 + 4 * q, m - e)
                out += s; fx.append((m, len(vert))); vert += vv
    out += bytes(al(len(out)) - len(out)); t = len(out); struct.pack_into('>I', out, 0x24, t - 0x20); out += bytes(4 * len(Gs))
    for i, g in enumerate(x for x, _, _ in Gs): struct.pack_into('>I', out, t + 4 * i, len(out) - 0x20); out += g.encode() + b'\0'
    out += bytes(al(len(out), 256) - len(out)); esq = len(out); s0, v0 = u(sb, 16), u(sb, 20); out += sb[s0:v0]; vb = len(out)
    for m, p in fx: struct.pack_into('>I', out, m + 20, vb + p - m)
    out += vert; out += bytes(al(len(out)) - len(out)); out[:0x20] = sb[:0x20]; struct.pack_into('>II', out, 16, esq, vb); struct.pack_into('>HH', out, 0x20, len(Gs), nmat)
    return bytes(out)

def emo(sb, bs, nmat, mat_nome, fixo=(), mao={}):
    """Modelo do Bravos sobre os grupos e o esqueleto do Batalha -> (bytes, ligacao dos ossos, relatorio)"""
    fixo = dict(fixo); Gs, Gb = grupos(sb), grupos(bs); na, nb = esqueleto(sb), esqueleto(bs); mapa = liga_ossos(sb, bs, mao)
    usados = {o for _, _, v in Gb for _, ms in v.values() for m in ms for t in tiras(bs, m) for o in t[3]}
    alvos = [g for g, _, _ in Gs]; livres = set(alvos) - {g for g, _, _ in Gb}; rel = []; cont = {g: {} for g in alvos}; onde = {}
    rosto = next((g for g, k, _ in Gs if k == 17), None); vagas = {g: set(v) for g, _, v in Gs}
    desf = {g: desloca(sb, v) for g, _, v in Gs}; vno = {g: next(iter(v.values()))[0] for g, _, v in Gs}; rel += ['%s: escala do no desfeita' % g for g in desf if desf[g]]
    eh = lambda v: all(borda(t[1]) for _, ms in v.values() for m in ms for t in tiras(bs, m))
    for so_borda in (False, True):             # o corpo primeiro: a borda entra no mesmo grupo e some junto com ele
        for g, k, v in Gb:
            if eh(v) != so_borda: continue
            base = corpo_da_borda(g) if so_borda else g
            if k != 17 and de_fora(sb, g, k, 0): rel.append(g + ': so aparece em cena, de fora'); continue
            if k == 17: base = base or 'face'
            if base is None: d = rosto or onde['face']
            elif base == 'face' or k == 17: d = rosto or destino('face', alvos, livres, fixo)
            else: d = onde[base] if base in onde else destino(base, alvos, livres, fixo)
            if not so_borda: onde[g] = d; livres.discard(d)
            if base != d: rel.append('%s -> %s' % (g, d))
            for vaga, (nd, ms) in v.items():
                x = int(g.startswith('FACE_dmg_open')) * 5 or vaga
                if x not in vagas[d] or de_fora(sb, g, k, x): rel.append('%s: vaga %d sem par, de fora' % (g, x)); continue     # a conferencia ja' exclui as de_fora: a colocacao tem de excluir as mesmas
                S = [submodelo(bs, m, mapa, mat_nome) for m in ms]; f = desf[d]
                if f and not all(abs(p - q) < 1e-4 for p, q in zip(no(bs, nd)[1], no(sb, vno[d])[1])): S = [(a, b''.join(f(w[i:i + 12]) + w[i + 12:i + 64] for i in range(0, len(w), 64))) for a, w in S]
                cont[d].setdefault(x, []).extend(S)
    for g, _, v in Gs:                         # peca que so' o Batalha tem: fica, sem desenhar
        for x in set(v) - set(cont[g]):
            cont[g][x] = [submodelo(sb, m, range(len(na)), str, True) for m in v[x][1]]; rel.append('%s[%d] vazia' % (g, x))
    trocados = sorted('%s=%s' % (nb[o], na[mapa[o]]) for o in usados if nb[o] != na[mapa[o]])
    out = grava_emo(sb, cont, nmat)
    if trocados: rel.append('%d ossos religados: ' % len(trocados) + ', '.join(trocados))
    return out, mapa, rel

def emm(sb, bs, mat_nome):
    """Materiais do Bravos na ordem do Batalha, porque animacao de material pode usar a posicao -> (bytes, tecnicas, relatorio)"""
    M = {}
    for n, t, m in materiais(bs): M.setdefault(mat_nome(n), (t, mat_nome(n).encode().ljust(32, b'\0') + m[32:]))
    ordem = [n for n, _, _ in materiais(sb)]; falta = [n for n in ordem if n not in M]
    velho = {n: (t, m) for n, t, m in materiais(sb)}
    for n in falta: M[n] = velho[n]                       # guarda a posicao; nenhuma parte nova usa
    L = [(n,) + M[n] for n in ordem] + [(n,) + M[n] for n in M if n not in ordem]
    cab = bytearray(sb[:16] + struct.pack('>HH', len(L), 0)); p = al(20 + 4 * len(L), 4)
    for _, _, m in L: cab += struct.pack('>I', p - 16); p += len(m)
    return bytes(cab) + b''.join(m for _, _, m in L), {t for _, t, _ in L}, falta

def grava_emb(b, itens):
    """Refaz um EMB de shaders; com os itens originais sai identico (ver autoteste em montar.py)."""
    n = len(itens); nt = 32 + 8 * n; p = al(nt + 4 * n, 64); assert u(b, 24) == 32
    tab, dados, nomes, pn = b'', bytearray(), bytearray(), []
    for i, (_, x) in enumerate(itens):
        tab += struct.pack('>II', p + len(dados) - (32 + 8 * i), len(x)); dados += x + bytes(al(len(x), 64) - len(x))
    for k, _ in itens: pn.append(p + len(dados) + len(nomes)); nomes += k.encode('latin1') + b'\0'
    r = b[:12] + struct.pack('>I', n) + b[16:24] + struct.pack('>II', 32, nt) + tab + struct.pack('>%dI' % n, *pn)
    return r + bytes(p - len(r)) + bytes(dados) + bytes(nomes)

def grava_sds(b, itens):
    p = 20 + 4 * len(itens); r = bytearray(b[:20]); struct.pack_into('>I', r, 12, len(itens))
    for x in itens: r += struct.pack('>I', p); p += len(x)
    return bytes(r) + b''.join(itens)

def grava_emz(r):
    c = zlib.compressobj(9, zlib.DEFLATED, -15); d = c.compress(r) + c.flush()
    return b'#EMZ' + struct.pack('<III', zlib.crc32(r), len(r), 16) + d
