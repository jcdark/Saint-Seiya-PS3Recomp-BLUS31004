# -*- coding: utf-8 -*-
"""Armadura que some (contorno preto no Seiya Alma, estrela do escudo do Shiryu Divino): a textura base do Alma/Bravos guarda outra coisa na transparencia
e o sombreador do Batalha descarta abaixo de 0,50. Sobe para >= 0,53, inclusive o zero (sao gravuras e pecas inteiras, nao buracos); so' nos modelos externos o zero fica.
So' os blocos que pecas de armadura (material Spc*) usam e que pele, cabelo e olhos nao usam.   python alfa_armadura_v2.py grava todos|todos_ptbr"""
import os, subprocess, sys, tempfile
ARG = sys.argv[1:]
from modelo_externo_v2 import *
from PIL import Image, ImageDraw, ImageFilter

def usos(o, te, ts):
    """por textura base: (blocos usados por armadura, blocos usados por pele/cabelo/olho), em mascaras do tamanho da textura em blocos"""
    R = {}
    for g, _, v in grupos(o):
        for _, (_, ms) in v.items():
            for m in ms:
                nv, st = h(o, m + 16), h(o, m + 18); uv = np.frombuffer(o, 'u1', nv * st, m + u(o, m + 20)).reshape(nv, st)[:, 24:32].copy().view('>f4').astype(float); nl = h(o, m + 4); tl = m + u(o, m + 12)
                for tp, mat, ix, _ in tiras(o, m):
                    k = h(o, tp + 16); lp = m + u(o, tl + 4 * (k if k < nl else 0)); T = da_tira(ix)
                    if not h(o, lp) or not T or o[lp + 5] not in ts: continue
                    i = o[lp + 5]; W, H = ts[i]
                    if i not in R: R[i] = [Image.new('1', (W, H)) for _ in 'ab']
                    q = uv[np.array(T)]; q = q - np.floor(q.mean(1, keepdims=True)); D = ImageDraw.Draw(R[i][0 if te.get(mat, '?').startswith('Spc') and mat not in BL else 1])
                    for t in q * (W, H): D.polygon([(float(x) - .5, float(y) - .5) for x, y in t], fill=1, outline=1)
    f = lambda m: np.asarray(m.convert('L').filter(ImageFilter.MaxFilter(3))) > 0
    return {i: f(a) & ~f(b) for i, (a, b) in R.items()}
BL = {}
EXT = {'%s_00%s' % (C['cod'], C['letra']) for C in MODELOS.values()}      # modelos externos: transparencia zero pode ser recorte de verdade
def sobe(d, masc, zeros=True):
    """(textura nova, blocos mudados); so' BC3"""
    ini = struct.unpack_from('>I', d, 16)[0]; a = np.frombuffer(d, 'u1')[ini:]; n = len(a) // 16; b = a[:n * 16].reshape(n, 16).copy()
    a0, a1 = b[:, 0].astype(int), b[:, 1].astype(int); bits = np.unpackbits(b[:, 2:8], axis=1, bitorder='little').reshape(n, 16, 3); ix = bits[..., 0] + 2 * bits[..., 1] + 4 * bits[..., 2]
    m8 = a0 > a1; p = np.zeros((n, 8), int); p[:, 0] = a0; p[:, 1] = a1
    for i in range(2, 8): p[:, i] = np.where(m8, ((8 - i) * a0 + (i - 1) * a1) // 7, ((6 - i) * a0 + (i - 1) * a1) // 5 if i < 6 else (0 if i == 6 else 255))
    v = np.take_along_axis(p, ix.astype(int), 1); mi = v.min(1); q = (mi >= (0 if zeros else 16)) & (mi < 136); K = []; k = masc
    while sum(map(len, K)) < n:
        K.append(k.ravel()); H, W = k.shape
        if H > 1 and W > 1: k = k.reshape(H // 2, 2, W // 2, 2).any((1, 3))
    q &= np.concatenate(K)[:n]
    n0 = np.where(m8, np.maximum(a0, 137), np.maximum(a0, 136)); n1 = np.maximum(a1, 136); b[q, 0] = n0[q]; b[q, 1] = n1[q]; z = q & ~m8 & (ix == 6).any(1); b[z, :2] = 255; b[z, 2:8] = 0
    return d[:ini] + b.tobytes() + d[ini + n * 16:], int(q.sum())
def modelo(le, b):
    e = le(b + '.emb'); L = emb(e); BL.clear(); te = {}
    for n, t, m in materiais(le(b + '.emm')): te[n] = t; BL.update({n: 1} if b'AlphaBlend' in m else {})
    ts = {}
    for i, (_, d) in enumerate(L):
        if len(d) >= 40 and d[24] & 0x9f == 0x88: W, H = struct.unpack_from('>HH', d, 32); ts[i] = (W // 4, H // 4)
    U = usos(le(b + '.emo'), te, ts); s = bytearray(e); tot = 0
    for i, w in sorted(U.items()):
        d = L[i][1]
        nd, k = sobe(d, w, os.path.basename(b) not in EXT); assert len(nd) == len(d)
        if k: p = e.find(d); assert p > 0; s[p:p + len(d)] = nd; tot += k
    return bytes(s), tot
if __name__ == '__main__' and ARG[:1] == ['grava']:
    p = ARG[1]; pai = os.path.join(M.RAIZ, 'visuais/preparo_tenma'); sb = M.Cpk(os.path.join(M.JOGO, 'resource.cpk')); atual = '%s/%s/patch_data.cpk' % (pai, p); antes = os.stat(atual); a = M.Cpk(atual); novos = {}
    for n in sorted(a.f):
        if n.startswith('resource/chara/') and n.endswith('.emo') and all(n[:-3] + e in a.f for e in ('emb', 'emm')):
            try: d, k = modelo(a.le, n[:-4])
            except (AssertionError, struct.error, IndexError) as x: print('fora', n, repr(x)); continue
            if k: novos[n[:-3] + 'emb'] = d
    print(p, len(novos), 'modelos mudam', flush=True); le = lambda n: novos.get(n) or a.le(n)
    with tempfile.TemporaryDirectory(dir=pai, prefix='tmp_alfa_') as tmp:
        fontes = {}
        for i, n in enumerate(sorted(a.f)):
            fontes[n] = '%s/%05d' % (tmp, i); open(fontes[n], 'wb').write(le(n))
        novo = tmp + '/saida/patch_data.cpk'; sha = M.pacote(sb, fontes, novo); assert os.path.getsize(novo) < 2**32; b = M.Cpk(novo); assert set(b.f) == set(a.f)
        for n in a.f: assert b.le(n) == le(n), n
        assert 'SaintSeiyaRecomp' not in subprocess.run('tasklist', capture_output=True, text=True, errors='ignore').stdout, 'feche o jogo antes'
        agora = os.stat(atual); assert (agora.st_mtime_ns, agora.st_size) == (antes.st_mtime_ns, antes.st_size), 'outra conversa mexeu no pacote'
        k = 1
        while os.path.exists(g := '%s/antigos/%s_antes_alfa_%d' % (pai, p, k)): k += 1
        os.makedirs(g); os.rename(atual, g + '/patch_data.cpk'); os.rename(novo, atual)
    print('%s: %d arquivos, sha256 %s; anterior em %s' % (p, len(b.f), sha, g), flush=True)
