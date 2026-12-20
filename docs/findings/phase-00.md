# Phase 0: Static Analysis — Seaman (USA)

## 1. Disc / `IP.BIN` Metadata

Source image: Redump USA multi-track GD-ROM (`Seaman (USA).cue`, Tracks 1–3).

| Field | Value |
|---|---|
| Hardware ID | `SEGA SEGAKATANA` |
| Maker ID | `SEGA ENTERPRISES` |
| Device Info | `FFD9 GD-ROM1/1` (`crc_stored = 65497`, `crc_computed = 65497`) |
| Area Symbols | `U` (USA / NTSC) |
| Peripherals | `0799C10` |
| Product Number | `MK-51048` |
| Product Version | `V1.001` |
| Release Date | `20000609` |
| Boot Filename | `1ST_READ.BIN` |
| Company | `SEGA ENTERPRISES` |
| Title | `SEAMAN` |
| `IP.BIN` SHA-1 | `5e59867feab693ab59a0a9b52fa580f95bf5aa25` |
| Volume ID | `FC8A1` (504,150 sectors, 2048 B logical block size) |

### Peripherals Bitmask (`0x0799C10`)
- Bit 4 (`0x0000010`): VGA box support
- Bit 10 (`0x0000400`): **Microphone device (Sound Input Peripheral / SIP)**
- Bit 11 (`0x0000800`): Memory card (VMU)
- Bit 12 (`0x0001000`): Start, A, B, D-Pad
- Bit 15 (`0x0008000`): X button
- Bit 16 (`0x0010000`): Y button
- Bit 19 (`0x0080000`): Analog R trigger
- Bit 20 (`0x0100000`): Analog L trigger
- Bit 21 (`0x0200000`): Analog horizontal axis
- Bit 22 (`0x0400000`): Analog vertical axis
- **Bit 0 (Windows CE):** `0` (native Katana binary, NOT WinCE)
- **Bit 9 (Purupuru / Rumble Pack):** `0` (no rumble support)

## 2. ISO9660 Inventory Summary

Total files: **1,704** (`997,935,474` bytes across 3 directories).

| Directory | Files | Total Bytes | Contents |
|---|---:|---:|---|
| `/` | 10 | 931,148,124 | `1ST_READ.BIN`, `ADXPACK.AFS`, `ASR16V2_AEV200_FLOAT_4B.LNG`, `MANATEE.DRV`, `SEAMANSOUND.MLT`, `SM2000US._VM`, `TMCPACK.DAT`, `TMCPACK.IDX`, `VM_APP_ICON.VMI`, `VM_USER_ICON.VMI` |
| `/GRAPHICS` | 451 | 42,441,100 | `.PVM`, `.PVR`, `.NJ`, `.NJD`, `.NJM`, `.NJS`, `.NPD` |
| `/SPEECH` | 1,243 | 24,346,250 | 1,159 `.CWP` grammar/context files, 42 `.SDP`, 42 `.SCL` |

### Extension Breakdown
| Ext | Count | Bytes | Role |
|---|---:|---:|---|
| `.AFS` | 1 | 925,476,864 | `ADXPACK.AFS` — CRI ADX voice/dialogue pack |
| `.NPD` | 23 | 21,854,208 | Motion packs |
| `.SDP` | 42 | 20,523,008 | Speech recognition data packs |
| `.PVM` | 93 | 15,959,952 | PowerVR texture archives |
| `.CWP` | 1,159 | 3,755,680 | Context/grammar files for `asr1600` |
| `.BIN` | 1 | 2,525,088 | `1ST_READ.BIN` (only SH-4 executable on disc) |
| `.PVR` | 179 | 1,683,984 | PowerVR textures |
| `.MLT` | 1 | 1,100,320 | `SEAMANSOUND.MLT` (Manatee/sound bank) |
| `.NJM` | 52 | 1,068,352 | Ninja motions |
| `.DAT` | 1 | 884,074 | `TMCPACK.DAT` |
| `.NJ` | 58 | 743,108 | Ninja models |
| `.NJD` | 27 | 726,100 | Ninja model data |
| `.LNG` | 1 | 657,410 | `ASR16V2_AEV200_FLOAT_4B.LNG` (ASR acoustic/language model) |
| `.IDX` | 1 | 458,640 | `TMCPACK.IDX` |
| `.NJS` | 19 | 405,396 | Ninja shape/scene data |
| `.SCL` | 42 | 67,562 | Speech context list files |
| `.DRV` | 1 | 33,568 | `MANATEE.DRV` (ARM7 AICA sound driver) |
| `._VM` | 1 | 10,752 | `SM2000US._VM` (VMU storage template) |
| `.VMI` | 2 | 1,408 | VMU icon files (`VM_APP_ICON.VMI`, `VM_USER_ICON.VMI`) |

**Dynamic SH-4 Overlays:** None. `1ST_READ.BIN` is the sole SH-4 executable on the disc.

## 3. `1ST_READ.BIN` Static Analysis

- **Size:** `2,525,088` bytes (`0x2687A0`)
- **SHA-1:** `ce26273da7a29fc5e7b4612c8f289218a54e5a6e`
- **Load / Link / Entry:** `0x8C010000` / `0x0C010000` / `0x8C010000` (unscrambled Katana binary; ends at `0x8C2787A0`)
- **Entry Bytes:** `09 00 09 00 09 00 09 00 09 00 09 00 05 d0 02 61 ...` (standard SH-4 NOP sled + init stub)

### SDK & Middleware Versions (NOT WinCE)
- `Shinobi Library for Dreamcast Version 1.65` (`Build:Dec 07 1999 10:48:27`)
- `Ninja Ver 01100107 Build:Dec 21 1999 12:49:59`
- `KAMUI Ver 1.11.0.0 Build:Jul 26 1999 19:23:10`
- `KMUTIL Ver 1.0.0.0 Build:Jul 26 1999 19:23:26`
- `syStartCw Ver 1.17 Build:Dec 01 1999 12:18:00`
- `syRtc Ver 1.02 Build:May 31 1999 09:05:20`
- `syWssip Ver 1.04 Build:Jun 28 1999 16:52:13` (Sega Sound Input Peripheral / Microphone)
- `pd Ver 1.50 Build:Jul 30 1999 15:01:33`, `pdLcd Ver 1.04`, `pdTmr Ver 1.06`
- `bu Ver 1.47 Build:May 25 1999 17:27:29` (Backup/VMU)
- `gdFs Ver 1.09 Build:Nov 25 1999 22:59:21`
- `syG2 Ver 1.01.12`, `syCache Ver 1.52`, `syChain Ver 1.50`, `syInt Ver 1.50`, `syMalloc Ver 1.50`, `syMmu Ver 1.50`, `sySq Ver 1.50`, `syHw Ver 1.07`
- `Version: asr1600 v2.0.002.b` (speech recognition engine loading `asr16v2_aev200_float_4b.lng` and `SPEECH/*.cwp`)
- CRI ADX / Manatee (`ADXPACK.AFS`, `MANATEE.DRV`, `SeamanSound.mlt`, `mwSndOpenPort` / `sdPstm*` error strings)

### Microphone, Warnings & System Strings
- `0x8C13CB56`: `MIC_ICON` / `Failed to load mic icon textuer..`
- `0x8C13CBB4`: `WARNING_NOPAD`
- `0x8C13CBC2`: `WARNING_NOMIC`
- `0x8C13CBD0`: `WARNING_NOVMS`
- `0x8C13CBDE`: `WARNING_NOTFOUND`
- `0x8C13CA5E`: `MADTIME` (RTC clock-tampering / mismatch state string)
- `0x8C13D13D`: `SM2000US.USR`, `0x8C13D14A`: `SM2000US.INC`, `0x8C13D16F`: `SM2000US._VM`
- `0x8C13CA6E`: `Seaman User Data` (`SEAMAN`) / `Seaman Storage Matrix` (`SEAMAN SM`)
- `0x8C140B22..0x8C140B70`: `CALENDAR1999`..`CALENDAR2004`, `CALENDARXXXX`, `USER_SPECIAL_DAY`

### Hardware Register Literals
- **AICA RTC:** `0xA0710000` (`0x8C1F8698`), `0xA0710004` (`0x8C1F86AC`), `0xA0710008` (`0x8C1F86A4`)
- **Maple DMA:** `MDSTAR` `0xA05F6C04` (`0x8C26CC14`, `0x8C26CE60`), `MDEN` `0xA05F6C14` (`0x8C26CC24`), `MDST` `0xA05F6C18` (`0x8C26CD94`), `MSYS` `0xA05F6C80` (`0x8C26CC2C`), `MDSEL` `0xA05F6C8C` (`0x8C26CC34`)
- **PVR Video:** `VO_CONTROL` `0xA05F80E8`, `FB_R_CTRL` `0xA05F8044`, `FB_R_SIZE` `0xA05F805C`

### Display / Aspect / VSync Constants
- `1.0f / 640.0f` (`0x3ACCCCCD`): **0 aligned hits** (widescreen patching will need Kamui/Ninja projection inspection, not a Spawn-style `0x3ACCCCCD` literal).
- `640.0f` (`0x44200000`): 16 aligned hits (`0x8C0C082C`, `0x8C0C2B70`, `0x8C0C5BCC`, `0x8C0C78D8`, `0x8C0FF7C4`, `0x8C0FFB6C`, ...)
- `480.0f` (`0x43F00000`): 23 aligned hits
- `320.0f` (`0x43A00000`): 16 aligned hits
- `240.0f` (`0x43700000`): 7 aligned hits
- `3/4` (`0x3F400000`): 11 aligned hits; `4/3` (`0x3FAAAAAB`): 0 aligned hits
- Kamui timing strings: `VSYNCCount` (`0x8C26D2CC`), `VSYNCTimeOut` (`0x8C26D368`), `RenderTimeOut` (`0x8C26D348`), `VertexTimeOut` (`0x8C26D358`)
