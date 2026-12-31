# v5 + duas trocas que dao o mesmo resultado (saida build/obj_rapido6):
#  VPERM: a troca de bytes entre dois vetores era feita byte a byte (16 leituras e 16 escritas); vira uma instrucao (TBL de 2 registradores, indice & 31).
#  NX_VMX_DIRETO (ppu_vmx.h, dk38_vmx_v1.py): soma, subtracao e multiplica-soma sem desvio para Inf/NaN.
# Uso: constroi_rapido_v6.py OPT -jN 001 005 ...
import sys,os,re; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import constroi_rapido_v5 as V; R,C=V.R,V.C; from concurrent.futures import ThreadPoolExecutor
if 'NX_ARQ' not in os.environ: R.D=C.SW+'/build/obj_rapido6'; os.makedirs(R.D,exist_ok=True)
p=lambda n:rb'uint8_t\* '+n+rb' = \(uint8_t\*\)&ctx->vr\[(\d+)\]; '
VP=re.compile(rb'\{ '+p(b'a')+p(b'b')+p(b'c')+p(b'd')+re.escape(b'uint8_t tmp[16]; for (int i = 0; i < 16; i++) { uint8_t sel = c[i] & 0x1F; tmp[i] = (sel < 16) ? a[sel] : b[sel - 16]; } memcpy(d, tmp, 16); }'))
LEI=None
def troca(s):
    s,n=VP.subn(rb'nx_vperm(&ctx->vr[\4], &ctx->vr[\1], &ctx->vr[\2], &ctx->vr[\3]);',s); sobra=s.count(b'uint8_t sel = c[i]'); assert not sobra,sobra
    s,k=V.corta(s,LEI); print('vperm %d, SO %d, CA fora %d, pilha %d, CA que ficou %d'%(n,*k),flush=True); return V.antiga(b'#define NX_VMX_DIRETO 1\n'+s)
R.troca=troca
if __name__=='__main__':
    t=b'{ uint8_t* a = (uint8_t*)&ctx->vr[8]; uint8_t* b = (uint8_t*)&ctx->vr[4]; uint8_t* c = (uint8_t*)&ctx->vr[9]; uint8_t* d = (uint8_t*)&ctx->vr[7]; uint8_t tmp[16]; for (int i = 0; i < 16; i++) { uint8_t sel = c[i] & 0x1F; tmp[i] = (sel < 16) ? a[sel] : b[sel - 16]; } memcpy(d, tmp, 16); }'
    assert VP.sub(rb'\4 \1 \2 \3',t)==b'7 8 4 9'
    C.cabecalho(); LEI=V.leitores()
    with ThreadPoolExecutor(int(sys.argv[2][2:])) as ex:
        for f,r,t in ex.map(R.faz,[V.fonte(n) for n in sys.argv[3:]]): print(os.path.basename(f),r,'%.0fs'%t,flush=True)
