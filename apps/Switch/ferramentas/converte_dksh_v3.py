# v2 + conta segura nos .frag: o nome (hash do texto que o jogo gera) nao muda, so' o conteudo do .dksh.
# No console, log2(0), exp2(-inf), normalize(0) e x/0 viram NaN, que o fim do shader troca por PRETO (piso do HTJ).
# Uso: converte_dksh_v3.py [PASTA_FONTES] -> build/shaders_dk_v3 (todos). Sem copiar para lugar nenhum.
import sys,os,re,glob,subprocess
from concurrent.futures import ThreadPoolExecutor
SW=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F=sys.argv[1] if len(sys.argv)>1 else SW+'/build/shaders_dk/fonte'; D=SW+'/build/shaders_dk_v3'; T=D+'/fonte'
os.makedirs(T,exist_ok=True); env=dict(os.environ,TMP='C:/tmp_deko3d/tmp',TEMP='C:/tmp_deko3d/tmp')
AJ='''float nx_log2(float x) { return log2(max(x, 1e-10)); }
float nx_exp2(float x) { return exp2(max(x, -120.0)); }
vec3 nx_norm(vec3 v) { return v * inversesqrt(max(dot(v, v), 1e-20)); }
float nx_div(float x) { return abs(x) < 1e-20 ? 1e-20 : x; }
'''
def segura(t):
    i=t.index('hlsl_main(PSInput inp_){'); a,b=t[:i],t[i:]; k=0
    for x,y in ((r'\blog2\(','nx_log2('),(r'\bexp2\(','nx_exp2('),(r'\bnormalize\(','nx_norm('),(r' / \((\((?:r|h)\[\d+\]\)\.\w{4})\)\.x\)',r' / nx_div((\1).x))')):
        b,n=re.subn(x,y,b); k+=n
    j=a.index('struct PSInput'); return (a[:j]+AJ+a[j:]+b,k) if k else (t,0)
def um(f):
    n,e=os.path.basename(f).split('.'); t=open(f,encoding='latin-1',newline='').read(); k=0
    if e=='frag':
        if 'hlsl_main(PSInput inp_){' not in t: return n,-1,''
        t,k=segura(t)
    if not k: return n,0,''
    g=f'{T}/{n}.{e}'; open(g,'w',encoding='latin-1',newline='').write(t)
    p=subprocess.run(['C:/devkitPro/tools/bin/uam.exe','-s',e,'-o',f'{D}/{n}.dksh',g],capture_output=True,text=True,env=env)
    return n,k,(p.stdout+p.stderr)[:300] if p.returncode else ''
if __name__=='__main__':
    t,k=segura('struct PSInput {}\nhlsl_main(PSInput inp_){ log2((a).x) exp2(b.x) normalize(c) (((r[1]).xyzw) / ((r[1]).wwww).x) (q).xy / ((r[5]).xyzw).w }')
    assert k==4 and '/ nx_div(((r[1]).wwww).x)' in t and '/ ((r[5]).xyzw).w' in t,t
    with ThreadPoolExecutor(6) as x: r=list(x.map(um,glob.glob(F+'/*.vert')+glob.glob(F+'/*.frag')))
    print('mudados',sum(k>0 for _,k,m in r),'iguais',sum(k==0 for _,k,m in r),'outros',[n for n,k,m in r if k<0],'erros',[(n,m) for n,k,m in r if m])
