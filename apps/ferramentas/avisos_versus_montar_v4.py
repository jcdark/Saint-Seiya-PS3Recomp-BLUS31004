# Avisos do Versus com a letra do jogo: arte/versus/versus_*.png (512x64, fundo transparente) + nomes e numeros do proprio jogo
# -> arte/versus/pronto/*.dxt5 (512x60). O jogo le a pasta ao abrir cada aviso; nao precisa compilar. So' uso local, nunca no repositorio.
# uso: python avisos_versus_montar_v4.py [--artes PASTA] [--saida PASTA_NOVA]
import io, os, struct, sys
import numpy as np
from PIL import Image
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI); sys.path.insert(0, RAIZ + '/dublagem')
def arg(n, p): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else p
artes, saida = arg('--artes', RAIZ + '/arte/versus'), arg('--saida', RAIZ + '/arte/versus/pronto')
NOMES = {'SEY': 0, 'SRU': 3, 'HYG': 4, 'SYN': 5, 'IKI': 6, 'JAB': 9, 'MUU': 10, 'ARD': 11, 'SGA': 13, 'DTH': 14, 'IOR': 15, 'SHK': 16,
         'DOK': 17, 'MIR': 18, 'IOS': 19, 'SRA': 20, 'KMU': 21, 'AFR': 22}     # Gemeos (JMN) aparece como ??? no jogo: fica o texto comum
abre = lambda p: Image.open(p).convert('RGBA')
modelos = [abre(RAIZ + '/arte/versus/' + f) for f in os.listdir(RAIZ + '/arte/versus') if f.startswith('modelo_') and f.endswith('.png')]
def arte(n):
    im = abre(artes + '/' + n + '.png'); a = np.asarray(im)[..., 3]
    assert not any(m.size == im.size and m.tobytes() == im.tobytes() for m in modelos), n + ': ainda e\' uma copia do modelo'
    assert 64 <= im.height <= 72 and im.width <= 1024, '%s: precisa ter 64 de altura, tem %dx%d' % (n, *im.size)
    im = im.crop((0, im.height - 64, im.width, im.height)); a = np.asarray(im)[..., 3]      # v4: sobra de altura sai por cima
    assert a.min() == 0 and (a == 0).mean() > .15, n + ': o fundo precisa ser transparente'
    assert n != 'versus_tempo_ES' or '--aceita-tempo-es' in sys.argv, n + ': escrito TIENPO; o certo e\' TIEMPO'
    return im
def corta(im):                                              # so' na largura: a altura guarda a linha de base
    x = np.where(np.asarray(im)[..., 3].max(0) > 8)[0]; return im.crop((x[0], 0, x[-1] + 1, 64))
def folha(lingua):                                          # nomes: CHALLENGE.emb, textura 15 (1024x1024, celulas de 512x64)
    import montar_ptbr as m
    with open(m.ORIG, 'rb') as o:
        for r in m.indice(m.ORIG)[2][3]:
            if m.caminho(r).endswith('/%s/CHALLENGE.emb' % lingua): o.seek(2048 + r['FileOffset']); b = o.read(r['FileSize']); break
    t = struct.unpack('>I', b[24:28])[0]; a, s = struct.unpack('>2I', b[t + 15 * 8:t + 15 * 8 + 8]); h = b[t + 15 * 8 + a:t + 15 * 8 + a + s]
    w, alt = struct.unpack('>2H', h[32:36]); assert h[24] & 0x9F == 0x88
    d = b'DDS ' + struct.pack('<7I44x', 124, 0x1007, alt, w, 0, 0, 0) + struct.pack('<2I4s5I', 32, 4, b'DXT5', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    return Image.open(io.BytesIO(d + h[128:128 + w * alt])).convert('RGBA')
def digitos():
    im = abre(RAIZ + '/arte/versus/modelo_numeros_laranja.png'); c = np.asarray(im)[..., 3].max(0) > 8
    b = np.flatnonzero(np.diff(np.r_[0, c.astype(int), 0])); b = b.reshape(-1, 2); assert len(b) == 10, len(b)
    return [im.crop((x, 0, y, 64)) for x, y in b]
MED = {}
def grava(nome, partes, vao=14):
    w = sum(p.width for p in partes) + vao * (len(partes) - 1); f = Image.new('RGBA', (w, 64)); x = 0
    for p in partes: f.paste(p, (x, 0)); x += p.width + vao
    k = min(60 / 64, 506 / w); a = np.asarray(f).astype('float32'); a[..., :3] *= a[..., 3:] / 255       # reduz com alfa pre-multiplicado
    MED[nome] = (w, round(k, 3)); t = (max(1, round(w * k)), max(1, round(64 * k)))
    a = np.dstack([np.asarray(Image.fromarray(a[..., c], 'F').resize(t, Image.LANCZOS)) for c in range(4)]).clip(0, 255)
    a[..., :3] = np.divide(a[..., :3] * 255, a[..., 3:], out=np.zeros_like(a[..., :3]), where=a[..., 3:] > 0).clip(0, 255)
    q = np.zeros((60, 512, 4), 'uint8'); y, x = (60 - t[1]) // 2, (512 - t[0]) // 2; q[y:y + t[1], x:x + t[0]] = a.round()
    orig = np.asarray(f); borda = orig[(orig[..., 3] > 60) & (orig[..., 3] < 200)][:, :3]        # sob o quase transparente, a cor da borda: sem pontos claros
    v = q[..., 3] < 24; q[v, :3] = np.median(borda, 0); q[q[..., 3] < 8, 3] = 0
    o = io.BytesIO(); Image.fromarray(q).save(o, 'DDS', pixel_format='DXT5'); d = o.getvalue()[128:]; assert len(d) == 30720
    open('%s/%s.dxt5' % (saida, nome), 'xb').write(d)
def main():                                                # v4: monta o que estiver pronto; rodar de novo refaz so' o que mudou de arte
    def tenta(n):
        try: return corta(arte(n))
        except (AssertionError, FileNotFoundError) as e: print('fora:', n, '-', e); return None
    A = {n: tenta('versus_' + n) for n in ('round', 'empate', 'tempo', 'tempo_ES', 'venceu', 'venceu_ES')}
    os.makedirs(saida); D = digitos()                       # a pasta precisa ser nova: guardar a anterior com outro nome
    for s, lingua, f in (('BR', 'BR', ''), ('ES', 'SP', '_ES')):
        if A['round']:
            for n in range(1, 10): grava('round_%d_%s' % (n, s), [A['round'], D[n]])
        if A['tempo' + f]: grava('tempo_' + s, [A['tempo' + f]])
        if A['empate']: grava('empate_' + s, [A['empate']])
        if A['venceu' + f]:
            fl = folha(lingua)
            for cod, i in NOMES.items():
                x, y = i // 16 * 512, i % 16 * 64; grava('venceu_%s_%s' % (cod, s), [corta(fl.crop((x, y, x + 512, y + 64))), A['venceu' + f]])
    print(len(os.listdir(saida)), 'avisos em', saida); print('reduzidos na largura:', {n: v for n, v in MED.items() if v[1] < .937})
main()
