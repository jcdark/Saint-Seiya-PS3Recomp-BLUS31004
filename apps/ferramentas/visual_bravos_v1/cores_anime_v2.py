# -*- coding: utf-8 -*-
"""Leva a textura dos modelos proprios as cores do anime, sem redesenhar: cada material troca so' a cor, a sombra pintada fica.
  python cores_anime_v2.py NOME PASTA_CONVERTIDO SAIDA.png        confere numa imagem; quem grava no modelo e' o modelo_externo_v2.py (chave 'cores')
O Tenma V1 continua no cores_anime_v1.py, que e' a amostra aprovada pelo dono em 30/12."""
import sys
import numpy as np
from PIL import Image, ImageDraw
# nome -> [(classes do conversor onde vale, cor do arquivo, cor medida no desenho do anime)]; o que nao parece com nenhuma fica como esta'
ALVO = {
    'tenma_v2': [((0, 4), (133, 154, 181), (176, 202, 233)), ((1,), (239, 200, 171), (236, 211, 187)), ((2, 5, 6), (55, 39, 33), (88, 62, 57)), ((3, 5, 6), (155, 24, 33), (172, 74, 74))],
    'seiya_tekaihen': [((0, 4), (157, 183, 197), (180, 213, 228)), ((0, 4, 5), (196, 160, 40), (240, 200, 36)), ((1,), (230, 192, 156), (240, 196, 154)), ((2, 5, 6), (41, 28, 22), (72, 45, 27)), ((3, 0, 5), (162, 8, 11), (206, 22, 20))],
    'hyoga_midgar': [((0, 5), (226, 100, 53), (240, 66, 34)), ((4,), (236, 214, 69), (248, 222, 78)), ((2,), (235, 202, 94), (248, 212, 74)), ((1,), (244, 185, 148), (224, 168, 128))],
    'siegfried_sem_armadura': [((2,), (180, 168, 164), (216, 186, 142)), ((1,), (246, 208, 188), (248, 208, 176))],
    'saori': [((3,), (207, 142, 247), (136, 98, 170)), ((0,), (255, 238, 145), (250, 222, 84)), ((0,), (222, 184, 135), (206, 160, 78)), ((1,), (255, 211, 198), (250, 226, 202))],
    'giste_v1': [((0, 5, 6), (156, 128, 171), (188, 146, 234)), ((3, 5, 6, 0), (55, 5, 37), (12, 26, 100)), ((0, 3, 5, 6), (125, 32, 40), (182, 14, 44)), ((1,), (250, 178, 135), (238, 188, 168))],
    'shoko_v1': []}   # fica com as cores do arquivo

def mapa_classes(uv, cl, n):
    a, l = n; m = Image.new('L', (l, a), 255); d = ImageDraw.Draw(m)
    for w in (5, 0):                                       # borda larga primeiro, miolo por cima
        for t, c in zip(uv % 1 * [l, a], cl.tolist()):
            q = [tuple(p) for p in t.tolist()]; d.line(q + q[:1], fill=c, width=w) if w else d.polygon(q, fill=c)
    return np.asarray(m)

def troca(tex, lista, onde):
    """onde(classes) -> mascara dos pixels em que a troca vale"""
    px = tex.astype(float); soma, peso = px * .08, np.full(px.shape[:2], .08); W, N = [], []
    for cl, de, para in lista:
        de = np.array(de, float); lum = px.sum(2) / de.sum(); matiz = np.linalg.norm(px - de * lum[..., None], axis=2) / (14 + 26 * np.clip(lum, .3, 1.2)); claro = np.clip(np.abs(np.log(lum + .05)) - .55, 0, 9) / .5
        dist = matiz ** 2 + claro ** 2
        if cl == (1,): dist += (np.clip(.62 - lum, 0, 1) * 6) ** 2 + (np.clip(px[..., 2] - de[2] - 45, 0, 99) / 20) ** 2      # olho, cilio e sobrancelha ficam
        w = np.exp(-dist) * onde(cl); novo = np.array(para) * (lum[..., None] ** .85); W.append(w); N.append(novo)
    total = sum(W) + 1e-9
    for w, novo in zip(W, N): w = w * w / total; soma += novo * w[..., None]; peso += w          # vale mais a cor mais parecida
    return (soma / peso[..., None]).clip(0, 255).round().astype('u1')

def cores(nome, tex, uv, cl):
    m = mapa_classes(uv, cl, tex.shape[:2]); return troca(tex, ALVO[nome], lambda c: np.isin(m, c))

if __name__ == '__main__':
    z = np.load(sys.argv[2] + '/malha.npz'); Image.fromarray(cores(sys.argv[1], z['tex'], z['uv'], z['cl'])).save(sys.argv[3])
