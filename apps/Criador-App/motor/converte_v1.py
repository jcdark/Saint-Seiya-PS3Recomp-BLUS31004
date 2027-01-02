# -*- coding: utf-8 -*-
"""python converte_v1.py PEDIDO.json SAIDA   converte um modelo com as juntas do editor de esqueleto. SAIDA não pode existir.
PEDIDO: {"nome", "pasta" (modelo carregado) ou null (um dos MODELOS já medidos), "juntas", "para" (lutador dono do esqueleto; SEY se faltar), "jogo" (pasta do jogo)}"""
import json, os, shutil, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../ferramentas/visual_bravos_v1'))); sys.dont_write_bytecode = True
import modelo_externo_v2 as X2, numpy as np
from PIL import Image
import juntas_v1 as JV, partes_v1 as PV

def mapas2(C, o, velha=X2.mapas2):
    """a do conversor, com a largura do ombro vinda do editor: ela sai do osso do jogo dividido pela escala, então troca-se só o ponto de partida do braço"""
    x = C.get('ombro_x')
    if x is None: return velha(C, o)
    antiga, X = X2.X.mapas, X2.X
    X.mapas = lambda D, b: antiga({**D, 'ombro': (x, *D['ombro'][1:])}, b)
    try: D, na, S, k = velha(C, o)
    finally: X.mapas = antiga
    return {**D, 'ombro': (x, *D['ombro'][1:])}, na, S, k

def com_partes(nome, J, antes, feito):
    """prepara o conversor para os ossos das partes que balançam -> (pacote com os corpos já com eles, plano)"""
    import asas_v1 as AS, biblioteca_v2 as L
    C = X2.MODELOS[nome]; assert C['cod'] == 'SEY', 'partes que balançam: só em modelos sobre o Seiya'; ler = antes.le if antes else lambda n: (L.PACOTE if n in L.PACOTE.f else L.DISCO).le(n); V, T, *_ = X2.le(nome); o0 = ler('resource/chara/%s.emo' % C['base']); _, na0, S0, _ = X2.mapas2({**C, 'dedos': C['dedos']}, o0); pl = PV.plano(V, T, J, feito); total = len(na0) + sum(len(n) for p in pl for n in p['nomes'])
    if total > PV.LIMITE: raise ValueError('partes demais juntas: o esqueleto ficaria com %d ossos e o jogo aceita %d. Desmarque alguma' % (total, PV.LIMITE))
    leva = lambda a, P: S0[na0.index(a)].vai(np.asarray(P, float) * [1, 1, -1])
    def poe(b): R = dict(zip(X2.esqueleto(b), np.array(X2.repouso(b), float))); return AS.poe_nos(b, *PV.locais(R, pl, leva))
    class Pacote: corpos = {'resource/chara/%s.emo' % C[k] for k in ('base', 'corpo')}; f = corpos | set((antes or L.PACOTE).f); le = staticmethod(lambda n: poe(ler(n)) if n in Pacote.corpos else ler(n))
    m0, p0 = X2.mapas2, X2.pesos2; dono = {n: a for p in pl for a, N in zip(p['pai'], p['nomes']) for n in N}
    def m1(C, o): D, na, S, k = m0(C, o); return D, na, [S[na.index(dono[n])] if n in dono else s for n, s in zip(na, S)], k
    def p1(C, V, T, k, o, na, S, x): W, parte = p0(C, V, T, k, o, na, S, x); return PV.pesos(V, T, W, na, pl), parte
    X2.mapas2, X2.pesos2 = m1, p1; return Pacote, pl

# corpo sem armadura de cada um, de onde saem os pesos; quem não está aqui usa o modelo de sempre
CORPO = dict(SEY='SEY_00j', SRU='SRU_00j', HYG='HYG_00l', SYN='SYN_00j', IKI='IKI_00j', MRN='MRN_00d', SNA='SNA_00d', MUU='MUU_00e', KMU='KMU_00f', KNN='KNN_00e', IOR='IOR_00e', IOS='IOS_00d', ARD='ARD_00x')
def dados_de(para):
    import biblioteca_v2 as L
    c = CORPO.get(para, para + '_00'); c = c if L.origem(para) and ('resource/chara/%s/%s.emo' % (para, c)) in L.PACOTE.f else para + '_00'; return dict(cod=para, base='%s/%s_00' % (para, para), corpo='%s/%s' % (para, c), escala=1.73 * L.origem(para).perna / L.origem('SEY').perna)
def main(ped, saida):
    p = json.load(open(ped, encoding='utf8')); nome, J = p['nome'], p['juntas']; mascara = JV.asas; para = p.get('para') or 'SEY'
    if p.get('jogo'): import montar as M, tenma_formas_v1 as TF; M.JOGO = p['jogo'] + '/jogo/PS3_GAME/USRDIR'; TF.SAIDA = p['jogo'] + '/visuais'      # lê do jogo escolhido na tela
    if para != 'SEY' and ('asa_raiz' in J or PV.tem(J)): raise SystemExit('ERRO: asas e partes que balançam só funcionam no esqueleto do Seiya. Tire-as na aba Esqueleto')
    if 'asa_raiz' in J: import asas_v1 as AS, biblioteca_v2 as L; mascara = AS.mascara
    X2.mapas2 = mapas2; assert not os.path.exists(saida), saida
    if p.get('pasta'):
        z = np.load(p['pasta'] + '/bruto.npz'); V = z['V'].astype(float); dz = (J['ombro'][2] + .02 + J['quadril'][2]) / 2; dz = dz if abs(dz) > .03 else 0.; V = V - [0, 0, dz]; J = {k: [v[0], v[1], v[2] - dz] for k, v in J.items()}      # o conversor mede cabeça e gola a partir do meio do corpo
        asa = mascara(V, z['T'], J); feito = {q['k']: (q['m'], q['t']) for q in PV.plano(V, z['T'], J)}; ex_ = [x for k in PV.tem(J) for x in PV.PONTOS[k]]; W, J, ang = JV.abaixa_bracos(np.r_[V, np.array([J[x] for x in ex_]).reshape(-1, 3)], J); J.update({x: q.tolist() for x, q in zip(ex_, W[len(V):])}); W = W[:len(V)];      # a corrente presa ao braço desce com ele
        V = np.where(asa[:, None], V, W); V[:, 1] -= (chao := V[:, 1].min()); J.update({x: [J[x][0], J[x][1] - chao, J[x][2]] for x in ex_}); im = lambda n, m: np.asarray(Image.open(p['pasta'] + '/' + n).convert(m)); tex = im('textura.png', 'RGB')
        met = im('metal.png', 'L') if os.path.exists(p['pasta'] + '/metal.png') else np.zeros(tex.shape[:2], 'u1'); X2.le = lambda n: (V, z['T'].astype(int), z['uv'].astype(float), tex, met); nada = lambda x, y, z: np.zeros(len(x), bool)
        X2.MODELOS[nome] = dict(cod='SEY', letra='z', dono='', nomes=(nome, nome), base='SEY/SEY_00', corpo='SEY/SEY_00j', escala=1.73, pad=None, ante=None, saia=nada, saia_metal=True, gola=.835, cabelo=lambda r, g, b: r < 0, asas=asa)
        if para != 'SEY': X2.MODELOS[nome].update(dados_de(para))
        import cores_anime_v2; cores_anime_v2.cores = lambda n, t, uv, k: t      # as cores do arquivo ficam; quem corrige é a aba Cores
    X2.MODELOS[nome] = {**X2.MODELOS[nome], **JV.para_regras(J)}
    pacote = None
    if 'asa_raiz' in J:
        if not p.get('pasta'): v, t, *_ = X2.le(nome); X2.MODELOS[nome]['asas'] = mascara(v, t, J)
        C = X2.MODELOS[nome]; assert C['cod'] == 'SEY', 'ossos de asa: só em modelos sobre o Seiya'; ler = lambda n: (L.PACOTE if n in L.PACOTE.f else L.DISCO).le(n); o0 = ler('resource/chara/%s.emo' % C['base']); _, na0, S0, _ = mapas2({**C, 'dedos': C['dedos']}, o0); peito = S0[na0.index('Chest')]
        pts = {k[4:]: peito.vai(np.array(J[k], float)[None] * [1, 1, -1])[0] for k in JV.ASA}
        class Pacote:                                       # os corpos da base, lidos já com os ossos de asa
            corpos = {'resource/chara/%s.emo' % C[k] for k in ('base', 'corpo')}; f = corpos | set(L.PACOTE.f)
            le = staticmethod(lambda n: AS.no_emo(ler(n), pts) if n in Pacote.corpos else ler(n))
        pacote = Pacote; m0, p0 = mapas2, X2.pesos2
        def m1(C, o): D, na, S, k = m0(C, o); c = S[na.index('Chest')]; return D, na, [c if n in AS.OSSOS else s for n, s in zip(na, S)], k
        def p1(C, V, T, k, o, na, S, x): W, parte = p0(C, V, T, k, o, na, S, x); a = C['asas'] & (W[:, na.index('Chest')] > .99); w = AS.pesos(V, T, a, J); W[a] = 0; W[np.ix_(a, [na.index(n) for n in AS.OSSOS])] = w[a]; return W, parte
        X2.mapas2, X2.pesos2 = m1, p1
    pl = None
    if PV.tem(J): pacote, pl = com_partes(nome, J, pacote, feito if p.get('pasta') else {})
    with ProcessPoolExecutor(min(8, max(1, os.cpu_count() - 2))) as ex: C, O, mat, E, G, rel = X2.converte(nome, ex, pacote)
    t = saida + '_parcial'; shutil.rmtree(t, ignore_errors=True); os.makedirs(t); b = os.path.join(t, '%s_00%s' % (C['cod'], C['letra']))
    for e, d in (('.emo', O), ('.emm', mat), ('.emb', E)): open(b + e, 'wb').write(d)
    if 'asa_raiz' in J: open(os.path.join(t, '%s%s.ema' % (C['cod'], C['letra'])), 'wb').write(AS.no_ema(L.origem('SEY').b, O))
    if pl: open(os.path.join(t, '%s%s_00.2ry' % (C['cod'], C['letra'])), 'wb').write(PV.fisica(pl, X2.esqueleto(O)))
    np.savez_compressed(t + '/malha.npz', **G); json.dump(dict(nome=nome, novo=bool(p.get('pasta')), juntas=p['juntas']), open(t + '/fonte.json', 'w', encoding='utf8'))
    if p.get('pasta'):
        for a, n in (('bruto.npz', 'fonte_bruto.npz'), ('textura.png', 'fonte_textura.png'), ('metal.png', 'fonte_metal.png')):
            if os.path.exists(p['pasta'] + '/' + a): shutil.copy(p['pasta'] + '/' + a, t + '/' + n)
    os.rename(t, saida); print('CONVERTIDO', rel)
if __name__ == '__main__': main(*sys.argv[1:3])
