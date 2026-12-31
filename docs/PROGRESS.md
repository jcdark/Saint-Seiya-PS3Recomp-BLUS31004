# Port history, options and bug tracker

> Kept from the README as it was on December 30, 2026 (build 75x61). For the current state and build steps, see the [README](../README.md).

A **personal, in-development port** of *Saint Seiya: Sanctuary Battle*
(Os Cavaleiros do Zodíaco: Batalha do Santuário, BLUS31004, PS3) to **Windows**,
with an **experimental Nintendo Switch homebrew build**, using
**static recompilation** — the game's PowerPC code is translated to
C/C++ ahead of time and compiled natively. **This is not an emulator.**

The engine behind this port is
[ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT, by sp00nznet /
Ned Heller): runtime libraries, HLE stubs for `cellAudio`/`cellGcm`/`cellFont`/
SPURS, and the PPU→C lifter. This repository contains the **runtime
modifications and fixes made for this specific game** (75+ days of work).
The upstream README is preserved at [README_UPSTREAM.md](../README_UPSTREAM.md).

> **This repository contains NO game content.** You need your own copy of the
> BLUS31004 disc. See [Building](#building).

---

## Progress (Dec 30, 2026, build 75x61)

Since the previous update (Dec 27, build 75x37) the owner's local builds
gained a much larger Versus roster, extra looks, 2.5D battles, stage
selection and a Nintendo Switch build. **None of it is distributed here and
no release binaries are provided**: this repository offers source code and
build instructions (see [Building](#building)). The imported fighters are
built with the owner's tools from his own copies of the other Saint Seiya
games, and the model and dubbing packages are optional external files.

### Platforms

- **Windows PC (D3D12) — available as source.** Boots to gameplay with
  cutscenes and audio, native 960x540 / 720p / 1080p rendering, ~27–30 fps in
  the owner's tested fights. You compile it yourself from your own disc.
- **Nintendo Switch — experimental, not yet distributed.** The same port runs
  as a homebrew `.nro` (devkitA64/libnx, deko3d renderer, precompiled shaders
  on the SD card) on a homebrew-enabled console and in the Eden emulator:
  ~30 fps in Versus, ~18–26 fps in story-mode combat, 720p in handheld mode.
  This build is personal: its source, packages and instructions are not
  published yet, and the tool that would let other players recompile from
  their own disc is still to be written.

### Battle mode: Versus

- **Versus mode** (owner-approved): Player VS Player screen, 90/120 seconds
  or infinite, best of 1/3/5, player 2 human or CPU.
- **2.5D Versus** (owner-approved, can be turned off) and **stage selection**
  after both fighters are chosen: the game's 22 stages plus imported Soul of
  Gold stages.
- **Extra looks** ("Mudar Forma" and the Visual option) and a **model
  viewer**: extra armors from the other games and external models (Tenma
  V1/V2, Hyoga "Midgar", Seiya "Tekaihen", Siegfried without armor), with
  anime-accurate colors.
- **Brazilian Portuguese battle voices**: external dubbing pack (not
  distributed); the imported fighters use the official Soldiers' Soul
  Brazilian Portuguese audio.

### Characters beyond the original roster

The selection screen goes from 26 to 54 lines. Each extra fighter is
"worn" by an original one (rules, buttons and AI come from the base
fighter), while model, animations, specials, effects and voice come from
the source. Status is the owner's in-game validation as recorded in the
project notes; every imported fighter passed the out-of-game test battery
(timing, range, colliders, voice), which is not the same as in-game
validation.

| Fighter | Source | Built on | Status |
|---|---|---|---|
| Poseidon | Brave Soldiers | Aiolos | **Owner-approved** |
| Hades | Brave Soldiers | Aiolia | Playable, specials hurt; some particles missing (open) |
| Athena | Brave Soldiers | Shaka | Playable, with a Saori look; some particles missing (open) |
| Tenma | external model | Seiya | In selection; latest face fix awaiting test |
| Alberich | Soldiers' Soul | Aiolos | Loads in Versus; per-fighter in-game verdict pending |
| Bud (Bado) | Soldiers' Soul | Hyoga | Same |
| Fenrir | Soldiers' Soul | Deathmask | Same |
| Hagen | Soldiers' Soul | Shaka | Same |
| Hilda | Soldiers' Soul | Aphrodite | Same |
| Mime | Soldiers' Soul | Shun | Same |
| Siegfried | Soldiers' Soul | Ikki | Same |
| Syd (Shido) | Soldiers' Soul | Mu | Same |
| Thor | Soldiers' Soul | Aiolos | Same |
| Isaak | Brave Soldiers | Hyoga | Added in a later build; in-game verdict pending |
| Krishna, Hypnos, Thanatos, Io, Orpheus, Aiacos, Bian, Ichi, Kasa | Brave Soldiers | Aiolia | Added in a later build; in-game verdict pending (Hypnos portrait provisional) |
| Minos, Shion | Brave Soldiers | Shun, Mu | Added in a later build; in-game verdict pending |
| Giste | custom | Shina | Selectable; CPU-opponent fix awaiting test |

### Known issues added since Dec 27

- Missing particles on Hades' and Athena's specials (drawn with a null
  vertex program); cause under investigation.
- Alberich's second special has a short reach, faithful to the source game
  (the base fighter's went much farther); under evaluation.
- Switch console: black floor in one Versus arena; story-mode combat at
  18–26 fps.
- The runtime sources for builds after 75x37 are not pushed to this
  repository yet; the features above correspond to the owner's local build.

### Earlier progress — Dec 27, 2026, build 75x37

**The game is playable** (owner's words): boots reach in-engine battles
(Seiya × Mu, health bar and dialogue) cleanly, the cutscenes have proper
video and audio, the 3D render colors are correct and the tested stage runs
at ~29 fps. On top of that, the port now renders natively up to 1920x1080
and has its own **Versus mode**.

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
  **Menu music volume honored** (build 75x13/75x14): applied after the
  leveler, so the voice is untouched.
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
- **Brightness slider** (builds 75x13–75x15; owner-approved in 75x16b): the
  game's gamma setting (1.20 at the left end, 0.80 at the right) is applied
  right before the present as `out = in^(gamma / 1.12)`; the default (80)
  leaves the image untouched and sliding right brightens it.
- **Options** (builds 75x8–75x16b, owner-approved): subtitle language, audio
  language, PS3 or Xbox button icons, window size, content unlocking and the
  restart notice — see [Options](#options).
- **Native rendering resolution** (build 75x18, owner-approved on Dec 26;
  75x36 adds 960x540): the game keeps its own 1280x720 coordinates and only
  what reaches D3D12 is scaled — 960x540 (0.75x), 1280x720 or 1920x1080
  (1.5x). Shadow, reflection and the brightness/blur chains stay at the
  original size and the shaders are unchanged. In the owner's fight the
  frame rate held: 27.3–30 fps at 1080p against 28.6–29.7 fps at 720p (GPU
  ~10 ms per frame).
- **Versus mode** (builds 75x17v2–75x37). The **Player VS Player** screen —
  time 90/120 s or infinite, best of 1/3/5 rounds, player 2 = CPU or person,
  difficulty; defaults 90 s, 3 rounds, CPU, Normal — was owner-approved in
  75x17v2, and so was the fight screen. In the owner's game the fight
  against the CPU opens (75x19v2: Shiryu × Shun, no error). Built since,
  each at its time: rounds, clock and score, the CPU's health bar, its own
  pause menu and both fighters on the same stats (75x20, 75x21, 75x24,
  75x28); a real second player on the second controller (75x25); damage at
  25%, capped at 20% of the health per hit (75x36). While Versus is active,
  saving and trophies are suspended: they answer "saved" without touching
  the save.
- **Poseidon as a playable character in Versus** (75x30–75x35 with the model
  packages): 48 animations, 2 specials, 74 voice lines in Japanese and in
  Portuguese, his own portrait, name and effects. The owner's verdicts along
  the way: portrait approved (75x34); the moves came out right, but without
  damage (package v5); damage restored (v6); the Circle is OK (v7). His R1
  aim was reworked in v8 and is untested.
- **Character looks** (75x22–75x32): a "Visual" option that switches between
  the game's own models (Battle Sanctuary) and external model packages
  (Bravos Soldiers, Soldiers' Soul) for the 26 grid characters — 37 forms —
  with extra armors listed in `formas.txt` and "Mudar Forma" (change form)
  in the character selection. A model viewer was added in 75x37
  (untested).
- **Brazilian Portuguese dubbing** (build 75x11+): an optional, external
  dubbing pack (not distributed here) loaded through the game's own
  patch-data path; anything missing from it falls back to the original
  Japanese. Owner-approved in game for the narration movies (boots 378–380:
  `DEMO_00` and `DEMO_02` fully dubbed; without the dubbed movie the
  original plays). Since 75x36 it also covers the **battle voices** (1908
  lines in Portuguese, 70 still in Japanese), and packages v8–v10 add the
  full dialogue and 341 enemy shouts — these later batches have not yet
  been heard by the owner in game.
- **Controllers**: keyboard, two XInput pads (the second one for player 2 in
  Versus) and a Nintendo Switch Pro read directly over HID (75x26,
  untested).

**Pending (in the project owner's priority order):**

- Owner's test of builds **75x36/75x37** and packages **v8–v10** (compiled
  Dec 27, `ninja exit 0`; still marked "not tested in game" in the project's
  record): 960x540 rendering, Versus damage at 25%, Poseidon's R1 aim, the
  battle voices in Portuguese, the score and "TIME" notices, the model
  viewer.
- Versus, still open: the end of a fight and the return to the menu are not
  yet proven in game; the CPU's cosmo gauge is cosmetic only; the camera
  ending up behind the opponent (hypothesis); the same character on both
  sides has not been studied; some player-2 moves may target player 2
  themselves.
- Poseidon: his R1 "works sometimes" (owner, package v7) — the aim rework of
  v8 awaits the test. Hades waits for Poseidon's two specials.
- Opening videos separated per look (Battle and Bravos with sound, Alma
  silent): the return to the game after them is not done yet.
- Character art: names and titles of 23 characters to be confirmed by the
  owner, who still has to draw them; then Hades and Fenrir, a new portrait
  sheet, and Athena last (project plan).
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
| Brightness slider had no effect | Fixed (75x13–75x16b), owner-approved | `cellVideoOutSetGamma` was stored and never used. The present now applies `out = in^(gamma / 1.12)` (game range: 1.20 at the left end, 0.80 at the right; default 80 = untouched). `test_avconf_gamma` walks the whole bar. |
| In-game music volume ignored | Fixed (75x13/75x14) | The port replaced the music gain with a fixed value. The music is now scaled by the menu value after the leveler, so the voice is untouched. The Sound screen was owner-approved in 75x16b. Voice and effect sliders are still ignored (open; needs the owner's go-ahead). |
| Seiya's red too dark and contrasted | Optional adjustment (75y1/75y2cor), owner's verdict pending | Cause: the character shader multiplies the texture by itself, darkening the midtones — the game's own math, with no PS3/RPCS3 reference capture to compare. `PS3_COR_GAMA` (> 1 brightens) and `PS3_COR_SAT` (> 1 saturates), range 0.5–2.5, default 1.0 = shader untouched; HUD, sky and scenery excluded. |
| Interface locked to Japanese audio, PS3 icons and locked content | Done (75x8–75x16b) | Subtitle and audio language, PS3/Xbox button icons, unlock content (except DLC), window size — see [Options](#options). |
| New Screen / Unlock Content lines drawn at doubled positions (75x15) | Fixed (75x16), owner-approved (75x16b) | The game adds the requested position to the animation element's (`OPTION.ems`), and in texts the cell offset to the element's; 75x15 sent the final position, and the brightness line lost its arrows. Only the difference is sent now: Screen = 8 lines of 48 px, Unlock = 9 lines of 42 px, all between y 199 and 535 (the Sound screen never had the error). |
| Dubbed dialogue lines cut off | Open | The dialogue does not wait for a longer dubbed line: the next one starts ~0.6 s after the end of the *original* line (a line stretched from 3.2 s to 6.3 s was cut at 3.8 s). |
| Resolution above 720p | Fixed (75x18), owner-approved | Native rendering at 1920x1080: only what reaches D3D12 is scaled; shadow, reflection, brightness and blur keep the original size; shaders unchanged (normalized coordinates). 960x540 added in 75x36 (untested). Fight: 27.3–30 fps at 1080p, 28.6–29.7 fps at 720p, GPU ~10 ms per frame (owner's logs 30–32). |
| Versus: "start fight" did nothing (75x19) | Fixed (75x19v2) | The hook looked for the save signature at the wrong address (the game loads it from file + 8). Owner's log 34: Shiryu × Shun opens without error. End of fight and return to the menu not yet proven in game. |
| Versus: no rounds, clock, score or CPU health bar | Done (75x20–75x28), not explicitly judged by the owner | Best of 1/3/5, 90/120 s or infinite, higher health wins, a tie replays the round; CPU health bar top right; own pause menu (no "Try again"/"Record", with "Character selection"); both fighters on the same stats. The stuck clock was fixed in 75x28. |
| Versus: only one human player | Done (75x25), not explicitly judged by the owner | Start on the second controller hands player 2 the selection; the fight uses the cooperative mode's second player and the moves connect between players. Known limit: moves that read the player structure directly may have player 2 target themselves. |
| Versus damage too high (owner, package v7) | Fixed (75x36), untested | One round measured (owner's log 36): the player fell in 15 hits (2296 damage added up), the CPU lost 12% in 28 hits. Damage is now 25% of the game's, capped at 20% of the health per hit: the biggest hit seen, 433–519 of 1000, becomes 108–130. |
| Poseidon's specials fired Aiolos' thunder and arrow (75x34) | Fixed (75x35 + packages v5–v8) | Own effects, trident and selection pose; 48 animations, 2 specials, 74 lines in Japanese and Portuguese. Owner: portrait approved (75x34), moves right (v5), damage (v6), Circle OK (v7); R1 "works sometimes" — aim reworked in v8, untested. |
| Only one character look | Done (75x22–75x32), owner's test pending | "Visual" option: Battle Sanctuary / Bravos Soldiers / Soldiers' Soul; 26 characters, 37 forms; extra armors via `formas.txt`; "Mudar Forma" in the selection. The model packages are external (see [Options](#options)). |
| Battle voices only in Japanese | Done (75x36 + package v8), not yet heard by the owner | 1908 lines in Portuguese, 70 still in Japanese (26 fighters); package v10 adds 341 enemy shouts. |
| Switch Pro controller not detected as a gamepad | Implemented (75x26), untested | Read directly over HID (USB or Bluetooth) when it does not show up as XInput; it only takes a slot if the same input does not also arrive via XInput within 100 ms, so one controller never becomes two. On the owner's PC the Switch Pro showed up only as "disconnected" that day, so the direct path was never exercised. |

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
- Controllers: XInput pads in the first two slots (the second one is player 2
  in Versus; Start on it hands player 2 the selection) and a Nintendo Switch
  Pro read directly over HID when it does not show up as XInput (75x26,
  untested).
- Window keys: `F9` restarts the game, `F11` toggles fullscreen.

---

## Options

The choices are made in the game's own menus and in the window's menu bar
(labels in Portuguese); they persist in `port_opcoes.ini`, in the folder the
game is launched from (next to `./gamedata`).

The in-game screens and the game-rule changes — the new option screens, the
Unlock Content screen, the whole Versus mode (rounds, clock, opponent,
damage rules) and the form switching — are hooks patched into the lifted
game code, which is derived from the game binary and is not tracked here.
This repository carries their runtime side: `game/port_opcoes.h`,
`runtime/ppu/ppu_fs.cpp`, the menu bar and the rendering in
`libs/video/rsx_d3d12_backend.c`, and the save/trophy suspension of Versus
in `libs/system/cellSaveData.c` and `libs/network/sceNpTrophy.c`.

| Where | Option | Notes |
|---|---|---|
| Game menu: Options → Screen, or menu bar: *Idioma* (Language) | Subtitles: EN, FR, ES, PT, IT (menu bar also: automatic = Windows language) | Texts and art only load at startup, so a language change restarts the game. |
| Game menu: Options → Screen | Resolution: 540p, 720p, 1080p | Native rendering resolution (`render=` in the ini), applied at the next launch; the window follows. |
| Game menu: Options → Sound | Audio: Japanese (default) or Brazilian Portuguese | Brazilian Portuguese needs the external dubbing pack (below) and applies at the next launch. The music slider is honored; voice and effect sliders are not yet. |
| Game menu: Options → Game Options (*Opções de Jogo*) | Visual: Battle Sanctuary, Bravos Soldiers, Soldiers' Soul | Character models for Story Mode, taken from the external model package (below); an unknown value or a package without models falls back to the game's own. |
| Game menu: Modo Versus → Player VS Player | Time (90 s, 120 s, infinite), rounds (1, 3, 5), player 2 (CPU, person), difficulty | Defaults: 90 s, 3 rounds, CPU, Normal. Keys `pvp_tempo`, `pvp_rounds`, `pvp_player2`, `pvp_dificuldade`. |
| Game menu: Unlock Content (*Liberar Conteúdo*), or menu bar: *Personagens* (Characters) | Unlock everything except DLC: characters and costumes, sagas, difficulties, special moves, gallery, stages, trophies | Applied at the next startup, before the game opens the save, after an automatic backup (`gamedata/SAVEDATA_antes_*.bak`, `gamedata/TROFEUS_antes_*.bak`). |
| Menu bar: *Jogo* (Game) | Restart game (`F9`), Exit | |
| Menu bar: *Janela* (Window) | 1:1, 1080p (bigger window), 2x, fullscreen (`F11`) | The window size is remembered (`janela=`). The game draws at 1280x720 and the result is scaled to the render resolution. |
| Menu bar: *Botões* (Buttons) | PS3 or Xbox button icons | Icons only — the controls do not change. The Xbox set comes from the external icon pack (below); without it the PS3 icons stay. |
| Menu bar: *Shaders* | Prepare shaders (on by default) | Compiles the game's on-disc shader programs into the shader cache at startup, on 8 low-priority threads (~45 s and ~14 MB from scratch, progress in the title bar). `port_shaders.ini`, `[port] preparar=0`, turns it off; `PS3_SHADER_PREP=0/1` overrides the file. |

The following content is **external and optional**: none of it is in this
repository, and each has a fallback when absent. Paths are relative to the
folder the game is launched from (`game/build_opt` here).

- **Dubbing pack** (Brazilian Portuguese — a personal project of the owner;
  no dubbed audio is distributed here): `../../../../dublagem/ptbr/` holding
  a valid `patch_data.cpk`; `PS3_PTBR_DIR` points elsewhere. Voice banks and
  dubbed movies (`resource/movie/*.usm`) missing from it play in the
  original Japanese.
- **Character model packages** (models from other *Saint Seiya* games — the
  owner's personal work; nothing is distributed here):
  `../../../../visuais/preparo_forma/{todos,bravos_alma,bravos}[_ptbr]/patch_data.cpk`;
  the first folder that exists wins, and `_ptbr` is the package combined
  with the dubbing. `PS3_FORMAS_DIR` points elsewhere. A `formas.txt` next
  to the package lists extra armors (`code;costume;letter;name PT;name ES`).
- **Button icons, titles and Versus art**: `../../../../arte/botoes/xbox.pac`,
  `../../../../arte/titulo_idioma/titulo_*.dxt5`, `../../../../arte/versus/`
  and `../../../../arte/poseidon/`. Without them: PS3 icons and the
  provisional titles.

Other variables: `PS3_LINHA_POSEIDON=0` removes Poseidon's row from the
Versus selection. Optional color adjustment for the characters (owner's
verdict pending): `PS3_COR_GAMA` (> 1 brightens) and `PS3_COR_SAT`
(> 1 saturates), range 0.5–2.5, default 1.0 = shader untouched; HUD, sky
and scenery are excluded.

---

## Layout

| Path | What it is |
|---|---|
| `game/` | Main program + build (CMake/Ninja, `build_opt/`); `port_opcoes.h` = user options (language, audio, visual, Versus, window), unlock routine, model package/dubbing/icon hookup |
| `libs/` | HLE stubs: `audio/cellAudio.c` (AGC, mixing), `video/cellGcmSys.c`, `video/rsx_d3d12_backend.c` (D3D12 backend, menu bar, native resolution, brightness pass), `video/rsx_d3d12_preparo.h` (startup shader preparation), `misc/cellAvconfExt.c` (gamma), `input/cellPad.c` and `input/pad_switch_pro.h` (pads; Switch Pro over HID), `system/cellSaveData.c` and `network/sceNpTrophy.c` (Versus save/trophy suspension), `font/cellFont.c` |
| `runtime/ppu/` | Guest runtime: memory (`ppu_memory.h`), loader/audio gains (`ppu_loader.cpp`), file system with in-memory overlays for icons, titles, model packages and dubbing (`ppu_fs.cpp`), syscalls |
| `runtime/spu/` | CRI Atom SPU jobs: DMA and traces (`spu_dma.h`), `spurs_job.c` |
| `tools/` | `ppu_lifter.py` and analysis utilities |
| `lift/` (not tracked) | Lifter output (derived from the game binary) |

## License and credits

- Base: [ps3recomp](https://github.com/sp00nznet/ps3recomp) — MIT © Ned Heller /
  sp00nznet (see [LICENSE](../LICENSE) and
  [README_UPSTREAM.md](../README_UPSTREAM.md)). This repository's modifications
  follow the same license.
- *Saint Seiya: Sanctuary Battle* is © Bandai Namco. This project distributes
  no game assets and exists as a personal technical work; to play it, you
  need your own copy of the game.
