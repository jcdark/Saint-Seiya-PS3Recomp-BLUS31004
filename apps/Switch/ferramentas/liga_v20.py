# v20: --wrap=nvMapCreate e nvMapClose (nx_host.c, blocos da placa abertos)
# v19: --wrap=threadClose (nx_host.c, lista das linhas vivas)
# v18: --wrap=__syscall_cond_broadcast (nx_host.c, aviso sem ninguem esperando)
# v17: --wrap=fsFileRead e fsFileWrite (nx_host.c, conta o que passa pelo cartao)
# v16: segundo argumento = pasta dos objetos do codigo do jogo (obj_rapido6 se faltar; obj_pgo_mede, obj_pgo_usa)
# v15: build/switch_ordem_v2.specs (ordem_quente_v2.py, com o Modo Historia)
# v13: build/obj_rapido6 (constroi_rapido_v6.py)
# v12: build/obj_rapido6 (constroi_rapido_v6.py) e funcoes quentes juntas (ordem_quente_v1.py gera build/switch_ordem.specs)
# v9: --wrap=fread (nx_host.c, leitura do cartao em pedacos grandes)
# v8: --wrap=_write_r (nx_host.c) e nome da versao no menu do console
# v7: --wrap=__libnx_exception_entry (nx_excecao.S)
# Como a v3, mais: NX_DEKO=deko3d_nx (ou deko3d_nxd, com conferencia) usa a biblioteca de bibliotecas/deko3d_nx e recompila so' o rsx_dk_backend.c com os cabecalhos dela;
# NX_RAPIDO=1 usa os objetos de build/obj_rapido6 quando existirem.
# v5: usa o programa de video com desvio para o ffmpeg (remendo_filme_v1.py) e liga o ffmpeg.
# Uso: python liga_v5.py NOME   -> build/NOME.elf, .map, .nro
import sys,subprocess,os,glob
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from constroi_v1 import *
n=sys.argv[1]; OR=sys.argv[2] if len(sys.argv)>2 else "obj_rapido6"; B=SW+'/build'; assert not os.path.exists(f'{B}/{n}.nro'),'nome ja usado: escolher outro'
objs=[obj(f) for f in fontes('tudo')]; falta=[o for o in objs if not os.path.exists(o)]
if falta: print('faltam',len(falta),falta[:4]); sys.exit(1)
lib=os.environ.get('NX_DEKO','deko3d'); LX=[]
if os.environ.get('NX_RAPIDO')=='1': objs=[(B+'/'+OR+'/'+os.path.basename(o) if os.path.exists(B+'/'+OR+'/'+os.path.basename(o)) else o) for o in objs]
if lib.startswith('deko3d_nx'):
    f=NX+'/rsx_dk_backend.c'; o2=B+'/obj_nx_dk_backend.o'; subprocess.check_call([linha(f)[0],'-I'+SW+'/bibliotecas/deko3d_nx/include']+linha(f)[1:]+[f,'-o',o2])
    objs=[o2 if o==obj(f) else o for o in objs]; assert o2 in objs; LX=['-L'+SW+'/bibliotecas/deko3d_nx/lib']
_f=[o for o in objs if 'spu_0008_at_0114F980__spu_recomp' in o]; assert len(_f)==1; objs=[B+'/gerado_filme/spu_0008_filme.o' if o==_f[0] else o for o in objs]
rsp=B+f'/liga_{n}.rsp'; open(rsp,'w').write('\n'.join('"'+o+'"' for o in objs))
L=LX+['-L'+DKP+'/portlibs/switch/lib','-L'+DKP+'/libnx/lib']
cmd=[GCC.replace('gcc.exe','g++.exe'),'-specs='+B+'/switch_ordem_v2.specs','-march=armv8-a+crc+crypto','-mtp=soft','-fPIE','-Wl,--wrap=threadCreate','-Wl,--wrap=threadClose','-Wl,--wrap=nvMapCreate','-Wl,--wrap=nvMapClose','-Wl,--wrap=__libnx_exception_entry','-Wl,--wrap=_write_r','-Wl,--wrap=fread','-Wl,--wrap=__syscall_cond_broadcast','-Wl,--wrap=fsFileRead','-Wl,--wrap=fsFileWrite','-Wl,--wrap=sched_yield','-Wl,--wrap=nvGpuChannelKickoff','-Wl,--wrap=nouveau_pushbuf_new','-Wl,-Map,'+B+f'/{n}.map','-o',f'{B}/{n}.elf','@'+rsp]+L+['-lSDL2','-lavcodec','-lswresample','-lavutil','-ldav1d','-lz','-lglad','-lEGL','-lglapi','-ldrm_nouveau','-l'+lib,'-lnx','-lm']
if '-lpthread' not in cmd: cmd+=['-lpthread']
p=subprocess.run(cmd,capture_output=True,text=True,errors='replace'); e=p.stderr.splitlines()
if p.returncode:
    import re,collections
    c=collections.Counter(re.findall(r"undefined reference to `([^']+)'",p.stderr)); d=collections.Counter(re.findall(r"multiple definition of `([^']+)'",p.stderr))
    print('indefinidos',len(c)); print('\n'.join(f'{k} {v}' for k,v in c.most_common(150))); print('repetidos',dict(d)); print('\n'.join(x[-300:] for x in e if 'undefined' not in x and 'multiple' not in x and 'in function' not in x.lower())[:3000]); sys.exit(1)
T=DKP+'/tools/bin/'
subprocess.check_call([T+'nacptool.exe','--create','Saint Seiya '+n.upper(),'jcdark',n,f'{B}/{n}.nacp'])
subprocess.check_call([T+'elf2nro.exe',f'{B}/{n}.elf',f'{B}/{n}.nro',f'--nacp={B}/{n}.nacp','--icon='+SW+'/icone/icone_v1.jpg'])
print(subprocess.run([DKA+'/bin/aarch64-none-elf-size.exe',f'{B}/{n}.elf'],capture_output=True,text=True).stdout, os.path.getsize(f'{B}/{n}.nro')>>20,'MB')
