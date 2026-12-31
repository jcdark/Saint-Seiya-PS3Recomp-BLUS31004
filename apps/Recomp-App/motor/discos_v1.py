# -*- coding: utf-8 -*-
"""Le um jogo de PS3 em pasta ou ISO, sem extrair, e diz se e' uma das copias aceitas.

  python discos_v1.py reconhece CAMINHO [CODIGO] [--completa]   -> uma linha JSON
  python discos_v1.py assina SAIDA.json CAMINHO...              -> gera dados/jogos (so' nomes, tamanhos e hashes)
  python discos_v1.py lista CAMINHO

Estados: ok, nao_encontrado, nao_e_jogo, criptografada, danificada, outro_jogo, outra_versao, arquivo_diferente
"""
import collections, hashlib, json, os, struct, sys

SETOR = 2048
AMOSTRA, N_AMOSTRAS = 1 << 16, 32
DADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dados', 'jogos_v1.json')


class Problema(Exception):
    def __init__(self, estado, texto):
        super().__init__(texto)
        self.estado, self.texto = estado, texto


class Disco:
    """arquivos: caminho em minusculas com '/' -> (nome original, tamanho, onde)"""
    def existe(self, nome):
        return nome.lower() in self.arquivos

    def tamanho(self, nome):
        return self.arquivos[nome.lower()][1]

    def nomes(self):
        return [v[0] for v in self.arquivos.values()]

    def blocos(self, nome, passo=1 << 23):
        t = self.tamanho(nome)
        for o in range(0, t, passo):
            yield self.le(nome, o, min(passo, t - o))

    def extrai(self, nome, destino, avisa=None):
        """Grava em .parcial e so' troca o nome no fim: arquivo com o nome certo esta' sempre inteiro."""
        os.makedirs(os.path.dirname(destino) or '.', exist_ok=True)
        h, feito = hashlib.sha256(), 0
        with open(destino + '.parcial', 'wb') as s:
            for b in self.blocos(nome):
                s.write(b); h.update(b); feito += len(b)
                if avisa:
                    avisa(feito, self.tamanho(nome))
        os.replace(destino + '.parcial', destino)
        return h.hexdigest()


class Pasta(Disco):
    tipo = 'pasta'

    def __init__(self, caminho):
        self.raiz = self._acha(caminho)
        self.arquivos = {}
        for d, _, fs in os.walk(self.raiz):
            for f in fs:
                p = os.path.join(d, f)
                n = os.path.relpath(p, self.raiz).replace('\\', '/')
                self.arquivos[n.lower()] = (n, os.path.getsize(p), p)

    @staticmethod
    def _acha(c):
        """Aceita a raiz do disco, a propria PS3_GAME (ou algo dentro dela) ou a pasta de fora."""
        tem = lambda p: os.path.isfile(os.path.join(p, 'PS3_GAME', 'PARAM.SFO'))
        p = os.path.abspath(c)
        for _ in range(3):
            if tem(p):
                return p
            p = os.path.dirname(p)
        dentro = sorted(e.path for e in os.scandir(c) if e.is_dir())
        achadas = [d for d in dentro if tem(d)]
        if len(achadas) == 1:
            return achadas[0]
        if achadas:
            raise Problema('nao_e_jogo', 'Há mais de um jogo nesta pasta. Escolha a pasta de um só.')
        raise Problema('nao_e_jogo', 'Esta pasta não tem um jogo de PS3. Ela precisa ter a pasta PS3_GAME.')

    def le(self, nome, pos, n):
        with open(self.arquivos[nome.lower()][2], 'rb') as f:
            f.seek(pos)
            return f.read(n)


class Iso(Disco):
    tipo = 'iso'

    def __init__(self, caminho):
        self.f = open(caminho, 'rb')
        self.f.seek(0, 2)
        self.total = self.f.tell()
        raiz, uni = None, False
        for s in range(16, 48):
            b = self._bruto(s * SETOR, SETOR)
            if b[1:6] != b'CD001' or b[0] == 255:
                break
            if b[0] == 1 and raiz is None:
                raiz = b[156:190]
            elif b[0] == 2 and b[88:91] in (b'%/@', b'%/C', b'%/E'):
                raiz, uni = b[156:190], True      # Joliet: nomes completos
        if raiz is None:
            raise Problema('nao_e_jogo', 'Este arquivo não é uma ISO de disco.')
        self.arquivos, self.uni = {}, uni
        self._anda(struct.unpack_from('<I', raiz, 2)[0], struct.unpack_from('<I', raiz, 10)[0], '', set())
        for n, t, partes in self.arquivos.values():
            if any(p + q > self.total for p, q in partes):
                raise Problema('danificada', 'A ISO está incompleta: o arquivo termina antes de %s.' % n)

    def _bruto(self, pos, n):
        self.f.seek(pos)
        return self.f.read(n)

    def _anda(self, setor, tam, pre, vistos):
        if setor in vistos or tam > 1 << 26:
            raise Problema('danificada', 'A lista de arquivos da ISO está danificada.')
        vistos.add(setor)
        b, i, resto = self._bruto(setor * SETOR, tam), 0, []
        while i < len(b):
            r = b[i]
            if r == 0:                            # o registro nunca cruza o setor
                i = (i // SETOR + 1) * SETOR
                continue
            reg = b[i:i + r]
            i += r
            if r < 34 or len(reg) < r or 33 + reg[32] > r:
                raise Problema('danificada', 'A lista de arquivos da ISO está danificada.')
            lba, n, marca, nome = struct.unpack_from('<I', reg, 2)[0], struct.unpack_from('<I', reg, 10)[0], reg[25], reg[33:33 + reg[32]]
            if nome in (b'\0', b'\1'):
                continue
            nome = nome.decode('utf-16-be' if self.uni else 'latin-1', 'replace').split(';')[0].rstrip('.')
            if marca & 2:
                self._anda(lba, n, pre + nome + '/', vistos)
                continue
            resto.append((lba * SETOR, n))        # arquivo de mais de 4 GB vem em varios pedacos
            if not marca & 0x80:
                self.arquivos[(pre + nome).lower()] = (pre + nome, sum(q for _, q in resto), resto)
                resto = []

    def le(self, nome, pos, n):
        s = []
        for p, q in self.arquivos[nome.lower()][2]:
            if pos < q and n > 0:
                b = self._bruto(p + pos, min(n, q - pos))
                s.append(b); n -= len(b); pos += len(b)
            pos -= q
            if pos < 0:
                break
        return b''.join(s)


def abre(caminho):
    if not os.path.exists(caminho):
        raise Problema('nao_encontrado', 'Este caminho não existe.')
    if os.path.isdir(caminho):
        return Pasta(caminho)
    if os.path.getsize(caminho) < 48 * SETOR:
        raise Problema('nao_e_jogo', 'Este arquivo não é uma ISO de disco.')
    return Iso(caminho)


def sfo(b):
    if b[:4] != b'\0PSF':
        return None
    ch, dd, n = struct.unpack_from('<III', b, 8)
    R = {}
    for i in range(n):
        k, tipo, t, _, o = struct.unpack_from('<HHIII', b, 20 + 16 * i)
        nome = b[ch + k:b.index(b'\0', ch + k)].decode()
        v = b[dd + o:dd + o + t]
        R[nome] = struct.unpack('<I', v)[0] if tipo == 0x404 else v.split(b'\0')[0].decode('utf8', 'replace')
    return R


def embaralhado(b):
    """Dado criptografado tem todos os bytes na mesma proporcao (qui-quadrado perto de 255)."""
    if len(b) < 4096:
        return False
    m = len(b) / 256
    c = collections.Counter(b)
    return sum((c.get(i, 0) - m) ** 2 / m for i in range(256)) < 400


def rapida(d, nome):
    """Hash de 32 amostras espalhadas pelo arquivo: menos de um segundo ate' nos de 4 GB."""
    t = d.tamanho(nome)
    if t <= AMOSTRA * N_AMOSTRAS:
        return hashlib.sha256(d.le(nome, 0, t)).hexdigest()
    h = hashlib.sha256()
    for i in range(N_AMOSTRAS):
        h.update(d.le(nome, (t - AMOSTRA) * i // (N_AMOSTRAS - 1), AMOSTRA))
    return h.hexdigest()


def completa(d, nome):
    h = hashlib.sha256()
    for b in d.blocos(nome):
        h.update(b)
    return h.hexdigest()


CRIPTO = 'Esta ISO está criptografada. O aplicativo não descriptografa: use uma cópia já descriptografada do seu disco.'
MAGICOS = {'ps3_game/usrdir/eboot.bin': b'SCE\0', 'ps3_game/usrdir/resource.cpk': b'CPK ', 'ps3_game/usrdir/localize.cpk': b'CPK '}


def reconhece(caminho, esperado=None, toda=False, dados=DADOS, avisa=None):
    """-> dict com estado, texto e, quando reconhecido, codigo, versao e nome."""
    R = dict(caminho=caminho)
    try:
        d = abre(caminho)
        R['tipo'] = d.tipo
        J = json.load(open(dados, encoding='utf8'))
        ps = 'PS3_GAME/PARAM.SFO'
        if not d.existe(ps):
            raise Problema('nao_e_jogo', 'Não é um disco de PS3: falta PS3_GAME/PARAM.SFO.')
        b = d.le(ps, 0, d.tamanho(ps))
        s = sfo(b)
        # os nomes ficam legiveis na ISO criptografada; o conteudo nao
        for n, m in MAGICOS.items():
            if d.existe(n) and d.le(n, 0, 4) != m:
                if embaralhado(d.le(n, 0, AMOSTRA)):
                    raise Problema('criptografada', CRIPTO if d.tipo == 'iso' else 'Os arquivos desta pasta ainda estão criptografados.')
                raise Problema('danificada', 'O arquivo %s está danificado.' % d.arquivos[n][0])
        if s is None:
            raise Problema('danificada', 'O arquivo PARAM.SFO está danificado.')
        R.update(codigo=s.get('TITLE_ID', ''), versao=s.get('VERSION', ''), nome=' '.join(s.get('TITLE', '').split()))
        j = J.get(R['codigo'])
        if j is None or (esperado and esperado != R['codigo']):
            quer = J[esperado]['nome'] + ' (%s)' % esperado if esperado else 'um dos três jogos aceitos'
            raise Problema('outro_jogo', 'Aqui está "%s" (%s). O aplicativo precisa de %s.' % (R['nome'], R['codigo'], quer))
        if R['versao'] != j['versao']:
            raise Problema('outra_versao', 'A versão deste disco é %s. A aceita é a %s.' % (R['versao'], j['versao']))
        for i, (n, a) in enumerate(j['arquivos'].items()):
            if avisa:
                avisa(i, len(j['arquivos']), n)
            if not d.existe(n):
                raise Problema('arquivo_diferente', 'Falta o arquivo %s.' % n)
            if d.tamanho(n) != a['tamanho'] or (completa(d, n) != a['sha256'] if toda else rapida(d, n) != a['rapida']):
                raise Problema('arquivo_diferente', 'O arquivo %s é diferente do disco original.' % n)
        R.update(estado='ok', nome=j['nome'], texto='%s reconhecido.' % j['nome'])
    except Problema as e:
        R.update(estado=e.estado, texto=e.texto)
    except (OSError, struct.error, ValueError, IndexError, UnicodeDecodeError, RecursionError) as e:
        R.update(estado='danificada', texto='Não foi possível ler: o arquivo está danificado ou em uso.', detalhe=repr(e))
    return R


NOMES = {'BLUS31004': "Saint Seiya: Sanctuary Battle", 'BLUS31559': "Saint Seiya: Soldiers' Soul", 'BLUS31357': 'Saint Seiya: Brave Soldiers'}


def usado(n):
    n = n.lower()
    return n == 'ps3_game/param.sfo' or n.startswith('ps3_game/usrdir/') and (n.endswith(('.cpk', '.usm', '.emz', 'eboot.bin')))


def assina(saida, caminhos):
    J = {}
    for c in caminhos:
        d = abre(c); s = sfo(d.le('PS3_GAME/PARAM.SFO', 0, 1 << 16))
        J[s['TITLE_ID']] = dict(nome=NOMES[s['TITLE_ID']], versao=s['VERSION'], arquivos={
            n: dict(tamanho=d.tamanho(n), rapida=rapida(d, n), sha256=completa(d, n)) for n in sorted(d.nomes()) if usado(n)})
    with open(saida, 'x', encoding='utf8', newline='\n') as f:
        json.dump(J, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    a = [x for x in sys.argv[1:] if x != '--completa']
    if a[0] == 'reconhece':
        r = reconhece(a[1], a[2] if len(a) > 2 else None, '--completa' in sys.argv)
        print(json.dumps(r, ensure_ascii=False)); sys.exit(r['estado'] != 'ok')
    elif a[0] == 'assina':
        assina(a[1], a[2:])
    elif a[0] == 'lista':
        d = abre(a[1])
        for n, t, _ in d.arquivos.values():
            print(t, n)
