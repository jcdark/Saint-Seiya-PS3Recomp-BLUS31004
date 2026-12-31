"""O gravador de física refaz, byte a byte, os arquivos .2ry dos lutadores do jogo: python testa_2ry_v1.py"""
import biblioteca_v2 as L, partes_v1 as P
n = 0
for f in L.DISCO.f:
    if not f.endswith('.2ry') or len(b := L.DISCO.le(f)) < 100: continue
    r = P.grava_2ry(P.le_2ry(b)); n += 1
    if r != b: i = next((i for i in range(min(len(r), len(b))) if r[i] != b[i]), -1); print('DIFERE', f, len(b), len(r), hex(i), b[max(0, i - 4):i + 12].hex(), r[max(0, i - 4):i + 12].hex())
    else: n += 1000
print(n // 1000, 'iguais de', n % 1000); assert n // 1000 == n % 1000 > 50; print('FÍSICA PASSOU')
