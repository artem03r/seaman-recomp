**[Visit the Seaman game page](https://artem03r.github.io/seaman.html)**

# Seaman Recompiled

[![Get it on RecompLauncher](docs/screenshots/recomplauncher-badge.svg)](https://recomplauncher.com/)

A native Windows x64 PC port of Vivarium's Dreamcast virtual-pet classic: talk to Seaman directly through any PC microphone, manage your aquarium in 16:9 widescreen with high-resolution Vulkan rendering and opt-in SMAA/SSAO/HD UI upscaling, optional casual RetroAchievements, control the real-time clock with built-in time-advance buttons, and keep your tank timeline saved persistently.

| | |
| --- | --- |
| ![Lit aquarium tank in 16:9 widescreen](docs/screenshots/tank-16x9.jpg) | ![Storage matrix item case in 16:9 widescreen](docs/screenshots/storage-matrix.jpg) |
| ![Clock caution screen synced to local time](docs/screenshots/caution-clock.jpg) | ![Tank heater habitat control panel](docs/screenshots/heater-panel.jpg) |
| ![Graphics tab with opt-in SMAA, SSAO, and HD UI upscaling](docs/screenshots/graphics-enhancements.jpg) | ![Achievements tab with casual RetroAchievements sign-in](docs/screenshots/retroachievements.jpg) |

> [!IMPORTANT]
> **No copyrighted game data is included in this repository or its releases.**
> Bring your own legally owned copy of **Seaman** (USA, `MK-51048` V1.001) as a `.cue` + `.bin`, `.gdi`, or `.chd` disc image to play or build from source.

## Key features

- **Native PC microphone bridge** — Routes any SDL3-supported PC microphone straight into the Dreamcast microphone peripheral so you can speak directly to Seaman. Includes device selection, input gain (`0–200%`), **Always On** or **Push-to-Talk** modes, mute toggle, and a live level meter.
- **Real-Time Clock sync & time-advance controls** — Syncs the Dreamcast clock to your system clock with a persistent offset and live in-game jump buttons (`+1h`, `+6h`, `+12h`, `+24h`, and **Reset to Real Time** with a warning before rolling the clock backward).
- **16:9 widescreen & 4:3 toggle** — Expands the aquarium view to 16:9 widescreen by default with configurable edge or center HUD anchoring, or switch back to original 4:3 framing at any time.
- **High-resolution Vulkan rendering** — Scale internal resolution from `1x` (480p) up to `8x` (3840p) with hardware-accelerated PowerVR2 rendering.
- **Opt-in Graphics enhancements (default Off)** — Enable **SMAA 1x** anti-aliasing, depth-based **SSAO**, and clean-room **HD UI texture upscaling** live from the compact **Graphics** tab without changing stock rendering by default.
- **Crisp native pacing** — Runs at the original Dreamcast cadence with no forced frame blending, plus selectable **Match display** or **Exact 59.94 Hz** frame timing.
- **RetroAchievements (Casual / Softcore mode, opt-in)** — Connects directly to [RetroAchievements GameID 3479](https://retroachievements.org/game/3479) (`MK-51048` V1.001) via `elripalda/RecompAchievements` and `rcheevos`. Off by default (zero network traffic and zero frame overhead when disabled), token-only sign-in (never saves plaintext passwords to `settings.ini`), and non-blocking corner unlock toasts.
- **Authentic audio & persistent VMU saves** — Full speech, sound effects, and music playback (with optional softened loudness clipping) plus automatic VMU save-file persistence across sessions.
- **Custom aquarium launcher & in-game overlay** — Configure graphics, sound, controls, microphone, and clock settings from the desktop launcher or live inside the game (`F1` / `Esc` / `Select`).

## Quick start

### Option 1: RecompLauncher (Recommended)

Install and manage updates automatically through [RecompLauncher](https://recomplauncher.com/). The repository includes a verified [recomplauncher.json](recomplauncher.json) manifest configured to launch straight into the game (`"opens": "game"`) with `"retroachievements": true` — point it at your USA `MK-51048` disc image and press Play.

### Option 2: Standalone release

1. Download the latest Windows x64 ZIP from [GitHub Releases](https://github.com/artem03r/seaman-recomp/releases/latest).
2. Extract the ZIP to a folder of your choice.
3. Run `seaman-recomp.exe` to open the built-in launcher.
4. Select your **Seaman (USA, `MK-51048`)** `.cue`, `.gdi`, or `.chd` disc image and launch.

Standalone settings and VMU saves are stored in:

```text
%APPDATA%/dreamcomp/seaman/settings.ini
```

When launched through RecompLauncher, settings and saves stay inside the launcher-managed `{data}` folder.

## Controls & hotkeys

| Input | Action |
| --- | --- |
| `F1` / `Esc` / Gamepad `Select` | Open the in-game Options Menu (`General`, `Controls`, `Graphics`, `Sound`, `Achievements`, Microphone & Clock) |
| `F2` / `F3` | Open the in-game HUD anchor editor (`F2` outlines, `F3` list) |
| `Alt+Enter` | Toggle borderless fullscreen |

Use the built-in **`WASD + Mouse`** preset (select it in `F1` -> `Controls` if updating from an older bindings file):

| Action | Dreamcast | Keyboard / Mouse |
| --- | --- | --- |
| Move hand cursor / select item slot | Analog Stick | `W` `A` `S` `D` |
| Habitat Panel (`LIGHT`, `HEATER`, `O2SUPPLY`) | D-Pad | `Arrow Keys` (`Left`/`Right` cycle, `Up`/`Down` adjust) |
| **Hold to Talk** (Microphone) / Confirm | `A` | `Space` or `Left Click` |
| Hand cursor / tickle (with `R` = Grab) | `X` | `Right Click` or `Left Shift` |
| **Grab / Pinch** (hold with `X`) | `R Trigger` | `E` or `Middle Click` |
| **Toggle Aquarium / Storage Matrix (Case)** | `L Trigger` | `Q` or `Tab` |
| Zoom camera in/out (hold + Stick) | `B` | `F` or `C` |
| Focus / close-up on Seaman | `Y` | `Z` |
| Overhead tank view | `L` + `R` | `Q` + `E` |
| Menu / Pause | `Start` | `Enter` |

> [!TIP]
> **Day 1 setup:** The tank starts with the overhead light **OFF**. Cycle to **`LIGHT`** with `Arrow Keys` and press `Up` to turn it on, then set **`HEATER`** (~15–19 °C) and **`O2SUPPLY`**. To drop your egg into the tank, press **`Q` / `Tab`** to open the Storage Matrix, move to the white egg with `WASD`, **hold `Right Click` + `E`** to grab it, press **`Q` / `Tab`** to return to the tank, and release.

Key microphone and clock entries in `settings.ini`:
- `mic_device` — Recording device name (blank uses the system default).
- `mic_gain` — Input gain multiplier (`0`–`200`, default `100`%).
- `mic_mode` — `always_on` (default) or `ptt` (Push-to-Talk).
- `mic_muted` — Mute microphone input (`false` / `true`).
- `mic_ptt_key` — SDL scancode name for Push-to-Talk (default `V`).
- `rtc_offset_seconds` — Persistent signed offset applied to the system clock in seconds (default `0`).

> [!NOTE]
> Seaman reacts to backward jumps in the Dreamcast clock. Use the time-advance buttons carefully before resetting back to real time if you want to keep your tank's timeline intact.

## Project status

The game is playable on Windows x64 (Vulkan 1.3) with live PC microphone capture, RTC sync and offset controls, 16:9 widescreen, audio playback, and persistent VMU saves.

- See [docs/findings/soak-audit.md](docs/findings/soak-audit.md) for the automated soak audit, [docs/findings/phase-00.md](docs/findings/phase-00.md) for the disc/microphone/RTC survey, and [docs/findings/phase-02-render.md](docs/findings/phase-02-render.md) for rendering notes.
- See [docs/testing.md](docs/testing.md) for `tools/savelab.py`: a library of memory cards for jumping to any stage of the game, and a matrix of scripted situations to run on each.

When reporting an issue, please include your release version, GPU and driver version, microphone device and mode, internal resolution scale, and aspect ratio.

## Build from source

Requirements on **Windows 10 / 11 (x64)**:
- Vulkan 1.3-capable GPU and driver
- Any SDL3-supported microphone (optional for boot checks; required to talk to Seaman)
- Visual Studio 2022 (Desktop development with C++ + Clang/LLVM `clang-cl` component)
- Ninja (`winget install Ninja-build.Ninja`)
- Khronos Vulkan SDK (`winget install KhronosGroup.VulkanSDK`)
- Python 3.12+
- Your own **Seaman (USA, `MK-51048`)** disc image

Run from the repository root in PowerShell:

```powershell
# 1. Fetch SDL3 dependencies into dreamcomp/.deps/
python dreamcomp/tools/dc.py deps

# 2. Verify your USA disc image (MK-51048) and extract local binaries (git-ignored)
python dreamcomp/tools/dc.py setup . --disc "C:/path/to/Seaman (USA).cue"

# 3. Configure and build seaman-recomp.exe (clang-cl + Ninja)
python dreamcomp/tools/dc.py build .

# 4. Launch the game
python dreamcomp/tools/dc.py run . --window
```

This repository enforces strict clean-room hygiene via `.gitignore` and a local pre-commit hook (`dreamcomp/tools/audit.py`) so no disc images, extracted binaries, VMU dumps, or large binary assets are ever committed.

## Credits and license

Built on [dreamcomp](https://github.com/artem03r/dreamcomp) and the Dreamcast static recompilation ecosystem. Thanks to upstream contributors and testers for bug reports and gameplay feedback. RetroAchievements support powered by RetroAchievements (`retroachievements.org`) via `elripalda/RecompAchievements` and `rcheevos`.

AI-assisted coding tools were used during development. The project uses automated soak sweeps, audio analysis, unit tests, and gameplay captures to verify behavior.

Source code is licensed under the **GNU General Public License v2.0** — see [LICENSE](LICENSE). Third-party components retain their own licenses. This is an unofficial fan project and is unaffiliated with Vivarium or SEGA.

## My other PC Recompilation projects

- **All Ports Showcase** — https://artem03r.github.io/
- **Berserk: Millennium Falcon (PS2 Recomp)** — https://github.com/artem03r/berserk-ps2-recomp
- **Spawn: In the Demon's Hand Recompiled** — https://github.com/artem03r/spawn-demon-recomp
- **Jet Grind Radio Recompiled** — https://github.com/artem03r/jgr-recomp
- **Sword of the Berserk: Guts' Rage Recompiled** — https://github.com/artem03r/berserk-recomp
- **Seaman Recompiled** — https://github.com/artem03r/seaman-recomp
- **Alien Front Online Recompiled** — https://github.com/artem03r/alien-front-recomp
- **Frame Gride Recompiled** — https://github.com/artem03r/frame-gride-recomp
- **dreamcomp (shared Dreamcast recompilation framework)** — https://github.com/artem03r/dreamcomp
