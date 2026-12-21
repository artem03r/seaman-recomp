# Seaman: Recompiled

A clean-room static recompilation of **Seaman** (Vivarium / Sega, USA `MK-51048` V1.001) for Windows x64, built on [dreamcomp](dreamcomp/README.md).

> [!IMPORTANT]
> **No copyrighted game data is included in this repository.**
> You must supply your own legally owned **Seaman (USA)** disc image (`.cue`, `.gdi`, or `.chd`) to configure, build, and play.

---

## Features

- **Static SH-4 Recompilation:** Translates `1ST_READ.BIN` (the sole SH-4 executable — no external overlays) to native x86-64 C++ via `dreamcomp` (`clang-cl` + Ninja) with a Vulkan 1.3 PowerVR2 renderer.
- **Native Maple Microphone Bridge:** Emulates the Dreamcast Sound Input Peripheral (`syWssip` / `MAPLE_FUNC_MICROPHONE`) using SDL3 live audio recording so you can speak directly to Seaman with any PC microphone. Supports device selection, gain, Always-On / Push-to-Talk mode, mute toggle, a live level meter, and deterministic `--mic-wav` input for headless testing.
- **AICA RTC Sync & Time-Advance Controls:** Syncs the Dreamcast real-time clock to your system clock with persistent `rtc_offset_seconds` and live in-game jump buttons (`+1h`, `+6h`, `+12h`, `+24h`, `Reset to Real Time`, with a warning before rolling the clock backward).
- **16:9 Widescreen & 4:3 Toggle:** Expanded 16:9 aspect ratio by default with edge-anchored HUD layout, plus an option to switch back to original 4:3 framing (`F2` / `F3` HUD editor).
- **Custom Aquarium Launcher & Overlay:** Full-bleed obsidian-teal and vivarium-amber RmlUi launcher (`--launcher`) and in-game Options Menu (`F1` / `Esc` / gamepad `Select`), with rumble controls removed to match original hardware.
- **VMU Saves & Audio:** Persistent VMU save support (`vmu_a1.bin`), Manatee/AICA sound driver and CRI ADX speech/music playback, and flexible Keyboard/Mouse or Gamepad input.

---

## Requirements (Windows x64)

- **OS:** Windows 10 or Windows 11 (x64)
- **GPU:** Vulkan 1.3-capable graphics driver
- **Microphone:** Any SDL3-supported recording device (optional for boot checks; required to talk to Seaman)
- **Build Tools (for building from source):**
  - Visual Studio 2022 (Desktop development with C++ + Clang/LLVM `clang-cl` component)
  - Ninja (`winget install Ninja-build.Ninja`)
  - Khronos Vulkan SDK (`winget install KhronosGroup.VulkanSDK`)
  - Python 3.12+
  - Your own **Seaman (USA, `MK-51048`)** disc image (`.cue` + `.bin`, `.gdi`, or `.chd`)

---

## Quick Start (Building from Source)

Run all commands from the repository root in a PowerShell terminal:

```powershell
# 1. Fetch SDL3 dependencies into dreamcomp/.deps/
python dreamcomp/tools/dc.py deps

# 2. Verify your USA disc image (MK-51048) and extract 1ST_READ.BIN locally (git-ignored)
python dreamcomp/tools/dc.py setup . --disc "D:/path/to/Seaman (USA).cue"

# 3. Configure and build seaman-recomp.exe (clang-cl + Ninja)
python dreamcomp/tools/dc.py build .

# 4. Launch the game
python dreamcomp/tools/dc.py run . --window
```

You can also launch `build/game/seaman-recomp.exe` directly to open the built-in RmlUi launcher, or run it through **RecompLauncher** using `recomplauncher.json`.

---

## Configuration & Controls

When launched standalone, settings and VMU saves are stored under:

```text
%APPDATA%/dreamcomp/seaman/settings.ini
```

When launched via **RecompLauncher**, settings and VMU saves are stored in the launcher-managed `{data}` directory (`--settings {data}/settings.ini`).

### Controls & Day 1 Quick Start

Use the **WASD + Mouse** preset (select **WASD + Mouse** in `F1` → `Controls` if updating from an older bindings file):

| Action | Dreamcast | Keyboard / Mouse |
|---|---|---|
| Move hand cursor / select item slot | Analog Stick | `W` `A` `S` `D` |
| Habitat Panel (`LIGHT`, `HEATER`, `O2SUPPLY`) | D-Pad | `Arrow Keys` (`Left`/`Right` cycle, `Up`/`Down` adjust) |
| **Hold to Talk** (Microphone) / Confirm | `A` | `Space` or `Left Click` |
| Hand cursor / tickle (with `R` = Grab) | `X` | `Right Click` or `Left Shift` |
| **Grab / Pinch** (hold with `X`) | `R Trigger` | `E` or `Middle Click` |
| **Toggle Aquarium ↔ Storage Matrix (Case)** | `L Trigger` | `Q` or `Tab` |
| Zoom camera in/out (hold + Stick) | `B` | `F` or `C` |
| Focus / close-up on Seaman | `Y` | `Z` |
| Overhead tank view | `L` + `R` | `Q` + `E` |
| Menu / Pause | `Start` | `Enter` |

> [!TIP]
> **Camera zoom:** Press **`Y`** (`Z`) to zoom in; **hold `B` (`F`/`C`) + Analog Stick `Down` (`S`)** to zoom all the way back out.
>
> **Day 1 setup:** The aquarium starts with the overhead light **OFF**. Press `Arrow Keys` to cycle to **`LIGHT`**, press `Up` to turn the light on, then set **`HEATER`** (~15–19 °C) and **`O2SUPPLY`**. To drop your egg into the tank: press **`Q` / `Tab`** (`L`) to open the **Storage Matrix**, move to the white egg with `WASD`, **hold `Right Click` + `E`** (`X` + `R`) to grab it onto the clipboard icon, press **`Q` / `Tab`** (`L`) to return to the tank, and **release** to drop the egg into the water.

### Hotkeys & Menu

| Input | Action |
|---|---|
| `F1` / `Esc` / Gamepad `Select` | Toggle the in-game Options Menu (`General`, `Controls`, `Graphics`, `Sound`, Microphone & Clock controls) |
| `F2` / `F3` | Open the in-game HUD anchor editor (`F2` visual outlines, `F3` per-piece list) |
| `Alt+Enter` | Toggle borderless fullscreen |

Key microphone and clock settings in `settings.ini`:

- `mic_device` — Recording device name (`""` = system default, matching `SDL_GetAudioDeviceName()`).
- `mic_gain` — Recording input gain multiplier (`0`–`200`, default `100`%).
- `mic_mode` — `always_on` (default) or `ptt` (Push-to-Talk).
- `mic_muted` — Mute microphone input (`false` / `true`).
- `mic_ptt_key` — SDL scancode name for Push-to-Talk (default `V`).
- `rtc_offset_seconds` — Persistent signed offset applied on top of the host clock (seconds, default `0`).

> [!NOTE]
> Seaman reacts to backward jumps in the Dreamcast clock. Use the `+1h` / `+6h` / `+12h` / `+24h` controls carefully if you want to keep your tank's timeline intact before resetting to real time.

### Packaging a Clean-Room Release

```powershell
python tools/package_release.py
```

Stages strictly whitelisted files, checks for forbidden Dreamcast extensions/signatures and local-path/PII leaks (ASCII and UTF-16LE), and writes `dist/seaman-recomp-v<VERSION>-win64.zip` plus `dist/SHA256SUMS.txt`.

---

## Clean-Room Policy

- `.gitignore` blocks all disc images (`*.cue`, `*.gdi`, `*.chd`, `*.iso`, `*.bin`), extracted binaries (`game/extracted/`), local builds (`build/`), settings, and VMU saves (`*.vmu`, `*.vms`, `*.vmi`).
- A Git `pre-commit` hook runs `dreamcomp/tools/audit.py` to reject staged copyrighted assets or disc signatures.
- No copyrighted audio, speech models, textures, or executables are distributed with this repository.

---

## Documentation

- [docs/findings/phase-00.md](docs/findings/phase-00.md) — Phase 00 disc, `syWssip`, RTC, and display survey

---

## License

Licensed under the **GNU General Public License v2.0** — see [LICENSE](LICENSE).
