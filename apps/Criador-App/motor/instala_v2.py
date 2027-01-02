# -*- coding: utf-8 -*-
"""Grava no jogo do PC (75x68 ou mais novo) o que foi feito no Criador. Cada pedido vira um plano, que se confere antes de gravar.
  python instala_v2.py confere|grava JOGO PEDIDO.json         desfaz: python instala_v2.py desfaz JOGO
PEDIDO: {"tipo": "novo",   "arquivo": "X.cosmo"}                                              personagem inteiro, numa das 4 vagas
        {"tipo": "skin",   "arquivo": "X.cosmo", "dono": "SEY", "nome": "...", "nome_es": ""}    só a roupa: mais uma forma de quem já existe
        {"tipo": "troca",  "arquivo": "X.cosmo"}                                              o modelo aberto do jogo volta para o lugar dele, editado
        {"tipo": "textos", "dono": "HGN", "nome", "nome_es", "titulo", "titulo_es"}           nome e título de um importado
        {"tipo": "nome_skin", "skin": "SEY_00d", "nome", "nome_es"}    {"tipo": "tira_skin", "skin": "SEY_00d"}
Os dois pacotes são refeitos e relidos byte a byte antes de entrar no lugar dos antigos. O estado anterior fica em JOGO/antes_criador, e só ele: a gravação seguinte o substitui."""
import glob, io, json, os, re, shutil, struct, subprocess, sys, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ARGS = sys.argv[1:]; sys.argv = ['x']; sys.dont_write_bytecode = True; sys.path[:0] = [AQUI]
import biblioteca_v2 as L, jogo_v1 as J, montar as M, montar_ptbr as pt
from PIL import Image
PACOTES = ('todos', 'todos_ptbr'); VAGAS, FIXOS = 4, 37; IDB = 'SEY SRU HYG SYN IKI MRN SNA JAB MUU ARD JMN DTH IOR SHK DOK MIR IOS SRA KMU AFR SGA'.split(); ANTES = '/antes_criador'
LETRAS = 'zyonmlkjihgfedrqstuvwx'; cod3 = lambda t: re.match(r'(BT_)?([A-Z]{3})', t)

def nome_limpo(t, o='nome'):
    t = ' '.join((t or '').replace(';', ' ').split())
    if not t: raise ValueError('falta o ' + o)
    if len(t) > 31: raise ValueError('o %s passou de 31 letras' % o)
    if any(not (32 <= ord(c) < 256) for c in t): raise ValueError('o %s tem uma letra que o jogo não desenha' % o)
    return t
def fechado():
    if 'SaintSeiyaRecomp' in subprocess.run('tasklist', capture_output=True, text=True, errors='ignore').stdout: raise ValueError('feche o jogo antes de gravar')

class Plano:
    def __init__(s, G): s.G = G; s.novos, s.tira, s.arte, s.texto, s.diz = {}, set(), {}, {}, []      # texto: {caminho em visuais: conteúdo novo}
    def le_arte(s, n): return s.arte[n] if n in s.arte else open(s.G.pasta + '/visuais/arte' + n, 'rb').read()

def letra_livre(G, base):
    usadas = {(f['base'], f['letra']) for f in G.formas()} | {(b, l) for _, b, l in J.NOVOS} | {tuple(l.split(';')[1:3]) for l in J.linhas(G.pasta + '/visuais/personagens.txt')}; nomes = [*G.pacote.f, *G.disco.f]
    for l in LETRAS:
        if (base, l) not in usadas and not any(re.search(r'%s(_\d\d)?%s[._]' % (base, l), n) for n in nomes): return l
    raise ValueError('não há letra livre para mais um modelo sobre ' + L.NOMES.get(base, base))
def arquivos_modelo(G, m, b):
    """os três arquivos do modelo com o nome novo, e a transparência da armadura acertada"""
    import alfa_armadura_v2 as aa
    de = m.emo_nome[:-4]; n = {b + e: m.arq[de + e] for e in ('.emo', '.emm', '.emb')}
    if not m.jogo: n[b + '.emb'], k = aa.modelo(lambda x: n[x] if x in n else G.le(x), b)
    return n
def exe_tem(G, t): return t in open(G.pasta + '/SaintSeiyaRecomp.exe', 'rb').read()

def folhas(P, k, cod, base, T, retrato=None):
    """nome, título, barras e VENCEU da linha k da lista do Versus"""
    import folhas_v2 as F, nomes_texto_v1 as TX
    g = F.montador(); A = TX.conjunto(T[0], T[1], T[2] or ' ', T[3] or T[2] or ' ', 'ouro' if cod == 'TNM' else '')
    if not T[2].strip(): A['titulo'] = A['titulo_ES'] = Image.new('RGBA', (512, 64))
    poe, Q = g['poe'], g['P']; re_, no_, ti_ = g['lugar'](k); V = g['pega']('avisos_versus_montar_v4.py'); cheia = k >= g['CHEIA']
    for e, f in (('BR', ''), ('ES', '_ES')):
        nome = [(*no_, A['nome' + f])] + ([(*re_, retrato.convert('RGBA'))] if retrato else []); tit = [(*ti_, A['titulo' + f])]
        for n, cels in ((('titulos', nome + tit),) if cheia else (('nomes', nome), ('titulos', tit))): n = '/extras/pronto/%s_%s.dxt5' % (n, e); b = P.le_arte(n); w = struct.unpack('<I', b[:4])[0]; P.arte[n] = b[:16] + poe(b[16:], w, cels)
        b = P.le_arte('/extras/pronto/barras_%s.dxt5' % e); w, h = struct.unpack('<2I', b[:8]); d = b[16:]; yb = IDB.index(base) * 30; y0, y1 = yb // 4, (yb + 33) // 4; q = Q['dds'](w, h, d).convert('RGBA'); q.paste(A['barra_esquerda' + f], (0, yb)); q.paste(A['barra_direita' + f], (256, yb))
        r = poe(d, w, [(0, y0 * 4, q.crop((0, y0 * 4, w, y1 * 4)))]); P.arte['/extras/pronto/barra_%s_%s.dxt5' % (cod, e)] = struct.pack('<4I', y0, y1 - y0, 0, (y1 - y0) * w * 4) + r[y0 * w * 4:y1 * w * 4]
        with tempfile.TemporaryDirectory() as t: V['saida'] = t; V['grava']('v', [V['corta'](A['nome' + f]), V['corta'](V['arte']('versus_venceu' + f))]); P.arte['/versus/pronto/venceu_%s_%s.dxt5' % (cod, e)] = open(t + '/v.dxt5', 'rb').read()
def guarda_textos(P, cod, T):
    c = P.G.pasta + '/visuais/textos_personagens.txt'; l = [x for x in J.linhas(c) if x.split(';')[0] != cod]; P.texto['textos_personagens.txt'] = '# COD;;nome;nome em espanhol;título;título em espanhol;. Escrito pelo Criador de Personagens\n' + '\n'.join(l + [';'.join((cod, '', *T, ''))]) + '\n'
def formas(P, muda):
    """muda(linhas) -> linhas; o arquivo de cada pacote é o mesmo"""
    for p in PACOTES:
        t = open('%s/visuais/%s/formas.txt' % (P.G.pasta, p), encoding='utf-8-sig').read(); P.texto[p + '/formas.txt'] = '\n'.join(muda(t.replace('\r', '').rstrip('\n').split('\n'))) + '\n'
def abre(d):
    m, f, r = L.abre(d['arquivo']); mov = [k for k, v in f['movimentos'].items() if v != m.base + ':' + k]
    if d['tipo'] == 'novo':
        if mov: raise ValueError('ainda não dá para levar movimentos trocados ao jogo (%d neste personagem)' % len(mov))
        if any(f.get('particulas', {}).values()): raise ValueError('ainda não dá para levar partículas trocadas ao jogo')
    elif mov: raise ValueError('skin usa os golpes do dono dela. Este arquivo tem %d movimentos trocados: volte-os ou grave como personagem novo' % len(mov))
    if abs(f.get('escala', 1) - 1) > .001: raise ValueError('ainda não dá para levar tamanho diferente do médio ao jogo')
    return m, f, r

def novo(P, d):
    import instala_v1 as I, folhas_v2 as F
    G = P.G; m, f, ret = abre(d); nome = nome_limpo(f['nome']); ne = nome_limpo(f.get('nome_es') or nome); velhas = J.linhas(G.pasta + '/visuais/personagens.txt'); ja = next((i for i, x in enumerate(velhas) if x.split(';')[3] == nome), None); base = m.emo_nome[:3]
    if base not in IDB: raise ValueError('personagem novo precisa de um destes como base: ' + ', '.join(L.NOMES[b] for b in IDB))
    if ja is None and len(velhas) >= VAGAS: raise ValueError('as %d vagas de personagem novo estão ocupadas. Dá para trocar um deles (mesmo nome) ou entrar como skin' % VAGAS)
    if ja is not None and velhas[ja].split(';')[1] != base: raise ValueError('o personagem instalado com este nome usa outro lutador como base')
    i = len(velhas) if ja is None else ja; cod = velhas[ja].split(';')[0] if ja is not None else next(c for c in ('C%02d' % (n + 1) for n in range(99)) if c not in {x.split(';')[0] for x in velhas}); l = velhas[ja].split(';')[2] if ja is not None else letra_livre(G, base); c = 'resource/chara/%s/' % base; k = FIXOS + i
    velhos = {c + '%s_00%s' % (base, l) + e for e in ('.emo', '.emm', '.emb')} | {c + base + l + '.ema', c + '%s%s_00.2ry' % (base, l)}; P.tira |= velhos & set(G.pacote.f); P.novos.update(arquivos_modelo(G, m, c + '%s_00%s' % (base, l))); de = m.emo_nome[-5] if len(m.emo_nome) == 11 else ''
    for a, n in (('%s%s.ema' % (base, de), base + l + '.ema'), ('%s%s_00.2ry' % (base, de), '%s%s_00.2ry' % (base, l))):      # asas e partes que balançam, dos modelos de fora
        if not m.jogo and a in m.arq: P.novos[c + n] = m.arq[a]
    if m.jogo and m.base != base:                           # feito a partir de um importado: vão junto os golpes, os efeitos e a voz dele
        for n in G.pacote.f:
            p, b = n.rpartition('/')[::2]; x = re.fullmatch(r'((?:BT_)?%s)%s((?:_|\.).*)' % (base, m.base[3]), b)
            if x: P.novos['%s/%s%s%s' % (p, x[1], l, x[2])] = G.pacote.le(n)
    T = (nome, ne, ' '.join(f.get('titulo', '').replace(';', ' ').split()), ' '.join((f.get('titulo_es') or f.get('titulo', '')).replace(';', ' ').split())); t = L.pasta_nova(L.RAIZ.replace('\\', '/') + '/Criador-App/instalados/' + (L.simples(nome) or cod)); A = I.artes(f, ret, t, lambda n: P.novos[n] if n in P.novos else G.le(n), base, l); json.dump(list(T[2:]), open(t + '/titulo.json', 'w', encoding='utf8'), ensure_ascii=False)
    for n in ('nome', 'titulo', 'barra_esquerda', 'barra_direita'): os.remove('%s/%s.png' % (t, n))      # as de texto saem de nomes_texto_v1
    folhas(P, k, cod, base, T, A['retrato']); velhas[i:i + 1] = [';'.join((cod, base, l, nome, ne))]; guarda_textos(P, cod, T)
    P.texto['personagens.txt'] = '# COD;BASE;letra;nome;nome em espanhol. Escrito pelo Criador de Personagens\n' + '\n'.join(velhas) + '\n'; P.diz.append('%s "%s", com os golpes e a voz de %s (vaga %d de %d)' % ('Personagem novo' if ja is None else 'Troca do personagem', nome, L.NOMES.get(m.base) or L.NOMES[base], i + 1, VAGAS))
def skin(P, d):
    G = P.G; m, f, _ = abre(d); dono = next((p for p in G.lista(L.NOMES) if p['cod'] == d['dono']), None); base = m.emo_nome[:3]; nome = nome_limpo(d.get('nome') or f['nome'], 'nome da skin'); ne = nome_limpo(d.get('nome_es') or nome, 'nome da skin em espanhol')
    if not dono: raise ValueError('escolha de quem é a skin')
    if dono['base'] != base: raise ValueError('este modelo está no esqueleto de %s, e %s usa o de %s. Na aba Esqueleto, escolha "Para quem" e aplique de novo' % (L.NOMES[base], dono['nome'], L.NOMES[dono['base']]))
    if any(k['nome'].lower() == nome.lower() for k in dono['skins']): raise ValueError('%s já tem uma skin com este nome' % dono['nome'])
    if dono['novo'] and not exe_tem(G, b'com skins proprias'): raise ValueError('skin em personagem importado precisa do jogo na versão 75x68 ou mais nova')
    if sum(k['extra'] for p in G.lista(L.NOMES) for k in p['skins']) >= 300: raise ValueError('o jogo já está com o limite de skins')
    l = letra_livre(G, base); P.novos.update(arquivos_modelo(G, m, 'resource/chara/%s/%s_00%s' % (base, base, l))); linha = ';'.join((base, '00', l, nome, ne) + ((dono['cod'],) if dono['novo'] else ())); formas(P, lambda t: t + [linha])
    P.diz.append('Skin "%s" em %s. Aparece em "Mudar Forma", na seleção do Versus' % (nome, dono['nome']))
    if any(n.endswith(('.ema', '.2ry')) for n in m.arq): P.diz.append('Atenção: numa skin, as asas e as partes que balançam ficam paradas')
def troca(P, d):
    m, f, r = abre(d)
    if not m.jogo: raise ValueError('este arquivo não saiu de um modelo do jogo')
    a = m.jogo['arq']; n = arquivos_modelo(P.G, m, 'resource/chara/%s/%s' % (a[:3], a)); n = {k: v for k, v in n.items() if P.G.le(k) != v}
    if not n: raise ValueError('nada mudou neste modelo. As cores só vão ao jogo depois de salvas')
    P.novos.update(n); P.tira |= set(n) & set(P.G.pacote.f); P.diz.append('Aparência de %s trocada pela editada' % a)
    if d.get('capa'): capa(P, f, r, a)
def vaga(G, cod):
    """linha do importado na lista do Versus"""
    k = next((i for i, x in enumerate(J.NOVOS) if x[0] == cod), None)
    return k if k is not None else FIXOS + next(i for i, x in enumerate(J.linhas(G.pasta + '/visuais/personagens.txt')) if x.split(';')[0] == cod)
def capa(P, f, ret, a):
    import instala_v1 as I
    G = P.G; p = next(p for p in G.lista(L.NOMES) if any(k['arq'] == a for k in p['skins']))
    if not p['novo']: P.diz.append('A capa de %s vem das artes do próprio jogo e continua a mesma' % p['nome']); return
    T = (*G.textos().get(p['cod'], ()), '', '', '', '')[:4]; T = (T[0] or p['nome'], T[1] or T[0] or p['nome'], T[2], T[3])
    with tempfile.TemporaryDirectory() as t: A = I.artes({**f, 'nome': T[0], 'titulo': T[2]}, ret, t, lambda n: P.novos[n] if n in P.novos else G.le(n), p['base'], a[6:]); folhas(P, vaga(G, p['cod']), p['cod'], p['base'], T, A['retrato'])
    P.diz.append('Capa de %s trocada' % p['nome'])
def textos(P, d):
    G = P.G; p = next((p for p in G.lista(L.NOMES) if p['cod'] == d['dono']), None)
    if not p or not p['novo']: raise ValueError('nome e título dos personagens de sempre vêm dos textos do próprio jogo; aqui só mudam os dos importados')
    T = (nome_limpo(d['nome']), nome_limpo(d.get('nome_es') or d['nome'], 'nome em espanhol'), ' '.join(d.get('titulo', '').replace(';', ' ').split())[:60], ' '.join((d.get('titulo_es') or d.get('titulo', '')).replace(';', ' ').split())[:60])
    k = next((i for i, x in enumerate(J.NOVOS) if x[0] == p['cod']), None); velhas = J.linhas(G.pasta + '/visuais/personagens.txt')
    if k is None:
        i = next(i for i, x in enumerate(velhas) if x.split(';')[0] == p['cod']); k = FIXOS + i; velhas[i] = ';'.join((*velhas[i].split(';')[:3], *T[:2])); P.texto['personagens.txt'] = '# COD;BASE;letra;nome;nome em espanhol. Escrito pelo Criador de Personagens\n' + '\n'.join(velhas) + '\n'
    folhas(P, k, p['cod'], p['base'], T); guarda_textos(P, p['cod'], T); P.diz.append('Textos de %s: "%s", "%s"' % (p['nome'], T[0], T[2]))
def qual_skin(P, a):
    f = next((f for f in P.G.formas() if f['arq'] == a), None)
    if not f: raise ValueError('esta não é uma skin extra: as roupas que já vinham no jogo não são apagadas nem renomeadas')
    return f
def nome_skin(P, d):
    f = qual_skin(P, d['skin']); no = nome_limpo(d['nome'], 'nome da skin'); ne = nome_limpo(d.get('nome_es') or no, 'nome da skin em espanhol'); nova = ';'.join((f['base'], f['traje'], f['letra'], no, ne) + ((f['dono'],) if f['dono'] else ())); formas(P, lambda t: [nova if x.strip() == f['linha'] else x for x in t]); P.diz.append('Skin "%s" passa a se chamar "%s"' % (f['nome'], no))
def tira_skin(P, d):
    f = qual_skin(P, d['skin']); dono = next(p for p in P.G.lista(L.NOMES) if any(k['arq'] == f['arq'] for k in p['skins']))
    if len(dono['skins']) < 2: raise ValueError('é o único modelo de %s' % dono['nome'])
    P.tira |= {'resource/chara/%s/%s%s' % (f['base'], f['arq'], e) for e in ('.emo', '.emm', '.emb')} & set(P.G.pacote.f); formas(P, lambda t: [x for x in t if x.strip() != f['linha']]); P.diz.append('Skin "%s" de %s sai do jogo' % (f['nome'], dono['nome']))
TIPOS = dict(novo=novo, skin=skin, troca=troca, textos=textos, nome_skin=nome_skin, tira_skin=tira_skin)
def planeja(G, d): P = Plano(G); TIPOS[d['tipo']](P, d); return P

# ---------- gravar ----------
def refaz(atual, modelo, novos, tira, saida):
    """pacote novo = o atual, menos tira, mais novos; no formato de montar.pacote, sem abrir tudo em arquivos soltos"""
    a = M.Cpk(atual); nomes = set(a.f) - tira | set(novos); le = lambda n: novos[n] if n in novos else a.le(n); tam = lambda n: len(novos[n]) if n in novos else a.f[n]['ExtractSize']; al = pt.al; toc, itoc, H = modelo.toc, modelo.itoc, modelo.h
    Ls = [dict(r) for r in toc[3] if pt.caminho(r) in nomes]; livre = 1 + max(r['ID'] for r in toc[3])
    for i, n in enumerate(sorted(nomes - {pt.caminho(r) for r in Ls})): Ls.append(dict(toc[3][0], DirName=n.rpartition('/')[0], FileName=n.rpartition('/')[2], ID=livre + i))
    Ls.sort(key=lambda r: pt.caminho(r).upper())
    for r in Ls: r['FileSize'] = r['ExtractSize'] = tam(pt.caminho(r)); r['FileOffset'] = 0
    monta = lambda m, t, l: m + b'\xff\0\0\0' + struct.pack('<Q', len(t := pt.gravar(*t[:3], l))) + t; it = sorted(({'ID': r['ID'], 'TocIndex': i} for i, r in enumerate(Ls)), key=lambda x: x['ID']); TOC, IT = monta(b'TOC ', toc, Ls), monta(b'ITOC', itoc, it); ito = 2048 + al(len(TOC)); cont = pos = ito + al(len(IT))
    for r in Ls: r['FileOffset'] = pos - 2048; pos += al(r['FileSize'])
    if pos >= 1 << 32: raise ValueError('o pacote passaria de 4 GB, o limite do jogo. Tire uma skin que não usa')
    TOC = monta(b'TOC ', toc, Ls); soma = sum(r['FileSize'] for r in Ls); c = dict(H[3][0]); c.update(ContentOffset=cont, ContentSize=pos - cont, TocSize=len(TOC), ItocOffset=ito, ItocSize=len(IT), EnabledPackedSize=2 * soma, EnabledDataSize=2 * soma, Files=len(Ls)); cb = monta(b'CPK ', H, [c]); assert len(cb) <= 2042
    with open(saida, 'xb') as g:
        g.write(cb.ljust(2042, b'\0') + modelo.cab[2042:]); g.write(TOC.ljust(ito - 2048, b'\0')); g.write(IT.ljust(cont - ito, b'\0'))
        for r in Ls: g.seek(2048 + r['FileOffset']); g.write(le(pt.caminho(r)))
        g.truncate(pos)
    b = M.Cpk(saida); t, i_ = pt.indice(saida)[2:4]; assert set(b.f) == nomes and all(t[3][x['TocIndex']]['ID'] == x['ID'] for x in i_[3])
    for n in nomes: assert b.le(n) == le(n), n
    return len(nomes)
def grava(P, aviso=lambda t: print(t, flush=True)):
    G = P.G; V = G.pasta + '/visuais'; fechado(); muda = bool(P.novos or P.tira); falta = sum(os.path.getsize('%s/%s/patch_data.cpk' % (V, p)) for p in PACOTES) * 1.05 + 2e9 if muda else 2e8
    if shutil.disk_usage(G.pasta).free < falta: raise ValueError('falta espaço no disco do jogo: são precisos %.0f GB livres' % (falta / 1e9))
    antes = G.agora(); t = tempfile.mkdtemp(dir=V, prefix='tmp_criador_'); velho = G.pasta + ANTES; troca = []      # [(arquivo pronto, destino)]
    try:
        for p in PACOTES if muda else ():
            aviso('Refazendo o pacote %d de 2 e conferindo byte a byte…' % (PACOTES.index(p) + 1)); os.makedirs('%s/%s' % (t, p)); refaz('%s/%s/patch_data.cpk' % (V, p), G.disco, P.novos, P.tira & set(M.Cpk('%s/%s/patch_data.cpk' % (V, p)).f), '%s/%s/patch_data.cpk' % (t, p)); troca.append(('%s/%s/patch_data.cpk' % (t, p), '/%s/patch_data.cpk' % p))
        for n, b in [('/arte' + n, b) for n, b in P.arte.items()] + [('/' + n, s.encode('utf8')) for n, s in P.texto.items()]: os.makedirs(os.path.dirname(t + n), exist_ok=True); open(t + n, 'wb').write(b); troca.append((t + n, n))
        fechado(); aviso('Colocando no jogo…')
        if G.agora() != antes: raise ValueError('outro programa mexeu no jogo durante a gravação. Nada foi trocado; tente de novo')
        if os.path.exists(velho):
            if not os.path.exists(velho + '/troca.json'): raise ValueError('a pasta %s não é do Criador: mude-a de lugar' % velho)
            shutil.rmtree(velho)
        os.makedirs(velho); json.dump(dict(feito=P.diz, arquivos=[n for _, n in troca], novos=[n for _, n in troca if not os.path.exists(V + n)]), open(velho + '/troca.json', 'w', encoding='utf8'), ensure_ascii=False)
        for a, n in troca:
            if os.path.exists(V + n): os.makedirs(os.path.dirname(velho + '/visuais' + n), exist_ok=True); os.rename(V + n, velho + '/visuais' + n)
            os.makedirs(os.path.dirname(V + n), exist_ok=True); os.rename(a, V + n)
    finally: shutil.rmtree(t, ignore_errors=True)
    return P.diz
def pode_desfazer(pasta):
    try: return json.load(open(pasta + ANTES + '/troca.json', encoding='utf8'))['feito']
    except (OSError, ValueError, KeyError): return None
def desfaz(pasta):
    """volta ao estado de antes da última gravação"""
    fechado(); V, g = pasta + '/visuais', pasta + ANTES; d = json.load(open(g + '/troca.json', encoding='utf8'))
    for n in d['arquivos']:
        if n in d['novos']:
            if os.path.exists(V + n): os.remove(V + n)
        elif os.path.exists(g + '/visuais' + n): os.replace(g + '/visuais' + n, V + n)
    shutil.rmtree(g); return ['Desfeito: ' + x for x in d['feito']]
def main(modo, jogo, ped=None):
    if modo == 'desfaz': print(*desfaz(J.confere(jogo)), sep='\n'); return
    L.usa_jogo(J.confere(jogo)); P = planeja(L.JOGO, json.load(open(ped, encoding='utf8'))); print(*P.diz, sep='\n'); print('arquivos novos:', *sorted(P.novos)); print('saem:', *sorted(P.tira)); print('artes:', *sorted(P.arte)); print('textos:', *sorted(P.texto))
    if modo == 'grava': grava(P); print('GRAVADO')
if __name__ == '__main__': main(*ARGS)
