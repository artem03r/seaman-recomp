#!/usr/bin/env python3
"""Automated headless/windowed soak sweep for Seaman (USA, MK-51048 V1.001).

Runs seaman-recomp.exe unthrottled across Seaman's key scenarios:
  - Intro / Leonard Nimoy narrator + new habitat creation + live host RTC check
  - Lit 3D aquarium tank at 16:9 and true 21:9 (3440:1440)
  - hud_layout=center vs hud_layout=edges enforcement check at 21:9
  - Storage Matrix (lt), egg grab (x + rt), return to tank, and camera zoom (y)
  - 6x internal resolution (5120x2880) OIT stress check on lit + zoomed tank views
  - VMU save persistence check (131,072 B VMU written cleanly)

Analyzes every 16-bit stereo 44.1 kHz WAV for mid-stream silence dropouts
(> 25 ms), sharp clicks/pops (|ds| > 16000 over < 4000 local RMS), stuck
non-silent 2048-frame PCM blocks, hard clip %, and peak/RMS dBFS. Parses every
log for traps, unmapped memory accesses, refused ch2/G2 DMAs, failed textures,
AICA audio health, Maple Microphone SIP status, AICA RTC seeding, and
untranslated indirect call targets.

Clean-room: contains zero hardcoded local user paths or disc data.
"""
from __future__ import annotations

import argparse
import array
import glob
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _hold(btn: str, start: int, count: int, step: int = 8) -> str:
    return ",".join(f"{btn}@{start + i * step}" for i in range(count))


# Verified Seaman (USA) boot timings (2026-12-25, --unthrottled):
#   Blank VMU:
#     ~1100: WARNING/new habitat -> left+a creates habitat -> "Press Start Button"
#     ~1500: Start launches Leonard Nimoy INTRO_FIRST narration (~100s / ~6000 frames)
#     ~7500: "Press Start Button" -> enters 3D aquarium tank (LIGHT starts OFF)
#   Saved VMU (reused via --seed-vmu):
#     ~1200: "Press Start Button" -> Start launches INTRO_FIRST (or skips on later days)
#     ~7200..7500: "Press Start Button" -> single Start enters 3D tank directly!
#     (a second Start inside the tank opens "Do you wish to end the session?")
BLANK_TO_TANK = (
    "left@1100,a@1160,"
    "start@1500,"
    "start@7600,"
    "left@8200,up@8300,up@8360"
)

SAVED_TO_TANK = (
    "start@1200,"
    "start@7500,"
    "left@8100,up@8200,up@8260"
)

SAVED_TO_HEATER = SAVED_TO_TANK + ",right@8500,up@8580"

STORAGE_GRAB_ZOOM = ",".join(
    [
        SAVED_TO_TANK,
        "lt@8800",                     # open Storage Matrix (4x3 blue grid)
        "x@9100,rt@9100",              # grab egg
        "x@9108,rt@9108",
        "x@9116,rt@9116",
        "lt@9140",                     # return to tank while holding egg
        "y@9550",                      # zoom in close on tank / shell / heater
        "y@9700",
    ]
)

DEFAULT_SCENARIOS = [
    {
        "name": "intro_newgame_vmu",
        "desc": "Blank VMU create + host local RTC + Maple Mic SIP + narrator INTRO_FIRST + lit tank (16:9)",
        "aspect": "16:9",
        "scale": 2,
        "max_frames": 9000,
        "press": BLANK_TO_TANK,
        "shots": "1400,7200,8600",
        "env": {},
        "sets": ["hud_layout=center"],
        "uses_seed_vmu": False,
        "use_rtc_seed": False,
    },
    {
        "name": "tank_16x9",
        "desc": "Lit 3D aquarium tank + Habitat HEATER panel (16:9, center HUD)",
        "aspect": "16:9",
        "scale": 2,
        "max_frames": 9000,
        "press": SAVED_TO_HEATER,
        "shots": "8400,8750",
        "env": {},
        "sets": ["hud_layout=center"],
        "uses_seed_vmu": True,
        "use_rtc_seed": False,
    },
    {
        "name": "tank_21x9_center",
        "desc": "Lit 3D tank + CAUTION sign at true 21:9 (3440:1440, hud_layout=center)",
        "aspect": "3440:1440",
        "scale": 2,
        "max_frames": 9000,
        "press": SAVED_TO_HEATER,
        "shots": "2000,8400,8750",
        "env": {},
        "sets": ["hud_layout=center"],
        "uses_seed_vmu": True,
        "use_rtc_seed": False,
    },
    {
        "name": "tank_21x9_edges",
        "desc": "Lit 3D tank + CAUTION sign at true 21:9 (3440:1440, hud_layout=edges)",
        "aspect": "3440:1440",
        "scale": 2,
        "max_frames": 9000,
        "press": SAVED_TO_HEATER,
        "shots": "2000,8400,8750",
        "env": {},
        "sets": ["hud_layout=edges"],
        "uses_seed_vmu": True,
        "use_rtc_seed": False,
    },
    {
        "name": "storage_matrix_grab_zoom",
        "desc": "Storage Matrix (lt), grab egg (x+rt), return to tank, Y zoom close-up (16:9)",
        "aspect": "16:9",
        "scale": 2,
        "max_frames": 10000,
        "press": STORAGE_GRAB_ZOOM,
        "shots": "8950,9300,9850",
        "env": {},
        "sets": ["hud_layout=center"],
        "uses_seed_vmu": True,
        "use_rtc_seed": False,
    },
    {
        "name": "scale6_oit",
        "desc": "6x internal resolution (5120x2880) OIT stress check (lit + zoomed tank)",
        "aspect": "16:9",
        "scale": 6,
        "max_frames": 9800,
        "press": SAVED_TO_HEATER + ",y@8950,y@9150",
        "shots": "8400,8750,9450",
        "env": {},
        "sets": ["hud_layout=center"],
        "uses_seed_vmu": True,
        "use_rtc_seed": False,
    },
]


def analyze_wav(wav_path: Path) -> dict:
    empty = {
        "ok": False,
        "dur_s": 0.0,
        "peak_db": -99.0,
        "rms_db": -99.0,
        "dropouts": 0,
        "clicks": 0,
        "stuck_blocks": 0,
        "clip_pct": 0.0,
    }
    if not wav_path.is_file() or wav_path.stat().st_size < 44:
        return empty
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        sw = wf.getsampwidth()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)
    if sw != 2 or nframes == 0:
        return empty
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    total = len(samples)
    peak = 0
    sum_sq = 0.0
    clips = 0
    first_active = -1
    last_active = -1
    for i, s in enumerate(samples):
        a = -s if s < 0 else s
        if a > peak:
            peak = a
        if a >= 32767:
            clips += 1
        sum_sq += float(s) * float(s)
        if a > 0:
            fi = i // ch
            if first_active < 0:
                first_active = fi
            last_active = fi
    rms = math.sqrt(sum_sq / total) if total else 0.0
    peak_db = 20.0 * math.log10(peak / 32768.0) if peak > 0 else -99.0
    rms_db = 20.0 * math.log10(rms / 32768.0) if rms > 0 else -99.0
    clip_pct = 100.0 * clips / total if total else 0.0

    # Mid-stream silence dropouts: all-zero runs > 25 ms between first & last active frame.
    dropouts = 0
    dropout_thresh = max(1, int(sr * 0.025))
    if first_active >= 0 and last_active > first_active:
        zero_run = 0
        for fi in range(first_active, last_active + 1):
            base = fi * ch
            if samples[base] == 0 and (ch == 1 or samples[base + 1] == 0):
                zero_run += 1
            else:
                if zero_run > dropout_thresh:
                    dropouts += 1
                zero_run = 0

    # Sharp clicks/pops: |s[n] - s[n-1]| > 16000 with surrounding 32-sample RMS < 4000.
    clicks = 0
    win = 32
    n_c = total // ch
    for c_idx in range(ch):
        for i in range(win, n_c - win):
            idx = i * ch + c_idx
            diff = abs(samples[idx] - samples[idx - ch])
            if diff > 16000:
                sq = 0.0
                for j in range(i - win, i):
                    v = samples[j * ch + c_idx]
                    sq += float(v) * float(v)
                if math.sqrt(sq / win) < 4000.0:
                    clicks += 1

    # Stuck/faulty BGM loop blocks: consecutive identical 2048-frame non-silent PCM blocks.
    stuck_blocks = 0
    blk_frames = 2048
    blk_bytes = blk_frames * ch * sw
    prev_blk = None
    zero_blk = b"\x00" * blk_bytes
    for off in range(0, len(raw) - blk_bytes + 1, blk_bytes):
        blk = raw[off : off + blk_bytes]
        if blk != zero_blk and blk == prev_blk:
            stuck_blocks += 1
        prev_blk = blk

    return {
        "ok": True,
        "dur_s": nframes / float(sr),
        "peak_db": peak_db,
        "rms_db": rms_db,
        "dropouts": dropouts,
        "clicks": clicks,
        "stuck_blocks": stuck_blocks,
        "clip_pct": clip_pct,
    }


def parse_log(text: str) -> dict:
    def find_int(pat: str) -> str:
        m = re.search(pat, text)
        return m.group(1) if m else "?"

    traps = find_int(r"traps:\s*(\d+)")
    unmapped = find_int(r"unmapped memory accesses:\s*(\d+)")
    refused_ch2 = find_int(r"ch2 DMA:.*?(\d+)\s*refused")
    refused_g2 = find_int(r"G2 DMA:.*?(\d+)\s*refused")
    key_ons = find_int(r"mixer:\s*(\d+)\s*key-ons")
    nonzero = find_int(r"(\d+)\s+of\s+\d+\s+samples non-zero")
    rt = find_int(r"\(([0-9.]+x real time)\)")
    tex_fail = find_int(r"textures\s+\d+\s+decoded,\s*(\d+)\s+failed")
    vmu_reads = find_int(r"memory card:.*?(\d+)\s+block reads")
    vmu_writes = find_int(r"memory card:.*?(\d+)\s+block writes")
    rtc_match = re.search(r"^(rtc:.*)$", text, re.M)
    rtc_line = rtc_match.group(1).strip() if rtc_match else "missing"
    mic_match = re.search(r"^(microphone:.*)$", text, re.M)
    mic_line = mic_match.group(1).strip() if mic_match else "missing"
    mic_ctrl = re.search(r"maple mic: BasicControl.*", text)
    mic_ctrl_line = mic_ctrl.group(0).strip() if mic_ctrl else "missing"
    vk_errors = len(re.findall(r"\[vulkan validation\]|VUID-", text))

    untrans_counts: dict[str, int] = {}
    for m in re.finditer(r"^\s*(0x[0-9a-fA-F]+)\s+called from\s+(0x[0-9a-fA-F]+)", text, re.M):
        addr = m.group(1).lower()
        untrans_counts[addr] = untrans_counts.get(addr, 0) + 1
    for m in re.finditer(r"^\s*(0x[0-9a-fA-F]+)\s+r\d+\s+x(\d+)", text, re.M):
        addr = m.group(1).lower()
        untrans_counts[addr] = untrans_counts.get(addr, 0) + int(m.group(2))
    crash = bool(re.search(r"crash:|exception 0x|fatal", text, re.I))
    return {
        "traps": traps,
        "unmapped": unmapped,
        "refused_ch2": refused_ch2,
        "refused_g2": refused_g2,
        "key_ons": key_ons,
        "nonzero": nonzero,
        "rt": rt,
        "tex_fail": tex_fail,
        "vmu_reads": vmu_reads,
        "vmu_writes": vmu_writes,
        "rtc_line": rtc_line,
        "mic_line": mic_line,
        "mic_ctrl_line": mic_ctrl_line,
        "vk_errors": vk_errors,
        "untrans": sorted(untrans_counts.items(), key=lambda kv: (-kv[1], kv[0])),
        "crash": crash,
    }


def convert_ppms(run_dir: Path) -> list[str]:
    outs: list[str] = []
    try:
        from PIL import Image
    except ImportError:
        return outs
    for ppm in sorted(glob.glob(str(run_dir / "screenshot-*.ppm"))):
        png = ppm[:-4] + ".png"
        Image.open(ppm).save(png)
        Path(ppm).unlink(missing_ok=True)
        outs.append(png)
    return outs


def main() -> int:
    ap = argparse.ArgumentParser(description="Automated soak sweep for Seaman (USA).")
    ap.add_argument("--exe", default=str(ROOT / "build" / "game" / "seaman-recomp.exe"))
    ap.add_argument("--config", default=str(ROOT / "game" / "seaman.toml"))
    ap.add_argument("--disc", required=True, help="Path to USA Seaman (.cue/.gdi/.chd)")
    ap.add_argument("--out-dir", required=True, help="Directory for logs, temp VMU, and screenshots")
    ap.add_argument("--only", default="", help="Comma-separated scenario names to run")
    ap.add_argument("--extra-path", default="", help="Extra PATH entries (e.g. Vulkan/LLVM bin dirs)")
    ap.add_argument("--mic-wav", default="", help="Optional 11025 Hz mono S16 WAV for deterministic mic input")
    ap.add_argument("--seed-vmu", default="", help="Optional pre-created 128 KB VMU image for saved-VMU scenarios")
    ap.add_argument("--rtc-seed", default="", help="Optional deterministic Unix RTC seed override")
    ap.add_argument("--suggest-config", action="store_true", help="Emit --suggest-config TOML per run")
    ap.add_argument("--keep-wav", action="store_true", help="Keep raw audio.wav files after analysis")
    ap.add_argument("--timeout", type=int, default=600, help="Per-scenario timeout in seconds")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    only_set = {s.strip() for s in args.only.split(",") if s.strip()}

    scenarios = [s for s in DEFAULT_SCENARIOS if not only_set or s["name"] in only_set]
    if not scenarios:
        print("No matching scenarios.", file=sys.stderr)
        return 2

    rows = []
    all_untrans: dict[str, int] = {}

    for sc in scenarios:
        name = sc["name"]
        run_dir = out_dir / name
        run_dir.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        if args.extra_path:
            env["PATH"] = args.extra_path + os.pathsep + env.get("PATH", "")
        env["DREAM_MIC_TRACE"] = "1"
        for k, v in sc["env"].items():
            env[k] = v

        vmu_path = run_dir / "vmu.bin"
        if sc.get("uses_seed_vmu") and args.seed_vmu:
            shutil.copy2(args.seed_vmu, vmu_path)
        else:
            vmu_path.unlink(missing_ok=True)
        wav_path = run_dir / "audio.wav"
        wav_path.unlink(missing_ok=True)

        cmd = [
            args.exe,
            "--config",
            args.config,
            "--disc",
            args.disc,
            "--vmu",
            str(vmu_path),
            "--settings",
            str(run_dir / "settings.ini"),
            "--wav",
            str(wav_path),
            "--no-launcher",
            "--window",
            "--no-audio",
            "--unthrottled",
            "--mic",
            "--no-rumble",
            "--scale",
            str(sc["scale"]),
            "--aspect",
            sc["aspect"],
            "--max-frames",
            str(sc["max_frames"]),
            "--screenshot-at",
            sc["shots"],
        ]
        if args.mic_wav:
            cmd += ["--mic-wav", args.mic_wav, "--mic-loop"]
        if args.rtc_seed and sc.get("use_rtc_seed", True):
            cmd += ["--rtc-seed", str(args.rtc_seed)]
        if args.suggest_config:
            cmd += ["--suggest-config", str(run_dir / "suggest.toml")]
        if sc["press"]:
            cmd += ["--press", sc["press"]]
        for kv in sc["sets"]:
            cmd += ["--set", kv]

        print(f"[soak] Running {name}: {sc['desc']} ...", flush=True)
        proc = subprocess.run(
            cmd,
            cwd=str(run_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=args.timeout,
        )
        (run_dir / "log.txt").write_text(proc.stdout, encoding="utf-8")
        info = parse_log(proc.stdout)
        audio = analyze_wav(wav_path)
        if not args.keep_wav:
            wav_path.unlink(missing_ok=True)
        info["audio"] = audio
        info["vmu_size"] = vmu_path.stat().st_size if vmu_path.is_file() else 0
        pngs = convert_ppms(run_dir)
        for addr, cnt in info["untrans"]:
            all_untrans[addr] = all_untrans.get(addr, 0) + cnt
        rows.append((name, proc.returncode, info, pngs))
        print(
            f"  -> exit={proc.returncode} crash={info['crash']} rt={info['rt']} "
            f"traps={info['traps']} unmapped={info['unmapped']} "
            f"dma={info['refused_ch2']}/{info['refused_g2']} tex_fail={info['tex_fail']} "
            f"vmu={info['vmu_size']}B(r={info['vmu_reads']},w={info['vmu_writes']}) "
            f"keyons={info['key_ons']} audio(dur={audio['dur_s']:.1f}s peak={audio['peak_db']:.1f}dB "
            f"rms={audio['rms_db']:.1f}dB drops={audio['dropouts']} clicks={audio['clicks']} "
            f"stuck={audio['stuck_blocks']} clip={audio['clip_pct']:.3f}%) "
            f"untrans={len(info['untrans'])} shots={len(pngs)}",
            flush=True,
        )
        print(f"     rtc: {info['rtc_line']} | mic: {info['mic_line']}", flush=True)

    lines = [
        "# Seaman Automated Soak Summary",
        "",
        "| Scenario | Exit | RT | Traps | Unmapped | Refused ch2/G2 | Tex Fail | VMU | Key-ons | Audio (drop/clk/stuck/clip% / RMS) | Untranslated |",
        "|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|",
    ]
    for name, rc, info, _ in rows:
        ut = ", ".join(f"{a}x{c}" for a, c in info["untrans"][:5])
        if len(info["untrans"]) > 5:
            ut += f" (+{len(info['untrans']) - 5})"
        ut = ut or "none"
        au = info["audio"]
        au_s = (
            f"{au['dropouts']}/{au['clicks']}/{au['stuck_blocks']}/{au['clip_pct']:.3f}% ({au['rms_db']:.1f}dB)"
            if au["ok"]
            else "n/a"
        )
        lines.append(
            f"| `{name}` | {rc} | {info['rt']} | {info['traps']} | {info['unmapped']} | "
            f"{info['refused_ch2']}/{info['refused_g2']} | {info['tex_fail']} | "
            f"{info['vmu_size']}B (r={info['vmu_reads']},w={info['vmu_writes']}) | {info['key_ons']} | {au_s} | {ut} |"
        )
    lines += [
        "",
        "## Aggregate Untranslated Indirect Call Targets",
        "",
        f"`{dict(sorted(all_untrans.items(), key=lambda kv: (-kv[1], kv[0])))}`",
    ]
    summary_path = out_dir / "summary.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[soak] Summary written to {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
