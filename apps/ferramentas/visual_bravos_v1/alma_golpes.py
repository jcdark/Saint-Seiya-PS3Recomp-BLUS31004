# -*- coding: utf-8 -*-
"""Os 9 personagens do Alma dos Soldados (guerreiros de Asgard) vestindo lutadores do Batalha.
  python alma_golpes.py XXX [pasta nova]     converte, confere e, com a pasta, grava jp/ e br/
PILOTO do P1: FNR (Fenrir) sobre DTH (Deathmask), letra 'p'. Os outros 8 ficam com o corpo pronto e
recebem os campos de mao em asgard_cfg/XXX.py no bloco P2 (roteiro em fichas/ASGARD_P1_v1.txt).

COMPOSICAO (regra do handoff: reusar bravos_golpes por import; variante so' onde o Alma difere):
- O CFG de cada personagem vem de asgard_cfg/XXX.py (o que e' de mao) e o que e' derivavel e'
  calculado aqui: num (automatico por nome, contra a tabela de combate de 51 ossos do EBOOT),
  vagas novas de .vst, bandeiras q6/q7 copiadas da linha da base que o especial substitui.
- Reuso direto de bravos_golpes (com o CFG injetado em bg.CFG): locais, esqueleto_novo, parado, fixa,
  refaz, anda, cena, animacoes, especial, normal, alcance, matrizes e o corpo() do bloco anterior.
- Variante Alma (este arquivo): le_num, Efeitos (.vst de 324, textura com cabecalho proprio, cadeia de
  projeteis), golpes_alma/golpes_novos (leitura do .fma por af.fma_le_alma), bancos (sons e voz no
  localize.cpk) e arquivos.
Diferencas Alma x Bravos provadas em fichas/ALMA_FORMATO_PROVA_v1.txt:
- .fma normal tem layout proprio (fma_le_alma converte para o layout do Bravos); _BOSS/_ZAKO ja' sao.
- .vst de 324 bytes (vst_le_alma devolve as linhas no layout de 224 do Batalha; q6/q7 saem 0).
- .vpm de 128 identica; .etr versao 2 (o rastro() do bravos_golpes serve); esqueleto casado por NOME.
- Os numeros de osso de .vpm/.vst/tipo-0 do Alma falam no esqueleto DELE; no Batalha eles indexam a
  tabela de combate de 51 nomes (Waist=0 .. chain_R_10=50, lida do EBOOT por alcance_teste_v2.ossos).
- Cabecalho de textura do Alma: bytes 1 e 2 = 02 00 contra 01 01 do Bravos (o eo.tex e' '#EMB' nos dois).
"""
import sys
_arg = list(sys.argv); sys.argv = ['x']           # guarda os argumentos do main; importa os modulos sem argv
import os, re, struct
from contextlib import contextmanager
import poseidon_golpes as pg
from poseidon_golpes import *
import poseidon_efeitos as pe
import bravos_golpes as bg
from bravos_golpes import *
import alma_formato_v1 as af
import vfx_parado_v1

AQUI = os.path.dirname(os.path.abspath(__file__))
ANIM = lambda c, e: 'resource/chara/%s/%s.%s' % (c, c, e)
DIRECAO_A = {**bg.DIRECAO, 2: 16}      # direcao 2 do Alma (persegue, com cone) nao existe no Batalha: frente com mira (0x10)
MOV_A = {19: 3, 22: 3}                 # movimento 19 do Alma (explosao do Ragnarok da HLD, presa ao osso com giro proprio) nao existe
                                       # no Batalha: area fixa no lugar (o guia: movimento 3 = area parada). P2 (HLD)
                                       # movimento 22 do Alma (cristais do NUN do ALB: nascem de outro, ficam no lugar, vel 0) -> 3 tambem. P2 (TOR/ALB)

# ---- CFG: o que e' de mao vem de asgard_cfg/; o num automatico e' juntado depois por le_num
def carrega_cfg():
    cfg, pasta = {}, os.path.join(AQUI, 'asgard_cfg')
    for arq in sorted(os.listdir(pasta)):
        if not arq.endswith('.py') or arq.startswith('_'): continue
        ns = {}
        with open(os.path.join(pasta, arq), encoding='utf-8') as f: exec(f.read(), ns)
        cfg[arq[:-3].upper()] = ns['CFG']
    return cfg
CFG = carrega_cfg()
assert set(CFG) == {'FNR', 'SID', 'BAD', 'MIM', 'HGN', 'SFD', 'TOR', 'ALB', 'HLD'}, sorted(CFG)
MAO = ('especiais', 'troca', 'acertam', 'anda', 'som', 'som_ev', 'voz_ev', 'VOZES', 'corrente')
COMPLETO = {D for D, C in CFG.items() if all(k in C for k in MAO)}
bg.CFG.update(CFG)                     # bravos_golpes passa a ver os mesmos dicionarios (animacoes/cena/especial/normal/alcance)

import converter      # o ESCALA do poseidon_golpes e' so' o numero dele
for D_ in CFG: CFG[D_]['escala'] = converter.ESCALA.get(D_, 1.0); assert CFG[D_]['escala'] == 1 or not CFG[D_]['ossos'], 'parado() nao escala a arma'
locais_bravos, esqueleto_bravos = bg.locais, bg.esqueleto_novo
def locais(o1, C):
    """os ossos da arma e, nos nove, tambem a matriz local do Alma em todo osso do corpo: a base vezes um numero so' deixava
    a perna da Hilda (que no Alma repousa girada) ate' 30% da altura fora do lugar"""
    L = locais_bravos(o1, C)
    if not any(C is x for x in CFG.values()): return L
    n = esqueleto(o1); arma = {b for _, b, _ in C['ossos']}; r = []
    for i, k in enumerate(n):
        p, m = no(o1, i); m = np.array(m).reshape(4, 4); m[3, :3] *= C['escala']
        if p >= 0 and k not in arma and 'hair' not in k.lower() and not k.startswith(('SCD', 'VFX')): r.append((k, n[p], m, 'corpo'))
    return L + r
def esqueleto_novo(b, s, nomes, L, f, inversas):
    """deixa de fora os ossos do Alma que este esqueleto nao tem ou que pendem de outro pai"""
    pai = lambda k: struct.unpack_from('>h', b, s + 0x40 + 0x50 * nomes.index(k))[0]
    L = [(k, nomes[0], *y) if p.startswith('Export_') else (k, p, *y) for k, p, *y in L]      # a raiz leva o codigo do personagem no nome
    return esqueleto_bravos(b, s, nomes, [x for x in L if len(x) == 3 or x[0] in nomes and pai(x[0]) >= 0 and nomes[pai(x[0])] == x[1]], f, inversas)
bg.locais, bg.esqueleto_novo = locais, esqueleto_novo

def corpo(D, o0, o1):
    """para montar.py: modelo da base com o esqueleto do personagem (bloco anterior, inalterado)"""
    C = CFG[D]; return esqueleto_novo(o0, u(o0, 16), esqueleto(o0), locais(o1, C), C['esq'], True)

def parado(bs, D, ni):
    """pose parada dos ossos de arma/mascara -> {(osso na base, tipo, eixo): (bandeiras, valor)}.
    O bravos_golpes.le a pose no BAS_STAND (a arma do Hades balanca nele); as mascaras do Fenrir nao
    tem curva no stand do Alma: procura a primeira animacao que mova cada osso e, se ninguem mover,
    deixa sem curva (o osso fica na pose de repouso do esqueleto, que e' o que o Alma faz).
    Equivalente ao bravos para HDS/ATG, que tem curva de tudo no stand."""
    C = CFG[D]; q = bs.le(ANIM(D, 'ema')); A = ema_anims(q)
    ordem = [x for n, _, x in A if n == D + '_BAS_STAND'] + [x for n, _, x in A if n != D + '_BAS_STAND']
    r = {}; faltam = {(ni.index(b), t, e) for a, b, _ in C['ossos'] for t in (0, 1) for e in range(3)}
    for x in ordem:
        if not faltam: break
        _, R = curvas(x, ema_nos(q))
        for a, b, _ in C['ossos']:
            for t in (0, 1):
                for e in range(3):
                    if (ni.index(b), t, e) in faltam and (a, t, e) in R:
                        r[ni.index(b), t, e] = (R[a, t, e][2], R[a, t, e][1][0][0]); faltam.discard((ni.index(b), t, e))
    return r
bg.parado = parado                     # bravos_golpes.animacoes/cena passam a achar a pose tambem no Alma

cena_bravos = bg.cena
def cena(orig, bs, D):
    """a cena() do bravos_golpes com o primeiro filho da raiz do .fce consertado: o fce do IKI (e do SHK)
    traz g(0,1)=0 (a raiz apontada como primeira filha DELA mesma) e o esqueleto_novo percorre a arvore por
    essa cadeia (f1/irmao) e trava. Os filhos reais da raiz estao todos na cadeia de irmaos que comeca no
    primeiro osso de pai 0 (o 1); a raiz so' aponta para ele. O jogo le os pais direto, o campo da raiz nao
    muda o que ele ve. P2 (SFD, o 1o com ossos=[] que cai no rearranjo)."""
    n = ema_nos(orig); s = u(orig, 12)
    if n and struct.unpack_from('>h', orig, s + 0x40 + 2)[0] == 0:
        f1 = next((i for i in range(1, len(n)) if struct.unpack_from('>h', orig, s + 0x40 + 0x50 * i)[0] == 0), -1)
        o = bytearray(orig); struct.pack_into('>h', o, s + 0x40 + 2, f1); orig = bytes(o)
    return cena_bravos(orig, bs, D)
bg.cena = cena                         # bravos_golpes.arquivos (via alma_golpes) passa a usar a variante

def encaixa(R, novo, orig):
    """o encaixa() do poseidon_golpes com o re-encode a pleno (o db.codifica da dublagem grava WAV MONO e
    o hca13 interno dele recusa vaga estereo). As ondas de efeito do ALMA trazem cabecalhos HCA estendidos
    (684 a 754 contra 96 do Batalha): a copia de cabecalho do hca13 os recusa e o re-encode precisa sair no
    mesmo numero de CANAIS da vaga. P2 (SFD/HLD). Backup do poseidon: poseidon_golpes_bak_antes_p2_hdr_v1.py"""
    from hinfo import info
    n, o = info(novo), info(orig)
    if n['ver'] == o['ver'] and n.get('dec') == o.get('dec') and (n['ch'], n['sr'], n['ath'], n['ciph']) == (o['ch'], o['sr'], o['ath'], o['ciph']): return novo
    if n['sr'] != o['sr'] or n['hdr'] != o['hdr']:
        import tempfile, wave, subprocess
        sp = subprocess
        # o atraso do codificador (128 amostras POR CANAL) e' na TAXA ORIGINAL; decodifica, corta, depois resample
        c = n['ch']
        x = np.frombuffer(sp.run(['ffmpeg', '-v', 'error', '-f', 'hca', '-i', '-', '-f', 's16le', '-'], input=novo, capture_output=True, check=True).stdout, '<i2').astype(float)
        # P2 (BAD/SID): no cabecalho longo (684) o R.amostras le o campo de amostras errado (ex. cue 11 do
        # SID: 54666 contra 57216 reais) e o corte truncava o fim do som; confia no PCM decodificado quando
        # divergir mais que o padding possivel do ultimo bloco
        n_am = R.amostras(novo)
        if (len(x) // c - 128) - n_am > 256: n_am = len(x) // c - 128
        x = x[128 * c:(128 + n_am) * c]
        # P2 (BAD/SID): o comando antigo nao tinha -i - (ffmpeg sai sem input) e usava a taxa da VAGA no input;
        # reamostra correto: raw s16le na taxa do ALMA (n['sr']) -> saida na taxa da vaga (o['sr'])
        if n['sr'] != o['sr']: x = np.frombuffer(sp.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', str(n['sr']), '-i', '-', '-ar', str(o['sr']), '-f', 's16le', '-'], input=x.astype('<i2').tobytes(), capture_output=True, check=True).stdout, '<i2').astype(float)
        with tempfile.TemporaryDirectory() as d:
            with wave.open(d + '/a.wav', 'wb') as f: f.setparams((o['ch'], 2, o['sr'], 0, 'NONE', '')); f.writeframes(((-x).round().clip(-32768, 32767).astype('<i2').tobytes()) if len(x) else bytes(8))
            open(d + '/l.txt', 'w', encoding='utf8').write('%s/a.wav|%s/a.hca' % (d, d))
            sp.run([os.path.join(RAIZ, 'dublagem', 'ferramentas_dublagem_v1', 'wav2hca.exe'), '@%s/l.txt' % d], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            return hca13(R, open(d + '/a.hca', 'rb').read(), orig)
    return hca13(R, novo, orig)
pg.encaixa = encaixa                   # poseidon_golpes.bancos passa a usar a variante (o banco e' dele)

# ---- num automatico: osso do Alma -> (indice na tabela de combate da base, 0)
_T51 = {}
def ossos51():
    """os 51 nomes da tabela de combate (a .vst/.vpm/tipo-0 do Batalha falam nela, nao no esqueleto da .ema)"""
    if not _T51:
        import alcance_teste_v2 as at; _T51['n'] = at.ossos()
    return _T51['n']
# S103: a .vst e a .vpm do Alma usam a MESMA tabela de 51 ossos do Batalha (conferido em 16 lutadores que existem nos dois jogos: linhas de mesmo nome, mesmo numero);
# antes eles eram lidos como posicao no esqueleto do Alma e o efeito da mao nascia na cabeca. Os numeros acima de 50 sao ossos que so' o Alma tem, reconhecidos pelo nome das linhas.
ALEM = {51: 'Weapon_Top RWeapon R', 52: 'Weapon_Center RWeapon Weapon_Top R', 53: 'Weapon_Bottom RWeapon Weapon_Top R', 89: 'R', 106: 'R', 107: 'Ring L', 117: 'LRing_claw Ring L', 120: 'L_Weapon_Top LWeapon L',
        **{99 + i: 'R' for i in range(5)}, **{109 + i: 'R%s_claw R' % d for i, d in enumerate(('Thumb', 'Middle', 'Index', 'Ring', 'Pinky'))}, **{114 + i: 'L%s_claw L' % d for i, d in enumerate(('Thumb', 'Middle', 'Index'))}, 118: 'LPinky_claw L'}
def le_num(al, D):
    """-> {numero do Alma: (numero na tabela de combate do Batalha, 0)}, so' para os que passam de 50"""
    nb = ossos51(); ar = {**{a: b for a, b, _ in CFG[D]['ossos']}, 'R': 'RHN', 'L': 'LHN'}
    return {k: (next(nb.index(ar[x]) for x in v.split() if ar.get(x) in nb), 0) for k, v in ALEM.items()}
def completa(bs, D):
    """junta o num automatico no CFG (o dicionario e' compartilhado com bravos_golpes.CFG)"""
    C = CFG[D]; C['num'] = le_num(bs, D); return C

# ---- efeitos: tabelas dos dois jogos e os numeros novos (variante do Efeitos do bravos_golpes)
class Efeitos:
    SOMA = pe.SOMA
    def __init__(s, sb, bs, D):
        s.C = C = completa(bs, D); s.D = D; B, V = C['base'], C['vfx']
        s.ossos = ema_nos(sb.le(ANIM(B, 'ema')))
        s.nome = 'resource/vfx/CHARA/Vfx%sEfct.emb' % B
        s.bruto = sb.le(s.nome); s.A = emb(s.bruto); s.I = dict(s.A)
        s.P = dict(af.emb_le(bs.le('resource/vfx/CHARA/Vfx%sEfct.emb' % V)))          # efeitos do Alma
        s.X = dict(af.emb_le(bs.le('resource/vfx/CHARA/Vfx%sEfctTex.emb' % V)))       # texturas do Alma
        s.pb = dict(emb(s.I[B + 'Param.emb'])); s.pv = dict(af.emb_le(s.P[V + 'Param.emb']))
        s.vst0 = pe.linhas(s.pb[B + '.vst'], 224); s.vpm0 = pe.linhas(s.pb[B + '.vpm'], 128)
        s.vst = [bytearray(r) for r in af.vst_le_alma(s.pv[V + '.vst'])]              # 324 -> 224 (q6/q7 = 0)
        for r in s.vst:                                                               # P2 (HGN/HLD): o ALMA tem vagas com o
            for j in range(6):                                                        # TIPO 5 (render sem par no Batalha: a vaga
                if h(r, 32 + 16 * j + 4) == 5: struct.pack_into('>H', r, 32 + 16 * j + 4, 1)   # invisivel do col do UVF e a vaga 0 da
                                                                                  # explosao do Ragnarok); entram como modelo.
                if h(r, 32 + 16 * j + 8) in MOV_A: struct.pack_into('>H', r, 32 + 16 * j + 8, MOV_A[h(r, 32 + 16 * j + 8)])
        s.T = {}; [s.T.setdefault(h(r, 76), []).append(r) for r in pe.linhas(s.pv[V + '.vpm'], 128) if h(r, 66) in (0, 1, 3)]
        s.tiro = {h(r, 20) for r in s.vst} - {0xffff}; s.N = pe.numeros(s.T); s.usados = set(); s.novos = {}
        s.do_base = {h(r, p) for r in s.vst0 for p in (20, 22)} - {0xffff}
        s.corrente = dict(C.get('corrente', {}))
        ocup = {h(r, p) for r in s.vst0 for p in (20, 22, 168)} | {h(r, p) for r in s.vpm0 for p in (76, 78, 80)}
        s.livre = iter([x for x in range(0x40, 0x64) if x not in ocup])
        # numeros que cada especial da BASE solta (para achar a linha da base que o tiro do Alma substitui)
        an = ema_anims(sb.le(ANIM(B, 'ema'))); s.ev = {}
        for w, E in fma_le(sb.le(ANIM(B, 'fma')), TAM):
            a = w[0] & 0xffff if w[0] >> 16 == 4 else 0xffff
            if a < len(an) and an[a][0][4:] in C['especiais']:
                s.ev.setdefault(an[a][0][4:], set()).update({h(x, 8) for x in E.get(2, []) if x[3] == 1})
        s.por_numero = {k: n for n, ks in s.ev.items() for k in ks}
        for k, chs in s.corrente.items():
            for kk in chs: s.por_numero[kk] = s.por_numero.get(k)
        # nome que a base entende para cada osso do Alma (arma mapeada ou ancestral com osso): rastros citam osso pelo nome
        q = bs.le(ANIM(D, 'ema')); nos = ema_nos(q); s0 = u(q, 12)
        pai = lambda i: struct.unpack_from('>h', q, s0 + 0x40 + 0x50 * i)[0]
        ar = {a: b for a, b, _ in C['ossos']}; vivos = set(s.ossos); rn = {}
        def nome(nm, i, d=0):
            if nm in rn: return rn[nm]
            if nm in ar: r = ar[nm]
            elif nm in vivos: r = nm
            elif i >= 0 and pai(i) >= 0 and d < 64: r = nome(nos[pai(i)], pai(i), d + 1)
            else: r = nm
            rn[nm] = r; return r
        s.rn = {nm: nome(nm, i) for i, nm in enumerate(nos)}
        s.rn.update({a: b for a, b, _ in C['ossos'] if a not in s.rn})   # p2 (TOR): ossos de rastro que so' existem no EMO do Alma (Weapon_Top/L_Weapon_Top) entram no mapa pelo par do cfg
    def do_projetil(s, sb): return s.do_base
    def visual(s, F):
        r = [x[:8] + struct.pack('>H', h(x, 8) + pe.SOMA) + x[10:] for x in F.get(2, []) if x[3] == 1 and h(x, 8) in s.N]
        s.usados |= {h(x, 8) - pe.SOMA for x in r}; return r
    def eventos(s, sb, bs, E, F, especial, quadro):
        r = [struct.pack('>H', quadro(Q(x))) + x[2:] for x in E.get(2, []) if h(x, 8) in s.do_base or h(x, 8) >= 0x3e8 or x[3] != 1]
        return sorted(r + ([] if especial else s.visual(F)), key=Q)
    def tiros(s, F, dano):
        """eventos que soltam os projeteis do Alma, com numero novo por (numero, dano). A cadeia (corrente)
        entra no MESMO numero do disparo: as linhas filhas passam a sair junto com as do tiro principal,
        no mesmo evento (e' o molde do Bravos: linhas que so' aparecem dividem o numero da que acerta)."""
        r = []
        for x in F.get(2, []):
            k = h(x, 8)
            if x[3] == 1 and k in s.tiro:
                if (k, dano) not in s.novos: s.novos[k, dano] = next(s.livre)
                n0 = s.novos[k, dano]
                for kk in (k,) + tuple(s.corrente.get(k, ())):
                    if (kk, dano) not in s.novos: s.novos[kk, dano] = n0
                r.append(x[:8] + struct.pack('>H', n0) + x[10:])
        return r
    def q67(s, k):
        """bandeiras q6/q7 por vaga, copiadas da linha da BASE que o especial substitui (o Alma sai 0)"""
        n = s.por_numero.get(k)
        if n is None: return None
        linhas = [r for r in s.vst0 if h(r, 20) in s.ev[n]]
        if not linhas: return None
        return [struct.unpack_from('>8H', linhas[0], 32 + 16 * i)[6:8] for i in range(6)]

# ---- golpes (.fma): variante do golpes() do poseidon_golpes com a leitura do Alma
def tempos_alma(E, F, dI, dP, disparo):
    """o tempos() do poseidon_golpes com um caso a mais do P2: a base que JA' acerta no quadro 0 (ex. as
    correntes do Shun, ATK_L01 com acerto 0-51 em 8 ossos) fazia a ancoragem inicial (0,0) colidir com o
    par (0, acerto do Alma) — x duplicado quebra o np.interp. Nesse caso o ponto inicial E o proprio par
    (o np.interp clampa os quadros do Alma anteriores ao acerto dele); o assert de ordem fica igual."""
    P = [(0, 0)]; a, b = marcos(E, dI), list(marcos(F, dP)); n = sum(1 for x in E.get(0, []) if x[2])
    if a[0] is not None and b[0] is not None:
        b[0] = max(b[0], 1)
        b[1] = min((Q(x) for x in F[0] if not x[2] and Q(x) > b[0]), default=None)
        if a[0] == 0: P = [(a[0], b[0])]
        P += [(max(a[1] or 0, a[0] + 1), max(b[1] or 0, b[0] + 5 * n))]
        if a[2] is not None and b[2] is not None and a[2] > P[-1][0]: P.append((a[2], max(b[2], P[-1][1] + 1)))
    elif disparo: P.append(disparo)
    if dI > P[-1][0]: P.append((dI, max(dP, P[-1][1] + 1)))
    x, y = zip(*P); assert list(x) == sorted(set(x)) and list(y) == sorted(set(y)), P
    return lambda q: int(round(float(np.interp(q, x, y)))) + max(0, q - x[-1])

def golpes_alma(orig, sb, bs):
    """A base continua o lutador do Batalha (fma_le, TAM); o novo vem do Alma e e' lido por fma_le_alma,
    que devolve as entradas no mesmo formato [(17 palavras, {tipo: [registros no layout do Bravos]})].
    O resto e' o golpes() do poseidon_golpes: tempos por marcos, velocidade do novo, efeitos e a
    conferencia de acertos/tiros que deixaram de sair."""
    I, Qe = sb.le(ANIM(pg.BASE, 'ema')), bs.le(ANIM(pg.DE, 'ema')); L = fma_le(orig, TAM); B = af.fma_le_alma(bs.le(ANIM(pg.DE, 'fma')))
    x = fma_escreve(orig, L); assert [(w[:16], E) for w, E in fma_le(x, TAM)] == [(w[:16], E) for w, E in L] and len(x) == len(orig), 'reescrita'
    an, aq = ema_anims(I), ema_anims(Qe); nq = [n for n, *_ in aq]; dur = lambda x: h(x, 0); out, rel = [], []
    anim = lambda w: w[0] & 0xffff if w[0] >> 16 == 4 else -1; tiros = pg.pe.do_projetil(sb)      # pg.pe = a sombra (Efeitos) posta por como()
    for i, (w, E) in enumerate(L):
        a = anim(w); n = an[a][0][4:] if 0 <= a < len(an) else ''; k = pg.DE + '_' + pg.TROCA.get(n, n)
        # P2 (MIM): fica_base no cfg — golpes da base INTATOS quando nenhuma animacao do novo cobre a
        # janela de acertos deles (o mesmo efeito do k fora do esqueleto, para nomes que existem nos dois)
        if k not in nq or n in CFG[pg.DE].get('fica_base', ()): out.append((w, E)); continue
        j = nq.index(k); ref = [q for q, (v, _) in enumerate(B) if anim(v) == j]
        if not ref: out.append((w, E)); rel.append('%d %s: sem golpe de referencia' % (i, n)); continue
        m = sum(anim(v) == a for v, _ in L[:i]) if n in pg.DISPARO else 0
        F = B[i][1] if i in ref else B[ref[m if m < len(ref) else 0]][1]; g = tempos_alma(E, F, dur(an[a][2]), dur(aq[j][2]), pg.DISPARO.get(n)); N = {}
        w = w[:2] + tuple(x if x == 0xffffffff else g(x >> 16) << 16 | x & 0xffff for x in w[2:5]) + w[5:]
        for t, R in E.items():
            if t in (2, 8): continue
            N[t] = [struct.pack('>H', g(Q(x))) + x[2:] for x in R]
            if t == 0:
                ab = {}
                for z, x in enumerate(N[t]):
                    if x[2]: ab[x[3]] = Q(x)
                    elif x[3] in ab and Q(x) < ab[x[3]] + 2: N[t][z] = struct.pack('>H', ab[x[3]] + 2) + x[2:]
            if t == 1 and 'ARROW' in n:
                N[t][-2] = struct.pack('>H', max(Q(N[t][-1]) - 14, Q(N[t][-3]) + 1 if len(N[t]) > 2 else 0, *[(w[2] >> 16) + 1] * (Q(N[t][-1]) > w[2] >> 16 != 0xffff))) + N[t][-2][2:]
            N[t].sort(key=Q)
        if 8 in F: N[8] = F[8]
        v2 = pg.pe.eventos(sb, bs, E, F, n in pg.DISPARO, g)
        if v2 or 2 in E: N[2] = v2
        out.append((w, N)); m = marcos(N, 0); rel.append('%d %s <- %s: acerto %s-%s, emenda %s' % (i, n, k, m[0], m[1], m[2]))
    r = fma_escreve(orig, out); assert [(w[:15], E) for w, E in fma_le(r, TAM)] == [(w[:15], E) for w, E in out]
    for (w, E), (v, N) in zip(L, out):
        assert w[:2] + w[5:15] == v[:2] + v[5:15] and [x == 0xffffffff for x in w[2:5]] == [x == 0xffffffff for x in v[2:5]]
        a = anim(w); n = an[a][0][4:] if 0 <= a < len(an) else ''; k = pg.DE + '_' + pg.TROCA.get(n, n)
        if a >= 0 and a < len(an) and n not in CFG[pg.DE].get('fica_base', ()): assert alcanca(w, E, dur(an[a][2]), tiros) == alcanca(v, N, dur(aq[nq.index(k)][2] if k in nq else an[a][2]), tiros), ('golpe que deixou de sair', n)
        assert {t: len(x) for t, x in E.items() if t not in (2, 8)} == {t: len(x) for t, x in N.items() if t not in (2, 8)} and all(sorted(y[2:] for y in E[t]) == sorted(y[2:] for y in N[t]) for t in E if t not in (2, 8))
        for p in {x[3] for x in N.get(0, [])}:
            z = [(Q(x), x[2]) for x in N[0] if x[3] == p]; assert all(b[0] > a[0] for a, b in zip(z, z[1:]) if a[1] and not b[1]), z
    return r, rel

def golpes_novos(orig, sb, bs, D, ef):
    """o golpes_novos do bravos_golpes com B lido do formato do Alma e o golpes da variante"""
    with como(D, ef): r, rel = golpes_alma(orig, sb, bs)
    C = CFG[D]; fd = sb.le(ANIM(C['base'], 'fdm')); L = fma_le(r, TAM); L0 = fma_le(orig, TAM); B = af.fma_le_alma(bs.le(ANIM(D, 'fma')))
    an, aq = ema_anims(sb.le(ANIM(C['base'], 'ema'))), ema_anims(bs.le(ANIM(D, 'ema'))); nq = [x[0] for x in aq]; out = []; cont = {}
    for i, (w, E) in enumerate(L):
        a = w[0] & 0xffff if w[0] >> 16 == 4 else 0xffff; n = an[a][0][4:] if a < len(an) else ''
        if n not in C['especiais']:
            k = D + '_' + C['troca'].get(n, n); ref = [q for q, (v, _) in enumerate(B) if k in nq and v[0] == 4 << 16 | nq.index(k)]
            out.append((w, normal(D, B[i if i in ref else ref[0]][1], E) if ref else E)); continue
        j = nq.index(D + '_' + C['especiais'][n][0]); ref = [q for q, (v, _) in enumerate(B) if v[0] == 4 << 16 | j]; m = cont[n] = cont.get(n, -1) + 1; F = B[ref[min(m, len(ref) - 1)]][1]
        dur = h(aq[j][2], 0); N = especial(D, ef, F, n, dur, E)
        for x in N.get(0, []): q = 16 + (len(fd) - 16) // u(fd, 8) * h(x, 10); assert (h(fd, q + 14), h(fd, q + 18)) != (1, 20), ('dano de armadilha em golpe de corpo: nao fere', n, h(x, 10))
        out.append((w, N)); ini = 0 if w[2] == 0xffffffff else w[2] >> 16
        sai = [Q(x) for x in N.get(0, []) if x[2]] + [Q(x) for x in N[2] if h(x, 8) in ef.novos.values()]; rel.append('%d %s <- %s: comeca em %d, acertos do corpo e tiros nos quadros %s' % (i, n, nq[j], ini, sorted(set(sai))))
        # p2: entrada de CONTINUACAO (a descida emendada do ARROW, IOS[260]: tiro morto em q159 fora da
        # janela [210,240)) nao solta nada no ORIGINAL; a conversao fiel tambem nao solta. So' exige tiro
        # quando o original soltava na propria janela (o caso real que o assert existia para pegar).
        w0, E0 = L0[i]; ini0 = 0 if w0[2] == 0xffffffff else w0[2] >> 16; dur0 = h(an[a][2], 0)
        sai0 = [Q(x) for x in E0.get(0, []) if x[2]] + [Q(x) for x in E0.get(2, []) if x[3] == 1 and h(x, 8) in ef.do_base]
        assert any(ini <= q < dur for q in sai) or not any(ini0 <= q < dur0 for q in sai0), ('especial que nao solta nada', i, n)
    x = fma_escreve(orig, out); assert [(w[:15], E) for w, E in fma_le(x, TAM)] == [(w[:15], E) for w, E in out]; return x, rel

@contextmanager
def como(D, sombra):
    """a mesma troca de nomes do bravos_golpes.como, com o CFG injetado (DISPARO/TROCA do personagem do Alma)"""
    C = CFG[D]; novo = dict(DE=D, BASE=C['base'], LETRA=C['letra'], ESCALA=1.0, pe=sombra, DISPARO={k: v[1:3] for k, v in C['especiais'].items()},
                            TROCA={**C['troca'], **{k: v[0] for k, v in C['especiais'].items()}}); velho = {k: getattr(pg, k) for k in novo}
    vars(pg).update(novo)
    try: yield
    finally: vars(pg).update(velho)

# ---- arquivo de efeitos: variante do arquivo_efeitos do bravos_golpes para o Alma
def fixa_tex(d):
    """cabecalho de textura do Alma (02 02 00 ...) na forma do Bravos (02 01 01 ...); eo.tex ('#EMB') nao muda"""
    if d[:3] == b'\x02\x02\x00': return bytes([d[0], 1, 1]) + d[3:]
    return d
def arquivo_efeitos(ef, sb):
    """-> VfxXXXpEfct.emb: tudo da base, mais o que os golpes novos soltam (linhas .vst do Alma em 224,
    texturas com o cabecalho corrigido, q6/q7 copiados da linha da base que o tiro substitui)"""
    C = ef.C; B, V = C['base'], C['vfx']; D = ef.D; I, P, X = ef.I, ef.P, ef.X; rel = []; ig = lambda d, k: next(x for x in d if x.lower() == k.lower())
    KE, KM, KO, KT, KP, KR, KS, KU = (ig(I, B + x) for x in ('Eme.ep.emb', 'Emm.ep.emb', 'Obj.eo.emb', '.ep.tex.emb', 'Param.emb', 'Etr.et.emb', 'EtrEmm.et.emb', '.et.tex.emb'))
    eme, emm, obj = (af.emb_le(P[ig(P, V + x)]) for x in ('Eme.ep.emb', 'Emm.ep.emb', 'Obj.eo.emb'))
    tex = af.emb_le(X[ig(X, V + '.ep.tex.emb')]); otex = {k.lower(): x for k, x in af.emb_le(X[ig(X, V + 'Obj.eo.tex.emb')])}
    R = [r for c in sorted(ef.usados) for r in ef.T.get(c, [])]; W = [(r, k, d, n) for (k, d), n in sorted(ef.novos.items()) for r in ef.vst if h(r, 20) == k]
    # P2 (HGN/SFD): rastro com textura animada nao e' convertido (limitacao do guia; o rastro() para nele):
    # entra fora com aviso, junto com a linha .vpm de rastro que o cita (so' as de tipo 3; as particulas do
    # mesmo numero continuam). Fallback futuro: converter o frame 1 do rastro animado.
    etr0 = af.emb_le(P[ig(P, V + 'Etr.et.emb')])
    def _animada(x2):
        E2 = [0x18 + 0xb0 * j for j in range(h(x2, 12))]
        return len(x2) - min(e2 + u(x2, e2 + u(x2, e2 + 0x70)) for e2 in E2) != 28 * h(x2, 14)
    fora = {i for i, (k2, x2) in enumerate(etr0) if _animada(x2)}
    pulados = sorted(i for i in fora if i in {h(r, 70) for r in R if h(r, 66) == 3})
    if pulados:
        R = [r for r in R if h(r, 66) != 3 or h(r, 70) not in fora]
        rel += ['rastro com textura animada fica fora: %s' % ', '.join(etr0[i][0] for i in pulados)]
    quebr = {i for i, (k2, x2) in enumerate(etr0) if i not in fora and any(bn not in ef.rn and bn not in ef.ossos for bn in
             [x2[0x18 + 0xb8 * j:][:32].split(b'\x00')[0].decode(errors='replace') for j in range(h(x2, 12))])}
    qsai = sorted(i for i in quebr if i in {h(r, 70) for r in R if h(r, 66) == 3})
    if qsai:
        R = [r for r in R if h(r, 66) != 3 or h(r, 70) not in quebr]
        rel += ['rastro com osso sem par fica fora: %s' % ', '.join(etr0[i][0] for i in qsai)]
    vagas = lambda r: [struct.unpack_from('>8H', r, 32 + 16 * i) for i in range(6 if h(r, 18) not in (99,) else 0)]
    serve = lambda q: q[0] == 1 and q[1] in (0, 1) and q[2] == 1 and (q[4] <= 16 or q[4] in MOV_A)   # p2 (TOR/ALB): movimentos que o MOV_A mapeia tambem servem (e' o que faz o 19/22 virar 3 no pack)
    S = [q for r, *_ in W for q in vagas(r) if serve(q)]
    qe = sorted({h(r, 70) for r in R if h(r, 66) == 0} | {q[3] for q in S if q[1] == 0}); qo = sorted({h(r, 70) for r in R if h(r, 66) == 1} | {q[3] for q in S if q[1] == 1})
    qt = sorted({eme[i][1][p] for i in qe for p in pe.texturas(eme[i][1])}); N = {k: emb(I[k]) for k in (KE, KM, KO, KT, KR, KS, KU)}; nr = len(N[KR]); assert nr == len(N[KS]); ne, no_, nt = len(N[KE]), len(N[KO]), len(N[KT]); assert nt + len(qt) < 256
    for i in qe:
        k, x = eme[i]; x = bytearray(x)
        for p in pe.texturas(eme[i][1]): x[p] = nt + qt.index(x[p])
        assert emm[i][0][:-1] == k[:-1] or (D, k) == ('AIZ', 'Ab_snow.ep.eme');      # o proprio Bravos da' a este o material de outro
        N[KE].append((k, bytes(x))); N[KM].append(emm[i])
    N[KT] += [('', fixa_tex(tex[i][1])) for i in qt]; mold = N[KO][0][1]; mod = [q.rpartition('.eo.')[2] for q, _ in emb(mold)]
    for i in qo:
        k, x = obj[i]; t = emb(otex[(k[:-4] + '.tex.emb').lower()]); L_ = emb(x) + t; tipos = [q.rpartition('.eo.')[2] for q, _ in L_]
        # P2 (HGN): objetos do Alma sem material proprio (ex. SP1_UF_snow: emm/emo/obj.ema) entram ao lado
        # dos com mat.ema; a estrutura esperada continua a do molde, menos esse grupo. Backup: alma_golpes_bak_antes_p2_matema_v1.py
        # P2 (BAD): objeto sem material E sem obj.ema (SP2_Dummy: emm/emo/tex — aparencia do projétil do
        # SVL, citado pela vaga 0 das linhas 88/89; nao pode ficar de fora) entra pelo mesmo caminho.
        assert tipos == mod or tipos == [x for x in mod if x != 'mat.ema'] or tipos == [x for x in mod if x not in ('mat.ema', 'obj.ema')], (k, tipos, mod); assert len(t) == 1, (k, len(t))
        for _, _, v in grupos(L_[1][1]):
            for _, ms in v.values(): assert all((h(L_[1][1], m), h(L_[1][1], m + 18)) in ((0x47, 36), (0x247, 52)) for m in ms), k
        N[KO].append((k, pe.grava_lista(mold, vfx_parado_v1.completa(L_))))      # sem mat.ema ou obj.ema a luta trava (S106)
    qr = sorted({h(r, 70) for r in R if h(r, 66) == 3})                    # rastros de arma
    if qr:
        etr, etm, ett = af.emb_le(P[ig(P, V + 'Etr.et.emb')]), af.emb_le(P[ig(P, V + 'EtrEmm.et.emb')]), af.emb_le(X[ig(X, V + '.et.tex.emb')])
        troca = dict(ef.rn); nu = len(N[KU]); usa = []
        def tex_(i): usa.append(i) if i not in usa else None; return nu + usa.index(i)
        for i in qr:
            k, x = etr[i]; assert etm[i][0][:-3] == k[:-3]; y = rastro(x, troca, tex_); N[KR].append((k, y)); N[KS].append(etm[i])
            for j in range(h(y, 12)):
                o2 = x[0x18 + 0xb8 * j:][:32].split(b'\0')[0].decode(); nm2 = y[0x18 + 0xb8 * j:][:32].split(b'\0')[0].decode()
                assert nm2 in ef.ossos, (k, nm2)
                if o2 != nm2: rel.append('rastro %s: osso %s -> %s' % (k, o2, nm2))
        N[KU] += [('', fixa_tex(ett[i][1])) for i in usa]
    num = C['num']; osso = lambda o: num.get(o, (o, 0)); novas, tiros = [], []
    for r in R:
        r = bytearray(r); k = h(r, 66); struct.pack_into('>H', r, 70, {0: ne, 1: no_, 3: nr}[k] + {0: qe, 1: qo, 3: qr}[k].index(h(r, 70)))
        for p in (76, 78, 80):
            if h(r, p) != 0xffff: struct.pack_into('>H', r, p, h(r, p) + pe.SOMA)
        n, dz = osso(u(r, 96)); struct.pack_into('>f', r, 24, F4(r, 24) + dz)
        for p in (96, 100): o = osso(u(r, p))[0]; assert o < 51, u(r, p); struct.pack_into('>I', r, p, o)
        novas.append(bytes(r)); rel.append('%s em %#x' % (nome16(r), h(r, 76)))
    feitos = {}
    aparece = {}
    for r0, k, d, n in W: aparece.setdefault((k, d), False); aparece[(k, d)] |= any(serve(q) for q in vagas(r0))
    for r0, k, d, n in W:
        nm = nome16(r0); r = bytearray(r0); limite = 4; bate = nm in C['acertam'] and feitos.get(n, 0) < limite; feitos[n] = feitos.get(n, 0) + bate
        b67 = ef.q67(k)
        a, b = osso(u(r, 24))[0], osso(u(r, 28))[0]
        if h(r, 18) > 35: struct.pack_into('>H', r, 18, 1)
        struct.pack_into('>2H', r, 20, n, 0xffff); struct.pack_into('>2I', r, 24, a, b); assert a < 51 and b < 51
        if h(r, 168) != 0xffff: struct.pack_into('>H', r, 168, 0xffff)
        for i, q in enumerate(vagas(r0)):
            if serve(q):
                q6, q7 = b67[i] if b67 and i < len(b67) else (q[6], q[7])
                z = struct.pack('>8H', q[0], q[1], q[2], no_ + qo.index(q[3]) if q[1] else ne + qe.index(q[3]), MOV_A.get(q[4], q[4]), DIRECAO_A.get(q[5], q[5]), q6 if q6 in (0, 1, 2, 3) else 1, q7 & 0x19d)
            else: z = pe.SEM_FIM if i == 3 else pe.VAZIO
            r[32 + 16 * i:48 + 16 * i] = z
        for p in (140, 160): struct.pack_into('>f', r, p, F4(r0, p) + FOLGA if bate else 0.0)
        # P2 (HGN): colisor invisivel e' permitido QUANDO outra linha do MESMO numero tem a aparencia
        # (no Alma o SP1_UF_col sai com todas as vagas desligadas; quem desenha o tiro e' o strm da mesma vaga nova)
        # P2 (BAD): linha-fantasma tambem entra (todas as vagas desligadas no ORIGEM e raio 0 — ex. os
        # RDM1-3 do SVR: nem desenham nem ferem la'; aqui ficam iguais, sem vaga e, fora do acertam, sem folga)
        struct.pack_into('>4H', r, 152, *(d + i for i in range(4))); assert len(r) == 224 and (any(serve(q) for q in vagas(r)) or aparece[(k, d)] or not any(q[0] for q in vagas(r0))), nm
        tiros.append(bytes(r)); rel.append('projetil %s em %#x, dano %d, %s' % (nm, n, d, 'acerta' if bate else 'so\' aparece'))
    par = [(k, x[:8] + struct.pack('>I', u(x, 8) + len(m)) + x[12:16 + z * u(x, 8)] + b''.join(m) + x[16 + z * u(x, 8):]) if m is not None else (k, x) for k, x in emb(I[KP])
           for m, z in [(novas, 128) if k.endswith('.vpm') else (tiros, 224) if k.endswith('.vst') else (None, 0)]]
    N[KP] = par
    for k in N: assert emb(pe.grava_lista(I[k], emb(I[k]))) == emb(I[k])
    out = pe.grava_lista(ef.bruto, [(k, pe.grava_lista(x, N[k]) if k in N else x) for k, x in ef.A])
    G = dict(emb(out)); assert list(G) == list(I); g = lambda k: emb(G[k]); E, O, T = len(g(KE)), len(g(KO)), len(g(KT)); assert E == len(g(KM))      # relido do arquivo pronto
    for k, n in ((KE, ne), (KM, ne), (KO, no_), (KT, nt), (KR, nr), (KS, nr)): assert g(k)[:n] == emb(I[k])
    for _, x in g(KE): assert all(x[p] < T for p in pe.texturas(x))
    p = dict(g(KP)); v1, v2 = pe.linhas(p[B + '.vst'], 224), pe.linhas(p[B + '.vpm'], 128); assert v1[:len(ef.vst0)] == ef.vst0 and v2[:len(ef.vpm0)] == ef.vpm0
    dan = {x for r in ef.vst0 for x in struct.unpack_from('>4H', r, 152)}
    for r in v1[len(ef.vst0):]:
        assert set(struct.unpack_from('>4H', r, 152)) <= dan, 'dano que a base nao tem'
        for q in vagas(r): assert not q[0] or q[3] < (E, O)[q[1]]
    for r in v2[len(ef.vpm0):]: assert u(r, 96) < 51 and u(r, 100) < 51 and h(r, 70) < {0: E, 1: O, 3: len(g(KR))}[h(r, 66)]
    assert set(ef.novos.values()) <= {h(r, 20) for r in v1}; return out, rel

# ---- voz e sons: mesma mecanica do bravos_golpes.bancos; a fonte sai do localize.cpk do Alma
def bancos(sb, bs, al, D):
    """-> (sons, falas em japones, falas em portugues, relatorio)"""
    C = CFG[D]; S, T = 'resource/sound_sa/BT_' + C['base'], 'resource/sound_sa/BT_' + C['base'] + C['letra']; R, W = regravador(); rel = []
    a, e, k = banco(sb.le(S + '_SE.acb'), None, al.le('resource/sound/BT_%s_SE.acb' % D), C['som']); assert not e; rel.append('sons que continuam os da base: %s' % k)
    v = []; A = cues(R, W, sb.le(S + '_VC.acb')); junta = {}
    for c, o in A.items(): junta.setdefault(o[0], []).append(c)
    mapa = {c: p for c, p in C['VOZES'].items() if len(junta[A[c][0]]) == 1}          # as falas que dividem uma onda sao mudas
    for p in ('', 'BR/'):
        x, w, k = banco(sb.le(S + '_VC.acb'), sb.le(S + '_VC.awb'), al.le('resource/sound/%sBT_%s_VC.acb' % (p, D)), mapa)
        # se nenhum par tocou onda streaming, o awb externo segue o da base, sem mudanca (o jogo abre ele pelas falas longas)
        v.append({T + '_VC.acb': x, T + '_VC.awb': w if w is not None else sb.le(S + '_VC.awb')})
        rel.append('falas da base com som sem par: %s' % [c for c in k if len(junta[A[c][0]]) == 1])
    return {T + '_SE.acb': a}, *v, rel

def arquivos(sb, bs, al, D):
    """-> ({nome: bytes} comum, japones, portugues, relatorio). sb = Batalha, bs = Alma (resource.cpk), al = localize.cpk"""
    if D not in COMPLETO: raise AssertionError('%s nao tem campos de mao em asgard_cfg/ (bloco P2)' % D)
    C = completa(bs, D); B, T = C['base'], C['base'] + C['letra']; c = lambda x: 'resource/chara/%s/%s' % (B, x); com, rel = {}, []
    com[c(T + '.ema')], f = animacoes(sb, bs, D); rel.append('animacoes: ' + ', '.join('%s<-%s' % x for x in f.items())); ef = Efeitos(sb, bs, D)
    for s in ('', '_BOSS'):
        if c(B + s + '.fma') not in sb.f: continue                # o Sorento nao tem versao de chefe
        com[c(T + s + '.fma')], r = golpes_novos(sb.le(c(B + s + '.fma')), sb, bs, D, ef); rel += r if not s else []
    com['resource/vfx/CHARA/Vfx%sEfct.emb' % T], r = arquivo_efeitos(ef, sb); rel += r
    for n in sorted(sb.f):
        m = re.fullmatch(re.escape(c(B)) + r'\.(bba|fce|dem\d+)\.ema', n)
        if m and (m[1] != 'fce' or C['esq'] != 1): com[c(T) + '.%s.ema' % m[1]] = cena(sb.le(n), bs, D)
    rel += ['alcance %s, %s: %s' % x for x in alcance(com[c(T + '.ema')], com[c(T + '.fma')], com['resource/vfx/CHARA/Vfx%sEfct.emb' % T], B, D)]
    s, j, p, r = bancos(sb, bs, al, D); com.update(s); return com, j, p, rel + r

if __name__ == '__main__':
    D = _arg[1] if len(_arg) > 1 else None
    assert D, 'use: python alma_golpes.py XXX [pasta nova]'
    sb, bs = (Cpk(os.path.join(p, 'resource.cpk')) for p in (JOGO, ALMA)); al = Cpk(os.path.join(ALMA, 'localize.cpk'))
    com, j, p, r = arquivos(sb, bs, al, D)
    assert not (set(com) | set(j)) & set(sb.f); print('\n'.join(x[:260] for x in r)); [print(k, len(d)) for m in (com, j, p) for k, d in m.items()]
    if len(_arg) > 2:
        for n, m in (('jp', {**com, **j}), ('br', {**com, **p})):
            for k, d in m.items(): q = os.path.join(_arg[2], n, *k.split('/')); assert not os.path.exists(q); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(d)
