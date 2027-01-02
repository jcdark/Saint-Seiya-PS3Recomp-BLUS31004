# -*- coding: utf-8 -*-
"""Deixa a pasta do jogo pronta para abrir e faz, do disco da pessoa, as imagens da tela de escolha de cenario do Modo Versus.
  python prepara_versus_v1.py PASTA_COM_PS3_GAME PASTA_ARTE [FONTE.ttf]
Depois, abra o jogo com PS3_ARTE_DIR=PASTA_ARTE. So' entram os cenarios que ja' estao no Batalha do Santuario."""
import os, shutil, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(AQUI, 'importa', 'ferramentas')); sys.dont_write_bytecode = True
import cenario_artes_v1 as X
from PIL import Image, ImageDraw, ImageFont
NW, NH, TAM = 720, 48, 34                                    # iguais aos de port_cenario.h
def faixa(textos, fonte):
    r = b''
    for t in textos:
        k = TAM
        while (f := ImageFont.truetype(fonte, k)).getlength(t) > NW - 16: k -= 1
        im = Image.new('L', (NW, NH)); ImageDraw.Draw(im).text((NW / 2, NH / 2 + TAM * .36), t, 255, f, anchor='ms'); r += im.tobytes()
    return r
def instala(jogo, bat):
    """O que o jogo gravaria em "Instalando os dados de jogo": sem isso, numa pasta nova, ele fica preso na instalacao. Nao troca nada que ja' exista."""
    i = os.path.join(jogo, 'game', 'BLES00000'); os.makedirs(os.path.join(i, 'USRDIR'), exist_ok=True)
    L = [(os.path.join(bat, 'resource', 'save', 'SA', n), os.path.join(i, n)) for n in ('ICON0.PNG', 'ICON0_03.PNG', 'ICON0_17.PNG')] + [(os.path.join(bat, 'resource.cpk'), os.path.join(i, 'USRDIR', 'resource.cpk'))]
    for a, b in L:
        if os.path.exists(b): continue
        try: os.link(a, b)                                   # mesmo arquivo do disco: nao ocupa espaco de novo
        except OSError: shutil.copyfile(a, b + '.parte'); os.replace(b + '.parte', b)
    v = os.path.join(i, 'USRDIR', 'version.vsn')
    if not os.path.exists(v):
        with open(v, 'wb') as f: f.write(b'\x03\xe9' + bytes(510))
def main(jogo, arte, fonte='C:/Windows/Fonts/arialbd.ttf'):
    bat = os.path.join(jogo, 'PS3_GAME', 'USRDIR')
    if not os.path.isfile(os.path.join(bat, 'resource.cpk')): sys.exit('Nao achei PS3_GAME/USRDIR/resource.cpk em ' + jogo)
    instala(jogo, bat)
    L = [[c.strip() for c in l.split(';')] for l in open(os.path.join(AQUI, 'cenarios_batalha_v1.txt'), encoding='utf8') if l.strip() and l[0] != '#']
    p = os.path.join(arte, 'cenario', 'pronto_v2'); os.makedirs(p, exist_ok=True); lista = []
    for s, arena, musica, *nomes in L:
        assert len(nomes) == 5, s; _, prov = X.um(('img', s, {'bat': bat}, p)); lista.append('%s %s %s %d\n' % (s, arena, musica, prov))
        with open(os.path.join(p, 'nome_%s.a8' % s), 'wb') as f: f.write(faixa(nomes, fonte))
    with open(os.path.join(p, 'titulo.rgba'), 'wb') as f: f.write(X.titulos(X.M.Cpk(os.path.join(bat, 'resource.cpk'))))
    with open(os.path.join(p, 'lista.txt'), 'w', newline='\n') as f: f.write(''.join(lista))
    print(len(lista), 'cenarios em', p)
if __name__ == '__main__':
    if len(sys.argv) not in (3, 4): sys.exit(__doc__)
    main(*sys.argv[1:])
