# v4 + tres cortes no codigo do jogo que nao mudam resultado (saida build/obj_rapido5):
#  SO: toda comparacao copiava o bit SO do xer para o cr; ninguem testa esse bit (conferido em confere_so) -> 0.
#  CA: vai-um calculado e nunca lido. So' sai de funcao que nao le o xer e nao cita nenhuma funcao que leia (pedacos de uma mesma funcao).
#  PILHA: leitura a partir de r1 (pilha) ou r2 (tabela do programa) nunca cai em pagina especial -> sem o teste de pagina. Gravacao continua com o teste (paginas vigiadas pela SPU).
# Uso: constroi_rapido_v5.py OPT -jN 001 005 ...
import sys,os,re,glob; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import constroi_rapido_v4 as R; C=R.C; from concurrent.futures import ThreadPoolExecutor
if 'NX_ARQ' not in os.environ: R.D=C.SW+'/build/obj_rapido5'; os.makedirs(R.D,exist_ok=True)
fonte=lambda n:next(x for x in (C.SW+f'/build/lift_75x44/ppu_recomp_{n}.cpp',C.LIFT+f'/ppu_recomp_{n}.cpp') if os.path.exists(x))
SO=rb' | ((ctx->xer >> 31) & 1u)'
CA=re.compile(rb' ?ctx->xer = \(ctx->xer & ~\(1u << 29\)\) \| \((?=[^;\n]*\? \(1u << 29\) : 0u?\);)[^;\n]*;')
FN=re.compile(rb'(?ms)^void (func_\w{8})\(ppu_context\* ctx\) \{\r?\n(.*?)^\}\r?\n')
CIT=re.compile(rb'func_\w{8}')
LE=re.compile(rb'\bvm_read(8|16|32|64)\((ctx->gpr\[[12]\] \+ -?(?:\(int64_t\)\()?-?0x[0-9A-Fa-f]+\)?)\)')
def le_xer(b): return b'xer' in CA.sub(b'',b.replace(SO,b''))
def leitores():
    r=set()
    for f in glob.glob(C.LIFT+'/ppu_recomp_*.cpp')+glob.glob(C.SW+'/build/lift_75x44/*.cpp'):
        s=open(f,'rb').read()
        if b'ctx->xer' in s: r|={m[1] for m in FN.finditer(s) if le_xer(m[2])}
    return r
def confere_so():       # bits SO de cada campo do cr: 28,24,...,0 contados do fim = deslocamentos 0,4,...
    ruim=0
    for f in glob.glob(C.LIFT+'/ppu_recomp_*.cpp'):
        for m in re.finditer(rb'ctx->cr >> (\d+)\) & 1',open(f,'rb').read()): ruim+=int(m[1])%4==0
    return ruim
N={}
def corta(s,L):
    k=[0,0,0,0]; k[0]=s.count(SO); s=s.replace(SO,b'')
    def f(m):
        b=m[2]
        if le_xer(b) or any(c in L for c in CIT.findall(b)): k[3]+=len(CA.findall(b)); return m[0]
        b,n=CA.subn(b'',b); k[1]+=n; return m[0].replace(m[2],b,1)
    s=FN.sub(f,s); s,k[2]=LE.subn(rb'nx_pil\1(\2)',s); return s,k
antiga=R.troca
def troca(s):
    s,k=corta(s,LEI); print('SO %d, CA fora %d, pilha %d, CA que ficou %d'%tuple(k),flush=True)
    s,a,c=antiga(s); return s,a,c
R.troca=troca
if __name__=='__main__':
    C.cabecalho(); LEI=leitores(); print('funcoes que leem o xer',len(LEI),'| testes do bit SO',confere_so(),flush=True)
    with ThreadPoolExecutor(int(sys.argv[2][2:])) as ex:
        for f,r,t in ex.map(R.faz,[fonte(n) for n in sys.argv[3:]]): print(os.path.basename(f),r,'%.0fs'%t,flush=True)
