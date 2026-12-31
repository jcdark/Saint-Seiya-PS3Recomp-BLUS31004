# Compila referencias/deko3d_nx (scarletnx + consertos do deko3d-ex) em bibliotecas/deko3d_nx, sem tocar no pacote instalado.
# Uso: python constroi_deko3d_v1.py     (precisa de build/dekotools_v1/dekodef.exe e dekomme.exe)
import os,subprocess,glob,sys
from concurrent.futures import ThreadPoolExecutor
SW=os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\','/'); F=SW+'/referencias/deko3d_nx'; B=SW+'/build/deko3d_nx'; S=SW+'/bibliotecas/deko3d_nx'; T=SW+'/build/dekotools_v1/'
DKP='C:/devkitPro'; G=DKP+'/devkitA64/bin/aarch64-none-elf-'
os.makedirs(B+'/h',exist_ok=True); os.makedirs(S+'/lib',exist_ok=True)
M=F+'/source/maxwell/'
for d in glob.glob(M+'*.def'):
    n=os.path.basename(d)[:-4]; c=[T+'dekodef.exe','-h',B+f'/h/{n}.h']+(['-m',B+f'/h/{n}.mme'] if n.endswith('_3d') else [])+[d]; subprocess.check_call(c)
subprocess.check_call([T+'dekomme.exe','-o',B+'/h/mme_macros.h',B+'/h/engine_3d.mme']+sorted(glob.glob(M+'*.mme')))
C=['-g','-Wall','-ffunction-sections','-fdata-sections',f'-fmacro-prefix-map={F}/source/=','-march=armv8-a','-mtune=cortex-a57','-mtp=soft','-fPIC','-ftls-model=local-exec','-I'+F+'/include','-I'+DKP+'/libnx/include','-I'+B+'/h','-I'+F+'/source','-I'+M,'-D__SWITCH__','-D__DK_INTERNAL__','-fno-rtti','-fno-exceptions','-std=gnu++17','-O2']
E='-fpredictive-commoning -fgcse-after-reload -ftree-loop-distribution -ftree-loop-distribute-patterns -ftree-vectorize -floop-interchange -fsplit-paths -fvect-cost-model=cheap -ftree-partial-pre'.split()
src=glob.glob(F+'/source/*.cpp')+glob.glob(M+'*.cpp'); ruim=0
def faz(a):
    f,d=a; o=B+('/debug/' if d else '/release/')+os.path.basename(f)[:-4]+'.o'; os.makedirs(os.path.dirname(o),exist_ok=True)
    p=subprocess.run([G+'g++.exe']+C+(['-DDEBUG=1'] if d else ['-DNDEBUG=1']+E)+['-c',f,'-o',o],capture_output=True,text=True); return o,d,p.returncode,p.stderr
with ThreadPoolExecutor(6) as ex: R=list(ex.map(faz,[(f,d) for d in (0,1) for f in src]))
for o,d,r,e in R:
    if e.strip(): print(os.path.basename(o),'debug' if d else 'release','FALHOU' if r else 'aviso',e[:900])
    ruim+=bool(r)
if ruim: sys.exit(1)
for d,n in ((0,'libdeko3d_nx.a'),(1,'libdeko3d_nxd.a')):
    a=S+'/lib/'+n
    if os.path.exists(a): os.remove(a)
    subprocess.check_call([G+'gcc-ar.exe','rcs',a]+[o for o,dd,_,_ in R if dd==d]); print(n,os.path.getsize(a)>>10,'KB')
import shutil; shutil.copytree(F+'/include',S+'/include',dirs_exist_ok=True); shutil.copy(F+'/LICENSE',S+'/LICENSE')
