# v3 + gravacao na pilha (a partir de r1) direta, sem o teste de pagina vigiada: 50 a 60% de todas as gravacoes do codigo do jogo. Uso igual ao da v3.
import sys,os,re; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('NX_ARQ',os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\','/')+'/build/obj_pgo_68b')
import constroi_pgo_v3 as Q; P,C,V=Q.P,Q.C,Q.V; from concurrent.futures import ThreadPoolExecutor
GR=re.compile(rb'\bvm_write(8|16|32|64)\((ctx->gpr\[1\] \+ -?(?:\(int64_t\)\()?-?0x[0-9A-Fa-f]+\)?), ')
ant=P.R.troca
def troca(s):
    s,n=GR.subn(rb'nx_pig\1(\2, ',s); print('gravacoes na pilha %d de %d'%(n,n+len(re.findall(rb'\bvm_write\d+\(',s))),flush=True); return ant(s)
P.R.troca=troca
if __name__=='__main__':
    C.cabecalho(); P.S.LEI=V.leitores()
    with ThreadPoolExecutor(int(P.a[0][2:])) as ex: ok=all(list(ex.map(P.um,P.a[1:])))
    print('fim',P.modo,'ok' if ok else 'FALHOU',flush=True); sys.exit(not ok)
