"""Modelo de efeito (.eo.emb) sem animacao de material ou de objeto ganha uma parada.
O jogo original sempre traz as duas; sem uma delas o leitor de animacao fica sem pose e a luta trava (S106).
uso: python vfx_parado_v1.py                 prova contra os 341 modelos do jogo original"""
import struct
from formatos import *
import poseidon_golpes as pg
SEMPRE = 30000                                                             # quadros: sem animacao, o efeito so' acaba quando o golpe manda

def al16(b): return b + bytes(-len(b) % 16)
def esq_obj(emo):
    """esqueleto do .emo -> o do .obj.ema: iguais, menos a marca do cabecalho e o campo 6 dos nos com malha"""
    s = u(emo, 16); n, no, nt = h(emo, s), u(emo, s + 8), u(emo, s + 12)
    p = s + u(emo, s + nt + 4 * (n - 1)); e = bytearray(emo[s:emo.index(b'\0', p) + 1] if b'\0' in emo[p:] else emo[s:] + b'\0'); struct.pack_into('>I', e, 0x34, 1)
    for i in range(n):
        struct.pack_into('>H', e, no + 0x50 * i + 6, 0xffff)
    return bytes(e)
def esq_mat(nomes):
    n = len(nomes); nt = 0x40 + 0x50 * n; e = bytearray(struct.pack('>HHIII', n, 0, 0, 0x40, nt) + bytes(nt - 16)); p = nt + 4 * n; t = b''
    for k in nomes: e += struct.pack('>I', p + len(t)); t += k.encode() + b'\0'
    return bytes(e + t)
def ema(tipo, rotulo, esq, dur, T, V):
    x = bytearray(al16(bytes(0x24) + pg.monta_anim(dur, T, V))); s = len(x); x += al16(esq); t = len(x); x += bytes(10) + bytes([len(rotulo)]) + rotulo + b'\0'
    for no in {k[0] for k in T}: struct.pack_into('>H', x, s + u(x, s + 8) + 0x50 * no + 10, 1)      # campo 10: o no' tem trilha
    struct.pack_into('>4sIII', x, 0, b'#EMA', 0xfffe0020, 0x10000, s); struct.pack_into('>HH', x, 16, 1, tipo); struct.pack_into('>I', x, 32, 0x24); struct.pack_into('>I', x, 0x24 + 12, t - 0x24)
    return bytes(x)
def constante(dur, no, tipo, eixo, v):
    q = struct.pack('>2H', 0, dur - 1) if dur > 255 else bytes([0, dur - 1])
    return [(no, tipo, eixo, 2, q, ((0, 0), (0, 0)))], [struct.pack('>f', v)]
def materiais(emm):
    """[(nome, MatCol1A)]"""
    r = []
    for i in range(h(emm, 16)):
        p = 16 + u(emm, 20 + 4 * i); c = h(emm, p + 0x40); P = {txt(emm, p + 0x44 + 40 * j): emm[p + 0x44 + 40 * j + 32:][:8] for j in range(c)}
        r.append((txt(emm, p), struct.unpack('>f', P['MatCol1A'][4:])[0] if 'MatCol1A' in P else 1.0))
    return r
def completa(itens):
    """itens de um .eo.emb -> os mesmos, na ordem do original, com as animacoes que faltarem"""
    D = {k.rpartition('.eo.')[2]: (k, x) for k, x in itens}
    if 'mat.ema' in D and 'obj.ema' in D: return itens
    raiz = D['emo'][0][:-3]; dur = max([h(D[t][1], u(D[t][1], 32)) for t in ('mat.ema', 'obj.ema') if t in D] or [SEMPRE])
    if 'mat.ema' not in D:
        M = materiais(D['emm'][1]); T, V = [], []
        for i, (_, v) in enumerate(M): a, b = constante(dur, i, 1, 3, v); T += [a[0][:5] + (((0, i), (0, i)),)]; V += b
        D['mat.ema'] = raiz + 'mat.ema', ema(8, b'MATERIAL_ANIMATION', esq_mat([k for k, _ in M]), dur, T, V)
    if 'obj.ema' not in D:
        e = esq_obj(D['emo'][1]); assert h(e, 0) >= 3; m = struct.unpack_from('>3f', e, u(e, 8) + 0x50 * 2 + 0x10); assert abs(sum(c * c for c in m) - 1) < 1e-3, m      # a trilha so' repete a escala 1 do no' 2
        D['obj.ema'] = raiz + 'obj.ema', ema(3, b'StoredFcvPose', e, dur, *constante(dur, 2, 2, 0, 1.0))
    return [D[t] for t in ('emm', 'emo', 'mat.ema', 'obj.ema', 'tex.emb')]

if __name__ == '__main__':
    J = pg.Cpk(pg.JOGO + '/resource.cpk'); n = bom = 0
    for f in J.f:
        if not (f.startswith('resource/vfx/') and f.endswith('Efct.emb')) or len(J.le(f)) < 64: continue
        for k, x in emb(J.le(f)):
            if 'Obj.eo' not in k: continue
            for a, y in emb(x):
                L = emb(y); D = {b.rpartition('.eo.')[2]: z for b, z in L}; n += 1; assert completa(L) is L
                for t, e, tp, r in (('obj.ema', esq_obj(D['emo']), 3, b'StoredFcvPose'), ('mat.ema', None, 8, b'MATERIAL_ANIMATION')):
                    z = D[t]; s = u(z, 12)
                    if e is None: e = esq_mat([txt(z, s + u(z, s + u(z, s + 12) + 4 * i)) for i in range(h(z, s))])
                    fim = ema(tp, r, e, 16, [(b, 1, 3, 2, bytes([0, 15]), ((0, 0), (0, 0))) for b in {k_[0] for k_ in pg.trilhas(z[u(z, 32):s])[1]}], [bytes(4)])
                    g = bytearray(fim[u(fim, 12):]); q = z[s:]      # livres no original: 0x36 do cabecalho (0, 1 ou 2) e, no material, a marca do no' (0 ou 1)
                    for o in [0x36] + [u(q, 8) + 0x50 * i + 10 for i in range(h(q, 0) if t[0] == 'm' else 0)]: g[o:o + 2] = q[o:o + 2]
                    assert g == q, (a, t); bom += 1
            for a, y in emb(x):                                              # tira as duas e refaz
                L = emb(y); R = completa([z for z in L if not z[0].endswith('.ema')]) if h(emb(y)[1][1], u(emb(y)[1][1], 16)) >= 3 else L; assert [k_ for k_, _ in R] == [k_ for k_, _ in L]
    print('modelos', n, '; esqueletos de animacao refeitos iguais aos do jogo:', bom, 'de', 2 * n)
