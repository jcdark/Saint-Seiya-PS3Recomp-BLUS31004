# -*- coding: utf-8 -*-
"""Pacote da dublagem pt-BR do port.
  python montar_ptbr.py extrair   copia do resource.cpk para ptbr/ os bancos de voz que ainda faltam la
  python montar_ptbr.py montar    gera ptbr/patch_data.cpk com tudo de ptbr/resource/sound_sa e rele byte a byte
  python montar_ptbr.py teste     so o autoteste do formato
So entram nomes que existem no resource.cpk; cada arquivo leva o ID e a ordem de la.
O pacote anterior nunca e' apagado: vira patch_data_antes_DATA.cpk."""
import os, re, struct, sys, time
AQUI = os.path.dirname(os.path.abspath(__file__)); BR = os.path.join(AQUI, 'ptbr')
ORIG = os.path.join(AQUI, '..', 'Extraido', 'resource.cpk'); PAC = os.path.join(BR, 'patch_data.cpk')
VOZ = re.compile(r'resource/sound_sa/(BT_\w+_VC|CNT_BANK|CONG_BANK|(RTT|DEMO|BBA)/\w+)\.(acb|awb)$')
T = {0:'B', 1:'b', 2:'H', 3:'h', 4:'I', 5:'i', 6:'Q', 7:'q', 8:'f', 9:'d', 10:'I'}
al = lambda n, a=2048: (n + a - 1) // a * a

def utf(b):
    """-> (nome, versao, colunas [nome, guarda, tipo, constante], linhas)"""
    assert b[:4] == b'@UTF'
    ver, lin, st, dat, nome, nc, tl, nl = struct.unpack_from('>HHIIIHHI', b, 8)
    S = lambda o: b[8 + st + o:b.index(b'\0', 8 + st + o)].decode('utf-8')
    def val(t, p):
        v, = struct.unpack_from('>' + T[t], b, p)
        return (S(v) if t == 10 else v), p + struct.calcsize(T[t])
    p, cols = 32, []
    for _ in range(nc):
        f, n = struct.unpack_from('>BI', b, p); p += 5; c = None
        if f >> 4 == 3: c, p = val(f & 15, p)
        cols.append((S(n), f >> 4, f & 15, c))
    linhas = []
    for i in range(nl):
        p, r = 8 + lin + i * tl, {}
        for n, g, t, c in cols:
            if g == 5: c, p = val(t, p)
            r[n] = c
        linhas.append(r)
    return S(nome), ver, cols, linhas

def gravar(nome, ver, cols, linhas):
    st, pos = bytearray(), {}
    def s(x):
        if x not in pos: pos[x] = len(st); st.extend(x.encode('utf-8') + b'\0')
        return pos[x]
    s('<NULL>'); s(nome)
    v = lambda t, x: struct.pack('>' + T[t], s(x) if t == 10 else x)
    c = b''.join(struct.pack('>BI', g << 4 | t, s(n)) + (v(t, k) if g == 3 else b'') for n, g, t, k in cols)
    l = b''.join(v(t, r[n]) for r in linhas for n, g, t, k in cols if g == 5)
    tl = sum(struct.calcsize(T[t]) for n, g, t, k in cols if g == 5)
    a = 24 + len(c); d = al(a + len(l) + len(st), 8)
    corpo = struct.pack('>HHIIIHHI', ver, a, a + len(l), d, pos[nome], len(cols), tl, len(linhas)) + c + l + st
    corpo = corpo.ljust(d, b'\0')
    return b'@UTF' + struct.pack('>I', len(corpo)) + corpo

def bloco(b, o):
    n, = struct.unpack_from('<Q', b, o + 8)
    return b[o + 16:o + 16 + n]

def indice(cam):
    with open(cam, 'rb') as f:
        cab = f.read(2048); h = utf(bloco(cab, 0)); r = h[3][0]; f.seek(0); b = f.read(r['ContentOffset'])
    return cab, h, utf(bloco(b, r['TocOffset'])), utf(bloco(b, r['ItocOffset'])), b
caminho = lambda r: r['DirName'] + '/' + r['FileName']

def teste():
    """Refaz as tres tabelas do resource.cpk: tem de sair identico, byte a byte."""
    cab, h, toc, itoc, b = indice(ORIG); r = h[3][0]
    for t, o in ((h, 0), (toc, r['TocOffset']), (itoc, r['ItocOffset'])):
        assert gravar(*t) == bloco(b, o), 'formato diferente do original: ' + t[0]
    print('formato: as 3 tabelas do resource.cpk refeitas identicas')
    return cab, h, toc, itoc

def extrair():
    toc = indice(ORIG)[2]; n = k = 0
    with open(ORIG, 'rb') as f:
        for r in toc[3]:
            c = caminho(r); d = os.path.join(BR, c)
            if not VOZ.match(c): continue
            assert r['FileSize'] == r['ExtractSize'], 'comprimido: ' + c
            if os.path.exists(d): k += 1; continue       # pode ja ser a dublagem: nunca sobrescreve
            os.makedirs(os.path.dirname(d), exist_ok=True)
            f.seek(2048 + r['FileOffset']); x = f.read(r['FileSize']); assert len(x) == r['FileSize'], c
            with open(d + '.tmp', 'wb') as g: g.write(x)
            os.replace(d + '.tmp', d); n += 1
    print('copiados', n, '| ja existiam', k)

def montar():
    cab, h, toc, itoc = teste(); raiz = os.path.join(BR, 'resource', 'sound_sa')
    tem = {os.path.relpath(os.path.join(p, a), BR).replace('\\', '/').lower() for p, _, fs in os.walk(raiz) for a in fs}
    linhas = [dict(r) for r in toc[3] if caminho(r).lower() in tem]   # o Windows nao diferencia; vale o nome do jogo
    sobra = tem - {caminho(r).lower() for r in linhas}
    assert not sobra, 'nomes que o jogo nao tem: %s' % sorted(sobra)[:5]
    assert linhas, 'pasta vazia'
    for r in linhas:
        r['FileSize'] = r['ExtractSize'] = os.path.getsize(os.path.join(BR, caminho(r))); r['FileOffset'] = 0
    monta = lambda m, t, l: m + b'\xff\0\0\0' + struct.pack('<Q', len(t := gravar(*t[:3], l))) + t
    it = sorted(({'ID': r['ID'], 'TocIndex': i} for i, r in enumerate(linhas)), key=lambda x: x['ID'])
    TOC, IT = monta(b'TOC ', toc, linhas), monta(b'ITOC', itoc, it)
    ito = 2048 + al(len(TOC)); cont = pos = ito + al(len(IT))
    for r in linhas: r['FileOffset'] = pos - 2048; pos += al(r['FileSize'])
    TOC = monta(b'TOC ', toc, linhas)
    soma = sum(r['FileSize'] for r in linhas); c = dict(h[3][0])
    c.update(ContentOffset=cont, ContentSize=pos - cont, TocSize=len(TOC), ItocOffset=ito, ItocSize=len(IT),
             EnabledPackedSize=2 * soma, EnabledDataSize=2 * soma, Files=len(linhas))   # 2x como no original
    H = monta(b'CPK ', h, [c]); assert len(H) <= 2042
    tmp = PAC + '.tmp'
    with open(tmp, 'wb') as g:
        g.write(H.ljust(2042, b'\0') + cab[2042:]); g.write(TOC.ljust(ito - 2048, b'\0')); g.write(IT.ljust(cont - ito, b'\0'))
        for r in linhas:
            g.seek(2048 + r['FileOffset'])
            with open(os.path.join(BR, caminho(r)), 'rb') as f: g.write(f.read())
    _, h2, t2, i2, _ = indice(tmp); assert len(t2[3]) == h2[3][0]['Files'] == len(tem)
    assert all(t2[3][x['TocIndex']]['ID'] == x['ID'] for x in i2[3])
    with open(tmp, 'rb') as g:
        for r in t2[3]:
            g.seek(2048 + r['FileOffset'])
            with open(os.path.join(BR, caminho(r)), 'rb') as f: assert g.read(r['FileSize']) == f.read(), caminho(r)
    if os.path.exists(PAC): os.rename(PAC, os.path.join(BR, time.strftime('patch_data_antes_%Y%m%d_%H%M%S.cpk')))
    os.rename(tmp, PAC)
    print('pacote', len(linhas), 'arquivos,', os.path.getsize(PAC), 'bytes; relido e identico a pasta')

if __name__ == '__main__':
    f = {'extrair': extrair, 'montar': montar, 'teste': teste}.get(sys.argv[1] if len(sys.argv) == 2 else '')
    f() if f else sys.exit(__doc__)
