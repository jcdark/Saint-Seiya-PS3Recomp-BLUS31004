# -*- coding: utf-8 -*-
"""Tenma (mod de PC do Nando1323 para o Alma dos Soldados) como formas do Seiya, em pacotes de TESTE separados.
  python tenma_formas_v1.py          converte e confere; nao grava nada
  python tenma_formas_v1.py grava    grava visuais/preparo_tenma/todos e todos_ptbr = pacotes em uso + Tenma. Os pacotes em uso so' sao lidos.
O PC guarda os mesmos arquivos do PS3 com os bytes ao contrario. Prova a cada rodada: a Armadura Divina do mod, virada, tem as pecas iguais 'as do disco do Alma."""
import hashlib, io, os, re, shutil, struct, sys, types, zipfile
from concurrent.futures import ProcessPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); sys.dont_write_bytecode = True
import montar as M
from converter import *
import numpy as np
from PIL import Image
P = types.ModuleType('pc'); exec(open(AQUI + '/formatos.py', encoding='utf8').read().replace("'>", "'<"), P.__dict__)      # as mesmas leituras, na ordem do PC
MODS = os.path.expanduser('~/Downloads/Pack_Tenma_Nando_Mods/TENMA'); SAIDA = os.path.join(M.SAI, 'preparo_tenma'); EM_USO = os.path.join(M.SAI, 'preparo_forma')
# letra, comeco do nome do arquivo, modelo dentro dele, traje no Alma, nome PT, nome ES
FORMAS = [('l', 'Tenma de Pegaso - [', 'SEY', 3, 'Tenma: Pégaso', 'Tenma: Pegaso'),
          ('m', 'Tenma de Pegaso - Armadura de Bronze - Dourada', 'SEY', 3, 'Tenma: Pégaso Dourada', 'Tenma: Pegaso Dorada'),
          ('n', 'Tenma - Armadura de Pegaso Final', 'SEY', 7, 'Tenma: Pégaso Final', 'Tenma: Pegaso Final'),
          ('o', 'Tenma - Armadura Divina', 'SEG', 0, 'Tenma: Armadura Divina', 'Tenma: Armadura Divina'),
          ('q', 'Tenma - Roupa de Treino', 'DSE', 3, 'Tenma: Roupa de Treino', 'Tenma: Ropa de Entrenamiento')]

def vira_emo(b):
    r, feito = bytearray(b), set()
    def s(o, k, n=1):
        for q in range(o, o + k * n, k):
            if q not in feito: feito.add(q); r[q:q + k] = b[q:q + k][::-1]
    s(4, 2, 2); s(8, 4, 6); s(0x20, 2, 2); n = P.h(b, 0x20); s(0x24, 4, 1 + n); s(0x20 + P.u(b, 0x24), 4, n)
    for i in range(n):
        g = 0x20 + P.u(b, 0x28 + 4 * i); s(g, 2, 2); s(g + 4, 4, P.h(b, g))
        for j in range(P.h(b, g)):
            if P.u(b, g + 4 + 4 * j): e = g + P.u(b, g + 4 + 4 * j); s(e + 4, 2, 2); s(e + 8, 4, P.h(b, e + 6))
    for m in {m for _, _, v in P.grupos(b) for _, ms in v.values() for m in ms}:
        s(m, 2, 4); s(m + 8, 4, 2); s(m + 16, 2, 2); s(m + 20, 4); s(m + 24, 2, 2); s(m + 28, 4, 13)
        k = m + P.u(b, m + 12); s(k, 4, P.h(b, m + 4))
        for i in range(P.h(b, m + 4)):                       # lista de texturas: quantas; cada uma = 4 bytes soltos (o 2o e' o numero) + 2 floats
            q = m + P.u(b, k + 4 * i); s(q, 2, 2)
            for j in range(P.h(b, q)): s(q + 8 + 12 * j, 4, 2)
        s(m + P.u(b, m + 28), 4, P.h(b, m + 26))
        for p, _, ix, os_ in P.tiras(b, m): s(p, 4, 4); s(p + 16, 2, 3); s(p + 54, 2, len(ix) + len(os_))
        st = P.h(b, m + 18); v0 = m + P.u(b, m + 20); assert st in (52, 64)
        for x in range(v0, v0 + st * P.h(b, m + 16), st): s(x, 4, st // 4)          # cor e ossos do vertice tambem sao palavras
    k = P.u(b, 16); nn = P.h(b, k); s(k, 2, 4); s(k + 8, 4, 14)
    t = next(k + P.u(b, k + 4 * i) for i in range(2, 16) if nomes(b, k, P.u(b, k + 4 * i), nn)); s(t, 4, nn)
    for i in range(nn): o = k + 0x40 + 0x50 * i; s(o, 2, 8); s(o + 16, 4, 16)
    return bytes(r)
def nomes(b, k, off, nn):
    try: return all(re.fullmatch(r'[\w\-.]{2,40}', P.txt(b, k + P.u(b, k + off + 4 * i))) for i in range(nn))
    except (ValueError, struct.error): return False
def vira_emm(b):
    r = bytearray(b)
    def s(o, k): r[o:o + k] = b[o:o + k][::-1]
    for o, k in ((4, 2), (6, 2), (8, 4), (12, 4), (16, 2), (18, 2)): s(o, k)
    for i in range(P.h(b, 16)):
        m = 16 + P.u(b, 20 + 4 * i); s(20 + 4 * i, 4); s(m + 64, 2); s(m + 66, 2)
        for q in range(m + 100, m + 100 + 40 * P.h(b, m + 64), 40): s(q, 4); s(q + 4, 4)
    return bytes(r)

def usos(b):
    """posicao no .emo de cada numero de textura"""
    for m in sorted({m for _, _, v in grupos(b) for _, ms in v.values() for m in ms}):
        for i in range(h(b, m + 4)):
            q = m + u(b, m + u(b, m + 12) + 4 * i)
            for j in range(h(b, q)): yield q + 4 + 12 * j + 1

def corpo(b, m):
    f = max(p - m + 54 + 2 * len(ix) + 2 * len(o) for p, _, ix, o in tiras(b, m)); v = m + u(b, m + 20)
    return b[m:m + 20] + b[m + 24:m + f], b[v:v + h(b, m + 16) * h(b, m + 18)]

def bloco(px):
    c = open(os.path.join(M.RAIZ, 'ferramentas', 'poseidon_artes_montar_v1.py'), encoding='utf8').read(); g = {'np': np, 'struct': struct}
    exec(c[c.index('def dxt5'):c.index('def monta')], g); return g['dxt5'](px)
def blocos(im):
    z = np.asarray(im); a, l = z.shape[:2]; A, L = max(4, (a + 3) // 4 * 4), max(4, (l + 3) // 4 * 4); z = np.pad(z, ((0, A - a), (0, L - l), (0, 0)), 'edge')
    return z.reshape(A // 4, 4, L // 4, 4, 4).swapaxes(1, 2).reshape(-1, 16, 4)
def le_dds(d):
    assert d[:4] == b'DDS '; a, l = struct.unpack_from('<II', d, 12); f = d[84:88]
    if f == b'\0' * 4: assert struct.unpack_from('<5I', d, 88) == (32, 0xff0000, 0xff00, 0xff, 0xff000000); return l, a, f, Image.frombytes('RGBA', (l, a), d[128:128 + 4 * l * a], 'raw', 'BGRA')
    assert f in (b'DXT1', b'DXT5'); return l, a, f, Image.open(io.BytesIO(d)).convert('RGBA')
def textura(ex, d, metade):
    """DDS do PC -> textura do PS3 (cabecalho de 128 bytes + DXT), com niveis menores como as do disco do Alma"""
    l, a, f, im = le_dds(d); mip = l == a and (l == 256 or (l == 2048 and f != b'DXT1'))
    if metade: l, a = l // 2, a // 2; im = im.convert('RGBa').resize((l, a), Image.LANCZOS).convert('RGBA')
    opaca = im.getextrema()[3][0] == 255; um = f == b'DXT1' or opaca; niveis = [(l, a)]
    while mip and niveis[-1] != (1, 1): niveis.append(tuple(max(1, x // 2) for x in niveis[-1]))
    out = b''
    for i, t in enumerate(niveis):
        T = max(1, (t[0] + 3) // 4) * max(1, (t[1] + 3) // 4) * (8 if um else 16)
        if i == 0 and not metade and (f == b'DXT1' or (f == b'DXT5' and not um)): out += d[128:128 + T]; continue          # ja' comprimida: os blocos sao os mesmos nos dois
        px = blocos(im if i == 0 else im.convert('RGBa').resize(t, Image.BOX).convert('RGBA')); c = b''.join(ex.map(bloco, [px[k:k + 2048] for k in range(0, len(px), 2048)]))
        out += b''.join(c[k + 8:k + 16] for k in range(0, len(c), 16)) if um else c; assert len(out) >= T
    n = al(len(out), 128); cab = struct.pack('>6I4BI2H2H2I', 0x020200ff, n, 1, 0, 128, len(out), 0x86 if um else 0x88, len(niveis), 2, 0, 0xaae4, l, a, 1, 0, 0, 0)
    r = cab.ljust(128, b'\0') + out.ljust(n, b'\0')
    v = Image.open(io.BytesIO(d[:12] + struct.pack('<II', a, l) + d[20:76] + struct.pack('<2I4s5I', 32, 4, b'DXT1' if um else b'DXT5', 0, 0, 0, 0, 0) + d[108:128] + out)).convert('RGBA')
    p, q = (np.asarray(x).astype(int) for x in (im, v)); w = p[..., 3:] / 255; erro = (np.abs(p - q)[..., :3] * w).mean(); assert erro < 4 and np.abs(p - q)[..., 3].mean() < 3, erro
    return r, '%dx%d %s n%d erro %.2f' % (l, a, 'DXT1' if um else 'DXT5', len(niveis), erro)
def monta_emb(modelo, L):
    n = len(L); t = 32 + 8 * n; p = al(t, 128); tab, dad = b'', b''
    for i, x in enumerate(L): tab += struct.pack('>II', p + len(dad) - 32 - 8 * i, len(x)); dad += x; assert len(x) % 128 == 0
    return (modelo[:12] + struct.pack('>I', n) + modelo[16:24] + struct.pack('>II', 32, 0) + tab).ljust(p, b'\0') + dad

def main(grava):
    sb, alma = M.Cpk(os.path.join(M.JOGO, 'resource.cpk')), M.Cpk(os.path.join(M.ALMA, 'resource.cpk')); novos, feito = {}, {}
    a = 'resource/chara/SEY/SEY_00'; o0, ma = sb.le(a + '.emo'), sb.le(a + '.emm'); nm = nomes_mat([x[0] for x in materiais(ma)]); tem = {x.split()[0].decode() for p in ('todos', 'todos_ptbr') for x in M.sds(M.emz(os.path.join(EM_USO, p, 'archive', 'adam_shader', 'setting_technique.emz')))}
    with ProcessPoolExecutor(min(12, os.cpu_count() - 2)) as ex:
        for letra, ini, c, tr, pt_, es in FORMAS:
            arq, = [x for x in os.listdir(MODS) if x.startswith(ini)]; z = zipfile.ZipFile(os.path.join(MODS, arq)); le = lambda e: z.read('%s.%s' % (c, e))
            b, mm, D = vira_emo(le('emo')), vira_emm(le('emm')), [d for _, d in P.emb(le('emb'))]; ref = alma.le('resource/chara/%s/%s_%02d.emo' % (c, c, tr))
            G = {(g, x): ms for g, _, v in grupos(ref) for x, (_, ms) in v.items()}; ig = n = 0
            for g, _, v in grupos(b):
                for x, (_, ms) in v.items():
                    for i, m in enumerate(ms): n += 1; q = G.get((g, x), []); ig += i < len(q) and corpo(b, m) == corpo(ref, q[i])
            print('\n%s  %s: %d de %d pecas identicas as do disco do Alma' % (letra, pt_, ig, n)); assert c != 'SEG' or ig == n
            pos = list(usos(b)); so = {}                      # texturas repetidas ou sem uso ficam de fora; os numeros sao refeitos
            for p in pos: so.setdefault(hashlib.sha256(D[b[p]]).digest(), b[p])
            ordem = sorted(so.values()); novo = {i: ordem.index(so[hashlib.sha256(D[i]).digest()]) for i in {b[p] for p in pos}}; b = bytearray(b)
            for p in pos: b[p] = novo[b[p]]
            b = bytes(b); grandes = [i for i in ordem if le_dds(D[i])[0] == 2048]; soma, T = 0, []
            for i in ordem:
                k = (hashlib.sha256(D[i]).digest(), len(grandes) > 2 and i in grandes[2:])                   # as duas principais inteiras; as outras de 2048 pela metade
                if k not in feito: feito[k] = textura(ex, *(D[i], k[1]))
                T.append(feito[k][0]); print('   textura %d <- %d: %s' % (len(T) - 1, i, feito[k][1]), flush=True)
            tex = monta_emb(alma.le('resource/chara/%s/%s_%02d.emb' % (c, c, tr)), T); assert [d for _, d in emb(tex)] == T
            X, tec, _ = emm(ma, mm, nm); assert tec <= tem, tec - tem
            O, mapa, rel = emo(o0, b, len(materiais(X)), nm, {**PARTES.get(c, {}), **PARTES.get('%s_%02d' % (c, tr), {})}, OSSOS.get(c, {})); nv = M.confere_emo(o0, O, b, mapa, nm)
            assert {t[1] for _, _, v in grupos(O) for _, ms in v.values() for m in ms for t in tiras(O, m)} <= {x[0] for x in materiais(X)} and max(O[p] for p in usos(O)) < max(len(T), len(emb(sb.le(a + '.emb'))))
            vis = {O[p] for _, _, v in grupos(O) for _, ms in v.values() for m in ms if any(len(set(t[2])) > 2 for t in tiras(O, m)) for i in range(h(O, m + 4)) for q in [m + u(O, m + u(O, m + 12) + 4 * i)] for p in range(q + 5, q + 5 + 12 * h(O, q), 12)}
            assert vis <= set(range(len(T)))
            # peca vazia (do Batalha, sem desenho) nao pode citar textura que nao existe aqui
            O = bytearray(O)
            for p in usos(O):
                if O[p] >= len(T): O[p] = 0
            novos.update({a + letra + '.emo': bytes(O), a + letra + '.emm': X, a + letra + '.emb': tex})
            print('   %d vertices conferidos; %d texturas, %.1f MB (Seiya do Batalha: %.1f); %s' % (nv, len(T), len(tex) / 1e6, sb.f[a + '.emb']['ExtractSize'] / 1e6, '; '.join(x for x in rel if 'vazia' in x or 'fora' in x)), flush=True)
    if not grava: return novos
    assert not os.path.exists(SAIDA), SAIDA + ' ja existe: nada sobrescrito'
    for p in ('todos', 'todos_ptbr'):
        de, para = os.path.join(EM_USO, p), os.path.join(SAIDA, p); x = M.Cpk(os.path.join(de, 'patch_data.cpk')); assert not set(novos) & (set(x.f) | set(sb.f)); tmp = para + '_tmp'; os.makedirs(tmp); fontes = {}
        for i, n in enumerate(sorted(set(x.f) | set(novos))):
            fontes[n] = '%s/%05d' % (tmp, i)
            with open(fontes[n], 'wb') as f: f.write(novos[n] if n in novos else x.le(n))
        sha = M.pacote(sb, fontes, os.path.join(para, 'patch_data.cpk')); y = M.Cpk(os.path.join(para, 'patch_data.cpk')); assert set(y.f) == set(fontes) and os.path.getsize(y.c) < 2**32
        for n in y.f: assert y.le(n) == (novos[n] if n in novos else x.le(n)), n
        for i in fontes.values(): os.remove(i)
        os.rmdir(tmp); shutil.copytree(os.path.join(de, 'archive'), os.path.join(para, 'archive'))
        t = open(os.path.join(de, 'formas.txt'), encoding='utf8').read(); t += '' if t.endswith('\n') else '\n'
        with open(os.path.join(para, 'formas.txt'), 'w', encoding='utf8', newline='\n') as f: f.write(t + ''.join('SEY;00;%s;%s;%s\n' % (l, a_, b_) for l, _, _, _, a_, b_ in FORMAS))
        print('%s: %d arquivos (em uso: %d), sha256 %s' % (p, len(y.f), len(x.f), sha), flush=True)

if __name__ == '__main__': main(sys.argv[1:] == ['grava'])
