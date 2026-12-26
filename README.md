# Saint Seiya PS3Recomp BLUS31004

Port **pessoal e em desenvolvimento** de *Os Cavaleiros do Zodíaco: Batalha do
Santuário* (*Saint Seiya: Sanctuary Battle*, BLUS31004, PS3) para Windows, por
**recompilação estática** — o código PowerPC do jogo é traduzido para C/C++ de
uma vez, antes de rodar, e compilado nativamente. **Não é emulador.**

O motor do port é o [ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT,
de sp00nznet / Ned Heller): runtime, stubs HLE de `cellAudio`/`cellGcm`/`cellFont`/
SPURS e o lifter PPU→C. Este repositório contém as **modificações e consertos
feitos no runtime** para este jogo específico (75+ dias de trabalho). O README
original do upstream está preservado em [README_UPSTREAM.md](README_UPSTREAM.md).

> **Este repositório NÃO contém nenhum conteúdo do jogo.** Você precisa do seu
> próprio disco de BLUS31004. Veja [Como compilar](#como-compilar).

---

## Progresso (25/12/2026)

**Já funciona:**

- Boot completo até o **gameplay**: tela de título com música e vídeo, menu
  navegável, abertura (OPENING.usm) e cutscenes (DEMO_XX.usm) com vídeo e
  áudio, batalha em engine.
- Vídeo: pipeline D3D12 próprio (comandos RSX → D3D12), flip de primeira
  classe, cache de texturas, correção da pose "T" dos personagens, legendas.
- Congelamento no Salão do Trono resolvido (page-guard da memória de_guest).
- Áudio: música de fundo (título/menu/gameplay), efeitos, filmes com áudio e
  voz na maior parte das cenas. O conserto fica num fix no PUT do mixer do
  CRI Atom (o jogo escreve ganho 0 em quase todo slot no port; o runtime
  recalibra por tipo de som) + AGC com hang/teto + duck com rampa.

**Pendente (ordem do dono do projeto):**

- Voz do **narrador na cena de narração** (cutscene inicial): diagnóstico
  provou que o PCM chega contínuo ao mixer do CRI e não passa — o "portão"
  está no cálculo de ganho a montante ou no código SPU do mixer. Investigação
  em andamento (builds 75u8+; rastro por execução no log).
- **Cores das renderizações 3D** (superexposição de efeitos no gameplay;
  cutscenes corretas) — próxima frente.
- Ajustes finos (suavização, transições, desempenho/FPS) — **no final**,
  por diretriz do projeto.

O progresso dia a dia, com medidas e logs, é descrito nos relatórios internos
do projeto (`dia75_estado.md` e antecessores, não incluídos no repo).

---

## Como compilar

Pré-requisitos (é assim que este port é construído, em Windows):

- **Visual Studio Build Tools** (C/C++ x64; o projeto usa `vcvarsall.bat x64`)
  com **ninja** (vem no pacote do VS).
- **Python 3** (o lifter é Python).
- **RPCS3** (só uma vez, para decifrar o `EBOOT.BIN`).

Passos:

1. **Obtenha o seu dump do jogo** (BLUS31004). Nada derivado do disco é
   distribuído aqui — nem o ELF decifrado, nem o lift gerado.

2. **Decifre o executável do jogo** para ELF (o `EBOOT.BIN` é encriptado).
   Rota headless conhecida, usando o CLI do RPCS3:

   ```
   rpcs3.exe --decrypt EBOOT.BIN
   ```

   Resultado esperado: `EBOOT.elf`, ELF64 PPC64 big-endian, ~21 MB.

3. **Gere o lift** (tradução PPU → C). O output vai para uma pasta própria
   (neste projeto: `Port/lift`, fora do controle de versão — é derivado do
   binário do jogo):

   ```
   python tools/ppu_lifter.py --hle-stubs <stubs> EBOOT.elf -o ..\lift
   ```

   Veja `tools/ppu_lifter.py --help` para as opções (`--functions`, `--names`,
   `--hle-stubs`, `--insn-patches` etc.) e a seção de build do
   `game/CMakeLists.txt`, que espera `RECOMP_DIR` com o `ppu_recomp.h` e os
   fontes liftados.

4. **Configure e compile** (generator Ninja, build Release):

   ```
   cmake -B game/build_opt -G Ninja -DCMAKE_BUILD_TYPE=Release -DRECOMP_DIR=<caminho do lift>
   set LINK=/STACK:0x10000000
   ninja -C game/build_opt
   ```

   **Importante:** a variável `LINK=/STACK:0x10000000` (pilha de 256 MB para a
   thread principal) não é opcional neste port — o código liftado deste jogo
   usa pilha pesada e o exe trava sem isso.

---

## Como rodar

```
set PS3_VFS_ROOT=<pasta do jogo que contém PS3_GAME>
game\build_opt\SaintSeiyaRecomp.exe EBOOT.elf
```

- `PS3_VFS_ROOT` aponta para a pasta que contém `PS3_GAME` (com `USRDIR`,
  `PARAM.SFO` etc.).
- Os consertos de áudio estão **ligados por padrão no exe** (`PS3_AUDIO_SHUNT`,
  `PS3_BGM_FIX`); as variáveis existem para diagnóstico/desligar.
- Controles no teclado (leitor de pad sintético): setas = d-pad, `Z`/`X`/`A`/`S`
  = ✕/○/□/△, `Q`/`W` = L1/R1, `1`/`2` = L2/R2, `Enter` = START, `Tab` = SELECT.

---

## Estrutura relevante

| Caminho | O que é |
|---|---|
| `game/` | Programa principal + build (CMake/Ninja, `build_opt/`) |
| `libs/` | Stubs HLE: `audio/cellAudio.c` (AGC, mix), `video/cellGcmSys.c`, `video/rsx_d3d12_backend.c`, `font/cellFont.c` |
| `runtime/ppu/` | Runtime do guest: memória (`ppu_memory.h`), loader/ganhos de áudio (`ppu_loader.cpp`), syscalls |
| `runtime/spu/` | Jobs SPU do CRI Atom: DMA e sondas (`spu_dma.h`), `spurs_job.c` |
| `tools/` | `ppu_lifter.py` e utilitários de análise |
| `lift/` (não versionado) | Output do lifter (derivado do binário do jogo) |

## Licença e créditos

- Base: [ps3recomp](https://github.com/sp00nznet/ps3recomp) — MIT © Ned Heller /
  sp00nznet (veja [LICENSE](LICENSE) e [README_UPSTREAM.md](README_UPSTREAM.md)).
  As modificações deste repositório seguem a mesma licença.
- *Saint Seiya: Sanctuary Battle* é © Bandai Namco. Este projeto não distribui
  nenhum asset do jogo e existe como trabalho técnico pessoal; para jogar,
  você precisa do seu próprio disco.
