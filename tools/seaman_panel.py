#!/usr/bin/env python3
"""Playtest panel for Seaman: a small window beside the game.

    python tools/seaman_panel.py

It keeps one playtest memory card and its own console clock, starts the game on them, and lets you
switch tank cheats on and off while the game runs, so a play session can be spent talking to the
Seaman instead of minding the heater.

  Play            start (or restart) the game one minute after the last session ended
  Next day        close the game and open it again at 10:00 the next day on the tank's clock
  Start over from replace the playtest card with a card from the save library (tools/savelab.py)
                  or a blank one; the card it replaces is kept in backups/

The console clock only moves while the game is running and when you press Next day, so leaving the
panel closed for a week does not starve anything.

Cheats need a build with the test aids compiled in (cmake -DSEAMAN_DEV_TEST_AIDS=ON); see
docs/testing.md. Everything the panel writes lives in .dreamcomp/savelab/playtest/ (git-ignored).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import savelab  # noqa: E402

HOME = savelab.LAB / "playtest"
CARD = HOME / "card.vmu"
STATE = HOME / "state.json"
CHEATS = HOME / "cheats.txt"
STATUS = HOME / "cheats.txt.status"
LOG = HOME / "run.log"
DAY = 86400
WAKE_HOUR = 10  # console time of day that Next day and a freshly loaded card start at


def next_morning(clock: int, same_day_ok: bool) -> int:
    """The next WAKE_HOUR o'clock on the console clock: today's if allowed and still ahead."""
    today = clock // DAY * DAY + WAKE_HOUR * 3600
    return today if same_day_ok and today > clock else today + DAY
SKIP_TITLE = "start@1300,start@1500"
BLANK = "(blank card: new game)"


def load_table() -> dict:
    return json.loads(savelab.RECIPES.read_text(encoding="utf-8")).get("cheats", {})


class Panel:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.table = load_table()
        self.proc: subprocess.Popen | None = None
        self.log = None
        HOME.mkdir(parents=True, exist_ok=True)
        self.state = {"clock": None, "day": 1, "cheats": {}, "auto_next": False, "skip_title": True,
                      "mic": True, "scale": 2, "fullscreen": False, "session": None}
        if STATE.exists():
            self.state.update(json.loads(STATE.read_text(encoding="utf-8")))
        self.recover_session()
        self.build()
        self.write_cheats()
        self.tick()

    # ---- clock ------------------------------------------------------------------------------------
    def recover_session(self) -> None:
        """A session the panel did not see end: take the card's last write as its end."""
        s = self.state.get("session")
        if s:
            seen = CARD.stat().st_mtime if CARD.exists() else s["wall"]
            self.state["clock"] = int(s["console"] + max(0.0, seen - s["wall"]))
            self.state["session"] = None
            self.save()

    def console_now(self) -> int | None:
        s = self.state.get("session")
        if s:
            return int(s["console"] + time.time() - s["wall"])
        return self.state["clock"]

    def save(self) -> None:
        STATE.write_text(json.dumps(self.state, indent=2), encoding="utf-8")

    # ---- window -----------------------------------------------------------------------------------
    def build(self) -> None:
        r = self.root
        r.title("Seaman playtest")
        r.attributes("-topmost", True)
        r.resizable(False, False)
        pad = {"padx": 8, "pady": 3}
        self.head = ttk.Label(r, font=("Segoe UI", 11, "bold"))
        self.head.grid(row=0, column=0, columnspan=3, sticky="w", **pad)
        self.sub = ttk.Label(r, foreground="#555")
        self.sub.grid(row=1, column=0, columnspan=3, sticky="w", **pad)

        bar = ttk.Frame(r)
        bar.grid(row=2, column=0, columnspan=3, sticky="we", **pad)
        ttk.Button(bar, text="Play", command=lambda: self.start(0)).pack(side="left")
        ttk.Button(bar, text="Next day  \u25b6", command=lambda: self.start(DAY)).pack(side="left", padx=6)
        ttk.Button(bar, text="Stop game", command=self.stop).pack(side="left")

        box = ttk.LabelFrame(r, text="Tank cheats (live)")
        box.grid(row=3, column=0, columnspan=3, sticky="we", **pad)
        self.cheat_on: dict[str, tk.BooleanVar] = {}
        self.cheat_val: dict[str, tk.StringVar] = {}
        self.cheat_now: dict[str, ttk.Label] = {}
        saved = self.state["cheats"]
        for i, (name, c) in enumerate(self.table.items()):
            got = saved.get(name, {})
            on = tk.BooleanVar(value=got.get("on", True))
            val = tk.StringVar(value=str(got.get("value", c["default"])))
            self.cheat_on[name], self.cheat_val[name] = on, val
            ttk.Checkbutton(box, text=c.get("label", name), variable=on, command=self.write_cheats
                            ).grid(row=i, column=0, sticky="w", padx=6, pady=2)
            if c.get("editable", True):
                e = ttk.Entry(box, textvariable=val, width=7)
                e.grid(row=i, column=1, padx=4)
                e.bind("<Return>", lambda _e: self.write_cheats())
                e.bind("<FocusOut>", lambda _e: self.write_cheats())
            now = ttk.Label(box, foreground="#555", width=16)
            now.grid(row=i, column=2, sticky="w", padx=4)
            self.cheat_now[name] = now
        self.creatures = ttk.Label(box, foreground="#555", wraplength=330, justify="left")
        self.creatures.grid(row=len(self.table), column=0, columnspan=3, sticky="w", padx=6, pady=(2, 5))

        opt = ttk.LabelFrame(r, text="Session")
        opt.grid(row=4, column=0, columnspan=3, sticky="we", **pad)
        self.auto_next = tk.BooleanVar(value=self.state["auto_next"])
        self.skip_title = tk.BooleanVar(value=self.state["skip_title"])
        self.mic = tk.BooleanVar(value=self.state["mic"])
        self.fullscreen = tk.BooleanVar(value=self.state["fullscreen"])
        self.scale = tk.StringVar(value=str(self.state["scale"]))
        ttk.Checkbutton(opt, text="When the game closes, open the next day by itself", variable=self.auto_next,
                        command=self.options).grid(row=0, column=0, columnspan=4, sticky="w", padx=6)
        ttk.Checkbutton(opt, text="Skip the title screens", variable=self.skip_title, command=self.options
                        ).grid(row=1, column=0, sticky="w", padx=6)
        ttk.Checkbutton(opt, text="Microphone", variable=self.mic, command=self.options
                        ).grid(row=1, column=1, sticky="w")
        ttk.Checkbutton(opt, text="Fullscreen", variable=self.fullscreen, command=self.options
                        ).grid(row=1, column=2, sticky="w")
        ttk.Label(opt, text="Size").grid(row=1, column=3, sticky="e", padx=(8, 2))
        ttk.Combobox(opt, textvariable=self.scale, values=["1", "2", "3", "4"], width=2, state="readonly"
                     ).grid(row=1, column=4, padx=(0, 6), pady=3)

        over = ttk.LabelFrame(r, text="Start over from")
        over.grid(row=5, column=0, columnspan=3, sticky="we", **pad)
        made = [n for n in savelab.load_recipes() if (savelab.stage_dir(n) / "card.vmu").exists()]
        # cards that did not come from a recipe (for example a real player's save put in cards/real-*)
        extra = sorted(d.name for d in (savelab.LAB / "cards").glob("real-*") if (d / "meta.json").exists())
        names = [BLANK] + extra + made
        first = extra[0] if extra else "mushroomers" if "mushroomers" in names else names[-1]
        self.stage = tk.StringVar(value=self.state.get("card") or first)
        ttk.Combobox(over, textvariable=self.stage, values=names, width=30, state="readonly"
                     ).grid(row=0, column=0, padx=6, pady=4)
        ttk.Button(over, text="Load this card", command=self.load_stage).grid(row=0, column=1, padx=4)

        self.foot = ttk.Label(r, foreground="#555", wraplength=350, justify="left")
        self.foot.grid(row=6, column=0, columnspan=3, sticky="w", **pad)
        r.protocol("WM_DELETE_WINDOW", self.close)

    def options(self) -> None:
        self.state.update(auto_next=self.auto_next.get(), skip_title=self.skip_title.get(), mic=self.mic.get(),
                          fullscreen=self.fullscreen.get(), scale=int(self.scale.get()))
        self.save()

    # ---- cheats -----------------------------------------------------------------------------------
    def write_cheats(self) -> None:
        lines, saved = [], {}
        for name, c in self.table.items():
            on, val = self.cheat_on[name].get(), self.cheat_val[name].get().strip() or str(c["default"])
            saved[name] = {"on": on, "value": val}
            try:
                float(val)
            except ValueError:
                continue
            word, watch = ("creature", "cwatch") if c.get("per_creature") else ("poke", "watch")
            lines.append(f"{watch} {c['addr']}:{c['type']}")
            if on:
                lines.append(f"{word} {c['addr']}:{c['type']}:{val}@{c.get('from', 600)}")
        self.state["cheats"] = saved
        self.save()
        CHEATS.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def read_status(self) -> None:
        try:
            text = STATUS.read_text(encoding="utf-8", errors="replace") if self.proc else ""
        except OSError:
            return
        watch = {n: c for n, c in self.table.items() if not c.get("per_creature")}
        per = [n for n, c in self.table.items() if c.get("per_creature")]
        by_addr = {int(c["addr"], 16): n for n, c in watch.items()}
        seen, beasts = {}, []
        for line in text.splitlines():
            p = line.split()
            if p[:1] == ["watch"] and len(p) == 3:
                seen[by_addr.get(int(p[1], 16))] = p[2]
            elif p[:1] == ["creature"] and len(p) >= 3:
                vals = ", ".join(f"{self.table[n].get('show', n)} {v}" for n, v in zip(per, p[3:]))
                beasts.append(p[2] + (f" ({vals})" if vals else ""))
        for name, label in self.cheat_now.items():
            v = seen.get(name)
            label.config(text=f"now {float(v):.1f}" if v is not None else "")
        if self.proc and per:
            counts: dict[str, int] = {}
            for b in beasts:
                counts[b] = counts.get(b, 0) + 1
            shown = ", ".join(f"{n}\u00d7 {b}" if n > 1 else b for b, n in counts.items())
            self.creatures.config(text="In the tank: " + (shown or "nothing found yet"))
        else:
            self.creatures.config(text="")

    # ---- the game ---------------------------------------------------------------------------------
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self, ahead: int) -> None:
        if not savelab.EXE.exists():
            messagebox.showerror("Seaman playtest", f"{savelab.EXE} is not built yet.")
            return
        if self.running():
            self.stop()
        if not CARD.exists() and self.stage.get() != BLANK:
            self.load_stage(ask=False)
        base = self.state["clock"]
        if base is None:
            target = savelab.host_console_now()
        elif ahead:
            target = next_morning(base, same_day_ok=False)
        else:
            target = base + 60
        if ahead and base is not None:
            self.state["day"] += 1
        args = savelab.base_args(HOME) + ["--window", "--rtc-offset", str(target - savelab.host_console_now()),
                                          "--scale", str(self.state["scale"])]
        if self.state["mic"]:
            args.append("--mic")
        if self.state["fullscreen"]:
            args.append("--fullscreen")
        if self.state["skip_title"]:
            args += ["--press", SKIP_TITLE]
        try:
            STATUS.unlink()
        except OSError:
            pass
        self.write_cheats()
        if CARD.exists():
            want = {n: float(v["value"]) for n, v in self.state["cheats"].items() if v["on"]}
            try:
                savelab.tidy_card(CARD, want.get("temp"), want.get("air"), "fed" in want)
            except SystemExit:
                pass  # a card with no habitat on it yet
        self.log = open(LOG, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(args, cwd=HOME, stdout=self.log, stderr=subprocess.STDOUT,
                                     env={**os.environ, "SEAMAN_CHEAT_FILE": str(CHEATS)})
        self.state["session"] = {"console": target, "wall": time.time()}
        self.save()

    def finish(self) -> None:
        """The game is gone: bank the clock."""
        s = self.state.get("session")
        if s:
            self.state["clock"] = int(s["console"] + time.time() - s["wall"])
            self.state["session"] = None
            self.save()
        if self.log:
            self.log.close()
            self.log = None
        self.proc = None

    def stop(self) -> None:
        if self.running():
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.proc is not None:
            self.finish()

    def load_stage(self, ask: bool = True) -> None:
        name = self.stage.get()
        if ask and CARD.exists() and not messagebox.askyesno(
                "Seaman playtest", f"Replace the playtest card with {name}?\nThe current card is kept in backups."):
            return
        self.stop()
        if CARD.exists():
            (HOME / "backups").mkdir(exist_ok=True)
            shutil.copyfile(CARD, HOME / "backups" / time.strftime("card-%Y%m%d-%H%M%S.vmu"))
        if name == BLANK:
            if CARD.exists():
                CARD.unlink()
            self.state["clock"] = None
        else:
            meta = json.loads((savelab.stage_dir(name) / "meta.json").read_text(encoding="utf-8"))
            shutil.copyfile(savelab.stage_dir(name) / "card.vmu", CARD)
            # the library cards were saved around midnight: start the first session in the morning
            self.state["clock"] = next_morning(meta["rtc_end"], same_day_ok=True) - 60
        self.state["day"] = 1
        self.state["card"] = name
        self.save()

    # ---- refresh ----------------------------------------------------------------------------------
    def tick(self) -> None:
        if self.proc is not None and self.proc.poll() is not None:
            code = self.proc.returncode
            self.finish()
            if self.auto_next.get() and code == 0:
                self.start(DAY)
        now = self.console_now()
        when = time.strftime("%a %d %b %Y, %H:%M", time.gmtime(now)) if now else "not started"
        self.head.config(text=f"Day {self.state['day']}   \u2022   {'playing' if self.running() else 'stopped'}")
        self.sub.config(text=f"Tank clock: {when}      card: {self.state.get('card', 'none')}")
        foot = []
        if CARD.exists():
            ago = int(time.time() - CARD.stat().st_mtime)
            foot.append("Card last written " + (f"{ago} s ago" if ago < 120 else f"{ago // 60} min ago")
                        + ". End the session in the game (Start) before Next day, or what happened since is lost.")
        if self.running() and LOG.exists():
            text = LOG.read_text(encoding="utf-8", errors="replace")
            if "seaman test aids:" not in text and time.time() - self.state["session"]["wall"] > 5:
                foot.append("This build has no test aids: cheats are off.")
        self.foot.config(text="\n".join(foot))
        self.read_status()
        self.timer = self.root.after(1000, self.tick)

    def close(self) -> None:
        if self.running() and not messagebox.askyesno("Seaman playtest", "Close the game as well?"):
            return
        self.stop()
        self.root.after_cancel(self.timer)
        self.root.destroy()


def main() -> int:
    root = tk.Tk()
    Panel(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
