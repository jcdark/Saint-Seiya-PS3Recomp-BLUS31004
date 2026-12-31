# -*- coding: utf-8 -*-
"""Leva a textura do Tenma V1 as cores do desenho oficial do anime (The Lost Canvas), sem redesenhar: so' troca a cor de cada material.
  python cores_anime_v1.py PASTA_CONVERTIDO SAIDA.png [metal]     (com 'metal', a armadura tambem muda)"""
import sys
import numpy as np
from PIL import Image, ImageDraw
from modelo_externo_v2 import pontos
# classe do conversor -> cor clara medida no desenho oficial: 0 armadura, 1 pele, 2 cabelo, 3 roupa
ALVO = {0: (176, 202, 233), 1: (236, 211, 187), 2: (88, 62, 57), 3: (172, 74, 74)}

def cores(tex, uv, cl, V, T, metal=True):
    n = tex.shape[0]; m = Image.new('L', (n, n), 255); d = ImageDraw.Draw(m)
    for w in (5, 0):                                       # borda larga primeiro, miolo por cima
        for t, c in zip(uv % 1 * n, cl.tolist()):
            q = [tuple(p) for p in t.tolist()]; d.line(q + q[:1], fill=c, width=w) if w else d.polygon(q, fill=c)
    m = np.asarray(m); pos = pontos(V, T, uv, n)
    x, y, fr = abs(pos[..., 0]), pos[..., 1], pos[..., 2] < -.02
    olho = fr & (y > .855) & (y < .879) & (x > .012) & (x < .054); mecha = (m == 2) & (y > .925) & (y < 2) & ~(fr & (x < .026) & (y < .975)); sinal = fr & (y > .856) & (y < .8685) & (x < .0125)
    px = tex.astype(float); soma, peso = px * .08, np.full((n, n), .08)
    for c, alvo in ALVO.items():
        if c == 0 and not metal: continue
        med = np.median(px[m == c], 0); novo = np.array(alvo) * ((px + 6) / (med + 6)) ** (.85 if c != 2 else .7)
        lum = px.sum(2, keepdims=True) / med.sum(); dist = np.linalg.norm(px - med * lum, axis=2) / 38      # so' o matiz: sombra e brilho do mesmo material contam como iguais
        if c == 1: dist += np.clip(.62 - lum[..., 0], 0, 1) * 6 + np.clip(px[..., 2] - 185, 0, 99) / 20                 # olho, cilio e sobrancelha ficam como estao
        w = np.exp(-dist ** 2) * np.where(m == c, 1, .02)
        if c == 2: w *= np.where(olho, np.clip((y - .869) / .010, 0, 1), 1); w[mecha] = 1; novo[mecha] = np.minimum(novo[mecha], np.array(alvo) * 1.12)      # reflexo prateado pintado no cabelo
        soma += novo * w[..., None]; peso += w
    r = soma / peso[..., None]; r[sinal] = np.maximum(r[sinal], np.array(ALVO[1]) * .93)      # risco solto entre os olhos
    return r.clip(0, 255).round().astype('u1')

if __name__ == '__main__':
    z = np.load(sys.argv[1] + '/malha.npz'); Image.fromarray(cores(z['tex'], z['uv'], z['cl'], z['V'], z['T'], 'metal' in sys.argv[3:])).save(sys.argv[2])
