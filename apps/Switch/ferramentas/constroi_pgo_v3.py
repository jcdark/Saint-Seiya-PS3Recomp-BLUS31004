# v3: as leituras e gravacoes na memoria do jogo sao asm volatile; o clang supoe que asm volatile mexe em QUALQUER memoria (o gcc nao) e por isso relia e
# regravava os registradores do jogo (ctx) a cada acesso: 48% do tempo do nucleo principal no console. O clang nao aceita esse detalhe no C, entao a
# compilacao vira duas partes: C -> IR sem otimizar | marca os asm sem "memory" como "so' memoria inacessivel" | IR -> objeto, com o mesmo perfil.
# A ordem entre os asm continua garantida; chamadas e NX_BAR continuam barrando tudo. Uso igual ao da v2 (padrao build/obj_pgo_usa_v3).
import sys,os,subprocess,re,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('NX_ARQ',os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\','/')+'/build/obj_pgo_usa_v3')
import constroi_pgo_v2 as P; C,V=P.C,P.V; from concurrent.futures import ThreadPoolExecutor
SED=r'/asm sideeffect/{/~\{memory\}/!s/\) #[0-9]+(,|$)/) #9999\1/}'+'\n'+r'$a attributes #9999 = { nounwind memory(inaccessiblemem: readwrite) }'
def run(cmd,**k):      # substitui subprocess.run so' na chamada do compilador
    ent=k['input']; o=cmd[cmd.index('-o')+1]; i=cmd.index('-o'); cmd=cmd[:i]+cmd[i+2:]; cmd=[x for x in cmd if x!='-c']
    e=open(o+'.err','wb'); a=subprocess.Popen(cmd+['-S','-emit-llvm','-Xclang','-disable-llvm-passes','-o','-'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=e)
    s=subprocess.Popen(['C:/Program Files/Git/usr/bin/sed.exe','-E',SED],stdin=a.stdout,stdout=subprocess.PIPE,stderr=e)
    b=[]; pula=False
    for x in cmd:
        if pula: pula=False; continue
        if x in('-isystem','-x','-I','-D','-MF','-include'): pula=True; continue
        if x=='-' or x.startswith(('-I','-D','-std','-nostdinc','-MMD')): continue
        b.append(x)
    c=subprocess.Popen(b+['-c','-x','ir','-','-o',o],stdin=s.stdout,stderr=e); a.stdout.close(); s.stdout.close()
    a.stdin.write(ent); a.stdin.close(); r=[a.wait(),s.wait(),c.wait()]; e.close(); t=open(o+'.err','rb').read(); os.remove(o+'.err')
    class Z: returncode=max(map(abs,r)); stderr=t or str(r).encode()
    return Z
class Sub:
    def __getattr__(self,n): return getattr(subprocess,n)
sub=Sub(); sub.run=run
import constroi_rapido_v4 as R4; R4.subprocess=sub
if __name__=='__main__':
    C.cabecalho(); P.S.LEI=V.leitores()
    with ThreadPoolExecutor(int(P.a[0][2:])) as ex: ok=all(list(ex.map(P.um,P.a[1:])))
    print('fim',P.modo,'ok' if ok else 'FALHOU',flush=True); sys.exit(not ok)
