# -*- coding: utf-8 -*-
"""Efeitos na tela e tridente do Poseidon. Particulas (.eme), modelos (.emo) e tabelas (.vpm) tem o mesmo formato nos dois jogos.
O golpe (.fma, evento tipo 2) solta um numero; cada linha da .vpm com aquele numero cria uma particula ou um modelo num osso, e cada
linha da .vst cria um projetil. Os efeitos do Poseidon entram com numeros proprios (SOMA + o do Bravos) DEPOIS dos do Aiolos, que
continuam no arquivo porque o Big Bang ainda e' o dele."""
import struct
import numpy as np
from formatos import u, h, al, txt, emb, grupos, esqueleto, no
SOMA = 0x200                                            # o jogo reserva 0x3E8 e 0x7D0 em diante; nada do Batalha usa 0x200-0x3E7
PONTA, BASE_ARMA, ARMA = 'VFXBright_03', 'VFXBright_04', 'RWeapon'      # ossos de brilho do Aiolos que viram ponta e base do tridente
OSSO = {51: 27, 52: 28}                                 # numero de osso na .vpm: Weapon_Top, Weapon_Bottom -> PONTA, BASE_ARMA
FORA = set(range(0x64, 0x12c)) | set(range(0x12e, 0x1000))      # Big Bang e golpes que o Batalha nao tem

linhas = lambda b, n: [b[16 + n * i:16 + n * i + n] for i in range(u(b, 8))]
sub = lambda bs, a: dict(emb(bs.le('resource/vfx/CHARA/Vfx%s.emb' % a)))

def tabela(bs):
    """-> {numero do Bravos: [linhas]} so' com o que da' para trazer (0 = particula, 1 = modelo; rastro de arma fica de fora)"""
    T = {}
    for r in linhas(dict(emb(sub(bs, 'PSDEfct')['PSDParam.emb']))['PSD.vpm'], 128):
        if h(r, 66) in (0, 1) and h(r, 76) not in FORA: T.setdefault(h(r, 76), []).append(r)
    return T
def numeros(T): return set(T) | {x for L in T.values() for r in L for x in (h(r, 78), h(r, 80)) if x != 0xffff}
def do_projetil(sb):
    """numeros do Aiolos que soltam projetil"""
    return {h(r, 16 + 4 + 2 * i) for r in linhas(dict(emb(sub(sb, 'IOSEfct')['IOSParam.emb']))['IOS.vst'], 224) for i in (0, 1)} - {0xffff}
def eventos(sb, bs, E, F, especial, quadro):
    """eventos tipo 2 do golpe: os do Aiolos no tempo novo (num especial, so' os que soltam projetil) + os do Poseidon"""
    N = numeros(tabela(bs)); P = do_projetil(sb)
    r = [struct.pack('>H', quadro(h(x, 0))) + x[2:] for x in E.get(2, []) if not especial or h(x, 8) in P or h(x, 8) >= 0x3e8 or x[3] != 1]
    if especial:                                        # os dois acertos nos quadros do Bravos
        V = {h(l, 20) for l in linhas(dict(emb(sub(bs, 'PSDEfct')['PSDParam.emb']))['PSD.vst'], 224)}; q = sorted(h(x, 0) for x in F.get(2, []) if h(x, 8) in V); assert len(q) >= 2 and q[0] < q[-1]
        r = [z for x in r for z in ((struct.pack('>H', q[0]) + x[2:], struct.pack('>H', q[-1]) + x[2:8] + struct.pack('>H', FIM[h(x, 8)]) + x[10:]) if h(x, 8) in FIM and x[3] == 1 else (x,))]
    r += [x[:8] + struct.pack('>H', h(x, 8) + SOMA) + x[10:] for x in F.get(2, []) if x[3] == 1 and h(x, 8) in N]
    return sorted(r, key=lambda x: h(x, 0))

def grava_lista(b, itens):
    """EMB com a mesma arrumacao do original (alinhamento e nomes medidos nele)"""
    n0, nt0 = u(b, 12), u(b, 28); o0 = [32 + 8 * i + u(b, 32 + 8 * i) for i in range(n0)]
    assert u(b, 24) == 32; n = len(itens); ini = 32 + 8 * n + (4 * n if nt0 else 0); a = 128 if all(x % 128 == 0 for x in o0) else 64 if all(x % 64 == 0 for x in o0) else 16 if all(x % 16 == 0 for x in o0) else 4
    out = bytearray(al(ini, a)); out[:32] = b[:32]; struct.pack_into('>I', out, 12, n)
    if nt0: struct.pack_into('>I', out, 28, 32 + 8 * n)
    for i, (_, x) in enumerate(itens):
        out += bytes(al(len(out), a) - len(out)); struct.pack_into('>II', out, 32 + 8 * i, len(out) - 32 - 8 * i, len(x)); out += x
    if nt0:
        out += bytes(al(len(out), a) - len(out))
        for i, (k, _) in enumerate(itens): struct.pack_into('>I', out, 32 + 8 * n + 4 * i, len(out)); out += k.encode('latin1') + b'\0'
    r = bytes(out); assert emb(r) == [(k if nt0 else str(i), x) for i, (k, x) in enumerate(itens)]; return r

def nos(b):
    v, r = [0x60], set()
    while v:
        n = v.pop()
        if n and n not in r: r.add(n); v += [u(b, n + 0x14), u(b, n + 0x18)]
    return sorted(r)
TEX = {0x200: 0x88, 0x201: 0x88, 0x202: 0x84, 0x203: 0x8c}        # onde cada tipo de desenho guarda o numero da textura
texturas = lambda b: {n + TEX[u(b, n)] for n in nos(b) if u(b, n) >> 8 == 2}

# Segundo acerto: no Bravos cada especial acerta no disparo e de novo no fim do efeito. {numero do Aiolos: numero novo, livre na .vst, na .vpm e nos golpes}
FIM = {0x0: 0x43, 0x5: 0x44, 0xa: 0x40, 0xb: 0x41, 0xc: 0x42}
ESCALA = 1.06
def colisores(bs):
    """{numero do Aiolos: (linha do Bravos que acerta no disparo, linha que acerta no fim)}"""
    L = {h(r, 20): r for r in linhas(dict(emb(sub(bs, 'PSDEfct')['PSDParam.emb']))['PSD.vst'], 224)}
    return {0xa: (L[0], L[3]), 0xb: (L[0], L[3]), 0xc: (L[2], L[4]), 0x0: (L[0x46], L[0x49]), 0x5: (L[0x47], L[0x48])}
def projeteis(L, bs):
    """linhas .vst do Aiolos -> as mesmas, com os colisores do Bravos nos dois especiais.
    Do Bravos: quadro de cada acerto (eventos()), duracao, velocidade, tridente como origem e direcao da Flecha.
    Do Aiolos: numeros de dano, tipo, mira e bandeiras. O dano nao dobra: as linhas que saiam juntas sao divididas entre os dois acertos.
    Flecha: raio fica em 2 (o do Bravos, 0,6, e' menor e o golpe ja' falhava). As laterais da carregada (26 graus) nao tem raio na tela: raio 0 = nao acertam.
    Circulo: o do Bravos cresce em volta do corpo (raio 1,4 a 3). Aqui nasce na base do tridente e vai para a frente, sobre a agua, com alcance parecido."""
    C = colisores(bs); out = []; bas = set(); F = lambda r, p, v: struct.pack_into('>f', r, p, v)
    for r in L:
        n, k = r[:16].split(b'\0')[0].decode(), h(r, 20)
        if k not in C or not n.startswith(('Asb_', 'Arrow_')): out.append(r); continue
        r = bytearray(r); flecha = n.startswith('Arrow_'); fim = n.startswith('Arrow_Aura') or n.startswith('Asb_Bas') and k in bas
        if n.startswith('Asb_Bas'): bas.add(k)
        c = C[k][fim]; F(r, 128, struct.unpack_from('>f', c, 128)[0])
        if fim: struct.pack_into('>2H', r, 20, FIM[k], 0xffff)
        if flecha:
            lado = h(r, 42) == 0x12 and struct.unpack_from('>f', r, 148)[0] != 0
            F(r, 136, struct.unpack_from('>f', c, 136)[0] * ESCALA)
            for p in (140, 160): F(r, p, 0.0 if lado else 2.0)
            struct.pack_into('>2I', r, 24, 28, 27)       # base -> ponta do tridente
            if not lado: struct.pack_into('>H', r, 42, 0x19); F(r, 148, 60.0 if k == 0xc else 45.0)     # direcao dos ossos, com mira
        else:
            struct.pack_into('>I', r, 24, 28); struct.pack_into('>H', r, 42, 0xa); F(r, 136, 0.1 if k == 5 else 0.02)
            for p, v in ((140, 1.4), (160, 1.5)): F(r, p, v * ESCALA)
        out.append(bytes(r))
    return out
VAZIO = struct.pack('>8H', 0, 0, 0, 0, 0, 0, 1, 0); SEM_FIM = struct.pack('>8H', 0, 0, 1, 0, 0, 0, 3, 0)   # vagas desligadas, como nas flechas do Aiolos
def arquivo(sb, bs, usados):
    """usados: numeros ja' somados que os golpes soltam -> (VfxIOSpEfct.emb, relatorio)"""
    bruto = sb.le('resource/vfx/CHARA/VfxIOSEfct.emb'); A = emb(bruto); I = dict(A); P, X = sub(bs, 'PSDEfct'), sub(bs, 'PSDEfctTex'); T = tabela(bs)
    R = [r for c in sorted(T) if c + SOMA in usados for r in T[c]]; rel = []
    eme, emm, obj = (emb(P[k]) for k in ('PSDEme.ep.emb', 'PSDEmm.ep.emb', 'PSDObj.eo.emb')); tex = emb(X['psd.ep.tex.emb']); otex = dict(emb(X['PSDObj.eo.tex.emb']))
    qe = sorted({h(r, 70) for r in R if h(r, 66) == 0}); tiro = next(i for i, (k, _) in enumerate(obj) if k == 'Psd_hit_blt.eo.emb')
    qo = sorted({h(r, 70) for r in R if h(r, 66) == 1} | {tiro}); qt = sorted({eme[i][1][p] for i in qe for p in texturas(eme[i][1])})
    ne, no_, nt = (len(emb(I[k])) for k in ('IOSEme.ep.emb', 'IOSObj.eo.emb', 'ios.ep.tex.emb')); assert nt + len(qt) < 256
    N = {k: emb(I[k]) for k in ('IOSEme.ep.emb', 'IOSEmm.ep.emb', 'IOSObj.eo.emb', 'ios.ep.tex.emb')}
    for i in qe:
        k, x = eme[i]; x = bytearray(x)
        for p in texturas(eme[i][1]): x[p] = nt + qt.index(x[p])
        assert emm[i][0][:-1] == k[:-1]; N['IOSEme.ep.emb'].append((k, bytes(x))); N['IOSEmm.ep.emb'].append(emm[i])
    N['ios.ep.tex.emb'] += [('', tex[i][1]) for i in qt]
    for i in qo:
        k, x = obj[i]; mod = emb(emb(I['IOSObj.eo.emb'])[0][1]); t = emb(otex[k[:-4] + '.tex.emb']); L = emb(x) + t
        assert len(t) == 1 and [q.rpartition('.eo.')[2] for q, _ in L] == [q.rpartition('.eo.')[2] for q, _ in mod], k
        for _, _, v in grupos(L[1][1]):
            for _, ms in v.values(): assert all((h(L[1][1], m), h(L[1][1], m + 18)) == (0x47, 36) for m in ms), k
        N['IOSObj.eo.emb'].append((k, grava_lista(emb(I['IOSObj.eo.emb'])[0][1], L)))
    par = emb(I['IOSParam.emb']); novas = []
    for r in R:
        r = bytearray(r); k = h(r, 66); struct.pack_into('>H', r, 70, ne + qe.index(h(r, 70)) if k == 0 else no_ + qo.index(h(r, 70)))
        for p in (76, 78, 80):
            if h(r, p) != 0xffff: struct.pack_into('>H', r, p, h(r, p) + SOMA)
        for p in (96, 100):
            o = u(r, p); assert o < 51 or o in OSSO, o; struct.pack_into('>I', r, p, OSSO.get(o, o))
        novas.append(bytes(r)); rel.append('%s em %#x' % (bytes(r[:16]).split(b'\0')[0].decode(), h(r, 76)))
    for i, (k, x) in enumerate(par):
        if k.endswith('.vpm'): x = x[:8] + struct.pack('>I', u(x, 8) + len(novas)) + x[12:] + b''.join(novas)
        if k.endswith('.vst'):                          # projeteis: alcance, velocidade e dano do Aiolos, aparencia do Poseidon
            L = projeteis(linhas(x, 224), bs); z = b''
            for r in L:
                n = r[:16].split(b'\0')[0].decode()
                if n.startswith(('Asb_', 'Arrow_')):         # BAsb_ e' do Big Bang
                    s0 = linhas(dict(emb(P['PSDParam.emb']))['PSD.vst'], 224)[0][32:48]; assert struct.unpack('>4H', s0[:8]) == (1, 1, 1, tiro)
                    # os 8 bytes finais da vaga sao o MOVIMENTO (0x10 = voa ate' o adversario): sempre os do Aiolos. Com os do Bravos o golpe nao saia do lugar
                    r = r[:32] + struct.pack('>4H', 1, 1, 1, no_ + qo.index(tiro)) + r[40:48] + VAZIO * 2 + SEM_FIM + VAZIO * 2 + r[128:]; assert len(r) == 224
                    rel.append('projetil ' + n)
                z += r
            x = x[:16] + z + x[16 + len(z):]
        par[i] = (k, x)
    N['IOSParam.emb'] = par
    for k in N: assert emb(grava_lista(I[k], emb(I[k]))) == emb(I[k])
    out = grava_lista(bruto, [(k, grava_lista(x, N[k]) if k in N else x) for k, x in A]); confere(out, I, ne, no_, nt, set(usados), bs); return out, rel

def confere(out, I, ne, no_, nt, usados, bs):
    """relido do arquivo pronto: o que era do Aiolos esta' igual, toda referencia aponta para algo que existe"""
    D = dict(emb(out)); assert list(D) == list(I); g = lambda k: emb(D[k])
    for k, n in (('IOSEme.ep.emb', ne), ('IOSEmm.ep.emb', ne), ('IOSObj.eo.emb', no_), ('ios.ep.tex.emb', nt)): assert g(k)[:n] == emb(I[k])
    E, O, T = len(g('IOSEme.ep.emb')), len(g('IOSObj.eo.emb')), len(g('ios.ep.tex.emb')); assert E == len(g('IOSEmm.ep.emb'))
    for _, x in g('IOSEme.ep.emb'): assert all(x[p] < T for p in texturas(x))
    P = dict(g('IOSParam.emb')); V = linhas(P['IOS.vpm'], 128); assert len(P['IOS.vpm']) == 16 + 128 * len(V)
    V0 = linhas(dict(emb(I['IOSParam.emb']))['IOS.vst'], 224); V1 = linhas(P['IOS.vst'], 224); assert len(V0) == len(V1)
    for a, b in zip(projeteis(V0, bs), V1): assert a[:32] == b[:32] and a[40:48] == b[40:48] and a[128:] == b[128:], ('movimento ou dano mudou', a[:16])
    dano = lambda L: sorted(r[152:160] for r in L); assert dano(V0) == dano(V1) and not ({h(r, p) for r in V0 for p in (20, 22, 168)} | {h(r, p) for r in V for p in (76, 78, 80)}) & set(FIM.values())
    for r in linhas(P['IOS.vst'], 224):                 # nenhum projetil dos especiais com modelo ou particula do Aiolos
        if r[:4] in (b'Asb_', b'Arro'): assert h(r, 34) == 1 and h(r, 38) >= no_ and not any(h(r, 32 + 16 * i) for i in range(1, 6)), r[:16]
    for r in V:
        assert u(r, 96) < 51 and u(r, 100) < 51
        if h(r, 68) == 1 and h(r, 66) < 2: assert h(r, 70) < (E, O)[h(r, 66)]
    assert {h(r, p) for r in V for p in (76, 78, 80)} >= usados - {0xffff}

# ---- tridente
def arma(b, s, nomes, medidas, inversas):
    """RWeapon na posicao do Poseidon; os dois ossos de brilho viram filhos dela, na ponta e na base. s = inicio do esqueleto"""
    r = bytearray(b); ix = nomes.index; o = lambda i: s + 0x40 + 0x50 * i; g = lambda i, k: struct.unpack_from('>h', r, o(i) + 2 * k)[0]
    pos = lambda i, k, v: struct.pack_into('>h', r, o(i) + 2 * k, v); A = ix(ARMA); novos = (ix(PONTA), ix(BASE_ARMA)); assert all(i > A and g(i, 1) == -1 for i in novos)
    for i in novos:                                     # 0 pai, 1 primeiro filho, 2 irmao
        p, x = g(i, 0), g(g(i, 0), 1)
        if x == i: pos(p, 1, g(i, 2))
        else:
            while g(x, 2) != i: x = g(x, 2)
            pos(x, 2, g(i, 2))
        pos(i, 2, -1)
    assert g(A, 1) == -1, 'RWeapon ja tem filho'
    pos(A, 1, novos[0]); pos(novos[0], 2, novos[1])
    for i, m in zip((A,) + novos, medidas):
        struct.pack_into('>16f', r, o(i) + 16, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *m, 1)
        if i != A: pos(i, 0, A)
    if inversas:
        def W(i): p, m = struct.unpack_from('>h', r, o(i))[0], np.array(struct.unpack_from('>16f', r, o(i) + 16)).reshape(4, 4); return m if p < 0 else m @ W(p)
        t = s + u(r, s + 28)
        for i in (A,) + novos: struct.pack_into('>16f', r, t + 64 * i, *np.linalg.inv(W(i)).ravel())
        for i in range(len(nomes)): assert abs(np.array(struct.unpack_from('>16f', r, t + 64 * i)).reshape(4, 4) @ W(i) - np.eye(4)).max() < 1e-5, nomes[i]
    vis = set(); v = [0]
    while v:
        i = v.pop(); assert i not in vis; vis.add(i)
        if g(i, 1) >= 0: v.append(g(i, 1))
        if g(i, 2) >= 0: v.append(g(i, 2))
    assert len(vis) == len(nomes), 'osso solto'
    return bytes(r)
def medidas(psd, escala):
    """do modelo do Poseidon: RWeapon na mao; ponta e base a partir dela"""
    n = esqueleto(psd); t = lambda k: np.array(no(psd, n.index(k))[1][12:15]) * escala; w = t('RWeapon1')
    for k in ('RWeapon', 'RWeapon1', 'Weapon_Top', 'Weapon_Bottom'): assert np.allclose(np.array(no(psd, n.index(k))[1]).reshape(4, 4)[:3, :3], np.eye(3), atol=1e-3)
    return [tuple(map(float, x)) for x in (t('RWeapon'), w + t('Weapon_Top'), w + t('Weapon_Bottom'))]
