# v2 + acesso a' memoria por fontes/nx/lift/nx_mem_asm.h, para o compilador guardar os registradores do jogo entre acessos.
# (a v3 tentou o mesmo com __restrict: sem efeito.) Uso: constroi_rapido_v4.py OPT -jN 001 005 ...  -> build/obj_rapido4. NX_ARQ=pasta: outra saida
import sys,os,re,time,subprocess; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
os.environ['NX_OPT']=sys.argv[1]
import constroi_v2 as V2, constroi_v1 as C; from concurrent.futures import ThreadPoolExecutor
D=os.environ.get('NX_ARQ',C.SW+'/build/obj_rapido4'); os.makedirs(D,exist_ok=True)
A=rb'\{ uint64_t ea = (.{1,60}?); uint32_t sh = \(uint32_t\)\(ea & 0xF\); uint8_t\* m = vm_base \+ \(uint32_t\)\(ea & ~0xFULL\); uint8_t\* d = \(uint8_t\*\)&ctx->vr\[(\d+)\]; for \(int i = 0; i < 16; i\+\+\) d\[i\] = '
LX=re.compile(A+rb'\(sh \+ \(uint32_t\)i < 16\) \? m\[sh \+ i\] : 0; \}'); RX=re.compile(A+rb'\(\(uint32_t\)i >= 16u - sh\) \? m\[i - \(int\)\(16u - sh\)\] : 0; \}')
def troca(s):
    s,a=LX.subn(rb'nx_lvlx(&ctx->vr[\2], \1);',s); s,b=RX.subn(rb'nx_lvrx(&ctx->vr[\2], \1);',s); L=s.split(b'\n'); c=0
    for i,l in enumerate(L):       # o que sobrou de acesso em C comum: cercado
        if b'vm_base' in l and not l.lstrip().startswith((b'extern',b'#',b'//',b'/*')): L[i]=b'NX_BAR; '+l.rstrip(b'\r')+b' NX_BAR;'; c+=1
    return b'\n'.join(L),(a,b),c
def faz(f):
    t=time.time(); s=open(f,'rb').read(); o=D+'/'+os.path.basename(f)+'.o'
    if f.endswith('ppu_recomp_001.cpp'):
        for a,b,n in V2.TROCA: assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
    s=re.sub(rb'(?m)^extern "C" uint8_t\* vm_base;',b'',s); n=m=0
    s,n,m=troca(s)
    p=subprocess.run(C.linha(C.LIFT+'/'+os.path.basename(f))+['-DNX_VMX_EMBUTE','-DNX_BASE_FIXA','-DNX_ASM','-ffunction-sections','-MMD','-MF',o+'.d','-','-o',o+'.tmp'],capture_output=True,input=s)
    if p.returncode: return f,'FALHOU '+p.stderr.decode('utf8','replace')[:1500],time.time()-t
    os.replace(o+'.tmp',o); return f,'ok, lvlx/lvrx %s, cercados %d'%(n,m),time.time()-t
# 000 e 001 vem de build/lift_75x44: a versao que o Switch ja' usava
if __name__=='__main__':
    C.cabecalho()
    with ThreadPoolExecutor(int(sys.argv[2][2:])) as ex:
        for f,r,t in ex.map(faz,[next(x for x in (C.SW+f'/build/lift_75x44/ppu_recomp_{n}.cpp',C.LIFT+f'/ppu_recomp_{n}.cpp') if os.path.exists(x)) for n in sys.argv[3:]]): print(os.path.basename(f),r,'%.0fs'%t,flush=True)
