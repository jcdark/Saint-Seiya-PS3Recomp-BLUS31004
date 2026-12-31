# -*- coding: utf-8 -*-
"""Leitura dos formatos de personagem (EMO, EMM, EMB, EMZ, SDS) do Batalha e do Bravos. So le; nao grava nada.
Os campos foram deduzidos comparando os arquivos dos dois jogos; ver LEIA-ME.md."""
import re, struct, zlib
u = lambda b, o: struct.unpack_from('>I', b, o)[0]
h = lambda b, o: struct.unpack_from('>H', b, o)[0]
al = lambda n, a=16: (n + a - 1) // a * a
txt = lambda b, o: b[o:b.index(b'\0', o)].decode('latin1')

def esqueleto(b):
    """-> nomes dos nos, na ordem. A animacao do Batalha usa essa ordem."""
    s = u(b, 16); n = h(b, s)
    for i0 in range(2, 16):
        off = u(b, s + 4 * i0)
        try:
            r = [txt(b, s + u(b, s + off + 4 * i)) for i in range(n)]
            if all(re.fullmatch(r'[\w\-.]{2,40}', x) for x in r): return r
        except (ValueError, struct.error): pass
    raise ValueError('esqueleto nao reconhecido')

def no(b, i):
    """-> (pai, matriz) do no i"""
    o = u(b, 16) + 0x40 + 0x50 * i
    return struct.unpack_from('>h', b, o)[0], struct.unpack_from('>16f', b, o + 16)

def tiras(b, m):
    """submodelo em m -> [(pos, material, indices, ossos)]"""
    t = m + u(b, m + 28); r = []
    for i in range(h(b, m + 26)):
        p = m + u(b, t + 4 * i); ni, nb = struct.unpack_from('>HH', b, p + 18)
        r.append((p, b[p + 22:p + 54].split(b'\0')[0].decode(), struct.unpack_from('>%dH' % ni, b, p + 54),
                  struct.unpack_from('>%dH' % nb, b, p + 54 + 2 * ni)))
    return r

def grupos(b):
    """-> [(nome, vagas, {vaga: (no, [submodelos])})]"""
    n = h(b, 0x20); tn = 0x20 + u(b, 0x24); r = []
    for i in range(n):
        g = 0x20 + u(b, 0x28 + 4 * i); k = h(b, g); v = {}
        for j in range(k):
            if not u(b, g + 4 + 4 * j): continue
            e = g + u(b, g + 4 + 4 * j); assert b[e:e + 4] == b'#EMG'
            v[j] = h(b, e + 4), [e + u(b, e + 8 + 4 * q) for q in range(h(b, e + 6))]
        r.append((txt(b, 0x20 + u(b, tn + 4 * i)), k, v))
    return r

def materiais(b):
    """-> [(nome, tecnica, bytes do material)]"""
    n = h(b, 16); of = [16 + u(b, 20 + 4 * i) for i in range(n)] + [len(b)]
    r = []
    for i in range(n):
        m = b[of[i]:of[i + 1]]; assert len(m) == 68 + 40 * h(m, 64), 'material de tamanho inesperado'
        r.append((m[:32].split(b'\0')[0].decode(), m[32:64].split(b'\0')[0].decode(), m))
    return r

def emz(c): 
    b = open(c, 'rb').read(); r = zlib.decompress(b[16:], -15)
    assert b[:4] == b'#EMZ' and struct.unpack_from('<I', b, 8)[0] == len(r); return r

def emb(b):
    n, t, nt = u(b, 12), u(b, 24), u(b, 28)
    return [(txt(b, u(b, nt + 4 * i)) if nt else str(i), b[t + 8 * i + u(b, t + 8 * i):][:u(b, t + 8 * i + 4)]) for i in range(n)]

def sds(b):
    n, t = u(b, 12), u(b, 16); of = [u(b, t + 4 * i) for i in range(n)] + [len(b)]
    return [b[of[i]:of[i + 1]] for i in range(n)]
