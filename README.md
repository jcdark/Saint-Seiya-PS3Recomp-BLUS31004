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

## Progress (Dec 25–26, 2026)

**The game is now playable** (owner's words): boots reach in-engine battles
(Seiya × Mu, health bar and dialogue) cleanly, the cutscenes have proper
video and audio, and the 3D render colors are correct.

**Working:**

- Full boot up to **gameplay**: title screen with music and video, navigable
  menu, cutscenes with video and audio, in-engine battles.
- **3D render colors correct** (owner-confirmed, build 75w1): the PSO cache
  key ignored fragment-program constants (every draw received the first
  draw's lighting), and shadow depth textures were discarded on bind (the
  whole scene rendered inside shadow). Constants are now part of the draw
  state and shadows use depth comparison.
- Audio: background music, sound effects, movies with audio, **narrator
  voice in cutscenes** (stream-set classification, build 75u11) and cutscene
  music at fixed 0.30 gain (build 75u12) — both owner-approved by ear.
- Stability: the crash at fight start / ~3-min aborts had a single root
  cause — the silent "audio shunt" client was writing 256 B per block over
  a guest vtable table. It was removed (build 75w1); boot 336 ran 240 s
  clean to the battle.
- Stalls: the disk shader bytecode cache is validated (longest scene stall
  went from 3.25 s to 0.33 s between boots 333 → 335).

**Pending (in the project owner's priority order):**

- Owner test of build **75w2** (compiled, not yet played): fixes mesh holes
  (long triangle strips losing a quad at each 256-vertex batch seam) and
  looped-ambience noise (waterfall/wind cues promoted to voice; now on a
  low fixed gain, `PS3_AMB_GAIN`, needs ear calibration).
- Residual ~1–1.7 s of sound ahead of the scene (not shader-related anymore;
  cause open).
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
| Multi-second stalls (sound ~4 s ahead of the scene) | Mostly fixed | Shader-compile stalls eliminated by the disk shader cache (longest stall 3.25 s → 0.33 s, boots 333→335). Residual ~1–1.7 s of sound ahead; cause open. |
| Mesh holes (floor/characters) — long strips losing a quad per seam | Fix built (75w2) | Strip batches of ≤256 vertices were rebuilt from scratch; `strip_join` seams consecutive batches. Awaiting owner test. |
| Loud looped ambience (waterfall/wind) over cutscene audio | Fix built (75w2) | Looped ambience was promoted to voice gain 0.9; 20000/22050 Hz slots now use a low fixed gain (`PS3_AMB_GAIN`, 0.03). Awaiting owner test/calibration. |
| Music/voice balance outside cutscenes | In testing | Candidate: fixed 0.30 music; no-rebuild test launcher, owner's ear pending. |
| Gallery (Galeria) images/subscreens missing | Open | Reported Dec 25; not re-tested after the recent fixes. |
| Low FPS in heavy scenes (~19–30 fps) | Open | Scheduled last: fine tuning, by owner's directive. |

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
- The audio fixes are **enabled by default in the exe** (`PS3_AUDIO_SHUNT`,
  `PS3_BGM_FIX`); the variables remain for diagnostics/disabling.
- Keyboard controls (synthetic pad reader): arrows = d-pad, `Z`/`X`/`A`/`S` =
  ✕/○/□/△, `Q`/`W` = L1/R1, `1`/`2` = L2/R2, `Enter` = START, `Tab` = SELECT.

---

## Layout

| Path | What it is |
|---|---|
| `game/` | Main program + build (CMake/Ninja, `build_opt/`) |
| `libs/` | HLE stubs: `audio/cellAudio.c` (AGC, mixing), `video/cellGcmSys.c`, `video/rsx_d3d12_backend.c`, `font/cellFont.c` |
| `runtime/ppu/` | Guest runtime: memory (`ppu_memory.h`), loader/audio gains (`ppu_loader.cpp`), syscalls |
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
