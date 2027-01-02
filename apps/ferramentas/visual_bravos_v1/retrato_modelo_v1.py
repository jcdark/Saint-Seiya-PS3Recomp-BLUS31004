# -*- coding: utf-8 -*-
"""Desenha um personagem do proprio jogo (malha, textura e pose), sem abrir o jogo, com fundo transparente. Serve para os retratos da selecao.
  desenho(cpk, 'MST', 'MST_00', anim, quadro, giro, (centro x, centro y), altura vista, pixels) -> RGBA"""
import tempfile
import sys
_a = list(sys.argv); sys.argv = ['x']
import io
from bravos_golpes import *
from modelo_externo_v2 import da_tira
from PIL import Image
def imagem(x):
    f = x[24]; w, a = struct.unpack('>2H', x[32:36]); d = x[128:]; assert f in (0x86, 0x88); n = w * a // (2 if f == 0x86 else 1)
    c = b'DDS ' + struct.pack('<7I44x', 124, 0x1007, a, w, 0, 0, 0) + struct.pack('<2I4s5I', 32, 4, b'DXT1' if f == 0x86 else b'DXT5', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0); return Image.open(io.BytesIO(c + d[:n])).convert('RGBA')
NEGROS = ('BSE', 'BSR', 'BHY', 'BSY', 'BIK', 'BMR', 'BSN', 'BMS')
def malha(o, pose, vaga_rosto=0):
    """-> [(material, textura, posicoes n x 3, normais, uv, triangulos)] ja' na pose"""
    na = esqueleto(o); W0 = {}
    def w(i):
        if i not in W0: p, m = no(o, i); m = np.array(m).reshape(4, 4); W0[i] = m if p < 0 else m @ w(p)
        return W0[i]
    def alvo(i):
        j = i
        while na[j] not in pose: j = no(o, j)[0]
        return np.linalg.inv(w(j)) @ pose[na[j]]
    K = {}; R = []
    for g, k, v in grupos(o):
        if g.startswith(('modelOPT', 'Hide_')): continue
        for vg, (nd, ms) in v.items():
            if k > 1 and vg != vaga_rosto: continue
            for m in ms:
                nv, st = h(o, m + 16), h(o, m + 18); a = np.frombuffer(o, 'u1', nv * st, m + u(o, m + 20)).reshape(nv, st); f = lambda p, n: a[:, p:p + 4 * n].copy().view('>f4').astype(float)
                P, N, uv = f(0, 3), f(12, 3), f(24, 2); q = st - 16; ix = a[:, q:q + 4][:, ::-1].astype(int); we = f(q + 4, 3); we = np.c_[we, 1 - we.sum(1)]; nl = h(o, m + 4); tl = m + u(o, m + 12)
                nodo = np.array(no(o, nd)[1]).reshape(4, 4); nodo = nodo if no(o, no(o, nd)[0])[0] < 0 else np.eye(4)
                P = (np.c_[P, np.ones(nv)] @ nodo)[:, :3]
                for tp, mat, s, os_ in tiras(o, m):
                    T = da_tira(s)
                    if not T: continue
                    kk = h(o, tp + 16); lp = m + u(o, tl + 4 * (kk if kk < nl else 0)); usa = np.unique(np.array(T)); V, M = np.zeros((nv, 3)), np.zeros((nv, 3))
                    for c in range(4):
                        for b in np.unique(ix[usa, c]):
                            e = usa[(ix[usa, c] == b) & (np.abs(we[usa, c]) > 1e-4)]
                            if not len(e): continue
                            z = os_[b if b < len(os_) else 0]; X = K.setdefault(z, alvo(z)); V[e] += we[e, c:c + 1] * (np.c_[P[e], np.ones(len(e))] @ X)[:, :3]; M[e] += we[e, c:c + 1] * (N[e] @ X[:3, :3])
                    R.append((mat, o[lp + 5] if h(o, lp) else -1, V, M, uv, np.array(T)))
    return R
def raster(L, tex, x_, z_, centro, esc, W, H, luz=(-.35, .45, .82), linha=True, tinta={}):
    X, Y, Z = map(np.array, (x_, (0., 1., 0.), z_)); Z = Z / np.linalg.norm(Z); img = np.zeros((H, W, 3)); zb = np.full((H, W), -1e9); nb = np.zeros((H, W, 3)); l = np.array(luz); l = l / np.linalg.norm(l)
    for mat, ti, V, N, uv, T in L:
        if ti < 0 or mat.lower().startswith('edge'): continue
        t = tex[ti]; th, tw = t.shape[:2]; px = (V - centro) @ X * esc + W / 2; py = H / 2 - (V - centro) @ Y * esc; pz = V @ Z; n = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9); n = np.c_[n @ X, n @ Y, n @ Z]
        pele = any(k in mat.lower() for k in ('face', 'eye', 'body', 'skin', 'hair', 'neck', 'mouth', 'hand')) ; olho = 'eye' in mat.lower()
        for a, b, c in T:
            x, y, z = px[[a, b, c]], py[[a, b, c]], pz[[a, b, c]]; ar = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
            if abs(ar) < 1e-6: continue
            x0, x1, y0, y1 = max(0, int(x.min())), min(W - 1, int(x.max()) + 1), max(0, int(y.min())), min(H - 1, int(y.max()) + 1)
            if x0 > x1 or y0 > y1: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5); w1 = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / ar; w2 = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / ar; w0 = 1 - w1 - w2
            q = w0 * z[0] + w1 * z[1] + w2 * z[2] + (.004 if olho else 0); m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & (q > zb[y0:y1 + 1, x0:x1 + 1])
            if not m.any(): continue
            w0, w1, w2 = w0[m][:, None], w1[m][:, None], w2[m][:, None]; s = w0 * uv[a] + w1 * uv[b] + w2 * uv[c]; k = t[(s[:, 1] * th).astype(int) % th, (s[:, 0] * tw).astype(int) % tw]; r = w0 * n[a] + w1 * n[b] + w2 * n[c]; r /= np.linalg.norm(r, axis=1, keepdims=True) + 1e-9
            if olho:
                v = k[:, 3] > 100; mm = np.zeros_like(m); mm[m] = v; m = mm; k = k[v]; r = r[v]; q_ = q[m]
                if not len(k): continue
            d = r @ l; som = np.where(d > .12, 1.0, .72) if pele else .62 + .42 * np.clip(d, 0, 1); bri = 0 if pele else np.clip(r @ (np.array([l[0], l[1], l[2] + 1]) / np.linalg.norm([l[0], l[1], l[2] + 1])), 0, 1) ** 26 * 110
            q_ = q[m]; zb[y0:y1 + 1, x0:x1 + 1][m] = q_; img[y0:y1 + 1, x0:x1 + 1][m] = k[:, :3] * tinta.get(mat, 1.) * som[:, None] + np.reshape(bri, (-1, 1)); nb[y0:y1 + 1, x0:x1 + 1][m] = r
    A = zb > -1e8
    if linha:                                                          # traco: salto de profundidade ou de dobra
        zz = np.where(A, zb, zb[A].min() - 1 if A.any() else 0); s = np.zeros_like(A)
        for dx, dy in ((2, 0), (0, 2)): j = np.abs(zz - np.roll(zz, (dy, dx), (0, 1))) > .045; s |= j; s |= np.roll(j, (-dy // 2, -dx // 2), (0, 1))
        img[s & A] *= .22
    return Image.fromarray(np.dstack([img.clip(0, 255), A * 255.]).astype('u1'), 'RGBA')
def desenho(C, cod, arq, anim, quadro, giro, centro, altura, W, H, vaga=0, ema=None, osso='Head', tomba=0):
    o = C.le('resource/chara/%s/%s.emo' % (cod, arq)); tex = {i: np.asarray(imagem(d)).astype(float) for i, (_, d) in enumerate(emb(C.le('resource/chara/%s/%s.emb' % (cod, arq)))) if d[24] in (0x86, 0x88)}; e = ema or C.le('resource/chara/%s/%s.ema' % (cod, cod))
    tinta = {}
    for mt, tec, m in materiais(C.le('resource/chara/%s/%s.emm' % (cod, arq))):
        K = {}
        for j in range(h(m, 64)): q = 68 + 40 * j; K.setdefault(m[q:q + 32].split(b'\0')[0].decode('latin1'), struct.unpack_from('>f', m, q + 36)[0])
        p = 'MatAmb' if mt.startswith('cloth') else 'MatDif'; tinta[mt] = np.array([K.get(p + c, 1.) for c in 'RGB']) * (1.7 if mt.startswith('hair') else 1); tinta[mt] = tinta[mt] / max(1, tinta[mt].max()); tinta[mt] = tinta[mt] ** (1 if mt.startswith(('cloth', 'hair')) else .45)
    if cod in NEGROS:
        for mt in tinta: tinta[mt] = tinta[mt] * (np.array([.42, .44, .52]) if mt.startswith('cloth') and mt != 'cloth_mask' and not any(c in mt for c in (('red',) if cod == 'BSY' else ('red', 'yellow', 'pink', 'purple', 'gold', 'blue', 'hero', 'orange'))) else 1)
    nome = next(n for n, *_ in ema_anims(e) if n[4:].upper() == anim); P = matrizes(e, nome, quadro); L = malha(o, P, vaga); a = np.radians(giro); x_, z_ = (np.cos(a), 0, np.sin(a)), (np.sin(a), 0, -np.cos(a)); c = P[osso][3, :3] + np.array(x_) * centro[0] + np.array([0, centro[1], 0])
    return raster(L, tex, x_, z_, c, H / altura, W, H, tinta=tinta)
if __name__ == '__main__':
    C = Cpk(JOGO + '/resource.cpk'); k = _a[1]; g = float(_a[2]) if len(_a) > 2 else 25
    im = Image.new('RGBA', (1500, 700), (70, 70, 90, 255)); r = desenho(C, k, k + '_00', 'BAS_STAND', 10, g, (0, -.15), 1.5, 700, 700); im.alpha_composite(r, (0, 0)); r = desenho(C, k, k + '_00', 'BAS_STAND', 10, g, (0, 0), .55, 700, 700); im.alpha_composite(r, (750, 0)); im.save(os.path.join(tempfile.gettempdir(), 'ret_%s.png' % k))
