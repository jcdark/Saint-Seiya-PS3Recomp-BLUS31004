"""Folhas de arte do jogo (nomes, retratos, titulos, barras e VENCEU), com o texto de nomes_texto_v1.
uso: python folhas_v2.py PASTA_MONTADA JOGO [grava]     PASTA_MONTADA = saida de extras_artes_montar_v6.py --saida
Repoe as celulas dos personagens do Criador (visuais/personagens.txt) e guarda os arquivos trocados em JOGO/antes_artes_N."""
import glob, os, shutil, struct, subprocess, sys, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); RAIZ = os.path.dirname(os.path.dirname(AQUI)); FERR = RAIZ + '/ferramentas'
sys.path[:0] = [AQUI]
from PIL import Image
import nomes_texto_v1 as TX
FIXOS, CHEIA, TIT_Y = 37, 32, 0
def montador():
    f = FERR + '/extras_artes_montar_v6.py'; s = open(f, encoding='utf8').read().rstrip(); g = {'__file__': f, '__name__': 'peca'}; argv, sys.argv = sys.argv, [f]
    try: exec(s[:-len('main()')], g)
    finally: sys.argv = argv
    return g
def celulas(no, no_es, ti, ti_es, retrato, estilo=''):
    d = dict(TX.conjunto(no, no_es, ti or ' ', ti_es or ti or ' ', estilo), retrato=retrato.convert('RGBA'))
    if not ti.strip(): d['titulo'] = d['titulo_ES'] = Image.new('RGBA', (512, 64))      # sem titulo: celula vazia
    return d
def personagem(A, k, cod, idb, le, g=None):
    """celulas da linha k nas folhas. le(caminho) -> bytes da folha atual; devolve {caminho: bytes}"""
    g = g or montador(); poe, P = g['poe'], g['P']; sai = {}; assert k >= g['CHEIA']; (rx, ry), (nx, ny), (tx, ty) = g['lugar'](k); V = g['pega']('avisos_versus_montar_v4.py')
    for e, f in (('BR', ''), ('ES', '_ES')):
        n = '/extras/pronto/titulos_%s.dxt5' % e; b = le(n); w = struct.unpack('<I', b[:4])[0]
        sai[n] = b[:16] + poe(b[16:], w, [(rx, ry, A['retrato']), (nx, ny, A['nome' + f]), (tx, ty, A['titulo' + f])])
        b = le('/extras/pronto/barras_%s.dxt5' % e); w, h = struct.unpack('<2I', b[:8]); d = b[16:]; yb = idb * 30; y0, y1 = yb // 4, (yb + 33) // 4
        q = P['dds'](w, h, d).convert('RGBA'); q.paste(A['barra_esquerda' + f], (0, yb)); q.paste(A['barra_direita' + f], (256, yb)); r = poe(d, w, [(0, y0 * 4, q.crop((0, y0 * 4, w, y1 * 4)))])
        sai['/extras/pronto/barra_%s_%s.dxt5' % (cod, e)] = struct.pack('<4I', y0, y1 - y0, 0, (y1 - y0) * w * 4) + r[y0 * w * 4:y1 * w * 4]
        with tempfile.TemporaryDirectory() as t: V['saida'] = t; V['grava']('v', [V['corta'](A['nome' + f]), V['corta'](V['arte']('versus_venceu' + f))]); sai['/versus/pronto/venceu_%s_%s.dxt5' % (cod, e)] = open(t + '/v.dxt5', 'rb').read()
    return sai
def troca(novos, jogo):
    """grava {caminho em visuais/arte: bytes}, guardando os antigos"""
    assert 'SaintSeiyaRecomp' not in subprocess.run('tasklist', capture_output=True, text=True, errors='ignore').stdout, 'feche o jogo antes'
    g = jogo + '/antes_artes_%d' % next(i for i in range(1, 999) if not os.path.exists(jogo + '/antes_artes_%d' % i)); m = 0
    for n, d in novos.items():
        c = jogo + '/visuais/arte' + n
        if os.path.exists(c):
            if open(c, 'rb').read() == d: continue
            os.makedirs(os.path.dirname(g + '/visuais/arte' + n), exist_ok=True); shutil.copy2(c, g + '/visuais/arte' + n)
        open(c, 'wb').write(d); m += 1; assert open(c, 'rb').read() == d
    print(m, 'arquivos trocados; os antigos em', g); return g
def main(pasta, jogo, grava=False):
    jogo = jogo.replace('\\', '/'); novos = {}
    for c in glob.glob(pasta + '/*.dxt5'): n = os.path.basename(c); novos[('/versus' if n.startswith('venceu_') else '/extras') + '/pronto/' + n] = open(c, 'rb').read()
    le = lambda n: novos[n] if n in novos else open(jogo + '/visuais/arte' + n, 'rb').read(); pt = jogo + '/visuais/personagens.txt'; g = montador()
    import json
    for i, l in enumerate(x.strip() for x in open(pt, encoding='utf8') if x.strip() and x[0] != '#') if os.path.exists(pt) else []:
        cod, base, _, no, ne = (l.split(';') + [''])[:5]; p = max(glob.glob(RAIZ + '/Criador-App/instalados/%s*' % no.replace(' ', '_')), key=os.path.getmtime)
        ti = json.load(open(p + '/titulo.json', encoding='utf8')) if os.path.exists(p + '/titulo.json') else TITULOS.get(no, ['', ''])
        novos.update(personagem(celulas(no, ne, ti[0], ti[1], Image.open(p + '/retrato.png')), FIXOS + i, cod, ['SEY', 'SRU', 'HYG', 'SYN', 'IKI', 'MRN', 'SNA', 'JAB', 'MUU', 'ARD'].index(base), le, g)); print('reposto:', l, ti, 'de', p)
    print(len(novos), 'arquivos'); return troca(novos, jogo) if grava else novos
TITULOS = {}
if __name__ == '__main__': main(sys.argv[1], sys.argv[2], 'grava' in sys.argv[3:])
