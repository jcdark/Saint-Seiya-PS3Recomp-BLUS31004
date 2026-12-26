# Saint Seiya PS3Recomp BLUS31004

A **personal, in-development PC port** of *Saint Seiya: Sanctuary Battle*
(Os Cavaleiros do Zodíaco: Batalha do Santuário, BLUS31004, PS3) to Windows,
using **static recompilation** — the game's PowerPC code is translated to
C/C++ ahead of time and compiled natively. **This is not an emulator.**

The engine behind this port is
[ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT, by sp00nznet /
Ned Heller): runtime libraries, HLE stubs for `cellAudio`/`cellGcm`/`cellFont`/
SPURS, and the PPU→C lifter. This repository contains the **runtime
modifications and fixes made for this specific game** (75+ days of work).
The upstream README is preserved at [README_UPSTREAM.md](README_UPSTREAM.md).

> **This repository contains NO game content.** You need your own copy of the
> BLUS31004 disc. See [Building](#building).

---

## Progress (Dec 26, 2026, build 75x16)

**The game is now playable** (owner's words): boots reach in-engine battles
(Seiya × Mu, health bar and dialogue) cleanly, the cutscenes have proper
video and audio, the 3D render colors are correct and, since build 75x7,
the tested stage (Taurus House) runs at ~29 fps.

**Working:**

- Full boot up to **gameplay**: title screen with music and video, navigable
  menu, cutscenes with video and audio, in-engine battles.
- **3D render colors correct** (owner-confirmed, build 75w1): the PSO cache
  key ignored fragment-program constants (every draw received the first
  draw's lighting), and shadow depth textures were discarded on bind (the
  whole scene rendered inside shadow). Constants are now part of the draw
  state and shadows use depth comparison.
- **Mesh holes and loud looped ambience fixed** (build 75w2, owner-approved
  Dec 26: the audio error is gone, the graphics improved).
- Audio: background music, sound effects, movies with audio, **narrator
  voice in cutscenes** (stream-set classification, build 75u11) and cutscene
  music at fixed 0.30 gain (build 75u12) — both owner-approved by ear.
- **Menu music volume honored** (build 75x13/75x14; owner's verdict pending):
  the music slider is applied after the leveler, so the voice is untouched
  (simulated: 7 = -3.1 dB, 3 = -10.5 dB).
- **Performance** (builds 75x1–75x7): the ~15 fps floor was the port's own
  video thread, not the game's code — textures are checked once per batch,
  non-indexed draws take the indexed path (a 256-vertex batch becomes one
  draw), vertices are copied once each and the vector float ops use FMA3.
  Taurus House stage: 14.9 fps (75w2) → 29.5 fps (75x6/75x7). It also fixes
  bars, subtitles and brightness vanishing while walking in the stage (the
  frame was hitting `MAX_VERTICES`).
- Stability: the crash at fight start / ~3-min aborts had a single root
  cause — the silent "audio shunt" client was writing 256 B per block over
  a guest vtable table. It was removed (build 75w1); boot 336 ran 240 s
  clean to the battle.
- Stalls: the disk shader bytecode cache brought the longest scene stall
  from 3.25 s to 0.33 s (boots 333 → 335). The optional **shader
  preparation** (build 75sh2) compiles the game's on-disc shader programs
  into that cache at startup: same scene, empty cache, longest pause
  2.56 s → 0.21 s, 94 shaders compiled during play → 1 (hit rate 93/94).
- **Brightness slider** (builds 75x13–75x15; owner's verdict pending): the
  game's gamma setting (1.20 at the left end, 0.80 at the right) is applied
  right before the present as `out = in^(gamma / 1.12)`; the default (80)
  leaves the image untouched and sliding right brightens it.
- **Options** (builds 75x8–75x16): subtitle language, audio language, PS3 or
  Xbox button icons, window size and content unlocking, in the game's own
  menus and in the window's menu bar — see [Options](#options). In 75x15 the
  new Screen/Unlock lines came out at doubled positions on the owner's
  screen (the game adds the requested position to the animation element's);
  build 75x16 sends only the difference and is awaiting the owner's test.
- **Brazilian Portuguese dubbing** (build 75x11+): an optional, external
  dubbing pack (not distributed here) loaded through the game's own
  patch-data path; anything missing from it falls back to the original
  Japanese. Owner-approved in game (boots 378–380: `DEMO_00` and `DEMO_02`
  fully dubbed; without the dubbed movie the original plays).

**Pending (in the project owner's priority order):**

- Owner's verdict on build **75x16** (compiled Dec 26, 12:38, build exit 0;
  not yet played): layout of the new lines in the Screen options (8 lines)
  and in the **Unlock Content** screen (9 lines), the brightness line's
  arrows, the ES title art — on top of the 75x15 items (brightness in the
  right direction, **audio** line in the Sound options, remembered window
  size).
- Owner's verdict on the **button icons** (PS3/Xbox) and on the optional
  **character color adjustment** (`PS3_COR_GAMA` / `PS3_COR_SAT`).
- Voice and sound-effect sliders still ignore the in-game Sound menu (the
  fixed voice target is what bypasses it; wiring it awaits the owner's
  go-ahead).
- Dubbing: dialogue does not wait for a longer dubbed line; the special-move
  unlock bits are unverified in a fight.
- Residual ~0.2–0.3 s pauses at stage entry (not shader, pipeline or
  texture) and on pipelines never seen before in new scenes; the ~1–1.7 s
  sound-ahead residual was not re-measured after the Dec 26 performance
  work.
- Gallery (Galeria) re-test after the recent fixes.
- Fine tuning (smoothing, transitions, performance/FPS) — **last**, by
  project directive.

The day-by-day progress, with measurements and logs, lives in the project's
internal reports (not included in this repository).

---

## Bug tracker

| Bug | Status | Notes |
|---|---|---|
| No background music anywhere (title/menu/gameplay) | Fixed | Ported CRI mixer writes gain 0 to nearly every slot; runtime recalibrates slot gains per sound type (`PS3_BGM_FIX`). |
| Right audio channel silent | Fixed | Mono duplication in the final mix path. |
| Volume constantly rising/falling ("pumping") | Fixed | AGC with hang/slow-descent plus a ramped duck (builds 75u6–75u7). |
| Narrator voice inaudible in narration cutscenes | Fixed (75u11) | Port swapped track gains: voice track at 0.045, background at 0.9. Streams are now classified by set; first slot of a 6-stream cutscene = voice at 0.9. Owner-approved (boot 332). |
| Cutscene background music too quiet against the voice | Fixed (75u12) | Cutscene music at fixed 0.30 gain without ducking (`PS3_DEMO_MUSIC_GAIN`). Owner-approved (boot 333). |
| Menu options invisible (cursor sound, nothing drawn) | Fixed | UI now renders over the 3D backdrop; menu and difficulty screen are shown and selectable. |
| Freeze in the Throne Room (House of Aries) | Fixed | Guest-memory page-guard (`D75P`/`D75R`). |
| Characters in T-pose instead of the loading animation | Fixed | RSX/D3D12 backend fix. |
| Cutscenes without subtitles | Fixed | Owner-confirmed. |
| 3D render colors broken in gameplay (wrong lighting, everything shadowed) | Fixed (75w1) | Two causes: the PSO cache key ignored fragment-program constants (first draw's lighting applied to all draws), and shadow depth textures were discarded on bind. Constants are per-draw now; shadows use depth comparison. **Owner-confirmed correct.** |
| Crash at fight start / abort ~3 min into manual play (`dtor-not-toc`) | Fixed (75w1) | Root cause: the silent audio "shunt" client wrote 256 B per mix block over a guest vtable table (pure-virtual abort). Shunt removed. Boot 336 ran clean to the Seiya × Mu battle. |
| Multi-second stalls (sound ~4 s ahead of the scene) | Mostly fixed | Shader-compile stalls eliminated by the disk shader cache (longest stall 3.25 s → 0.33 s, boots 333→335) and by the optional shader preparation (75sh2): same scene with an empty cache, longest pause 2.56 s → 0.21 s. Remaining: ~0.2–0.3 s pauses at stage entry and on never-seen pipelines in new scenes; the ~1–1.7 s sound-ahead residual was not re-measured after the Dec 26 performance work. |
| Mesh holes (floor/characters) — long strips losing a quad per seam | Fixed (75w2) | Strip batches of ≤256 vertices were rebuilt from scratch; `strip_join` seams consecutive batches. Owner-approved Dec 26. |
| Loud looped ambience (waterfall/wind) over cutscene audio | Fixed (75w2) | Looped ambience was promoted to voice gain 0.9; 20000/22050 Hz slots now use a low fixed gain (`PS3_AMB_GAIN`, 0.03). Owner-confirmed Dec 26: the audio error is gone. |
| Music/voice balance outside cutscenes | In testing | Candidate: fixed 0.30 music; no-rebuild test launcher, owner's ear pending. |
| Gallery (Galeria) images/subscreens missing | Open | Reported Dec 25; not re-tested after the recent fixes. |
| Low FPS in heavy scenes (~19–30 fps) | Improved (75x1–75x7) | The bottleneck was the port's video thread, not the game's code: per-use texture checks, the non-indexed draw path, per-vertex copies and scalar vector-float ops. Taurus House stage 14.9 → 29.5 fps (title-bar averages, boots 337 → 340/342). Not verified: other stages, bosses, long sessions. Further tuning stays last, by owner's directive. |
| Brightness slider had no effect | Fixed (75x13–75x15), owner's verdict pending | `cellVideoOutSetGamma` was stored and never used. The present now applies `out = in^(gamma / 1.12)` (game range: 1.20 at the left end, 0.80 at the right; default 80 = untouched). `test_avconf_gamma` walks the whole bar. |
| In-game music volume ignored | Fixed (75x13/75x14), owner's verdict pending | The port replaced the music gain with a fixed value. The music is now scaled by the menu value after the leveler, so the voice is untouched. Voice and effect sliders are still ignored (open; needs the owner's go-ahead). |
| Seiya's red too dark and contrasted | Optional adjustment (75y1/75y2cor), owner's verdict pending | Cause: the character shader multiplies the texture by itself, darkening the midtones — the game's own math, with no PS3/RPCS3 reference capture to compare. `PS3_COR_GAMA` (> 1 brightens) and `PS3_COR_SAT` (> 1 saturates), range 0.5–2.5, default 1.0 = shader untouched; HUD, sky and scenery excluded. |
| Interface locked to Japanese audio, PS3 icons and locked content | Done (75x8–75x16) | Subtitle and audio language, PS3/Xbox button icons, unlock content (except DLC), window size — see [Options](#options). |
| New Screen / Unlock Content lines drawn at doubled positions (75x15) | Fixed (75x16), awaiting owner test | The game adds the requested position to the animation element's (`OPTION.ems`), and in texts the cell offset to the element's; 75x15 sent the final position, and the brightness line lost its arrows. Only the difference is sent now: Screen = 8 lines of 48 px, Unlock = 9 lines of 42 px, all between y 199 and 535 (the Sound screen never had the error). Offline self-test with the real drawing code and the game's position table: 25 cases pass; 75x15 fails them with the same numbers as the owner's captures. |
| Dubbed dialogue lines cut off | Open | The dialogue does not wait for a longer dubbed line: the next one starts ~0.6 s after the end of the *original* line (a line stretched from 3.2 s to 6.3 s was cut at 3.8 s). |
| Resolution above 720p | Open | The game draws at 1280x720; the in-game Resolution line and the window modes (1x, 2x, fullscreen, 1080p) only scale the image. |

---

## Building

Prerequisites (this is how this port is actually built, on Windows):

- **Visual Studio Build Tools** (x64 C/C++; the project uses
  `vcvarsall.bat x64`) including **ninja**.
- **Python 3** (the lifter is Python).
- **RPCS3** (used once, to decrypt `EBOOT.BIN`).

Steps:

1. **Get your own game dump** (BLUS31004). Nothing derived from the disc is
   distributed here — not the decrypted ELF, not the generated lift.

2. **Decrypt the game executable** to ELF (`EBOOT.BIN` is encrypted).
   Known headless route, via the RPCS3 CLI:

   ```
   rpcs3.exe --decrypt EBOOT.BIN
   ```

   Expected result: `EBOOT.elf`, a valid ~21 MB big-endian PPC64 ELF64.

3. **Generate the lift** (PPU → C translation). The output goes to its own
   folder (in this project: `Port/lift`, kept out of version control — it is
   derived from the game binary):

   ```
   python tools/ppu_lifter.py --hle-stubs <stubs> EBOOT.elf -o ..\lift
   ```

   See `tools/ppu_lifter.py --help` for the options (`--functions`,
   `--names`, `--hle-stubs`, `--insn-patches`, etc.) and the build section of
   `game/CMakeLists.txt`, which expects `RECOMP_DIR` to hold `ppu_recomp.h`
   and the lifted sources.

4. **Configure and build** (Ninja generator, Release build):

   ```
   cmake -B game/build_opt -G Ninja -DCMAKE_BUILD_TYPE=Release -DRECOMP_DIR=<path to lift>
   set LINK=/STACK:0x10000000
   ninja -C game/build_opt
   ```

   **Important:** `LINK=/STACK:0x10000000` (a 256 MB main-thread stack) is
   **not optional** in this port — this game's lifted code is stack-heavy and
   the exe crashes without it.

---

## Running

```
set PS3_VFS_ROOT=<folder that contains PS3_GAME>
game\build_opt\SaintSeiyaRecomp.exe EBOOT.elf
```

- `PS3_VFS_ROOT` points to the folder containing `PS3_GAME` (with `USRDIR`,
  `PARAM.SFO`, etc.).
- The audio fixes are **enabled by default in the exe** (`PS3_BGM_FIX`); the
  variables remain for diagnostics/disabling. `PS3_AUDIO_SHUNT` has no effect
  anymore: the shunt was removed in 75w1 (it was the crash cause).
- Keyboard controls (synthetic pad reader): arrows = d-pad, `Z`/`X`/`A`/`S` =
  ✕/○/□/△, `Q`/`W` = L1/R1, `1`/`2` = L2/R2, `Enter` = START, `Tab` = SELECT.

---

## Options

Since builds 75x8–75x16 the choices are made in the game's own menus and in
the window's menu bar (labels in Portuguese); they persist in
`port_opcoes.ini`, in the folder the game is launched from (next to
`./gamedata`).

The in-game screens themselves (new option lines, the Unlock Content screen)
are hooks patched into the lifted game code, which is derived from the game
binary and is not tracked here; this repository carries their runtime side:
`game/port_opcoes.h`, `runtime/ppu/ppu_fs.cpp` and the menu bar in
`libs/video/rsx_d3d12_backend.c`.

| Where | Option | Notes |
|---|---|---|
| Game menu: Options → Screen, or menu bar: *Idioma* (Language) | Subtitles: EN, FR, ES, PT, IT (menu bar also: automatic = Windows language) | Texts and art only load at startup, so a language change restarts the game. |
| Game menu: Options → Screen | Resolution | Switches the window size (1x, 2x, fullscreen, 1080p) at once; the choice is remembered (`janela=`). |
| Game menu: Options → Sound | Audio: Japanese (default) or Brazilian Portuguese | Brazilian Portuguese needs the external dubbing pack (below) and applies at the next launch. The music slider is honored; voice and effect sliders are not yet. |
| Game menu: Unlock Content (*Liberar Conteúdo*), or menu bar: *Personagens* (Characters) | Unlock everything except DLC: characters and costumes, sagas, difficulties, special moves, gallery, stages, trophies | Applied at the next startup, before the game opens the save, after an automatic backup (`gamedata/SAVEDATA_antes_*.bak`, `gamedata/TROFEUS_antes_*.bak`). |
| Menu bar: *Botões* (Buttons) | PS3 or Xbox button icons | Icons only — the controls do not change. The Xbox set comes from the external icon pack (below); without it the PS3 icons stay. |
| Menu bar: *Shaders* | Prepare shaders (on by default) | Compiles the game's on-disc shader programs into the shader cache at startup, on 8 low-priority threads (~45 s and ~14 MB from scratch, progress in the title bar). `port_shaders.ini`, `[port] preparar=0`, turns it off; `PS3_SHADER_PREP=0/1` overrides the file. |
| Menu bar: window size | 1x, 2x, fullscreen, 1080p | The game renders at 1280x720: "1080p" only stretches the image. |

The following content is **external and optional**: none of it is in this
repository, and each has a fallback when absent. Paths are relative to the
folder the game is launched from (`game/build_opt` here).

- **Dubbing pack** (Brazilian Portuguese — a personal project of the owner;
  no dubbed audio is distributed here): `../../../../dublagem/ptbr/` holding
  a valid `patch_data.cpk`; `PS3_PTBR_DIR` points elsewhere. Voice banks and
  dubbed movies (`resource/movie/*.usm`) missing from it play in the
  original Japanese.
- **Button icons and title art**: `../../../../arte/botoes/xbox.pac` and
  `../../../../arte/titulos_novos/*.dxt5` (Unlock Content title, PT and ES).
  Without them: PS3 icons and the provisional title.

Optional color adjustment for the characters (owner's verdict pending):
`PS3_COR_GAMA` (> 1 brightens) and `PS3_COR_SAT` (> 1 saturates), range
0.5–2.5, default 1.0 = shader untouched; HUD, sky and scenery are excluded.

---

## Layout

| Path | What it is |
|---|---|
| `game/` | Main program + build (CMake/Ninja, `build_opt/`); `port_opcoes.h` = user options, unlock routine, dubbing/icon pack hookup |
| `libs/` | HLE stubs: `audio/cellAudio.c` (AGC, mixing), `video/cellGcmSys.c`, `video/rsx_d3d12_backend.c` (D3D12 backend, menu bar, brightness pass), `video/rsx_d3d12_preparo.h` (startup shader preparation), `misc/cellAvconfExt.c` (gamma), `font/cellFont.c` |
| `runtime/ppu/` | Guest runtime: memory (`ppu_memory.h`), loader/audio gains (`ppu_loader.cpp`), file system with in-memory overlays for icons, titles and dubbing (`ppu_fs.cpp`), syscalls |
| `runtime/spu/` | CRI Atom SPU jobs: DMA and traces (`spu_dma.h`), `spurs_job.c` |
| `tools/` | `ppu_lifter.py` and analysis utilities |
| `lift/` (not tracked) | Lifter output (derived from the game binary) |

## License and credits

- Base: [ps3recomp](https://github.com/sp00nznet/ps3recomp) — MIT © Ned Heller /
  sp00nznet (see [LICENSE](LICENSE) and
  [README_UPSTREAM.md](README_UPSTREAM.md)). This repository's modifications
  follow the same license.
- *Saint Seiya: Sanctuary Battle* is © Bandai Namco. This project distributes
  no game assets and exists as a personal technical work; to play it, you
  need your own copy of the game.
