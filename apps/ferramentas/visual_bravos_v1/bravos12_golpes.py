# -*- coding: utf-8 -*-
"""Os doze personagens da pasta arte/personagens que faltavam, vindos do Bravos (S103), vestindo lutadores do Batalha.
  python bravos12_golpes.py XXX [pasta nova]     converte, confere e, com a pasta, grava jp/ e br/
Reusa alma_golpes.py inteiro (esqueleto osso a osso, tempos, efeitos); aqui so' muda de onde os bytes vem: corpo, animacoes, golpes, efeitos e sons do Bravos,
voz do Alma (jp e br). O que e' de mao vem de bravos12_cfg/XXX.py. 'junta' costura num so' golpe os que o Bravos parte em pedacos (comeco, meio e fim)."""
import sys
_arg = list(sys.argv); sys.argv = ['x']
import statistics
from contextlib import contextmanager
import alma_golpes as ag
from alma_golpes import *
from poseidon_golpes import fma_le, fma_escreve, trilhas, monta_anim, curvas, ema_anims, ema_nos, ema_escreve

OSSOS_MEDIDA = 'RArm2 LArm2 RLeg2 LLeg2 RhandRot LhandRot RFoot LFoot'.split()
def carrega():
    r = {}; pasta = os.path.join(AQUI, 'bravos12_cfg')
    for a in sorted(os.listdir(pasta)):
        if a.endswith('.py'):
            ns = {}
            with open(os.path.join(pasta, a), encoding='utf-8') as f: exec(f.read(), ns)
            r[a[:-3].upper()] = {'ossos': [], 'troca': {}, 'anda': {}, 'corrente': {}, 'junta': {}, 'fica_base': (), 'escala': 1.0, 'esq': 1.0, 'vfx': a[:-3].upper(), **ns['CFG']}
    return r
CFG = carrega(); assert set(CFG) == set('AIA AIZ BIA HDR HPN IIO KRS KSA MNS ORF SON TNT'.split()), sorted(CFG)
assert not set(CFG) & set(ag.bg.CFG) and len({(C['base'], C['letra']) for C in [*CFG.values(), *ag.bg.CFG.values()]}) == len(CFG) + len(ag.bg.CFG)
ag.CFG.update(CFG); ag.bg.CFG.update(CFG); COMPLETO = {D for D, C in CFG.items() if C.get('VOZES')}
def tamanho(sb, bs, D):
    """a base no tamanho do personagem: a razao e' a mesma em todos os ossos dos membros"""
    C = CFG[D]; a, b = (c.le('resource/chara/%s/%s_00.emo' % (k, k)) for c, k in ((sb, C['base']), (bs, D))); L = lambda o, k: np.linalg.norm(np.array(no(o, esqueleto(o).index(k))[1][12:15]))
    r = [L(b, k) / L(a, k) for k in OSSOS_MEDIDA if L(a, k) > .01]; C['esq'] = statistics.median(r); assert max(r) / min(r) < 1.03, r

# ---- golpes partidos
def costura(em, B, partes):
    """partes = [(entrada do .fma, inicio, fim)] -> (animacao unica, eventos unicos)"""
    n, A = ema_nos(em), ema_anims(em); T, V, E, t0 = {}, [], {}, 0; durs = [b - a for _, a, b in partes]; total = sum(durs) + len(partes) - 1; P = []
    for i, a, b in partes: P.append((a, b, *trilhas(A[B[i][0][0] & 0xffff][2])))
    todas = sorted({(o, t, f & 3) for *_, L, _ in P for o, t, f, *_ in L}); s = u(em, 12)
    for k in todas:
        q0, y0 = [], []; t0 = 0; bd = None
        for (a, b, dur, L, W) in P:
            c = next((x for x in L if (x[0], x[1], x[2] & 3) == k), None); f4 = lambda i: struct.unpack('>f', W[i])[0]
            if c:
                _, _, f, ns, q, ix = c; bd = f; bits = 30 if f & 64 else 14; q = list(q) if dur <= 255 else list(struct.unpack('>%dH' % ns, q)); ent = [(i >> bits, i & (1 << bits) - 1) for i in ix]
                va = lambda t: float(np.interp(t, q, [f4(j) for _, j in ent])); pts = [(t, e) for t, e in zip(q, ent) if a <= t <= b]
                if not pts or pts[0][0] > a: pts.insert(0, (a, va(a)))
                if pts[-1][0] < b: pts.append((b, va(b)))
                for t, e in pts:
                    if isinstance(e, float): y0.append((0, len(V))); V.append(struct.pack('>f', e))
                    else: y0.append((e[0], len(V))); V += W[e[1]:e[1] + e[0] + 1]
                    q0.append(t0 + t - a)
            t0 += b - a + 1
        q = bytes(q0) if total <= 255 else struct.pack('>%dH' % len(q0), *q0); assert q0 == sorted(set(q0)) and q0[-1] <= total      # um pedaco que nao mexe o osso segura o valor do vizinho
        if q0[-1] < total: q0.append(total); y0.append((0, y0[-1][1])); q = bytes(q0) if total <= 255 else struct.pack('>%dH' % len(q0), *q0)
        if q0[0] > 0: q0.insert(0, 0); y0.insert(0, (0, y0[0][1])); q = bytes(q0) if total <= 255 else struct.pack('>%dH' % len(q0), *q0)
        T[k] = (k[0], k[1], bd, len(q0), q, y0)
    t0 = 0
    for i, a, b in partes:
        for t, R in B[i][1].items(): E.setdefault(t, []).extend(struct.pack('>H', t0 + Q(x) - a) + x[2:] for x in R if a <= Q(x) <= b)
        t0 += b - a + 1
    return monta_anim(total, [T[k] for k in todas], V), {t: sorted(R, key=Q) for t, R in E.items() if R}

class Fonte:
    """resource.cpk do Bravos com os golpes partidos ja' costurados e, no lugar dos sons do localize do Alma, os do Bravos"""
    def __init__(s, bs, al, D): s.bs, s.al, s.f, s.D, s.c = bs, al, bs.f, D, {}
    def le(s, n):
        if n in s.c: return s.c[n]
        if n.startswith('resource/sound/'): return (s.bs if n.endswith('_SE.acb') else s.al).le(n)
        J = CFG[s.D]['junta'] if s.D in CFG else {}
        if J and n in (ANIM(s.D, 'ema'), ANIM(s.D, 'fma')):
            em, fm = s.bs.le(ANIM(s.D, 'ema')), s.bs.le(ANIM(s.D, 'fma')); B = fma_le(fm, TAM_B); A = ema_anims(em); bl = [x for *_, x in A]; nm = [k for k, *_ in A]; N = list(B)
            for leva, partes in J.items():
                def faixa(i): w = B[i][0]; d = h(A[w[0] & 0xffff][2], 0); return i, 0 if w[2] == 0xffffffff else w[2] >> 16, d if w[3] == 0xffffffff else min(d, w[3] >> 16)
                k = nm.index(s.D + '_' + leva); x, E = costura(em, B, [p if isinstance(p, tuple) else faixa(p) for p in partes]); bl[k] = x + bytes(-len(x) % 4)
                N = [(w, E) if w[0] == 4 << 16 | k else (w, F) for w, F in N]
            s.c[ANIM(s.D, 'ema')] = reescreve(em, bl); s.c[ANIM(s.D, 'fma')] = fma_escreve(fm, N)
            assert fma_le(s.c[ANIM(s.D, 'fma')], TAM_B)[len(N) - 1][0][0] == N[-1][0][0]; return s.c[n]
        return s.bs.le(n)
def reescreve(orig, blocos):
    """ema_escreve() le o nome da animacao pela tabela do fim do arquivo, que nao muda"""
    r = ema_escreve(orig, blocos); assert [k for k, *_ in ema_anims(r)] == [k for k, *_ in ema_anims(orig)]; return r

# ---- o alma_golpes lendo Bravos
class EfeitosB(ag.Efeitos):
    def __init__(s, *a):
        super().__init__(*a); V = s.C['vfx']; n = len(emb(s.P[next(k for k in s.P if k.lower() == (V + 'Eme.ep.emb').lower())]))
        s.T = {k: [r for r in R if h(r, 66) or h(r, 70) < n] for k, R in s.T.items()}      # linha que aponta para efeito que o arquivo nem tem (Ichi, Atk_H00_S)
    def q67(s, k): return None                              # no Bravos as bandeiras da linha sao dele mesmo
class Formato: fma_le_alma = staticmethod(lambda d: fma_le(d, TAM_B)); emb_le = staticmethod(emb); vst_le_alma = staticmethod(lambda d: pe.linhas(d, 224))
@contextmanager
def bravos():
    novo = dict(af=Formato, Efeitos=EfeitosB, COMPLETO=ag.COMPLETO | set(CFG)); velho = {k: getattr(ag, k) for k in novo}; vars(ag).update(novo)
    try: yield
    finally: vars(ag).update(velho)

def corpo(D, o0, o1):
    """para montar.py"""
    sb, bs = (Cpk(os.path.join(p, 'resource.cpk')) for p in (JOGO, BRAVOS)); tamanho(sb, bs, D); return ag.corpo(D, o0, o1)

def arquivos(sb, bs, al, D):
    C = CFG[D]; tamanho(sb, bs, D); f = Fonte(bs, al, D)
    with bravos():
        if C['especiais']: return ag.arquivos(sb, f, f, D)
        # Shion: no Bravos ele e' o Mu com outras animacoes (os nomes sao MUU_*), os mesmos golpes, efeitos e sons
        B, T = C['base'], C['base'] + C['letra']; c = lambda x: 'resource/chara/%s/%s' % (B, x); com, rel = {}, []
        q = bs.le(ANIM(D, 'ema')); I = sb.le(ANIM(B, 'ema')); X = {k: x for k, _, x in ema_anims(q)}; ni, nq = ema_nos(I), ema_nos(q); A = ema_anims(I); bl, usa = [], []
        fora = lambda n: n not in ni or 'hair' in n.lower() or n.startswith(('SCD', 'VFX')); mapa = [None if fora(n) else ni.index(n) for n in nq]
        for k, _, x in A:
            y = X.get(k.replace(B + '_', D + '_', 1), X.get(k)); mesmo = y is not None and 0 <= h(y, 0) - h(x, 0) <= 1      # so' as de mesma duracao: o .fma continua o do Mu
            usa += [k] * mesmo; bl.append(refaz(y, mapa, 1.0) if mesmo else refaz(x, range(len(ni)), C['esq']))
        r = ema_escreve(I, bl); com[c(T + '.ema')] = ag.esqueleto_novo(r, u(r, 12), ni, ag.locais(bs.le('resource/chara/%s/%s_00.emo' % (D, D)), C), C['esq'], False)
        rel.append('animacoes do %s: %d de %d; o resto do %s: %s' % (D, len(usa), len(A), B, ' '.join(k[4:] for k, *_ in A if k not in usa))); assert len(usa) > len(A) // 2
        for n in sorted(sb.f):
            m = re.fullmatch(re.escape(c(B)) + r'\.(bba|fce|dem\d+)\.ema', n)
            if m: com[c(T) + '.%s.ema' % m[1]] = ag.cena(sb.le(n), f, D)
        C['som'] = {}; S = 'resource/sound/BT_%s_SE.acb' % D; f.c[S] = sb.le('resource/sound_sa/BT_%s_SE.acb' % B)
        velho, ag.banco = ag.banco, lambda a, w, fonte, m: (a, None, []) if not m and w is None else velho(a, w, fonte, m)
        try: s, j, p, r = ag.bancos(sb, f, f, D)
        finally: ag.banco = velho
        com.update(s); return com, j, p, rel + r

if __name__ == '__main__':
    D = _arg[1]; sb, bs = (Cpk(os.path.join(p, 'resource.cpk')) for p in (JOGO, BRAVOS)); al = Cpk(os.path.join(ALMA, 'localize.cpk')); com, j, p, r = arquivos(sb, bs, al, D)
    assert not (set(com) | set(j)) & set(sb.f); print('\n'.join(x[:260] for x in r)); [print(k, len(d)) for m in (com, j, p) for k, d in m.items()]
    if len(_arg) > 2:
        for n, m in (('jp', {**com, **j}), ('br', {**com, **p})):
            for k, d in m.items(): q = os.path.join(_arg[2], n, *k.split('/')); assert not os.path.exists(q); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(d)
