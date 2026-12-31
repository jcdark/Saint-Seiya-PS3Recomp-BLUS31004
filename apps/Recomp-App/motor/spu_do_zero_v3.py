# -*- coding: utf-8 -*-
"""Programas do SPU a partir so' do EBOOT.elf: 9 imagens inteiras e 4 trabalhos soltos, convertidos para C.
  python spu_do_zero_v1.py EBOOT.elf PS3RECOMP SAIDA        cria SAIDA/imagens e SAIDA/spu
Os 4 trabalhos nao tem cabecalho no jogo; estes enderecos e tamanhos foram achados no port (dias 14 e 17)."""
import os, struct, subprocess, sys
TRABALHOS = [(0x0112BB00, 0xFBA0), (0x0113B700, 0x7200), (0x01150000, 0x3E60), (0x01153E80, 0x4600)]
def bloco(b, va, n):
    off, = struct.unpack_from('>Q', b, 0x20); tam, num = struct.unpack_from('>HH', b, 0x36)
    for i in range(num):
        t, _, o, v, _, f, _, _ = struct.unpack_from('>IIQQQQQQ', b, off + i * tam)
        if t == 1 and v <= va and va + n <= v + f: return b[o + va - v:][:n]
    raise SystemExit('endereco %08X fora do programa' % va)
def embrulha(x, sh=0):      # sh: o port guardou o do 0112BB00 com o tamanho do vizinho; a impressao digital inclui este campo
    ident = b'\x7fELF\x01\x02\x01' + bytes(9)
    return ident + struct.pack('>HHIIIIIHHHHHH', 2, 23, 1, 0, 0x34, sh or 0x54 + len(x), 0, 0x34, 0x20, 1, 0x28, 0, 0) + struct.pack('>8I', 1, 0x54, 0, 0, len(x), len(x), 5, 0x100) + x
if __name__ == '__main__':
    elf, rec, out = sys.argv[1:4]; T = os.path.join(rec, 'tools'); im, sp = os.path.join(out, 'imagens'), os.path.join(out, 'spu'); os.makedirs(im); os.makedirs(sp)
    subprocess.run([sys.executable, T + '/extract_spu_images.py', elf, '-o', im], check=True); b = open(elf, 'rb').read()
    for va, n in TRABALHOS: open('%s/job_%08X_%X.elf' % (im, va, n), 'wb').write(embrulha(bloco(b, va, n), 0x7254 if va == 0x0112BB00 else 0))
    subprocess.run([sys.executable, T + '/build_spu_workloads.py', '--images', im, '--lifted', sp, '--out', sp + '/spu_workloads.c', '--title', 'SaintSeiya', '--register-fn', 'port_spu_register_all', '--constructor'], check=True)
