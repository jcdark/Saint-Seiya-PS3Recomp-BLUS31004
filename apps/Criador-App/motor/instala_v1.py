# -*- coding: utf-8 -*-
"""Instala um personagem do Criador no jogo do PC (75x66 ou mais novo).
  python instala_v1.py ensaio|grava ARQUIVO.cosmo PASTA_DO_JOGO
Uma linha nova em visuais/personagens.txt, o modelo nos dois pacotes, as artes na selecao, na luta e na vitoria. O que muda vai antes para PASTA_DO_JOGO/antes_personagens_N.
Por enquanto leva modelo, cores, nome, titulo e capa; golpes, particulas e voz sao os do personagem base. O que ainda nao leva e' recusado, nunca ignorado. Nome ja' instalado = troca aquele personagem, na mesma vaga."""
import io, json, os, re, shutil, struct, subprocess, sys, tempfile, unicodedata
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(os.path.dirname(AQUI)).replace('\\', '/'); FERR = RAIZ + '/ferramentas'; ARGS = sys.argv[1:]; sys.argv = ['x']; sys.dont_write_bytecode = True
sys.path[:0] = [AQUI, FERR + '/visual_bravos_v1']
import numpy as np, biblioteca_v2 as L, modelo_externo_v2 as X2
from PIL import Image
M = X2.M; VAGAS, FIXOS, CHEIA, TIT_Y = 4, 37, 33, 2816      # os numeros de ppu_recomp_001.cpp
MOLDURA = {'Bronze': 'ciano', 'Prata': 'prata', 'Ouro': 'dourada', 'Cavaleiros Negros': 'roxa', 'Espectros': 'roxa'}; FUNDO = {'ciano': (40, 90, 150), 'prata': (60, 90, 170), 'dourada': (140, 100, 30), 'roxa': (90, 40, 140), 'laranja': (150, 70, 30)}

def confere(m, f):
    """o que o instalador ainda nao sabe levar"""
    falta = []
    mov = [k for k, v in f['movimentos'].items() if v != m.base + ':' + k]
    if mov: falta.append('%d movimentos trocados (%s…)' % (len(mov), ', '.join(mov[:3])))
    if any(f.get('particulas', {}).values()): falta.append('partículas trocadas')
    if abs(f.get('escala', 1) - 1) > .001: falta.append('tamanho diferente do médio')
    if falta: raise SystemExit('Ainda não dá para instalar com: ' + '; '.join(falta))
    if not f['nome'].strip(): raise SystemExit('dê um nome ao personagem')
def linhas(jogo):
    c = jogo + '/visuais/personagens.txt'; return [l for l in open(c, encoding='utf8').read().splitlines() if l.strip() and l[0] != '#'] if os.path.exists(c) else []
def letra_livre(base, usadas, arqs):
    """uma letra que nenhum arquivo do personagem base usa"""
    for l in 'zyonmlkjihgfedrqstuvwx':
        if (base, l) not in usadas and not any(re.search(r'%s(_\d\d)?%s[._]' % (base, l), n) for n in arqs): return l
    raise SystemExit('não há letra livre para mais um personagem sobre ' + base)
def artes(f, ret, tmp, le, base, letra):
    """retrato, nome, titulo e barras, na letra das outras"""
    import importlib.util; p = os.getcwd(); s = importlib.util.spec_from_file_location('artes_inimigos_v1', FERR + '/artes_inimigos_v1.py'); a = importlib.util.module_from_spec(s); s.loader.exec_module(a); os.chdir(p)
    mold = MOLDURA.get(f['grupo'], 'laranja'); cor = FUNDO[mold]; G = a.G; m = a.limpa(Image.open(RAIZ + '/arte/personagens/_molduras/%s.png' % mold).convert('RGBA'))
    if ret: q = Image.open(io.BytesIO(ret)).convert('RGBA'); w = 512; q = q.resize((w, round(q.height * w / q.width)), Image.LANCZOS); t = max(0, (q.height - 128) // 3); im = Image.new('RGBA', (512, 128), cor + (255,)); im.alpha_composite(q.crop((0, t, 512, t + 128)))
    else:
        class C: pass
        c = C(); c.le = le; c.f = {}; im = a.fundo(cor, sum(map(ord, f['nome'])))
        for cx, gi, dy, alt, w, rosto in ((176, 25, .05, .34, 200, 1), (300, -22, -.05, .68, 300, 0)):
            x = a.desenho(c, base, base + '_00' + letra, 'BAS_STAND', 10, gi, (0., dy), alt * 128 / 104, w * G, 128 * G)
            if rosto: b = np.asarray(x).astype(float); b[..., :3] = b[..., :3] * .62 + np.array(cor) * .45; x = Image.fromarray(b.clip(0, 255).astype('u1'))
            z = Image.new('RGBA', im.size); z.paste(x, ((cx - w // 2) * G, 0)); im = Image.alpha_composite(im, z)
        im = im.resize((512, 128), Image.LANCZOS)
    im.putalpha(a.dentro(m)); im.alpha_composite(m); im.save(tmp + '/retrato.png'); tam = 46
    while (z := a.texto(f['nome'], 512, 64, tam, 'c', *a.AZUL).getbbox())[2] - z[0] > 362: tam -= 1
    a.texto(f['nome'], 512, 64, tam, 'c', *a.AZUL).save(tmp + '/nome.png'); ti = 34; tit = f.get('titulo', '').strip() or ' '
    while (z := a.texto(tit, 512, 64, ti, 'c', *a.PRETO).getbbox()) and z[2] - z[0] > 480: ti -= 1
    a.texto(tit, 512, 64, ti, 'c', *a.PRETO).save(tmp + '/titulo.png'); tb = 21
    while (z := a.texto(f['nome'], 512, 30, tb, 'c', *a.AZUL).getbbox())[2] - z[0] > 236: tb -= 1
    for l, n in (('e', 'barra_esquerda'), ('d', 'barra_direita')): a.texto(f['nome'], 256, 30, tb, l, *a.AZUL).save(tmp + '/%s.png' % n)
    return {n: Image.open(tmp + '/%s.png' % n).convert('RGBA') for n in ('retrato', 'nome', 'titulo', 'barra_esquerda', 'barra_direita')}
def folhas(A, k, cod, idb, arte):
    """arquivos de arte/extras/pronto e arte/versus/pronto com as celulas da linha k -> {caminho: bytes}"""
    s = open(FERR + '/extras_artes_montar_v5.py', encoding='utf8').read().rstrip(); g = {'__file__': FERR + '/extras_artes_montar_v5.py', '__name__': 'peca'}; exec(s[:-len('main()')], g); poe, P = g['poe'], g['P']; sai = {}
    x, l = (k - 1) % 2 * 512, (k - 1) // 2; y = TIT_Y + (l - 16) * 192; assert k >= CHEIA and y + 192 <= g['ALT'], 'a folha encheu'
    V = g['pega']('avisos_versus_montar_v4.py')
    for e, f in (('BR', ''), ('ES', '_ES')):
        n = '/extras/pronto/titulos_%s.dxt5' % e; b = open(arte + n, 'rb').read(); w = struct.unpack('<I', b[:4])[0]; sai[n] = b[:16] + poe(b[16:], w, [(x, y, A['retrato']), (x, y + 128, A['nome']), (x, 1024 + l * 64, A['titulo'])])
        b = open(arte + '/extras/pronto/barras_%s.dxt5' % e, 'rb').read(); w, h = struct.unpack('<2I', b[:8]); d = b[16:]; yb = idb * 30; y0, y1 = yb // 4, (yb + 33) // 4; q = P['dds'](w, h, d).convert('RGBA'); q.paste(A['barra_esquerda'], (0, yb)); q.paste(A['barra_direita'], (256, yb))
        r = poe(d, w, [(0, y0 * 4, q.crop((0, y0 * 4, w, y1 * 4)))]); sai['/extras/pronto/barra_%s_%s.dxt5' % (cod, e)] = struct.pack('<4I', y0, y1 - y0, 0, (y1 - y0) * w * 4) + r[y0 * w * 4:y1 * w * 4]
        with tempfile.TemporaryDirectory() as t: V['saida'] = t; V['grava']('v', [V['corta'](A['nome']), V['corta'](V['arte']('versus_venceu' + f))]); sai['/versus/pronto/venceu_%s_%s.dxt5' % (cod, e)] = open(t + '/v.dxt5', 'rb').read()
    return sai
def pacote(jogo, p, novos, guarda, grava, velhos):
    """refaz um pacote com os arquivos novos, relendo tudo byte a byte. Precisa de ~6 GB livres"""
    atual = '%s/visuais/%s/patch_data.cpk' % (jogo, p); a = M.Cpk(atual); sb = M.Cpk(jogo + '/jogo/PS3_GAME/USRDIR/resource.cpk'); sai = velhos & set(a.f); assert (len(sai) >= 3) == bool(velhos) and not (set(novos) - velhos) & set(a.f), 'os arquivos do personagem no pacote nao batem com a lista'
    if not grava: return
    with tempfile.TemporaryDirectory(dir=jogo + '/visuais', prefix='tmp_') as t:
        fontes = {}
        for i, n in enumerate(sorted(set(a.f) - sai | set(novos))):
            fontes[n] = '%s/%05d' % (t, i)
            with open(fontes[n], 'wb') as f: f.write(novos[n] if n in novos else a.le(n))
        novo = t + '/saida/patch_data.cpk'; sha = M.pacote(sb, fontes, novo); assert os.path.getsize(novo) < 2 ** 32, 'o pacote passou de 4 GB'; b = M.Cpk(novo); assert set(b.f) == set(fontes)
        for n in b.f: assert b.le(n) == (novos[n] if n in novos else a.le(n)), n
        for c in (a, b):
            for v in list(vars(c).values()):
                if hasattr(v, 'close'): v.close()
        fechado(); os.makedirs(guarda + '/visuais/' + p); os.rename(atual, guarda + '/visuais/%s/patch_data.cpk' % p); os.rename(novo, atual)
    print(p, len(fontes), 'arquivos, sha256', sha[:16], flush=True)
def fechado(): assert 'SaintSeiyaRecomp' not in subprocess.run('tasklist', capture_output=True, text=True, errors='ignore').stdout, 'feche o jogo antes'

def main(modo, arq, jogo):
    jogo = os.path.abspath(jogo).replace('\\', '/'); fechado(); m, f, ret = L.abre(arq); confere(m, f); velhas = linhas(jogo); nome = f['nome'].replace(';', ' ')[:31]; ja = next((i for i, x in enumerate(velhas) if x.split(';')[3] == nome), None); k = FIXOS + (len(velhas) if ja is None else ja)
    if ja is None and len(velhas) >= VAGAS: raise SystemExit('as %d vagas estão ocupadas' % VAGAS)
    ex = open(jogo + '/SaintSeiyaRecomp.exe', 'rb').read(); assert modo != 'grava' or b'%s/personagens.txt' in ex, 'este EXE não lê personagens novos (precisa da 75x66)'
    pt = M.Cpk(jogo + '/visuais/todos/patch_data.cpk'); base = m.base; ids = ['SEY', 'SRU', 'HYG', 'SYN', 'IKI', 'MRN', 'SNA', 'JAB', 'MUU', 'ARD']; idb = ids.index(base)
    if ja is not None and velhas[ja].split(';')[1] != base: raise SystemExit('o personagem instalado com este nome usa outro lutador como base')
    l = velhas[ja].split(';')[2] if ja is not None else letra_livre(base, {(x.split(';')[1], x.split(';')[2]) for x in velhas}, pt.f); cod = 'C%02d' % (k - FIXOS + 1); de = m.emo_nome[:-4]; b_ = 'resource/chara/%s/%s_00%s' % (base, base, l)
    novos = {b_ + e: m.arq[de + e] for e in ('.emo', '.emm', '.emb')}; import alfa_armadura_v2 as aa; le = lambda n: novos[n] if n in novos else (pt.le(n) if n in pt.f else SB.le(n)); SB = M.Cpk(jogo + '/jogo/PS3_GAME/USRDIR/resource.cpk')
    ema = 'resource/chara/%s/%s%s.ema' % (base, base, l)
    if '%s%s.ema' % (base, de[-1]) in m.arq: novos[ema] = m.arq['%s%s.ema' % (base, de[-1])]      # golpes da base com a asa em movimento
    fis = 'resource/chara/%s/%s%s_00.2ry' % (base, base, l)
    if '%s%s_00.2ry' % (base, de[-1]) in m.arq: novos[fis] = m.arq['%s%s_00.2ry' % (base, de[-1])]      # fisica da roupa, do cabelo e das outras partes que balancam
    novos[b_ + '.emb'], blocos = aa.modelo(le, b_); print('%s: %s, base %s, letra %s, linha %d; armadura: %d blocos acertados' % (f['nome'], cod, base, l, k + 1, blocos))
    guarda = jogo + '/antes_personagens_%d' % next(i for i in range(1, 999) if not os.path.exists(jogo + '/antes_personagens_%d' % i)); t = L.pasta_nova(RAIZ + '/Criador-App/instalados/' + (L.simples(f['nome']) or cod)); A = artes(f, ret, t, le, base, l); F = folhas(A, k, cod, idb, jogo + '/visuais/arte'); print('artes em', t, flush=True)
    linha = ';'.join((cod, base, l, nome, nome)); velhas[k - FIXOS:k - FIXOS + 1] = [linha]
    for p in ('todos', 'todos_ptbr'): pacote(jogo, p, novos, guarda, modo == 'grava', {ema, fis, *(b_ + e for e in ('.emo', '.emm', '.emb'))} if ja is not None else set())
    if modo != 'grava': print('ensaio: nada mudou no jogo'); return
    for n, d in F.items():
        c = jogo + '/visuais/arte' + n
        if os.path.exists(c): os.makedirs(os.path.dirname(guarda + '/visuais/arte' + n), exist_ok=True); shutil.copy2(c, guarda + '/visuais/arte' + n)
        open(c, 'wb').write(d)
    c = jogo + '/visuais/personagens.txt'
    if os.path.exists(c): shutil.copy2(c, guarda + '/visuais/')
    open(c, 'w', encoding='utf8', newline='\n').write('# COD;BASE;letra;nome;nome em espanhol. Escrito pelo Criador de Personagens\n' + '\n'.join(velhas) + '\n'); print('INSTALADO:' if ja is None else 'TROCADO:', linha)
if __name__ == '__main__': main(*ARGS)
