# Os Cavaleiros do Zodíaco: Batalha do Santuário — port para PC e Nintendo Switch

[English](README.md) | **Português (Brasil)**

Por [@jcdark](https://github.com/jcdark) · [github.com/jcdark/Saint-Seiya-PS3Recomp-BLUS31004](https://github.com/jcdark/Saint-Seiya-PS3Recomp-BLUS31004)

Port nativo, pessoal e em desenvolvimento do jogo de PS3 *Saint Seiya: Sanctuary Battle* (BLUS31004) para **Windows**, com uma versão homebrew para **Nintendo Switch**. O código PowerPC do jogo é traduzido antes para C++ e compilado para cada aparelho. **Não é um emulador.**

![Mestre Ares lutando no Modo Versus](docs/screenshots/fight-mestre-ares.jpg)

> **Não há conteúdo do jogo neste repositório**, fora as fotos de tela desta página. Também não há nada pronto para baixar: você precisa da sua própria cópia do disco. Antes de começar, leia [O que dá para compilar com este repositório](#o-que-dá-para-compilar-com-este-repositório).

## Índice

- [O que o projeto faz](#o-que-o-projeto-faz)
- [Personagens e skins](#personagens-e-skins)
- [O que dá para compilar com este repositório](#o-que-dá-para-compilar-com-este-repositório)
- [Compilar para Windows](#compilar-para-windows)
- [Compilar para Nintendo Switch](#compilar-para-nintendo-switch)
- [Dois jogadores no Modo História](#dois-jogadores-no-modo-história)
- [Criador de Personagens](#criador-de-personagens)
- [Pôr no jogo](#pôr-no-jogo)
- [Jogar com ele no Modo Versus](#jogar-com-ele-no-modo-versus)
- [O aplicativo de recompilação](#o-aplicativo-de-recompilação)
- [Controles](#controles)
- [Problemas conhecidos](#problemas-conhecidos)
- [Organização do repositório](#organização-do-repositório)
- [Licença e créditos](#licença-e-créditos)

## O que o projeto faz

| | Windows | Nintendo Switch |
|---|---|---|
| Situação | Jogável | Jogável, experimental |
| Vídeo | Direct3D 12 | deko3d |
| Resolução | 540p, 720p ou 1080p | 720p |
| Quadros por segundo | 30 ou 60 | Meta de 30. A versão mais nova fez média de 29,96 no trecho mais pesado do Modo História, no emulador Eden; no console ainda não foi medida |
| Dois jogadores no Modo História | Sim | Sim, visto só no emulador |
| Lutadores mais novos (os dez recuperados do disco) | Sim | Na versão mais nova, sem teste |
| Personagens feitos no Criador | Sim | Sem teste |

**O que foi acrescentado ao jogo original**

- **1080p e 60 quadros no Windows.** O 1080p é desenhado de verdade, não é imagem ampliada. A lógica do jogo roda a 30, então a opção de 60 desenha um quadro intermediário entre cada dois. No teste em 1080p, ficou em 60 nos menus e entre 52 e 59 nas lutas. Algumas cenas continuam em 30.
- **Modo Versus**, que o jogo original não tem: contra a CPU ou um segundo jogador, com escolha de tempo, rounds, dificuldade e câmera 3D ou 2.5D.
- **Dois jogadores no Modo História**, nas escadas e contra o chefe de cada casa. Veja [Dois jogadores no Modo História](#dois-jogadores-no-modo-história).
- **Seleção de cenário** com 52 cenários: 16 do jogo e 36 trazidos do *Bravos Soldados* e do *Alma dos Soldados*.
- **63 lutadores** na tela de seleção, contra 26 no original, e skins extras para a maioria dos originais.
- **Modelos de três jogos.** A opção *Visual* troca o elenco original entre os modelos do *Batalha do Santuário*, do *Bravos Soldados* e do *Alma dos Soldados*.
- **Criador de Personagens**: transforma um modelo 3D em um lutador ou em uma skin nova, e edita os lutadores que já estão no seu jogo.
- **Vozes em português do Brasil**, tanto as oficiais do *Alma dos Soldados* quanto falas dubladas para este projeto.
- **Mais opções**: idioma de legendas e vozes, botões de PlayStation ou Xbox, liberar todo o conteúdo, visor de modelos, brilho, tamanho da janela e preparo dos shaders para evitar travadas.

| Opções do Versus | Seleção de cenário |
|---|---|
| ![Opções do Modo Versus](docs/screenshots/versus-options.jpg) | ![Seleção de cenário](docs/screenshots/stage-select.jpg) |

| Seiya na tela de seleção | Cássius, recuperado do disco |
|---|---|
| ![Seiya na seleção de personagem](docs/screenshots/select-seiya.jpg) | ![Cássius na seleção de personagem](docs/screenshots/select-cassius.jpg) |

| Seiya contra Cássius | Menu principal |
|---|---|
| ![Seiya contra Cássius](docs/screenshots/fight-seiya-cassius.jpg) | ![Menu principal](docs/screenshots/game-menu.jpg) |

| Tela-título | Menu de pausa do Modo Versus |
|---|---|
| ![Tela-título](docs/screenshots/game-title.jpg) | ![Menu de pausa do Versus](docs/screenshots/versus-pause.jpg) |

**No Switch**

| Seleção, no console | Seleção de cenário, no console |
|---|---|
| ![Tela de seleção no Switch](docs/screenshots/switch-console-select.jpg) | ![Seleção de cenário no Switch](docs/screenshots/switch-console-stage.jpg) |

| Shoko, no emulador Eden | Shoko lutando, no emulador Eden |
|---|---|
| ![Shoko na tela de seleção](docs/screenshots/switch-select-shoko.jpg) | ![Shoko lutando](docs/screenshots/switch-fight-shoko.jpg) |

O histórico do port, com as medições e a lista completa de defeitos até 30 de dezembro, está em [docs/PROGRESS.md](docs/PROGRESS.md) (em inglês).

## Personagens e skins

A versão de Windows tem **63 lutadores**: 26 originais e 37 acrescentados. Nada dos outros jogos é distribuído aqui.

### Lutadores originais

Cada um também pode usar os modelos do *Bravos Soldados* e do *Alma dos Soldados*. Esses dois conjuntos não entram na conta abaixo.

| Lutador | Trajes no disco | Skins acrescentadas | Total |
|---|---|---|---|
| Seiya | 6 | 10 | **16** |
| Shiryu | 6 | 8 | **14** |
| Hyoga | 5 | 11 | **16** |
| Shun | 5 | 8 | **13** |
| Ikki | 5 | 8 | **13** |
| Jabu | 1 | 0 | **1** |
| Marin | 1 | 3 | **4** |
| Shina | 1 | 3 | **4** |
| Jamian | 1 | 0 | **1** |
| Mu | 1 | 3 | **4** |
| Aldebaran | 1 | 2 | **3** |
| Saga | 2 | 3 | **5** |
| Máscara da Morte | 2 | 3 | **5** |
| Aiolia | 1 | 3 | **4** |
| Shaka | 1 | 2 | **3** |
| Dohko | 1 | 1 | **2** |
| Miro | 1 | 2 | **3** |
| Aiolos | 2 | 2 | **4** |
| Shura | 1 | 4 | **5** |
| Camus | 1 | 4 | **5** |
| Afrodite | 1 | 3 | **4** |
| Kanon | 1 | 3 | **4** |
| Sorento | 1 | 0 | **1** |
| Radamanthys | 1 | 0 | **1** |
| Seiya de Sagitário | 1 | 1 | **2** |
| Seiya de Odin | 1 | 0 | **1** |

Duas dessas skins foram feitas para este projeto: Seiya "Tekaihen" e Hyoga "Midgar". As outras vêm do *Alma dos Soldados*.

### Lutadores acrescentados

- **Feito para o projeto:** modelo 3D novo, adaptado ao jogo.
- **Migrado:** trazido de outro jogo dos Cavaleiros do Zodíaco.
- **Recuperado:** já estava no disco do *Batalha do Santuário*, mas não era jogável no original.

Todo lutador acrescentado funciona sobre um original, que fornece as regras e o comportamento da CPU.

| Lutador | Como entrou | Origem | Base | Skins | Observações |
|---|---|---|---|---|---|
| Tenma | Feito para o projeto | Modelo próprio | Seiya | 2 | Visuais: V1 e V2 |
| Shoko | Feito para o projeto | Modelo próprio | Seiya | 1 |  |
| Giste | Feito para o projeto | Modelo próprio | Shina | 1 |  |
| Alberich | Migrado | Soldiers' Soul | Aiolos | 1 | O segundo especial tem alcance curto, como no jogo de origem |
| Bado | Migrado | Soldiers' Soul | Hyoga | 1 |  |
| Fenrir | Migrado | Soldiers' Soul | Máscara da Morte | 1 |  |
| Hagen | Migrado | Soldiers' Soul | Shaka | 1 |  |
| Hilda | Migrado | Soldiers' Soul | Afrodite | 1 |  |
| Mime | Migrado | Soldiers' Soul | Shun | 1 |  |
| Siegfried | Migrado | Soldiers' Soul | Ikki | 2 | Segundo visual, sem armadura, feito neste projeto |
| Shido | Migrado | Soldiers' Soul | Mu | 1 |  |
| Thor | Migrado | Soldiers' Soul | Aiolos | 1 |  |
| Poseidon | Migrado | Brave Soldiers | Aiolos | 1 | Testado e aprovado |
| Hades | Migrado | Brave Soldiers | Aiolia | 1 | Faltam algumas partículas nos especiais |
| Atena | Migrado | Brave Soldiers | Shaka | 2 | Segundo visual: Saori (só na versão pessoal). Faltam algumas partículas |
| Isaak | Migrado | Brave Soldiers | Hyoga | 1 | Faltam algumas partículas |
| Krishna | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Hypnos | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Thanatos | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Io | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Orfeu | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Aiacos | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Bian | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Ichi | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Kasa | Migrado | Brave Soldiers | Aiolia | 1 |  |
| Minos | Migrado | Brave Soldiers | Shun | 1 |  |
| Shion | Migrado | Brave Soldiers | Mu | 1 |  |
| Pégaso Negro | Recuperado | Disco do *Batalha do Santuário* | Seiya | 1 |  |
| Dragão Negro | Recuperado | Disco do *Batalha do Santuário* | Shiryu | 1 |  |
| Cisne Negro | Recuperado | Disco do *Batalha do Santuário* | Hyoga | 1 |  |
| Andrômeda Negro | Recuperado | Disco do *Batalha do Santuário* | Shun | 1 |  |
| Fênix Negro | Recuperado | Disco do *Batalha do Santuário* | Ikki | 1 |  |
| Águia Negra | Recuperado | Disco do *Batalha do Santuário* | Marin | 1 |  |
| Cobra Negra | Recuperado | Disco do *Batalha do Santuário* | Shina | 1 |  |
| Misty | Recuperado | Disco do *Batalha do Santuário* | Mu | 1 | Usa os golpes do Poseidon; por isso precisa também do Brave Soldiers |
| Lagarto Negro | Recuperado | Disco do *Batalha do Santuário* | Mu | 1 | Usa os golpes do Poseidon; por isso precisa também do Brave Soldiers |
| Cássius | Recuperado | Disco do *Batalha do Santuário* | Aldebaran | 2 | O segundo visual, "Pégaso", é um modelo 3D feito para o projeto |

O Poseidon é o único acrescentado com teste completo de jogo aprovado. Os outros passam nas conferências automáticas, mas a maioria ainda precisa de um teste completo.

O **Mestre Ares**, que aparece nesta página, é um exemplo feito no Criador de Personagens. Ele não entra na conta dos 63.

## O que dá para compilar com este repositório

| Parte | Está neste repositório? |
|---|---|
| Runtime do Windows (som, vídeo, arquivos, controles, 1080p, 60 quadros) | Sim |
| Runtime e scripts de compilação do Switch | Sim |
| Código do Criador de Personagens e do aplicativo de recompilação | Sim |
| Modo Versus, dois jogadores no Modo História, menus e opções novos, seleção de cenário (16 cenários) | Sim, como uma lista de mudanças aplicada ao código que você converte |
| Pacotes com lutadores extras, skins, cenários importados, dublagem e artes dos títulos | **Não** |

Os passos abaixo geram **o jogo com o Modo Versus, dois jogadores no Modo História, as opções novas, 1080p e 60 quadros**, com os 26 lutadores originais e os 16 cenários do *Batalha do Santuário*. Algumas telas novas mostram os títulos do próprio jogo no lugar dos nossos.

Os pacotes têm material dos jogos, por isso ficam de fora. Sem eles, os lutadores extras e as skins não aparecem, e o Criador de Personagens não funciona. A ideia é que o aplicativo de recompilação crie esses pacotes a partir dos seus próprios discos; essa parte ainda não foi publicada.

A lista de mudanças, [`game/port_changes.json`](game/port_changes.json), só tem linhas deste projeto. Quando uma mudança reaproveita um trecho do código convertido, o arquivo guarda a posição dele, e não o texto.

Segui os passos de Windows a partir de uma cópia limpa deste repositório e de um `EBOOT.elf` já aberto. O código convertido, com as mudanças aplicadas, é igual ao da versão que eu jogo, fora comentários. Esse novo `.exe` ainda não foi jogado.

## Compilar para Windows

**Você precisa de**

- Sua própria cópia de *Saint Seiya: Sanctuary Battle*, BLUS31004, versão 01.00
- Windows de 64 bits e cerca de 30 GB livres
- [Visual Studio Build Tools](https://visualstudio.microsoft.com/downloads/) com as ferramentas de C++, que incluem CMake e Ninja
- [LLVM](https://github.com/llvm/llvm-project/releases), por causa do `clang-cl`
- [Python 3](https://www.python.org/downloads/)
- [RPCS3](https://rpcs3.net/), usado uma vez para abrir o executável do jogo

Rode os comandos no **x64 Native Tools Command Prompt**, a partir da pasta do repositório.

1. **Baixe o código.**

   ```bat
   git clone https://github.com/jcdark/Saint-Seiya-PS3Recomp-BLUS31004.git
   cd Saint-Seiya-PS3Recomp-BLUS31004
   ```

2. **Abra o executável do jogo.** Copie `PS3_GAME\USRDIR\EBOOT.BIN` da sua cópia para a pasta acima do repositório e rode:

   ```bat
   rpcs3.exe --headless --decrypt ..\EBOOT.BIN
   ```

   Isso cria um arquivo `.elf` ao lado. Mude o nome dele para `EBOOT.elf`.

3. **Liste as importações.** A lista de funções já está em `game\functions.json`.

   ```bat
   python tools\gen_imports.py ..\EBOOT.elf -o ..\imports.json
   ```

4. **Converta o código do jogo para C++.** Leva vários minutos, o resultado tem alguns gigabytes e o conversor usa bastante memória (12 GB em um teste).

   ```bat
   python tools\ppu_lifter.py ..\EBOOT.elf -o ..\lift --functions game\functions.json --hle-stubs ..\imports.json --code-end 0x1181D88
   ```

5. **Acrescente o Modo Versus e os menus novos** ao código convertido.

   ```bat
   python apps\Recomp-App\motor\correcoes_v2.py aplica ..\lift game\port_changes.json
   ```

   Ele confere cada mudança e para se o seu código convertido não for o esperado. Rode uma única vez em cada conversão.

6. **Converta os programas de som e vídeo.**

   ```bat
   python apps\Recomp-App\motor\spu_do_zero_v3.py ..\EBOOT.elf . ..\spu_work
   xcopy /E /I ..\spu_work\spu ..\lift\spu
   ```

7. **Compile.** A pilha de 256 MB definida em `LINK` é obrigatória; sem ela o jogo trava.

   ```bat
   set LINK=/STACK:0x10000000
   cmake -S game -B game\build_opt -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DPS3RECOMP_DIR="%CD%" -DRECOMP_DIR="%CD%\..\lift" -DSPU_DIR="%CD%\..\lift\spu" -DPORT_EXTENSIONS="%CD%\game\cmake\lift_o1.cmake" -DPS3RECOMP_FFMPEG_RUNTIME=OFF
   ninja -C game\build_opt
   ```

8. **Prepare a pasta do jogo.** Isto cria, a partir do seu disco, as imagens da seleção de cenário e os arquivos que o jogo espera depois da primeira instalação. Ele acrescenta uma pasta `game` ao lado de `PS3_GAME` e ocupa cerca de 4 GB quando não consegue criar um vínculo com o arquivo.

   ```bat
   python -m pip install numpy pillow
   python apps\Recomp-App\motor\prepara_versus_v1.py C:\caminho\da\sua\copia ..\art
   ```

9. **Abra o jogo.** `PS3_VFS_ROOT` é a pasta que contém `PS3_GAME`.

   ```bat
   set PS3_VFS_ROOT=C:\caminho\da\sua\copia
   set PS3_ARTE_DIR=%CD%\..\art
   set PS3_AUDIO_SHUNT=1
   set PS3_BGM_FIX=1
   set PS3_NULL_WRITE=2
   set PS3_GCM_FLIP_TAKE=0
   set PS3_GCM_FLIP_WATCHDOG=300
   set PS3_JOIN_TIMEOUT=3000
   set PS3_VERBOSE=0
   game\build_opt\SaintSeiyaRecomp.exe ..\EBOOT.elf
   ```

**Ligar 1080p e 60 quadros:** vá em **Opções → Opções de Tela**.

## Compilar para Nintendo Switch

Esta versão precisa de um console que já rode homebrew, ou do emulador Eden. Termine antes a compilação do Windows: o Switch aproveita o código convertido por ela.

> O runtime deste repositório compila inteiro a partir de uma pasta limpa (188 de 188 arquivos). Montar o `.nro` final só com este repositório **não** foi testado.

**Você precisa de**

- [devkitPro](https://devkitpro.org/wiki/Getting_Started) com as ferramentas de Switch, instalado em `C:\devkitPro`, mais estes pacotes: `switch-sdl2 switch-ffmpeg switch-dav1d switch-mesa switch-glad switch-libdrm_nouveau deko3d uam`
- LLVM em `C:\Program Files\LLVM`, e Python 3

1. **Ponha o runtime no lugar**, a partir da pasta do repositório. As versões de Switch de alguns arquivos já estão em `apps\Switch\fontes\ps3recomp`; isto copia o resto sem trocá-las.

   ```bat
   for %d in (include libs runtime game third_party) do robocopy %d apps\Switch\fontes\ps3recomp\%d /E /XC /XN /XO /XD build_opt
   mkdir apps\Switch\build\obj
   mkdir apps\Port\ps3recomp-port\game\build_opt
   copy game\build_opt\ppu_hle_nids.cpp apps\Port\ps3recomp-port\game\build_opt\
   ```

2. **Compile.** `LIFT_DIR` é a pasta com o código convertido.

   ```bat
   set LIFT_DIR=C:/caminho/do/lift
   cd apps\Switch
   python ferramentas\constroi_v1.py tudo -j8
   python ferramentas\remendo_filme_v1.py
   ```

3. **Monte o `.nro`.** Ponha uma imagem JPEG de 256×256 em `apps\Switch\icone\icone_v1.jpg` e rode:

   ```bat
   copy C:\devkitPro\libnx\switch.specs build\switch_ordem_v2.specs
   set DEVKITPRO=C:/devkitPro
   set NX_DEKO=deko3d
   python ferramentas\liga_v20.py saintseiya
   ```

   O resultado é `build\saintseiya.nro`. Use um nome novo a cada compilação. A versão que eu uso também tem otimização por perfil (`constroi_pgo_v3.py`, `ordem_quente_v2.py`), que precisa de dados gravados durante o jogo.

4. **Prepare o cartão SD**, em `/switch/saintseiya/`:

   | Item | O que é |
   |---|---|
   | `saintseiya.nro` | O arquivo do passo 3 |
   | `EBOOT.elf` | O executável aberto |
   | `jogo/PS3_GAME/` | A sua cópia do jogo |
   | `fonte.ttf` | Uma fonte TrueType para os textos do jogo |
   | `shaders_dk/` | Shaders convertidos no PC |
   | `ambiente.txt` | As configurações abaixo |

   ```ini
   PS3_VFS_ROOT=sdmc:/switch/saintseiya/jogo
   PS3_FONT_FILE=fonte.ttf
   PS3_AUDIO_SHUNT=1
   PS3_BGM_FIX=1
   PS3_NULL_WRITE=2
   PS3_GCM_FLIP_TAKE=0
   PS3_GCM_FLIP_WATCHDOG=300
   PS3_JOIN_TIMEOUT=3000
   PS3_NO_GUEST_PTR_TRAP=1
   NX_VIDEO=deko3d
   GCM_FIFO_SEGMENT=0x10000
   ```

5. **Converta os shaders.** O console não consegue compilá-los. Primeiro, uma única vez, em `apps\Switch`:

   ```bat
   mkdir C:\tmp_deko3d\tmp
   mkdir build\passes_dk
   C:\devkitPro\tools\bin\uam.exe -s vert -o build\passes_dk\passe.dksh fontes\nx\dk\passe.vert
   for %f in (cena cor d16 d24 mostra prof) do C:\devkitPro\tools\bin\uam.exe -s frag -o build\passes_dk\%f.dksh fontes\nx\dk\%f.frag
   ```

   Quando falta algum shader, o jogo grava o código dele em `shaders_falta/`. Copie essa pasta do cartão para `%APPDATA%\eden\sdmc\switch\saintseiya\` no PC e rode:

   ```bat
   python ferramentas\converte_dksh_v2.py
   python ferramentas\converte_dksh_v3.py
   ```

   Copie os arquivos `.dksh` de `%APPDATA%\eden\sdmc\switch\saintseiya\shaders_dk` para `shaders_dk/` no cartão e, por cima, os de `build\shaders_dk_v3`. Repita ao chegar a cenas novas.

6. Abra o menu de homebrew e inicie o jogo.

## Dois jogadores no Modo História

![O segundo jogador escolhe um lutador na Casa de Touro](docs/screenshots/story-p2-menu.jpg)

Em cada casa, na escada e na luta contra o chefe, o aviso "Pressione START P2" pisca no canto superior direito. Não é preciso recomeçar a fase.

1. Aperte **Start** no segundo controle. A luta para e abre uma janela.
2. Escolha o lutador com as setas para cima e para baixo e confirme com ✕. ○ fecha a janela. O lutador que o jogador 1 está usando não aparece na lista.
3. O segundo lutador entra e fica até o fim da casa. Os dois jogadores não se ferem nem atravessam um ao outro.

A câmera mantém os dois na tela. Quando a distância chega ao máximo que ela mostra, nenhum dos dois se afasta mais até o outro se aproximar.

Se um dos dois cair, ele levanta depois de 8 segundos com metade da vida, desde que o outro continue de pé.

| Casa | Quem o segundo jogador pode ser |
|---|---|
| Áries, Touro, Gêmeos, Sagitário, Capricórnio | Seiya, Shiryu, Hyoga, Shun |
| Câncer | Seiya, Shiryu |
| Leão | Seiya, Cássius |
| Virgem | Shun, Seiya, Shiryu, Ikki |
| Libra | Seiya, Shun, Shiryu |
| Escorpião | Seiya, Shiryu, Hyoga |
| Aquário | Seiya, Hyoga, Shun |
| Peixes | Seiya, Shun |
| Salão do Mestre e a luta final | Seiya, Marin |

![Ikki e Shun contra o Shaka](docs/screenshots/story-p2-fight.jpg)

O Cássius precisa do pacote com os lutadores extras, que [não está neste repositório](#o-que-dá-para-compilar-com-este-repositório).

## Criador de Personagens

![Criador de Personagens com a skin Pégaso do Cássius](docs/screenshots/creator-main-v3.jpg)

O Criador de Personagens é um aplicativo para Windows que transforma um modelo 3D em um lutador ou em uma skin, e edita os que já estão no seu jogo.

**Para abrir**, você precisa de Python 3 com `numpy` e `Pillow`, e do [Blender](https://www.blender.org/) para importar modelos e animações. Ele também precisa da sua cópia do jogo e dos pacotes de modelos do projeto, que [não estão neste repositório](#o-que-dá-para-compilar-com-este-repositório). Com isso no lugar, abra `apps\Criador-App\Abrir.bat`. Ele pede a pasta onde o jogo está instalado e lista todos os lutadores que encontrar nela.

1. **Carregue um modelo.** Clique em **Carregar modelo 3D…** e escolha um arquivo FBX, GLB, GLTF ou OBJ, ou um ZIP do Meshy ou do Tripo.
2. **Ajuste o esqueleto**, na aba **Esqueleto**. Arraste os pontos amarelos para os ombros, cotovelos, joelhos e outras juntas. Os dois lados se movem juntos.
   - Em **Tipo de esqueleto**, escolha **Com asas** se o modelo tiver asas.
   - Em **Partes que balançam**, marque o que o modelo tem: roupa longa, capa, cabelo, caudas, corrente, cachecol ou enfeite do elmo. A parte que vai balançar fica rosa.
   - Essas opções movem o que o modelo já tem; não criam peças.
3. Clique em **Aplicar esqueleto**. Leva cerca de um minuto e meio.
4. **Corrija as cores**, na aba **Cores**. Pinte no personagem ou na textura aberta (**Malha aberta**), ou ajuste a textura inteira.
5. **Escolha os movimentos**, na lista à direita. Cada uma das 65 ações pode usar a animação de qualquer lutador. Aperte ▶ para ver. Nos especiais, você também escolhe as partículas. **[BS]** indica *Bravos Soldados* e **[AO]** indica *Alma dos Soldados*.
6. **Importe animações**, na aba **Animações**: FBX, GLB, GLTF, BVH ou ZIP, com esqueleto humano (Meshy, Mixamo, Unreal ou 3ds Max). A animação importada só vale onde você a escolher.
7. **Preencha a aba Dados:** nome, título, grupo, tamanho e imagem de capa.
8. Clique em **Salvar**. O lutador fica em um único arquivo `.cosmo`. Para usá-lo, veja [Pôr no jogo](#pôr-no-jogo).

| Esqueleto com ossos de asa | Roupa e cabelo que balançam (rosa) |
|---|---|
| ![Editor de esqueleto com asas](docs/screenshots/creator-skeleton-wings.jpg) | ![Partes que balançam em rosa](docs/screenshots/creator-cloth-hair.jpg) |

| Pintura na textura aberta | Especial e suas partículas |
|---|---|
| ![Pintura da textura](docs/screenshots/creator-paint.jpg) | ![Prévia de um especial](docs/screenshots/creator-special.jpg) |

![Aba de importar animações](docs/screenshots/creator-animations.jpg)

## Pôr no jogo

Funciona na **versão completa de Windows**, 75x69. Feche o jogo antes.

![Escolha entre trocar a aparência, só skin e personagem novo](docs/screenshots/creator-save.jpg)

**Para dar uma skin a um lutador que você já tem**, abra a aba **No jogo**, clique no nome dele, depois em **Nova skin…**, e escolha o modelo 3D. Ajuste o esqueleto e as cores como mostrado acima.

**Para editar o que já está no jogo**, abra o lutador na aba **No jogo** e clique em uma das aparências.

Quando terminar:

1. Clique em **Pôr no jogo…** e escolha:
   - **Trocar a aparência**: entra no lugar da que você abriu.
   - **Só skin**: acrescenta uma aparência ao lutador que você escolher. No jogo, ela fica em **Mudar Forma**.
   - **Personagem novo**: entra na lista do Versus. Há 4 vagas.
2. Clique em **Conferir**. Ele confere tudo e não muda nada.
3. Clique em **Gravar no jogo**. Leva cerca de um minuto.

Na mesma aba dá para renomear ou tirar as skins acrescentadas e mudar o nome e o título dos lutadores acrescentados. **Desfazer a última gravação** volta um passo; só a última fica guardada, em `antes_criador`, dentro da pasta do jogo.

**O que ainda não vai para o jogo**

- Movimentos, partículas e tamanho. O lutador fica com os golpes e a voz do dono do esqueleto que ele usa.
- Asas e partes que balançam só funcionam no esqueleto do Seiya, e ficam paradas em uma skin.
- O nome e a foto de seleção dos 26 lutadores originais não podem ser mudados.
- Não há instalador para o Switch.

## Jogar com ele no Modo Versus

1. Abra o jogo e escolha **Modo Versus** no menu principal.
2. Ajuste tempo, rounds, dificuldade e câmera, e escolha **Iniciar luta**.
3. Na tela de seleção, os personagens instalados ficam no fim da lista. A partir do Seiya, aperte **uma vez para baixo** para chegar ao último.
4. Escolha o seu lutador e depois o adversário. Para dois jogadores, aperte **Start** no segundo controle.
5. Escolha o cenário e lute.

| Mestre Ares na tela de seleção | Mestre Ares em uma luta |
|---|---|
| ![Mestre Ares na tela de seleção](docs/screenshots/select-mestre-ares.jpg) | ![Mestre Ares em uma luta](docs/screenshots/fight-mestre-ares-2.jpg) |

## O aplicativo de recompilação

![Tela do aplicativo de recompilação](docs/screenshots/recompiler.jpg)

A ideia deste aplicativo é ler os seus próprios discos e gerar o jogo pronto, com a escolha dos lutadores, cenários e skins a importar.

**Ele ainda não está pronto para uso.** A tela é um protótipo e não executa nada. O motor por trás dela funciona por comando para Windows e já gerou um jogo que abre e luta, mas depende de arquivos de dados que não estão neste repositório. A parte do Switch ainda não foi escrita.

## Controles

| Botão do jogo | Teclado |
|---|---|
| Direções | Setas |
| ✕ / ○ / □ / △ | `Z` / `X` / `A` / `S` |
| L1 / R1 | `Q` / `W` |
| L2 / R2 | `1` / `2` |
| Start / Select | `Enter` / `Tab` |

Dois controles XInput funcionam. `F9` reinicia o jogo e `F11` alterna a tela cheia.

## Problemas conhecidos

- Faltam algumas partículas dos especiais de Hades, Atena, Isaak e Bado.
- Personagens feitos no Criador podem ficar bem mais escuros no jogo do que no editor.
- Roupa, cabelo e as outras partes que balançam funcionam na prévia do Criador, mas ainda não foram conferidas em uma luta.
- As asas atravessam o chão quando o personagem está caído.
- A opção de 60 quadros acrescenta cerca de 16 ms de atraso.
- Os golpes especiais agora alcançam até onde vai o efeito desenhado na tela. A mudança vale para todos os lutadores e ainda precisa de teste em luta.
- No Switch, o menu pode mostrar uma mancha verde.

## Organização do repositório

| Pasta | O que é |
|---|---|
| `game/`, `libs/`, `runtime/` | O port de Windows |
| `tools/` | Conversores do código de PS3 para C++ |
| `apps/Criador-App/` | Criador de Personagens |
| `apps/Recomp-App/` | Motor de recompilação e tela de protótipo |
| `apps/ferramentas/` | Conversores de modelos e animações usados pelos aplicativos |
| `apps/Switch/` | Código e scripts de compilação do Switch |
| `docs/PROGRESS.md` | Histórico, opções e lista de defeitos |

## Licença e créditos

- Port, Criador de Personagens e aplicativo de recompilação: [@jcdark](https://github.com/jcdark).
- Baseado no [ps3recomp](https://github.com/sp00nznet/ps3recomp), MIT © Ned Heller / sp00nznet. As mudanças deste projeto usam a mesma licença. Veja [LICENSE](LICENSE) e [README_UPSTREAM.md](README_UPSTREAM.md).
- *Os Cavaleiros do Zodíaco* © Masami Kurumada, Shueisha, Toei Animation. Os jogos são © Bandai Namco. Este é um projeto de fã, não oficial e sem ligação com eles.
