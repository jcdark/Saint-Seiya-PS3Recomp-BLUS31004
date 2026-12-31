# v2: junta perfis de varias versoes. Uso: ordem_quente_v2.py ELF=PASTA:INI-FIM ...   -> build/switch_ordem_v2.ld e .specs. Mostra quanto do tempo ja' caia nas funcoes da lista antiga.
import subprocess,bisect,collections,sys,re
T='C:/devkitPro/devkitA64/bin/aarch64-none-elf-'; G=collections.Counter(); TAM={}
for a in sys.argv[1:]:
    e,_,r=a.partition('='); P,_,f=r.rpartition(':'); x,y=map(int,f.split('-')); A=[];N=[]
    for l in subprocess.run([T+'nm.exe','-S','-n',e],capture_output=True,text=True).stdout.splitlines():
        p=l.split(' ',3)
        if len(p)==4 and p[2] in 'tTwW': A.append(int(p[0],16));N.append(p[3]);TAM[p[3]]=int(p[1],16)
    b0=[int(l.split()[0],16) for l in subprocess.run([T+'nm.exe',e],capture_output=True,text=True).stdout.splitlines() if l.endswith(' _start')][0]
    for i in range(x,y+1):
        for l in open(P+'/perfil_%03d.txt'%i):
            p=l.split()
            if p and p[0].isdigit() and int(p[1],16)<2**34: G[N[bisect.bisect(A,int(p[1],16)+b0)-1]]+=int(p[3])
eh=lambda k:re.fullmatch(r'_Z13func_[0-9A-F]{8}P11ppu_context',k); F=[k for k,_ in G.most_common() if eh(k)]; tot=sum(G[k] for k in F)
V=set(re.findall(r'\*\(\.text\.(_Z13func_\w+)\)',open('build/switch_ordem.ld').read())); print('amostras do jogo',tot,'| na lista antiga %.1f%%'%(100*sum(G[k] for k in F if k in V)/tot),'| lista nova',len(F),'funcoes,',sum(TAM[k] for k in F)>>10,'KB | antiga',len(V))
F+=[k for k in re.findall(r'\*\(\.text\.(_Z13func_\w+)\)',open('build/switch_ordem.ld').read()) if k not in G]
s=open('C:/devkitPro/libnx/switch.ld').read(); m='\t\t*(.text.hot .text.hot.*)\n'; assert s.count(m)==1
open('build/switch_ordem_v2.ld','w').write(s.replace(m,m+''.join('\t\t*(.text.%s)\n'%k for k in F)))
e=open('build/switch_ordem.specs').read(); assert e.count('switch_ordem.ld')==1; open('build/switch_ordem_v2.specs','w').write(e.replace('switch_ordem.ld','switch_ordem_v2.ld'))
