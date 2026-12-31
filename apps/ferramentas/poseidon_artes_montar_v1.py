# Artes do Poseidon (arte/poseidon/*.png) -> arte/poseidon/pronto/*.dxt5, que o port le ao abrir o Versus; nao precisa compilar de novo.
# Cada arquivo e' a folha do jogo com as celulas do Poseidon desenhadas: 16 bytes (largura, altura, soma da folha original, tamanho) + DXT5.
# So' uso local: tem imagem do jogo, nunca vai para o repositorio.
# uso: python poseidon_artes_montar_v1.py [--saida PASTA_NOVA]     (mudou uma arte? apague ou renomeie a pasta pronto e rode de novo)
import io, os, struct, sys
import numpy as np
from PIL import Image
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI); ART = RAIZ + '/arte/poseidon/'; sys.path.insert(0, RAIZ + '/dublagem'); sys.dont_write_bytecode = True
import montar_ptbr as m
saida = sys.argv[sys.argv.index('--saida') + 1] if '--saida' in sys.argv else ART + 'pronto'
def soma(d):                                                # a mesma conta de tex_csum, em rsx_d3d12_backend.c
    h = 2166136261
    for i in range(0, len(d) - 3, len(d) // 1024 if len(d) > 4096 else 4): h = (h ^ struct.unpack_from('<I', d, i)[0]) * 16777619 & 0xFFFFFFFF
    return h
def abre(n, w, h):
    im = Image.open(ART + n + '.png').convert('RGBA'); a = np.asarray(im)[..., 3]
    assert im.size == (w, h), '%s: precisa ter %dx%d, tem %dx%d' % (n, w, h, *im.size)
    assert a.min() == 0 and (a == 0).mean() > .3, n + ': o fundo precisa ser transparente'
    return im
def folha(lingua, arq, k):
    with open(m.ORIG, 'rb') as o:
        for r in m.indice(m.ORIG)[2][3]:
            if m.caminho(r).endswith('/%s/%s.emb' % (lingua, arq)): o.seek(2048 + r['FileOffset']); b = o.read(r['FileSize']); break
    t = struct.unpack('>I', b[24:28])[0]; a, s = struct.unpack('>2I', b[t + k * 8:t + k * 8 + 8]); h = b[t + k * 8 + a:t + k * 8 + a + s]
    w, alt = struct.unpack('>2H', h[32:36]); assert h[24] & 0x9F == 0x88 and h[25] == 1
    return w, alt, h[128:128 + w * alt]
def dds(w, h, d):
    c = b'DDS ' + struct.pack('<7I44x', 124, 0x1007, h, w, 0, 0, 0) + struct.pack('<2I4s5I', 32, 4, b'DXT5', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    return Image.open(io.BytesIO(c + d)).convert('RGBA')
def dxt5(px):                                               # px: blocos x 16 x RGBA. O compressor do PIL deixa quadrados no retrato; este ajusta as duas cores de cada bloco
    px = px.astype(float); n = len(px); c, a = px[..., :3], px[..., 3]; w = np.maximum(a, .5)[..., None]; w = w / w.sum(1, keepdims=True)
    F = lambda v: (np.clip(np.rint(v * [31, 63, 31] / 255), 0, [31, 63, 31])).astype(int)           # 5:6:5
    A = lambda q: np.stack([q[:, 0] << 3 | q[:, 0] >> 2, q[:, 1] << 2 | q[:, 1] >> 4, q[:, 2] << 3 | q[:, 2] >> 2], 1).astype(float)
    T = np.array([1, 0, 2 / 3, 1 / 3]); melhor = np.full(n, np.inf); M0 = np.zeros((n, 3), int); M1 = M0.copy(); MI = np.zeros((n, 16), int)
    def tenta(e0, e1):
        q0, q1 = F(e0), F(e1); p0, p1 = A(q0), A(q1); pal = p0[:, None] * T[:, None] + p1[:, None] * (1 - T[:, None])
        d = ((c[:, :, None] - pal[:, None]) ** 2).sum(-1); k = d.argmin(-1); e = (np.take_along_axis(d, k[..., None], 2)[..., 0] * w[..., 0]).sum(1)
        m = e < melhor; melhor[m] = e[m]; M0[m] = q0[m]; M1[m] = q1[m]; MI[m] = k[m]; return k
    med = (c * w).sum(1); r = c - med[:, None]; cov = np.einsum('nki,nkj->nij', r * w, r); _, vec = np.linalg.eigh(cov)
    for eixo in (2, 1):
        t = np.einsum('nki,ni->nk', r, vec[..., eixo])
        for aperta in (0, .06, .15):
            lo, hi = t.min(1), t.max(1); g = (hi - lo) * aperta; e0, e1 = med + vec[..., eixo] * (hi - g)[:, None], med + vec[..., eixo] * (lo + g)[:, None]
            for _ in range(10):                             # minimos quadrados: com os indices fixos, quais sao as duas melhores cores
                k = tenta(e0, e1); u = T[k][..., None]; v = 1 - u
                aa, bb, ab = (w * u * u).sum((1, 2)), (w * v * v).sum((1, 2)), (w * u * v).sum((1, 2)); x, y = (w * u * c).sum(1), (w * v * c).sum(1); det = aa * bb - ab * ab; ok = det > 1e-6; D = np.where(ok, det, 1)[:, None]
                e0 = np.where(ok[:, None], (x * bb[:, None] - y * ab[:, None]) / D, e0).clip(0, 255); e1 = np.where(ok[:, None], (y * aa[:, None] - x * ab[:, None]) / D, e1).clip(0, 255)
    v0, v1 = (q[:, 0] << 11 | q[:, 1] << 5 | q[:, 2] for q in (M0, M1)); tr = v0 < v1; v0[tr], v1[tr] = v1[tr], v0[tr].copy(); MI[tr] ^= 1; MI[v0 == v1] = 0
    a0, a1 = a.max(1).astype(int), a.min(1).astype(int); P = np.stack([a0, a1] + [((7 - i) * a0 + i * a1) / 7 for i in range(1, 7)], 1); ka = np.abs(a[:, :, None] - P[:, None]).argmin(-1); ka[a0 == a1] = 0
    o = bytearray()
    for i in range(n): o += bytes((a0[i], a1[i])) + sum(int(x) << 3 * z for z, x in enumerate(ka[i])).to_bytes(6, 'little') + struct.pack('<2HI', v0[i], v1[i], sum(int(x) << 2 * z for z, x in enumerate(MI[i])))
    return bytes(o)
def monta(nome, lingua, arq, k, celulas):                   # celulas: (x, y, imagem). Os blocos fora delas ficam iguais, byte a byte
    w, h, d = folha(lingua, arq, k); im = dds(w, h, d); novo = bytearray(d); toca = set()
    for x, y, a in celulas:
        im.paste(a, (x, y))
        toca |= {(bx, by) for by in range(y // 4, (y + a.height + 3) // 4) for bx in range(x // 4, (x + a.width + 3) // 4)}
    z = np.asarray(im); toca = sorted(toca); t = dxt5(np.stack([z[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4].reshape(16, 4) for bx, by in toca]))
    for k, (bx, by) in enumerate(toca): i = (by * (w // 4) + bx) * 16; novo[i:i + 16] = t[k * 16:k * 16 + 16]
    assert soma(novo) != soma(d), nome + ': a soma nao mudou, o port nao veria a troca'
    open('%s/%s.dxt5' % (saida, nome), 'xb').write(struct.pack('<4I', w, h, soma(d), len(d)) + novo)
    f = dds(w, h, bytes(novo))
    for x, y, a in celulas:                                 # confere: o que se ve e' a arte
        p, q = (np.asarray(z).astype(int) for z in (f.crop((x, y, x + a.width, y + a.height)), a)); e = np.abs(p * [1, 1, 1, 0] * p[..., 3:] - q * [1, 1, 1, 0] * q[..., 3:]).mean() / 255
        print('   erro medio de cor %.2f, de transparencia %.2f' % (e, np.abs(p[..., 3] - q[..., 3]).mean())); assert e < 4 and np.abs(p[..., 3] - q[..., 3]).mean() < 3, (nome, x, y, e)     # contorno macio em DXT5 perde um pouco
    print('%-12s %dx%d %08X -> %08X, %d de %d blocos trocados' % (nome, w, h, soma(d), soma(novo), sum(novo[i:i + 16] != d[i:i + 16] for i in range(0, len(d), 16)), len(d) // 16))
def main():
    os.makedirs(saida); ret = abre('retrato_poseidon', 512, 128)
    for s, lingua in (('BR', 'BR'), ('ES', 'SP')):
        f = '_ES' if s == 'ES' else ''
        monta('nomes_' + s, lingua, 'CHALLENGE', 15, [(512, 640, abre('nome_poseidon' + f, 512, 64)), (512, 704, ret)])       # quadro 26 = nome; as duas celulas seguintes, vazias no jogo = retrato
        monta('titulos_' + s, lingua, 'CHALLENGE', 16, [(512, 640, abre('titulo_poseidon' + f, 512, 64))])
        monta('barras_' + s, lingua, 'gauge', 6, [(0, 480, abre('barra_poseidon_esquerda' + f, 256, 30)), (256, 480, abre('barra_poseidon_direita' + f, 256, 30))])     # linha 16 = Aiolos
    # aviso "Poseidon venceu!", com as mesmas pecas de avisos_versus_montar_v4.py
    g = {'__file__': AQUI + '/avisos_versus_montar_v4.py', '__name__': 'avisos'}; c = open(g['__file__'], encoding='utf8').read(); assert c.rstrip().endswith('\nmain()'); exec(c.rstrip()[:-len('main()')], g)
    g['saida'] = RAIZ + '/arte/versus/pronto' if '--saida' not in sys.argv else saida
    for s, f in (('BR', ''), ('ES', '_ES')): g['grava']('venceu_PSD_' + s, [g['corta'](abre('nome_poseidon' + f, 512, 64)), g['corta'](g['arte']('versus_venceu' + f))])
    print('pronto em', saida)
main()
