# Furious Auto Exporter

Launcher to export MW4 weapons, skins and characters to Blender: search by name, load with
Cordycep, export with Saluki and auto-merge attachments. Inspired by FortnitePorting.
Free, with optional donations ([PayPal](https://paypal.me/FuriousGS)). New here? Read the [quick guide](GUIDE.md).

## Status
- Stage 1 (done): name database + Cordycep control.
- Stage 2 (done): attachment picker + automatic .cast merge.
- Stage 3 (in progress): Blender add-on. Own .cast importer + PBR shader work, and the
  launcher installs the add-on by itself. Camos work. The live link is next.
- Launcher window (PySide6): Weapons, Camos, Characters, Exports, Maps and Studio screens.
  - Maps: whole multiplayer maps (Shipment, Transit...) exported with
    [GrayWolf](https://github.com/Kenshin9977/GrayWolf) (downloaded on first use, sha256 checked)
    into a render-ready `.blend`: the map's sky and sun as Blender light, a camera at eye height,
    in metres so weapons and characters sent at 0.011 fit. Needs Blender 5.
  - Weapons and characters sent to Blender arrive at scale 0.011 in a clean scene.
  - Ctrl+K searches everything (weapons, operators, skins, camos) and shows your recent picks and
    favorites. Star weapons and operators (or Ctrl+D in the search); weapons have a Favorites filter.
  - Exports: a library of everything exported through the launcher (`exports.json` next to
    `config.json`) with its picture, camo and time; open it in Blender again, show it in its
    folder or take it off the list (the files stay).
  - Export queue: "Add to queue" on weapons and skins, then start the queue from the header pill;
    they run one after another (Saluki still needs you for each export).
  - Updates: the name list (`data/mw7_names.json`, `schema` + `updated` stamps) is refreshed from the
    main branch at start (used next time), and a newer GitHub release (tag `vX.Y.Z`, made by CI on
    main) shows an "Update" button that downloads it and restarts the launcher. Both need the
    repository to be public.
  - Weapon cards show a picture: after each export, Blender renders a side view in the
    background (`thumbnail.py` in the add-on, saved to `%APPDATA%\FuriousAutoExporter\thumbs`).
    If you export the game's own weapon icons (`ui_rex_icon_wpn_` in Saluki), those are used too.
  - Attachment names are readable (`fae/partnames.py`: barhvy -> Heavy Barrel). Conversion-kit
    parts (`*_5x28`...) are only offered with their receiver.
  - Camos: real in-game names for 113 base camos (and the weapon that unlocks each one, from the
    wiki; `tools/wiki_camos.py` links them by the game's camo icons), previews from the game's
    icon (`ui_rex_icon_camo_*`) or the camo's color texture, filters (animated, named), your own
    names (`camo_names.json` in the launcher folder, also read by the Blender add-on) and
    "Use on weapon". The weapon panel's camo list shows named camos first, with their icons.
  - Blueprints: pick one and every slot gets that blueprint's part (`blueprint_parts` in the data).
    The Saluki hint lists the exact model names to export.
  - Real skin and blueprint names with rarity come from the fandom wiki (`tools/wiki_skins.py`);
    skins are grouped by the operator who wears them (Blackwell's "Cold Turkey" uses the milsim_us_sf model).
    Pictures: the game's icons (`ui_rex_icon_op_*`, `ui_rex_icon_wpn_*`, `ui_rex_icon_att_*`) exported from
    Saluki, or a render Blender makes after you export a skin.
  - Characters: 74 operators and 186 skins. Pick a skin; the launcher lists its body, head and
    (optionally) first-person arms, loads `*<operator>*` with Cordycep and imports them into Blender.
  - Cordycep: the newest `Cordycep-x.y.z` folder next to the configured one or next to Saluki is used.
    Don't use `loadall`: it takes about 6 GB and Saluki crashes on Load Game. The launcher loads
    the common files, then each weapon or operator when you export it.

- `data/mw7_names.json`: 37 MW4 weapons with codename, class, attachments per slot and
  blueprints, plus 130 camos and 29 operators (codenames only for now).
  - Parts come from the UI icon names `ui_rex_icon_att_<weapon>_<part>_v0` in
    [cod-name-db](https://github.com/echo000/cod-name-db).
  - Blueprints and character models come from the XModel names a running Cordycep has loaded
    (`tools/models_from_cordycep.py`, list read with `probe/fae_probe_names2.py`).
  - Real names come from the Call of Duty fandom wiki. Still missing: lm_railgun and some melee
    weapons (they have no parts to export and are hidden).
- `fae/cordycep.py`: starts `Cordycep.CLI.exe`, sends commands and waits for each one to finish.
- `fae/saluki.py`: opens Saluki, copies the search text and watches the export folder.
- `fae/castfile.py`: reads and writes .cast files (byte-exact round trip), written from the
  [Cast spec](https://github.com/dtzxporter/Cast).
- `fae/merge.py`: merges exported parts into one model. Each part's root bone is the tag it
  plugs into (`tag_barrel_attach`, `tag_mag_attach`...), so the part is moved to that tag on the
  receiver, its bones join one skeleton, skin weights are remapped, shared materials are
  reused and texture paths are rewritten relative to the merged file.

- `blender/furious_auto_exporter/`: Blender add-on (4.2+, tested on 5.3.1). Has its own .cast
  importer (no other add-on needed; same layout as the official Cast importer: collection per
  model, armature with an "Armature Rig" modifier) and gives every material a PBR shader
  (node group "FAE Weapon") built from Saluki's textures:
  - `_mat_info/<material>.txt` says which image is which: semantic 47 = albedo (alpha = metal
    mask), 48 = packed NOG (R gloss, G normal X, B occlusion, A normal Y), 61/71 = camo masks.
  - Without `_mat_info`, it falls back to Saluki's slot order (the slot after `albedo` is NOG).
  - The group has sliders for metal, gloss, occlusion and normal strength, plus "Flip Normal Y".
  - Camos: Saluki exports them to `exported_files\<game>\camos\<camo>\` with `<camo>.txt`
    (semantic 0/1 = color for mask 1/2, 7/8 = packed NOG for mask 1/2). The weapon's lbm1/lbm2
    masks choose where each layer goes; camos use the second UV map. "Apply Camo" in the FAE
    panel opens a searchable list (the camos folder is found next to `models`), and the shared
    "FAE Camo UV" group holds scale / rotation / offset for the whole weapon.
  - The FAE panel shows the camos as a thumbnail grid (click to apply) with a name filter.
  - Mastery camos (semantic 23 = flow map, 0/1 = color gradients) get the "FAE Camo FX" group:
    view angle + flow map pick the color from each gradient; keyframe "Phase" to animate it.
  - Camo names: `camo_names.json` ships the names found so far; the pencil button saves your
    own names to Blender's config folder (`fae_camo_names.json`), kept across updates.
- Game text: Cordycep keeps the loaded `localize` assets in memory (pool 55 for mw7, entries are
  `{u64 key, char* text}`, key = IW FNV-1a of the lower-case localize key). Camo keys follow
  `CAMOS/<codename>` for older camos; MW4 (`rex_`) camos use keys we have not found yet, and the
  loot tables that link them are not loaded by Cordycep.

- `fae/blender.py`: finds Blender installs (Program Files, Steam, the .blend file association,
  PATH) and installs the add-on with `blender --command extension install-file`.

## Blender add-on
The launcher installs it, so users don't install anything by hand:
```
python -m fae blender list       # Blender installs found (4.2+ supported)
python -m fae blender install    # install + enable the add-on in all of them (or --exe <path>)
python -m fae blender zip        # just build dist/furious_auto_exporter-<version>.zip
```
In Blender: File > Import > Furious Auto Exporter (.cast), or the **FAE** tab in the 3D view
sidebar (N). "Rebuild Shaders" redoes the shaders of the selected objects.
Characters get skin, hair, eye and glass shaders, and the head snaps onto the body.

**Studio** (launcher page): pick an exported weapon, camo, arms (an operator's `rex_vm_arms_*` or the
default viewhands) and a pose from the weapon's exported animations (idle, aim down sights, inspect,
reload, sprint...), a camera (game view or showcase), light and format (16:9, 9:16, 1:1, 4:5,
transparent PNG). "Open in Blender" builds the scene there; "Render picture" / "Render video" render it
in the background into `exported_files/<game>/renders`. To get a weapon's animations, search
`vm_p01_<codename>` in Saluki (for example `vm_p01_ar_mike4`) and export them.

**FPP Scene**: import first-person arms (`rex_vm_arms_*` or `viewhands_*`) and the merged weapon,
press "FPP Scene" and pick a weapon animation exported with Saluki (for example
`animations/vm_p01_ar_mike4_idle.cast`). The arms and weapon are posed from the animation, the
weapon goes in the hand, and a camera on the eye plus key / rim / fill lights are added.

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
2. Weapon/attachment picker, Saluki semi-automatic export, automatic .cast merge
3. Blender add-on (import, shader, camos) with a live link from the launcher  ← now
4. Skins and characters
5. Optional: own exporter

## Tech
Python 3 + PySide6 for the GUI (packaged as an .exe with PyInstaller).

## Credits
- [Cordycep](https://github.com/Scobalula/Cordycep) by Scobalula, maintained by dest1yo
- [Saluki](https://github.com/echo000/saluki-releases) by echo000 and dest1yo
- [Cast](https://github.com/dtzxporter/Cast) by DTZxPorter
- [cod-name-db](https://github.com/echo000/cod-name-db) by echo000
- [GrayWolf](https://github.com/Kenshin9977/GrayWolf) by Kenshin9977 (map export; GPL-3.0, downloaded separately)

## License
[GPL-3.0-or-later](LICENSE), the launcher and the Blender add-on. The bundled fonts (Inter and Space Grotesk)
keep their own OFL license (`assets/fonts`). No game files are included: Call of Duty and its assets belong to
Activision, and this is a fan project with no relation to them.
