# -*- coding: utf-8 -*-
"""Pacotes do visual Bravos.
  python montar.py            converte e monta os dois pacotes (visuais/bravos e visuais/bravos_ptbr)
  python montar.py forma      o mesmo em visuais/preparo_forma, com nomes proprios (SEY_00b.emo) que convivem com os originais
  python montar.py alma       Bravos (SEY_00b) e Alma (SEY_00a) juntos, em visuais/preparo_forma/bravos_alma e bravos_alma_ptbr
  python montar.py todos      todos os personagens do Bravos (b) e do Alma (a), as armaduras extras do Alma (extras.txt, letras c em diante) e Poseidon (IOS_00p), em visuais/preparo_forma/preparo_todos e _ptbr (renomear para todos e todos_ptbr depois de conferir)
  python montar.py teste      so os autotestes de formato e de conversao
Le o jogo Batalha, o disco do Bravos e dublagem/ptbr/resource/sound_sa; so grava em visuais/.
O pacote anterior nunca e' apagado: vira patch_data_antes_DATA.cpk. Rode de novo quando a dublagem ou o visual mudar."""
import glob, hashlib, math, os, sys, time, zlib
from concurrent.futures import ProcessPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(os.path.dirname(AQUI))
sys.path[:0] = [AQUI, os.path.join(RAIZ, 'dublagem')]; sys.dont_write_bytecode = True
from converter import *
import numpy as np
import montar_ptbr as pt
BRAVOS = os.path.join(os.path.dirname(RAIZ), 'Cavaleiros do Zodiaco, Os - Bravos Soldados', 'PS3_GAME', 'USRDIR')
ALMA = os.path.join(os.path.dirname(RAIZ), 'Cavaleiros do Zodiaco, Os - Alma dos Soldados', 'PS3_GAME', 'USRDIR')
JOGO = glob.glob(os.path.join(glob.escape(RAIZ), '[[]BLUS31004]*', 'PS3_GAME', 'USRDIR'))[0]
SAI = os.path.join(RAIZ, 'visuais')
# (personagem, traje do Batalha, traje do Bravos). Um personagem entra aqui depois de conferido.
SEIYA = [('SEY', 0, 0), ('SEY', 3, 3)]
# KNN: o Kanon do Batalha usa elmo; no Bravos esse e' o traje 01. Fora: IOS_01 (arquivo do Bravos sem mudanca) e I01 (e' um vaso).
TRAJES = SEIYA + [(c, 0, 0) for c in 'AFR ARD ATN DOK DTH HYG IKI IOR IOS JAB JMN KMU MIR MRN MUU ODN RDA SGA SHK SIT SNA SRA SRE SRU SYN'.split()] + [
    ('KNN', 0, 1), ('DTH', 1, 1), ('SGA', 1, 1), ('SRU', 2, 2), ('SRU', 3, 3), ('HYG', 3, 3), ('IKI', 3, 3), ('SYN', 3, 3)]
ALMA_SO = [('KYK', 0, 0), ('CSO', 0, 0)]     # existem no Batalha e no Alma, nao no Bravos
BRAVOS12 = [('AIA', 'IOR', 'v'), ('AIZ', 'HYG', 'q'), ('BIA', 'IOR', 'w'), ('HDR', 'IOR', 'x'), ('HPN', 'IOR', 'r'), ('IIO', 'IOR', 't'), ('KRS', 'IOR', 'q'), ('KSA', 'IOR', 'y'), ('MNS', 'SYN', 'q'), ('ORF', 'IOR', 'u'), ('SON', 'MUU', 'q'), ('TNT', 'IOR', 's')]
EXTRAS = [l.split(' ', 3) for l in open(os.path.join(AQUI, 'extras.txt'), encoding='utf8') if l[0] not in '#\n']

def lista(modo):
    """-> [(jogo, letra, personagem de origem, traje de origem, personagem no Batalha, traje no Batalha)]"""
    if modo == 'alma': return [(j, l, c, b, c, a) for j, l in ((BRAVOS, 'b'), (ALMA, 'a')) for c, a, b in SEIYA]
    if modo not in ('todos', 'teste'): return [(BRAVOS, 'b' * (modo == 'forma'), c, b, c, a) for c, a, b in SEIYA]
    return ([(BRAVOS, 'b', c, b, c, a) for c, a, b in TRAJES] + [(BRAVOS, 'p', 'PSD', 0, 'IOS', 0), (BRAVOS, 'p', 'HDS', 0, 'IOR', 0), (BRAVOS, 'p', 'ATG', 0, 'SHK', 0)] +     # nao existem no Batalha: saem sobre Aiolos, Aiolia e Shaka
            [(ALMA, l, d, 0, b, 0) for d, b, l in (('FNR', 'DTH', 'p'), ('SID', 'MUU', 'p'), ('BAD', 'HYG', 'p'), ('MIM', 'SYN', 'p'), ('HGN', 'SHK', 'e'), ('SFD', 'IKI', 'p'), ('TOR', 'IOS', 't'), ('ALB', 'IOS', 'r'), ('HLD', 'AFR', 'p'))] +     # os 9 de Asgard do Alma (alma_golpes.py), na base e com a letra de cada um
            [(BRAVOS, l, d, 0, b, 0) for d, b, l in BRAVOS12] +     # os 12 do Bravos da S103 (bravos12_golpes.py)
            [(ALMA, 'a', c, b, c, a) for c, a, b in TRAJES + ALMA_SO] + [(ALMA, l, x[:3], int(x[4:]), c, 0) for c, l, x, _ in EXTRAS])

def crilayla(d):
    if d[:8] != b'CRILAYLA': return d
    n, p = struct.unpack_from('<II', d, 8); out = bytearray(n + 256); out[:256] = d[16 + p:16 + p + 256]
    src = d[16:16 + p]; pos = len(src) - 1; w = n + 255; pool = left = 0
    def bits(k):
        nonlocal pos, pool, left
        r = 0
        while k:
            if not left: pool = src[pos]; pos -= 1; left = 8
            c = min(left, k); r = r << c | pool >> left - c & (1 << c) - 1; left -= c; k -= c
        return r
    while w >= 256:
        if bits(1):
            o = bits(13) + 3; t = 3
            for lv in (2, 3, 5, 8):
                x = bits(lv); t += x
                if x != (1 << lv) - 1: break
            else:
                while True:
                    x = bits(8); t += x
                    if x != 255: break
            for _ in range(t): out[w] = out[w + o]; w -= 1
        else: out[w] = bits(8); w -= 1
    return bytes(out)

class Cpk:
    def __init__(s, c): s.c = c; s.cab, s.h, s.toc, s.itoc, _ = pt.indice(c); s.f = {pt.caminho(r): r for r in s.toc[3]}
    def le(s, n):
        r = s.f[n]
        with open(s.c, 'rb') as f: f.seek(2048 + r['FileOffset']); d = f.read(r['FileSize'])
        d = crilayla(d); assert len(d) == r['ExtractSize'], n; return d

NEUTRA = [float(i % 5 == 0) for i in range(16)]
def confere_emo(sb, novo, bs, mapa, mat_nome, sem_par=()):
    """Cada vertice do Bravos tem de aparecer no arquivo novo igual e preso ao osso escolhido; o esqueleto e' o do Batalha.
    sem_par = pares (grupo, vaga) que a emo() descartou por falta de par no destino: a conferencia exclui os mesmos."""
    na = esqueleto(sb); assert esqueleto(novo) == na and novo[u(novo, 16):u(novo, 20)] == sb[u(sb, 16):u(sb, 20)], 'esqueleto mudou'
    def lista(b, liga, nm):
        L = []
        for g, k, v in grupos(b):
            for vaga, (_, ms) in v.items():
                if b is bs and (de_fora(sb, g, k, vaga) or (g, vaga) in sem_par): continue
                for m in ms:
                    st = h(b, m + 18); v0 = m + u(b, m + 20); assert v0 + st * h(b, m + 16) <= len(b)
                    for _, mat, ix, os_ in tiras(b, m):
                        assert max(os_) < len(liga) and len(os_) > 0
                        if len(set(ix)) < 3: continue                     # peca vazia
                        for i in ix:
                            x = b[v0 + i * st:v0 + i * st + st]; w = struct.unpack('>3f', x[-12:])
                            L.append((nm(mat), x[:32], x[-20:-16], x[-12:], tuple(liga[os_[q]] for q, p in zip(x[-16:-12], w) if p > 0)))
        return sorted(L)
    a, b = lista(bs, mapa, mat_nome), lista(novo, range(len(na)), str)
    if any(desloca(sb, v) for _, _, v in grupos(sb)):        # posicao muda no arquivo; conferida depois de reaplicar a escala do no
        pos = lambda b, G: list((p[0] * m[0] + m[12], p[1] * m[5] + m[13], p[2] * m[10] + m[14]) for g, k, v in grupos(b)
                                  for z, (nd, ms) in v.items() if b is novo or not de_fora(sb, g, k, z) for m in [no(G, nd)[1] if G else NEUTRA] for q in ms if not all(len(set(t[2])) < 3 for t in tiras(b, q))
                                  for i in range(h(b, q + 16)) for p in [struct.unpack_from('>3f', b, q + u(b, q + 20) + i * h(b, q + 18))])
        p, r = pos(bs, bs), pos(novo, novo); assert len(p) == len(r)
        p, r = (np.array(x) for x in (p, r))
        for x, y in ((p, r), (r, p)):
            for i in range(0, len(x), 500): assert np.abs(x[i:i + 500, None] - y[None]).max(2).min(1).max() < 1e-3, 'posicao'
        a, b = (sorted((x[0], x[1][12:]) + x[2:] for x in l) for l in (a, b))
    assert a == b, 'vertices diferentes: %d x %d' % (len(a), len(b))
    return len(a)

def shaders(tec):
    """Shaders do Batalha intactos + os que as tecnicas novas pedem."""
    P = lambda base, n: emz(os.path.join(base, 'archive', 'adam_shader', n + '.emz')); T = 'setting_technique'
    st = P(JOGO, T); a, b = sds(st), sds(P(BRAVOS, T)); nome = lambda x: x.split()[0].decode(); tem = {nome(x) for x in a}
    novas = [x for x in b if nome(x) in tec - tem]; assert tec <= tem | {nome(x) for x in novas}, 'tecnica sem definicao'
    ref = {p.decode() for x in novas for p in x.split(b'\t')[0].split()[1:]}; R = {T: grava_sds(st, a + novas)}; achou = set()
    for n, ext in (('PsUserShader', '.fpo'), ('VsUserShader', '.vpo')):
        x = P(JOGO, n); la = emb(x); assert grava_emb(x, la) == x, 'formato EMB'; na = {k for k, _ in la}
        mais = [(k, d) for k, d in emb(P(BRAVOS, n)) if k[:-4] in ref and k not in na]
        R[n] = grava_emb(x, la + mais); assert emb(R[n])[:len(la)] == la
        achou |= {k[:-4] for k in na if k[:-4] in ref} | {k[:-4] for k, _ in mais}
    assert sds(R[T])[:len(a)] == a and ref <= achou, 'faltou shader: %s' % (ref - achou)
    return R, [nome(x) for x in novas], ref

def confere_alma(L):
    """O motor do Alma guarda luz, camera e material em registradores diferentes: os programas dele dariam cor errada no Batalha.
    As tecnicas tem a mesma definicao nos dois jogos; por isso o Alma usa os programas do Bravos, feitos para estes registradores."""
    a, b = ({x.split()[0]: x for x in sds(emz(os.path.join(p, 'archive', 'adam_shader', 'setting_technique.emz')))} for p in (ALMA, BRAVOS))
    c = Cpk(os.path.join(ALMA, 'resource.cpk'))
    for _, _, p, tb, _, _ in L:
        for _, t, m in materiais(c.le('resource/chara/%s/%s_%02d.emm' % (p, p, tb))): assert a[t.encode()] == b[t.encode()], 'tecnica do Alma diferente: ' + t

def grava(c, d):
    """So troca se mudou; o anterior fica com data no nome."""
    if os.path.exists(c):
        if open(c, 'rb').read() == d: return
        b, e = os.path.splitext(c); os.rename(c, b + time.strftime('_antes_%Y%m%d_%H%M%S') + e)
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, 'wb') as f: f.write(d)

def pacote(orig, fontes, pac):
    """fontes: {nome no jogo: arquivo em disco}. Mesmo formato de montar_ptbr.py, relido byte a byte."""
    al_, gravar = pt.al, pt.gravar; toc, itoc, H = orig.toc, orig.itoc, orig.h
    L = [dict(r) for r in toc[3] if pt.caminho(r) in fontes]; novos = sorted(set(fontes) - {pt.caminho(r) for r in L})
    ordem = lambda r: pt.caminho(r).upper()          # a ordem do indice original
    assert toc[3] == sorted(toc[3], key=ordem) and len({r['ID'] for r in toc[3]}) == len(toc[3])
    livre = 1 + max(r['ID'] for r in toc[3])
    for i, n in enumerate(novos): L.append(dict(toc[3][0], DirName=n.rpartition('/')[0], FileName=n.rpartition('/')[2], ID=livre + i))
    L.sort(key=ordem)
    for r in L: r['FileSize'] = r['ExtractSize'] = os.path.getsize(fontes[pt.caminho(r)]); r['FileOffset'] = 0
    monta = lambda m, t, l: m + b'\xff\0\0\0' + struct.pack('<Q', len(t := gravar(*t[:3], l))) + t
    it = sorted(({'ID': r['ID'], 'TocIndex': i} for i, r in enumerate(L)), key=lambda x: x['ID'])
    TOC, IT = monta(b'TOC ', toc, L), monta(b'ITOC', itoc, it); ito = 2048 + al_(len(TOC)); cont = pos = ito + al_(len(IT))
    for r in L: r['FileOffset'] = pos - 2048; pos += al_(r['FileSize'])
    TOC = monta(b'TOC ', toc, L); soma = sum(r['FileSize'] for r in L); c = dict(H[3][0])
    c.update(ContentOffset=cont, ContentSize=pos - cont, TocSize=len(TOC), ItocOffset=ito, ItocSize=len(IT),
             EnabledPackedSize=2 * soma, EnabledDataSize=2 * soma, Files=len(L))
    cb = monta(b'CPK ', H, [c]); assert len(cb) <= 2042; os.makedirs(os.path.dirname(pac), exist_ok=True); tmp = pac + '.tmp'
    with open(tmp, 'wb') as g:
        g.write(cb.ljust(2042, b'\0') + orig.cab[2042:]); g.write(TOC.ljust(ito - 2048, b'\0')); g.write(IT.ljust(cont - ito, b'\0'))
        for r in L:
            g.seek(2048 + r['FileOffset'])
            with open(fontes[pt.caminho(r)], 'rb') as f: g.write(f.read())
        g.truncate(pos)
    t, i_ = pt.indice(tmp)[2:4]; assert len(t[3]) == len(fontes) and all(t[3][x['TocIndex']]['ID'] == x['ID'] for x in i_[3])
    with open(tmp, 'rb') as g:
        for r in t[3]:
            g.seek(2048 + r['FileOffset'])
            with open(fontes[pt.caminho(r)], 'rb') as f: assert g.read(r['FileSize']) == f.read(), pt.caminho(r)
    sha = lambda c: hashlib.file_digest(open(c, 'rb'), 'sha256').hexdigest()
    if os.path.exists(pac):
        if sha(pac) == sha(tmp): os.remove(tmp); return sha(pac)
        os.rename(pac, os.path.join(os.path.dirname(pac), time.strftime('patch_data_antes_%Y%m%d_%H%M%S.cpk')))
    os.rename(tmp, pac); return sha(pac)

def converte(x):
    """um traje -> ({nome: bytes}, tecnicas, linha do relatorio)"""
    jogo, suf, de, tb, c, ts = x; sb, bs = (Cpk(os.path.join(j, 'resource.cpk')) for j in (JOGO, jogo))
    a, b = 'resource/chara/%s/%s_%02d.' % (c, c, ts), 'resource/chara/%s/%s_%02d.' % (de, de, tb)
    ma = sb.le(a + 'emm'); nm = nomes_mat([x[0] for x in materiais(ma)]); M, t, falta = emm(ma, bs.le(b + 'emm'), nm)
    o0, o1, tex = sb.le(a + 'emo'), bs.le(b + 'emo'), bs.le(b + 'emb')
    if de == 'PSD':                                      # o tridente acompanha o osso da arma, que gira num dos especiais
        import poseidon_efeitos as pe; o0 = pe.arma(o0, u(o0, 16), esqueleto(o0), pe.medidas(o1, ESCALA[de]), True)
    if de in ('HDS', 'ATG'): import bravos_golpes; o0 = bravos_golpes.corpo(de, o0, o1)
    if de in ('FNR', 'SID', 'BAD', 'MIM', 'HGN', 'SFD', 'TOR', 'ALB', 'HLD'): import alma_golpes; o0 = alma_golpes.corpo(de, o0, o1)     # os 9 de Asgard do Alma (alma_golpes.py)
    if de in {x[0] for x in BRAVOS12}: import bravos12_golpes; o0 = bravos12_golpes.corpo(de, o0, o1)
    if de in ESCALA: o1 = escalado(o1, ESCALA[de])
    O, mapa, rel = emo(o0, o1, len(materiais(M)), nm, {**PARTES.get(de, {}), **PARTES.get('%s_%02d' % (de, tb), {})}, OSSOS.get(de, {}))
    sp = {(m[1], int(m[2])) for l in rel for m in [re.fullmatch(r'(.+): vaga (\d+) sem par, de fora', l)] if m}     # vagas que a colocacao descartou: a conferencia exclui as mesmas
    ts_ = [(m, x) for _, _, v in grupos(O) for _, ms in v.values() for m in ms for x in tiras(O, m)]
    assert {x[1] for _, x in ts_} <= {n for n, _, _ in materiais(M)}, 'material sem definicao: %s' % ({x[1] for _, x in ts_} - {n for n, _, _ in materiais(M)})
    ig, mi, _ = emo(o0, o0, h(o0, 0x22), str); confere_emo(o0, ig, o0, mi, str)          # o proprio modelo do Batalha refeito nao pode mudar
    n = confere_emo(o0, O, o1, mapa, nm, sp); mx = max(len(ms) for _, _, v in grupos(O) for _, ms in v.values())
    lin = ' '.join(('%s_%02d%s <- %s_%02d: %d vertices conferidos, ate %d submodelos por peca |' % (c, ts, suf, de, tb, n, mx), '; '.join(rel), '| materiais mantidos:', ' '.join(falta)))
    return {a[:-1] + suf + '.' + e: d for e, d in (('emo', O), ('emm', M), ('emb', tex))}, t, lin

def main(modo):
    so_teste, sufixo = modo == 'teste', 'b' if modo in ('forma', 'alma', 'todos') else ''
    base = os.path.join(SAI, 'preparo_forma') if sufixo else SAI; VIS, DUPLO = (os.path.join(base, {'alma': 'bravos_alma', 'todos': 'preparo_todos'}.get(modo, 'bravos') + x) for x in ('', '_ptbr'))
    pt.teste(); sb = Cpk(os.path.join(JOGO, 'resource.cpk'))
    L = lista(modo); confere_alma([x for x in L if x[0] == ALMA])
    arq, tec, linhas = {}, set(), []
    with ProcessPoolExecutor(min(10, os.cpu_count())) as ex:
        for d, t, lin in ex.map(converte, L): arq.update(d); tec |= t; print(lin, flush=True)
    S, novas, ref = shaders(tec); print('tecnicas novas:', novas)
    for n, d in S.items():
        z = grava_emz(d); assert zlib.decompress(z[16:], -15) == d; S[n] = z
    if so_teste: return print('teste ok; nada gravado')
    orig = lambda n: re.sub(r'(_\d\d)[a-z]\.', r'\1.', n); assert not sufixo or not set(arq) & set(sb.f)
    fontes = {}
    for n, d in arq.items(): fontes[n] = os.path.join(VIS, *n.split('/')); grava(fontes[n], d)
    for v in (VIS, DUPLO):
        for n, d in S.items(): grava(os.path.join(v, 'archive', 'adam_shader', n + '.emz'), d)
    voz = os.path.join(RAIZ, 'dublagem', 'ptbr'); raiz = os.path.join(voz, 'resource', 'sound_sa'); jogo = {n.lower(): n for n in sb.f}
    vozes = {jogo[os.path.relpath(os.path.join(p, x), voz).replace('\\', '/').lower()]: os.path.join(p, x) for p, _, f in os.walk(raiz) for x in f}
    assert not set(vozes) & set(fontes)
    muda = {n[:-4] for n, c in vozes.items() if open(c, 'rb').read() != sb.le(n)}     # voz ainda igual a do jogo nao entra: vem do resource.cpk
    vozes = {n: c for n, c in vozes.items() if n[:-4] in muda}                        # .acb e .awb do mesmo banco vao sempre juntos
    psd = ({}, {})                                       # golpes, voz e sons do Poseidon: comuns + japones, comuns + portugues (poseidon_golpes.py)
    if modo == 'todos':
        import poseidon_golpes
        com, jp, br, _ = poseidon_golpes.arquivos(sb, Cpk(os.path.join(BRAVOS, 'resource.cpk'))); psd = ({**com, **jp}, {**com, **br}); import bravos_golpes
        for D in bravos_golpes.CFG:
            com, jp, br, _ = bravos_golpes.arquivos(sb, Cpk(os.path.join(BRAVOS, 'resource.cpk')), D); [p.update({**com, **x}) for p, x in zip(psd, (jp, br))]
        import alma_golpes                                # os 9 de Asgard: golpes, efeitos, sons e voz; o corpo deles ja' entra pela lista()
        for D in alma_golpes.CFG:
            com, jp, br, _ = alma_golpes.arquivos(sb, Cpk(os.path.join(ALMA, 'resource.cpk')), Cpk(os.path.join(ALMA, 'localize.cpk')), D); [p.update({**com, **x}) for p, x in zip(psd, (jp, br))]
        assert not any(set(p) & (set(sb.f) | set(fontes) | set(vozes)) for p in psd)
    dub = {}                                             # vozes de batalha do Alma, so no pacote portugues; a dublagem do dono (dublagem/ptbr) entra nas falas que faltam, sem apagar as importadas
    if modo == 'todos':
        import dublagem_batalha, gritos_alma_v1
        dub, rel = dublagem_batalha.arquivos(sb); g, feito, fica = gritos_alma_v1.inimigos(sb, dub); dub.update(g); assert set(dub) <= set(sb.f)
        rel += ['%s: grito em portugues de %s' % x[:2] for x in feito.values()]; print(len(feito), 'gritos de inimigos em portugues', flush=True)
        parcial = {x.split(':')[0] for x in rel if x.startswith('BBA_') and 'ainda ' in x}
        for b in sorted(muda & {n[:-4] for n in dub}):
            dub[b + '.acb'], dub[b + '.awb'], q, fora = dublagem_batalha.junta(sb, b, *({x: le(b + '.' + x) for x in ('acb', 'awb')} for le in (lambda n: open(vozes[n], 'rb').read() if n in vozes else sb.le(n), dub.get)), parcial)
            rel.append('%s: %d falas da dublagem propria, %d de fora por ja terem voz importada' % (b.split('/')[-1], q, fora)); print(rel[-1], flush=True)
        grava(os.path.join(DUPLO, 'DUBLAGEM.txt'), '\n'.join(rel).encode('utf8')); psd[1].update(dub)
    disco = [{n: os.path.join(v, *n.split('/')) for n in p} for v, p in zip((VIS, DUPLO), psd)]
    for p, k in zip(psd, disco):
        for n, d in p.items(): grava(k[n], d)
    for v, f in ((VIS, {**fontes, **disco[0]}), (DUPLO, {**vozes, **fontes, **disco[1]})):
        if modo == 'todos': grava(os.path.join(v, 'formas.txt'), ''.join('%s;00;%s;%s\n' % (c, l, n.strip().replace('|', ';')) for c, l, _, n in EXTRAS).encode('utf8'))
        p = os.path.join(v, 'patch_data.cpk'); s = pacote(sb, f, p); assert os.path.getsize(p) < 2**32; linhas.append('%s  %d arquivos  %d bytes  sha256 %s' % (os.path.relpath(p, RAIZ), len(f), os.path.getsize(p), s))
    linhas.append('\narquivo | original | novo | sha256')
    for n in sorted(fontes): linhas.append('%s | %d | %d%s | %s' % (n, sb.f[orig(n)]['ExtractSize'], len(arq[n]), ' MAIOR' * (len(arq[n]) > sb.f[orig(n)]['ExtractSize']), hashlib.sha256(arq[n]).hexdigest()))
    for i, r in enumerate(('japones', 'portugues')):
        for n in sorted(psd[i]): linhas.append('%s | %s, pacote em %s | %d | %s' % (n, 'dublagem do Alma' if n in dub else 'Poseidon', r, len(psd[i][n]), hashlib.sha256(psd[i][n]).hexdigest()))
    for n in sorted(S):
        o = os.path.join(JOGO, 'archive', 'adam_shader', n + '.emz'); a, b = os.path.getsize(o), len(S[n])
        linhas.append('archive/adam_shader/%s.emz | %d (aberto %d) | %d (aberto %d)%s | %s' % (n, a, len(emz(o)), b, struct.unpack_from('<I', S[n], 8)[0], ' MAIOR' * (b > a), hashlib.sha256(S[n]).hexdigest()))
    txt_ = '\n'.join(linhas) + '\n'; grava(os.path.join(base, {'alma': 'MANIFESTO_bravos_alma.txt', 'todos': 'MANIFESTO_todos.txt'}.get(modo, 'MANIFESTO.txt')), txt_.encode()); print(txt_)

if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['teste'], ['forma'], ['alma'], ['todos']): sys.exit(__doc__)
    main(''.join(sys.argv[1:]))
