# v2: NX_EXTRA = mais opcoes do compilador (ex.: -DNX_CHK)
# Compilacao guiada pelo uso, sobre a v6. Duas passadas com os MESMOS fontes:
#   constroi_pgo_v1.py mede -jN 000 001 ...            -> build/obj_pgo_mede  (conta quantas vezes cada trecho roda; ligar com liga_v16.py NOME obj_pgo_mede)
#   constroi_pgo_v1.py usa build/pgo/X.profdata -jN .. -> build/obj_pgo_usa   (-O2 no que roda, tamanho no que nao roda)
# 000 e 001 vem de NX_LIFT (padrao build/lift_75x55). O perfil sai de pgo_junta_v1.py.
import sys,os,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
modo=sys.argv[1]; assert modo in('mede','usa'); a=sys.argv[2:]; perf=os.path.abspath(a.pop(0)) if modo=='usa' else None
SW=os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\','/')
os.environ.setdefault('NX_ARQ',SW+'/build/obj_pgo_'+modo); os.makedirs(os.environ['NX_ARQ'],exist_ok=True); sys.argv=['x','-O2']+a
import constroi_rapido_v6 as S; V,R,C=S.V,S.R,S.C; from concurrent.futures import ThreadPoolExecutor
LD=os.environ.get('NX_LIFT',SW+'/build/lift_75x55')
fonte=lambda n:next(x for x in (LD+f'/ppu_recomp_{n}.cpp',C.LIFT+f'/ppu_recomp_{n}.cpp') if os.path.exists(x))
ant=C.linha; EX=['-fprofile-generate','-mllvm','-disable-vp'] if modo=='mede' else ['-fprofile-use='+perf,'-mllvm','-profile-guided-section-prefix=false']
C.linha=lambda f:ant(f)+EX+os.environ.get('NX_EXTRA','').split()
def um(n):
    r=R.faz(fonte(n)); print(os.path.basename(r[0]),r[1],'%.0fs'%r[2],flush=True); return r[1].startswith('ok')
if __name__=='__main__':
    C.cabecalho(); S.LEI=V.leitores()
    with ThreadPoolExecutor(int(a[0][2:])) as ex: ok=all(list(ex.map(um,a[1:])))
    print('fim',modo,'ok' if ok else 'FALHOU',flush=True); sys.exit(not ok)
