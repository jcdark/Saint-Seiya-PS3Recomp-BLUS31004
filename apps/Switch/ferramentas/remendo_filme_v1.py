# Gera build/gerado_filme/spu_recomp.c: copia do programa de video convertido com o desvio para nx_filme (fontes/nx/nx_filme.c) antes de cada fatia, e compila.
import sys,os,subprocess
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from constroi_v1 import *
f=LIFT+'/spu/spu_0008_at_0114F980/spu_recomp.c'; s=open(f,encoding='latin-1',newline='').read(); P='spu_0008_at_0114F980_spu_func_000'
a='void '+P+'18CC4(spu_context* ctx) {'; assert s.count(a)==1
s=s.replace(a,'extern int nx_filme(const uint8_t* ls);\nvoid '+P+'18C78(spu_context* ctx);\n'+a+' if (nx_filme(ctx->ls)) { SPU_DIRECT(ctx, 0x18C78, '+P+'18C78); }')
d=SW+'/build/gerado_filme'; os.makedirs(d,exist_ok=True); g=d+'/spu_recomp.c'; open(g,'w',encoding='latin-1',newline='').write(s)
c=linha(f); subprocess.check_call(c[:1]+['-I'+os.path.dirname(f)]+c[1:]+[g,'-o',d+'/spu_0008_filme.o']); print('ok',os.path.getsize(d+'/spu_0008_filme.o'))
