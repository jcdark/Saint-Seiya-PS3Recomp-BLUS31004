# -*- coding: utf-8 -*-
"""python testa_jogo_v1.py   lê todos os modelos da pasta do jogo e prova a gravação de cores (só no que mudou)"""
import io, json, os, subprocess, sys, tempfile, time, numpy as np
from PIL import Image
if __name__ == '__main__':
    import biblioteca_v2 as L, jogo_v1 as J, struct
    from formatos import emb
    G = L.JOGO or J.Jogo(sys.argv[1]); t = time.time(); n = 0; ruim = []; maior = (0, '')
    for p in G.lista(L.NOMES):
        for k in p['skins']:
            try:
                q = G.abre(k['arq'], p['cod'], p['letra']); m = L.Modelo(q); n += 1; maior = max(maior, (len(m.T), k['arq'])); assert np.isfinite(m.P).all() and abs(m.W.sum(1) - 1).max() < .02, 'pesos'; assert m.uv.min() >= -.01 and m.uv.max() <= 1.01, 'uv'; alt = np.ptp(m.P[:, 1]); assert .9 < alt < 4, 'altura %.2f' % alt; L.origem(m.base)
            except Exception as e: ruim.append((k['arq'], repr(e)))
    print(n, 'modelos lidos em %.0f s;' % (time.time() - t), 'maior', maior, 'com problema:', ruim)
    for a, c, l in (('SEY_00', 'SEY', ''), ('SEY_00b', 'SEY', ''), ('IOR_00v', 'AIA', 'v')):
        q = G.abre(a, c, l); z = dict(np.load(io.BytesIO(q['malha.npz']))); cor = z['tex'].copy(); x = cor[600:900, 300:700].astype(int); cor[600:900, 300:700] = x[..., ::-1]
        with tempfile.TemporaryDirectory() as t:
            open(t + '/malha.npz', 'wb').write(q['malha.npz']); open(t + '/tabelas.emb', 'wb').write(q[a + '.emb']); json.dump(json.loads(q['jogo.json'])['lugar'], open(t + '/lugar.json', 'w')); Image.fromarray(cor).save(t + '/cor.png')
            r = subprocess.run([sys.executable, '-W', 'ignore', 'pinta_jogo_v1.py', t], capture_output=True, text=True); assert r.returncode == 0, r.stderr[-800:]; novo = open(t + '/novo.emb', 'rb').read()
        D0, D1 = [d for _, d in emb(q[a + '.emb'])], [d for _, d in emb(novo)]; G2, _ = J.malha(q[a + '.emo'], novo); e = np.abs(G2['tex'].astype(int) - cor); print(a, len(q[a + '.emb']), len(novo), 'texturas mudadas', [i for i, (u, v) in enumerate(zip(D0, D1)) if u != v], 'erro médio na área pintada %.2f' % e[600:900, 300:700].mean(), 'fora dela %d' % (G2['tex'] != z['tex'])[:, 704:].sum(), r.stdout.replace('\n', '; ')[:300])
