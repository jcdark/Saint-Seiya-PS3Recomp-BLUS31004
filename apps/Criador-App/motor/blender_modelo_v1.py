# -*- coding: utf-8 -*-
"""blender -b --factory-startup --python-exit-code 1 -P blender_modelo_v1.py -- ARQUIVO SAIDA TRIANGULOS
Junta as malhas numa só, reduz se passar de TRIANGULOS e passa cor e metal para um mapa único. Grava SAIDA/bruto.npz (V T uv; y para cima, frente +z, altura 1), textura.png, metal.png e juntas.json."""
import bpy, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_comum_v1 import *
arq, saida, alvo = sys.argv[sys.argv.index('--') + 1:]; alvo = int(alvo); limpa(); abre(arq); pasta = os.path.dirname(arq)
arm, mp = armadura(); J = {}
if arm: arm.data.pose_position = 'REST'; bpy.context.view_layer.update(); J = {k: list(arm.matrix_world @ arm.data.bones[v].head_local) for k, v in mp.items()}
ob = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons)]
sys.exit('ERRO: o arquivo não tem malha') if not ob else None
bpy.ops.object.select_all(action='DESELECT')
for o in ob:
    o.hide_set(False); o.hide_viewport = False; m = o.matrix_world.copy(); o.modifiers.clear(); o.parent = None; o.matrix_world = m; o.data = o.data.copy(); o.select_set(True)
    if o.data.shape_keys: o.shape_key_clear()
bpy.context.view_layer.objects.active = ob[0]; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in ob:                                               # a união só junta mapas de mesmo nome
    if o.data.uv_layers: o.data.uv_layers.active.name = 'uv'
if len(ob) > 1: bpy.ops.object.join()
alto = bpy.context.view_layer.objects.active

# textura solta ao lado do modelo, quando o arquivo não aponta para nenhuma
def solta(*pal):
    f = [x for x in sorted(os.listdir(pasta)) if x.lower().endswith(('.png', '.jpg', '.jpeg', '.tga', '.webp'))]
    r = [x for x in f if any(p in x.lower() for p in pal)]; return os.path.join(pasta, r[0]) if r else (os.path.join(pasta, f[0]) if len(f) == 1 and 'color' in pal else None)
def entrada(m, nome):
    """-> ('imagem', nó, saída) ou ('valor', v) do material"""
    if not m or not m.node_tree: return 'valor', (list(m.diffuse_color[:3]) if nome == 'Base Color' and m else 0.)
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not p: return 'valor', [.6, .6, .6] if nome == 'Base Color' else 0.
    i = p.inputs[nome]; return ('ligado', i.links[0].from_socket) if i.is_linked else ('valor', list(i.default_value)[:3] if nome == 'Base Color' else i.default_value)
if not alto.data.materials: alto.data.materials.append(bpy.data.materials.new('m'))
mats = [m for m in alto.data.materials if m]
tem_img = lambda nome: any(entrada(m, nome)[0] == 'ligado' for m in mats)
avulsa = {'Base Color': None if tem_img('Base Color') else solta('basecolor', 'base_color', 'albedo', 'diffuse', 'color', 'texture_0', 'texture'), 'Metallic': None if tem_img('Metallic') else solta('metallic', 'metalness')}

baixo = alto.copy(); baixo.data = alto.data.copy(); bpy.context.collection.objects.link(baixo)
def so(o): bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
so(baixo); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=max(alto.dimensions) * 1e-5); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.object.mode_set(mode='OBJECT'); n0 = len(baixo.data.polygons)
if n0 > alvo: d = baixo.modifiers.new('d', 'DECIMATE'); d.ratio = alvo / n0; d.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d')
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.002); bpy.ops.object.mode_set(mode='OBJECT')
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.device = 'CPU'; h = max(alto.dimensions); tem = {}
for nome, f, esp in (('Base Color', 'textura', 'sRGB'), ('Metallic', 'metal', 'Non-Color')):
    novo = bpy.data.images.new(f, 2048, 2048, alpha=False); novo.colorspace_settings.name = esp; velhos = []
    tem[f] = bool(avulsa[nome]) or tem_img(nome)
    if nome == 'Metallic' and not tem[f] and not any(entrada(m, nome)[1] > .5 for m in mats): continue
    for k, m in enumerate(list(alto.data.materials)):       # a cor pura do material vira luz própria, e a luz é gravada no mapa novo
        if m is None: m = bpy.data.materials.new('v'); alto.data.materials[k] = m
        if not m.node_tree: m.use_nodes = True
        t = m.node_tree; e = t.nodes.new('ShaderNodeEmission'); s = t.nodes.new('ShaderNodeOutputMaterial'); q, v = entrada(m, nome); velhos.append((t, e, s))
        if avulsa[nome]: i = t.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(avulsa[nome], check_existing=True); i.image.colorspace_settings.name = esp; t.links.new(i.outputs[0], e.inputs[0])
        elif q == 'ligado': t.links.new(v, e.inputs[0])
        else: e.inputs[0].default_value = (*v, 1) if nome == 'Base Color' else (v, v, v, 1)
        t.links.new(e.outputs[0], s.inputs[0]); s.is_active_output = True
        for x in t.nodes:
            if x.type == 'OUTPUT_MATERIAL' and x != s: x.is_active_output = False
    mb = bpy.data.materials.new('b' + f); mb.use_nodes = True; i = mb.node_tree.nodes.new('ShaderNodeTexImage'); i.image = novo; mb.node_tree.nodes.active = i; baixo.data.materials.clear(); baixo.data.materials.append(mb)
    for p in baixo.data.polygons: p.material_index = 0
    so(baixo); alto.select_set(True); bpy.ops.object.bake(type='EMIT', use_selected_to_active=True, cage_extrusion=h * .004, max_ray_distance=h * .012, margin=8)
    novo.filepath_raw = os.path.join(saida, f + '.png'); novo.file_format = 'PNG'; novo.save()
    for t, e, s in velhos: t.nodes.remove(e); t.nodes.remove(s)
me = baixo.data; V = np.empty(len(me.vertices) * 3, 'f4'); me.vertices.foreach_get('co', V); nl = len(me.loops); I = np.empty(nl, 'i4'); me.loops.foreach_get('vertex_index', I); assert nl == 3 * len(me.polygons); uv = np.empty(nl * 2, 'f4'); me.uv_layers.active.data.foreach_get('uv', uv)
y = lambda a: np.asarray(a, float).reshape(-1, 3)[:, [0, 2, 1]] * [1, 1, -1]      # z para cima -> y para cima
V = y(V); lo, hi = V.min(0), V.max(0); e = hi[1] - lo[1]; c = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
V = (V - c) / e; J = {k: (y(v)[0] - c) / e for k, v in J.items()}
if 'LLeg1' in J and 'RLeg1' in J:                          # de frente: a perna esquerda fica em +x
    d = J['LLeg1'] - J['RLeg1']; a = np.arctan2(d[2], d[0]); g = lambda p: np.stack([p[..., 0] * np.cos(a) + p[..., 2] * np.sin(a), p[..., 1], -p[..., 0] * np.sin(a) + p[..., 2] * np.cos(a)], -1); meio = (J['LLeg1'] + J['RLeg1']) / 2 * [1, 0, 1]; V = g(V - meio); J = {k: g(v - meio) for k, v in J.items()}
np.savez_compressed(os.path.join(saida, 'bruto.npz'), V=V, T=I.reshape(-1, 3), uv=(uv.reshape(-1, 2) * [1, -1] + [0, 1]).reshape(-1, 3, 2))
json.dump(dict(ossos={k: v.tolist() for k, v in J.items()}, triangulos_antes=n0, triangulos=len(me.polygons), cor=tem['textura'], metal=tem['metal']), open(os.path.join(saida, 'juntas.json'), 'w'))
print('MODELO PRONTO', n0, len(me.polygons))
