# Compila o port para Switch. Uso: python constroi_v1.py lift|spu|runtime|tudo [-jN] [filtro]
# So recompila o que mudou (data do fonte e dos .h das pastas fontes/). Erros em build/obj/<nome>.log
import sys,os,re,json,subprocess,glob,time
from concurrent.futures import ThreadPoolExecutor
SW=os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\','/'); RAIZ=os.path.dirname(SW).replace('\\','/')
LIFT=os.environ.get('LIFT_DIR',RAIZ+'/Port/lift'); R=SW+'/fontes/ps3recomp'; NX=SW+'/fontes/nx'; O=SW+'/build/obj'
DKP='C:/devkitPro'; DKA=DKP+'/devkitA64'; ALVO=DKA+'/aarch64-none-elf/include'
CPPV=sorted(os.listdir(ALVO+'/c++'))[-1]
GCC=DKA+'/bin/aarch64-none-elf-gcc.exe'; CLANG='C:/Program Files/LLVM/bin/clang.exe'
INC=['-I'+NX+'/include']+['-I'+R+x for x in ('/include','/runtime/ppu','/runtime/spu','/runtime/memory','/runtime/syscalls','/runtime/platform','/libs/video','/libs','/libs/filesystem','/libs/system','/libs/codec','/libs/audio','/libs/input','/libs/network','/libs/spurs','/libs/sync','/libs/font','/libs/misc','/runtime','/game','/third_party/at3_standalone')]
BASE=['-D__SWITCH__','-D_POSIX_TIMEOUTS','-D_POSIX_SEMAPHORES','-D_POSIX_REALTIME_SIGNALS','-D_GNU_SOURCE','-fPIE','-march=armv8-a+crc+crypto','-mtune=cortex-a57','-fno-strict-aliasing','-fwrapv','-ffp-contract=off','-w','-c','-I'+LIFT]+INC
LIB=['-I'+DKP+'/libnx/include','-I'+DKP+'/portlibs/switch/include','-I'+DKP+'/portlibs/switch/include/SDL2']
def linha(f):
    cpp=f.endswith('.cpp'); std='-std=gnu++20' if cpp else '-std=gnu17'
    if '/lift/' in f or f.endswith('spu_dispatch_mt.c'):
        m=re.search(r'ppu_recomp_(\d+)\.cpp$',f); opt=os.environ.get('NX_OPT','-Os') if m and int(m[1])<=12 else '-Oz' if m or '/spu' not in f and '/lift/ppu' in f else '-O2'      # 000 a 012 = codigo que roda; o resto quase nao executa
        c=[CLANG,'--target=aarch64-none-elf','-ftls-model=local-exec',opt,std]+(['-x','c++','-fno-exceptions','-nostdinc++','-isystem',ALVO+'/c++/'+CPPV,'-isystem',ALVO+'/c++/'+CPPV+'/aarch64-none-elf'] if cpp else [])+['-isystem',ALVO]+BASE+LIB
        if '/spu' in f: c+=['-DSPU_USE_DISPATCH_MT']
        if m: c+=['-I'+SW+'/build/gerado','-fno-math-errno']; c=[x for x in c if x!='-I'+LIFT]
        return c
    tp='-mtp=el0' if f.endswith('ppu_loader.cpp') else '-mtp=soft'      # caminho quente: TPIDR_EL0 direto (nx_host.c liga_tp poe o mesmo valor)
    return [GCC,tp,'-O2',std]+([] if f.endswith('.S') else ['-include','nx_pre.h'])+(['-x','c++'] if cpp else [])+BASE+LIB
def fontes(g):
    L=json.load(open(SW+'/build/prova/fontes_pc.json')); r=[]
    for s in L:
        if s.startswith('Port/lift/'): s2=LIFT+s[9:]; k='spu' if '/spu/' in s else 'lift'
        elif s.endswith('ppu_hle_nids.cpp'): s2=RAIZ+'/'+s; k='runtime'
        else: s2=R+s[len('Port/ps3recomp-port'):]; k='spu' if s.endswith('spu_dispatch_mt.c') else 'runtime'
        if s.endswith(('rsx_d3d12_backend.c',)): continue
        if g in (k,'tudo'): r.append(s2)
    if g in('runtime','tudo'): r.append(NX+'/lift/nx_mem.c')
    if g in('runtime','tudo'): r+=[x.replace('\\','/') for x in glob.glob(NX+'/*.c')+glob.glob(NX+'/*.S')+glob.glob(NX+'/*.cpp')]+[R+'/runtime/spu/spu_dma.c'][:0]
    return r
def obj(f):
    for p in (LIFT,R,NX,RAIZ):
        if f.startswith(p+'/'): return O+'/'+f[len(p)+1:].replace('/','__')+'.o'
def cabecalho():
    # ppu_recomp.h do lift com os acessos a' memoria trocados pelos do Switch (fontes/nx/lift/nx_mem.h)
    s=open(LIFT+'/ppu_recomp.h',encoding='latin-1',newline='').read(); i=s.index('/* Inline guest-load fast paths.'); j=s.index('#ifndef PPU_NO_INLINE_LOADS')
    n=s[:i]+'#include "'+NX+'/lift/nx_mem.h"\n'+s[j:]; p=SW+'/build/gerado/ppu_recomp.h'; os.makedirs(os.path.dirname(p),exist_ok=True)
    if not os.path.exists(p) or open(p,encoding='latin-1',newline='').read()!=n: open(p,'w',encoding='latin-1',newline='').write(n)
def faz(f):
    o=obj(f); t=time.time(); ent=None; a=f
    if '/ppu_recomp_' in f: ent=open(f,'rb').read(); a='-'    # pela entrada padrao: assim vale o ppu_recomp.h de build/gerado
    cmd=linha(f)+['-MMD','-MF',o+'.d',a,'-o',o+'.tmp']
    p=subprocess.run(cmd,capture_output=True,input=ent); p.stderr=p.stderr.decode('utf8','replace')
    if p.returncode: open(o+'.log','w',encoding='utf8').write(p.stderr); return f,False,time.time()-t,p.stderr
    os.replace(o+'.tmp',o)
    if os.path.exists(o+'.log'): os.remove(o+'.log')
    return f,True,time.time()-t,''
def velho(f):
    o=obj(f)
    if not os.path.exists(o): return True
    m=os.path.getmtime(o)
    if os.path.getmtime(f)>m: return True
    if '/lift/ppu' in f: return False
    try: d=open(o+'.d',errors='replace').read()
    except OSError: return True
    import re
    for h in re.split(r'(?<!\\)\s+',d.replace('\\\n',' '))[1:]:
        h=h.replace('\\ ',' ').strip()
        if h and SW in h.replace('\\','/') and os.path.exists(h) and os.path.getmtime(h)>m: return True
    return False
if __name__=='__main__':
    g=sys.argv[1]; j=int(next((a[2:] for a in sys.argv if a.startswith('-j')),16)); filt=[a for a in sys.argv[2:] if not a.startswith('-')]
    L=[f for f in fontes(g) if (not filt or any(x in f for x in filt)) and velho(f)]; L.sort(key=os.path.getsize,reverse=True)
    if any('/ppu_recomp_' in f for f in L): cabecalho()
    print(len(L),'para compilar',flush=True); ruim=[]; t0=time.time()
    with ThreadPoolExecutor(j) as ex:
        for f,ok,t,e in ex.map(faz,L):
            if not ok: ruim.append((f,e))
            elif g=='lift': print('ok %s %.0fs'%(os.path.basename(f),t),flush=True)
    for f,e in ruim:
        er=[x for x in e.splitlines() if 'error' in x or 'undefined' in x]; print('FALHOU',f.split('/Switch/')[-1],len(er)); print('\n'.join('   '+x.split('/fontes/')[-1][:230] for x in er[:4]))
    print('falhas',len(ruim),'tempo %.0fs'%(time.time()-t0)); sys.exit(bool(ruim))
