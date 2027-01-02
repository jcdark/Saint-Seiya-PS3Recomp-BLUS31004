# v4 + sem o teste de salto pendente depois de chamada que nunca deixa um (sem_pendente_v1.py) e depois de ps3_indirect_call (que ja' drena antes de voltar).
# Muda o desenho das funcoes: exige perfil proprio. Duas passadas com os MESMOS fontes, como nas anteriores:
#   NX_LIFT=.. NX_ARQ=..mede python constroi_pgo_v5.py mede -jN 000 ...   |   NX_ARQ=.. python constroi_pgo_v5.py usa X.profdata -jN 000 ...     NX_SEMP = lista (padrao build/sem_pendente_68b.txt)
import sys,os,re; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import constroi_pgo_v4 as W; P,C,V=W.P,W.C,W.V; from concurrent.futures import ThreadPoolExecutor
BOA=set(open(os.environ.get('NX_SEMP',C.SW+'/build/sem_pendente_68b.txt'),'rb').read().split()); DR=re.compile(rb'(?<![\w.>])(func_\w{8}|ps3_indirect_call)\(ctx\); DRAIN_TRAMPOLINE\(ctx\);'); ant5=P.R.troca
def troca(s):
    k=[0,0]
    def f(m):
        if m[1]==b'ps3_indirect_call' or m[1] in BOA: k[0]+=1; return m[1]+b'(ctx);'
        k[1]+=1; return m[0]
    s=DR.sub(f,s); print('testes de salto pendente tirados %d, ficaram %d'%tuple(k),flush=True); return ant5(s)
P.R.troca=troca
if __name__=='__main__':
    C.cabecalho(); P.S.LEI=V.leitores()
    with ThreadPoolExecutor(int(P.a[0][2:])) as ex: ok=all(list(ex.map(P.um,P.a[1:])))
    print('fim',P.modo,'ok' if ok else 'FALHOU',flush=True); sys.exit(not ok)
