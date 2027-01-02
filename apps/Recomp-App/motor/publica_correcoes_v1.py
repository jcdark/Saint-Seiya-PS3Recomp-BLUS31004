# -*- coding: utf-8 -*-
"""Tira das correcoes todo texto que ja' existe na conversao limpa: no lugar dele fica so' a posicao.
  python publica_correcoes_v1.py BASE CORRECOES.json SAIDA.json
Cada linha nossa vira texto, [funcao, linha] (linha inteira da conversao; funcao vazia = a mesma) ou {"p": [texto | [linha, coluna, tamanho], ...]}."""
import collections, difflib, json, os, re, sys
from correcoes_v2 import le, partes
CARA = re.compile(rb'ctx->|vm_(read|write)|\bloc_|func_[0-9A-F]{8}|DRAIN_TRAMPOLINE|trap:|\bg_trampoline')
MIN = 14
def pedacos(l, F, dica):
    """parte a linha l nas porcoes que repetem alguma linha de F perto de dica"""
    m = None
    for i in range(max(0, dica - 6), min(len(F), dica + 30)):
        s = difflib.SequenceMatcher(None, l, F[i], False); B = [b for b in s.get_matching_blocks() if b.size >= MIN]; n = sum(b.size for b in B)
        if B and (not m or n > m[0]): m = (n, i, B)
    if not m or m[0] < .45 * len(F[m[1]].strip()): return None     # coincidencia curta: a linha e' nossa
    R = []; p = 0
    for b in m[2]:
        if b.a > p: R.append(l[p:b.a].decode('latin-1'))
        R.append([m[1], b.b, b.size]); p = b.a + b.size
    if p < len(l): R.append(l[p:].decode('latin-1'))
    return {'p': R}
def publica(base, S):
    X = {f: dict(partes(le(os.path.join(base, f)))) for f in S['arquivos']}; G = {}
    for f, A in X.items():
        for k, L in A.items():
            for i, l in enumerate(L):
                if CARA.search(l): G.setdefault(l.strip(), (f, k, i))
    C = collections.Counter(); resto = []
    for f, d in S['arquivos'].items():
        for t in d['trocas']:
            F = X[f][t[0]]; aqui = {}
            for i, l in enumerate(F): aqui.setdefault(l, []).append(i)
            N = []
            for s in t[4]:
                l = s.encode('latin-1')
                if not CARA.search(l): N.append(s); C['nossa'] += 1; continue
                if l in aqui: N.append(['', min(aqui[l], key=lambda i: abs(i - t[1]))]); C['linha daqui'] += 1; continue
                g = G.get(l.strip())
                if g and X[g[0]][g[1]][g[2]] == l and g[0] == f: N.append([g[1], g[2]]); C['linha de outra funcao'] += 1; continue
                if t[2] or g:
                    q = pedacos(l, F, t[1])
                    if q: N.append(q); C['partida'] += 1; continue
                N.append(s); C['nossa que usa o contexto'] += 1; resto.append((f, t[0], t[2], bool(g), s))
            t[4] = N
    return S, C, resto
if __name__ == '__main__':
    S, C, resto = publica(sys.argv[1], json.load(open(sys.argv[2], encoding='utf8')))
    json.dump(S, open(sys.argv[3], 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=0); print(dict(C), os.path.getsize(sys.argv[3]))
    json.dump(resto, open(sys.argv[3] + '.resto', 'w', encoding='utf8'), ensure_ascii=False, indent=0)
