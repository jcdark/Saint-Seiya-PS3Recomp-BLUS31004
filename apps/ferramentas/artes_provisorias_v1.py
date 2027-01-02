# Artes provisorias (moldura + interrogacao, nome em letra parecida) de quem ainda nao tem desenho: Giste (pasta nova para o dono editar)
# e Hypnos (o dono ainda nao desenhou; a pasta dele em arte/personagens NAO e' tocada, o montador usa a provisoria).
# So' cria pasta que nao existe. uso: python artes_provisorias_v1.py
import os, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ARTE = RAIZ + '/arte/'
def texto(t, w, h, tam, lado, cima, baixo, borda, brilho):
    G = 4; f = ImageFont.truetype('georgiaz.ttf', tam * G); m = Image.new('L', (w * G, h * G)); g = ImageDraw.Draw(m); b = g.textbbox((0, 0), t, font=f, anchor='ls')
    x = {'c': (w * G - b[2] - b[0]) // 2, 'e': 8 * G - b[0], 'd': 247 * G - b[2]}[lado]; y = round(h * G * .72); g.text((x, y), t, font=f, anchor='ls', fill=255)
    gro = m.filter(ImageFilter.MaxFilter(2 * G + 1)); br = gro.filter(ImageFilter.MaxFilter(2 * G + 1)).filter(ImageFilter.GaussianBlur(1.2 * G)); r = Image.new('RGBA', m.size)
    for mask, cor in ((br, brilho), (gro, borda)): c = Image.new('RGBA', m.size, cor + (255,)); c.putalpha(mask); r.alpha_composite(c)
    k = np.linspace(0, 1, m.size[1])[:, None, None]; a = np.broadcast_to(np.array(cima) * (1 - k) + np.array(baixo) * k, (m.size[1], m.size[0], 3)).astype('u1')
    c = Image.fromarray(a.copy()).convert('RGBA'); c.putalpha(m); r.alpha_composite(c); return r.resize((w, h), Image.LANCZOS)
AZUL = ((255, 255, 255), (150, 175, 225), (15, 25, 70), (50, 100, 200)); PRETO = ((0, 0, 0), (25, 25, 25), (225, 230, 240), (200, 205, 215))
def faz(pasta, moldura, nome, titulo, titulo_es, leia):
    d = ARTE + pasta; os.makedirs(d)
    im = Image.open(ARTE + 'personagens 2/_molduras/%s.png' % moldura).convert('RGBA'); assert im.size == (512, 128), im.size
    x0, y0, x1, y1 = im.getbbox(); fundo = Image.new('RGBA', im.size); g = ImageDraw.Draw(fundo); g.polygon([(x0 + 10, y0 + 8), (x1 - 42, y0 + 8), (x1 - 8, y1 - 12), (x0 + 42, y1 - 12)], fill=(28, 26, 44, 255))
    q = texto('?', 128, 128, 84, 'c', *AZUL); fundo.alpha_composite(q, ((x0 + x1) // 2 - 64, 0)); fundo.alpha_composite(im); fundo.save(d + '/retrato.png')
    for s, t in (('', titulo), ('_ES', titulo_es)):
        texto(nome, 512, 64, 46, 'c', *AZUL).save(d + '/nome%s.png' % s); texto(t, 512, 64, 34, 'c', *PRETO).save(d + '/titulo%s.png' % s)
        texto(nome, 256, 30, 21, 'e', *AZUL).save(d + '/barra_esquerda%s.png' % s); texto(nome, 256, 30, 21, 'd', *AZUL).save(d + '/barra_direita%s.png' % s)
    open(d + '/LEIA-ME.txt', 'w', encoding='utf-8-sig').write(leia)
MEDIDAS = '''
Salve em PNG, com fundo transparente e no mesmo tamanho. Nao mude o nome dos arquivos.

retrato.png                      512x128  cartao da selecao, serve para todos os idiomas. Hoje: so' a interrogacao.
nome.png, nome_ES.png            512x64   nome grande. Letras de y 3 a 56, centro em x 256, largura maxima 350.
titulo.png, titulo_ES.png        512x64   linha acima do nome. Letras de y 8 a 59, centro em x 256.
barra_esquerda.png e _ES         256x30   nome sob a barra de vida. Letras de y 1 a 26, comecando em x 7.
barra_direita.png e _ES          256x30   o mesmo, terminando em x 248.
'''
faz('personagens 2/GST_giste', 'prata', 'Giste', 'Amazona', 'Amazona', 'ARTE DE GISTE (GST) - provisoria, a espera do desenho do dono. O titulo "Amazona" tambem e\' provisorio.\n' + MEDIDAS)
faz('extras/provisorio/HPN_hypnos', 'roxa', 'Hypnos', 'Deus do Sono', 'El Dios del Sueño', 'Provisoria. Quando arte/personagens/HPN_hypnos estiver desenhada, aponte a linha HPN de extras_artes_montar para la\'.\n' + MEDIDAS)
