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
from poseidon_golpes import ema_nos, ema_anims, curvas, fma_le, TAM, TAM_B
import alma_formato_v1 as AF
from alcance_teste_v2 import ossos
sys.argv = _a

# o jogo de onde tudo sai: a pasta escolhida na tela (jogo_v1); sem ela, as cópias de trabalho do projeto
import jogo_v1 as J
JOGO = None; DISCO = PACOTE = None; ARQS = []
def usa_jogo(pasta):
    """passa a ler desta pasta do jogo (None = cópias de trabalho)"""
    global JOGO, DISCO, PACOTE, ARQS
    if pasta: n = J.Jogo(pasta); d, p, a = n.disco, n.pacote, [n.pasta + J.DISCO, n.pasta + J.PACOTE]
    else: a = [M.JOGO + '/resource.cpk', RAIZ + '/visuais/preparo_tenma/todos/patch_data.cpk']; n, d, p = None, M.Cpk(a[0]), M.Cpk(a[1])
    JOGO, DISCO, PACOTE, ARQS = n, d, p, a; globals().get('_org', {}).clear(); globals().get('_ind', []).clear(); globals().get('_os', []).clear()
usa_jogo(J.atual())
ARTE = RAIZ + '/arte/modelos_externos'; SALVOS = RAIZ + '/Criador-App/personagens'
NOMES = dict(SEY='Seiya', SRU='Shiryu', HYG='Hyoga', SYN='Shun', IKI='Ikki', MRN='Marin', SNA='Shina', JAB='Jabu', MUU='Mu', ARD='Aldebaran', SGA='Saga', KNN='Kanon', DTH='Máscara da Morte',
    IOR='Aiolia', SHK='Shaka', DOK='Dohko', MIR='Miro', IOS='Aiolos', SRA='Shura', KMU='Camus', AFR='Afrodite', RDA='Radamanthys', SRE='Sorento', JMN='Gêmeos (JMN)', SIT='Seiya de Sagitário', ODN='Seiya de Odin',
    IOSp='Poseidon', IORp='Hades', SHKp='Atena', IOSr='Alberich', HYGp='Bado', DTHp='Fenrir', SHKe='Hagen', AFRp='Hilda', SYNp='Mime', IKIp='Siegfried', MUUp='Shido', IOSt='Thor', IORv='Aiacos', HYGq='Isaak',
    IORw='Bian', IORx='Ichi', IORy='Kasa', IORq='Krishna', IORr='Hypnos', IORs='Thanatos', IORt='Io', IORu='Orfeu', SYNq='Minos', MUUq='Shion', MUUx='Misty', MUUy='Lagarto Negro',
    BSE='Pégaso Negro', BSR='Dragão Negro', BHY='Cisne Negro', BSY='Andrômeda Negro', BIK='Fênix Negro', BMR='Águia Negra', BSN='Cobra Negra', CSO='Cassius')
# os outros dois jogos do dono: código com prefixo, nome com a marca no fim
OUTROS = dict(BS=M.BRAVOS, AO=M.ALMA)
NOMES_FORA = dict(PSD='Poseidon', HDS='Hades', ATG='Atena (armadura)', ATN='Atena', AIA='Aiacos', AIZ='Isaak', BIA='Bian', HDR='Ichi', HPN='Hypnos', IIO='Io', KRS='Krishna', KSA='Kasa', MNS='Minos', ORF='Orfeu', SON='Shion', TNT='Thanatos', SEG='Seiya Divino',
    ALB='Alberich', BAD='Bado', FNR='Fenrir', HGN='Hagen', HLD='Hilda', MIM='Mime', SFD='Siegfried', SID='Shido', TOR='Thor', SRG='Shiryu Divino', HGG='Hyoga Divino', SYG='Shun Divino', IKG='Ikki Divino', SIG='Seiya de Sagitário Divino', AFG='Afrodite Divino', ARG='Aldebaran Divino', DOG='Dohko Divino', DTG='Máscara da Morte Divino',
    IRG='Aiolia Divino', ISG='Aiolos Divino', KMG='Camus Divino', MIG='Miro Divino', MUG='Mu Divino', SAG='Shura Divino', SGG='Saga Divino', SHG='Shaka Divino', XSE='Seiya (versão X)', XSR='Shiryu (versão X)', XHY='Hyoga (versão X)', XSY='Shun (versão X)', XIK='Ikki (versão X)', PND='Pandora', KIK='Kiki', FRA='Freya', HSY='Shun Hades')
OBJETOS = set('CMN AZO HAP NAT ODS POT CIT CTE'.split())
CATEGORIA = dict(BAS='Movimento', ATK='Ataque', GRD='Defesa e dano', SPA='Especial', EXA='Especial extra', SP_='Especial')      # SP_ é como o Orfeu do Bravos chama os dele
VFX_DE = dict(ATG='ATN', SEG='SEY', SON='MUU')               # quem usa as partículas de outro, no Bravos e no Alma
curto = lambda n: n[4:]                                     # SEY_ATK_L00 -> ATK_L00

class Origem:
    """um lutador do jogo de onde se tiram animações e efeitos"""
    def __init__(s, cod, cpk):
        s.jogo, s.cod = cod.split('_') if '_' in cod else ('', cod); s.cpk = cpk; s.base = s.cod[:3]; b = s.b = cpk.le('resource/chara/%s/%s.ema' % (s.base, s.cod)); s.nos = ema_nos(b); s.anims = {curto(n): x for n, _, x in ema_anims(b)}
        s.ordem = [curto(n) for n, _, _ in ema_anims(b)]; e = u(b, 12)
        s.pai = [struct.unpack_from('>h', b, e + 0x40 + 0x50 * i)[0] for i in range(len(s.nos))]
        s.local = {k: np.array(struct.unpack_from('>16f', b, e + 0x50 + 0x50 * i), float).reshape(4, 4) for i, k in enumerate(s.nos)}
        s.perna = perna(s.nos, s.pai, s.local); s._ef = None
    def curvas(s, anim):
        """-> (quadros, {(osso, 0 posição ou 1 ângulo, eixo): valor em cada quadro})"""
        dur, R = curvas(s.anims[anim], s.nos); t = np.arange(dur + 1)
        def valor(q, V, _): q = list(q) if dur <= 255 else struct.unpack('>%dH' % (len(q) // 2), q); return np.interp(t, q, [v[0] for v in V])
        return dur, {k: valor(*x) for k, x in R.items()}
    def efeitos(s, anim):
        """-> [{quadro, nome, osso, tipo}] que o golpe solta"""
        if s._ef is None:
            s._ef = {}; N = s.cod; num = {}; tem = lambda v, *a: s.cpk.le(v % a) if v % a in s.cpk.f else (DISCO if not s.jogo else cpk_de(s.jogo)).le(v % (*a[:-1], s.base))      # sem arquivo próprio o jogo usa o da base (Shion)
            X = VFX_DE.get(N, N) if s.jogo else N
            if s.jogo and not all(v in s.cpk.f for v in ('resource/vfx/CHARA/Vfx%sEfct.emb' % X, 'resource/chara/%s/%s.fma' % (N, N))): return []
            P = dict(emb(tem('resource/vfx/CHARA/Vfx%sEfct.emb', X))); k = next((k for k in P if k.endswith('Param.emb')), None)
            if not k: return []                        # Cassius do modo História: sem tabela de efeitos
            P = {k[-4:]: v for k, v in emb(P[k])}            # nos de Armadura Divina a tabela leva o nome de outro lutador
            nome = lambda r, n: r[:n].split(b'\0')[0].decode('latin1'); os_ = OSSOS(); osso = lambda i: os_[i] if 0 <= i < len(os_) else 'Waist'
            for r in pe.linhas(P['.vpm'], 128) if '.vpm' in P else (): num.setdefault(h(r, 76), []).append((nome(r, 16), osso(u(r, 96)), {0: 'partícula', 1: 'modelo', 3: 'rastro'}.get(h(r, 66), 'efeito')))
            t = P.get('.vst', b''); q = u(t, 8) if len(t) > 16 else 0; tam = (len(t) - 16) // q if q else 0; po = {224: 24, 288: 64, 324: 68}.get(tam)      # onde fica o osso: o Alma tem três tamanhos de linha (os Divinos usam a do Bravos)
            for r in [t[16 + tam * i:][:tam] for i in range(q)] if po else ():
                for p in {h(r, 20), h(r, 22)} - {0xffff}: num.setdefault(p, []).append((nome(r, 16), osso(u(r, po)), 'projétil'))
            F = tem('resource/chara/%s/%s.fma', s.base, N)
            for w, E in AF.fma_le_alma(F) if s.jogo == 'AO' else fma_le(F, TAM_B if s.jogo else TAM):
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

def local_quadros(rep, R, k, n, rep_o, f):
    """matriz local do osso k em cada quadro: rep = repouso neste corpo; rep_o = repouso na origem; f = proporção das pernas"""
    m = np.repeat(rep[None], n, 0)
    if any((k, 1, e) in R for e in range(3)):
        a, b, c = [np.radians(R[k, 1, e]) if (k, 1, e) in R else np.zeros(n) for e in range(3)]; A, B, C = np.cos(a), np.cos(b), np.cos(c); a, b, c = np.sin(a), np.sin(b), np.sin(c)
        m[:, 0, 0], m[:, 0, 1], m[:, 0, 2] = B * C, B * c, -b
        m[:, 1, 0], m[:, 1, 1], m[:, 1, 2] = a * b * C - A * c, a * b * c + A * C, a * B
        m[:, 2, 0], m[:, 2, 1], m[:, 2, 2] = A * b * C + a * c, A * b * c - a * C, A * B
    if k != 'TRS':                                          # o avanço está na TRS e de novo na Waist
        for e in range(3):
            if (k, 0, e) in R: m[:, 3, e] = rep[3, e] + (R[k, 0, e] - rep_o[3, e]) * f
    return m

MINHAS = RAIZ + '/Criador-App/animacoes'; TIPOS = ['Soco', 'Chute', 'Correr', 'Andar', 'Pulo', 'Postura', 'Defesa', 'Dano', 'Especial', 'Outro']
class Minhas:
    """biblioteca de animações trazidas de fora: um .npz por animação, já no esqueleto do jogo"""
    def __init__(s):
        o = origem('SEY'); s.nos, s.pai, s.local, s.perna, s.anims, s.ordem = o.nos, o.pai, o.local, o.perna, {}, []; s.prova = None
        for f in glob.glob(MINHAS + '/*.npz'): s.poe(os.path.basename(f)[:-4], open(f, 'rb').read())
    def poe(s, ch, b):
        z = np.load(io.BytesIO(b)); s.anims[ch] = dict(json.loads(str(z['ficha'])), bytes=b, dur=int(z['dur']))
    def lista(s): return sorted((dict(a=k, nome=v['nome'], tipo=v['tipo'], q=v['dur']) for k, v in s.anims.items()), key=lambda x: (TIPOS.index(x['tipo']), x['nome'].lower()))
    def curvas(s, a):
        if a == 'PROVA': return s.prova
        z = np.load(io.BytesIO(s.anims[a]['bytes'])); return int(z['dur']), {(k.rsplit('|', 2)[0], int(k.rsplit('|', 2)[1]), int(k.rsplit('|', 2)[2])): z[k] for k in z.files if '|' in k}
    def guarda(s, nome, tipo, dur, R):
        """-> chave da animação nova; nunca troca uma que já existe"""
        n = re.sub(r'\W+', '_', unicodedata.normalize('NFKD', nome).encode('ascii', 'ignore').decode()).strip('_')[:40]
        if not n or tipo not in TIPOS: raise ValueError('dê um nome e um tipo à animação')
        b = io.BytesIO(); np.savez_compressed(b, dur=dur, ficha=json.dumps(dict(nome=nome.strip()[:60], tipo=tipo), ensure_ascii=False), **{'%s|%d|%d' % k: v.astype('f4') for k, v in R.items()}); return s.grava(n, b.getvalue())
    def grava(s, n, b):
        os.makedirs(MINHAS, exist_ok=True); v = 1
        while True:
            try:
                with open('%s/%s_v%d.npz' % (MINHAS, n, v), 'xb') as f: f.write(b)
                break
            except FileExistsError: v += 1
        s.poe('%s_v%d' % (n, v), b); return '%s_v%d' % (n, v)
    def efeitos(s, a): return []

_org, _cpk = {}, {}
def cpk_de(jogo):
    """pacote do Bravos ou do Alma; None se a cópia não está no computador"""
    if jogo not in _cpk: a = OUTROS[jogo] + '/resource.cpk'; _cpk[jogo] = M.Cpk(a) if os.path.exists(a) else None
    return _cpk[jogo]
def nome_de(cod):
    if '_' not in cod: return NOMES[cod]
    j, c = cod.split('_'); return '%s [%s]' % (NOMES.get(c) or NOMES_FORA.get(c) or c, j)
def origem(cod):
    if cod == 'EXT': return _org.get(cod) or _org.setdefault(cod, Minhas())
    if cod not in _org:
        if m := re.fullmatch(r'(BS|AO)_([A-Z]{3})', cod):
            c = cpk_de(m[1])
            if not c: raise ValueError('falta o jogo de onde vem esta animação (%s)' % m[1])
            for v in [k for k in _org if '_' in k][:-11]: del _org[v]      # cada um ocupa uns 6 MB: ficam os 12 últimos
            return _org.setdefault(cod, Origem(cod, c))
        if not re.fullmatch(r'[A-Z]{3}[a-z]?', cod): raise KeyError(cod)
        _org[cod] = Origem(cod, DISCO if 'resource/chara/%s/%s.ema' % (cod[:3], cod) in DISCO.f else PACOTE)
    return _org[cod]
def lutadores():
    r = []
    for c in (DISCO, PACOTE):
        for n in c.f:
            m = re.fullmatch(r'resource/chara/(\w{3})/(\w{3}[a-z]?)\.ema', n)
            if m and m[2] in NOMES and m[2] not in r: r.append(m[2])
    for j in OUTROS:
        for n in cpk_de(j).f if cpk_de(j) else ():
            m = re.fullmatch(r'resource/chara/([A-Z]{3})/\1\.ema', n)
            if m and m[1] not in OBJETOS: r.append(j + '_' + m[1])
    return r
CACHE = RAIZ + '/Criador-App/cache/indice_v4.json'; _ind = []
def _resumo(c):
    """-> [[animação, quadros, resumo do conteúdo, quantas partículas solta]] de um lutador"""
    import hashlib
    try: o = Origem(c, cpk_de(c[:2]) if '_' in c else DISCO if 'resource/chara/%s/%s.ema' % (c[:3], c) in DISCO.f else PACOTE)
    except ValueError: return c, []                         # personagem de cena ou objeto, sem o esqueleto de lutador
    return c, [[a, h(o.anims[a], 0), hashlib.sha1(o.anims[a][:12] + o.anims[a][16:]).hexdigest(), len(o.efeitos(a)) if a[:3] in ('SPA', 'EXA', 'SP_') else 0] for a in o.ordem]
def fichario():
    """{lutador: resumo}. Ler todos leva perto de um minuto; fica guardado e só é refeito se algum pacote mudar"""
    if _ind: return _ind[0]
    arq = ARQS + [j + '/resource.cpk' for j in OUTROS.values()]; marca = [[os.path.getsize(a), int(os.path.getmtime(a))] if os.path.exists(a) else None for a in arq]
    try:
        d = json.load(open(CACHE, encoding='utf8'))
        if d['marca'] == marca: _ind.append(d['lutadores']); return _ind[0]
    except (OSError, ValueError, KeyError): pass
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(min(8, max(1, os.cpu_count() - 2))) as ex: r = dict(ex.map(_resumo, lutadores()))
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); open(CACHE + '.novo', 'w', encoding='utf8').write(json.dumps(dict(marca=marca, lutadores=r))); os.replace(CACHE + '.novo', CACHE); _ind.append(r); return r
def indice():
    """animações de todos, sem as repetidas (muito personagem importado conserva as da base) -> [{l, a, q}]"""
    visto = set(); r = []
    for c, A in fichario().items():
        for a, q, k, _ in A:
            if (k, a) in visto or a[:3] not in CATEGORIA: continue
            visto.add((k, a)); r.append(dict(l=c, a=a, q=q))
    return r

def com_particula():
    """especiais que soltam partícula, de todos os jogos. Aqui entram também os de animação repetida: a partícula pode ser outra"""
    return [dict(l=c, a=a) for c, A in fichario().items() for a, _, _, n in A if n]
def primeiros():
    """lutador -> {família: primeiro número}. O Seiya numera os golpes de 01 em diante e quase todos os outros de 00: o golpe 1 de um é o golpe 0 do outro"""
    r = {}
    for c, A in fichario().items():
        f = r.setdefault(c, {})
        for a, *_ in A:
            if m := re.match(r'ATK_(J?D?[LH])(\d+)', a): f[m[1]] = min(f.get(m[1], 99), int(m[2]))
    return r

class Modelo:
    """modelo já convertido (malha.npz + .emo): guarda os bytes para irem dentro do .cosmo"""
    def __init__(s, arq):
        s.arq = arq; z = np.load(io.BytesIO(arq['malha.npz'])); s.P, s.W, s.T, s.uv, s.tex = (z[k] for k in ('P', 'W', 'T', 'uv', 'tex')); s.emo_nome = next(n for n in arq if n.endswith('.emo')); o = arq[s.emo_nome]
        s.jogo = json.loads(arq['jogo.json']) if 'jogo.json' in arq else None; s.base = s.jogo['origem'] if s.jogo else s.emo_nome[:3]; s.nos = esqueleto(o); g = [no(o, i) for i in range(len(s.nos))]; s.pai = [p for p, _ in g]; s.emo_local = {k: np.array(m, float).reshape(4, 4) for k, (_, m) in zip(s.nos, g)}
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
        if anim == 'PROVA': s.cache.pop(ch, None)        # a prova muda a cada ajuste
        if ch in s.cache: return s.cache[ch]
        o = origem(cod); dur, R = o.curvas(anim); n = dur + 1; f = s.perna / o.perna
        if 'LWing1' in s.nos and not any(k[0] == 'LWing1' for k in R): import asas_v1; R = {**R, **asas_v1.movimento(anim, dur)}      # a asa segue o Aiolos, como no .ema do personagem
        W = [None] * len(s.nos)
        def w(i):
            if W[i] is not None: return W[i]
            k = s.nos[i]; m = local_quadros(s.local[k], R, k, n, o.local[k] if k in o.local else s.local[k], f)
            W[i] = m if s.pai[i] < 0 else m @ w(s.pai[i]); return W[i]
        for i in range(len(s.nos)): w(i)
        if any(k.startswith('SCDD') and '_x' in k for k in s.nos): import partes_v1; partes_v1.balanca(s.nos, W, any(k in anim for k in ('RUN', 'STAND', 'WALK', 'LOOP')))
        S = np.stack([s.inv[i] @ W[i] for i in range(len(s.nos))], 1)
        s.cache[ch] = dur, S[..., :3].transpose(0, 1, 3, 2); return s.cache[ch]

def modelos():
    """nome -> pasta da conversão mais nova"""
    r = {}
    for d in glob.glob(ARTE + '/*/convertido_v*/malha.npz'):
        p = os.path.dirname(d); n = os.path.basename(os.path.dirname(p)); v = int(p.rsplit('_v', 1)[1])
        if n not in r or v > r[n][0]: r[n] = v, p
    return {k: v[1] for k, v in sorted(r.items())}
def abre_modelo(nome): return abre_pasta(modelos()[nome])
def abre_pasta(p): return Modelo({os.path.basename(f): open(f, 'rb').read() for f in glob.glob(p + '/*') if f.endswith(('.npz', '.emo', '.emm', '.emb', '.ema', '.2ry', '.json')) or os.path.basename(f).startswith('fonte_')})

IMPORTADOS = RAIZ.replace('\\', '/') + '/Criador-App/importados'      # com '\\' o servidor não reconhecia a pasta do modelo e guardava o ajuste em outra
def importados():
    """modelos carregados pelo criador -> {nome: pasta}"""
    return {os.path.basename(os.path.dirname(f)): os.path.dirname(f).replace('\\', '/') for f in sorted(glob.glob(IMPORTADOS + '/*/bruto.npz'))}
def convertido(pasta):
    """a conversão mais nova de um importado, ou None"""
    v = [int(os.path.basename(os.path.dirname(f)).rsplit('_v', 1)[1]) for f in glob.glob(pasta + '/convertido_v*/malha.npz')]; return '%s/convertido_v%d' % (pasta, max(v)) if v else None
def pasta_nova(base):
    """cria BASE_v1, _v2... -> caminho"""
    v = 1
    while True:
        try: os.makedirs('%s_v%d' % (base, v)); return '%s_v%d' % (base, v)
        except FileExistsError: v += 1
def simples(n): return re.sub(r'\W+', '_', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode()).strip('_')[:40]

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
        for k in {v[4:] for v in ficha.get('movimentos', {}).values() if v.startswith('EXT:')}: z.writestr('animacoes/%s.npz' % k, origem('EXT').anims[k]['bytes'])      # as de fora vão junto; as do jogo, só o nome
    return c
def abre(caminho):
    """-> (Modelo, ficha, retrato ou None)"""
    with zipfile.ZipFile(caminho) as z:
        f = json.loads(z.read('personagem.json'))
        if f.get('formato') != 1: raise ValueError('arquivo de outra versão do aplicativo')
        x = origem('EXT')
        for n in z.namelist():
            if not n.startswith('animacoes/'): continue
            k, b = n[10:-4], z.read(n)
            if k in x.anims and x.anims[k]['bytes'] == b: continue
            igual = next((a for a, v in x.anims.items() if v['bytes'] == b), None) or x.grava(re.sub(r'\W|_v\d+$', '', k) or 'animacao', b)
            f['movimentos'] = {m: 'EXT:' + igual if v == 'EXT:' + k else v for m, v in f['movimentos'].items()}
        return Modelo({n[7:]: z.read(n) for n in z.namelist() if n.startswith('modelo/')}), f, z.read('retrato.png') if 'retrato.png' in z.namelist() else None
