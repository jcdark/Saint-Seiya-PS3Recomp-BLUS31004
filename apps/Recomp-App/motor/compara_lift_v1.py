# -*- coding: utf-8 -*-
"""Compara duas conversoes do jogo (so' leitura).
  python compara_lift_v1.py NOVA EM_USO        diz, arquivo por arquivo, se e' igual e, se nao, quais funcoes mudam"""
import hashlib, os, re, sys
from concurrent.futures import ThreadPoolExecutor
A, B = sys.argv[1:3]
INI = re.compile(rb'^(?:extern "C" )?void (func_[0-9A-F]{8})\(ppu_context\* ctx\)\s*$|^(?:extern "C" )?void (func_[0-9A-F]{8})\(ppu_context\* ctx\)\s*\{', re.M)
def le(p): return open(p, 'rb').read().replace(b'\r\n', b'\n')
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while x := f.read(1 << 24): h.update(x)
    return h.hexdigest()
def funcoes(t):
    m = list(INI.finditer(t)); R = {'(inicio)': t[:m[0].start()] if m else t}
    for a, b in zip(m, m[1:] + [None]): R[(a[1] or a[2]).decode()] = t[a.start():b.start() if b else len(t)]
    return R
if __name__ == '__main__':
    na, nb = ({f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))} for d in (A, B))
    print('so na nova:', sorted(na - nb)); print('so na em uso:', sorted(nb - na)); C = sorted(na & nb)
    with ThreadPoolExecutor(8) as e: H = list(e.map(lambda f: (sha(os.path.join(A, f)), sha(os.path.join(B, f))), C))
    dif = [f for f, (x, y) in zip(C, H) if x != y]; print(len(C) - len(dif), 'arquivos identicos;', len(dif), 'diferentes')
    for f in dif:
        x, y = le(os.path.join(A, f)), le(os.path.join(B, f))
        if x == y: print(' ', f, 'so quebra de linha'); continue
        if not f.endswith('.cpp'): print(' ', f, len(x), len(y)); continue
        fx, fy = funcoes(x), funcoes(y); mud = [k for k in fx if k in fy and fx[k] != fy[k]]
        print(' ', f, 'funcoes', len(fx), len(fy), '| mudaram', len(mud), '| so na nova', len(set(fx) - set(fy)), '| so na em uso', len(set(fy) - set(fx)), mud[:6])
