# -*- coding: utf-8 -*-
import bpy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ossos_nomes_v1 import mapa, falta
def limpa():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
def abre(c):
    e = c.lower().rsplit('.', 1)[1]
    if e == 'fbx': bpy.ops.import_scene.fbx(filepath=c)
    elif e in ('glb', 'gltf'): bpy.ops.import_scene.gltf(filepath=c)
    elif e == 'obj': bpy.ops.wm.obj_import(filepath=c)
    elif e == 'bvh': bpy.ops.import_anim.bvh(filepath=c, update_scene_fps=True)
    else: raise SystemExit('formato não aceito: ' + e)
def armadura():
    """-> (armadura com mais ossos reconhecidos, mapa) ou (None, {})"""
    r = [(a, mapa([(b.name, b.parent.name if b.parent else None) for b in a.data.bones])) for a in bpy.data.objects if a.type == 'ARMATURE']
    return max(r, key=lambda x: len(x[1])) if r else (None, {})
