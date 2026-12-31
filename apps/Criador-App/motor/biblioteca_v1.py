# -*- coding: utf-8 -*-
"""Motor do criador de personagens: lê modelos, animações e efeitos do jogo e encaixa a animação de um lutador no corpo de outro.
Só lê os pacotes do jogo; não grava nada neles."""
import glob, io, json, os, re, struct, sys, unicodedata, zipfile
import numpy as np
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
sys.path.insert(0, RAIZ + '/ferramentas/visual_bravos_v1'); sys.dont_write_bytecode = True
_a, sys.argv = sys.argv, ['x']                              # os scripts antigos leem sys.argv ao serem importados
import montar as M, poseidon_efeitos as pe
from formatos import esqueleto, no, emb, u, h
from poseidon_golpes import ema_nos, ema_anims, curvas, fma_le, TAM
from alcance_teste_v2 import ossos
sys.argv = _a

DISCO = M.Cpk(M.JOGO + '/resource.cpk'); PACOTE = M.Cpk(RAIZ + '/visuais/preparo_tenma/todos/patch_data.cpk')
ARTE = RAIZ + '/arte/modelos_externos'; SALVOS = RAIZ + '/Criador-App/personagens'
NOMES = dict(SEY='Seiya', SRU='Shiryu', HYG='Hyoga', SYN='Shun', IKI='Ikki', MRN='Marin', SNA='Shina', JAB='Jabu', MUU='Mu', ARD='Aldebaran', SGA='Saga', KNN='Kanon', DTH='Máscara da Morte',
    IOR='Aiolia', SHK='Shaka', DOK='Dohko', MIR='Miro', IOS='Aiolos', SRA='Shura', KMU='Camus', AFR='Afrodite', RDA='Radamanthys', SRE='Sorento', JMN='Gêmeos (JMN)', SIT='Seiya de Sagitário', ODN='Seiya de Odin',
    IOSp='Poseidon', IORp='Hades', SHKp='Atena', IOSr='Alberich', HYGp='Bado', DTHp='Fenrir', SHKe='Hagen', AFRp='Hilda', SYNp='Mime', IKIp='Siegfried', MUUp='Shido', IOSt='Thor', IORv='Aiacos', HYGq='Isaak',
    IORw='Bian', IORx='Ichi', IORy='Kasa', IORq='Krishna', IORr='Hypnos', IORs='Thanatos', IORt='Io', IORu='Orfeu', SYNq='Minos', MUUq='Shion', MUUx='Misty', MUUy='Lagarto Negro',
    BSE='Pégaso Negro', BSR='Dragão Negro', BHY='Cisne Negro', BSY='Andrômeda Negro', BIK='Fênix Negro', BMR='Águia Negra', BSN='Cobra Negra', CSO='Cassius')
CATEGORIA = dict(BAS='Movimento', ATK='Ataque', GRD='Defesa e dano', SPA='Especial', EXA='Especial extra')
curto = lambda n: n[4:]                                     # SEY_ATK_L00 -> ATK_L00

class Origem:
    """um lutador do jogo de onde se tiram animações e efeitos"""
    def __init__(s, cod, cpk):
        s.cod, s.cpk = cod, cpk; s.base = cod[:3]; b = s.b = cpk.le('resource/chara/%s/%s.ema' % (s.base, cod)); s.nos = ema_nos(b); s.anims = {curto(n): x for n, _, x in ema_anims(b)}
        s.ordem = [curto(n) for n, _, _ in ema_anims(b)]; e = u(b, 12)
        s.pai = [struct.unpack_from('>h', b, e + 0x40 + 0x50 * i)[0] for i in range(len(s.nos))]
        s.local = {k: np.array(struct.unpack_from('>16f', b, e + 0x50 + 0x50 * i), float).reshape(4, 4) for i, k in enumerate(s.nos)}
        s.perna = perna(s.nos, s.pai, s.local); s._ef = None
    def efeitos(s, anim):
        """-> [{quadro, nome, osso, tipo}] que o golpe solta"""
        if s._ef is None:
            s._ef = {}; N = s.cod; num = {}; tem = lambda v, *a: s.cpk.le(v % a) if v % a in s.cpk.f else DISCO.le(v % (*a[:-1], s.base))      # sem arquivo próprio o jogo usa o da base (Shion)
            P = dict(emb(tem('resource/vfx/CHARA/Vfx%sEfct.emb', N))); k = s.base + 'Param.emb'
            if k not in P: return []                        # Cassius do modo História: sem tabela de efeitos
            P = dict(emb(P[k]))
            nome = lambda r, n: r[:n].split(b'\0')[0].decode('latin1'); os_ = OSSOS(); osso = lambda i: os_[i] if 0 <= i < len(os_) else 'Waist'
            for r in pe.linhas(P[s.base + '.vpm'], 128): num.setdefault(h(r, 76), []).append((nome(r, 16), osso(u(r, 96)), {0: 'partícula', 1: 'modelo', 3: 'rastro'}.get(h(r, 66), 'efeito')))
            for r in pe.linhas(P[s.base + '.vst'], 224):
                for p in {h(r, 20), h(r, 22)} - {0xffff}: num.setdefault(p, []).append((nome(r, 16), osso(u(r, 24)), 'projétil'))
            for w, E in fma_le(tem('resource/chara/%s/%s.fma', s.base, N), TAM):
                if w[0] >> 16 != 4 or (w[0] & 0xffff) >= len(s.ordem): continue
                for x in E.get(2, []):
                    if x[2] and x[3] == 1:
                        for t in num.get(h(x, 8), []): s._ef.setdefault(s.ordem[w[0] & 0xffff], set()).add((h(x, 0), *t))
        return [dict(quadro=q, nome=n, osso=o, tipo=t) for q, n, o, t in sorted(s._ef.get(anim, ()))]

_os = []
def OSSOS():
    if not _os: _os.extend(ossos())
    return _os
def mundo(nos, pai, local):
    W = {}
    def w(i):
        if i not in W: m = local[nos[i]]; W[i] = m if pai[i] < 0 else m @ w(pai[i])
        return W[i]
    return [w(i) for i in range(len(nos))]
def perna(nos, pai, local):
    """comprimento da perna (coxa + canela): não depende da pose, então serve para comparar corpos"""
    W = mundo(nos, pai, local); p = lambda k: W[nos.index(k)][3, :3]; return float(np.linalg.norm(p('RKnee') - p('RFoot')) + np.linalg.norm(p('RKnee') - p('RLeg1')))

_org = {}
def origem(cod):
    if cod not in _org:
        if not re.fullmatch(r'[A-Z]{3}[a-z]?', cod): raise KeyError(cod)
        _org[cod] = Origem(cod, DISCO if 'resource/chara/%s/%s.ema' % (cod[:3], cod) in DISCO.f else PACOTE)
    return _org[cod]
def lutadores():
    r = []
    for c in (DISCO, PACOTE):
        for n in c.f:
            m = re.fullmatch(r'resource/chara/(\w{3})/(\w{3}[a-z]?)\.ema', n)
            if m and m[2] in NOMES and m[2] not in r: r.append(m[2])
    return r
def indice():
    """animações de todos, sem as repetidas (muito personagem importado conserva as da base) -> [{l, a, q}]"""
    import hashlib; visto = set(); r = []
    for c in lutadores():
        o = origem(c)
        for a in o.ordem:
            x = o.anims[a]; k = hashlib.sha1(x[:12] + x[16:]).digest() + a.encode()
            if k in visto or a[:3] not in CATEGORIA: continue
            visto.add(k); r.append(dict(l=c, a=a, q=h(x, 0)))
    return r

def primeiros():
    """lutador -> {família: primeiro número}. O Seiya numera os golpes de 01 em diante e quase todos os outros de 00: o golpe 1 de um é o golpe 0 do outro"""
    r = {}
    for c in lutadores():
        for a in origem(c).ordem:
            if m := re.match(r'ATK_(J?D?[LH])(\d+)', a): f = r.setdefault(c, {}); f[m[1]] = min(f.get(m[1], 99), int(m[2]))
    return r

class Modelo:
    """modelo já convertido (malha.npz + .emo): guarda os bytes para irem dentro do .cosmo"""
    def __init__(s, arq):
        s.arq = arq; z = np.load(io.BytesIO(arq['malha.npz'])); s.P, s.W, s.T, s.uv, s.tex = (z[k] for k in ('P', 'W', 'T', 'uv', 'tex')); s.emo_nome = next(n for n in arq if n.endswith('.emo')); o = arq[s.emo_nome]
        s.base = s.emo_nome[:3]; s.nos = esqueleto(o); g = [no(o, i) for i in range(len(s.nos))]; s.pai = [p for p, _ in g]; s.emo_local = {k: np.array(m, float).reshape(4, 4) for k, (_, m) in zip(s.nos, g)}
        s.R0 = np.array(mundo(s.nos, s.pai, s.emo_local)); s.inv = np.linalg.inv(s.R0); s.cache = {}
        b = origem(s.base); s.local = {k: b.local.get(k, m) for k, m in s.emo_local.items()}; s.na_base = set(b.nos)      # o repouso das pernas no .ema não é o do .emo
        s.perna = b.perna
    def malha(s):
        """-> bytes: por canto de triângulo, posição 3, uv 2, ossos 4, pesos 4 (float32)"""
        i4 = np.argsort(-s.W, 1)[:, :4]; w4 = np.take_along_axis(s.W, i4, 1); w4 = w4 / w4.sum(1, keepdims=True); c = s.T.reshape(-1)
        return np.concatenate([s.P[c], s.uv.reshape(-1, 2), i4[c], w4[c]], 1).astype('<f4').tobytes()
    def linhas_ossos(s):
        ok = lambda k: not re.match(r'Face|VFX|SCD|Export|HEN|chain', k) and 'hair' not in k.lower() and not re.search('Dir$|Weapon', k); r = []
        for i, k in enumerate(s.nos):
            p = s.pai[i]
            if ok(k) and p >= 0 and ok(s.nos[p]) and s.nos[p] != 'TRS': r.append((p, i))
        return r

    def encaixa(s, cod, anim):
        """animação `anim` do lutador `cod` neste corpo -> (quadros, matrizes [quadro, osso, 3, 4] prontas para a malha).
        Giro: o da origem. Posição: o repouso DESTE corpo mais o deslocamento da origem, na proporção das pernas."""
        ch = cod, anim
        if ch in s.cache: return s.cache[ch]
        o = origem(cod); dur, R = curvas(o.anims[anim], o.nos); n = dur + 1; t = np.arange(n); f = s.perna / o.perna
        def valor(k): q, V, _ = R[k]; q = list(q) if dur <= 255 else struct.unpack('>%dH' % (len(q) // 2), q); return np.interp(t, q, [v[0] for v in V])
        W = [None] * len(s.nos)
        def w(i):
            if W[i] is not None: return W[i]
            k = s.nos[i]; m = np.repeat(s.local[k][None], n, 0)
            if any((k, 1, e) in R for e in range(3)):
                a, b, c = [np.radians(valor((k, 1, e))) if (k, 1, e) in R else np.zeros(n) for e in range(3)]; A, B, C = np.cos(a), np.cos(b), np.cos(c); a, b, c = np.sin(a), np.sin(b), np.sin(c)
                m[:, 0, 0], m[:, 0, 1], m[:, 0, 2] = B * C, B * c, -b
                m[:, 1, 0], m[:, 1, 1], m[:, 1, 2] = a * b * C - A * c, a * b * c + A * C, a * B
                m[:, 2, 0], m[:, 2, 1], m[:, 2, 2] = A * b * C + a * c, A * b * c - a * C, A * B
            if k != 'TRS':                                  # o avanço está na TRS e de novo na Waist
                for e in range(3):
                    if (k, 0, e) in R: m[:, 3, e] = s.local[k][3, e] + (valor((k, 0, e)) - o.local[k][3, e]) * f
            W[i] = m if s.pai[i] < 0 else m @ w(s.pai[i]); return W[i]
        S = np.stack([s.inv[i] @ w(i) for i in range(len(s.nos))], 1)
        s.cache[ch] = dur, S[..., :3].transpose(0, 1, 3, 2); return s.cache[ch]

def modelos():
    """nome -> pasta da conversão mais nova"""
    r = {}
    for d in glob.glob(ARTE + '/*/convertido_v*/malha.npz'):
        p = os.path.dirname(d); n = os.path.basename(os.path.dirname(p)); v = int(p.rsplit('_v', 1)[1])
        if n not in r or v > r[n][0]: r[n] = v, p
    return {k: v[1] for k, v in sorted(r.items())}
def abre_modelo(nome):
    p = modelos()[nome]; return Modelo({os.path.basename(f): open(f, 'rb').read() for f in glob.glob(p + '/*') if f.endswith(('.npz', '.emo', '.emm', '.emb'))})

def salva(modelo, ficha, retrato=None, pasta=SALVOS):
    """grava NOME.cosmo (zip) sempre com nome novo -> caminho"""
    n = unicodedata.normalize('NFKD', ficha['nome']).encode('ascii', 'ignore').decode(); n = re.sub(r'\W+', '_', n).strip('_')
    if not n: raise ValueError('dê um nome ao personagem')
    os.makedirs(pasta, exist_ok=True); v = 1
    while True:
        c = '%s/%s_v%d.cosmo' % (pasta, n, v)
        try: f = open(c, 'xb'); break
        except FileExistsError: v += 1
    with f, zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('personagem.json', json.dumps({**ficha, 'formato': 1}, ensure_ascii=False, indent=1))
        for k, b in modelo.arq.items(): z.writestr('modelo/' + k, b)
        if retrato: z.writestr('retrato.png', retrato)
    return c
def abre(caminho):
    """-> (Modelo, ficha, retrato ou None)"""
    with zipfile.ZipFile(caminho) as z:
        f = json.loads(z.read('personagem.json'))
        if f.get('formato') != 1: raise ValueError('arquivo de outra versão do aplicativo')
        return Modelo({n[7:]: z.read(n) for n in z.namelist() if n.startswith('modelo/')}), f, z.read('retrato.png') if 'retrato.png' in z.namelist() else None
