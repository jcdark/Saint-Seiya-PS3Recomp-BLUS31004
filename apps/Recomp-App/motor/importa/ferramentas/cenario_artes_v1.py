# -*- coding: utf-8 -*-
"""Artes e musicas da tela de escolha de cenario, geradas dos discos da pessoa (versao do aplicativo de cenario_montar_v4 e cenario_musica_v1).
Imagem: a do Alma; sem ele a do Bravos; sem os dois, o emblema do Batalha. Nas duas ultimas o jogo tira a foto do lugar na primeira luta (4a coluna da lista = 1).
Musica dos cenarios importados: do Alma. Sem ele toca a do proprio jogo."""
import io, os, struct, subprocess, sys
import numpy as np
from PIL import Image
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(AQUI, 'visual_bravos_v1'))
import montar as M
MW, MH, W, TH = 200, 112, 1280, 104                         # iguais aos de port_cenario.h
u = lambda d, o: struct.unpack_from('>I', d, o)[0]
EMPRESTA = {'HK1': 'HKA', 'HK2': 'HKA', 'KB1': 'KBE', 'MMB': 'HKA', 'OD1': 'ODM', 'OD2': 'ODM', 'KNH': 'KNI', **{'SS%d' % i: 'SSM' for i in range(1, 6)}}
EMBLEMA = dict(x.split('_')[::-1] for x in '01_HTJ 02_USI 03_FTG 04_KNI 05_SIS 06_OTM 07_TEN 08_SSR 09_ITE 10_YGI 11_MIZ 12_UOZ 13_KYO 14_ATE'.split())


def dds(w, h, fmt, d):
    hd = b'DDS ' + struct.pack('<7I', 124, 0x1007, h, w, len(d), 0, 1) + b'\0' * 44 + struct.pack('<II4s5I', 32, 4, fmt, 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    return Image.open(io.BytesIO(hd + d)).convert('RGBA')


def bruta(emb, i):
    t = u(emb, 24) + 8 * i; g = emb[t + u(emb, t):][:u(emb, t + 4)]; w, h = struct.unpack_from('>HH', g, 32); o = u(g, 16)
    assert g[24] & 0x9F == 0x88, 'imagem em outro formato'
    return w, h, g[o:o + w * h]


def textura(emb, i):
    w, h, d = bruta(emb, i); return dds(w, h, b'DXT5', d)


def fundo(emb):
    """1280x720 da folha 2048x1024 do Alma, sem recomprimir, sem o alfa (DXT5 -> DXT1)"""
    w, h, d = bruta(emb, 0); assert (w, h) == (2048, 1024)
    c = np.frombuffer(d, 'u1').reshape(h // 4, w // 4, 16)[:180, :320, 8:].copy(); x = c.view('<u2'); c0, c1 = x[..., 0].copy(), x[..., 1].copy(); i = c.view('<u4')[..., 1].copy()
    troca = c0 < c1; x[..., 0] = np.where(troca, c1, c0); x[..., 1] = np.where(troca, c0, c1)       # DXT1 so' tem 4 cores com c0 > c1
    c.view('<u4')[..., 1] = np.where(troca, i ^ 0x55555555, np.where(c0 == c1, 0, i))
    return c.tobytes()


def comprime(im):
    b = io.BytesIO(); im.convert('RGB').save(b, 'DDS', pixel_format='DXT1'); d = np.frombuffer(b.getvalue()[128:], 'u1')
    assert len(d) == W * 720 // 2; c = d.reshape(-1, 8).copy(); x = c.view('<u2'); i = c.view('<u4')[:, 1].copy(); c0, c1 = x[:, 0].copy(), x[:, 1].copy(); t = c0 < c1
    assert not (t & (np.stack([i >> k & 3 for k in range(0, 32, 2)]) == 3).any(0)).any()             # 3 cores com transparente: nao pode haver
    return d.tobytes()


def reserva(s, bravos, bat):
    """imagem provisoria, ate' o jogo tirar a foto"""
    f = Image.new('RGBA', (W, 720), (14, 16, 34, 255)); q = 'resource/ui/stage_select/IMG_%s.emb' % s
    if bravos and q in bravos.f:
        im = textura(bravos.le(q), 0).crop((14, 10, 630, 188)); return im.resize((2492, 720), Image.LANCZOS).crop((606, 0, 1886, 720)).convert('RGB')
    e = textura(bat.le('resource/ui/stage/%s_%s.emb' % (EMBLEMA.get(s, '14'), s if s in EMBLEMA else 'ATE')), 0)
    f.alpha_composite(e, (128, 60)); return f.convert('RGB')


def titulos(bat):
    """'Selecao de cenario' com as letras dos titulos do proprio jogo (MENU_TITLE, 13 linhas de 64 por folha), sobre a faixa luminosa deles."""
    E = {l: bat.le('resource/ui/%s/MENU_TITLE.emb' % l) for l in ('BR', 'SP')}
    F = {(l, k): textura(E[l], k) for l in E for k in (0, 1, 2)}
    corte = lambda l, k, i, a, b: F[l, k].crop((a, i * 64, b, i * 64 + 64))
    pers = lambda a, b: corte('BR', 1, 2, a, b); circ = lambda a, b: corte('SP', 2, 7, a, b); com = lambda a, b: corte('BR', 1, 6, a, b)
    s, n, a_, c = pers(325, 349), pers(379, 409), pers(409, 430), com(212, 242)
    rio = [circ(357, 383), circ(341, 357), circ(483, 528)]
    ac = Image.new('RGBA', a_.size); g = corte('SP', 2, 1, 154, 173).crop((0, 0, 19, 19)); ac.alpha_composite(g, (2, 1))
    A, B = np.asarray(a_).copy(), np.asarray(ac); m = B[..., 3] > A[..., 3]; A[m] = B[m]; a2 = Image.fromarray(A)
    meio = [pers(271, 296), n]
    T = [[circ(0, 116), corte('BR', 2, 2, 125, 290), c, *meio, a2, *rio], [circ(0, 143), corte('SP', 2, 2, 152, 333), pers(271, 296), s, com(215, 242), *meio, a_, *rio]]
    r = b''
    for p in T:
        L = Image.new('RGBA', (W, TH)); L.alpha_composite(F['BR', 0].crop((0, 12, 1024, 12 + 104)), (0, 0)); x = 48
        for q in p: L.alpha_composite(q, (x, 14)); x += q.width
        r += L.tobytes()
    return r


def utf(d):
    ro, so, do, _, nc, rs, nr = struct.unpack_from('>HIIIHHI', d, 10); b = 8; T = 'BbHhIiQqfd'
    st = lambda q: d[b + so + q:d.index(b'\0', b + so + q)].decode('utf8', 'replace')
    def rd(q, t):
        if t == 10: return st(struct.unpack_from('>I', d, q)[0]), q + 4
        if t == 11: a, l = struct.unpack_from('>II', d, q); return d[b + do + a:b + do + a + l], q + 8
        return struct.unpack_from('>' + T[t], d, q)[0], q + struct.calcsize(T[t])
    cols, q, r = [], 32, []
    for _ in range(nc):
        f, n = struct.unpack_from('>BI', d, q); q += 5; c = None
        if f >> 4 == 3: c, q = rd(q, f & 15)
        cols.append((st(n), f >> 4, f & 15, c))
    for i in range(nr):
        q, x = b + ro + i * rs, {}
        for n, s, t, c in cols:
            if s == 5: x[n], q = rd(q, t)
            else: x[n] = c
        r.append(x)
    return r


class Banco:
    """BGM do Alma: nome da faixa -> os quatro canais (HCA)"""
    def __init__(s, cpk, n='resource/sound/BGM.'):
        h = utf(cpk.le(n + 'acb'))[0]; s.t = {k: utf(h[k]) if h.get(k) else [] for k in ('CueTable', 'CueNameTable', 'WaveformTable', 'SynthTable', 'SequenceTable', 'TrackTable', 'CommandTable')}
        s.nomes = {x['CueName']: x['CueIndex'] for x in s.t['CueNameTable']}; x = cpk.f[n + 'awb']; assert x['FileSize'] == x['ExtractSize']; s.f = cpk.c; s.p = 2048 + x['FileOffset']
        with open(s.f, 'rb') as f:
            f.seek(s.p); a = f.read(65536)
        assert a[:4] == b'AFS2'; n, al = struct.unpack_from('<IH', a, 8); w, k = a[5], a[6]; I = lambda o, z: int.from_bytes(a[o:o + z], 'little')
        ids = [I(16 + i * k, k) for i in range(n)]; o = [I(16 + n * k + i * w, w) for i in range(n + 1)]; s.onde = {i: (-(-a // al) * al, b) for i, a, b in zip(ids, o, o[1:])}

    def ondas(s, tipo, i):
        if tipo == 1: return [i]
        if tipo == 2: return [w for a, b in struct.iter_unpack('>HH', s.t['SynthTable'][i]['ReferenceItems']) for w in s.ondas(a, b)]
        assert tipo == 3; r, q = [], s.t['SequenceTable'][i]
        for t, in struct.iter_unpack('>H', q['TrackIndex'][:2 * q['NumTracks']]):
            c = s.t['CommandTable'][s.t['TrackTable'][t]['EventIndex']]['Command']; o = 0
            while o + 3 <= len(c):
                k, n = struct.unpack_from('>HB', c, o)
                if k in (2000, 2003): r += s.ondas(*struct.unpack_from('>HH', c, o + 3))
                o += 3 + n
        return r

    def hcas(s, nome):
        c = s.t['CueTable'][s.nomes[nome]]; r = []
        for w in s.ondas(c['ReferenceType'], c['ReferenceIndex']):
            w = s.t['WaveformTable'][w]; i = w.get('Id', 65535); i = w['StreamAwbId'] if i == 65535 else i; a, b = s.onde[i]
            with open(s.f, 'rb') as f: f.seek(s.p + a); r.append(f.read(b - a))
        return r


def cab(h):
    """taxa, quadros de 1024, atraso, sobra, repeticao (inicio, fim) em amostras"""
    d = bytes(x & 0x7F for x in h[:4]); assert d == b'HCA\0'; t = struct.unpack_from('>H', h, 6)[0]; o = 8; li = lf = 0
    while o < t - 2:
        k = bytes(x & 0x7F for x in h[o:o + 4])
        if k == b'fmt\0': ch = h[o + 4]; sr = int.from_bytes(h[o + 5:o + 8], 'big'); n, atr, sob = struct.unpack_from('>IHH', h, o + 8); o += 16; assert ch == 1
        elif k == b'comp': o += 16
        elif k == b'dec\0': o += 12
        elif k == b'loop': a, b, di, df = struct.unpack_from('>IIHH', h, o + 4); li = a * 1024 + di - atr; lf = (b + 1) * 1024 - df - atr; o += 16
        elif k == b'ciph': assert h[o + 4:o + 6] == b'\0\0', 'musica protegida'; o += 6
        elif k == b'ath\0': o += 6
        elif k == b'vbr\0': o += 8
        elif k == b'rva\0': o += 8
        elif k == b'comm': o += 5 + h[o + 4]
        else: break
    return sr, n * 1024 - atr - sob, atr, li, lf


SEM_JANELA = dict(creationflags=0x08000000) if os.name == 'nt' else {}
def ff(*a, entra):
    p = subprocess.run(['ffmpeg', '-v', 'error', *a, '-'], input=entra, capture_output=True, **SEM_JANELA); assert p.returncode == 0 and p.stdout, p.stderr[:300]
    return p.stdout


def musica(hcas, saida, alvo=.22):
    """quatro canais (frente e tras, 'EeDd') -> estereo 48 kHz com os pontos de repeticao da propria faixa"""
    assert len(hcas) == 4; v = []
    for h in hcas:
        sr, n, atr, li, lf = cab(h); x = np.frombuffer(ff('-f', 'hca', '-i', '-', '-f', 's16le', entra=h), '<i2')[atr:atr + n]; v.append(x.astype('f4') / -32768)      # o ffmpeg entrega a onda invertida em relacao ao vgmstream
    n = min(map(len, v)); E, e, D, d = (x[:n] for x in v); x = np.stack([E + .5 * e, D + .5 * d], 1)
    if not lf: li, lf = 0, n
    lf = min(lf, n); x = x[:lf]
    if sr != 48000:                                         # emenda circular na repeticao: o filtro ve' a continuacao certa
        y = ff('-f', 'f32le', '-ar', str(sr), '-ac', '2', '-i', '-', '-f', 'f32le', '-ar', '48000', entra=np.vstack([x, x[li:li + 4096]]).astype('<f4').tobytes())
        x = np.frombuffer(y, '<f4').reshape(-1, 2); li, lf = round(li * 48000 / sr), round(lf * 48000 / sr); x = x[:lf]
    x = x * min(alvo / float(np.sqrt((x ** 2).mean())), .98 / float(np.abs(x).max()))
    with open(saida, 'wb') as f: f.write(b'PMUS' + struct.pack('<3I', len(x), li, len(x)) + (x * 32767).round().astype('<i2').tobytes())


def um(a):
    """uma tarefa: ('img', sigla, onde, pasta) ou ('mus', faixa, siglas, onde, pasta). onde = {'bat', 'bravos'?, 'alma'?}: pastas USRDIR"""
    C = lambda q, f='resource.cpk': M.Cpk(os.path.join(a[-2][q], f)); p = a[-1]
    if a[0] == 'mus':
        L = ['%s/musica_%s.pcm' % (p, s) for s in a[2]]; B = Banco(C('alma', 'localize.cpk')); musica(B.hcas(a[1]), L[0])
        for q in L[1:]:                                     # a mesma musica em outro cenario: nao ocupa espaco de novo
            try: os.link(L[0], q)
            except OSError: import shutil; shutil.copyfile(L[0], q)
        return a[1], 0
    s = a[1]; e = EMPRESTA.get(s, s); alma = C('alma', 'localize.cpk') if 'alma' in a[-2] else None; n = 'resource/ui/stage_select/IMG_%s.emb' % e
    if alma and n in alma.f: d, prov = fundo(alma.le(n)), s in EMPRESTA
    else: d, prov = comprime(reserva(e, C('bravos') if 'bravos' in a[-2] else None, C('bat'))), 1
    open('%s/fundo_%s.dxt1' % (p, s), 'wb').write(d); open('%s/mini_%s.rgba' % (p, s), 'wb').write(dds(W, 720, b'DXT1', d).convert('RGB').resize((MW, MH), Image.LANCZOS).convert('RGBA').tobytes())
    return s, int(prov)
