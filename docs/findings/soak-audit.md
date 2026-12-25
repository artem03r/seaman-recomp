# Automated QA, Static Coverage & Audio/Visual Soak Audit (`dreamcomp@fe9fbea`)

Clean-room audit of `Seaman` (USA, `MK-51048` V1.001) after fast-forwarding `dreamcomp/` from `ffb0b0c` to `fe9fbea` (which includes `b68b617`: `128M` OIT node pool clamped to `maxStorageBufferRange / 16`, `64` fragments/px, `ALWAYS`-depth OIT fix, `Live::retarget()` resize fix, `--wav`, `--settings`-adjacent VMU, AICA RTC host wall-clock seeding, Maple Mic SIP, and `lt`/`rt` press tokens). No `game/seaman.toml` edits, version bumps, packaging, commits, or pushes were performed.

- **Build & Unit Tests:** Incremental `cmake --build build --parallel` exited `0` (`[17/17]`, linking `seaman-recomp.exe`). Both `test_maple_mic.exe` (`11/11` test cases, `97/97` assertions) and `dreamcomp_hud_tests.exe` (`hud tests: all passed`) passed. (`dreamcomp_launcher_tests` is not built in this configuration.)

---

## 1. Static Function-Table Sweep (`1ST_READ.BIN`)

Scanned every 4-byte aligned Dreamcast RAM pointer (`0x0Cxxxxxx` / `0x8Cxxxxxx`) across `1ST_READ.BIN` (`2,525,088` B, `0x0C010000..0x0C2787A0`; `0` external SH-4 overlays exist in `game/seaman.toml`) against all `11,189` translated functions in `build/game/gen/seaman.functions.json` (using JSON `"entry"`/`"end"` fields; plus `7` functions across the 5 small `seaman_reloc_*.functions.json` stubs) for even addresses with genuine SH-4 prologues (`sts.l pr,@-r15`, `mov.l r8..r14,@-r15`, `fmov fr12..fr15,@-r15`).

**Result: `19` standalone missing functions (`0` interior/data false positives; `0` hit during soak).**

| Table / Cluster | Ref Range | Missing Count | Exact Missing Addresses | Notes |
|---|---|---:|---|---|
| Library / Render-dispatch table (`0x0C2756C0..0x0C275700`) | `0x0C2756C4..0x0C2756F8` | **`7`** | `0x0C208484`, `0x0C208B00`, `0x0C208E00`, `0x0C2090E0`, `0x0C209380`, `0x0C209C00`, `0x0C209E80` | Flanked directly by translated entries (`0x8C208380`, `0x8C208680`, `0x8C209600`, `0x8C20A0A6`) |
| Library dispatch pair (`0x0C277A80..0x0C277A8C`) | `0x0C277A88..0x0C277A8C` | **`2`** | `0x0C22B7A8`, `0x0C22BB70` | Adjacent to translated entries `0x8C230F70`, `0x8C22DD84` |
| Callback table (`0x0C13CDA4..0x0C13CDC8`) | `0x0C13CDB4` | **`1`** | `0x0C0CB668` | `{0xFFFFFFFF, fn, 0x00000000}` entry flanked by translated `0x8C0CB5C8` and `0x8C0CB9C8` |
| Game-code CodeWarrior vtables (`0x0C129AB0..0x0C12C3E0`) | `0x0C129ABC`, `0x0C12A048`, `0x0C12A084`, `0x0C12AB60`, `0x0C12AB74`, `0x0C12AF20`, `0x0C12B0D4`, `0x0C12B158`, `0x0C12C3D0` | **`9`** | `0x0C026968` (3 refs), `0x0C03C43C`, `0x0C05D860`, `0x0C09DEC8`, `0x0C09E2E8`, `0x0C0A481C`, `0x0C0ABC38`, `0x0C0AD7EC`, `0x0C103100` | Every entry sits inside a pointer table flanked by translated functions (`0x0C026968` referenced at `0x0C129ABC`, `0x0C129ED4`, `0x0C12A468`) |

None of these `19` entries were executed during the soak sweep (`suggest.toml` emitted `nothing to add` across all 6 scenarios). They are safe to batch into `game/seaman.toml` `[functions].extra` whenever you next rebuild `gen/seaman.cpp` to eliminate potential late-game interpreter fallbacks (e.g., later evolutionary stages / speech events).

---

## 2. Automated Soak Sweep & WAV Audio Analysis (`tools/soak_sweep.py`)

All 6 scenarios ran `--window --no-launcher --no-audio --unthrottled --mic --no-rumble --mic-wav <temp_tts.wav> --mic-loop --vmu <temp>/vmu.bin --wav <temp>/audio.wav --suggest-config` on NVIDIA GeForce GTX 1060. Every scenario exited `0` with `0` crashes, `0` traps, `0` unmapped memory accesses, `0/0` refused ch2/G2 DMAs, `0` failed textures, `0` clicks, `0` stuck non-silent PCM blocks, `0.000%` hard clip, and `0` untranslated indirect call targets.

| Scenario | Exit | RT | Traps | Unmapped | ch2/G2 Refused | Tex Fail | VMU | Key-ons | Audio (drop/clk/stuck/clip% / RMS) | Untranslated |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| `intro_newgame_vmu` *(blank VMU)* | 0 | 1.1x | 0 | 0 | 0/0 | 0 | 131072B (r=211,w=284) | 5 | 2/0/0/0.000% (-26.3dB) | none |
| `tank_16x9` *(saved VMU)* | 0 | 1.1x | 0 | 0 | 0/0 | 0 | 131072B (r=322,w=0) | 6 | 1/0/0/0.000% (-21.5dB) | none |
| `tank_21x9_center` (`3440:1440`) | 0 | 1.1x | 0 | 0 | 0/0 | 0 | 131072B (r=322,w=0) | 6 | 1/0/0/0.000% (-21.5dB) | none |
| `tank_21x9_edges` (`3440:1440`) | 0 | 1.1x | 0 | 0 | 0/0 | 0 | 131072B (r=322,w=0) | 6 | 1/0/0/0.000% (-21.5dB) | none |
| `storage_matrix_grab_zoom` | 0 | 1.1x | 0 | 0 | 0/0 | 0 | 131072B (r=322,w=0) | 8 | 2/0/0/0.000% (-21.9dB) | none |
| `scale6_oit` (`5120x2880`) | 0 | 1.1x | 0 | 0 | 0/0 | 0 | 131072B (r=322,w=0) | 6 | 1/0/0/0.000% (-21.8dB) | none |

### Targeted Follow-Up Verification Runs (`oit6_lit` & `sm_check`)
- **`oit6_lit` (`5120x2880` `6x` `16:9`, lit tank `LIGHT` ON + `HEATER`/`AIR` panels + `Y` zoom):** exit `0`, `4,388` renders (`4,388` done), `60` textures decoded (`0` failed), `0` untranslated, `0` unmapped.
- **`sm_check` (`1707x960` `16:9`, `lt@9000` Storage Matrix):** exit `0`, `4,288` renders (`4,288` done), `66` textures decoded (`0` failed), `0` untranslated, `0` unmapped.

### Maple Microphone, AICA RTC & VMU Persistence Checks
- **AICA RTC (unseeded host local wall clock):** Every scenario logged `rtc: local+0 s -> dc=2429363559..2429364288` and displayed exact local time on both the new-habitat screen (`12 Month 25 Day 2026 Year.`) and the `CAUTION SEAMAN` sign (`Dec. 25, 3:15 PM` / `3:18 PM` / `3:20 PM`).
- **Maple Microphone (SIP, `11025 Hz` 16-bit signed PCM):** Every scenario logged `8,826..9,826` polls, `1.62M..1.81M` samples sent, `54` control commands, `1` reset (`sampling on, 11025 Hz, 16-bit, gain 0x0f`).
- **VMU Save Persistence:** `intro_newgame_vmu` created a clean `131,072` B VMU (`r=211, w=284`); all 5 follow-up scenarios reloaded that exact VMU cleanly (`r=322, w=0`) with zero `WARNING_NOVMS` or `MADTIME` errors.

### WAV Dropout Timestamp Diagnosis
Every reported silence run (`> 25 ms`) aligns strictly with intentional scene/load transitions — **zero mid-dialogue dropouts** during Leonard Nimoy's entire ~113 s `INTRO_FIRST` narration:
- `intro_newgame_vmu`: `14.368s (len=0.857s)` = Vivarium/ADX logo -> new-habitat prompt; `17.115s (len=112.679s)` = waiting on `"Saving data..."` / `"Press Start Button"` sign before `start@1500` launches `INTRO_FIRST`.
- `tank_16x9`, `tank_21x9_center`, `tank_21x9_edges`, `scale6_oit`: single `127.524s (len=9.582s)` silence = loading transition after `start@7500` exiting `INTRO_FIRST` into the 3D aquarium tank.
- `storage_matrix_grab_zoom`: `127.524s (len=9.582s)` = tank load; `147.149s (len=5.238s)` = transition into Storage Matrix after `lt@8800`.

---

## 3. Targeted Regression & Visual Inspection

### `src/seaman.cpp` & Config Audit
1. **`g_storage_matrix_ttl` lifecycle (minor):** Declared as a static `std::atomic<int>` with no `on_start` reset. Safe for single-run processes, but adding `p.on_start` to reset it to `0` prevents stale state if an in-process restart ever happens.
2. **`p.hud.allow_edges` defaults to `true` (minor):** `recomplauncher.json` defaults `hud_layout` to `"edges"`. At `21:9` (`3440:1440`), `tank_21x9_center` and `tank_21x9_edges` rendered identically because `AIR 000.1` sits in the center third, but Seaman layers 2D overlays over 3D-projected aquarium elements — setting `p.hud.allow_edges = false` is safer defensively against edge-snapping if any late-game prompt sits in the outer thirds.
3. **`recomplauncher.json` / `settings.ini`:** Matches `dreamcomp@fe9fbea` (`--settings {data}/settings.ini` with adjacent `{data}/vmu_a1.bin`).

### Visual Screenshot Audit
- **`16:9` Lit Tank (`oit6_lit`, `5120x2880` `6x` OIT):** Clean glass walls, emerald water surface, sand slope, thermometer, hanging cord, and crisp `HEATER 000.0` / `AIR 000.1` panels — **zero alternating tile-column dropouts**, **zero refraction seams**, `1.1x` RT on GTX 1060.
- **`16:9` Storage Matrix (`sm_check`, `1707x960`):** All 12 slots (white egg + glow sphere + 11 food pellets) sit **dead-center** inside the 4×3 blue grid boxes. (The slight right-hand margin is Seaman's native 4:3 backdrop space where the held-item icon renders when carrying an item.)
- **`21:9` (`3440:1440`) `center` vs `edges`:** 3D tank glass walls are seamless edge-to-edge with zero clipping. The `CAUTION SEAMAN` yellow sign plate & `Dec. 25, 3:18 PM` plate stretch horizontally at `21:9` (their baked quad exceeds `full_width = 600.0f` / backdrop cover rule), while the overlaid `12 Month 25 Day 2026 Year.` / `Dec. 25, 3:18 PM` text stays properly centered. Tank `AIR` / `000.1` overlays are centered and identical between `center` and `edges`.
- **Note on `tools/soak_sweep.py` timing:** In `storage_matrix_grab_zoom`, `lt@8800` decoded `101` textures (+41 over the tank's `60`), confirming the Storage Matrix opened, though the screenshot window landed on tank frames while `sm_check` (`lt@9000`) captured the grid directly.

---

## 4. Recommended Next Steps (Separated by Scope)

| Item | Severity | Fix Scope | Requires `gen/*.cpp` Rebuild? |
|---|---|---|---|
| **Bump `dreamcomp` submodule to `fe9fbea` (`b68b617` `128M` OIT pool)** | **Medium-High** | Fast-forward submodule pointer (already tested & green here) | **No** (relink only) |
| **`CAUTION SEAMAN` yellow sign horizontal stretch at `21:9` (`3440:1440`)** | Low (cosmetic sign screen only) | Optional `game/hud_overrides.ini` entry (`full=1 anchor=center`) or leave as backdrop | **No** |
| **Reset `g_storage_matrix_ttl` in `on_start` + set `p.hud.allow_edges = false`** | Low (defensive hygiene) | Small edit in `src/seaman.cpp` | **No** (relink only) |
| **`19` missing standalone vtable/dispatch functions in `1ST_READ.BIN`** | Low (`0` hit in soak) | Batch into `game/seaman.toml` `[functions].extra` | **Yes** |
| **Audio / Mic / RTC / VMU / `6x` OIT** | None | All clean (`0` clicks, `0` stuck blocks, `0.000%` clip, `0` failed textures) | No |

---

## 5. `v0.1.1` Post-Rebuild Verification

- Bumped `CMakeLists.txt` to `0.1.1`, fast-forwarded `dreamcomp/` to `fe9fbea` (including `b68b617` `128M` OIT pool / `Live::retarget()` resize-crash fix), patched `src/seaman.cpp` (`on_start` reset for `g_storage_matrix_ttl`, `p.hud.allow_edges = false`), updated `recomplauncher.json` default `hud_layout = "center"`, and added all `19` static table/vtable entries to `game/seaman.toml` `[functions].extra`.
- Incremental rebuild (`seaman_boot`, switching hung Windows SDK `rc.exe` to `llvm-rc.exe` in local build `rules.ninja`): exited `0` (`[15/15]`). `build/game/gen/seaman.functions.json` grew `11,189 -> 11,208` functions (`19/19` added addresses verified present; **100% static function-table coverage** across `1ST_READ.BIN`).
- Unit tests: `test_maple_mic.exe` **`11/11` (`97/97` assertions)** and `dreamcomp_hud_tests.exe` **`hud tests: all passed`**.
- Smoke soak (`tools/soak_sweep.py --only intro_newgame_vmu`): `exit=0`, `crash=False`, `1.1x` RT, `traps=0`, `unmapped=0`, `dma=0/0`, `tex_fail=0`, `vmu=131,072` B (`r=211, w=284`), `5` key-ons, `audio(dur=150.0s, peak=0.0dB, rms=-26.3dB, drops=2, clicks=0, stuck=0, clip=0.000%)`, `rtc: local+0 s`, `mic: 8,826 polls, 1,623,432 samples sent, 54 ctrl cmds, 1 reset (11025 Hz, 16-bit)`, `untrans=0` (`suggest.toml: nothing to add`).
