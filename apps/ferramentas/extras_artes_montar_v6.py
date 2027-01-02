# Artes de TODOS os personagens novos da selecao -> pasta de saida, que o port le ao abrir o Versus; mudar uma arte nao pede compilacao.
# v2 (75x54): os NOVE do Alma dos Soldados na MESMA ordem de NOVOS em ppu_recomp_001.cpp e ALT = 4096 (13 novos: o ultimo, k = 12, pega 2176 linhas;
# sobra ate k = 32). Copia fiel de extras_artes_montar_v1.py; a pasta pronta (arte/extras/pronto) continua da v1 ate o passo final.
# nomes_XX e titulos_XX: a folha do jogo (1024x1024) com o resto das linhas embaixo, onde ficam as celulas dos personagens novos.
# barras_XX: a folha do jogo sem mudanca; barra_COD_XX: so' as linhas de blocos do nome sob a barra, que o port encaixa na hora da luta.
# Cabecalho de 16 bytes: largura, altura, soma da folha original, tamanho da folha original; na barra_COD: 1a linha de blocos, linhas, 0, tamanho.
# So' uso local: tem imagem do jogo, nunca vai para o repositorio.
# Personagem novo: acrescente a linha em NOVOS (mesma ordem de NOVOS em ppu_recomp_001.cpp) e os PNG em arte/<pasta>, com os nomes dos do Poseidon.
# v3 (75x56): os doze do Bravos e a Giste.
# v4 (75x63): arte pronta do Hypnos, a Shoko, e o retrato dos sete de DLC (DLC, abaixo) na metade de baixo da folha de titulos.
# v5 (75x65): os sete Cavaleiros Negros, Misty, Lagarto Negro e Cassius (artes_inimigos_v1.py). A folha de nomes encheu em 33: do 34o em diante retrato e nome ficam
# na folha de TITULOS, da linha 2816 para baixo; os de DLC desceram para 2304. Cabem 41 novos.
# v6 (02/01/2027): nome, titulo e barras sao TEXTO (Criador-App/motor/nomes_personagens_v1.txt, desenhado por nomes_texto_v1.py); dos PNG so' vem o retrato.
# uso: python extras_artes_montar_v6.py [--saida PASTA_NOVA]     (mudou uma arte? use uma pasta nova; o montador grava com 'xb' e recusa pisar)
import os, struct, sys
import numpy as np
from PIL import Image
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)
saida = sys.argv[sys.argv.index('--saida') + 1] if '--saida' in sys.argv else RAIZ + '/arte/extras/pronto'
def pega(f, fim='\nmain()'):
    g = {'__file__': AQUI + '/' + f, '__name__': 'peca'}; c = open(g['__file__'], encoding='utf8').read().rstrip(); assert c.endswith(fim); exec(c[:-len('main()')], g); return g
P = pega('poseidon_artes_montar_v1.py'); ALT = 4096
NOVOS = [('PSD', 'poseidon', 16), ('TNM', 'tenma', 0),
         ('HDS', 'personagens/HDS_hades', 12), ('ATG', 'personagens/ATG_atena', 13),                  # codigo, pasta em arte/, id do personagem que ele substitui na luta
         ('ALB', 'personagens/ALB_alberich', 16), ('BAD', 'personagens/BAD_bado', 2), ('FNR', 'personagens/FNR_fenrir', 11),      # [75x54] os nove do Alma, na ordem de NOVOS
         ('HGN', 'personagens/HGN_hagen', 13), ('HLD', 'personagens/HLD_hilda', 19), ('MIM', 'personagens/MIM_mime', 3),
         ('SFD', 'personagens/SFD_siegfried', 4), ('SID', 'personagens/SID_shido', 8), ('TOR', 'personagens/TOR_thor', 16),
         ('AIA', 'personagens/AIA_aiacos', 12), ('AIZ', 'personagens/AIZ_isaak', 2), ('BIA', 'personagens/BIA_bian', 12), ('HDR', 'personagens/HDR_ichi', 12),
         ('KSA', 'personagens/KSA_kasa', 12), ('KRS', 'personagens/KRS_krishna', 12), ('HPN', 'personagens/HPN_hypnos', 12), ('TNT', 'personagens/TNT_thanatos', 12),
         ('IIO', 'personagens/IIO_io', 12), ('ORF', 'personagens/ORF_orfeu', 12), ('MNS', 'personagens/MNS_minos', 3), ('SON', 'personagens/SON_shion', 8),
         ('GST', 'personagens 2/GST_giste', 6), ('SHO', 'personagens 2/SHOKO', 0)] + [(c, 'personagens 3/' + p, b) for c, p, b in (('BSE', 'BSE_pegaso_negro', 0), ('BSR', 'BSR_dragao_negro', 1), ('BHY', 'BHY_cisne_negro', 2), ('BSY', 'BSY_andromeda_negro', 3),
         ('BIK', 'BIK_fenix_negro', 4), ('BMR', 'BMR_aguia_negra', 5), ('BSN', 'BSN_cobra_negra', 6), ('MST', 'MST_misty', 8), ('BMS', 'BMS_lagarto_negro', 8), ('CSO', 'CSO_cassius', 9))]
CHEIA, TIT_Y, DLC_Y = 33, 2816, 2304                                      # os mesmos numeros de ppu_recomp_001.cpp
DLC = ['personagens/JAB_jabu', 'personagens 2/DOK_dohko', 'personagens/SRE_sorento', 'personagens 2/KNN_kanon', 'personagens 2/RDA_radamanthys', 'personagens 2/SIT_seiya_sagitario', 'personagens 2/ODN_seiya_odin']      # a ordem de DLC_ID em ppu_recomp_001.cpp: so' o retrato, porque nome e titulo ja' estao na folha do jogo
def lugar(k):                                                           # retrato, nome, titulo: a mesma conta de novo_celula em ppu_recomp_001.cpp
    if k == 0: return (512, 704), (512, 640), (512, 640)
    x, l = (k - 1) % 2 * 512, (k - 1) // 2; y = 1024 + l * 192 if k < CHEIA else TIT_Y + (l - 16) * 192; assert y + 192 <= ALT and 1024 + l * 64 + 64 <= DLC_Y, 'a folha encheu'
    return (x, y), (x, y + 128), (x, 1024 + l * 64)
sys.path.insert(0, RAIZ + '/Criador-App/motor')
import nomes_texto_v1 as TX
TEXTOS = {v[0]: v[1:] for v in TX.lista().values()}; _tx = {}
def abre(pasta, n, w, h):                                               # nome, titulo e barras saem do texto; o retrato, do PNG da pasta
    q = n.replace('_' + pasta, '')
    if not q.startswith('retrato'):
        if pasta not in _tx: no, ne, ti, te, e = TEXTOS[pasta]; _tx[pasta] = TX.conjunto(no, ne, ti, te, e)
        im = _tx[pasta][q]; assert im.size == (w, h); return im
    return abre_png(pasta, n, w, h)
def abre_png(pasta, n, w, h):                                               # em arte/personagens/XXX_nome os PNG nao levam o nome: retrato, nome_ES...
    P['ART'] = RAIZ + '/arte/' + pasta + '/'; return P['abre'](n.replace('_' + pasta, '') if '/' in pasta else n, w, h)
def poe(d, w, cels):                                                    # d: DXT5 da folha; muda so' os blocos das celulas
    n = bytearray(d)
    for x, y, im in cels:
        assert x % 4 == y % 4 == im.width % 4 == im.height % 4 == 0; a = np.asarray(im); bw, bh = im.width // 4, im.height // 4
        t = P['dxt5'](np.stack([a[j * 4:j * 4 + 4, i * 4:i * 4 + 4].reshape(16, 4) for j in range(bh) for i in range(bw)]))
        for j in range(bh): o = ((y // 4 + j) * (w // 4) + x // 4) * 16; n[o:o + bw * 16] = t[j * bw * 16:(j + 1) * bw * 16]
        f = P['dds'](w, len(n) // w, bytes(n)).crop((x, y, x + im.width, y + im.height)); p, q = np.asarray(f).astype(int), a.astype(int)
        e = np.abs(p[..., :3] * p[..., 3:] - q[..., :3] * q[..., 3:]).mean() / 255; assert e < 6 and np.abs(p[..., 3] - q[..., 3]).mean() < 3, (x, y, e)
    return bytes(n)
def grava(nome, *cab, dados): open('%s/%s.dxt5' % (saida, nome), 'xb').write(struct.pack('<4I', *cab) + dados); print('%-14s %s' % (nome, cab))
def main():
    os.makedirs(saida, exist_ok='--so' in sys.argv); A = pega('avisos_versus_montar_v4.py'); A['saida'] = RAIZ + '/arte/versus/pronto' if '--saida' not in sys.argv else saida
    for s, l, f in (('BR', 'BR', ''), ('ES', 'SP', '_ES')):
        if '--so' in sys.argv and s != sys.argv[sys.argv.index('--so') + 1]: continue      # --so BR e --so ES podem rodar juntos na mesma pasta
        for nome, k, quais in (('nomes', 15, lambda i, p, n: [(*lugar(i)[0], abre(p, 'retrato_' + n, 512, 128)), (*lugar(i)[1], abre(p, 'nome_' + n + f, 512, 64))] if i < CHEIA else []), ('titulos', 16, lambda i, p, n: [(*lugar(i)[2], abre(p, 'titulo_' + n + f, 512, 64))] + ([] if i < CHEIA else [(*lugar(i)[0], abre(p, 'retrato_' + n, 512, 128)), (*lugar(i)[1], abre(p, 'nome_' + n + f, 512, 64))]))):
            w, h, d = P['folha'](l, 'CHALLENGE', k); assert (w, h) == (1024, 1024)
            extra = [(j % 2 * 512, DLC_Y + j // 2 * 128, abre(p, 'retrato_' + p, 512, 128)) for j, p in enumerate(DLC)] if nome == 'titulos' else []
            n = poe(d + bytes(w * (ALT - h)), w, [c for i, (_, p, _) in enumerate(NOVOS) for c in quais(i, p, p)] + extra); assert P['soma'](n) != P['soma'](d)
            grava(nome + '_' + s, w, ALT, P['soma'](d), len(d), dados=n)
        w, h, d = P['folha'](l, 'gauge', 6); grava('barras_' + s, w, h, P['soma'](d), len(d), dados=d); im = P['dds'](w, h, d)
        for cod, p, base in NOVOS:                                      # 30 de altura: o bloco de baixo pega 2 linhas do vizinho, que ficam as do jogo
            y = base * 30; y0, y1 = y // 4, (y + 33) // 4; q = im.copy(); q.paste(abre(p, 'barra_%s_esquerda' % p + f, 256, 30), (0, y)); q.paste(abre(p, 'barra_%s_direita' % p + f, 256, 30), (256, y))
            n = poe(d, w, [(0, y0 * 4, q.crop((0, y0 * 4, w, y1 * 4)))]); grava('barra_%s_%s' % (cod, s), y0, y1 - y0, 0, (y1 - y0) * w * 4, dados=n[y0 * w * 4:y1 * w * 4])
            v = '%s/venceu_%s_%s.dxt5' % (A['saida'], cod, s)
            if not os.path.exists(v): A['grava']('venceu_%s_%s' % (cod, s), [A['corta'](abre(p, 'nome_' + p + f, 512, 64)), A['corta'](A['arte']('versus_venceu' + f))])
    print('pronto em', saida)
main()
