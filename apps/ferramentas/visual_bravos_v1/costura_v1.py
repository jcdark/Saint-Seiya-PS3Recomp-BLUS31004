# Fecha as bordas abertas por um corte da malha (a cabeca trocada do Hyoga de Midgar deixava ver o vazio nos ombros, no peito e nas costas).
import numpy as np
def solda(P): _, ix = np.unique(P.round(4), axis=0, return_inverse=True); return ix.reshape(-1)
def abertas(Q):
    """arestas orientadas sem par: a face esta' de um lado so'"""
    n = int(Q.max()) + 1; a = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 0]]]); a = a[a[:, 0] != a[:, 1]]; c = a[:, 0].astype(np.int64) * n + a[:, 1]; d = a[:, 1].astype(np.int64) * n + a[:, 0]
    return a[~np.isin(c, d)]
def voltas(ar):
    """aneis fechados simples das arestas dadas (ponto repetido divide o anel)"""
    sai = {}; L = []
    for a, b in ar.tolist(): sai.setdefault(a, []).append(b)
    while sai:
        ini = next(iter(sai)); cam = [ini]; pos = {ini: 0}
        while True:
            v = cam[-1]; q = sai.get(v)
            if not q:
                cam.pop(); pos.pop(v, None)
                if not cam: break
                continue
            w = q.pop()
            if not q: del sai[v]
            if w in pos:
                i = pos[w]; L.append(cam[i:]); [pos.pop(x) for x in cam[i + 1:]]; cam = cam[:i + 1]
                if len(cam) == 1 and w not in sai: break
            else: pos[w] = len(cam); cam.append(w)
    return [a for a in L if len(a) > 2]
def remenda(p, nb):
    """triangula o anel p (n,3) com a menor soma de area e de quina entre vizinhos; nb = normal da face vizinha de cada aresta i -> i+1. Indices do anel."""
    n = len(p); C = np.full((n, n), np.inf); K = np.zeros((n, n), int); N = np.zeros((n, n, 3)); i = np.arange(n - 1); C[i, i + 1] = 0; N[i, i + 1] = nb[:-1]
    for d in range(2, n):
        for a in range(n - d):
            b = a + d; m = np.arange(a + 1, b); f = np.cross(p[b] - p[a], p[m] - p[a]); ar = np.linalg.norm(f, axis=1); u = f / (ar[:, None] + 1e-12)
            q = 2 - (u * N[a, m]).sum(1) - (u * N[m, b]).sum(1)
            if a == 0 and b == n - 1: q = q + 1 - (u @ nb[-1])
            c = C[a, m] + C[m, b] + ar * (1 + 1.5 * q); j = int(c.argmin()); C[a, b] = c[j]; K[a, b] = m[j]; N[a, b] = u[j]
    T = []; pilha = [(0, n - 1)]
    while pilha:
        a, b = pilha.pop()
        if b - a < 2: continue
        m = K[a, b]; T.append((a, b, m)); pilha += [(a, m), (m, b)]
    return np.array(T)
def fecha(P, T0, fica, tambem=lambda c: False):
    """T0 inteiro, mascara do que ficou -> triangulos novos (indices de P), nos aneis que o corte tocou e naqueles cujo centro passa em 'tambem'"""
    ix = solda(P); rep = np.zeros(ix.max() + 1, int); Q = ix[T0]; u = np.unique(T0[fica]); rep[ix[u]] = u; X = np.zeros((len(rep), 3)); X[ix] = P; A = Q[fica]; ar = abertas(A); M = len(rep)
    antes = set((abertas(Q) @ [M, 1]).tolist()); fn = np.cross(X[A[:, 1]] - X[A[:, 0]], X[A[:, 2]] - X[A[:, 0]]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    viz = {(int(A[i, j]), int(A[i, (j + 1) % 3])): i for i in range(len(A)) for j in range(3)}; novos = []; conta = []
    for v in voltas(ar):
        e = list(zip(v, v[1:] + v[:1])); nov = sum(a * M + b not in antes for a, b in e); c = X[v].mean(0)
        if not (nov or tambem(c)): conta.append((len(v), nov, 'fica aberto', c.round(3).tolist())); continue
        v = v[::-1]; nb = np.array([fn[viz[(b, a)]] for a, b in zip(v, v[1:] + v[:1])]); t = remenda(X[v], nb)      # ao contrario: a face nova anda a aresta no outro sentido
        novos.append(rep[np.array(v)[t]][:, [0, 2, 1]]); conta.append((len(v), nov, 'fechado', c.round(3).tolist()))
    return (np.concatenate(novos) if novos else np.zeros((0, 3), int)), conta
