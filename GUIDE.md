# Quick guide

Furious Auto Exporter takes Call of Duty: Modern Warfare 4 weapons, skins and camos from the game to
Blender. It drives Cordycep (loads the game) and works next to Saluki (exports the models), merges a
weapon's parts and imports everything into Blender with its own add-on.

## 1. What you need
- The game installed (Call of Duty HQ) and dumped once with Cordycep (see the
  [extraction wiki](https://dest1yo.github.io/cod-extract-wiki/)).
- [Cordycep](https://github.com/Scobalula/Cordycep) and Saluki in the same tools folder.
- Blender 4.2 or newer. The launcher installs its add-on by itself.

## 2. Install
Run `FuriousAutoExporter-Setup.exe` (no admin needed) or unzip `FuriousAutoExporter-win64.zip`
anywhere and run `FuriousAutoExporter.exe`. On the first start, Setup finds the game, Cordycep,
Saluki and Blender. Check the paths and press Save.

## 3. Export a weapon
1. **Weapons**: pick a weapon, a blueprint or single attachments, and a camo.
2. Press **Export and send to Blender**. The launcher loads the weapon's files in Cordycep,
   opens Saluki and copies the search for you.
3. In Saluki: press **Load Game** (again, if it was open), paste with Ctrl+V and export the models
   the launcher lists (select them, **Export Selected**).
4. The launcher merges the parts and Blender opens with the weapon, its shaders and the camo.

Skins work the same from **Characters**: pick the operator and the skin.

## 4. First-person renders (Studio)
1. Export once in Saluki:
   - first-person arms: the skin's `rex_vm_arms_mp_<operator>_<skin>`, or `viewhands_base_iw8`.
   - the weapon's animations: search `vm_p01_<codename>` (for example `vm_p01_ar_mike4`), select
     everything and press **Export Selected**. If Saluki shows "Error", Cordycep was closed: open it
     again from the launcher and press Load Game.
2. **Studio**: pick the weapon, camo, arms, pose (idle, aim down sights, inspect, reload,
   sprint...), camera (game view or showcase), light and format (16:9, 9:16 for reels, 1:1, 4:5).
3. **Open in Blender** builds the scene so you can tweak it. **Render picture** and
   **Render video** render in the background into `exported_files/<game>/renders`.

In Blender, the **FAE** tab (N panel) has the same thing as the **FPP Scene** button.

### More in Studio

- **Render series**: tick several weapons and camos; you get one picture of each with the same pose and camera.
- **Your own look**: set up lights, sky and color in Blender, then press *Save as Studio Preset* in the
  Furious Auto Exporter panel. It shows up in Studio's Light list as "Preset: <name>".
- **Animated camo**: mastery camos shimmer in videos. A still pose (idle, aim) becomes a 3 second clip.
- **Fine-tune camera and fingers**: sliders to move, tilt and zoom the camera and to close or open each hand.
- **Background**: a picture behind the weapon (map screenshot, wallpaper). Put pictures in
  `exported_files/<game>/backgrounds` or choose one.
- **Share**: posts the last render to your Discord channel through a webhook you paste once.
- **3D view** (Exports page): the weapon spinning with its camo. Drag to turn it.
- **Auto-send** (header): whatever you export in Saluki yourself is merged and sent to your open Blender.

## 5. Tips
- **Ctrl+K** searches weapons, operators, skins and camos. Ctrl+D stars the selected one.
- **Exports** keeps everything you exported: open it again, show it in its folder.
- **Add to queue** lines up several exports for one Saluki session.
- Cordycep with `loadall` uses a lot of memory and can make Saluki crash. The launcher loads only
  what each export needs.
- COD Tools Pro and other add-ons keep working: this add-on has its own names and node groups.

## Support
The launcher is free. If it saves you time, you can support it from the button in the sidebar.
