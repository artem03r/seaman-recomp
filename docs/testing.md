# Testing Seaman without playing for a week

Seaman has no levels. What is on screen depends on the habitat saved on the memory card and on the
console clock, and the later creatures take days of real play to reach. `tools/savelab.py` keeps a
library of memory cards so a test can start from any stage in a few seconds.

Everything it produces (cards, screenshots, logs) goes to `.dreamcomp/savelab/`, which is
git-ignored. The repository holds only the tool and its recipes: button scripts, clock values and
field values. No card, no screenshot and no game data is ever committed.

## Quick start

```
python tools/savelab.py list                  # recipes, and which cards you have made
python tools/savelab.py make --all            # about ten minutes the first time
python tools/savelab.py play stage-gillman    # play from a copy, console clock set to match the card
python tools/savelab.py try stage-tadman --frames 6000 --shots 3000,5900
python tools/savelab.py matrix stage-tadman stage-frogman
```

`play`, `try` and `matrix` work on a copy of the card with their own settings file, so the library
and your own save are never changed.

## How cards are made

**Scripted runs** (`new-habitat`, `tank-lit`, `mushroomers`): the game runs unthrottled with a fixed
clock (`--rtc-seed`) and a `--press` script, and the card it writes is stored together with the
clock value at the end of the run. A recipe can name a `parent` card to start from.

**Record injection** (`stage-*`): a creature record is written into the habitat file of the parent
card and the file checksum is fixed. This is what makes the later stages reachable in seconds.

The save is one VMU file, `SM2000US.USR`:

| Where | What |
|---|---|
| file `0x000`..`0x27F` | VMU header: description, icon, CRC-16 (poly `0x1021`, start 0) at `0x46`, payload length at `0x48` |
| file `0x280`.. | payload: the game's user-info structure |
| payload `0x1A0`, `0x1A4` | saved water temperature and air level (f32) |
| payload `0x1B4` | number of creatures in the water list (one byte) |
| payload `0x1EC + n * 0xF0` | water list record `n` (20 slots); slot 0 is the Nautilus on an early card, an ordinary creature later |

Fields of a creature record that the tool writes:

| Offset | Field | Values seen |
|---|---|---|
| `+0x00` | name, 20 bytes | free text |
| `+0x18` | class type | 0 egg, 1 Mushroomer, 2 Nautilus, 3 Gillman line, 5 Frogman line |
| `+0x1C` | position x, y, z (f32) | |
| `+0x50` | species id | 10 egg, 0 Mushroomer, 1 Gillman line, 2 Frogman line |
| `+0x54` | creature id | 2 baby Gillman, 3 Gillman, 4 Podfish, 6 Tadman, 7 Frogman |
| `+0x5C` | hunger counter | 0 is a full stomach; counts up to the species' stomach size, where the creature starves |
| `+0x76` | maturity level within the stage | at or past the stage's level count the creature evolves on load |

The rest of a new record is copied from the Nautilus record already on the card.

Limits worth knowing, and they are real ones: an injected creature is loaded, drawn and kept alive,
but it does **not behave** like one the game made. The injected Gillman sinks to the floor within a
minute and a half and never moves again, at any time of day. So the `stage-*` cards are good for
finding crashes and untranslated code, not for judging behaviour or speech. Compared with a record
from a real player's save (four baby Gillmen), the injected record differs in about a dozen fields:
the real name is `HigyoLine` (Mushroomers are `MushroomerLine`), scale is 0.85, and `+0x44`, `+0x48`,
`+0x4C`, `+0x68`, `+0x70`, `+0x74`, `+0xC8`..`+0xD8` and `+0xEC` all hold other values; the real save
also has story counters at payload `0x28`..`0x74` that an injected card leaves at zero. Which of
these matter is not worked out yet. A card with eight mixed creatures did not finish loading; one
creature per card is what the recipes use.

A real save can be used as a library card too: put its `card.vmu` and a `meta.json` (with `rtc_end`,
the console time it was saved) in `.dreamcomp/savelab/cards/real-<name>/` and the panel lists it.

## Situations and the matrix

The `situations` section of `tools/savelab_recipes.json` lists short scripted sessions (idle with
good care, next day, three days of neglect, tapping the glass, every view, grabbing, feeding, cold
water, each aspect ratio, ending the session and saving). `matrix` runs each of them on each card
you name and prints one line per run with the launcher's own end-of-run numbers: exit code,
untranslated call targets, unmapped memory accesses, failed textures. Contact sheets and logs for
every run are left in `.dreamcomp/savelab/try/`.

A non-zero "untranslated call targets" count is the usual find: the address in the log belongs in
`[functions] extra` in `game/seaman.toml`.

## Cheats, and why they are not in release builds

Some situations need the water kept warm and aerated for minutes without anyone holding a button.
For that the port has developer test aids, driven by environment variables:

- `SEAMAN_POKE=ADDR:TYPE:VALUE[@FROM],...` writes a value to guest memory every frame.
- `SEAMAN_CREATURE_POKE=OFF:TYPE:VALUE[@FROM],...` does the same at an offset into every live
  creature object (they are found by a scan once a second).
- `SEAMAN_RAMDUMP=FRAME,...` writes main RAM to `ramdump-<frame>.bin` at those guest frames.
- `SEAMAN_CHEAT_FILE=PATH` names a text file that is re-read twice a second, so cheats can be
  switched while the game runs; watched values and the creature list are written to `PATH.status`.
  The line format is at the top of `src/test_aids.cpp`.

They live in `src/test_aids.cpp`, which is compiled only when the build is configured with
`-DSEAMAN_DEV_TEST_AIDS=ON`. The option is OFF by default, so a release build has no memory-poke
code in it at all and ignores both variables. To get a test build:

```
cmake -S . -B build -DSEAMAN_DEV_TEST_AIDS=ON
python dreamcomp/tools/dc.py build .
```

Do not ship or use a build made this way for RetroAchievements. `savelab.py` warns when a recipe or
`--cheat` asks for a cheat and the build does not have the test aids.

Named cheats are in the `cheats` section of the recipes file: `temp` (water temperature, f32 at
`0x8C29AB80`), `air` (oxygen level, f32 at `0x8C29ABCC`) and `fed` (the hunger counter of every live
creature, u32 at object `+0x208`, held at 0).

The game applies the time away when it loads a card: a creature's fullness is halved after one day,
cut to a sixteenth after two or three, and gone after four, and a creature that reaches empty is
marked starved before any live cheat runs. `savelab.tidy_card()` writes a full stomach and the
wanted temperature and air into a card for that reason. The `mushroomers` recipe and most
situations use them; `new-habitat`, `tank-lit` and all `stage-*` cards do not need a test build.

## Playing by hand: the playtest panel

`python tools/seaman_panel.py` opens a small always-on-top window for manual sessions. It keeps one
playtest card and its own console clock (which only moves while the game runs), and has:

- **Play** and **Next day**: start the game one minute after the last session ended, or at 10:00
  the next day on the tank's clock. A freshly loaded card also starts at 10:00.
  End the session in the game first; the panel shows when the card was last written.
- **Tank cheats**: the named cheats as live switches with a readout, through `SEAMAN_CHEAT_FILE`.
  Before each start the card is tidied to match the switches that are on.
- **Start over from**: replace the playtest card with a library card or a blank one (the old card
  is kept in `backups/`).

## Button scripts

Scripts use the launcher's `--press`: `name@frame`, comma separated, held 8 frames by default.
`name@frame:len` holds for `len` frames, and `sl sr su sd` push the analog stick. In recipes,
`every(btn,start,end,step)` expands to one press every `step` frames.

Picking the egg out of the Storage Matrix needs X pressed before R (about 30 frames apart) with both
then held while the hand moves; pressing them on the same frame does nothing.
