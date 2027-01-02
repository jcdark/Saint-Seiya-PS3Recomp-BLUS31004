# -*- coding: utf-8 -*-
"""Liga a tela (tela_v3/index.html) ao motor, só neste computador: python servidor_v3.py [porta] [--sem-janela]"""
import base64, glob, io, json, os, re, shutil, subprocess, sys, tempfile, threading, traceback, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import numpy as np
from PIL import Image
import biblioteca_v2 as L, jogo_v1 as J, juntas_v1 as JV, animacao_v1 as A, asas_v1 as AS, partes_v1 as PV
AQUI = os.path.dirname(os.path.abspath(__file__)); TELA = L.RAIZ + '/Criador-App/tela_v3/index.html'; ABERTOS, FONTES, TAREFAS, CLIPES = {}, {}, {}, {}; TRAVA = threading.Lock(); UMA = threading.Lock()
PORTA = next((int(a) for a in sys.argv[1:] if a.isdigit()), 8766)
FORMATOS = dict(modelo=('.fbx', '.glb', '.gltf', '.obj', '.zip'), animacao=('.fbx', '.glb', '.gltf', '.bvh', '.zip'))

def salvos(): return sorted((os.path.basename(f) for f in glob.glob(L.SALVOS + '/*.cosmo')), key=str.lower)
def inicio():
    return dict(modelos=list(L.modelos()), importados=list(L.importados()), salvos=salvos(), nomes={c: L.nome_de(c) for c in L.lutadores()}, indice=L.indice(), particulas=L.com_particula(), primeiros=L.primeiros(), minhas=L.origem('EXT').lista(), tipos=L.TIPOS,
                gigante=L.origem('ARD').perna / L.origem('SEY').perna, jogo=jogo())
# ---------- a pasta do jogo ----------
def jogo():
    """o que a tela mostra do jogo escolhido: a pasta, os personagens com as skins e se há gravação para desfazer"""
    G = L.JOGO
    if not G: return None
    if G.agora() != G.marca: L.usa_jogo(G.pasta); G = L.JOGO      # alguém gravou no jogo: relê
    import instala_v2 as I
    return dict(pasta=G.pasta, personagens=G.lista(L.NOMES), desfazer=I.pode_desfazer(G.pasta))
def jogo_escolhe(d):
    c = "import sys,tkinter as t,tkinter.filedialog as f\nr=t.Tk();r.withdraw();r.attributes('-topmost',1);sys.stdout.buffer.write(f.askdirectory(parent=r,title='Pasta do jogo: a que tem o Jogar.bat',mustexist=True).encode('utf8'))"
    p = d.get('pasta') or subprocess.run([sys.executable, '-c', c], capture_output=True, creationflags=0x08000000).stdout.decode('utf8')
    if not p: return dict(jogo=jogo(), escolhido=False)
    with TRAVA: L.usa_jogo(J.escolhe(p)); return dict(jogo=jogo(), escolhido=True)
def pedido(d):
    d = dict(d)
    if d.get('arquivo'):
        if d['arquivo'] not in salvos(): raise ValueError('arquivo não encontrado na pasta de personagens')
        d['arquivo'] = L.SALVOS + '/' + d['arquivo']
    return d
def no_jogo(t, d, grava):
    """confere o pedido e, se for para valer, grava"""
    import instala_v2 as I
    if not L.JOGO: raise ValueError('escolha primeiro a pasta do jogo')
    def diz(x): t['passo'] = x
    diz('Conferindo…')
    if d['tipo'] == 'desfaz' and not I.pode_desfazer(L.JOGO.pasta): raise ValueError('não há gravação para desfazer')
    if d['tipo'] == 'desfaz': r = I.desfaz(L.JOGO.pasta) if grava else ['Volta o jogo ao estado de antes de: ' + '; '.join(I.pode_desfazer(L.JOGO.pasta) or [])]
    else:
        P = I.planeja(L.JOGO, pedido(d)); r = P.diz
        if grava: I.grava(P, diz)
    with TRAVA: return dict(feito=r, gravado=grava, jogo=jogo())
def mostra(m, ficha=None, ret=None):
    i = str(len(ABERTOS) + 1); ABERTOS[i] = m
    o = L.origem(m.base); prim = {}
    for a in o.ordem:
        if x := re.match(r'ATK_(J?D?[LH])(\d+)', a): prim[x[1]] = min(prim.get(x[1], 99), int(x[2]))
    dono = next((p for p in L.JOGO.lista(L.NOMES) if p['cod'] == m.jogo['cod']), None) if m.jogo and L.JOGO else None
    return dict(id=i, base=m.base, esqueleto=m.emo_nome[:3], primeiros=prim, nome_base=L.NOMES.get(m.base) or (dono and dono['nome']) or m.base, do_jogo=m.jogo and dict(arq=m.jogo['arq'], cod=m.jogo['cod'], dono=dono and dono['nome'], skin=next((k['nome'] for k in dono['skins'] if k['arq'] == m.jogo['arq']), '') if dono else ''), ossos=m.nos, repouso=m.R0[:, 3, :3].tolist(), linhas=m.linhas_ossos(), chao=float(m.P[:, 1].min()), altura=float(np.ptp(m.P[:, 1])),
                triangulos=len(m.T), movimentos=[a for a in L.origem(m.base).ordem if a[:3] in L.CATEGORIA], pintura='pintura.png' in m.arq, ficha=ficha, retrato=base64.b64encode(ret).decode() if ret else None)
def abre(d):
    if d.get('arquivo'):
        if d['arquivo'] not in salvos(): raise ValueError('arquivo não encontrado na pasta de personagens')
        return mostra(*L.abre(L.SALVOS + '/' + d['arquivo']))
    if d.get('importado'):
        p = L.importados()[d['importado']]; c = L.convertido(p)
        return mostra(L.abre_pasta(c)) if c else fonte_da_pasta(d['importado'], p)
    if d.get('jogo'):
        if not L.JOGO: raise ValueError('escolha primeiro a pasta do jogo')
        p = next((p for p in L.JOGO.lista(L.NOMES) if p['cod'] == d['cod'] and any(k['arq'] == d['jogo'] for k in p['skins'])), None)
        if not p: raise ValueError('este modelo não está no jogo')
        return mostra(L.Modelo(L.JOGO.abre(d['jogo'], p['cod'], p['letra'])))
    return mostra(L.abre_modelo(d['modelo']))

# ---------- esqueleto: o modelo como veio, com as juntas ----------
def asa_de(nome, pasta, V, T, auto):
    """pontos de partida da asa, e se ela foi reconhecida na malha; None quando a base não é o Seiya"""
    if not pasta:
        import modelo_externo_v2 as X2
        if X2.MODELOS[nome]['cod'] != 'SEY': return dict(asa=None, achou=False)
    a = AS.palpite(V, T, auto); return dict(asa=a or AS.PADRAO, achou=bool(a))
def parte_malha(d):
    """triângulos que cada parte marcada pega, para a tela pintar -> {triangulos, erro}"""
    f = FONTES[d['fonte']]; V, T, J = f['V'], f['T'], d['juntas']
    e = []; m = np.zeros(len(V), bool)
    try: PV.confere(J); m = np.any([m, *(p['m'] for p in PV.plano(V, T, J, erros=e))], 0)
    except ValueError as x: e = [str(x)]
    return dict(triangulos=np.nonzero(m[T].sum(1) >= 2)[0].tolist(), erro=' '.join(e))
def poe_fonte(nome, pasta, V, T, uv, tex, J, auto):
    i = str(len(FONTES) + 1); FONTES[i] = dict(nome=nome, pasta=pasta, V=V, T=T, uv=uv, tex=tex, auto=auto); return dict(fonte=i, nome=nome, juntas=J, novo=bool(pasta), triangulos=len(T), partes=PV.palpite(auto, V, T), nomes_partes={k: v['nome'] for k, v in PV.PARTES.items()}, **asa_de(nome, pasta, V, T, auto))
def fonte_da_pasta(nome, p, J=None):
    z = np.load(p + '/bruto.npz'); V = z['V'].astype(float); auto = JV.palpite(V, json.load(open(p + '/juntas.json'))['ossos']); return poe_fonte(nome, p, V, z['T'], z['uv'], np.asarray(Image.open(p + '/textura.png').convert('RGB')), J or auto, auto)
def fonte(d):
    """modelo bruto do personagem aberto"""
    m = ABERTOS[d['id']]; f = json.loads(m.arq['fonte.json']) if 'fonte.json' in m.arq else None
    if m.jogo: raise ValueError('este modelo já é do jogo e já está preso ao esqueleto: aqui se mudam as cores e a imagem. Para outro corpo, carregue um modelo 3D e grave como skin')
    q = L.importados().get(f['nome']) if f and f['novo'] else None
    if q and open(q + '/bruto.npz', 'rb').read() == m.arq.get('fonte_bruto.npz'): return fonte_da_pasta(f['nome'], q, f['juntas'])      # o ajuste fica junto do modelo: em _ajustes a lista não o acharia
    if f and f['novo']:
        p = tempfile.mkdtemp(prefix='criador_')
        for a, n in (('fonte_bruto.npz', 'bruto.npz'), ('fonte_textura.png', 'textura.png'), ('fonte_metal.png', 'metal.png')):
            if a in m.arq: open(p + '/' + n, 'wb').write(m.arq[a])
        json.dump(dict(ossos={}), open(p + '/juntas.json', 'w')); return fonte_da_pasta(f['nome'], p, f['juntas'])
    import modelo_externo_v2 as X2
    letra = m.emo_nome[:-4]; nome = f['nome'] if f else next((n for n, C in X2.MODELOS.items() if letra == C['cod'] + '_00' + C['letra']), None)
    if not nome: raise ValueError('este modelo foi convertido à mão, por outro caminho. Para mexer no esqueleto, use "Carregar modelo 3D" com o FBX dele')
    C = X2.MODELOS[nome]; V, T, uv, tex, _ = X2.le(nome); auto = JV.de_regras(C, .158 / C['escala']); return poe_fonte(nome, None, V, T, uv, tex, f['juntas'] if f else auto, auto)
def malha_fonte(f):
    n = f['T'].size; c = f['T'].reshape(-1); x = np.zeros((n, 13), '<f4'); x[:, :3] = f['V'][c]; x[:, 3:5] = f['uv'].reshape(-1, 2); return x.tobytes()
def gira(d):
    """modelo que veio de lado ou deitado"""
    f = FONTES[d['fonte']]
    if not f['pasta']: raise ValueError('este modelo já está no rumo certo')
    M = {'lado': [[0, 0, 1], [0, 1, 0], [-1, 0, 0]], 'tombo': [[1, 0, 0], [0, 0, -1], [0, 1, 0]]}[d['jeito']]; V = f['V'] @ np.array(M, float); a, b = V.min(0), V.max(0); V = (V - [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2]) / (b[1] - a[1])
    np.savez_compressed(f['pasta'] + '/bruto_novo.npz', V=V, T=f['T'], uv=f['uv']); os.replace(f['pasta'] + '/bruto_novo.npz', f['pasta'] + '/bruto.npz'); json.dump(dict(ossos={}), open(f['pasta'] + '/juntas.json', 'w')); return fonte_da_pasta(f['nome'], f['pasta'])

# ---------- trabalhos demorados ----------
def tarefa(f, *a, passo=False):
    if not UMA.acquire(blocking=False): raise ValueError('espere terminar o trabalho anterior')
    i = str(len(TAREFAS) + 1); t = TAREFAS[i] = dict(pronto=False)
    def roda():
        try: t['resultado'] = f(*((t,) if passo else ()), *a)
        except Exception as e: traceback.print_exc(); t['erro'] = str(e) or repr(e)
        finally: t['pronto'] = True; UMA.release()
    threading.Thread(target=roda, daemon=True).start(); return dict(tarefa=i)
def programa(cmd, limite=600):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf8', errors='replace', timeout=limite, cwd=AQUI, env={**os.environ, 'PYTHONIOENCODING': 'utf8'}, creationflags=0x08000000); s = r.stdout + r.stderr
    if r.returncode: print(s[-4000:]); raise ValueError(next((x.strip()[6:] for x in s.splitlines() if x.startswith('ERRO: ')), None) or ('o Blender não conseguiu ler este arquivo. Ele pode estar incompleto ou não ser do formato que o nome diz' if 'blender' in str(cmd[0]).lower() else next((x.strip() for x in reversed(s.splitlines()) if 'Error' in x), 'o programa auxiliar falhou'))[:400])
    return s
def blender(*a):
    b = sorted(glob.glob(os.environ.get('ProgramFiles', 'C:/Program Files') + '/Blender Foundation/Blender */blender.exe'))
    if not b: raise ValueError('o Blender não está instalado; ele é quem lê os arquivos 3D')
    return programa([b[-1], '-b', '--factory-startup', '--python-exit-code', '1', '-P', *a])
def escolhe(d):
    """janela do Windows para escolher o arquivo"""
    e = FORMATOS[d['tipo']]; c = "import sys,tkinter as t,tkinter.filedialog as f\nr=t.Tk();r.withdraw();r.attributes('-topmost',1);sys.stdout.buffer.write(f.askopenfilename(parent=r,title=sys.argv[1],filetypes=[('Arquivos aceitos',sys.argv[2])]).encode('utf8'))"
    r = subprocess.run([sys.executable, '-c', c, 'Carregar ' + ('modelo 3D' if d['tipo'] == 'modelo' else 'animação'), ' '.join('*' + x for x in e)], capture_output=True, creationflags=0x08000000); return dict(caminho=r.stdout.decode('utf8'))
def arquivo(c, tipo):
    """confere e, se for zip (Meshy, Tripo), abre numa pasta temporária -> (arquivo 3D, nome)"""
    e = FORMATOS[tipo]; nome = os.path.splitext(os.path.basename(c))[0]
    if not os.path.isfile(c) or not c.lower().endswith(e): raise ValueError('escolha um arquivo ' + ', '.join(e))
    if c.lower().endswith('.zip'):
        p = tempfile.mkdtemp(prefix='criador_')
        with zipfile.ZipFile(c) as z:
            if sum(i.file_size for i in z.infolist()) > 2 << 30: raise ValueError('zip grande demais')
            z.extractall(p)
        f = [os.path.join(r, x) for r, _, n in os.walk(p) for x in n if x.lower().endswith(e[:-1])]
        if not f: raise ValueError('o zip não tem nenhum arquivo ' + ', '.join(e[:-1]))
        c = max(f, key=os.path.getsize)
        if tipo == 'modelo':                                # textura solta em outra pasta do zip fica ao lado do modelo
            for r, _, n in os.walk(p):
                for x in n:
                    if x.lower().endswith(('.png', '.jpg', '.jpeg')) and not os.path.exists(os.path.join(os.path.dirname(c), x)): shutil.copy(os.path.join(r, x), os.path.dirname(c))
    return c.replace('\\', '/'), nome
def importa_modelo(c):
    c, nome = arquivo(c, 'modelo'); p = L.pasta_nova(L.IMPORTADOS + '/' + (L.simples(nome) or 'modelo'))
    try: blender(AQUI + '/blender_modelo_v1.py', '--', c, p, '16000'); shutil.copy(c, p + '/original' + os.path.splitext(c)[1])
    except BaseException: shutil.rmtree(p, ignore_errors=True); raise
    with TRAVA: r = fonte_da_pasta(os.path.basename(p), p)
    return dict(r, **{k: v for k, v in json.load(open(p + '/juntas.json')).items() if k != 'ossos'}, esqueleto=bool(json.load(open(p + '/juntas.json'))['ossos']))
def converte(i, J, para='SEY'):
    f = FONTES[i]; JV.confere(J); proprio = f['pasta'] and f['pasta'].startswith(L.IMPORTADOS); base = f['pasta'] if proprio else L.IMPORTADOS + '/_ajustes/' + f['nome']; saida = L.pasta_nova(base + '/convertido'); os.rmdir(saida)
    with tempfile.TemporaryDirectory() as t:
        json.dump(dict(nome=f['nome'], pasta=f['pasta'], juntas=J, para=para if f['pasta'] else 'SEY', jogo=L.JOGO.pasta if L.JOGO else None), open(t + '/p.json', 'w', encoding='utf8')); programa([sys.executable, '-W', 'ignore', AQUI + '/converte_v1.py', t + '/p.json', saida])
    with TRAVA: return mostra(L.abre_pasta(saida))
def importa_anim(c):
    c, nome = arquivo(c, 'animacao'); p = tempfile.mkdtemp(prefix='criador_'); blender(AQUI + '/blender_anim_v1.py', '--', c, p); i = str(len(CLIPES) + 1); CLIPES[i] = p; r = json.load(open(p + '/lista.json'))
    for x in r: x['nome'] = nome if len(r) == 1 else x['nome']
    return dict(arquivo=i, clipes=r)
def trecho(d): z = np.load('%s/%d.npz' % (CLIPES[d['arquivo']], int(d['n']))); return A.converte(z, d['inicio'], d['fim'], d['velocidade'], bool(d['parado']))
def anim_prova(d): x = L.origem('EXT'); x.prova = trecho(d); return dict(quadros=x.prova[0])
def anim_guarda(d): x = L.origem('EXT'); k = x.guarda(d['nome'], d['tipo'], *trecho(d)); return dict(chave=k, minhas=x.lista())

def salva(d):
    f = d['ficha']; tem_cor = None
    with TRAVA:
        m = ABERTOS[d['id']]; tem = set(L.origem(m.base).ordem)
        for k, v in [*f['movimentos'].items(), *f.get('particulas', {}).items()]:
            l, a = v.split(':')
            if k not in tem or a not in L.origem(l).anims: raise ValueError('movimento desconhecido: %s = %s' % (k, v))
        r = base64.b64decode(d['retrato']) if d.get('retrato') else None; arq = {k: v for k, v in m.arq.items() if k not in ('textura_corrigida.png', 'pintura.png')}
    if d.get('pintura'): b = base64.b64decode(d['pintura']); Image.open(io.BytesIO(b)).verify(); arq['pintura.png'] = b
    if r: Image.open(io.BytesIO(r)).verify()
    if d.get('textura'):
        c = base64.b64decode(d['textura']); Image.open(io.BytesIO(c)).verify(); e = next(n for n in arq if n.endswith('.emb')); original = arq.get('original.emb_', arq[e])
        with tempfile.TemporaryDirectory() as t:
            for n, b in (('malha.npz', arq['malha.npz']), ('tabelas.emb', original), ('cor.png', c)): open(t + '/' + n, 'wb').write(b)
            if m.jogo: json.dump(m.jogo['lugar'], open(t + '/lugar.json', 'w'))
            programa([sys.executable, '-W', 'ignore', AQUI + ('/pinta_jogo_v1.py' if m.jogo else '/pinta_v1.py'), t]); arq.update({e: open(t + '/novo.emb', 'rb').read(), 'original.emb_': original, 'textura_corrigida.png': c})
    elif 'original.emb_' in arq: arq[next(n for n in arq if n.endswith('.emb'))] = arq.pop('original.emb_')      # correções desfeitas
    with TRAVA: m.arq = arq; return dict(arquivo=os.path.basename(L.salva(m, dict(f, base=m.base), r)), salvos=salvos())

SEM_TRAVA = {'/api/salva': salva, '/api/escolhe': escolhe, '/api/importa_modelo': lambda d: tarefa(importa_modelo, d['caminho']), '/api/importa_anim': lambda d: tarefa(importa_anim, d['caminho']), '/api/converte': lambda d: (JV.confere(d['juntas']), tarefa(converte, d['fonte'], d['juntas'], d.get('para') or 'SEY'))[1],
             '/api/jogo_escolhe': jogo_escolhe, '/api/no_jogo': lambda d: tarefa(no_jogo, d['pedido'], bool(d['grava']), passo=True)}
COM_TRAVA = {'/api/parte_malha': parte_malha, '/api/abre': abre, '/api/fonte': fonte, '/api/gira': gira, '/api/anim_prova': anim_prova, '/api/anim_guarda': anim_guarda}
def png(t): b = io.BytesIO(); Image.fromarray(t).save(b, 'PNG', compress_level=1); return b.getvalue(), 'image/png'

class Pedido(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(s, *a): pass
    def manda(s, b, tipo='application/json', cod=200):
        if not isinstance(b, bytes): b = json.dumps(b, ensure_ascii=False).encode()
        s.send_response(cod); s.send_header('Content-Type', tipo); s.send_header('Content-Length', str(len(b))); s.send_header('Cache-Control', 'no-store'); s.end_headers(); s.wfile.write(b)
    def faz(s, f):
        # só a própria tela pode pedir: outro site aberto no navegador não alcança este endereço
        if s.headers.get('Host') not in ('127.0.0.1:%d' % PORTA, 'localhost:%d' % PORTA): return s.manda(dict(erro='recusado'), cod=403)
        try: r = f()
        except (KeyError, ValueError, FileNotFoundError) as e: traceback.print_exc(); return s.manda(dict(erro=str(e)), cod=400)
        except Exception as e: traceback.print_exc(); return s.manda(dict(erro='falha interna: %r' % e), cod=500)
        s.manda(*r) if isinstance(r, tuple) else s.manda(r)
    def do_GET(s):
        p = urlparse(s.path); q = {k: v[0] for k, v in parse_qs(p.query).items()}
        def f():
            if p.path == '/': return open(TELA, 'rb').read(), 'text/html; charset=utf-8'
            if p.path == '/api/tarefa': return TAREFAS[q['n']]
            with TRAVA:
                if p.path == '/api/inicio': return inicio()
                if p.path == '/api/jogo': return dict(jogo=jogo())
                if p.path == '/api/malha': return ABERTOS[q['id']].malha(), 'application/octet-stream'
                if p.path == '/api/textura': return png(ABERTOS[q['id']].tex)
                if p.path == '/api/pintura': return ABERTOS[q['id']].arq['pintura.png'], 'image/png'
                if p.path == '/api/fonte_malha': return malha_fonte(FONTES[q['f']]), 'application/octet-stream'
                if p.path == '/api/fonte_textura': return png(FONTES[q['f']]['tex'])
                if p.path == '/api/fonte_auto': return FONTES[q['f']]['auto']
                if p.path == '/api/anim': return ABERTOS[q['id']].encaixa(q['l'], q['a'])[1].astype('<f4').tobytes(), 'application/octet-stream'
                if p.path == '/api/efeitos': return L.origem(q['l']).efeitos(q['a'])
            raise KeyError(p.path)
        s.faz(f)
    def do_POST(s):
        n = int(s.headers.get('Content-Length') or 0)
        if n > 80 << 20: s.close_connection = True; return s.manda(dict(erro='imagem grande demais'), cod=413)
        b = s.rfile.read(n)
        def f():
            if s.headers.get('Content-Type') != 'application/json': raise ValueError('pedido inválido')      # com este tipo o navegador barra pedidos de outros sites
            d = json.loads(b)
            if s.path in SEM_TRAVA: return SEM_TRAVA[s.path](d)
            with TRAVA: return COM_TRAVA[s.path](d)
        s.faz(f)

if __name__ == '__main__':
    url = 'http://127.0.0.1:%d/' % PORTA; ThreadingHTTPServer.allow_reuse_address = False      # no Windows, com True duas cópias dividiriam a mesma porta
    try: srv = ThreadingHTTPServer(('127.0.0.1', PORTA), Pedido)
    except OSError: srv = None; print('A porta', PORTA, 'já está em uso: o criador já deve estar aberto.')
    if '--sem-janela' not in sys.argv: subprocess.Popen('start "" msedge --app=%s --window-size=1440,900' % url, shell=True)
    if srv: print('Criador de personagens em', url, '- feche esta janela para encerrar', flush=True); srv.serve_forever()
