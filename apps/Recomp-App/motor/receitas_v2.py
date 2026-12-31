# -*- coding: utf-8 -*-
"""Receita: como refazer um arquivo do pacote a partir de arquivos dos discos da pessoa.
Guarda so' de onde copiar, a diferenca em relacao ao original e os bytes nossos. Sem os discos nao gera nada.
Usado por gera_receitas (aqui) e pelo aplicativo (que so' aplica)."""
import ctypes, hashlib, lzma, os, struct
import numpy as np
N = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nativo', 'nativo_v3.dll'))
N.compara.restype = ctypes.c_int64
I = ctypes.c_int64
CAB = '<4sIIIIQQQQ'
FILTRO = [dict(id=lzma.FILTER_LZMA2, preset=6)]


def crilayla(d):
    if d[:8] != b'CRILAYLA':
        return d
    o = ctypes.create_string_buffer(struct.unpack_from('<I', d, 8)[0] + 256)
    if N.crilayla(d, I(len(d)), o, I(len(o))):
        raise ValueError('arquivo comprimido danificado')
    return o.raw


def _zonas(alvo):
    """Modelo (EMO): trechos de vertices com a tangente calculada pelo conversor. A receita leva so' o lugar deles."""
    if alvo[:4] != b'#EMO':
        return np.empty(0, np.int64)
    u = lambda o: struct.unpack_from('>I', alvo, o)[0]; h = lambda o: struct.unpack_from('>H', alvo, o)[0]
    Z = []
    for i in range(h(0x20)):
        g = 0x20 + u(0x28 + 4 * i)
        for j in range(h(g)):
            if not u(g + 4 + 4 * j):
                continue
            e = g + u(g + 4 + 4 * j)
            for q in range(h(e + 6)):
                m = e + u(e + 8 + 4 * q)
                if h(m + 18) == 64:
                    Z.append((m + u(m + 20), h(m + 16)))
    z = np.array(Z, np.int64).ravel(); ok = np.zeros(int(z[1::2].sum()) if len(z) else 0, np.uint8); d = ctypes.create_string_buffer(alvo, len(alvo))
    if N.tangentes(d, I(len(alvo)), z.ctypes.data_as(ctypes.c_void_p), I(len(z) // 2), 0, ok.ctypes.data_as(ctypes.c_void_p)):
        return np.empty(0, np.int64)
    R, k = [], 0
    for p, n in Z:
        c = np.flatnonzero(np.diff(np.concatenate([[0], ok[k:k + n], [0]]))).reshape(-1, 2); k += n
        R += [(p + 64 * int(a), int(b - a)) for a, b in c]
    return np.array(R, np.int64).ravel()


def _tangentes(d, z):
    b = ctypes.create_string_buffer(d, len(d)); z = np.ascontiguousarray(z)
    if N.tangentes(b, I(len(d)), z.ctypes.data_as(ctypes.c_void_p), I(len(z) // 2), 1, None):
        raise ValueError('receita danificada')
    return b.raw


def faz(fonte, alvo):
    """-> (receita, bytes copiados que mudaram, bytes sem origem)"""
    inteiro, z = alvo, _zonas(alvo)
    if len(z):
        b = np.frombuffer(bytearray(alvo), np.uint8)
        for p, k in z.reshape(-1, 2):
            b[p:p + 64 * k].reshape(-1, 64)[:, 32:44] = 0
        alvo = b.tobytes()
    n = len(alvo); m = n // 8 + 16
    ops = np.empty(3 * m, np.int64); dif, lit = np.empty(n + 1, np.uint8), np.empty(n + 1, np.uint8); t = (I * 2)()
    P = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    k = N.compara(fonte, I(len(fonte)), alvo, I(n), P(ops), I(m), P(dif), P(lit), t)
    assert k >= 0, k
    ops, dif, lit = ops[:3 * k], dif[:t[0]], lit[:t[1]]
    # origem relativa ao fim da copia anterior: numeros pequenos, comprime melhor
    q = ops.reshape(-1, 3).copy(); fim = np.concatenate([[0], (q[:, 2] + q[:, 1])[:-1]]) if k else np.empty(0, np.int64); q[:, 2] -= fim
    z = [lzma.compress(x, lzma.FORMAT_RAW, filters=FILTRO) for x in (q.T.astype('<i8').tobytes(), dif.tobytes(), lit.tobytes(), z.astype('<i8').tobytes())]
    r = struct.pack(CAB, b'RCT2', k, len(z[0]), len(z[1]), len(z[2]), len(fonte), n, t[0], t[1]) + b''.join(z)
    assert aplica(r, fonte) == inteiro
    return r, int(np.count_nonzero(dif)), int(t[1])


def aplica(r, fonte):
    g, k, a, b, c, ns, n, nd, nl = struct.unpack_from(CAB, r)
    if g != b'RCT2' or ns != len(fonte):
        raise ValueError('receita ou origem errada')
    p = struct.calcsize(CAB)
    x, dif, lit, z = (lzma.decompress(y, lzma.FORMAT_RAW, filters=FILTRO) for y in (r[p:p + a], r[p + a:p + a + b], r[p + a + b:p + a + b + c], r[p + a + b + c:]))
    q = np.frombuffer(x, '<i8').reshape(3, k).T.astype(np.int64)
    # desfaz o relativo: origem = delta + (origem + copia) anterior
    q = q.copy(); q[:, 2] = np.cumsum(q[:, 2] + np.concatenate([[0], q[:-1, 1]])) if k else q[:, 2]
    q = np.ascontiguousarray(q); o = ctypes.create_string_buffer(n)
    if N.aplica(fonte, I(len(fonte)), q.ctypes.data_as(ctypes.c_void_p), I(k), dif, I(len(dif)), lit, I(len(lit)), o, I(n)):
        raise ValueError('receita danificada')
    return _tangentes(o.raw, np.frombuffer(z, '<i8')) if z else o.raw
