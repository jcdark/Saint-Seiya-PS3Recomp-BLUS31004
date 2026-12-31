# -*- coding: utf-8 -*-
"""Leitores SO' LEITURA dos formatos do jogo Alma dos Soldados, devolvidos JÁ no layout do Bravos,
para o pipeline de bravos_golpes.py consumir sem mudar. Nada aqui grava arquivo.
Prova: alma_formato_teste_v1.py (HDS, PSD e AIA existem nos dois jogos); sondagens: alma_sonda_v2/v3/v4.

Formatos medidos em 28/12/2026:
- .fma do Alma: cabecalho; n = u(d,4) entradas a partir de u(d,12); entrada de 72 bytes = 16 palavras
  (+60 = quantidade de listas, +68 = endereco das listas); lista de 16 bytes (tipo u32, quantos u32, endereco u64 em +8).
  Evento tem quadro de INICIO u16 em +0 e quadro de FIM u16 em +2 (nos tipos de janela o fim e' o desliga).
- .vst do Alma: linha de 324 bytes (u(d,8) linhas a partir de 16); a do Bravos e' 224.
- .vpm do Alma: linha de 128 bytes, IGUAL ao Bravos (confirmado linha a linha por numero nos dois jogos).
- EMB: mesmo formato nos dois jogos (u(24) = tabela de dados, u(28) = tabela de nomes; magic '#EMB').
  Os .tex.emb dos dois jogos nao tem tabela de nomes -> nomes '0','1',...; o pipeline usa so' os dados.
"""
import struct

u = lambda b, o: struct.unpack_from('>I', b, o)[0]
h = lambda b, o: struct.unpack_from('>H', b, o)[0]
f32 = lambda b, o: struct.unpack_from('>f', b, o)[0]

# Tamanho de cada evento no .fma do ALMA, por tipo. Medido duas vezes: pelo menor espacamento entre
# enderecos de listas com eventos (metodo da prova v1) e conferido nos 9 personagens (alma_formato_teste_v1.py).
# Os tipos 5 e 10 so' apareceram no TOR (1 evento) e no HLD (74 eventos), ambos com 24 bytes.
TAM_ALMA = {0: 32, 1: 48, 2: 56, 3: 24, 4: 24, 5: 24, 6: 24, 7: 24, 8: 24, 9: 24, 10: 24, 11: 32, 12: 40, 15: 48, 17: 112, 18: 112, 19: 48, 20: 72, 21: 24}
# Tamanhos no BRAVOS (copia de TAM_B de poseidon_golpes.py, com o tipo 16 medido pelo espacamento: 8 bytes em 14 eventos do AIA).
TAM_BRAVOS = {0: 20, 1: 36, 2: 40, 3: 16, 4: 16, 5: 8, 6: 12, 7: 16, 8: 12, 9: 12, 10: 8, 11: 8, 12: 12, 13: 8, 14: 12, 15: 40, 16: 8, 17: 100, 18: 100, 19: 36, 20: 60, 21: 16}
# Tipos de JANELA: 1 evento do Alma = liga + desliga do Bravos da mesma parte (quantidades 2:1 medidas nos pares).
JANELA = (0, 4, 8, 11, 21)              # 8 = velocidade da animacao; sem o desliga o golpe ia ate' o fim na velocidade do ultimo trecho (S101)

# CAMPOS por tipo: (offset no registro do BRAVOS, offset no registro do ALMA, tamanho em bytes, conversor ou None).
# Cada campo abaixo foi PROVADO comparando, nos pares de golpes ligados pelo NOME da animacao (HDS/PSD/AIA),
# o registro convertido com o do Bravos; o numero entre parenteses e' o percentual de iguais nos eventos com valor
# nao-zero no Bravos (zeros casam em qualquer lugar e nao contam como prova). Campos sem prova suficiente ficam
# FORA da tabela e o byte correspondente do registro convertido sai 0.
#   tipo 0 (acerto):   quadro (91% iguais, o resto e' diferenca de tempo entre as animacoes dos jogos);
#                      liga em [8] (27/27=100%), parte em [9] (6/6 nos golpes com parte 0..4), dano em [18:20] (96%),
#                      osso em [22:24] (79/87=91%; os 8 diferentes sao ossos de colisor ESCOLHIDOS DIFERENTE nos dois
#                      jogos, ex. Stomach no Bravos x Face_RMouthTop1 no Alma para o mesmo soco - esqueletos iguais
#                      osso a osso nos 3 personagens, entao o numero vai direto), raio em [24] (84%) e x,y,z s8 em
#                      [25],[26],[27] (estrutura: unicos bytes pequenos com sinal restantes; z casa 61% por valor,
#                      os jogos usam colisores diferentes em metade dos golpes normais).
#   tipo 2 (efeito):   quadro; bandeira em [9] (388/390=99% dos eventos com bandeira 1/3/5); numero em [16:18]
#                      (87% - os efeitos tem numeros diferentes em 13% dos eventos entre os jogos).
#   tipo 7 (som/fala): quadro; categoria em [9] (0->0 100/110, 2->2 69/77, 3->3 108/121, 4->4, 5->5); numero em [18:20] (100%).
#   tipo 8 (velocidade): quadro; flag em [8] (=1 nos 6 dumps lado a lado, = Bravos[2]); float da velocidade em [16:20]
#                      (6 dumps: os valores diferem entre os jogos porque as animacoes duram diferente, a POSICAO e' fixa).
#   tipo 9 (mira):     quadro; campo em [22:24] (100% de 29 eventos nao-zero).
#   tipo 1 (movimento): so' o quadro tem prova suficiente (os demais bytes casam 62-92%; o pipeline so' remapeia o quadro).
#   tipo 3:            quadro; campos [12:14]->[20:22] (100%) e [14:16]->[22:24] (92-100%).
#   tipo 4 (janela):   quadro; flag em [8] (100%); campo [10:12]->[18:20] (100%).
#   tipo 19:           quadro; campo [8:10]->[16:18] (100% de 11 eventos).
#   tipo 20:           quadro; campos [10:12]->[18:20] e [14:16]->[22:24] (100% de 8 eventos).
#   tipo 15:           quadro; flag em [8] e byte em [9] (4 dumps lado a lado identicos; mesmo esquema +6 dos bytes 2,3).
#   tipos 21 (janela), 6, 12, 17, 18: so' o quadro tem prova suficiente; o resto do registro convertido sai 0.
# LIGADO (tipos 2 e 7): no Alma vale 1, no Bravos e no Batalha vale 2; 0 = desligado, e o jogo PULA o evento (func_000EF9C8, func_000F0564).
# Medido em HDS/PSD/AIA: 400 de 425 efeitos (1, ffff) -> (2, ffff) e 240 de 241 sons 1 -> 2. Sem ele nenhum efeito, tiro ou som proprio saia (29/12).
LIGA2 = lambda x: b'\x02' if x == b'\x01' else x
CAMPOS = {
    0: [(0, 0, 2, None), (10, 18, 2, None), (14, 22, 2, None), (16, 24, 1, None), (17, 25, 1, None), (18, 26, 1, None), (19, 27, 1, None)],
    1: [(0, 0, 2, None)],
    2: [(0, 0, 2, None), (2, 8, 1, LIGA2), (3, 9, 1, None), (8, 16, 2, None), (10, 18, 2, None)],
    3: [(0, 0, 2, None), (12, 20, 2, None), (14, 22, 2, None)],
    4: [(0, 0, 2, None), (10, 18, 2, None)],
    7: [(0, 0, 2, None), (2, 8, 1, LIGA2), (3, 9, 1, None), (10, 18, 2, None), (12, 20, 4, None)],
    8: [(0, 0, 2, None), (8, 16, 4, None)],
    9: [(0, 0, 2, None), (10, 22, 2, None)],
    11: [(0, 0, 2, None)],
    12: [(0, 0, 2, None)],
    15: [(0, 0, 2, None), (2, 8, 1, None), (3, 9, 1, None)],
    17: [(0, 0, 2, None)],
    18: [(0, 0, 2, None)],
    19: [(0, 0, 2, None), (8, 16, 2, None)],
    20: [(0, 0, 2, None), (10, 18, 2, None), (14, 22, 2, None)],
    21: [(0, 0, 2, None)],
    6: [(0, 0, 2, None)],
    5: [(0, 0, 2, None)],
    10: [(0, 0, 2, None)],
}

# Campos da .vst: (offset no BRAVOS 224, offset no ALMA 324, tamanho). Prova: linhas de MESMO NOME nas .vst de
# HDS (6 pares) e AIA (9 pares) nos dois jogos, todos 100% salvo onde anotado.
CAMPOS_VST = [
    (20, 20, 2), (22, 22, 2),            # numeros (igual ao Bravos)
    (24, 68, 4), (28, 72, 4),            # ossos u32 (15/15; esqueletos identicos)
    (132, 80, 4),                        # float (15/15; campo sem nome no guia)
    (128, 76, 4),                        # vida (14/15 no HDS, 9/9 no AIA)
    (136, 84, 4),                        # velocidade (5/6 no HDS, 2/2 no AIA)
    (140, 156, 4),                       # raio (15/15)
    (160, 160, 4),                       # segundo raio (CONFIRMADO: fica em 160 no Alma tambem, 15/15)
    (144, 88, 4),                        # float (2/2 no AIA; prova fraca, mantido para o pipeline nao usar)
    (148, 96, 4),                        # cone (15/15)
    (152, 170, 2), (154, 172, 2), (156, 174, 2), (158, 176, 2),   # danos (15/15)
    (168, 24, 2),                        # grupo (15/15)
    (170, 168, 2),                       # forma (15/15)
]
VAGA = 6                                # u16 uteis por vaga: 32+16*i no Bravos <- 180+24*i no Alma (15/15 por campo)
VAGA0 = 180                             # inicio da vaga 0 no Alma; as outras a cada 24 bytes
# As bandeiras da vaga (Bravos q6 em +44 e q7 em +46) NAO tem par no Alma (nenhuma das 12 posicoes casou >=90%):
# o leitor deixa 0, e o pipeline as substitui pelas da base (igual ao combinado no guia, secao 9).


def fma_le_alma(d):
    """-> [(w, E)] na mesma forma de fma_le(d, TAM_B): w = 17 palavras da entrada e E = {tipo: [registros no
    layout do BRAVOS]}.
    DOIS formatos, escolhidos pelo cabecalho:
    - .fma NORMAL do Alma (inicio das entradas em u(d,12)): entradas de 72 bytes (16 palavras; +60 = quantidade
      de listas, +68 = endereco u64 das listas), listas de 16 bytes (tipo u32, quantos u32, endereco u64 em +8),
      quadro de inicio u16 em +0 e de FIM u16 em +2 de cada evento. Os registros sao CONVERTIDOS pelos CAMPOS;
      nos tipos de janela (0, 4, 11, 21) cada evento gera os 2 registros do Bravos (liga e desliga).
    - .fma _BOSS/_ZAKO do Alma (inicio em u(d,8)): JA' E' o formato do Bravos (entradas de 68 bytes, listas de
      8 bytes tipo u16/quantos u16/endereco u32, tamanhos por tipo = TAM_BRAVOS, medidos pelo espacamento).
      Os registros entram sem conversao.
    Tipos sem tamanho/conversor conhecido ficam de fora de E (o teste relata as contagens brutas)."""
    if u(d, 8) and not u(d, 12):                           # _BOSS/_ZAKO: formato do Bravos, entra direto
        r = []
        for i in range(u(d, 4)):
            e = u(d, 8) + 68 * i; w = list(struct.unpack_from('>17I', d, e)); E = {}
            for j in range(w[15]):
                t, q, o = struct.unpack_from('>HHI', d, w[16] + 8 * j)
                if t in TAM_BRAVOS: E[t] = [d[o + k * TAM_BRAVOS[t]:o + (k + 1) * TAM_BRAVOS[t]] for k in range(q) if o + (k + 1) * TAM_BRAVOS[t] <= len(d)]
            r.append((tuple(w), E))
        return r
    r = []
    for i in range(u(d, 4)):
        e = u(d, 12) + 72 * i
        w = list(struct.unpack_from('>16I', d, e)); p = u(d, e + 68)
        w.append(p if p < 1 << 32 else 0)
        E = {}
        for j in range(u(d, e + 60)):
            a = p + 16 * j
            if a + 16 > len(d): break                    # ultima lista truncada no arquivo (visto num _BOSS dos 9)
            t, q = u(d, a), u(d, a + 4); o = u(d, a + 12)
            if t not in TAM_ALMA: continue               # tipo desconhecido: sem tamanho, fica fora (relatado pelo teste)
            if o + q * TAM_ALMA[t] > len(d): break
            if t in JANELA:
                E[t] = []
                for k in range(q):
                    ra = d[o + k * TAM_ALMA[t]:o + (k + 1) * TAM_ALMA[t]]
                    if len(ra) < TAM_ALMA[t]: continue
                    for liga, qd in ((1, ra[0:2]), (0, ra[2:4])):      # janela: liga no quadro inicio, desliga no fim
                        rb = bytearray(TAM_BRAVOS[t]); rb[2] = liga
                        for ob, oa, tam, conv in CAMPOS[t]:
                            x = ra[oa:oa + tam]
                            rb[ob:ob + tam] = conv(x) if conv else x
                        rb[0:2] = qd[:2] if liga else qd
                        E[t].append(bytes(rb))
                if t == 8: E[t].sort(key=lambda x: (x[:2], x[2]))      # trechos colados: desliga o velho antes de ligar o novo, como no Bravos
            elif t in CAMPOS:
                E[t] = []
                for k in range(q):
                    ra = d[o + k * TAM_ALMA[t]:o + (k + 1) * TAM_ALMA[t]]
                    if len(ra) < TAM_ALMA[t]: continue
                    rb = bytearray(TAM_BRAVOS[t])
                    for ob, oa, tam, conv in CAMPOS[t]:
                        x = ra[oa:oa + tam]
                        rb[ob:ob + tam] = conv(x) if conv else x
                    E[t].append(bytes(rb))
            # tipos sem conversor ficam de fora de E (relatados pelo teste como 'sem conversor')
        r.append((tuple(w), E))
    return r

def fma_tipos_alma(d):
    """-> {tipo: quantidade} dos eventos BRUTOS do .fma do Alma, inclusive os sem conversor (para relatorio).
    Nos _BOSS/_ZAKO (formato do Bravos) os tipos ja' sao lidos com 'HHI'."""
    t = {}
    if u(d, 8) and not u(d, 12):
        for i in range(u(d, 4)):
            e = u(d, 8) + 68 * i; w = struct.unpack_from('>17I', d, e)
            for j in range(w[15]):
                tt, q, o = struct.unpack_from('>HHI', d, w[16] + 8 * j)
                if o + q * TAM_BRAVOS.get(tt, 1 << 30) <= len(d): t[tt] = t.get(tt, 0) + q
        return t
    for i in range(u(d, 4)):
        e = u(d, 12) + 72 * i; p = u(d, e + 68)
        for j in range(u(d, e + 60)):
            a = p + 16 * j
            if a + 16 > len(d): break
            t[u(d, a)] = t.get(u(d, a), 0) + u(d, a + 4)
    return t

def vst_le_alma(d):
    """-> [linhas de 224 bytes no layout do BRAVOS] lidas da .vst do Alma (linhas de 324).
    Campos nao mapeados ficam 0; as bandeiras da vaga (q6, q7 do Bravos) saem 0 por nao terem par no Alma."""
    r = []
    for i in range(u(d, 8)):
        ra = d[16 + 324 * i:16 + 324 * (i + 1)]
        if len(ra) < 324: break
        rb = bytearray(224); rb[0:16] = ra[0:16]
        for ob, oa, tam in CAMPOS_VST: rb[ob:ob + tam] = ra[oa:oa + tam]
        for j in range(VAGA):
            va = VAGA0 + 24 * j
            rb[32 + 16 * j:32 + 16 * j + 2 * VAGA] = ra[va:va + 2 * VAGA]
        r.append(bytes(rb))
    return r

def vpm_le_alma(d):
    """-> [linhas de 128 bytes], identicas ao layout do Bravos (formato igual, confirmado por numero)."""
    return [d[16 + 128 * i:16 + 128 * (i + 1)] for i in range(u(d, 8))]

def emb_le(b):
    """-> [(nome, bytes)] de um EMB do Alma OU do Bravos (mesmo retorno de formatos.emb, com protecao
    extra para ponteiro de nome invalido: nome vira str(i) em vez de levantar)."""
    n, t, nt = u(b, 12), u(b, 24), u(b, 28)
    r = []
    for i in range(n):
        try:
            nome = b[u(b, nt + 4 * i):b.index(b'\0', u(b, nt + 4 * i))].decode('latin1') if nt else str(i)
        except (ValueError, struct.error):
            nome = str(i)
        o = t + 8 * i
        r.append((nome, b[o + u(b, o):][:u(b, o + 4)]))
    return r
