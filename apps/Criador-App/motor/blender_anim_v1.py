# -*- coding: utf-8 -*-
"""blender -b --factory-startup --python-exit-code 1 -P blender_anim_v1.py -- ARQUIVO SAIDA
Cada animação do arquivo -> SAIDA/N.npz, a 60 quadros por segundo: o giro de cada osso em relação ao repouso dele, já nos eixos do jogo."""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_comum_v1 import *
arq, saida = sys.argv[sys.argv.index('--') + 1:]; limpa(); abre(arq); arm, mp = armadura()
if not arm: sys.exit('ERRO: o arquivo não tem esqueleto')
if falta(mp): sys.exit('ERRO: não reconheci estes ossos: %s. Ossos do arquivo: %s' % (', '.join(falta(mp)), ', '.join(b.name for b in arm.data.bones)[:600]))
K = sorted(mp); B = arm.data.bones; de_pe = lambda Q: ((Q @ arm.matrix_world @ B[mp['Barriga']].head_local) - (Q @ arm.matrix_world @ B[mp['LLeg2']].head_local)).z      # BVH pode vir com qualquer eixo para cima
Q = max((Matrix.Rotation(math.radians(g), 4, 'X') for g in (0, 90, -90)), key=de_pe); Aw = Q @ arm.matrix_world; rep = {k: Aw @ B[mp[k]].matrix_local for k in K}; p0 = {k: rep[k].translation.copy() for k in K}
lr = p0['LLeg1'] - p0['RLeg1']; F = Matrix.Rotation(-math.atan2(lr.y, lr.x), 3, 'Z'); G = Matrix(((1, 0, 0), (0, 0, 1), (0, 1, 0)))      # de frente para o jogo; z para cima e mão direita -> y para cima e mão esquerda
if (p0['Barriga'] - p0['LLeg2']).z <= 0: sys.exit('ERRO: o esqueleto está deitado; exporte com o eixo certo')
# sem a malha, o FBX guarda como repouso a pose em que foi salvo; o repouso certo tem os joelhos esticados e os dois lados iguais
for l in 'LR':
    if l + 'Pe' in p0 and (p0[l + 'Leg2'] - p0[l + 'Leg1']).angle(p0[l + 'Pe'] - p0[l + 'Leg2']) > .6: sys.exit('ERRO: o arquivo não guarda a pose de repouso (T ou A). Exporte de novo COM a malha do personagem ("With Skin" no Mixamo).')
if abs((p0['LArm2'] - p0['LArm1']).normalized().z - (p0['RArm2'] - p0['RArm1']).normalized().z) > .35: sys.exit('ERRO: o arquivo não guarda a pose de repouso (T ou A). Exporte de novo COM a malha do personagem ("With Skin" no Mixamo).')
rot = lambda m: m.to_quaternion().to_matrix(); leva = lambda v: G @ (F @ v)
chao = min((Aw @ b.head_local).z for b in B); chao = min(chao, min((Aw @ B[mp[k]].tail_local).z for k in K if k[1:] in ('Pe', 'Dedao'))) if any(k[1:] in ('Pe', 'Dedao') for k in K) else chao
sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; ad = arm.animation_data or arm.animation_data_create(); atual = ad.action; acoes = [a for a in bpy.data.actions if a.frame_range[1] - a.frame_range[0] >= 1] or sys.exit('ERRO: o arquivo não tem animação')
for t in ad.nla_tracks: t.mute = True
lista = []
for a in acoes:
    ad.action = a
    if getattr(a, 'slots', None) and ad.action_slot is None:
        s = [x for x in a.slots if x.target_id_type in ('OBJECT', 'UNSPECIFIED')]
        if not s: continue
        ad.action_slot = s[0]
    f0, f1 = a.frame_range; n = min(1800, int(round((f1 - f0) / fps * 60)) + 1); D = np.empty((n, len(K), 3, 3), 'f4'); H = np.empty((n, 3), 'f4')
    for q in range(n):
        f = min(f1, f0 + q * fps / 60); sc.frame_set(int(f // 1), subframe=f % 1); W = Q @ arm.matrix_world
        for j, k in enumerate(K):
            m = W @ arm.pose.bones[mp[k]].matrix; d = F @ (rot(m) @ rot(rep[k]).transposed()) @ F.transposed(); D[q, j] = G @ d @ G
            if k == 'Quadril': x = leva(m.translation - Vector((0, 0, chao))); H[q] = x
    if np.ptp(D, 0).max() < 1e-3 and np.ptp(H, 0).max() < 1e-4: continue      # ação de outro objeto ou parada
    np.savez_compressed(os.path.join(saida, '%d.npz' % len(lista)), D=D, H=H, K=np.array(K), P0=np.array([leva(p0[k] - Vector((0, 0, chao))) for k in K], 'f4')); lista.append(dict(n=len(lista), nome=a.name.split('|')[-1] if a.name.split('|')[-1].lower() not in ('baselayer', 'base layer') else a.name.split('|')[-2 if a.name.count('|') else -1], quadros=n - 1))
if not lista: sys.exit('ERRO: nenhuma animação mexe neste esqueleto')
solto = arq.lower().endswith('.fbx') and not any(o.type == 'MESH' for o in bpy.data.objects)
for x in lista: x['aviso'] = 'Este FBX veio sem a malha. Se o movimento sair torto, exporte de novo com a malha do personagem.' if solto else ''
json.dump(lista, open(os.path.join(saida, 'lista.json'), 'w')); print('ANIMACOES PRONTAS', lista)
