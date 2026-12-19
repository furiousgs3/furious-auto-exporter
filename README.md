# Furious Auto Exporter

Launcher to export MW4 weapons, skins and characters to Blender: search by name, load with
Cordycep, export with Saluki and auto-merge attachments. Inspired by FortnitePorting.
Free, with optional donations.

## Status
- Stage 1 (done): name database + Cordycep control.
- Stage 2 (in progress): attachment picker + automatic .cast merge.

- `data/mw7_names.json`: 37 MW4 weapons with codename, class, attachments per slot and
  blueprints, plus 130 camos and 29 operators (codenames only for now).
  - Parts come from the UI icon names `ui_rex_icon_att_<weapon>_<part>_v0` in
    [cod-name-db](https://github.com/echo000/cod-name-db).
  - Real names come from the Call of Duty fandom wiki (31 of 37). Still missing: lm_railgun,
    pi_swhiskey, sm_mpapa7, sm_psierra41 and the melee weapons.
- `fae/cordycep.py`: starts `Cordycep.CLI.exe`, sends commands and waits for each one to finish.
- `fae/saluki.py`: opens Saluki, copies the search text and watches the export folder.
- `fae/castfile.py`: reads and writes .cast files (byte-exact round trip), written from the
  [Cast spec](https://github.com/dtzxporter/Cast).
- `fae/merge.py`: merges exported parts into one model. Each part's root bone is the tag it
  plugs into (`tag_barrel_attach`, `tag_mag_attach`...), so the part is moved to that tag on the
  receiver, its bones join one skeleton, skin weights are remapped, shared materials are
  reused and texture paths are rewritten relative to the merged file.

## Try it (Windows, Python 3.10+)
```
python -m fae search nightshade      # real name -> codename -> parts
python -m fae cordycep               # start Cordycep and load the common files
python -m fae prepare nightshade     # Cordycep + Saluki with the search copied,
                                     # waits for the 5 exported .cast files and merges them
python -m fae pick nightshade        # choose one part per slot
python -m fae merge "<export folder>\Iso Nightshade"   # merge parts already exported
```
Paths (game, Cordycep, Saluki) are stored in `%APPDATA%\FuriousAutoExporter\config.json`.

Tests: `python -m unittest discover -s tests -t .`

Rebuild the name database:
```
python tools/build_name_db.py <cod-name-db>/csv data/mw7_names.json
python tools/wiki_names.py data/mw7_names.json
```

## How it fits together
1. **Cordycep (automatic).** The launcher runs `Cordycep.CLI.exe sethandler mw7 init "<HQ>"
   setlocaleprefix "eng_" loadcommonfiles` (same as `RunMW7.bat`), sends more commands over
   stdin (`loadwc`, `dump`) and waits for the `Enter command:` prompt.
2. **Saluki (semi-automatic).** Saluki has no command line. The launcher copies the search
   (e.g. `att_rex_vm_sm_spier9_`) and opens Saluki. You export, and the launcher picks up the
   new .cast files from `exported_files\mw7\models`.
3. **Merge.** Joins the chosen parts into one .cast.
4. **Blender.** Our own add-on receives the model from the launcher and applies shader and camo.
5. **Later:** our own exporter based on Greyhound + porter-lib (GPL-3), or a command-line mode
   in Saluki if its authors add one.

## Roadmap
1. Name database + Cordycep control
2. Weapon/attachment picker, Saluki semi-automatic export, automatic .cast merge  ← now
3. Blender add-on (import, shader, camos) with a live link from the launcher
4. Skins and characters
5. Optional: own exporter

## Tech
Python 3 + PySide6 for the GUI (packaged as an .exe with PyInstaller).

## Credits
- [Cordycep](https://github.com/Scobalula/Cordycep) by Scobalula, maintained by dest1yo
- [Saluki](https://github.com/echo000/saluki-releases) by echo000 and dest1yo
- [cod-name-db](https://github.com/echo000/cod-name-db) by echo000
