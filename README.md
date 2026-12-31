# Saint Seiya: Sanctuary Battle — PC and Nintendo Switch port

**English** | [Português (Brasil)](README.pt-BR.md)

By [@jcdark](https://github.com/jcdark) · [github.com/jcdark/Saint-Seiya-PS3Recomp-BLUS31004](https://github.com/jcdark/Saint-Seiya-PS3Recomp-BLUS31004)

A personal, in-development native port of the PS3 game *Saint Seiya: Sanctuary Battle* (BLUS31004) to **Windows**, with a **Nintendo Switch homebrew** build. The game's PowerPC code is translated to C++ ahead of time and compiled for each machine. **This is not an emulator.**

![Mestre Ares fighting in Versus mode](docs/screenshots/fight-mestre-ares.jpg)

> **No game content is in this repository**, apart from the screenshots on this page. There are no ready-made downloads either: you need your own copy of the disc. Read [What you can build from this repository](#what-you-can-build-from-this-repository) before you start.

## Contents

- [What the project does](#what-the-project-does)
- [Characters and skins](#characters-and-skins)
- [What you can build from this repository](#what-you-can-build-from-this-repository)
- [Build for Windows](#build-for-windows)
- [Build for Nintendo Switch](#build-for-nintendo-switch)
- [Character Creator](#character-creator)
- [Install a new character](#install-a-new-character)
- [Play with it in Versus mode](#play-with-it-in-versus-mode)
- [The recompiler app](#the-recompiler-app)
- [Controls](#controls)
- [Known issues](#known-issues)
- [Repository layout](#repository-layout)
- [License and credits](#license-and-credits)

## What the project does

| | Windows | Nintendo Switch |
|---|---|---|
| Status | Playable | Playable, experimental |
| Video | Direct3D 12 | deko3d |
| Resolution | 540p, 720p or 1080p | 720p |
| Frame rate | 30 or 60 fps | 30 fps target; heavy Story Mode scenes run at about 18–26 fps |
| Newest fighters (the ten restored from the disc) | Yes | Not yet |
| Characters made in the Character Creator | Yes | Not yet |

**Added to the original game**

- **1080p and 60 fps on Windows.** 1080p is real rendering, not an enlarged picture. The game's logic runs at 30 fps, so the 60 fps option draws an in-between frame for each pair. In the test at 1080p it held 60 fps in the menus and 52–59 in fights. Some scenes stay at 30.
- **Versus mode**, which the original game does not have: against the CPU or a second player, with a choice of time, rounds, difficulty, and 3D or 2.5D camera.
- **Stage selection** with 52 stages: 16 from the game and 36 brought from *Brave Soldiers* and *Soldiers' Soul*.
- **63 fighters** in the selection screen, up from 26, and extra skins for most of the originals.
- **Models from three games.** The *Visual* option switches the original cast between the *Sanctuary Battle*, *Brave Soldiers* and *Soldiers' Soul* models.
- **Character Creator**: turns a 3D model into a playable fighter.
- **Brazilian Portuguese voices**, both official lines from *Soldiers' Soul* and lines dubbed for this project.
- **More options**: subtitle and voice language, PlayStation or Xbox button icons, unlock all content, model viewer, brightness, window size, and shader preparation to avoid stutter.

| Versus options | Stage selection |
|---|---|
| ![Versus mode options](docs/screenshots/versus-options.jpg) | ![Stage selection](docs/screenshots/stage-select.jpg) |

| Seiya in the selection screen | Cassios, restored from the disc |
|---|---|
| ![Seiya in character selection](docs/screenshots/select-seiya.jpg) | ![Cassios in character selection](docs/screenshots/select-cassius.jpg) |

| Seiya against Cassios | Main menu |
|---|---|
| ![Seiya against Cassios](docs/screenshots/fight-seiya-cassius.jpg) | ![Main menu](docs/screenshots/game-menu.jpg) |

| Title screen | Pause menu in Versus mode |
|---|---|
| ![Title screen](docs/screenshots/game-title.jpg) | ![Versus pause menu](docs/screenshots/versus-pause.jpg) |

**On the Switch**

| Selection, on the console | Stage selection, on the console |
|---|---|
| ![Selection screen on the Switch](docs/screenshots/switch-console-select.jpg) | ![Stage selection on the Switch](docs/screenshots/switch-console-stage.jpg) |

| Shoko, in the Eden emulator | Shoko fighting, in the Eden emulator |
|---|---|
| ![Shoko in the selection screen](docs/screenshots/switch-select-shoko.jpg) | ![Shoko fighting](docs/screenshots/switch-fight-shoko.jpg) |

The history of the port, with measurements and the full bug tracker up to December 30, is in [docs/PROGRESS.md](docs/PROGRESS.md).

## Characters and skins

The Windows version has **63 fighters**: 26 original and 37 added. Nothing from the other games is distributed here.

### Original fighters

Each one can also use its *Brave Soldiers* and *Soldiers' Soul* models. Those two model sets are not counted below.

| Fighter | Costumes on the disc | Skins added | Total |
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
| Deathmask | 2 | 3 | **5** |
| Aiolia | 1 | 3 | **4** |
| Shaka | 1 | 2 | **3** |
| Dohko | 1 | 1 | **2** |
| Milo | 1 | 2 | **3** |
| Aiolos | 2 | 2 | **4** |
| Shura | 1 | 4 | **5** |
| Camus | 1 | 4 | **5** |
| Aphrodite | 1 | 3 | **4** |
| Kanon | 1 | 3 | **4** |
| Sorrento | 1 | 0 | **1** |
| Rhadamanthys | 1 | 0 | **1** |
| Sagittarius Seiya | 1 | 1 | **2** |
| Odin Seiya | 1 | 0 | **1** |

Two of the added skins were made for this project: Seiya "Tekaihen" and Hyoga "Midgar". The others come from *Soldiers' Soul*.

### Added fighters

- **Made for this project:** a new 3D model adapted to the game.
- **Migrated:** brought from another Saint Seiya game.
- **Restored:** already on the *Sanctuary Battle* disc, but not playable in the original game.

Every added fighter plays on top of an original one, which provides the rules and the CPU's behavior.

| Fighter | How it got here | Source | Built on | Skins | Notes |
|---|---|---|---|---|---|
| Tenma | Made for this project | Own 3D model | Seiya | 2 | Looks: V1 and V2 |
| Shoko | Made for this project | Own 3D model | Seiya | 1 |  |
| Geist | Made for this project | Own 3D model | Shina | 1 |  |
| Alberich | Migrated | Soldiers' Soul | Aiolos | 1 | Second special has a short reach, as in the source game |
| Bud | Migrated | Soldiers' Soul | Hyoga | 1 |  |
| Fenrir | Migrated | Soldiers' Soul | Deathmask | 1 |  |
| Hagen | Migrated | Soldiers' Soul | Shaka | 1 |  |
| Hilda | Migrated | Soldiers' Soul | Aphrodite | 1 |  |
| Mime | Migrated | Soldiers' Soul | Shun | 1 |  |
| Siegfried | Migrated | Soldiers' Soul | Ikki | 2 | Second look, without armor, made for this project |
| Syd | Migrated | Soldiers' Soul | Mu | 1 |  |
| Thor | Migrated | Soldiers' Soul | Aiolos | 1 |  |
| Poseidon | Migrated | Brave Soldiers | Aiolos | 1 | Playtested and approved |
| Hades | Migrated | Brave Soldiers | Aiolia | 1 | Some special-move particles missing |
| Athena | Migrated | Brave Soldiers | Shaka | 2 | Second look: Saori (personal build only). Some particles missing |
| Isaak | Migrated | Brave Soldiers | Hyoga | 1 | Some particles missing |
| Krishna | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Hypnos | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Thanatos | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Io | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Orpheus | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Aiacos | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Bian | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Ichi | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Kasa | Migrated | Brave Soldiers | Aiolia | 1 |  |
| Minos | Migrated | Brave Soldiers | Shun | 1 |  |
| Shion | Migrated | Brave Soldiers | Mu | 1 |  |
| Black Pegasus | Restored | *Sanctuary Battle* disc | Seiya | 1 |  |
| Black Dragon | Restored | *Sanctuary Battle* disc | Shiryu | 1 |  |
| Black Swan | Restored | *Sanctuary Battle* disc | Hyoga | 1 |  |
| Black Andromeda | Restored | *Sanctuary Battle* disc | Shun | 1 |  |
| Black Phoenix | Restored | *Sanctuary Battle* disc | Ikki | 1 |  |
| Black Eagle | Restored | *Sanctuary Battle* disc | Marin | 1 |  |
| Black Cobra | Restored | *Sanctuary Battle* disc | Shina | 1 |  |
| Misty | Restored | *Sanctuary Battle* disc | Mu | 1 | Uses Poseidon's moves, so it also needs Brave Soldiers |
| Black Lizard | Restored | *Sanctuary Battle* disc | Mu | 1 | Uses Poseidon's moves, so it also needs Brave Soldiers |
| Cassios | Restored | *Sanctuary Battle* disc | Aldebaran | 1 |  |

Poseidon is the only added fighter with a complete, approved playtest. The others pass the automatic checks, but most still need a full playtest.

**Mestre Ares**, shown on this page, is an example made with the Character Creator. It is not counted in the 63.

## What you can build from this repository

| Part | In this repository? |
|---|---|
| Runtime for Windows (sound, video, files, controls, 1080p, 60 fps) | Yes |
| Runtime and build scripts for the Switch | Yes |
| Character Creator and recompiler source code | Yes |
| Changes to the converted game code: Versus mode, the new menus, extra fighters | **No** |
| Model, dubbing, stage and art packages | **No** |

The last two contain, or are mixed with, pieces of the games, so they stay out. As a result, following the steps below gives you **the base game with this project's runtime**, without Versus mode or the extra fighters. The Character Creator and its installer need those missing packages too.

I build the full version from my own discs, and that process has been tested from the discs to a working Windows game. The Windows steps below, using only this repository and a decrypted `EBOOT.elf`, compile to a finished `.exe` in about 30 minutes on my PC. That `.exe` has not been played yet.

## Build for Windows

**You need**

- Your own dump of *Saint Seiya: Sanctuary Battle*, BLUS31004, version 01.00
- 64-bit Windows and about 30 GB of free space
- [Visual Studio Build Tools](https://visualstudio.microsoft.com/downloads/) with the C++ tools, which include CMake and Ninja
- [LLVM](https://github.com/llvm/llvm-project/releases), for `clang-cl`
- [Python 3](https://www.python.org/downloads/)
- [RPCS3](https://rpcs3.net/), used once to decrypt the game's executable

Run the commands in the **x64 Native Tools Command Prompt**, from the repository folder.

1. **Get the code.**

   ```bat
   git clone https://github.com/jcdark/Saint-Seiya-PS3Recomp-BLUS31004.git
   cd Saint-Seiya-PS3Recomp-BLUS31004
   ```

2. **Decrypt the executable.** Copy `PS3_GAME\USRDIR\EBOOT.BIN` from your dump to the folder above the repository, then run:

   ```bat
   rpcs3.exe --headless --decrypt ..\EBOOT.BIN
   ```

   This creates an `.elf` file next to it. Rename it to `EBOOT.elf`.

3. **List the imports.** The list of functions is already in `game\functions.json`.

   ```bat
   python tools\gen_imports.py ..\EBOOT.elf -o ..\imports.json
   ```

4. **Convert the game code to C++.** It takes several minutes, the result is a few gigabytes, and the converter needs a lot of memory (12 GB in one test).

   ```bat
   python tools\ppu_lifter.py ..\EBOOT.elf -o ..\lift --functions game\functions.json --hle-stubs ..\imports.json --code-end 0x1181D88
   ```

5. **Convert the sound and video programs.**

   ```bat
   python apps\Recomp-App\motor\spu_do_zero_v3.py ..\EBOOT.elf . ..\spu_work
   xcopy /E /I ..\spu_work\spu ..\lift\spu
   ```

6. **Compile.** The 256 MB stack set by `LINK` is required; without it the game crashes.

   ```bat
   set LINK=/STACK:0x10000000
   cmake -S game -B game\build_opt -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DPS3RECOMP_DIR="%CD%" -DRECOMP_DIR="%CD%\..\lift" -DSPU_DIR="%CD%\..\lift\spu" -DPORT_EXTENSIONS="%CD%\game\cmake\lift_o1.cmake" -DPS3RECOMP_FFMPEG_RUNTIME=OFF
   ninja -C game\build_opt
   ```

7. **Run.** `PS3_VFS_ROOT` is the folder that contains `PS3_GAME`.

   ```bat
   set PS3_VFS_ROOT=C:\path\to\your\dump
   set PS3_BGM_FIX=1
   set PS3_NULL_WRITE=2
   game\build_opt\SaintSeiyaRecomp.exe ..\EBOOT.elf
   ```

**Turn on 1080p and 60 fps:** in the full version, go to **Opções → Opções de Tela** (Options → Screen). In a build made only from this repository, that menu is missing; close the game and set `render=1080` and `quadros=60` under `[port]` in `port_opcoes.ini`, in the folder you start the game from.

## Build for Nintendo Switch

This build needs a console that already runs homebrew, or the Eden emulator. Finish the Windows build first: the Switch reuses its converted code.

> The runtime sources in this repository compile completely from a clean folder (188 of 188 files). Linking the final `.nro` from this repository alone has **not** been tested.

**You need**

- [devkitPro](https://devkitpro.org/wiki/Getting_Started) with the Switch tools, installed in `C:\devkitPro`, plus these packages: `switch-sdl2 switch-ffmpeg switch-dav1d switch-mesa switch-glad switch-libdrm_nouveau deko3d uam`
- LLVM in `C:\Program Files\LLVM`, and Python 3

1. **Put the runtime in place**, from the repository folder. The Switch versions of some files are already in `apps\Switch\fontes\ps3recomp`; this copies the rest without replacing them.

   ```bat
   for %d in (include libs runtime game third_party) do robocopy %d apps\Switch\fontes\ps3recomp\%d /E /XC /XN /XO /XD build_opt
   mkdir apps\Switch\build\obj
   mkdir apps\Port\ps3recomp-port\game\build_opt
   copy game\build_opt\ppu_hle_nids.cpp apps\Port\ps3recomp-port\game\build_opt\
   ```

2. **Compile.** `LIFT_DIR` is the folder with the converted code.

   ```bat
   set LIFT_DIR=C:/path/to/lift
   cd apps\Switch
   python ferramentas\constroi_v1.py tudo -j8
   python ferramentas\remendo_filme_v1.py
   ```

3. **Create the `.nro`.** Add a 256×256 JPEG as `apps\Switch\icone\icone_v1.jpg`, then run:

   ```bat
   copy C:\devkitPro\libnx\switch.specs build\switch_ordem_v2.specs
   set DEVKITPRO=C:/devkitPro
   set NX_DEKO=deko3d
   python ferramentas\liga_v20.py saintseiya
   ```

   The result is `build\saintseiya.nro`. Use a new name for each build. The version I use also has profile-based optimization (`constroi_pgo_v3.py`, `ordem_quente_v2.py`), which needs data recorded while playing.

4. **Prepare the SD card**, in `/switch/saintseiya/`:

   | Item | What it is |
   |---|---|
   | `saintseiya.nro` | The file from step 3 |
   | `EBOOT.elf` | The decrypted executable |
   | `jogo/PS3_GAME/` | Your game dump |
   | `fonte.ttf` | A TrueType font for the game's text |
   | `shaders_dk/` | Shaders converted on the PC |
   | `ambiente.txt` | The settings below |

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

5. **Convert the shaders.** The console cannot compile them. First, once, in `apps\Switch`:

   ```bat
   mkdir C:\tmp_deko3d\tmp
   mkdir build\passes_dk
   C:\devkitPro\tools\bin\uam.exe -s vert -o build\passes_dk\passe.dksh fontes\nx\dk\passe.vert
   for %f in (cena cor d16 d24 mostra prof) do C:\devkitPro\tools\bin\uam.exe -s frag -o build\passes_dk\%f.dksh fontes\nx\dk\%f.frag
   ```

   When a shader is missing, the game saves its source in `shaders_falta/`. Copy that folder from the card to `%APPDATA%\eden\sdmc\switch\saintseiya\` on the PC and run:

   ```bat
   python ferramentas\converte_dksh_v2.py
   python ferramentas\converte_dksh_v3.py
   ```

   Copy the `.dksh` files from `%APPDATA%\eden\sdmc\switch\saintseiya\shaders_dk` to `shaders_dk/` on the card, and then those from `build\shaders_dk_v3` over them. Repeat as you reach new scenes.

6. Open the homebrew menu and start the game.

## Character Creator

![Character Creator with the Mestre Ares model](docs/screenshots/creator-main.jpg)

The Character Creator is a Windows app that turns a 3D model into a fighter. Its interface is in Portuguese, so the button names below are given as they appear.

**To open it**, you need Python 3 with `numpy` and `Pillow`, and [Blender](https://www.blender.org/) to import models and animations. It also needs your game dump and the project's model packages, which are [not in this repository](#what-you-can-build-from-this-repository). With those in place, run `apps\Criador-App\Abrir.bat`.

1. **Load a model.** Click **Carregar modelo 3D…** and choose an FBX, GLB, GLTF or OBJ file, or a ZIP from Meshy or Tripo.
2. **Fit the skeleton**, in the **Esqueleto** tab. Drag the yellow points to the shoulders, elbows, knees and other joints. Both sides move together.
   - In **Tipo de esqueleto**, choose **Com asas** for a model with wings.
   - In **Partes que balançam**, tick what the model has: long clothes, cape, hair, tails, chain, scarf or helmet ornament. The part that will swing turns pink.
   - These options move parts the model already has; they do not create them.
3. Click **Aplicar esqueleto**. It takes about a minute and a half.
4. **Fix the colors**, in the **Cores** tab. Paint on the character or on the flat texture (**Malha aberta**), or adjust the whole texture.
5. **Choose the moves**, in the list on the right. Each of the 65 actions can use an animation from any fighter. Press ▶ to preview it. For special moves, you can also choose the particles. **[BS]** marks *Brave Soldiers* and **[AO]** marks *Soldiers' Soul*.
6. **Import animations**, in the **Animações** tab: FBX, GLB, GLTF, BVH or ZIP, with a human skeleton (Meshy, Mixamo, Unreal or 3ds Max). An imported animation is only used where you select it.
7. **Fill in the Dados tab:** name, title, group, size and cover image.
8. Click **Salvar personagem**. The fighter is saved as one `.cosmo` file.

| Skeleton with wing bones | Clothes and hair that swing (pink) |
|---|---|
| ![Skeleton editor with wings](docs/screenshots/creator-skeleton-wings.jpg) | ![Swinging parts in pink](docs/screenshots/creator-cloth-hair.jpg) |

| Painting the flat texture | Special move and its particles |
|---|---|
| ![Texture painting](docs/screenshots/creator-paint.jpg) | ![Special move preview](docs/screenshots/creator-special.jpg) |

![Animation import tab](docs/screenshots/creator-animations.jpg)

## Install a new character

Installing works on the **full Windows version**, 75x66 or newer. There is no install button yet, so it is done by command.

> **For now, the installer only takes the model, skeleton, colors, name, title and cover image.** Leave the moves, particles and size at their defaults. If any of them was changed, the installer stops and tells you. The fighter uses the base fighter's moves and voice, which means Seiya's for models you load yourself.

1. Close the game.
2. Do a trial run, which changes nothing:

   ```bat
   python apps\Criador-App\motor\instala_v1.py ensaio "MyCharacter.cosmo" "C:\path\to\the\game"
   ```

3. If it finishes without an error, install:

   ```bat
   python apps\Criador-App\motor\instala_v1.py grava "MyCharacter.cosmo" "C:\path\to\the\game"
   ```

- There are **4 slots** for new characters.
- Installing a character with the same name replaces the old one, in the same slot.
- Each installation first copies the files it changes to `antes_personagens_N`, inside the game folder. Each copy takes about 6 GB. To undo an installation, copy those files back.
- An uninstall command, reordering, and installing on the Switch do not exist yet.

## Play with it in Versus mode

1. Start the game and choose **Modo Versus** in the main menu.
2. Set the time, rounds, difficulty and camera, then choose **Iniciar luta**.
3. In the selection screen, installed characters come last. From Seiya, press **down once** to reach the end of the list.
4. Choose your fighter and then the opponent. For two players, press **Start** on the second controller.
5. Choose the stage and fight.

| Mestre Ares in the selection screen | Mestre Ares in a fight |
|---|---|
| ![Mestre Ares in the selection screen](docs/screenshots/select-mestre-ares.jpg) | ![Mestre Ares in a fight](docs/screenshots/fight-mestre-ares-2.jpg) |

## The recompiler app

![Recompiler app screen](docs/screenshots/recompiler.jpg)

This app is meant to take your own discs and produce a finished game, letting you choose which fighters, stages and skins to import.

**It is not ready to use.** The screen is a prototype and does not run anything yet. The engine behind it works by command for Windows and has produced a game that opens and fights, but it depends on data files that are not in this repository. The Switch part has not been written.

## Controls

| Game button | Keyboard |
|---|---|
| Directions | Arrow keys |
| ✕ / ○ / □ / △ | `Z` / `X` / `A` / `S` |
| L1 / R1 | `Q` / `W` |
| L2 / R2 | `1` / `2` |
| Start / Select | `Enter` / `Tab` |

Two XInput controllers are supported. `F9` restarts the game and `F11` toggles full screen.

## Known issues

- Some special-move particles are missing on Hades, Athena, Isaak and Bud.
- Characters made in the Creator can look much darker in the game than in the editor.
- Swinging clothes, hair and the other parts work in the Creator's preview, but have not been checked in a fight yet.
- Wings go through the floor when the character is lying down.
- The 60 fps option adds about 16 ms of delay.
- On the Switch, the menu may show a green patch, and heavy Story Mode scenes drop below 30 fps.

## Repository layout

| Path | What it is |
|---|---|
| `game/`, `libs/`, `runtime/` | The Windows port |
| `tools/` | Converters from PS3 code to C++ |
| `apps/Criador-App/` | Character Creator and installer |
| `apps/Recomp-App/` | Recompiler engine and prototype screen |
| `apps/ferramentas/` | Model and animation converters the apps use |
| `apps/Switch/` | Switch sources and build scripts |
| `docs/PROGRESS.md` | History, options and bug tracker |

## License and credits

- Port, Character Creator and recompiler app: [@jcdark](https://github.com/jcdark).
- Based on [ps3recomp](https://github.com/sp00nznet/ps3recomp), MIT © Ned Heller / sp00nznet. This project's changes use the same license. See [LICENSE](LICENSE) and [README_UPSTREAM.md](README_UPSTREAM.md).
- *Saint Seiya* © Masami Kurumada, Shueisha, Toei Animation. The games are © Bandai Namco. This is an unofficial fan project with no connection to them.
