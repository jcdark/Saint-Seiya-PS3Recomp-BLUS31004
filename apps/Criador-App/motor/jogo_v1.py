# -*- coding: utf-8 -*-
"""A pasta do jogo instalado: quem está nela, as skins de cada um e o modelo pronto para a tela.
  python jogo_v1.py PASTA            lista os personagens
Só lê. Quem grava é instala_v2.py. A pasta escolhida fica em Criador-App/jogo.json."""
import io, json, os, re, struct, sys
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); APP = os.path.dirname(AQUI); CFG = APP + '/jogo.json'
DISCO, PACOTE = '/jogo/PS3_GAME/USRDIR/resource.cpk', '/visuais/todos/patch_data.cpk'
# os de sempre, na ordem da seleção, e os que o port acrescenta: código, base, letra do arquivo (a mesma tabela de ppu_recomp_001.cpp)
DE_SEMPRE = 'SEY SRU HYG SYN IKI MRN SNA JAB MUU ARD SGA KNN DTH IOR SHK DOK MIR IOS SRA KMU AFR SRE RDA SIT ODN JMN'.split()
NOVOS = [x.split(':') for x in ('PSD:IOS:p TNM:SEY: HDS:IOR:p ATG:SHK:p ALB:IOS:r BAD:HYG:p FNR:DTH:p HGN:SHK:e HLD:AFR:p MIM:SYN:p SFD:IKI:p SID:MUU:p TOR:IOS:t AIA:IOR:v AIZ:HYG:q BIA:IOR:w HDR:IOR:x KSA:IOR:y KRS:IOR:q HPN:IOR:r TNT:IOR:s IIO:IOR:t ORF:IOR:u MNS:SYN:q SON:MUU:q GST:SNA:f SHO:SEY:w '
                                 'BSE:SEY:x BSR:SRU:x BHY:HYG:x BSY:SYN:x BIK:IKI:x BMR:MRN:x BSN:SNA:x MST:MUU:x BMS:MUU:y CSO:ARD:x').split()]
VISUAL = {'': '', 'b': 'Bravos Soldados', 'a': 'Alma dos Soldados'}

def confere(p):
    """-> a pasta, com barras normais. Aceita também uma pasta de dentro dela"""
    p = os.path.abspath(p or '').replace('\\', '/')
    for _ in range(4):
        if os.path.exists(p + DISCO) and os.path.exists(p + PACOTE): return p
        if os.path.dirname(p) == p: break
        p = os.path.dirname(p)
    raise ValueError('esta pasta não é a do jogo instalado. Escolha a pasta onde ficam o "Jogar.bat" e as pastas "jogo" e "visuais"')
def atual():
    try: return confere(json.load(open(CFG, encoding='utf8'))['pasta'])
    except (OSError, ValueError, KeyError): return None
def escolhe(p):
    p = confere(p); open(CFG + '.novo', 'w', encoding='utf8').write(json.dumps(dict(pasta=p), ensure_ascii=False)); os.replace(CFG + '.novo', CFG); return p
def linhas(f): return [l.strip() for l in open(f, encoding='utf-8-sig').read().splitlines() if l.strip() and l.strip()[0] != '#'] if os.path.exists(f) else []

def malha(o, tabelas):
    """.emo -> dict(P, W, T, uv, tex) na pose de repouso, e onde cada textura ficou na imagem única [(índice, x, y, largura, altura)]"""
    from formatos import esqueleto, no, emb, grupos, tiras, h, u
    from modelo_externo_v2 import da_tira
    import retrato_modelo_v1 as R
    na = esqueleto(o); G = {}; Ps, Ws, Ts, Us, Is, Ls = [], [], [], [], [], []; n = 0
    def w(i):
        if i not in G: p, m = no(o, i); m = np.array(m).reshape(4, 4); G[i] = m if p < 0 else m @ w(p)
        return G[i]
    for g, k, v in grupos(o):
        if g.startswith(('modelOPT', 'Hide_')): continue
        for vg, (nd, ms) in v.items():
            if k > 1 and vg: continue                       # boca e olhos têm uma cópia por expressão: fica a primeira
            for m in ms:
                nv, st = h(o, m + 16), h(o, m + 18); a = np.frombuffer(o, 'u1', nv * st, m + u(o, m + 20)).reshape(nv, st); f = lambda p, q: a[:, p:p + 4 * q].copy().view('>f4').astype(float)
                P, uv = f(0, 3), f(24, 2); q = st - 16; ix = a[:, q:q + 4][:, ::-1].astype(int); we = f(q + 4, 3); we = np.c_[we, 1 - we.sum(1)]; nl = h(o, m + 4); tl = m + u(o, m + 12)
                nodo = np.array(no(o, nd)[1]).reshape(4, 4); nodo = nodo if no(o, no(o, nd)[0])[0] < 0 else np.eye(4); P = (np.c_[P, np.ones(nv)] @ nodo)[:, :3]
                for tp, mat, s, os_ in tiras(o, m):
                    T = da_tira(s); kk = h(o, tp + 16); lp = m + u(o, tl + 4 * (kk if kk < nl else 0)); ti = o[lp + 5] if h(o, lp) else -1
                    if not T or ti < 0 or mat.lower().startswith('edge'): continue        # o contorno não aparece na tela
                    luz = o[lp + 17] if h(o, lp) > 1 and o[lp + 18] == 0x22 else -1      # modelos do Bravos, do Alma e de fora: a segunda textura é a tabela de luz da peça
                    usa, T = np.unique(np.array(T), return_inverse=True); W = np.zeros((len(usa), len(na)), 'f4')
                    for c in range(4):
                        b = ix[usa, c]; z = np.array(os_)[np.where(b < len(os_), b, 0)]; np.add.at(W, (np.arange(len(usa)), z), we[usa, c])
                    W[np.abs(W) < 1e-4] = 0; Ps.append(P[usa]); Ws.append(W); T = T.reshape(-1, 3); Ts.append(T + n); Us.append(uv[usa][T]); Is += [ti] * len(T); Ls += [luz] * len(T); n += len(usa)
    P, W, T, U, I = np.concatenate(Ps), np.concatenate(Ws), np.concatenate(Ts), np.concatenate(Us), np.array(Is); U = U - np.floor(U.min(1) + 1e-4)[:, None]
    D = [d for _, d in emb(tabelas)]; im = {i: np.asarray(R.imagem(D[i]).convert('RGB')) for i in sorted(set(I)) if D[i][24] in (0x86, 0x88)}; lugar = []; x = y = larg = alt = 0
    for i in sorted(im, key=lambda i: -im[i].shape[0]):      # as grandes lado a lado; as pequenas empilhadas na coluna seguinte
        a, l = im[i].shape[:2]
        if y + a > alt: x = larg; y = 0
        lugar.append((i, x, y, l, a)); alt = max(alt, a); larg = max(larg, x + l); y += a
    tex = np.zeros((alt, larg, 3), 'u1'); novo = np.zeros_like(U)
    for i, x, y, l, a in lugar: tex[y:y + a, x:x + l] = im[i]; q = I == i; novo[q] = (U[q] * [l, a] + [x, y]) / [larg, alt]
    q = np.isin(I, list(im)); return dict(P=P, W=W, T=T[q], uv=novo[q], tex=tex, cl=np.array(Ls)[q]), [list(map(int, l)) for l in lugar]

class Jogo:
    def __init__(s, pasta):
        import montar as M
        s.pasta = confere(pasta); s.disco = M.Cpk(s.pasta + DISCO); s.pacote = M.Cpk(s.pasta + PACOTE); s.marca = s.agora()
    def agora(s): return [os.path.getmtime(s.pasta + PACOTE), *(os.path.getmtime(s.pasta + f) if os.path.exists(s.pasta + f) else 0 for f in ('/visuais/todos/formas.txt', '/visuais/personagens.txt'))]
    def fecha(s):
        for c in (s.disco, s.pacote):
            for v in list(vars(c).values()):
                if hasattr(v, 'close'): v.close()
    def tem(s, n): return n in s.pacote.f or n in s.disco.f
    def le(s, n): return (s.pacote if n in s.pacote.f else s.disco).le(n)
    def modelo(s, a): return all(s.tem('resource/chara/%s/%s.em%s' % (a[:3], a, e)) for e in 'omb')
    def formas(s):
        r = []
        for l in linhas(s.pasta + '/visuais/todos/formas.txt'): c = [x.strip() for x in l.split(';')] + [''] * 3; r.append(dict(base=c[0], traje=c[1], letra=c[2], nome=c[3], nome_es=c[4], dono=c[5], arq='%s_%s%s' % tuple(c[:3]), linha=l))
        return r
    def textos(s):
        """código -> nome, nome em espanhol, título, título em espanhol. Os trocados por aqui ficam em visuais/textos_personagens.txt"""
        import nomes_texto_v1 as TX
        r = {k: v[1:5] for k, v in TX.lista().items()}
        r.update({k: v[1:5] for k, v in (TX.lista(s.pasta + '/visuais/textos_personagens.txt') if os.path.exists(s.pasta + '/visuais/textos_personagens.txt') else {}).items()}); return r
    def lista(s, nomes):
        """-> [{cod, nome, base, letra, novo, textos, skins: [{arq, nome, extra}]}]"""
        F = s.formas(); X = s.textos(); r = []
        def extras(base, dono): return [dict(arq=f['arq'], nome=f['nome'], nome_es=f['nome_es'], extra=True) for f in F if f['base'] == base and f['dono'] == dono and s.modelo(f['arq'])]
        for c in DE_SEMPRE:
            k = []
            for t in range(10):
                for l, v in VISUAL.items():
                    a = '%s_%02d%s' % (c, t, l)
                    if s.modelo(a): k.append(dict(arq=a, nome=('Traje %d' % (t + 1)) + (' · ' + v if v else ''), extra=False))
            r.append(dict(cod=c, nome=nomes.get(c, c), base=c, letra='', novo=False, textos=None, skins=k + extras(c, '')))
        for i, (c, b, l) in enumerate(NOVOS):
            k = [dict(arq='%s_00%s' % (b, l), nome='Modelo principal', extra=False)] if l and s.modelo('%s_00%s' % (b, l)) else []; k += extras(b, c)
            if k: t = X.get(c, [c] * 2 + [''] * 2); r.append(dict(cod=c, nome=t[0], base=b, letra=l, novo=True, textos=t, skins=k))
        for l in linhas(s.pasta + '/visuais/personagens.txt'):
            c = (l.split(';') + [''] * 5)[:5]; t = X.get(c[0], [c[3], c[4] or c[3], '', ''])
            if s.modelo('%s_00%s' % (c[1], c[2])): r.append(dict(cod=c[0], nome=c[3], base=c[1], letra=c[2], novo=True, meu=True, textos=t, skins=[dict(arq='%s_00%s' % (c[1], c[2]), nome='Modelo principal', extra=False)] + extras(c[1], c[0])))
        return sorted(r, key=lambda p: p['nome'].lower())
    def abre(s, arq, cod, letra):
        """arquivos para biblioteca.Modelo"""
        if not re.fullmatch(r'[A-Z]{3}_\d\d[a-z]?', arq) or not s.modelo(arq): raise ValueError('este modelo não está no jogo')
        c = 'resource/chara/%s/' % arq[:3]; r = {arq + e: s.le(c + arq + e) for e in ('.emo', '.emm', '.emb')}; G, lugar = malha(r[arq + '.emo'], r[arq + '.emb']); b = io.BytesIO(); np.savez_compressed(b, **G); r['malha.npz'] = b.getvalue()
        o = arq[:3] + letra; r['jogo.json'] = json.dumps(dict(arq=arq, cod=cod, origem=o if letra and s.tem(c + o + '.ema') else arq[:3], lugar=lugar)).encode(); return r

if __name__ == '__main__':
    sys.path[:0] = [AQUI]; import biblioteca_v2 as L
    for p in Jogo(sys.argv[1]).lista(L.NOMES): print(p['cod'], p['base'], p['letra'], p['nome'], p['textos'] or '', len(p['skins']), 'skins:', '; '.join(k['arq'] + ' ' + k['nome'] for k in p['skins']))
