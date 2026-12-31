# -*- coding: utf-8 -*-
"""Nome de osso de qualquer origem (Meshy, Mixamo, Unreal, 3ds Max Biped, VRM, BVH) -> nome comum. Usado dentro e fora do Blender."""
import re
PULA = re.compile(r'twist|roll|ik|ctrl|pole|nub|end$|_end|helper|target|socket|weapon|breast|eye|jaw', re.I)
DEDOS = {'thumb': 'Thumb', 'index': 'Index', 'middle': 'Middle', 'ring': 'Ring', 'pinky': 'Pinky', 'little': 'Pinky'}
PARTES = (('Clav', r'clavicle|collar|shoulder'), ('Arm2', r'fore_?arm|lower_?arm|elbow'), ('Mao', r'hand|wrist'), ('Arm1', r'up(per)?_?arm|arm'),
          ('Leg1', r'up(per)?_?leg|thigh|hip'), ('Pe', r'foot|ankle'), ('Dedao', r'toe|ball'), ('Leg2', r'low(er)?_?leg|calf|shin|knee|leg'))

def lado(n):
    if re.search(r'left', n, re.I): return 'L', re.sub('left', '', n, flags=re.I)
    if re.search(r'right', n, re.I): return 'R', re.sub('right', '', n, flags=re.I)
    m = re.search(r'(^|[_\-. ])([lr])([_\-. ]|$)', n, re.I)
    if m: return m[2].upper(), n[:m.start()] + '_' + n[m.end():]
    m = re.match(r'([lr])(?=[A-Z])', n); return (m[1].upper(), n[1:]) if m else ('', n)

def mapa(ossos):
    """ossos: [(nome, pai ou None)] em ordem de pai para filho -> {nome comum: nome do arquivo}"""
    r, coluna = {}, []
    for nome, _ in ossos:
        n = re.sub(r'^(bip\d*|j_bip|def|cc_base|character\d*)[_\-. ]*', '', nome.split(':')[-1].split('|')[-1], flags=re.I); l, n = lado(n)
        if PULA.search(n): continue
        if l:
            d = next((v for k, v in DEDOS.items() if k in n.lower()), None)
            if d:
                if re.search('toe|foot', n, re.I): continue
                m = re.search(r'(\d+)\D*$', n); i = int(m[1]) if m else 1
                if 1 <= i <= 3: r.setdefault('%s%s%d' % (l, d, i), nome)
                continue
            k = next((k for k, p in PARTES if re.search(p, n, re.I)), None)
            if k == 'Clav' and re.search('shoulder', n, re.I) and l + 'Clav' in r: k = 'Arm1'      # BVH com Collar: Shoulder é o braço
            if k: r.setdefault(l + k, nome)
        elif re.search(r'hips?|pelvis', n, re.I): r.setdefault('Quadril', nome)
        elif re.search(r'spine|chest|torso|abdomen', n, re.I): coluna.append(nome)
        elif re.search(r'neck', n, re.I): r.setdefault('Pescoco', nome)
        elif re.search(r'^\W*head', n, re.I): r.setdefault('Cabeca', nome)
    for l in 'LR':
        if l + 'Arm1' not in r and l + 'Clav' in r: r[l + 'Arm1'] = r.pop(l + 'Clav')
    if coluna: r['Barriga'] = coluna[0]
    if len(coluna) > 1: r['Peito'] = coluna[-1]
    return r
PRECISA = ['Quadril', 'Barriga'] + [l + k for l in 'LR' for k in ('Arm1', 'Arm2', 'Leg1', 'Leg2')]
def falta(m): return [k for k in PRECISA if k not in m]

if __name__ == '__main__':                                 # conferência
    lin = lambda s: [(x, None) for x in s.split()]
    mix = mapa(lin('mixamorig:Hips mixamorig:Spine mixamorig:Spine1 mixamorig:Spine2 mixamorig:Neck mixamorig:Head mixamorig:HeadTop_End mixamorig:LeftShoulder mixamorig:LeftArm mixamorig:LeftForeArm mixamorig:LeftHand mixamorig:LeftHandIndex1 mixamorig:LeftUpLeg mixamorig:LeftLeg mixamorig:LeftFoot mixamorig:LeftToeBase mixamorig:RightArm mixamorig:RightForeArm mixamorig:RightUpLeg mixamorig:RightLeg'))
    assert not falta(mix) and mix['LArm1'].endswith('LeftArm') and mix['LLeg2'].endswith('LeftLeg') and mix['Peito'].endswith('Spine2') and mix['LIndex1'].endswith('Index1') and mix['LClav'].endswith('LeftShoulder'), mix
    ue = mapa(lin('pelvis spine_01 spine_02 spine_03 clavicle_l upperarm_l upperarm_twist_01_l lowerarm_l hand_l index_01_l thigh_l calf_l foot_l ball_l upperarm_r lowerarm_r thigh_r calf_r neck_01 head'))
    assert not falta(ue) and ue['LDedao'] == 'ball_l' and ue['LIndex1'] == 'index_01_l', ue
    bvh = mapa(lin('Hips Chest LeftCollar LeftShoulder LeftElbow LeftWrist RightCollar RightShoulder RightElbow RightWrist LeftHip LeftKnee LeftAnkle RightHip RightKnee RightAnkle Neck Head'))
    assert not falta(bvh) and bvh['LArm1'] == 'LeftShoulder' and bvh['LMao'] == 'LeftWrist' and bvh['LLeg1'] == 'LeftHip', bvh
    bip = mapa([(x, None) for x in ('Bip01 Pelvis', 'Bip01 Spine', 'Bip01 Spine1', 'Bip01 L Clavicle', 'Bip01 L UpperArm', 'Bip01 L Forearm', 'Bip01 L Hand', 'Bip01 L Thigh', 'Bip01 L Calf', 'Bip01 L Foot', 'Bip01 R UpperArm', 'Bip01 R Forearm', 'Bip01 R Thigh', 'Bip01 R Calf')])
    assert not falta(bip) and bip['LArm1'] == 'Bip01 L UpperArm', bip
    print('PASSOU')
