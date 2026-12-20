# Phase 2: Boot Bring-Up, Widescreen Recon & Controls — Seaman (USA)

## 1. Boot Bring-Up Status

### Root Cause of `0x0C0101D2` Fault
`0x0C0101BC..0x0C0101D2` in `1ST_READ.BIN` is Metrowerks CodeWarrior's SH-4 pointer-to-member-function dispatch thunk (`__ptmf_scall`, 48 references across game code):

```asm
0x0C0101BC: mov.l  @r0, r1         ; this delta
0x0C0101BE: mov.l  @(4,r0), r2     ; vtable offset (<0 if direct ptr)
0x0C0101C0: mov.l  @(8,r0), r3     ; fn ptr or vptr offset
0x0C0101C2: cmp/pz r2
0x0C0101C4: bf.s   0x0C0101D0
0x0C0101C6: add    r1, r4
0x0C0101C8: add    r4, r3
0x0C0101CA: mov.l  @r3, r3
0x0C0101CC: add    r2, r3
0x0C0101CE: mov.l  @r3, r3
0x0C0101D0: jmp    @r3
0x0C0101D2: .word  0x0000          ; literal 0x0000 in delay slot (not 0x0009 NOP)
```

Workaround in `src/seaman.cpp` (`DC_HOOK_ENTRY(ptmf_scall)` wired at `0x8C0101BC` in `game/seaman.toml`): executes the exact register/memory dispatch and calls `dream::sh4::call_indirect(c, m, target)` without hitting `unimplemented(0x0000)`. No `dreamcomp/` engine edits required.

### Verified `game/seaman.toml` Config
- 5 Katana relocations below `0x8C010000`:
  - `0x0C1FB098` (0x34) -> `0x8C000000` (VBR+0x000 general exception stub)
  - `0x0C1FB004` (0x3C) -> `0x8C000100` (VBR+0x100 reset stub)
  - `0x0C1FB004` (0x3C) -> `0x8C000400` (VBR+0x400 TLB/cache stub)
  - `0x0C1FB03C` (0x60) -> `0x8C000600` (VBR+0x600 interrupt entry stub)
  - `0x0C278598` (0x30) -> `0x8C00F3FC` (tail stub; note 1 word not lowered)
- 16 Round-1 `[functions] extra` targets + 3 Round-2 targets (`0x0C02203E`, `0x0C1FCBE2`, `0x0C1FCBEC`).

### Windowed Boot Run (1,800 Guest Frames, Temp VMU, No Mic)
- Exit code `0` (`stop: frame limit`), `guest: 29.852 s`, `host: 24.91 s` (1.1x real time windowed; headless 1,200 frames = 4.3x real time).
- `PVR: 18,940 TA chunks, 808 list inits, 803 renders (803 done), 804 frame swaps`.
- `textures: 7 decoded, 0 failed`.
- `AICA: 1 key-on, 127,272 non-zero samples`.
- `memory card (Slot 0, 0x01)`: 15 block reads, 0 block writes, 1 media-info read, 2 screen writes.
- `maple frames by recipient`: `01:19`, `02:1`, `20:1772`, `60:1772`, `a0:1772`, `e0:1772`.
- `maple frames by command`: `01:5319` (`kDeviceRequest`), `09:1771` (`kGetCondition`), `0a:1`, `0b:15`, `0c:2`.
- Screen progression confirmed via rendered 1280x960 PNG captures:
  1. Presented frame 60: Vivarium logo (`PRESENTED BY VIVARIUM © 1999,2000`)
  2. Presented frame 300: CRI ADX logo (`Copyright © 1996, 1998 CRI`)
  3. Presented frames 450–750: `"The microphone is not connected. Insert the microphone into Expansion Socket 2 of the controller connected to Control Port A."` (`WARNING_NOMIC`)

Note: With no Microphone attached on Port A Slot 1 (`0x02`), Seaman correctly stops at `WARNING_NOMIC` and does not send `kMicControl` (`0x0F`).

## 2. Widescreen & Projection Patch (Verified Live)

No `1.0f / 640.0f` (`0x3ACCCCCD`) literal exists in `1ST_READ.BIN`. Instead, Seaman uses **Ninja Ver 01100107** (`_nj_screen_` globals), verified live via `--dump 0x0C4AA4A8:128`:

| Address | Value (4:3) | Field |
|---|---|---|
| `0x8C4AA4A8` | `12223.296f` | `_nj_screen_.dist` |
| `0x8C4AA4AC` | `640.0f` | `_nj_screen_.w` |
| `0x8C4AA4B0` | `480.0f` | `_nj_screen_.h` |
| `0x8C4AA4B4` | `320.0f` | `_nj_screen_.cx` |
| `0x8C4AA4B8` | `240.0f` | `_nj_screen_.cy` |
| `0x8C4AA4BC` | `0x8CCCB020` | current matrix stack ptr |
| `0x8C4AA4C0` | `0x8CCCB020` | matrix base ptr |
| `0x8C4AA4D4` | `1.0f` | near clip |
| `0x8C4AA4D8` | `65535.0f` | far clip |
| `0x8C4AA4DC` | `1.0f` | **`_nj_screen_aspect_x_`** (multiplied into X in `fn_0c214554`) |
| `0x8C4AA4E0` | `1.0f` | **`_nj_screen_aspect_y_`** (init guard) |
| `0x8C4AA508` | `640` | integer width |
| `0x8C4AA50C` | `480` | integer height |

Implemented in `src/seaman.cpp`:
- `apply_widescreen()`: once `_nj_screen_aspect_y_ == 1.0f`, writes `(4.0f / 3.0f) / clamp(aspect, 4/3, 32/9)` into `0x8C4AA4DC` (`0.75f` at `16:9`, `1.0f` at `4:3`). `widescreen_anamorphic = true`.
- `p.hud`: `enabled = true`, `min_shared = 2`, `overlay_z = 1000.0f`, `full_width = 600.0f`, **`polygons = false`** (`backdrop_cover = 0.6f`).
  - **Wave 5 finding (critical!):** `hud.polygons = true` was initially tried on the `CAUTION SEAMAN` sign (`z=0.062/0.063` flat `para_type=4` quads), **but inside the live 3D aquarium tank, the tank's back wall, top/bottom glass rails, and sand cross-section are also ordinary translucent `para_type=4` polygons sharing depths.** Keeping `polygons = true` squished those 3D tank faces back to 4:3 width while side walls and the thermometer widened to 16:9, ripping two vertical black gaps inside the tank. Flipping **`polygons = false`** restores **100% seamless 3D tank glass geometry** edge-to-edge in 16:9 with zero gaps and the thermometer flush against the right glass pane.

## 3. End-to-End Verification Summary (Waves 4 & 5)
- **Round 3 + 4 config:** folded `0x0C01E91E` (Round 3) and live 3D tank targets `0x0C0ACAEC`, `0x0C0ACB0C`, `0x0C0AD354` (Round 4; note: `0x0C26C964` is `syRtc`'s cumulative days-per-month table, NOT code).
- **PortInfo flags:** `has_rumble = false`, `has_microphone = true`, `has_rtc_controls = true`, `default_fps = "60"`, `players = 1`, `show_mods = false`.
- **Full `INTRO_FIRST` -> `Press Start Button` -> Live 3D Aquarium Tank:**
  - `INTRO_FIRST` plays Leonard Nimoy's opening narration over `CAUTION SEAMAN` + live ticking clock (`Jun. 10, 12:00 AM` -> `12:01 AM`), then shows `Press Start Button` at presented frame ~7,500.
  - Pressing `Start` loads `Now Loading...` -> live 3D aquarium tank (glass walls, water surface, sand slope, bubbles, hanging heater cord, right-wall thermometer).
  - First-boot Day 1 tank vertex lighting starts intentionally dim (`0xFF0F0F0F`, ~6% RGB) until lighting/heater cues advance.
- **Maple Microphone (16-bit PCM) + Live Laptop Mic:**
  - Synthetic TTS WAV (`11025 Hz` 16-bit signed mono SAPI `"Hello. Hello Seaman..."`): `BasicControl param=0x80 enable=1 rate=11025 bits=16`; `12,226 polls, 2,248,752 samples sent, 54 ctrl cmds, 1 reset`, zero hangs/errors.
  - Live Windows default laptop microphone (`--mic`, no `--mic-wav`): `mic: capturing from 'default' @ 11025 Hz mono S16`, `audio: 404,282 samples played, 0 dropped, 0 underruns, playback ratio 0.9970`, 60.0 FPS pacing (`mean 16.75 ms, p50 16.65 ms`).
- **VMU Persistence & `+24h` RTC:** Run 1 (`1591660800` = `Jun. 9, 2020`) created & saved habitat (`211 reads, 284 writes`); Run 2 (`1591747200` = `Jun. 10, 2020`) loaded existing habitat (`190 reads, 0 writes`).
- **UI & Launcher:** v2 human-faced fish launcher renders cleanly; `General` tab shows `CLOCK & TIME` (`+1H/+6H/+12H/+24H/REAL TIME`, **no Rumble slider**); `Graphics` tab defaults to `2X`, `EXPANDED` (16:9), `WINDOWED`; `Sound` tab shows `MICROPHONE` (`Input device`, `Input gain`, `Capture mode`, `Mute`, `Push-to-talk key`).

## 4. Controls & `seaman_wasd_mouse_preset()`

Implemented in `src/seaman.cpp`:
- `WASD` / `Arrow Keys`: Analog Stick (cursor movement in tank); `Arrow Keys`: D-Pad
- `Space` / `LMB`: `A` (Hold to Talk / Grab / Tap glass)
- `RMB` / `X`: `B` (Cancel / Let go)
- `C` / `Z`: `X` / `Y`
- `Q` / `E`: `L` / `R` triggers
- `Return`: `Start`
