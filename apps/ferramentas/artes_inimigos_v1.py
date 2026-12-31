# -*- coding: utf-8 -*-
"""Artes dos dez da 75x65 (sete Cavaleiros Negros, Misty, Lagarto Negro e Cassius): retrato montado com o modelo do proprio jogo (sem abrir o jogo), nome, titulo e barras na letra das outras.
uso: python artes_inimigos_v1.py PASTA_NOVA [COD ...]      (so' cria; pasta de personagem que existe faz parar)"""
import os, sys
ARGS = list(sys.argv[1:]); FERR = os.path.dirname(os.path.abspath(__file__)); RZ = os.path.dirname(FERR); os.chdir(FERR + '/visual_bravos_v1'); sys.path.insert(0, os.getcwd())
from retrato_modelo_v1 import *
from PIL import ImageDraw, ImageFilter, ImageFont, ImageEnhance
fonte = open(FERR + '/artes_provisorias_v1.py', encoding='utf8').read(); t0 = fonte.index('def texto'); g = {'np': np, 'Image': Image, 'ImageDraw': ImageDraw, 'ImageFilter': ImageFilter, 'ImageFont': ImageFont}; exec(fonte[t0:fonte.index('def faz')], g); texto, AZUL, PRETO = g['texto'], g['AZUL'], g['PRETO']
# codigo: pasta, moldura, nome PT, nome ES, titulo PT, titulo ES, cor do fundo, rosto (animacao, quadro, giro, dx, dy, altura), corpo (idem)
CB = ('Cavaleiro Negro', 'Caballero Negro')
P = {
 'BSE': ('BSE_pegaso_negro', 'roxa', 'Pégaso Negro', 'Pegaso Negro', *CB, (70, 40, 130), ('BAS_STAND', 10, 25, .0, .06, .30), ('BAS_STAND', 10, -22, .0, -.05, .62)),
 'BSR': ('BSR_dragao_negro', 'roxa', 'Dragão Negro', 'Dragón Negro', *CB, (30, 90, 80), ('BAS_STAND', 10, 25, .0, .05, .34), ('BAS_STAND', 10, -22, .0, -.05, .68)),
 'BHY': ('BHY_cisne_negro', 'roxa', 'Cisne Negro', 'Cisne Negro', *CB, (40, 80, 150), ('BAS_STAND', 10, 25, .0, .05, .32), ('BAS_STAND', 10, -22, .0, -.05, .68)),
 'BSY': ('BSY_andromeda_negro', 'roxa', 'Andrômeda Negro', 'Andrómeda Negro', *CB, (130, 40, 90), ('BAS_STAND', 10, 25, .0, .04, .32), ('BAS_STAND', 10, -10, .0, -.05, .66)),
 'BIK': ('BIK_fenix_negro', 'roxa', 'Fênix Negro', 'Fénix Negro', *CB, (150, 50, 30), ('BAS_STAND', 10, -5, .0, .05, .32), ('BAS_STAND', 10, -30, .0, -.05, .70)),
 'BMR': ('BMR_aguia_negra', 'roxa', 'Águia Negra', 'Águila Negra', 'Amazona Negra', 'Amazona Negra', (50, 70, 150), ('BAS_STAND', 10, 25, .0, .02, .30), ('BAS_STAND', 10, -20, .0, -.08, .62)),
 'BSN': ('BSN_cobra_negra', 'roxa', 'Cobra Negra', 'Cobra Negra', 'Amazona Negra', 'Amazona Negra', (110, 40, 130), ('BAS_STAND', 10, 25, .0, .02, .30), ('BAS_STAND', 10, -15, .0, -.08, .62)),
 'MST': ('MST_misty', 'prata', 'Misty', 'Misty', 'Lagarto', 'Lagarto', (60, 90, 170), ('BAS_STAND', 10, 22, .0, .04, .30), ('BAS_STAND', 10, -22, .0, -.06, .64)),
 'BMS': ('BMS_lagarto_negro', 'roxa', 'Lagarto Negro', 'Lagarto Negro', *CB, (90, 40, 140), ('BAS_STAND', 10, 22, .0, .04, .30), ('BAS_STAND', 10, -22, .0, -.06, .64)),
 'CSO': ('CSO_cassius', 'ciano', 'Cássius', 'Cassios', 'Aprendiz', 'Aprendiz', (120, 80, 40), ('BAS_STAND', 10, 25, .0, .02, .34), ('BAS_STAND', 10, -10, .0, -.06, .95)),
}
G = 4
def fundo(cor, sem):
    r = np.random.default_rng(sem); W, H = 512, 128; n = np.zeros((H, W))
    for q, p in ((8, 1.), (20, .6), (48, .35)): n += p * np.asarray(Image.fromarray((r.random((max(2, q // 4), q)) * 255).astype('u1')).resize((W, H), Image.BICUBIC)).astype(float) / 255
    n = (n - n.min()) / np.ptp(n); im = np.array(cor)[None, None] * (.15 + 1.25 * n[..., None] ** 1.6) + np.array([14, 12, 30]); e = r.random((H, W)) > .9965; im[e] = 235
    return Image.fromarray(im.clip(0, 255).astype('u1')).resize((W * G, H * G), Image.BICUBIC).convert('RGBA')
def dentro(m):
    a = (np.asarray(m)[..., 3] > 60).astype('u1') * 255; im = Image.fromarray(a).resize((512, 128)); ImageDraw.floodfill(im, (256, 60), 128); d = im.point(lambda v: 255 if v == 128 else 0); assert d.getpixel((2, 2)) == 0; return d.filter(ImageFilter.MaxFilter(5))
def limpa(m):                                               # as molduras recortadas do jogo trazem pontinhos pretos do lado de dentro
    a = np.asarray(m).copy(); y, x = np.mgrid[:128, :512]; b = Image.fromarray(a[..., 3]).getbbox(); f = (y - b[1] - 12) / 85.; z = (f > 0) & (f < 1) & (x > b[0] + 17 + 34 * f) & (x < b[2] - 60 + 34 * f) & ~((x < b[0] + 125) & (y > 78)); p = z & (a[..., :3].max(-1) < 60); a[p, 3] = 0; return Image.fromarray(a)
def retrato(C, k, d):
    m = Image.open(RZ + '/arte/personagens/_molduras/%s.png' % d[1]).convert('RGBA'); m = limpa(m); im = fundo(d[6], sum(map(ord, k))); cx = {'rosto': 176, 'corpo': 300}
    for q, (an, t, gi, dx, dy, alt) in zip(cx, d[7:9]):
        w = 200 if q == 'rosto' and k != 'CSO' else 300; x = desenho(C, k, k + '_00', an, t, gi, (dx, dy), alt * 128 / 104, w * G, 128 * G)
        if q == 'rosto': b = np.asarray(x).astype(float); b[..., :3] = b[..., :3] * .62 + np.array(d[6]) * .45; b[..., 3] *= .92; x = Image.fromarray(b.clip(0, 255).astype('u1'))
        else:
            s = x.getchannel('A').filter(ImageFilter.GaussianBlur(5 * G)).point(lambda v: v * 3 // 4); au = Image.new('RGBA', x.size, tuple(min(255, int(c * 1.5 + 50)) for c in d[6]) + (255,)); au.putalpha(s); au.alpha_composite(x); x = au
        f = Image.new('RGBA', im.size); f.paste(x, ((cx[q] - w // 2) * G, 0)); im = Image.alpha_composite(im, f)
    im = im.resize((512, 128), Image.LANCZOS); im.putalpha(dentro(m)); im.alpha_composite(m); return im
if __name__ == '__main__':
    S = ARGS[0]; C = Cpk(JOGO + '/resource.cpk')
    for k in ARGS[1:] or P:
        d = P[k]; p = S + '/' + d[0]; r = retrato(C, k, d); os.makedirs(p); r.save(p + '/retrato.png')
        for s, no_, ti in (('', d[2], d[4]), ('_ES', d[3], d[5])):
            tam = 46
            while (z := texto(no_, 512, 64, tam, 'c', *AZUL).getbbox())[2] - z[0] > 362: tam -= 1
            texto(no_, 512, 64, tam, 'c', *AZUL).save(p + '/nome%s.png' % s); texto(ti, 512, 64, 34, 'c', *PRETO).save(p + '/titulo%s.png' % s)
            for l, f in (('e', 'barra_esquerda'), ('d', 'barra_direita')): texto(no_, 256, 30, 21, l, *AZUL).save(p + '/%s%s.png' % (f, s))
        print(k, 'ok', flush=True)
