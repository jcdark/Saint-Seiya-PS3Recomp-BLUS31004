# -*- coding: utf-8 -*-
"""python pinta_jogo_v1.py PASTA   o mesmo que pinta_v1, para um modelo que já era do jogo.
PASTA tem malha.npz, tabelas.emb, lugar.json (onde cada textura está na imagem da tela) e cor.png; grava novo.emb. Só os blocos que mudaram são refeitos: o resto fica igual byte a byte."""
import json, os, struct, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../ferramentas/visual_bravos_v1'))); sys.dont_write_bytecode = True
_a, sys.argv = sys.argv, ['x']
import modelo_externo_v2 as X2, retrato_modelo_v1 as R, tenma_formas_v1 as TF, numpy as np
from formatos import emb
from PIL import Image
sys.argv = _a
MINIMO = 3                                                  # a tela devolve a textura com arredondamento de 1 em 255
def refaz(ex, d, nova, mudou):
    """textura do PS3 com a cor nova onde mudou. Transparência, tamanhos e cabeçalho ficam; nova e mudou no tamanho dela"""
    f, niveis = d[24], d[25]; l, a = struct.unpack('>2H', d[32:36]); q = 8 if f == 0x86 else 16; alfa = np.asarray(R.imagem(d))[..., 3]; im = Image.fromarray(np.dstack([nova, alfa]).astype('u1')); m = Image.fromarray((mudou * 255).astype('u1')); o = bytearray(d); p = struct.unpack_from('>I', d, 16)[0]
    for i in range(max(1, niveis)):
        t = max(1, l >> i), max(1, a >> i); bl, ba = (t[0] + 3) // 4, (t[1] + 3) // 4; n = bl * ba
        if p + n * q > len(d): break
        mm = TF.blocos(Image.merge('RGBA', [m.resize(t, Image.BOX)] * 4))[..., 0].max(1) > 0; k = np.nonzero(mm)[0]
        if len(k):
            px = TF.blocos(im.resize(t, Image.BOX))[k]; c = b''.join(ex.map(TF.bloco, [px[j:j + 2048] for j in range(0, len(px), 2048)])); c = np.frombuffer(c, 'u1').reshape(-1, 16); v = np.frombuffer(bytes(o[p:p + n * q]), 'u1').reshape(n, q).copy(); v[k, q - 8:] = c[:, 8:]; o[p:p + n * q] = v.tobytes()      # os 8 bytes de transparência ficam os de antes
        p += n * q
    return bytes(o)
def main(p):
    z = np.load(p + '/malha.npz'); nova = np.asarray(Image.open(p + '/cor.png').convert('RGB')); velha = z['tex']; assert nova.shape == velha.shape, 'tamanho da textura mudou'
    b = open(p + '/tabelas.emb', 'rb').read(); D = [d for _, d in emb(b)]; mudou = np.abs(nova.astype(int) - velha).max(2) >= MINIMO; uv, luz = z['uv'], z['cl']
    med = lambda t, i: np.median(np.median(X2.amostras(t, uv[luz == i]), 1), 0)
    with ProcessPoolExecutor(min(8, max(1, os.cpu_count() - 2))) as ex:
        for i, x, y, l, a in json.load(open(p + '/lugar.json')):
            m = mudou[y:y + a, x:x + l]
            if m.any(): D[i] = refaz(ex, D[i], np.where(m[..., None], nova[y:y + a, x:x + l], np.asarray(R.imagem(D[i]).convert('RGB'))), m); print('textura', i, int(m.sum()), 'pontos')
        for i in sorted(set(luz[luz >= 0])):                # a tabela de luz acompanha a cor da peça
            v, n = med(velha, i), med(nova, i)
            if np.abs(v - n).max() <= 1.5 or D[i][24] not in (0x86, 0x88): continue
            t = np.asarray(R.imagem(D[i]).convert('RGB')).astype(float); c = t / 255 * (n + 6) / (v + 6); alto = c.max(); D[i] = refaz(ex, D[i], (c / max(1, alto) * 255).round().clip(0, 255), np.ones(t.shape[:2], bool)); print('tabela de luz', i, v.round(), '->', n.round())
    open(p + '/novo.emb', 'wb').write(TF.monta_emb(b, D))
if __name__ == '__main__': main(sys.argv[1])
