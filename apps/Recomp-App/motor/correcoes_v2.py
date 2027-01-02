# -*- coding: utf-8 -*-
"""Correcoes do port sobre o codigo convertido.
  python correcoes_v2.py extrai BASE EM_USO SAIDA.json     compara a conversao limpa com o codigo em uso
  python correcoes_v2.py aplica BASE SAIDA.json            corrige a pasta BASE no lugar; para se algum trecho nao for o esperado
Cada troca: [funcao, linha dentro dela, quantas linhas saem, impressao digital do que sai, linhas nossas]. O que sai nunca e' gravado.
Na versao publica (publica_correcoes_v1.py), o que ja' existe na conversao limpa aparece so' como posicao."""
import difflib, hashlib, json, os, re, sys
INI = re.compile(rb'^(?:extern "C" )?void (func_[0-9A-F]{8})\(ppu_context\* ctx\)\s*$|^(?:extern "C" )?void (func_[0-9A-F]{8})\(ppu_context\* ctx\)\s*\{', re.M)
H = lambda L: hashlib.sha256(b''.join(L)).hexdigest()[:16]
def le(p): return open(p, 'rb').read().replace(b'\r\n', b'\n')
TRAV = re.compile(rb'(/\* trap: .*?)  ignored \*/')     # o travessao do comentario se perdeu no codigo em uso; so' muda o comentario
def uso_le(p): return TRAV.sub(b'\\1 \x97 ignored */', le(p))
def partes(t):
    m = list(INI.finditer(t)); c = [0] + [x.start() for x in m] + [len(t)]; n = ['(inicio)'] + [(x[1] or x[2]).decode() for x in m]
    return [(k, t[a:b].splitlines(True)) for k, a, b in zip(n, c, c[1:])]
def trocas(a, b):
    """a, b: listas de linhas"""
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]: j += 1
    x, y = a[i:len(a) - j], b[i:len(b) - j]; R = []
    for op, p, q, r, s in difflib.SequenceMatcher(None, x, y, False).get_opcodes():
        if op != 'equal': R.append((i + p, q - p, H(x[p:q]), [l.decode('latin-1') for l in y[r:s]]))
    return R
def extrai(base, uso):
    S = {'arquivos': {}, 'novos': {}}; nb = set(os.listdir(base)); idx = None
    for f in sorted(os.listdir(uso)):
        p = os.path.join(uso, f)
        if not os.path.isfile(p): continue
        if f not in nb: S['novos'][f] = open(p, 'rb').read().decode('latin-1'); continue
        a, b = le(os.path.join(base, f)), uso_le(p)
        if a == b: continue
        A, B = partes(a), partes(b); dB = {}
        T = []; j = 0
        for k, x in A:                                     # funcoes que so' existem no nosso entram no fim da anterior
            assert B[j][0] == k, (f, k, B[j][0])
            y = list(B[j][1]); j += 1
            while j < len(B) and B[j][0] not in SA(A): y += B[j][1]; j += 1
            if x != y: T += [[k, *t] for t in trocas(x, y)]
        assert j == len(B), f; S['arquivos'][f] = {'sha_final': H([b]), 'trocas': T}
    return S
_c = {}
def SA(A):
    if id(A) not in _c: _c.clear(); _c[id(A)] = {k for k, _ in A}
    return _c[id(A)]
def linha(q, k, F):
    """linha nossa -> bytes. F: funcoes da conversao limpa; k: funcao da troca"""
    if isinstance(q, str): return q.encode('latin-1')
    if isinstance(q, list): return F[q[0] or k][q[1]]
    return b''.join(x.encode('latin-1') if isinstance(x, str) else F[k][x[0]][x[1]:x[1] + x[2]] for x in q['p'])
def aplica(base, S):
    for f, d in S['arquivos'].items():
        p = os.path.join(base, f); A = partes(le(p)); D = {}; F = {k: list(x) for k, x in A}
        for k, i, n, h, y in d['trocas']: D.setdefault(k, []).append((i, n, h, y))
        falta = set(D) - {k for k, _ in A}; assert not falta, (f, falta)
        for k, x in A:
            for i, n, h, y in sorted(D.get(k, ()), reverse=True, key=lambda t: t[0]):
                assert H(x[i:i + n]) == h, '%s %s linha %d: o trecho original nao e o esperado' % (f, k, i)
                x[i:i + n] = [linha(l, k, F) for l in y]
        t = b''.join(l for _, x in A for l in x); assert H([t]) == d['sha_final'], f + ': resultado diferente do esperado'
        open(p, 'wb').write(t); print('corrigido', f, len(d['trocas']))
    for f, t in S['novos'].items(): open(os.path.join(base, f), 'xb').write(t.encode('latin-1')); print('novo', f)
if __name__ == '__main__':
    if sys.argv[1] == 'extrai':
        S = extrai(*sys.argv[2:4]); json.dump(S, open(sys.argv[4], 'x', encoding='utf8'), ensure_ascii=False, indent=0)
        for f, d in S['arquivos'].items(): print(f, len(d['trocas']), 'trocas em', len({t[0] for t in d['trocas']}), 'funcoes; linhas nossas', sum(len(t[4]) for t in d['trocas']), '; saem', sum(t[2] for t in d['trocas']))
        print('novos:', list(S['novos']), os.path.getsize(sys.argv[4]), 'bytes')
    else: aplica(sys.argv[2], json.load(open(sys.argv[3], encoding='utf8')))
