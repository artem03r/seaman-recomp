#!/usr/bin/env python3
"""Save library for testing Seaman: jump straight to a situation instead of playing up to it.

Seaman has no levels: what you see depends on the habitat saved on the memory card and on the
console clock. This tool keeps a library of memory cards together with the clock value each card
expects, screenshots and the recipe that made it. A card is made in one of two ways:

  * a scripted run of the real game from a blank card or from another card (the early stages), or
  * writing one or more creature records into the habitat file of an existing card and fixing its
    checksum (the later stages, which take days of real play to reach).

    python tools/savelab.py list                     # recipes, and which cards exist
    python tools/savelab.py make tank-lit            # make the card (and its parents) and store it
    python tools/savelab.py make --all
    python tools/savelab.py play stage-gillman       # play from a copy of the card, clock set to match
    python tools/savelab.py play tank-lit --hours 24 # the same, one day later on the console clock
    python tools/savelab.py try tank-lit --press "y@2600" --frames 3000 --shots 2700,2900
                                                     # scripted experiment on a copy; nothing is stored
    python tools/savelab.py matrix stage-tadman stage-frogman
                                                     # every situation in the recipes file on each card,
                                                     # then one line per run: faults, untranslated calls

Recipes live in tools/savelab_recipes.json (button scripts, clock values, cheat addresses and
creature field values: no game data). Cards, screenshots and logs go to .dreamcomp/savelab/, which
is git-ignored. `play`, `try` and `matrix` always work on a copy, so a library card is never changed
by using it, and the player's own settings and memory card are never touched.

Button scripts are the launcher's `--press`: `button@frame`, comma separated, each held 8 frames
(a b x y start up down left right lt rt). `name@frame:len` holds for len frames and sl sr su sd push
the analog stick; `every(btn,start,end,step)` expands to a press every step frames.

Cheats (`--cheat temp=19.5,air=90`, or "cheats" in a recipe) hold a value in guest memory every
frame. They need a build with the test aids compiled in, which release builds do not have:

    cmake -S . -B build -DSEAMAN_DEV_TEST_AIDS=ON && python dreamcomp/tools/dc.py build .

Details and the save file layout: docs/testing.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / ".dreamcomp" / "savelab"
RECIPES = Path(__file__).with_name("savelab_recipes.json")
EXE = ROOT / "build" / "game" / ("seaman-recomp.exe" if os.name == "nt" else "seaman-recomp")
GUEST_HZ = 59.94


def load_recipes() -> dict:
    return json.loads(RECIPES.read_text(encoding="utf-8"))["stages"]


def cheat_env(spec: str) -> dict:
    """--cheat temp=20,air=80 -> the SEAMAN_POKE string src/test_aids.cpp applies every frame.

    Cheat names and their addresses are in the "cheats" section of the recipes file."""
    if not spec:
        return {}
    table = json.loads(RECIPES.read_text(encoding="utf-8")).get("cheats", {})
    pokes, per_creature = [], []
    for item in spec.split(","):
        name, _, value = item.partition("=")
        c = table.get(name.strip()) or sys.exit(f"unknown cheat {name!r}; known: {', '.join(table)}")
        (per_creature if c.get("per_creature") else pokes).append(
            f"{c['addr']}:{c['type']}:{value or c['default']}@{c.get('from', 600)}")
    return {k: ",".join(v) for k, v in (("SEAMAN_POKE", pokes), ("SEAMAN_CREATURE_POKE", per_creature)) if v}


def expand_press(script: str) -> str:
    def rep(m):
        btn, start, count = m.group(1), int(m.group(2)), int(m.group(3))
        return ",".join(f"{btn}@{start + i * 8}" for i in range(count))
    def every(m):
        btn, start, end, step = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        return ",".join(f"{btn}@{f}" for f in range(start, end, step))
    script = script.replace(" ", "").replace("\n", "")
    script = re.sub(r"every\((\w+),(\d+),(\d+),(\d+)\)", every, script)
    return re.sub(r"hold\((\w+),(\d+),(\d+)\)", rep, script)


def disc_path() -> str:
    local = ROOT / ".dreamcomp" / "local.json"
    if local.exists():
        d = json.loads(local.read_text(encoding="utf-8")).get("disc")
        if d:
            return d
    sys.exit("no disc remembered: run `python dreamcomp/tools/dc.py setup . --disc <image>` first")


def ppm_to_png(ppm: Path, png: Path) -> None:
    d = ppm.read_bytes()
    parts = d.split(None, 4)
    w, h = int(parts[1]), int(parts[2])
    px = parts[4][-w * h * 3:]
    raw = b"".join(b"\0" + px[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data))
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def write_png(png: Path, w: int, h: int, px: bytes) -> None:
    raw = b"".join(b"\0" + px[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data))
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def contact_sheet(ppms: list[Path], png: Path, cols: int = 3) -> None:
    """Half-size tiles, in order, so one image shows a whole run."""
    tiles = []
    for ppm in ppms:
        parts = ppm.read_bytes().split(None, 4)
        w, h = int(parts[1]), int(parts[2])
        px = parts[4][-w * h * 3:]
        tw, th = w // 2, h // 2
        tiles.append((tw, th, [b"".join(px[(y * 2 * w + x * 2) * 3:(y * 2 * w + x * 2) * 3 + 3] for x in range(tw))
                               for y in range(th)]))
    if not tiles:
        return
    tw, th = tiles[0][0], tiles[0][1]
    rows = -(-len(tiles) // cols)
    blank = b"\0" * (tw * 3)
    out = []
    for r in range(rows):
        for y in range(th):
            out.append(b"".join(tiles[r * cols + c][2][y] if r * cols + c < len(tiles) else blank for c in range(cols)))
    write_png(png, tw * cols, th * rows, b"".join(out))


def base_args(work: Path) -> list[str]:
    return [str(EXE), "--config", str(ROOT / "game" / "seaman.toml"), "--disc", disc_path(),
            "--no-launcher", "--settings", str(work / "settings.ini"), "--vmu", str(work / "card.vmu"),
            "--bindings", str(work / "bindings.ini")]


def scripted_run(work: Path, rtc_seed: int, press: str, frames: int, shots: list[int],
                 extra: list[str] | None = None, cheats: str = "") -> dict:
    """Run unthrottled with a fixed clock; returns what the log says about the card and the run."""
    args = base_args(work) + ["--window", "--no-audio", "--unthrottled", "--present-mode", "immediate",
                              "--rtc-seed", str(rtc_seed), "--max-frames", str(frames)]
    if press:
        args += ["--press", expand_press(press)]
    if shots:
        args += ["--screenshot-at", ",".join(map(str, shots))]
    args += extra or []
    t0 = time.time()
    with open(work / "run.log", "w", encoding="utf-8", errors="replace") as log:
        rc = subprocess.run(args, cwd=work, stdout=log, stderr=subprocess.STDOUT,
                            env={**os.environ, **cheat_env(cheats)}).returncode
    text = (work / "run.log").read_text(encoding="utf-8", errors="replace")
    if cheats and "seaman test aids:" not in text:
        print("  WARNING cheats were requested but this build has no test aids "
              "(configure with -DSEAMAN_DEV_TEST_AIDS=ON); they were ignored")
    pngs = []
    ppms = [work / f"screenshot-{i:03d}.ppm" for i in range(len(shots))]
    contact_sheet([q for q in ppms if q.exists()], work / "sheet.png")
    for i, f in enumerate(shots):
        ppm = work / f"screenshot-{i:03d}.ppm"
        if ppm.exists():
            png = work / f"shot_{f:06d}.png"
            ppm_to_png(ppm, png)
            ppm.unlink()
            pngs.append(png.name)

    def num(pat):
        m = re.search(pat, text)
        return int(m.group(1)) if m else None
    return {"exit": rc, "seconds": round(time.time() - t0, 1), "shots": pngs,
            "untranslated_calls": num(r"untranslated call targets: (\d+)"),
            "unmapped_accesses": num(r"unmapped memory accesses: (\d+)"),
            "textures_failed": num(r"textures \d+ decoded, (\d+) failed"),
            "trap": bool(re.search(r"\btrap(ped)?\b|\bfaulted\b|\babort", text, re.I))}


# ---- habitat file editing -------------------------------------------------------------------------
# The save is one VMU file, SM2000US.USR: a 0x280-byte header (description, icon, CRC-16 at 0x46,
# payload length at 0x48) followed by the game's user-info structure. Three creature lists live in
# it; this tool only writes the water list: count byte at payload 0x1B4, 20 records of 0xF0 bytes
# from payload 0x1EC. On the early cards this tool makes, slot 0 is the Nautilus, and it is used as
# the template for a new record so that no game data has to be stored here (later in the game the
# Nautilus is gone and slot 0 is an ordinary creature). Field offsets within a record:
#   +0x00 name[20]   +0x18 class type   +0x1C position xyz   +0x2C rotation xyz
#   +0x50 species id +0x54 creature id  +0x5C hunger (0 = full)  +0x76 maturity level within the stage
SAVE_NAME = "SM2000US.USR"
HEADER = 0x280
WATER_COUNT, WATER_RECORDS, RECORD_SIZE, WATER_SLOTS = 0x1B4, 0x1EC, 0xF0, 20
# kind: (class type, species id, creature id, default maturity level)
CREATURES = {
    "egg": (0, 10, 0, 0), "mushroomer": (1, 0, 1, 0),
    "babygill": (3, 1, 2, 2), "gillman": (3, 1, 3, 2), "podfish": (3, 1, 4, 1),
    "tadman": (5, 2, 6, 2), "frogman": (5, 2, 7, 1),
}


def vmu_file(img: bytes, name: str) -> tuple[list[int], bytearray]:
    """Block chain and contents of one file on a 128 KB VMU image."""
    root = img[255 * 512:256 * 512]
    fat_block, _, dir_block, dir_blocks = struct.unpack_from("<HHHH", root, 0x46)
    fat = struct.unpack("<256H", img[fat_block * 512:(fat_block + 1) * 512])
    for i in range(dir_blocks):
        blk = img[(dir_block - i) * 512:(dir_block - i + 1) * 512]
        for e in range(16):
            ent = blk[e * 32:(e + 1) * 32]
            if ent[0] == 0 or ent[4:16].decode("latin1").rstrip("\0 ") != name:
                continue
            chain, b = [], struct.unpack_from("<H", ent, 2)[0]
            while b != 0xFFFA and len(chain) < 256:
                chain.append(b)
                b = fat[b]
            return chain, bytearray(b"".join(img[c * 512:(c + 1) * 512] for c in chain))
    sys.exit(f"no {name} on this card: it has no habitat yet")


def crc16(data: bytes) -> int:
    c = 0
    for b in data:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def inject_creatures(src: Path, dst: Path, specs: list[str]) -> None:
    """Copy a card, adding creature records to its water list.

    A spec is kind[:key=value...] with keys x y z (position), level (maturity within the stage;
    at or above the stage's level count the creature evolves at once) and hunger (0 = full)."""
    img = bytearray(src.read_bytes())
    chain, data = vmu_file(img, SAVE_NAME)
    pay = HEADER
    count = data[pay + WATER_COUNT]
    template = bytes(data[pay + WATER_RECORDS:pay + WATER_RECORDS + RECORD_SIZE])
    for spec in specs:
        kind, *rest = spec.split(":")
        if kind not in CREATURES:
            sys.exit(f"unknown creature {kind!r}; known: {', '.join(CREATURES)}")
        if count >= WATER_SLOTS:
            sys.exit("the water list is full")
        kv = dict(item.split("=", 1) for item in rest)
        class_type, species, creature, level = CREATURES[kind]
        r = bytearray(template)
        r[0:20] = kind.encode().ljust(20, b"\0")
        struct.pack_into("<I", r, 0x18, class_type)
        struct.pack_into("<3f", r, 0x1C, float(kv.get("x", 800)), float(kv.get("y", 350)), float(kv.get("z", 500)))
        struct.pack_into("<3f", r, 0x2C, 0.0, 0.0, 0.0)
        struct.pack_into("<II", r, 0x50, species, creature)
        struct.pack_into("<H", r, 0x76, int(kv.get("level", level)))
        struct.pack_into("<I", r, 0x5C, int(kv.get("hunger", 0)))
        at = pay + WATER_RECORDS + count * RECORD_SIZE
        data[at:at + RECORD_SIZE] = r
        count += 1
    data[pay + WATER_COUNT] = count
    length = HEADER + struct.unpack_from("<I", data, 0x48)[0]
    data[0x46:0x48] = b"\0\0"
    struct.pack_into("<H", data, 0x46, crc16(bytes(data[:length])))
    for i, blk in enumerate(chain):
        img[blk * 512:(blk + 1) * 512] = data[i * 512:(i + 1) * 512]
    dst.write_bytes(img)


def host_console_now() -> int:
    """What the console clock reads with no offset: local wall-clock time, as the launcher does it.

    --rtc-seed takes the console value itself, --rtc-offset is added to this."""
    import calendar
    return calendar.timegm(time.localtime())


def tidy_card(card: Path, temp: float | None = None, air: float | None = None, fed: bool = False) -> None:
    """Edit a card in place so the next session starts from a well-kept tank.

    temp and air are the saved heater and air readings (payload 0x1A0 and 0x1A4). fed zeroes the
    hunger counter of every water creature (record +0x5C: 0 is a full stomach, and it counts up to
    the species' stomach size). The game applies the time away when it loads, so a creature that
    was saved hungry can starve "overnight" before any live cheat has a chance to run."""
    img = bytearray(card.read_bytes())
    chain, data = vmu_file(img, SAVE_NAME)
    if temp is not None:
        struct.pack_into("<f", data, HEADER + 0x1A0, temp)
    if air is not None:
        struct.pack_into("<f", data, HEADER + 0x1A4, air)
    if fed:
        for n in range(min(data[HEADER + WATER_COUNT], WATER_SLOTS)):
            struct.pack_into("<I", data, HEADER + WATER_RECORDS + n * RECORD_SIZE + 0x5C, 0)
    length = HEADER + struct.unpack_from("<I", data, 0x48)[0]
    data[0x46:0x48] = b"\0\0"
    struct.pack_into("<H", data, 0x46, crc16(bytes(data[:length])))
    for i, blk in enumerate(chain):
        img[blk * 512:(blk + 1) * 512] = data[i * 512:(i + 1) * 512]
    card.write_bytes(img)


def stage_dir(name: str) -> Path:
    return LAB / "cards" / name


def cmd_list(_a) -> int:
    for name, r in load_recipes().items():
        meta = stage_dir(name) / "meta.json"
        have = "card" if meta.exists() else "    "
        print(f"{have}  {name:<18} {r.get('desc', '')}" + (f"  (from {r['parent']})" if r.get("parent") else ""))
    return 0


def make_stage(name: str, recipes: dict, force: bool, done: set) -> None:
    if name in done:
        return
    r = recipes.get(name) or sys.exit(f"no recipe named {name!r}")
    parent = r.get("parent")
    if parent:
        make_stage(parent, recipes, False, done)
    out = stage_dir(name)
    if (out / "meta.json").exists() and not force:
        done.add(name)
        return
    if r.get("inject"):
        if not parent:
            sys.exit(f"{name}: an inject recipe needs a parent card")
        pmeta = json.loads((stage_dir(parent) / "meta.json").read_text())
        out.mkdir(parents=True, exist_ok=True)
        inject_creatures(stage_dir(parent) / "card.vmu", out / "card.vmu", r["inject"])
        meta = {"name": name, "desc": r.get("desc", ""), "parent": parent, "inject": r["inject"],
                "rtc_start": pmeta["rtc_start"], "rtc_end": pmeta["rtc_end"], "frames": 0}
        (out / "meta.json").write_text(json.dumps(meta, indent=2))
        print(f"making {name}: {parent} plus {', '.join(r['inject'])}\n  stored {out / 'card.vmu'}")
        done.add(name)
        return
    work = LAB / "work-run" / name
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    if parent:
        pmeta = json.loads((stage_dir(parent) / "meta.json").read_text())
        shutil.copyfile(stage_dir(parent) / "card.vmu", work / "card.vmu")
        rtc = pmeta["rtc_end"] + int(r.get("hours_later", 0) * 3600) + 60
    else:
        rtc = r["rtc_seed"]
    frames = r["frames"]
    shots = r.get("shots", [])
    print(f"making {name}: {frames} frames from clock {rtc}" + (f", card from {parent}" if parent else ", blank card"))
    res = scripted_run(work, rtc, r.get("press", ""), frames, shots, cheats=r.get("cheats", ""))
    card = work / "card.vmu"
    if res["exit"] != 0 or not card.exists():
        sys.exit(f"{name}: run failed (exit {res['exit']}); see {work / 'run.log'}")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(card, out / "card.vmu")
    for s in res["shots"]:
        shutil.copyfile(work / s, out / s)
    shutil.copyfile(work / "run.log", out / "run.log")
    if (work / "sheet.png").exists():
        shutil.copyfile(work / "sheet.png", out / "sheet.png")
    meta = {"name": name, "desc": r.get("desc", ""), "parent": parent, "rtc_start": rtc,
            "rtc_end": rtc + int(frames / GUEST_HZ) + 1, "frames": frames, "result": res}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"  stored {out / 'card.vmu'}  ({res['seconds']} s, shots: {', '.join(res['shots']) or 'none'})")
    for k in ("untranslated_calls", "unmapped_accesses", "textures_failed"):
        if res[k]:
            print(f"  WARNING {k} = {res[k]}")
    done.add(name)


def cmd_make(a) -> int:
    recipes = load_recipes()
    names = list(recipes) if a.all else a.stage
    if not names:
        sys.exit("name a stage or pass --all")
    done: set = set()
    for n in names:
        make_stage(n, recipes, a.force, done)
    return 0


def copy_for_use(name: str, kind: str, tag: str = "") -> tuple[Path, dict]:
    src = stage_dir(name)
    if not (src / "meta.json").exists():
        sys.exit(f"no card for {name!r}: python tools/savelab.py make {name}")
    work = LAB / kind / (name + (f"-{tag}" if tag else ""))
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    shutil.copyfile(src / "card.vmu", work / "card.vmu")
    return work, json.loads((src / "meta.json").read_text())


def cmd_play(a) -> int:
    work, meta = copy_for_use(a.stage, "play")
    want = meta["rtc_end"] + 60 + int(a.hours * 3600)
    offset = want - host_console_now()
    args = base_args(work) + ["--window", "--scale", str(a.scale), "--rtc-offset", str(offset), "--mic"]
    args += shlex.split(a.extra)
    print(f"playing {a.stage} from a copy in {work}; console clock {a.hours:g} h after the card was saved")
    return subprocess.run(args, cwd=work, env={**os.environ, **cheat_env(a.cheat)}).returncode


def cmd_try(a) -> int:
    work, meta = copy_for_use(a.stage, "try", a.tag)
    rtc = meta["rtc_end"] + 60 + int(a.hours * 3600)
    shots = [int(s) for s in a.shots.split(",")] if a.shots else []
    res = scripted_run(work, rtc, a.press or "", a.frames, shots, shlex.split(a.extra), a.cheat)
    print(json.dumps(res, indent=2))
    print(f"output in {work}")
    return 0 if res["exit"] == 0 else 1


def cmd_matrix(a) -> int:
    """Every situation on every named card, a few at a time, then one summary line per run."""
    from concurrent.futures import ThreadPoolExecutor
    doc = json.loads(RECIPES.read_text(encoding="utf-8"))
    sits = doc.get("situations", {})
    only = set(a.only.split(",")) if a.only else None
    jobs = [(st, name, s) for st in a.stage for name, s in sits.items() if not only or name in only]

    def one(job):
        st, name, s = job
        work, meta = copy_for_use(st, "try", f"m-{name}")
        rtc = meta["rtc_end"] + 60 + int(s.get("hours", 0) * 3600)
        press = doc.get("situation_prefix", "") + ("," + s["press"] if s.get("press") else "")
        return st, name, scripted_run(work, rtc, press, s.get("frames", 9000), s.get("shots", doc.get("situation_shots", [])),
                                      shlex.split(s.get("extra", "")), s.get("cheats", ""))
    bad = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for st, name, res in pool.map(one, jobs):
            clean = res["exit"] == 0 and not (res["untranslated_calls"] or res["unmapped_accesses"]
                                              or res["textures_failed"] or res["trap"])
            bad += not clean
            print(f"{'ok  ' if clean else 'FAIL'} {st + ' / ' + name:<34} exit {res['exit']}  untranslated "
                  f"{res['untranslated_calls']}  unmapped {res['unmapped_accesses']}  textures failed "
                  f"{res['textures_failed']}  trap {res['trap']}")
    print(f"{len(jobs) - bad} of {len(jobs)} runs clean; logs and contact sheets in {LAB / 'try'}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    s = sub.add_parser("make"); s.add_argument("stage", nargs="*"); s.add_argument("--all", action="store_true")
    s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_make)
    s = sub.add_parser("play"); s.add_argument("stage"); s.add_argument("--hours", type=float, default=0)
    s.add_argument("--scale", type=int, default=2); s.add_argument("--extra", default="", help="more launcher options, one string")
    s.add_argument("--cheat", default="", help="e.g. temp=20,air=80"); s.set_defaults(fn=cmd_play)
    s = sub.add_parser("try"); s.add_argument("stage"); s.add_argument("--press"); s.add_argument("--frames", type=int, default=2400)
    s.add_argument("--shots"); s.add_argument("--hours", type=float, default=0); s.add_argument("--tag", default="")
    s.add_argument("--extra", default="", help="more launcher options, one string")
    s.add_argument("--cheat", default="", help="e.g. temp=20,air=80"); s.set_defaults(fn=cmd_try)
    s = sub.add_parser("matrix"); s.add_argument("stage", nargs="+"); s.add_argument("--only", help="situation names, comma separated")
    s.add_argument("--jobs", type=int, default=6); s.set_defaults(fn=cmd_matrix)
    a = ap.parse_args()
    if not EXE.exists():
        sys.exit(f"{EXE} not built: python dreamcomp/tools/dc.py build .")
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
