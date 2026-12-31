# -*- coding: utf-8 -*-
"""Gritos dos inimigos que o Alma nao tem (Cavaleiros Negros, Misty, Cassius, soldados): usa o grito em portugues de um lutador do Alma.
O numero do grito e' a mesma acao em todos os lutadores (B_BSE_18 e B_SEY_18), entao o par e' pelo numero. De 44 em diante sao nomes de golpe, proprios de cada um:
ficam em japones, para o dono dublar. Tambem ficam as frases 13 e 14 dos soldados.
  python gritos_alma_v1.py TODOS_PTBR/patch_data.cpk [SAIDA.json]     monta em memoria e mostra os pares; SAIDA = arquivos que ganharam portugues"""
import csv, json, re
from dublagem_batalha import *
PLAN = os.path.join(RAIZ, 'dublagem', 'extracao_v1', 'planilhas', 'gritos_e_golpes.csv')
VOZ = dict(BSE='SEY', BSR='SRU', BHY='HYG', BSY='SYN', BI1='IKI', BMR='MRN', BSN='SNA', BMS='JAB', MST='AFR', CSO='ARD', ZAA='IOR', ZAB='SRA', ZAC='MIR', ZAD='KMU', ZAE='DTH', ZAF='IOS', GKG='SGA', GKH='DOK')
SOLDADO = [6, 7, 8, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24]                          # 0 a 2 ataque, 3 a 12 apanhando
TETO = 4.5                                                                           # segundos
def inimigos(sb, dub):
    """dub = {nome: bytes} dos bancos ja' em portugues -> ({nome: bytes}, {arquivo da planilha: (nome, par, s antes, s depois)}, o que ficou em japones)"""
    T, C = {}, {}
    for r in csv.DictReader(open(PLAN, encoding='utf-8-sig'), delimiter=';'):
        O = [(m[1], m[2], int(m[3])) for o in r['origem_no_jogo'].split(' | ') for m in [re.match(r'(.+?)#(awb|acb)(\d+)', o)] if m]
        T[os.path.basename(r['arquivo'])[:-4]] = O, r['legenda_pt'] or r['legenda_en'], r['arquivo']
    def ler(b, le):
        a = le('resource/sound_sa/%s.acb' % b); q = R.Utf(a).rows[0]['AwbFile']; n = 'resource/sound_sa/%s.awb' % b; return a, {'acb': W.awb(q) if q else {}, 'awb': W.awb(le(n)) if n in sb.f else {}}
    def som(q):
        """grito em portugues do lutador, sem silencio no fim; None se nao foi importado ou tem legenda"""
        if q not in C:
            C[q] = None
            if q in T and not T[q][1] and T[q][0]:
                b, l, i = T[q][0][0]; h = ler(b, dub.__getitem__)[1][l][i]
                if h != ler(b, sb.le)[1][l][i]:
                    x = limpo(h, 48000); v = np.flatnonzero(np.abs(x) > 200); C[q] = x[:v[-1] + 2400] if len(v) else None
        return C[q]
    novo, feito, fica = collections.defaultdict(dict), {}, []; J = {}
    for n, (O, leg, arq) in T.items():
        m = re.match(r'B_([A-Z0-9]{3})_?(\d\d)$', n)
        if not m or m[1] not in VOZ or not O: continue
        c, k = m[1], int(m[2]); z = c[:2] == 'ZA' or c[:2] == 'GK'
        if leg or k >= 44 or z and k > 12: fica.append(arq); continue
        k = SOLDADO[k] if z else k; b, = {o[0] for o in O}; assert b[3:6] not in CODIGOS
        if b not in J: J[b] = ler(b, sb.le)
        o = J[b][1][O[0][1]][O[0][2]]; j = limpo(o, 48000); g = next((g for g in (range(3, 15), range(15, 25)) if k in g), ())
        L = [k] + sorted((i for i in g if i != k and som('B_%s_%02d' % (VOZ[c], i)) is not None), key=lambda i: abs(np.log(len(som('B_%s_%02d' % (VOZ[c], i))) / len(j))))
        L = [q for q in ('B_%s_%02d' % (VOZ[c], i) for i in L) if som(q) is not None and len(som(q)) < TETO * 48000]
        if not L: fica.append(arq); continue
        x = som(L[0]); rms = lambda y: np.sqrt((y ** 2).mean()) + 1; x = x * np.clip(rms(j) / rms(x), .5, 2); feito[arq] = n, L[0], round(len(j) / 48000, 2), round(len(x) / 48000, 2)
        sr = info(o)['sr']
        if sr != 48000: x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', '48000', '-ac', '1', '-i', '-', '-f', 's16le', '-ar', str(sr), '-'], input=x.clip(-32768, 32767).astype('<i2').tobytes(), capture_output=True, check=True).stdout, '<i2').astype(float)
        for _, l, i in O: novo[b][l, i] = x.clip(-32768, 32767), J[b][1][l][i]
    r = {}
    for b, d in novo.items():
        assert all(l == 'acb' for l, _ in d), b
        H = dict(zip([i for _, i in d], codifica(list(d.values())))); a, M = J[b]; t, _ = R.grava_acb(a, H, None, {}); a2 = t.bytes(32)
        assert cues(R, W, a2) == cues(R, W, a) and W.awb(R.Utf(a2).rows[0]['AwbFile']) == {**M['acb'], **H}, b                   # so' os gritos mudaram
        r['resource/sound_sa/%s.acb' % b] = a2
    return r, feito, fica
if __name__ == '__main__':
    p = Cpk(sys.argv[1]); sb = Cpk(os.path.join(JOGO, 'resource.cpk')); r, f, z = inimigos(sb, type('D', (), {'__getitem__': lambda s, n: p.le(n)})())
    print(len(r), 'bancos,', len(f), 'gritos em portugues,', len(z), 'ficam em japones; mesmo numero:', sum(a[-2:] == b[-2:] for a, b, *_ in f.values()))
    print('mais longos que o japones:', sorted(((round(d - c, 2), a, b) for a, b, c, d in f.values()), reverse=True)[:12]); print([x for x in f.values() if x[0][-2:] != x[1][-2:] and x[0][2:4] != 'ZA' and x[0][2:5] != 'GKG'])
    if sys.argv[2:]: json.dump({'prontas': {a: x[1] for a, x in f.items()}}, open(sys.argv[2], 'x', encoding='utf8'), ensure_ascii=False, indent=1)
