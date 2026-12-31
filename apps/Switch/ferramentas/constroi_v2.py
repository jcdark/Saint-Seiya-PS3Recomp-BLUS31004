# constroi_v1 + ajustes do codigo do jogo para o Switch, feitos na entrada do compilador (Port/lift nao muda). Uso igual ao da v1.
import sys,os,subprocess,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import constroi_v1 as V
TROCA=[(b'"../../../../arte/',b'"arte/',3),(b'vs_foto(clara && s_rd == 0 && s_rd_av > 0.1);',b'vs_foto(false);',1)]     # artes no cartao; foto do cenario so' no PC
def faz(f):
    if not f.endswith('ppu_recomp_001.cpp'): return antigo(f)
    o=V.obj(f); t=time.time(); s=open(f,'rb').read()
    for a,b,n in TROCA: assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
    p=subprocess.run(V.linha(f)+['-MMD','-MF',o+'.d','-','-o',o+'.tmp'],capture_output=True,input=s); e=p.stderr.decode('utf8','replace')
    if p.returncode: open(o+'.log','w',encoding='utf8').write(e); return f,False,time.time()-t,e
    os.replace(o+'.tmp',o); return f,True,time.time()-t,''
antigo=V.faz; V.faz=faz
def copia_h():      # a pasta do lift sai do caminho de busca (o ppu_recomp.h e' o de build/gerado); os .h proprios do port vao para la'
    for h in ('port_cenario.h',):
        d=open(V.LIFT+'/'+h,'rb').read(); q=V.SW+'/build/gerado/'+h
        if not os.path.exists(q) or open(q,'rb').read()!=d: open(q,'wb').write(d)
copia_h()
if __name__=='__main__': exec(compile(open(V.__file__,encoding='utf8').read().split("if __name__=='__main__':")[1].replace('\n    ','\n').strip(),'principal','exec'),vars(V)|{'sys':sys})
