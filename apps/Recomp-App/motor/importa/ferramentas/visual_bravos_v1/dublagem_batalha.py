# -*- coding: utf-8 -*-
"""Vozes de batalha em portugues do Alma dos Soldados nos bancos do Batalha: BT_XXX_VC (gritos, golpes, provocacoes) e BBA (golpes maximos). As falas sao as mesmas nos dois jogos:
liga pelo nome, confere que a gravacao JAPONESA do Alma e' a mesma do Batalha e entao usa o par portugues. Sem par, fica o japones.
  python dublagem_batalha.py [PASTA]     relatorio; com PASTA (nova) grava os bancos prontos nela"""
import collections, subprocess, tempfile, wave
from concurrent.futures import ThreadPoolExecutor
from poseidon_golpes import *
R, W = regravador(); from hinfo import info
BR = 'resource/sound/BR/'
def pcm(h, sr=16000):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'hca', '-i', '-', '-f', 's16le', '-ac', '1', '-ar', str(sr), '-'], input=h, capture_output=True); assert r.returncode == 0 and r.stdout, r.stderr[:200]
    return np.frombuffer(r.stdout, '<i2').astype(float)
def cor(a, b):
    """semelhanca de duas gravacoes em qualquer deslocamento: 1 = a mesma"""
    n = 1 << int(np.ceil(np.log2(len(a) + len(b)))); d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n).max() / d) if d else 0.
def nomes(acb):
    r = R.Utf(acb).rows[0]; C, N = R.Utf(r['CueTable']), R.Utf(r['CueNameTable']); return {C.get('CueId', N.get('CueIndex', i)): N.S(N.get('CueName', i)) for i in range(len(N.rows))}
def limpo(h, sr):
    """a fala sem o atraso e a sobra do codificador, na taxa pedida"""
    o = info(h)['sr']; x = pcm(h, o)[128:128 + R.amostras(h)].astype('<i2').tobytes()
    if o == sr: return np.frombuffer(x, '<i2').astype(float)
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', str(o), '-ac', '1', '-i', '-', '-f', 's16le', '-ar', str(sr), '-'], input=x, capture_output=True, check=True).stdout, '<i2').astype(float)
def codifica(L):
    """[(onda, hca do Batalha)] -> [hca com o cabecalho e os parametros do Batalha]"""
    if not L: return []
    with tempfile.TemporaryDirectory() as d:
        for i, (x, o) in enumerate(L):
            with wave.open('%s/%d.wav' % (d, i), 'wb') as f: f.setparams((1, 2, info(o)['sr'], 0, 'NONE', '')); f.writeframes((-x).round().clip(-32768, 32767).astype('<i2').tobytes())   # o VGAudio inverte a onda
        open(d + '/l.txt', 'w', encoding='utf8').write('\n'.join('%s/%d.wav|%s/%d.hca' % (d, i, d, i) for i in range(len(L))))
        subprocess.run([os.path.join(RAIZ, 'dublagem', 'ferramentas_dublagem_v1', 'wav2hca.exe'), '@%s/l.txt' % d], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        r = [hca13(R, open('%s/%d.hca' % (d, i), 'rb').read(), o) for i, (_, o) in enumerate(L)]
    for (x, _), h in zip(L, r): y = limpo(h, info(h)['sr']); assert abs(len(y) - len(x)) < 2 and cor(x, y) > .98 and np.dot(x[:len(y)], y[:len(x)]) > 0
    return r
class Alma:
    """falas do Alma: nome -> [(banco, japones, portugues)]"""
    def __init__(s):
        s.c = Cpk(os.path.join(ALMA, 'localize.cpk')); s.i = collections.defaultdict(list); s.b = {}; s.p = {}
        for f in sorted(s.c.f):
            if f.startswith(BR) and f.endswith('.acb'):
                a = s.c.le(f); x = cues(R, W, a)
                for k, n in nomes(a).items():
                    if x.get(k): s.i[n].append((f[len(BR):-4], k))
    def banco(s, b, p):
        if (b, p) not in s.b:
            n = 'resource/sound/%s%s.' % (p, b); a = s.c.le(n + 'acb'); q = R.Utf(a).rows[0].get('AwbFile'); e = s.c.le(n + 'awb') if n + 'awb' in s.c.f else None
            s.b[b, p] = cues(R, W, a), {0: afs2(q) if q else {}, 1: afs2(e) if e else {}}
        return s.b[b, p]
    def par(s, b, k):
        r = []
        for p in ('', 'BR/'):
            x, H = s.banco(b, p); (t, i) = x[k][0]; r.append(H[t][i])
        return r
    def som(s, h):
        if h not in s.p: s.p[h] = pcm(h)
        return s.p[h]
def procura(al, c, n, som):
    """-> onda em portugues da fala, ou o motivo de ficar em japones"""
    m = 'nao existe no Alma'
    L = [x for q in (n, '%s_%s' % (c, n), '%s_%s_DUMMY' % (c, n)) for x in al.i.get(q, [])]
    for b, k in sorted(L, key=lambda x: x[0] != 'BT_%s_VC' % c):
        j, p = al.par(b, k)
        if cor(som, al.som(j)) < .8: m = 'outra gravacao no Alma'; continue
        if j == p or cor(al.som(j), al.som(p)) > .9: m = 'em japones tambem no Alma'; continue
        if np.abs(al.som(p)).max() < 200: m = 'muda no Alma'; continue
        return p, b
    return None, m
def banco(sb, al, c):
    a, e = (sb.le('resource/sound_sa/BT_%s_VC.%s' % (c, x)) for x in ('acb', 'awb')); x, nm = cues(R, W, a), nomes(a); q = R.Utf(a).rows[0]['AwbFile']
    H = {0: W.awb(q) if q else {}, 1: W.awb(e)}; O = {}
    for k in sorted(x):
        for w in x[k]: O.setdefault(w, nm[k])
    N = {0: {}, 1: {}}; fica = []; de = {}
    with ThreadPoolExecutor(12) as ex: P = dict(zip(O, ex.map(lambda w: pcm(H[w[0]][w[1]]), O)))
    for w, n in O.items():
        if np.abs(P[w]).max() < 200: continue                                        # vaga vazia (DAMMY)
        p, m = procura(al, c, n, P[w])
        if p: de[w] = p
        else: fica.append((n, m))
    igual = lambda w: all(info(de[w])[v] == info(H[w[0]][w[1]])[v] for v in ('sr', 'ch')) and info(de[w])['comp'][0] == info(H[w[0]][w[1]])['dec'][0]
    refaz = [w for w in de if not igual(w)]                                          # outra taxa (as provocacoes do Batalha sao 24 kHz)
    novo = dict(zip(refaz, codifica([(limpo(de[w], info(H[w[0]][w[1]])['sr']), H[w[0]][w[1]]) for w in refaz])))
    for w in de: de[w] = N[w[0]][w[1]] = novo[w] if w in novo else hca13(R, de[w], H[w[0]][w[1]])
    e2 = R.grava_awb(e, N[1]) if N[1] else e; t, _ = R.grava_acb(a, N[0], e2 if N[1] else None, N[1]); d = t.bytes(32)
    M = {0: W.awb(R.Utf(d).rows[0]['AwbFile']) if q else {}, 1: W.awb(e2)}; assert cues(R, W, d) == x      # relido do arquivo pronto
    for s in (0, 1):
        assert set(M[s]) == set(H[s])
        for i in H[s]: assert M[s][i] == de.get((s, i), H[s][i]), (c, s, i)
    return d, e2, len(de), fica

# --- golpes maximos: a cena tem outro ritmo no Alma, entao cada frase vai para o tempo que tem no Batalha
Q = 160                                                                              # 10 ms a 16 kHz
def frases(x, gap=.1, piso=.05):
    """[(inicio, fim)] em quadros de 10 ms"""
    e = np.sqrt((x[:len(x) // Q * Q].reshape(-1, Q) ** 2).mean(1)); r = []
    for i in np.flatnonzero(e > max(piso * np.abs(x).max(), 25)):
        if r and i - r[-1][1] <= gap * 100: r[-1][1] = i + 1
        else: r.append([i, i + 1])
    return [(int(a), int(b)) for a, b in r if b - a >= 6]
FAIXAS = np.unique(np.geomspace(6, 200, 33).astype(int))
def espectro(x):
    x = np.concatenate([x, np.zeros(512)]); f = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, 512)[::Q] * np.hanning(512))) ** 2
    m = np.log10(np.stack([f[:, a:b].mean(1) for a, b in zip(FAIXAS[:-1], FAIXAS[1:])], 1) + 1e4); return m - m.mean(1, keepdims=True), m.mean(1)
def encaixa(a, b):
    """-> (quadro de b onde a comeca, nota 0 a 1). Compara o desenho do som: resiste ao eco que o Batalha poe na voz"""
    (A, ea), (Z, _) = espectro(a), espectro(b); I = np.flatnonzero(ea > ea.max() - 2); A = A[I]; na, nz = np.linalg.norm(A, axis=1), np.linalg.norm(Z, axis=1) + 1e-6; r = {}
    for k in range(-20, len(Z) - I[-1]):
        J = I + k; o = J >= 0; r[k] = (np.einsum('ij,ij->i', A[o], Z[J[o]]) / (na[o] * nz[J[o]])).sum() / len(I)
    k = max(r, key=r.get, default=0); return k, r.get(k, 0.)
NOTA = .83                                                                           # as cenas conferidas pela onda dao .85 a 1; gravacao diferente, ate .78
PAR = {'BBA_ARD_GRHD': 'BBA_ARD_GRH', 'BBA_KNN_GEP': 'BBA_SGA_GEP'}
def cena(sb, al, g):
    """-> (acb, awb, trechos trocados, segundos de voz que seguem em japones) ou None"""
    b = g.split('/')[-1][:-4]; f = 'BBA__VC/%s_VC' % PAR.get(b, b)
    if BR + f + '.acb' not in al.c.f: return None
    a, e = sb.le(g), sb.le(g[:-3] + 'awb'); H = W.awb(e); o = H[0]; k, = [k for k, x in al.banco(f, '')[0].items() if x]; j, p = al.par(f, k)
    P, J, B = (limpo(h, 16000) for h in (o, j, p)); voz = limpo(o, 48000); novo = voz.copy(); b48 = limpo(p, 48000); FJ, FP, FB = frases(J), frases(P), frases(B); T = []
    for n, (u, v) in enumerate(FJ):
        if v - u < 35: continue
        i, nota = encaixa(J[u * Q:v * Q], P)
        if nota < NOTA: continue
        fim = FJ[n + 1][0] if n + 1 < len(FJ) else 10 ** 9; ini = u if n else -99                      # as frases em portugues que comecam no lugar desta
        L = [x for x in FB if ini - 35 <= x[0] < fim - 35]
        if not L:                                                                    # duas frases japonesas viraram uma so: apaga, se a anterior foi trocada
            if n and T and T[-1][5] == n - 1: T.append((i, i + v - u, None, None, i - u, n, nota))
            continue
        T.append((i, i + v - u, max(L[0][0] - 3, 0), min([L[-1][1] + 40] + [x[0] - 3 for x in FB if x[0] > L[-1][0]]), i - u, n, nota))
    if not T: return None
    apaga = []
    for i, z, *_ in T: apaga.append((max(i - 5, 0), min([x[0] - 3 for x in FP if x[0] > z + 5] + [q[0] - 5 for q in T if q[0] > i] + [len(voz) // 480])))   # com o eco, ate a fala seguinte
    m = np.ones(len(voz))
    for i, z in apaga: m[i * 480:z * 480] = 0
    m = np.convolve(m, np.ones(480) / 480, 'same'); novo *= m
    for i, z, x, y, d, *_ in T:
        if x is None: continue
        r = lambda q: np.sqrt((q ** 2).mean()) + 1; s = b48[x * 480:y * 480] * np.clip(r(P[max(i, 0) * Q:z * Q]) / r(J[(i - d) * Q:(z - d) * Q]), .5, 2)          # mesmo volume da cena
        w = max(x + d, 0) * 480; s = s[:len(novo) - w].copy(); q = min(480, len(s)); s[-q:] *= np.linspace(1, 0, q); novo[w:w + len(s)] += s
    h, = codifica([(novo.clip(-32768, 32767), o)]); assert len(h) == len(o) and info(h)['blocks'] == info(o)['blocks'], b
    e2 = R.grava_awb(e, {0: h}); t, _ = R.grava_acb(a, {}, e2, {0: h}); d = t.bytes(32); M = W.awb(e2); assert cues(R, W, d) == cues(R, W, a) and M == {**H, 0: h}
    fica = sum(not any(x <= q < y for x, y in apaga) for i, z in FP for q in range(i, z)) / 100
    return d, e2, [(round(i / 100, 1), round((y - x) / 100, 1), round(float(n), 2)) for i, z, x, y, *_, n in T if y], fica
CODIGOS = 'AFR ARD DOK DTH HYG IKI IOR IOS JAB JMN KMU KNN MIR MRN MUU ODN RDA SEY SGA SHK SIT SNA SRA SRE SRU SYN'.split()
def arquivos(sb):
    """-> ({nome: bytes}, linhas do relatorio)"""
    al = Alma(); r, rel = {}, []
    for c in CODIGOS:
        a, e, n, f = banco(sb, al, c); T = 'resource/sound_sa/BT_%s_VC.' % c; r[T + 'acb'], r[T + 'awb'] = a, e
        rel.append('%s: %d falas em portugues, %d em japones%s' % (c, n, len(f), ''.join('; %s (%s)' % x for x in f))); print(rel[-1], flush=True)
    for g in sorted(f for f in sb.f if '/sound_sa/BBA/' in f and f.endswith('.acb')):
        x = cena(sb, al, g); b = g.split('/')[-1][:-4]
        if x: r[g], r[g[:-3] + 'awb'] = x[:2]
        rel.append('%s: %s' % (b, 'fica em japones' if not x else 'portugues em (segundo, duracao, nota) %s%s' % (x[2], '; ainda %.1f s de voz em japones' % x[3] if x[3] > .3 else ''))); print(rel[-1], flush=True)
    return r, rel
def junta(sb, n, meu, dub, parcial):
    """um banco com vozes importadas E dublagem do dono (dublagem/ptbr), fala por fala: a importada fica; a do dono entra no resto e nos golpes maximos
    importados so' em parte. n = nome sem extensao; meu e dub = {'acb': bytes, 'awb': bytes} -> (acb, awb, quantas do dono, quantas dele ficaram de fora)"""
    a, e = sb.le(n + '.acb'), sb.le(n + '.awb')
    def ondas(b): q = R.Utf(b['acb']).rows[0]['AwbFile']; return {**{(0, i): x for i, x in (W.awb(q) if q else {}).items()}, **{(1, i): x for i, x in W.awb(b['awb']).items()}}
    H, M, I = (ondas(b) for b in ({'acb': a, 'awb': e}, meu, dub)); assert set(H) == set(M) == set(I), n
    ele = {w for w in H if M[w] != H[w]}; imp = {w for w in H if I[w] != H[w]}; fora = set() if n.split('/')[-1] in parcial else ele & imp
    quer = {w: M[w] if w in ele - fora else I[w] for w in H}; N = {s: {i: x for (t, i), x in quer.items() if t == s and x != H[t, i]} for s in (0, 1)}
    e2 = R.grava_awb(e, N[1]) if N[1] else e; t, _ = R.grava_acb(a, N[0], e2 if N[1] else None, N[1]); d = t.bytes(32); assert ondas({'acb': d, 'awb': e2}) == quer and cues(R, W, d) == cues(R, W, a), n
    return d, e2, len(ele - fora), len(fora)
if __name__ == '__main__':
    r, _ = arquivos(Cpk(os.path.join(JOGO, 'resource.cpk')))
    for n, d in r.items() if sys.argv[1:] else ():
        q = os.path.join(sys.argv[1], *n.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'xb').write(d)
