# Converte GLSL em DKSH e poe no cartao. Uso: python converte_dksh_v2.py [PASTA_GL]   (PASTA_GL: despejo do NX_SHADERS=1 do OpenGL)
# Sem argumento: converte shaders_falta/ do cartao. Fontes guardados em build/shaders_dk/fonte, prontos em build/shaders_dk.
import sys,os,re,glob,subprocess,shutil
from concurrent.futures import ThreadPoolExecutor
SW=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C=os.environ['APPDATA']+'/eden/sdmc/switch/saintseiya'; B=SW+'/build/shaders_dk'; F=B+'/fonte'
os.makedirs(F,exist_ok=True); os.makedirs(C+'/shaders_dk',exist_ok=True); env=dict(os.environ,TMP='C:/tmp_deko3d/tmp',TEMP='C:/tmp_deko3d/tmp')
def fnv(b):
    h=1469598103934665603
    for x in b: h=((h^x)*1099511628211)&0xFFFFFFFFFFFFFFFF
    return h
def lugar(m):
    s=m[3]; n=int(s[5:])&1 if s.startswith('COLOR') else 3+int(s[8:]) if s.startswith('TEXCOORD') else 2
    return f'layout(location={n}) {m[1]} {m[2]} nx_{s};'
def um(a):
    t=open(a,'rb').read(); e=a.rsplit('.',1)[1]
    if len(sys.argv)>1: t=re.sub(r'(?m)^(in|out) (\w+) nx_([A-Z]+\d*);',lugar,t.decode()).encode()
    n='%016x'%fnv(t); f=f'{F}/{n}.{e}'; d=f'{B}/{n}.dksh'; (os.path.exists(f) or (open(f+a[-9:-5]+'.t','wb').write(t), os.replace(f+a[-9:-5]+'.t',f)))
    if not os.path.exists(d):
        p=subprocess.run(['C:/devkitPro/tools/bin/uam.exe','-s',e,'-o',d+a[-9:-5]+'.t',f],capture_output=True,text=True,env=env)
        if p.returncode or not os.path.exists(d+a[-9:-5]+'.t'): return a,p.stdout+p.stderr
        os.replace(d+a[-9:-5]+'.t',d)
    shutil.copy(d,C+'/shaders_dk/'); return None
P=sys.argv[1] if len(sys.argv)>1 else C+'/shaders_falta'; L=glob.glob(P+'/*.vert')+glob.glob(P+'/*.frag')
L=list({open(a,'rb').read():a for a in L}.values())    # o mesmo texto aparece em varios programas: um so' de cada
with ThreadPoolExecutor(8) as x: r=[k for k in x.map(um,L) if k]
for d in glob.glob(SW+'/build/passes_dk/*.dksh'): shutil.copy(d,C+'/shaders_dk/')
if len(sys.argv)<2:
    for a in L:
        if a not in [k[0] for k in r]: os.remove(a)
print('convertidos',len(L)-len(r),'recusados',len(r),'no cartao',len(os.listdir(C+'/shaders_dk')))
for a,m in r[:10]: print(os.path.basename(a),m[:400])
