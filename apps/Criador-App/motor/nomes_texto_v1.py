# -*- coding: utf-8 -*-
"""Nomes e titulos dos personagens feitos de TEXTO, no estilo das artes do dono (letra, medidas e cores tiradas do Hagen, do Siegfried e do Radamanthys).
  python nomes_texto_v1.py PASTA_NOVA [lista.txt]     uma pasta por personagem com nome, titulo e barra_esquerda/direita, e as versoes _ES
Uso por outros programas: nome(t), titulo(t), barra(t, 'e' ou 'd'), lista(). A letra e' a Mongolian Baiti do proprio Windows; ela nao vai junto."""
import io, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
AQUI = os.path.dirname(os.path.abspath(__file__)); LISTA = AQUI + '/nomes_personagens_v1.txt'; FONTE = os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', 'monbaiti.ttf'); G = 4; _f = {}
def _fonte(px):
    """sem as instrucoes de ajuste ao pixel, que o PIL nao aceita nesta fonte"""
    if 0 not in _f:
        from fontTools.ttLib import TTFont
        f = TTFont(FONTE); [f.__delitem__(t) for t in ('fpgm', 'prep', 'cvt ', 'hdmx', 'VDMX', 'LTSH', 'gasp') if t in f]
        for g in f['glyf'].glyphs.values():
            g.expand(f['glyf'])
            if hasattr(g, 'program'): g.removeHinting()
        b = io.BytesIO(); f.save(b); _f[0] = b.getvalue()
    if px not in _f: _f[px] = ImageFont.truetype(io.BytesIO(_f[0]), px)
    return _f[px]
def _mascara(t, tam, inc, neg, esp, sx):
    """letras em 4x, negrito e inclinacao feitos aqui -> (mascara, linha de base)"""
    f = _fonte(round(tam * G)); m = Image.new('L', (int(f.getlength(t) + tam * G * 2), int(tam * G * 1.9))); d = ImageDraw.Draw(m); x, y = tam * G * .6, round(m.height * .68)
    for c in t: d.text((x, y), c, font=f, anchor='ls', fill=255, stroke_width=round(neg * G), stroke_fill=255); x += f.getlength(c) + esp * tam * G
    m = m.resize((round(m.width * sx), m.height), Image.LANCZOS); m = m.transform(m.size, Image.AFFINE, (1, inc, -inc * y, 0, 1, 0), Image.BICUBIC); b = m.point(lambda v: 255 * (v > 127)).getbbox(); return m.crop((b[0], 0, b[2], m.height)), y, b[1], b[3]
def _dist(Z, lim=56):
    """distancia de cada ponto verdadeiro ate' o falso mais perto"""
    x = np.arange(Z.shape[1]); big = 1e6; l = x - np.maximum.accumulate(np.where(~Z, x, -big), 1); r = np.minimum.accumulate(np.where(~Z, x, big)[:, ::-1], 1)[:, ::-1] - x; h = np.minimum(l, r) ** 2.; o = h.copy()
    for d in range(1, lim): o[d:] = np.minimum(o[d:], h[:-d] + d * d); o[:-d] = np.minimum(o[:-d], h[d:] + d * d)
    return np.minimum(np.sqrt(o), lim)
# distancia da borda da letra (pixels) -> cor e opacidade em volta dela
AZUL = dict(fora=[(0, 18, 48, 106, 255), (1.5, 18, 48, 106, 250), (1.9, 30, 70, 140, 225), (2.3, 50, 104, 200, 190), (2.75, 66, 133, 250, 160), (3.75, 66, 133, 250, 115), (4.75, 66, 133, 250, 78), (5.75, 66, 133, 250, 46), (6.75, 66, 133, 250, 22), (7.75, 66, 133, 250, 7), (8.6, 66, 133, 250, 0)],
            dentro=[(-25, 235, 238, 241), (-5, 255, 255, 255), (-.01, 255, 255, 255), (0, 138, 157, 189), (11, 146, 163, 193), (25, 212, 218, 226)], filete=(255, 255, 255))
OURO = dict(fora=[(0, 74, 38, 24, 255), (1.5, 74, 38, 24, 250), (2.3, 84, 46, 30, 190), (3.75, 96, 56, 38, 110), (5.75, 96, 56, 38, 42), (7.75, 96, 56, 38, 6), (8.6, 96, 56, 38, 0)], dentro=[(-25, 255, 226, 120), (-5, 250, 205, 70), (-.01, 246, 196, 60), (0, 214, 148, 28), (25, 250, 214, 104)], filete=(255, 240, 170))
PRETO = dict(fora=[(0, 255, 255, 255, 255), (.7, 255, 255, 255, 240), (1.25, 255, 255, 255, 180), (1.75, 255, 255, 255, 105), (2.25, 255, 255, 255, 69), (2.75, 255, 255, 255, 44), (3.25, 255, 255, 255, 27), (3.75, 255, 255, 255, 13), (4.25, 255, 255, 255, 5), (4.9, 255, 255, 255, 0)], dentro=[(-99, 11, 16, 20), (99, 11, 16, 20)], filete=None)
def _pinta(t, W, H, tam, inc, neg, esp, sx, base, corte, lado, x, larg, topo, fundo, est, k=1.):
    """k: escala do contorno. Encolhe a letra ate' caber em larg; acento alto demais encolhe e desce"""
    t = ' '.join(t.split()) or '?'
    while True:
        m, y, y0, y1 = _mascara(t, tam, inc, neg, esp, sx); b = base + max(0, topo - (base - (y - y0) / G))
        if (m.width / G <= larg and b + (y1 - y) / G <= fundo) or tam < 8: break
        tam *= .98; neg *= .99
    corte += b - base; px = round({'c': x * G - m.width / 2, 'e': x * G, 'd': x * G - m.width}[lado]); fo = round(9 * k * G) // G * G + G; x0, x1 = max(0, px - fo) // G * G, min(W * G, -(-(px + m.width + fo) // G) * G); w = x1 - x0       # so' a area das letras e do brilho
    B = Image.new('L', (w, H * G)); B.paste(m, (px - x0, round(b * G - y))); M = np.asarray(B) > 127; d = (_dist(~M, fo) - _dist(M, 2 * G)) / G / k
    T = np.array(est['fora']); o = np.stack([np.interp(d, T[:, 0], T[:, i]) for i in range(1, 5)], -1); D = np.array(est['dentro']); q = ((np.arange(H * G) + .5) / G - corte) / k; c = np.stack([np.interp(q, D[:, 0], D[:, i]) for i in (1, 2, 3)], -1)[:, None].repeat(w, 1)
    if est['filete']: f = np.clip(1 - np.abs(d + .45) / .55, 0, 1)[..., None] * .85; c = c * (1 - f) + np.array(est['filete']) * f
    o[M, :3] = c[M]; o[M, 3] = 255; o[..., :3] *= o[..., 3:] / 255; r = o.reshape(H, G, w // G, G, 4).mean((1, 3)); a = r[..., 3:]; r[..., :3] = np.where(a > 0, r[..., :3] * 255 / np.maximum(a, 1e-3), np.array(est['fora'][-1][1:4]))
    im = Image.new('RGBA', (W, H), tuple(est['fora'][-1][1:4]) + (0,)); im.paste(Image.fromarray(np.clip(r + .5, 0, 255).astype('u1'), 'RGBA'), (x0 // G, 0)); return im
ESTILO = {'': AZUL, 'ouro': OURO}
def nome(t, estilo=''): return _pinta(t, 512, 64, 56, .18, 1.1, -.02, 1.16, 47.3, 33.6, 'c', 256, 350, 3.5, 61.5, ESTILO[estilo])
def titulo(t): return _pinta(t, 512, 64, 40, .2, .4, 0, 1.2, 41.4, 30, 'c', 256, 480, 5, 60, PRETO)
def barra(t, lado, estilo=''): return _pinta(t, 256, 30, 24.6, .18, .55, -.02, 1.16, 21.2, 15.2, lado, 11 if lado == 'e' else 245, 234, 2.5, 28, ESTILO[estilo], .62)
def lista(f=LISTA): return {l.split(';')[0]: (l.split(';') + [''] * 7)[1:7] for l in (x.strip('\r\n') for x in open(f, encoding='utf-8-sig')) if l and l[0] != '#'}
def conjunto(no, no_es, ti, ti_es, estilo=''):
    """-> {arquivo sem .png: imagem}, os oito de um personagem"""
    o = {}
    for s, n, t in (('', no, ti), ('_ES', no_es or no, ti_es or ti)): o.update({'nome' + s: nome(n, estilo), 'titulo' + s: titulo(t), 'barra_esquerda' + s: barra(n, 'e', estilo), 'barra_direita' + s: barra(n, 'd', estilo)})
    return o
def main(saida, f=LISTA):
    os.makedirs(saida)
    for c, (p, n, ne, t, te, e) in lista(f).items():
        os.makedirs(saida + '/' + c)
        for k, im in conjunto(n, ne, t, te, e).items(): im.save('%s/%s/%s.png' % (saida, c, k))
    print(len(lista(f)), 'personagens em', saida)
if __name__ == '__main__': main(*sys.argv[1:]) if sys.argv[1:] else print(__doc__)
