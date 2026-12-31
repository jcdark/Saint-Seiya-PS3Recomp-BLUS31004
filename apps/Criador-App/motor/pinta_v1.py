# -*- coding: utf-8 -*-
"""python pinta_v1.py PASTA   PASTA tem malha.npz, tabelas.emb e cor.png (a textura corrigida na tela); grava novo.emb: a textura nova e as tabelas de luz de cada peça com a cor nova"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../ferramentas/visual_bravos_v1'))); sys.dont_write_bytecode = True
_a, sys.argv = sys.argv, ['x']
import modelo_externo_v2 as X2, modelo_externo_v1 as X, tenma_formas_v1 as TF, numpy as np
from formatos import emb
from PIL import Image
sys.argv = _a
def main(p):
    z = np.load(p + '/malha.npz'); tex = np.asarray(Image.open(p + '/cor.png').convert('RGB')); b = open(p + '/tabelas.emb', 'rb').read(); D = [d for _, d in emb(b)]; uv, k = z['uv'], z['cl']; assert tex.shape == z['tex'].shape, 'tamanho da textura mudou'
    velha, nova = X2.amostras(z['tex'], uv), X2.amostras(tex, uv); med = lambda c, i: np.median(np.median(c[k == i], 1), 0); m = [d for _, d in emb(open(X2.MOLDE + '.emb', 'rb').read())][9]
    with ProcessPoolExecutor(min(8, max(1, os.cpu_count() - 2))) as ex:
        D[0] = X.grava_tex(ex, X.sangra(tex, uv))
        for i in range(1, int(k.max()) + 1):
            if (k == i).any() and np.abs(med(velha, i) - med(nova, i)).max() > 1.5: D[i] = X.grava_tex(ex, X.rampa(m, med(nova, i), .72 if i == 1 else .62), True)      # peça que não mudou de cor conserva a tabela dela
    open(p + '/novo.emb', 'wb').write(TF.monta_emb(b, D))
if __name__ == '__main__': main(sys.argv[1])
