# -*- coding: utf-8 -*-
"""Motor do Windows: dos discos ate' a pasta pronta. python motor_v3.py PEDIDO.json
PEDIDO: {"jogos": {"BLUS31004": caminho, "BLUS31559": ..., "BLUS31357": ...}, "saida": pasta, "trabalho": pasta, "rpcs3": exe, "ps3recomp": pasta, "itens": ["pers/alm/Mime", ...]}
itens: o que a pessoa marcou (chaves de itens_v3.json). Sem "itens", tudo o que os jogos indicados permitem.
Fala com a tela por linhas JSON: {"etapa", "n", "de", "texto"} | {"parte"} | {"erro"} | {"pronto"}. Rodar de novo continua da ultima etapa conferida."""
import hashlib, json, os, shutil, struct, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__)); DADOS = os.path.join(AQUI, 'dados'); IMP = os.path.join(AQUI, 'importa', 'ferramentas', 'visual_bravos_v1')
sys.path[:0] = [AQUI, IMP]; sys.dont_write_bytecode = True
import discos_v1 as D
BAT, ALM, BRA = 'BLUS31004', 'BLUS31559', 'BLUS31357'
U = 'PS3_GAME/USRDIR/'


def fala(**k):
    print(json.dumps(k, ensure_ascii=False), flush=True)


class Parou(Exception):
    pass


def sha(p, zera=()):
    """sha256; zera = posicoes de 4 bytes a ignorar"""
    if not zera:
        with open(p, 'rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()
    b = bytearray(open(p, 'rb').read())
    for o in zera:
        b[o:o + 4] = b'\0' * 4
    return hashlib.sha256(b).hexdigest()


def sha_exe(p):
    """o programa sem a data da compilacao"""
    with open(p, 'rb') as f:
        o, = struct.unpack_from('<I', f.read(64), 60)
    return sha(p, (o + 8,))


def le_dado(n):
    return json.load(open(os.path.join(DADOS, n), encoding='utf8'))


# --- receitas: rodam em processos separados
_c = {}


def _fonte(q, n, onde):
    if q.startswith('disco_'):
        from formatos import emz
        return emz(os.path.join(onde[q[6:]], n))
    if q == 'voz':
        return open(os.path.join(onde['voz'], n), 'rb').read()
    from montar import Cpk
    from receitas_v2 import crilayla
    if q not in _c:
        _c[q] = Cpk(os.path.join(onde['alma' if q == 'alma_loc' else q], 'localize.cpk' if q == 'alma_loc' else 'resource.cpk'))
    k = _c[q]; x = k.f[n]
    with open(k.c, 'rb') as f:
        f.seek(2048 + x['FileOffset']); return crilayla(f.read(x['FileSize']))


def refaz(a):
    nome, x, onde, saida, caixa = a
    from receitas_v2 import aplica
    S = []
    for q, n, h in x['fontes']:
        s = _fonte(q, n, onde)
        if hashlib.sha1(s).hexdigest() != h:
            raise RuntimeError('origem diferente do esperado: %s %s' % (q, n))
        S.append(s)
    with open(caixa, 'rb') as f:
        f.seek(x['pos']); r = f.read(x['tam'])
    d = aplica(r, b''.join(S))
    if hashlib.sha1(d).hexdigest() != x['sha1']:
        raise RuntimeError('resultado diferente do esperado: ' + nome)
    if nome.startswith('solto:'):
        from converter import grava_emz
        d = grava_emz(d)
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida + '.parcial', 'wb') as f:
        f.write(d)
    os.replace(saida + '.parcial', saida)
    return nome


class Motor:
    def __init__(s, P):
        s.P = P; s.sai = os.path.abspath(P['saida']); s.trab = os.path.abspath(P['trabalho']); s.rec = os.path.abspath(P['ps3recomp'])
        s.jogos = {k: v for k, v in P['jogos'].items() if v}
        os.makedirs(s.trab, exist_ok=True); s.reg = os.path.join(s.trab, 'etapas.json')
        s.feitas = json.load(open(s.reg)) if os.path.exists(s.reg) else {}

    t = lambda s, *p: os.path.join(s.trab, *p)
    o = lambda s, *p: os.path.join(s.sai, *p)

    def usr(s, cod):
        """pasta USRDIR com os .cpk em disco: a da pessoa, ou a tirada da ISO"""
        if cod == BAT:
            return s.o('jogo', *U.split('/')[:2])
        d = D.abre(s.jogos[cod])
        return os.path.join(d.raiz, *U.split('/')[:2]) if d.tipo == 'pasta' else s.t('discos', cod)

    def roda(s, cmd, log, env=None, padrao=None):
        """programa de fora, sem janela; o que ele escreve vai para o log"""
        with open(s.t(log), 'a', encoding='utf8', errors='replace') as f:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, **(env or {})}, creationflags=0x08000000, text=True, encoding='utf8', errors='replace')
            ult = 0
            for l in p.stdout:
                f.write(l); m = padrao and padrao(l)
                if m and time.time() - ult > .5:
                    fala(parte=m); ult = time.time()
            if p.wait():
                f.flush(); raise Parou('Um programa auxiliar falhou. Detalhes em %s.' % s.t(log))

    def refaz_pasta(s, *p):
        """pasta do trabalho vazia: o que sobrou de uma tentativa interrompida nao serve"""
        d = s.t(*p); assert os.path.commonpath([d, s.trab]) == s.trab and d != s.trab
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d); return d

    # ---- etapas
    def conferir(s):
        if BAT not in s.jogos:
            raise Parou('Falta indicar o Saint Seiya: Sanctuary Battle.')
        for k, c in s.jogos.items():
            r = D.reconhece(c, k)
            if r['estado'] != 'ok':
                raise Parou(r['texto'])
        a, b = s.sai.lower() + os.sep, s.trab.lower() + os.sep
        for c in s.jogos.values():
            c = os.path.abspath(c).lower() + os.sep
            if a.startswith(c) or b.startswith(c):
                raise Parou('Escolha uma pasta fora da pasta dos jogos.')
        falta = 0 if s.feitas.get('montar') else 30
        for p in {os.path.splitdrive(s.sai)[0], os.path.splitdrive(s.trab)[0]}:
            livre = shutil.disk_usage(p + os.sep).free >> 30
            if livre < falta:
                raise Parou('Falta espaço no disco %s Há %d GB livres e são precisos %d GB.' % (p, livre, falta))

    def discos(s):
        d = D.abre(s.jogos[BAT])
        L = [n for n in d.nomes() if n.lower().startswith('ps3_game/') or n.lower() == 'ps3_disc.sfb']
        tudo, feito = sum(d.tamanho(n) for n in L), 0
        for n in L:
            q = s.o('jogo', *n.split('/'))
            if not (os.path.exists(q) and os.path.getsize(q) == d.tamanho(n)):
                os.makedirs(os.path.dirname(q), exist_ok=True)
                try:
                    if d.tipo != 'pasta':
                        raise OSError
                    os.link(d.arquivos[n.lower()][2], q)       # mesmo disco: nao ocupa espaco de novo
                except OSError:
                    d.extrai(n, q, lambda f, t: fala(parte='%d%%' % (100 * (feito + f) / tudo)))
            feito += d.tamanho(n)
        for k, F in ((ALM, ('resource.cpk', 'localize.cpk')), (BRA, ('resource.cpk',))):
            if k in s.jogos and (d := D.abre(s.jogos[k])).tipo == 'iso':
                for f in F + tuple(n[len(U):] for n in d.nomes() if n.endswith('.emz')):
                    q = s.t('discos', k, *f.split('/'))
                    if not (os.path.exists(q) and os.path.getsize(q) == d.tamanho(U + f)):
                        d.extrai(U + f, q, lambda a, t: fala(parte='%s %d%%' % (os.path.basename(f), 100 * a / t)))

    def abrir(s):
        from abre_eboot_v1 import abre, SHA
        e = s.o('jogo', 'EBOOT.elf')
        if not (os.path.exists(e) and sha(e) == SHA):
            if os.path.exists(e):
                os.remove(e)
            abre(s.P['rpcs3'], s.o('jogo', *(U + 'EBOOT.BIN').split('/')), e)

    def converter(s):
        import re
        d = s.refaz_pasta('codigo'); e = s.o('jogo', 'EBOOT.elf'); x = s.refaz_pasta('spu')
        a = subprocess.Popen([sys.executable, os.path.join(AQUI, 'spu_do_zero_v3.py'), e, s.rec, x], stdin=subprocess.DEVNULL, stdout=open(s.t('spu.log'), 'w'), stderr=subprocess.STDOUT, creationflags=0x08000000)
        s.roda([sys.executable, '-u', os.path.join(s.rec, 'tools', 'ppu_lifter.py'), e, '-o', d, '--functions', os.path.join(DADOS, 'funcoes_v1.json'), '--hle-stubs', os.path.join(DADOS, 'importacoes_v1.json'),
                '--code-end', '0x1181D88', '-j', str(min(16, os.cpu_count() or 4))], 'converter.log', padrao=lambda l: (m := re.search(r'lifted \d+/\d+ functions \((\d+%)', l)) and m[1])
        if a.wait():
            raise Parou('A conversão dos programas de som e vídeo falhou. Detalhes em %s.' % s.t('spu.log'))
        shutil.copytree(os.path.join(x, 'spu'), os.path.join(d, 'spu'))

    def corrigir(s):
        s.roda([sys.executable, os.path.join(AQUI, 'correcoes_v2.py'), 'aplica', s.t('codigo'), os.path.join(s.rec, 'game', 'port_changes.json')], 'corrigir.log')

    def compilar(s):
        import re
        s.roda([os.path.join(AQUI, 'compila_windows_v2.bat'), s.rec, s.t('codigo'), s.t('compilado')], 'compilar.log', padrao=lambda l: (m := re.match(r'\[(\d+)/(\d+)\]', l)) and '%s de %s' % m.groups())
        if sha_exe(s.t('compilado', 'SaintSeiyaRecomp.exe')) != le_dado('resultado_v4.json')['exe']:
            fala(aviso='O programa compilado é diferente do de referência. Pode ser só a versão do compilador.')

    def onde(s):
        r = dict(bat=s.usr(BAT), voz=s.t('vozes'))
        if ALM in s.jogos: r['alma'] = s.usr(ALM)
        if BRA in s.jogos: r['bravos'] = s.usr(BRA)
        return r

    def escolha(s, I=None):
        """o que foi marcado e os jogos indicados permitem"""
        I = I or le_dado('itens_v3.json'); tudo = {x for x in I['arquivos'].values() if x}; pede = s.P.get('itens')
        if pede is not None and set(pede) - tudo:
            raise Parou('Item desconhecido: %s' % ', '.join(sorted(set(pede) - tudo)))
        E = {x for x in (tudo if pede is None else pede) if x.split('/')[1] == 'app' or {'alm': ALM, 'bra': BRA}[x.split('/')[1]] in s.jogos}
        return {x for x in E if all(p in E or p in s.jogos for p in I['precisa'].get(x, ()))}

    def vozes(s):
        if ALM not in s.jogos:
            return
        o = s.onde(); s.refaz_pasta('vozes'); n = [0]
        def conta(l):
            n[0] += 1; return '%d%%' % min(99, n[0])
        s.roda([sys.executable, '-u', os.path.join(IMP, 'dublagem_batalha.py'), s.t('vozes')], 'vozes.log', dict(SSR_JOGO=o['bat'], SSR_ALMA=o['alma'], PYTHONIOENCODING='utf8'), conta)

    def pacotes(s):
        o = s.onde(); C = os.path.join(DADOS, 'receitas_v7.bin'); T = le_dado('receitas_v7.bin.json'); I = le_dado('itens_v3.json'); E = s.escolha(I)
        tem = lambda q: {'bat': 1, 'disco_bat': 1, 'voz': ALM in s.jogos, 'alma': 'alma' in o, 'alma_loc': 'alma' in o, 'disco_alma': 'alma' in o, 'bravos': 'bravos' in o, 'disco_bravos': 'bravos' in o}[q]
        for x in T.values():
            if 'iguais' in x and not tem(x['fontes'][0][0]):
                x['fontes'] = [[*next((f for f in x['iguais'] if tem(f[0])), x['iguais'][0]), x['fontes'][0][2]]]
        pode = lambda x: all(tem(f[0]) for f in x['fontes']); L = {}
        for n, x in T.items():
            k = n.split('#')[0]
            if k not in L and pode(x) and I['arquivos'].get(n) in E | {''} and (ALM in s.jogos or not n.startswith('ptbr:')):
                L[k] = x
        # item sem um dos arquivos do modelo ou do cenario nao aparece no jogo: a receita tem de dar conta de todos
        for n, x in I['arquivos'].items():
            if x in E and n.split('#')[0] not in L and '/sound' not in n:
                raise RuntimeError('sem origem para %s (%s)' % (n, x))
        P = s.refaz_pasta('pecas'); arq = {n: os.path.join(P, '%05d' % i) for i, n in enumerate(L)}
        with ProcessPoolExecutor(min(12, os.cpu_count() or 4)) as e:
            for i, _ in enumerate(e.map(refaz, [(n, x, o, arq[n], C) for n, x in sorted(L.items(), key=lambda y: -y[1]['n'])])):
                if i % 40 == 0:
                    fala(parte='%d de %d' % (i, len(L)))
        import montar as M
        jogo = M.Cpk(os.path.join(o['bat'], 'resource.cpk')); quer = le_dado('resultado_v4.json')
        for p in ('todos', 'todos_ptbr')[:1 + (ALM in s.jogos)]:
            F = {n[6:]: a for n, a in arq.items() if n.startswith('todos:')}
            if p == 'todos_ptbr':
                F.update({n[5:]: a for n, a in arq.items() if n.startswith('ptbr:')})
            v = s.o('visuais', p); shutil.rmtree(v, ignore_errors=True); os.makedirs(v)
            fala(parte='montando %s: %d arquivos' % (p, len(F)))
            h = M.pacote(jogo, F, os.path.join(v, 'patch_data.cpk'))
            for n, a in arq.items():
                if n.startswith('solto:'):
                    q = os.path.join(v, *n[6:].split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(a, q)
            with open(os.path.join(v, 'formas.txt'), 'w', encoding='utf8', newline='\r\n') as f:
                f.write(''.join(l + '\n' for x, l in I['formas'] if x in E))
            if E == {x for x in I['arquivos'].values() if x} and h != quer[p]:
                raise Parou('O pacote %s ficou diferente do esperado.' % p)
        shutil.rmtree(P)

    def artes(s):
        """fora dos pacotes: retratos, nomes, botoes, avisos e a tela dos cenarios. Ficam em visuais/arte"""
        sys.path.insert(0, os.path.dirname(IMP)); import cenario_artes_v1 as X, montar as M
        o = s.onde(); I = le_dado('itens_v3.json'); E = s.escolha(I); C = os.path.join(DADOS, 'artes_v2.bin'); J = le_dado('artes_v2.bin.json'); v = s.o('visuais', 'arte')
        fotos = s.t('fotos'); cen = os.path.join(v, 'cenario', 'pronto_v2')
        if os.path.isdir(cen):                                       # refazer nao perde as fotos que o jogo ja' tirou
            os.makedirs(fotos, exist_ok=True)
            for f in os.listdir(cen):
                if f.startswith('foto_'): os.replace(os.path.join(cen, f), os.path.join(fotos, f))
        shutil.rmtree(v, ignore_errors=True); os.makedirs(cen)
        lista = [l.split() for l in open(os.path.join(DADOS, 'cenarios_v1.txt'), encoding='utf8')]; fora = {k for x, k in I['cenarios'].items() if x not in E}; lista = [l for l in lista if l[0] not in fora]
        with ProcessPoolExecutor(min(8, os.cpu_count() or 4)) as e:
            r = [e.submit(refaz, (n, x, o, os.path.join(v, *n[5:].split('/')), C)) for n, x in J.items() if 'nome_' not in n or n[-6:-3] not in fora]
            od = {k: o[k] for k in o if k != 'voz'}; img = [e.submit(X.um, ('img', l[0], od, cen)) for l in lista]; mus = {}
            if ALM in s.jogos:
                for l in lista:
                    if len(l) > 3: mus.setdefault(l[3], []).append(l[0])
                r += [e.submit(X.um, ('mus', f, S, od, cen)) for f, S in mus.items()]
            prov = dict(f.result() for f in img)
            for i, f in enumerate(r):
                f.result()
                if i % 20 == 0: fala(parte='%d de %d' % (i, len(r)))
        with open(os.path.join(cen, 'titulo.rgba'), 'wb') as f: f.write(X.titulos(M.Cpk(os.path.join(o['bat'], 'resource.cpk'))))
        if os.path.isdir(fotos):
            for f in os.listdir(fotos): os.replace(os.path.join(fotos, f), os.path.join(cen, f))
        with open(os.path.join(cen, 'lista.txt'), 'w', newline='\n') as f: f.write(''.join('%s %s %s %d\n' % (*l[:3], prov[l[0]]) for l in lista))

    def instala(s):
        """O que o jogo gravaria em 'Instalando os dados de jogo': sem isso, numa pasta nova, ele fica preso repetindo a instalacao"""
        i = s.o('jogo', 'game', 'BLES00000'); o = s.o('jogo', *(U + 'resource/save/SA').split('/')); os.makedirs(i + '/USRDIR', exist_ok=True); L = [(o + '/' + n, i + '/' + n) for n in ('ICON0.PNG', 'ICON0_03.PNG', 'ICON0_17.PNG')]
        for a, b in L + [(s.o('jogo', *(U + 'resource.cpk').split('/')), i + '/USRDIR/resource.cpk')]:
            if os.path.exists(b) and os.path.getsize(b) == os.path.getsize(a): continue
            if os.path.exists(b): os.remove(b)
            try: os.link(a, b)                                       # mesmo arquivo do disco: nao ocupa espaco de novo
            except OSError: shutil.copyfile(a, b)
        with open(i + '/USRDIR/version.vsn', 'wb') as f: f.write(b'\x03\xe9' + bytes(510))

    def montar(s):
        s.instala()
        shutil.copyfile(s.t('compilado', 'SaintSeiyaRecomp.exe'), s.o('SaintSeiyaRecomp.exe'))
        with open(s.o('Jogar.bat'), 'w', encoding='utf8', newline='\r\n') as f:
            f.write(open(os.path.join(DADOS, 'jogar_v2.txt'), encoding='utf8').read())

    def conclui(s):
        for n in ('SaintSeiyaRecomp.exe', 'Jogar.bat', 'jogo/EBOOT.elf', 'jogo/' + U + 'resource.cpk', 'jogo/game/BLES00000/USRDIR/resource.cpk', 'jogo/game/BLES00000/USRDIR/version.vsn', 'visuais/todos/patch_data.cpk', 'visuais/arte/cenario/pronto_v2/lista.txt'):
            if not os.path.isfile(s.o(*n.split('/'))):
                raise Parou('Falta %s na pasta pronta.' % n)

    ETAPAS = [('conferir', 'Conferir os jogos e o espaço em disco'), ('discos', 'Ler os discos'), ('abrir', 'Abrir o programa do jogo'), ('converter', 'Converter o código do jogo'),
              ('corrigir', 'Aplicar as correções do port'), ('compilar', 'Compilar para Windows'), ('vozes', 'Importar a dublagem em português'), ('pacotes', 'Importar personagens e cenários'), ('artes', 'Preparar retratos, nomes e telas'),
              ('montar', 'Montar a pasta do Windows'), ('conclui', 'Conferir o resultado')]
    SEMPRE = ('conferir', 'conclui')

    def tudo(s, so=None):
        chave = json.dumps([s.jogos, s.sai], sort_keys=True); marcas = sorted(s.escolha()) if BAT in s.jogos else []; t0 = time.time()
        if s.feitas.get('_pedido') != chave:                         # outros jogos ou outra pasta: o codigo convertido continua valendo
            for k in ('discos', 'abrir', 'vozes', 'pacotes', 'artes', 'montar'): s.feitas.pop(k, None)
            s.feitas['_pedido'] = chave
        if s.feitas.get('_itens') != marcas:                         # outra escolha: so' os pacotes e as artes mudam
            for k in ('pacotes', 'artes', 'montar'): s.feitas.pop(k, None)
            s.feitas['_itens'] = marcas
        refez = False
        for i, (k, texto) in enumerate(s.ETAPAS):
            if s.feitas.get(k) and k not in s.SEMPRE and not (refez and k == 'montar'):
                continue
            fala(etapa=k, n=i + 1, de=len(s.ETAPAS), texto=texto); a = time.time()
            if k == 'converter':                                     # codigo limpo: o que vem depois tem de ser refeito
                for q in ('corrigir', 'compilar'): s.feitas.pop(q, None)
            if k == 'corrigir' and s.feitas.pop('_corrigindo', None):  # parou no meio da correcao: nao da' para aplicar por cima
                s.converter()
            if k == 'corrigir':
                s.feitas['_corrigindo'] = 1; s.grava()
            getattr(s, k)()
            s.feitas.pop('_corrigindo', None); refez = refez or k not in s.SEMPRE
            s.feitas[k] = max(.1, round(time.time() - a, 1)); s.grava(); fala(feita=k, segundos=s.feitas[k])
        fala(pronto=s.sai, segundos=round(time.time() - t0))

    def grava(s):
        with open(s.reg + '.tmp', 'w') as f:
            json.dump(s.feitas, f)
        os.replace(s.reg + '.tmp', s.reg)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    P = json.load(open(sys.argv[1], encoding='utf8'))
    os.environ.update(SSR_JOGO='', SSR_ALMA='', SSR_BRAVOS='')
    try:
        Motor(P).tudo()
    except Parou as e:
        fala(erro=str(e)); sys.exit(1)
    except Exception as e:
        import traceback
        os.makedirs(P['trabalho'], exist_ok=True)
        with open(os.path.join(P['trabalho'], 'erro.log'), 'a', encoding='utf8') as f:
            traceback.print_exc(file=f)
        fala(erro='Algo inesperado aconteceu. Detalhes em erro.log.', detalhe=repr(e)[:300]); sys.exit(2)
