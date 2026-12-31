# -*- coding: utf-8 -*-
"""Abre o EBOOT.BIN com o RPCS3, sem janela. python abre_eboot_v1.py RPCS3.exe EBOOT.BIN SAIDA.elf
O RPCS3 grava o .elf ao lado do .BIN e pode ficar aberto depois; por isso o fim e' o arquivo certo aparecer, nao o programa fechar."""
import hashlib, os, shutil, subprocess, sys, tempfile, time
SHA = '2e9e9e15009ae7acd9cced4934b2d427fff7abba23b89917f9aeac3fed6a0880'          # EBOOT.elf que as correcoes esperam
def abre(rpcs3, bin_, elf, limite=120):
    rpcs3 = os.path.abspath(rpcs3)
    if os.path.exists(elf):
        raise FileExistsError(elf)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(elf))) as t:
        shutil.copyfile(bin_, t + '/EBOOT.BIN')
        p = subprocess.Popen([rpcs3, '--headless', '--decrypt', t + '/EBOOT.BIN'], cwd=t, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000)
        t0, ok = time.time(), False
        try:
            while time.time() - t0 < limite and not ok:
                fim = p.poll() is not None
                for f in os.listdir(t):
                    if f.lower().endswith('.elf'):
                        try:
                            b = open(os.path.join(t, f), 'rb').read()
                        except OSError:
                            continue
                        if hashlib.sha256(b).hexdigest() == SHA:
                            open(elf + '.parcial', 'wb').write(b); os.replace(elf + '.parcial', elf); ok = True
                if fim:
                    break
                time.sleep(.3)
        finally:
            vivo = p.poll() is None
            if vivo:
                p.kill()
            s = p.communicate()[0].decode('utf8', 'replace')
        if not ok:
            raise RuntimeError('O RPCS3 nao abriu o EBOOT.BIN: %s %s' % (os.listdir(t), s[-600:]))
        return round(time.time() - t0, 1), vivo, s[-300:]
if __name__ == '__main__':
    print(*abre(*sys.argv[1:4]))
