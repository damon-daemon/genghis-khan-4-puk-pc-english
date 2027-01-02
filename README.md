# Genghis Khan IV: Aoki Ookami to Shiroki Mejika with Power-Up Kit (PC, Windows 95) — English Translation

A fan translation of **Genghis Khan: Aoki Ookami to Shiroki Mejika IV with Power-Up Kit**
(チンギスハーン・蒼き狼と白き牝鹿IV パワーアップキット, Koei 1998, for Windows 95) into English. It is the
fourth game in Koei's *Genghis Khan* series of historical strategy games: you lead one of the
nations of the 12th to 14th century world, govern cities, trade along the roads and seas, recruit
generals, hold feasts, raise heirs and fight battles, aiming to unify the world. The Power-Up Kit
adds two scenarios, new events and more. The game was only released in Japan.

> **This is a full machine translation.** The game's text was translated from Japanese by an AI
> model, not by a human translator, and it has not been proofread by a fluent Japanese speaker.
> About half of it is shared with our translation of the PlayStation version
> ([genghis-khan-4-english](https://github.com/damon-daemon/genghis-khan-4-english)).
> Expect occasional mistranslations, awkward phrasing and inconsistent terms. Corrections are
> welcome.

> **This is a beta.** All of the game's text is in English, and the main windows, commands, a
> battle, all four scenario openings and the endings have been seen in the game. Births, revolts,
> duels, most history events and other rarer scenes have not. Expect some text that is squeezed,
> cut short or wrapped oddly there.

> **Start a new game.** Names are stored in the saved game, so a game saved with the Japanese
> version keeps Japanese names.

This repository contains the English text and the tools that build the patch. It does **not**
contain the game or any of its data — you need your own copy of the game and the Power-Up Kit.

## Screenshots

| | | |
|:-:|:-:|:-:|
| ![Choose Players](docs/screenshots/01_players.png) | ![Historical event](docs/screenshots/02_event.png) | ![City](docs/screenshots/03_city.png) |
| Scenario and rulers | Historical event | Map and city |
| ![Biography](docs/screenshots/04_general.png) | ![Battle](docs/screenshots/05_battle.png) | ![Help](docs/screenshots/06_help.png) |
| General and biography | Battle | Help |

## What's translated

- All message text: events, talk, reports, diplomacy, war, feasts, endings, the chronicle, item
  descriptions and the biographies of generals and rulers
- The program's own text: menus, windows, lists, labels and messages
- Names of generals, consorts, nations, regions, cities, goods, items and unit types in all four
  scenarios, and the names the game makes up during play
- Text drawn into pictures: city buttons, signs, the feast screen
- The help and the tutorial, with their pictures
- A proportional English font with word wrap for talk and messages

Not translated: the title logo, and the text inside the opening and ending movies.

## Known issues

- **Not tested on a real Windows system**, only under Wine on Linux.
- The help and the tutorial are in the old WinHelp format. Windows Vista and later come without a
  viewer for it, so they may not open there. The Japanese help has the same problem.
- Some labels are shortened to fit narrow boxes.
- Buttons and dialogs that Windows itself draws are in the language of your Windows.

Bug reports with a screenshot and where it happened are welcome.

## Installing (players)

The patch is made for the game **with the Power-Up Kit installed** (`CKW95.EXE`, 2,262,528 bytes).
The base game alone has another program file and is not supported: it stays in Japanese.

1. Install the game and the Power-Up Kit from your discs.
2. Open the game folder (the one with `CKW95.EXE`) and **rename `KOEIDSND.DLL` to
   `KOEIDSNJ.DLL`**. Don't skip this: it holds the game's sound effects, and the game does not
   start without it. When updating from an older version of this patch, `KOEIDSNJ.DLL` is already
   there: skip this step.
3. Copy `KOEIDSND.DLL` and `CK4EN.PAK` from the zip into the game folder.
4. Start the game as usual, with the Power-Up Kit disc in the drive, and begin a new game. On the
   first start the patch writes the English data files into a new folder `english` in the game
   folder (about 15 MB), so the game folder must be writable.

Apart from the renamed `KOEIDSND.DLL`, the game's own files stay as they are.

Changed scenario files (`SCEDAT1.CK` to `SCEDAT4.CK`, for example a fix for the units of scenario 2)
work with the patch. Put them into the game folder, before or after the patch: the English names are
added to them at every start. The changed file must have the same size as the original.

If all of the game is still in Japanese, the Power-Up Kit is not installed or it is another
release. If only the talk, names and help are in Japanese, `CK4EN.PAK` is missing or the game
folder is not writable (folders under `Program Files` often are not: install the game somewhere
else). If Windows reports that `KOEIDSNJ.DLL` is missing, step 2 was skipped: delete
`KOEIDSND.DLL`, install the game again and start over at step 2.

To uninstall: delete `KOEIDSND.DLL`, `CK4EN.PAK` and the `english` folder, then rename
`KOEIDSNJ.DLL` back to `KOEIDSND.DLL`.

**Linux (Wine):** the patch needs no DLL override. The game itself wants its disc, with the CD
music, in a CD drive. Get the Japanese game running first, then add the patch.

## How it works

The patch is two files:

- `KOEIDSND.DLL` takes the place of the game's sound-effect library and passes the sound calls on
  to the original (`KOEIDSNJ.DLL`). When the game starts, it applies the translation in memory:
  English text, font, word wrap, menus, windows and the name generator. `CKW95.EXE` is not changed
  on disk.
- `CK4EN.PAK` holds the changes to the data files as differences against the originals. On the
  first start the DLL checks the originals and writes the English copies to `english\`. The names in
  the scenario files are put in field by field at every start, so changed scenario files keep their changes.

## Building from source

Requirements: Linux, Python 3.10+, clang and lld (LLVM), and the discs of the game and the Power-Up
Kit.

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/setup.py PUK_DISC BASE_DISC   # unpacks the game files to orig/ and base/, checks them
.venv/bin/python tools/build.py --fresh              # build/KOEIDSND.DLL + build/CK4EN.PAK
.venv/bin/python tools/install.py GAME_FOLDER        # optional: install for testing (--restore undoes it)
.venv/bin/python tools/package.py 0.9.1              # release/Genghis_Khan_IV_PUK_PC_English_v0.9.1.zip
```

`PUK_DISC` and `BASE_DISC` are the root folders of the two discs. `tools/setup.py` checks every
game file against `tools/files.tsv` (size and SHA-1). `orig/`, `base/`, `script/`, `build/` and
`release/` are never committed.

## Repository layout

| Path | Contents |
|---|---|
| `tl/msg/` | English for the message file `MESSAGE.CK`, one file per block |
| `tl/exestr.txt`, `exestr_refs.tsv` | English for the program's own strings, by address |
| `tl/rsrc.txt` | Menus and dialogs |
| `tl/scedat.txt`, `newname.txt` | Names in the scenarios; names for the name generator |
| `tl/gfx.txt`, `hlp.txt`, `hlpt.txt`, `hlp_gfx.txt` | Labels in pictures; help, tutorial and their pictures |
| `tools/setup.py`, `build.py`, `install.py`, `package.py` | Set up from the discs, build, test-install, package a release |
| `tools/tl.py`, `msgfile.py`, `text.py`, `ps1tm.py` | Message text: show, check, build; import from our PS1 translation |
| `tools/exestr.py`, `rsrc.py`, `patchgen.py`, `scedat.py` | Program strings, menus and dialogs, names |
| `tools/pixfont.py`, `pixtiny.py`, `tinyfont.py`, `fontgen.py` | The English pixel fonts |
| `tools/gfx.py`, `hlp.py`, `hlpgfx.py`, `ck4pak.py` | Pictures; help files; differences for the release |
| `tools/iso.py`, `isox.py`, `ls11.py` | Disc image and Koei's LS11 archives |
| `hook/` | The DLL: start-up (`main.c`), text and font (`text.c`), names (`names.c`), lists (`layout.c`), data files (`datafiles.c`), program strings (`exepatch.c`), menus and dialogs (`rsrc.c`) |
| `wine/` | Test setup for Wine |

## Credits

- Translation and hacking: [damon-daemon](https://github.com/damon-daemon)
- Genghis Khan: Aoki Ookami to Shiroki Mejika IV with Power-Up Kit © Koei Tecmo. This is an
  unofficial fan project, not affiliated with or endorsed by Koei Tecmo. Please support the
  official releases.

## License

The tools, fonts, documentation and English translation text in this repository are released under
the [MIT License](LICENSE). This covers only original work in this repository: the game itself and
all of its content (code, Japanese text, graphics, audio) are copyright Koei Tecmo and are not
included or licensed here.
