"""Furious Auto Exporter: Blender side.

Imports MW4 models (.cast) with its own importer and gives every material a PBR shader
built from Saluki's textures. No other add-on is needed.
"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from . import camos, castfile, fpp, importer, link, materials, shader


def apply_shaders(cast_path, mats):
    """Builds FAE shaders for the given Blender materials. Returns how many were built."""
    sets = materials.texture_sets(cast_path, castfile)
    built = 0
    for mat in mats:
        tex = sets.get(mat.name) or sets.get(mat.name.rsplit(".", 1)[0])
        if tex:
            shader.build_material(mat, tex)
            built += 1
    return built


class FAE_OT_import_weapon(bpy.types.Operator, ImportHelper):
    """Import a .cast model (weapon, character...) with FAE shaders"""
    bl_idname = "fae.import_weapon"
    bl_label = "Import Model (.cast)"
    bl_options = {"REGISTER", "UNDO"}
    filename_ext = ".cast"
    filter_glob: StringProperty(default="*.cast", options={"HIDDEN"})

    def execute(self, context):
        try:
            _cols, built = importer.import_cast(context, self.filepath)
        except (OSError, ValueError) as exc:
            self.report({"ERROR"}, f"Could not read {os.path.basename(self.filepath)}: {exc}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Imported {os.path.basename(self.filepath)}: {built} shaders built")
        return {"FINISHED"}


class FAE_OT_rebuild_shaders(bpy.types.Operator):
    """Rebuild FAE shaders on the selected objects (uses the .cast they were imported from)"""
    bl_idname = "fae.rebuild_shaders"
    bl_label = "Rebuild Shaders"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        done = 0
        by_cast = {}
        for obj in context.selected_objects:
            path = next((c.get("fae_cast_path") for c in obj.users_collection if c.get("fae_cast_path")), None)
            if not path:
                continue
            mats = by_cast.setdefault(path, set())
            mats.update(s.material for s in obj.material_slots if s.material)
        for path, mats in by_cast.items():
            done += apply_shaders(path, mats)
        if not by_cast:
            self.report({"WARNING"}, "Select objects imported with Furious Auto Exporter")
            return {"CANCELLED"}
        self.report({"INFO"}, f"{done} shaders rebuilt")
        return {"FINISHED"}


def _target_materials(context):
    """FAE materials of the selected objects, or of every object if nothing is selected."""
    objs = context.selected_objects or context.scene.objects
    mats = []
    for obj in objs:
        for slot in getattr(obj, "material_slots", []):
            if slot.material and slot.material not in mats and shader.fae_group_node(slot.material):
                mats.append(slot.material)
    return mats


def camo_root(context):
    root = context.scene.fae_camo_dir
    if root and os.path.isdir(bpy.path.abspath(root)):
        return bpy.path.abspath(root)
    for col in bpy.data.collections:
        guess = camos.guess_root(col.get("fae_cast_path"))
        if guess:
            return guess
    return ""


_camo_items = []
_pick_items = []
_previews = None


def _preview(name, root):
    """Thumbnail of a camo (its first color texture), loaded lazily by Blender."""
    global _previews
    if _previews is None:
        from bpy.utils import previews
        _previews = previews.new()
    if name in _previews:
        return _previews[name].icon_id
    tex = camos.read_camo(root, name)
    path = tex.get("color1") or tex.get("color2")
    if not path:
        return 0
    return _previews.load(name, path, "IMAGE").icon_id


def _pick_enum(self, context):
    global _pick_items
    root = camo_root(context)
    flt = context.scene.fae_camo_filter.lower().strip()
    items = []
    for i, n in enumerate(camos.list_camos(root)):
        label = camos.pretty(n)
        if flt and flt not in label.lower() and flt not in n.lower():
            continue
        items.append((n, label, n, _preview(n, root), i))
    _pick_items = items or [("", "No camos found", "", 0, 0)]
    return _pick_items


def _pick_update(self, context):
    if self.fae_camo_pick:
        apply_named_camo(context, self.fae_camo_pick)


def apply_named_camo(context, name):
    """Returns how many materials got the camo, or None if it has no textures."""
    data = camos.read_camo(camo_root(context), name)
    if not data:
        return None
    done = sum(shader.apply_camo(m, data) for m in _target_materials(context))
    context.scene.fae_last_camo = name
    return done


def _camo_enum(self, context):
    global _camo_items
    root = camo_root(context)
    _camo_items = [(n, camos.pretty(n), n) for n in camos.list_camos(root)] or [("", "No camos found", "")]
    return _camo_items


class FAE_OT_apply_camo(bpy.types.Operator):
    """Apply an exported camo to the selected weapon (or every FAE weapon if nothing is selected)"""
    bl_idname = "fae.apply_camo"
    bl_label = "Apply Camo"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "camo"
    camo: EnumProperty(name="Camo", items=_camo_enum)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        root = camo_root(context)
        if not self.camo or not root:
            self.report({"ERROR"}, "Set the camos folder (exported_files\\mw7\\camos) in the FAE panel")
            return {"CANCELLED"}
        done = apply_named_camo(context, self.camo)
        if done is None:
            self.report({"ERROR"}, f"No textures found for {self.camo}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"{camos.pretty(self.camo)} applied to {done} materials")
        return {"FINISHED"}


class FAE_OT_remove_camo(bpy.types.Operator):
    """Remove the camo from the selected weapon (or every FAE weapon if nothing is selected)"""
    bl_idname = "fae.remove_camo"
    bl_label = "Remove Camo"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        done = sum(shader.remove_camo(m) for m in _target_materials(context))
        context.scene.fae_last_camo = ""
        self.report({"INFO"}, f"Camo removed from {done} materials")
        return {"FINISHED"}


class FAE_OT_rename_camo(bpy.types.Operator):
    """Give the current camo its in-game name (saved for next time)"""
    bl_idname = "fae.rename_camo"
    bl_label = "Name This Camo"
    name: StringProperty(name="In-game name")

    def invoke(self, context, event):
        self.name = camos.pretty(context.scene.fae_last_camo)
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        if not context.scene.fae_last_camo:
            return {"CANCELLED"}
        camos.set_name(context.scene.fae_last_camo, self.name)
        return {"FINISHED"}


class FAE_OT_toggle_link(bpy.types.Operator):
    """Start or stop the live link that lets the launcher send models to this Blender"""
    bl_idname = "fae.toggle_link"
    bl_label = "Launcher Link"

    def execute(self, context):
        if link.running():
            link.stop()
        elif not link.start():
            self.report({"WARNING"}, f"Port {link.PORT} is busy (another Blender has the link)")
            return {"CANCELLED"}
        return {"FINISHED"}


class FAE_OT_save_preset(bpy.types.Operator):
    """Save this scene's lights, sky, color and lens as a Studio preset (shows up in the launcher's Light list)"""
    bl_idname = "fae.save_preset"
    bl_label = "Save as Studio Preset"
    name: bpy.props.StringProperty(name="Preset name", default="My look")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        from . import extras
        try:
            saved = extras.save_preset(context, self.name)
        except RuntimeError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Saved preset {saved}")
        return {"FINISHED"}


class FAE_OT_fpp_scene(bpy.types.Operator, ImportHelper):
    """Pose the imported FPP arms and weapon with a weapon animation (.cast) and add a camera and lights"""
    bl_idname = "fae.fpp_scene"
    bl_label = "FPP Scene (pick animation)"
    bl_options = {"REGISTER", "UNDO"}
    filename_ext = ".cast"
    filter_glob: StringProperty(default="*.cast", options={"HIDDEN"})
    camera: EnumProperty(name="Camera", items=(
        ("game", "Game view", "From the eye, like in the game"),
        ("showcase", "Showcase", "Weapon on the right, room on the left for a face or title"),
        ("ads", "Aim down sights", "Look through the weapon's sights"),
    ))

    def invoke(self, context, event):
        arms, _weapon = fpp.find_rigs(context)
        if arms is None:
            self.report({"WARNING"}, "Import FPP arms first (rex_vm_arms_* or viewhands_*), then the weapon")
            return {"CANCELLED"}
        start = fpp.default_anim_dir(context)
        if start:
            self.filepath = start + os.sep
        return super().invoke(context, event)

    def execute(self, context):
        try:
            from . import studio
            if self.camera == "ads":
                info = fpp.build_scene(context, self.filepath, ads=True)
            else:
                cam = dict(studio.CAMERAS[self.camera])
                shift = cam.pop("shift")
                info = fpp.build_scene(context, self.filepath, **cam)
                context.scene.camera.data.shift_x, context.scene.camera.data.shift_y = shift
        except (OSError, ValueError, RuntimeError) as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"FPP scene ready: {info['bones']} bones posed"
                    + (f", {info['weapon']} in hand" if info.get("weapon") else ", no weapon found"))
        return {"FINISHED"}


class FAE_PT_panel(bpy.types.Panel):
    bl_label = "Furious Auto Exporter"
    bl_idname = "FAE_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FAE"

    def draw(self, context):
        col = self.layout.column(align=True)
        on = link.running()
        col.operator(FAE_OT_toggle_link.bl_idname, icon="LINKED" if on else "UNLINKED",
                     text="Launcher link: on" if on else "Launcher link: off", depress=on)
        col.operator(FAE_OT_import_weapon.bl_idname, icon="IMPORT")
        col.operator(FAE_OT_rebuild_shaders.bl_idname, icon="SHADING_TEXTURE")
        col.operator(FAE_OT_fpp_scene.bl_idname, icon="OUTLINER_OB_CAMERA")
        col.operator(FAE_OT_save_preset.bl_idname, icon="LIGHT_AREA")

        box = self.layout.box()
        box.label(text="Camo", icon="TEXTURE")
        box.prop(context.scene, "fae_camo_dir", text="")
        if not context.scene.fae_camo_dir and camo_root(context):
            box.label(text="Using " + os.path.basename(os.path.dirname(camo_root(context))) + "\\camos")
        box.prop(context.scene, "fae_camo_filter", text="", icon="VIEWZOOM")
        box.template_icon_view(context.scene, "fae_camo_pick", show_labels=True, scale=6.0, scale_popup=5.0)
        row = box.row(align=True)
        row.operator(FAE_OT_apply_camo.bl_idname, text="Search by name", icon="VIEWZOOM")
        row.operator(FAE_OT_remove_camo.bl_idname, text="", icon="X")
        if context.scene.fae_last_camo:
            row = box.row(align=True)
            row.label(text=camos.pretty(context.scene.fae_last_camo))
            row.operator(FAE_OT_rename_camo.bl_idname, text="", icon="GREASEPENCIL")
        if shader.UV_GROUP in bpy.data.node_groups:
            ctrl = box.column(align=True)
            for name, sock in shader.camo_controls().items():
                ctrl.prop(sock, "default_value", text=name)
            fx = shader.camo_fx_controls()
            if fx:
                fxc = box.column(align=True)
                fxc.label(text="Animated camo (keyframe Phase)")
                for name, sock in fx.items():
                    fxc.prop(sock, "default_value", text=name)


def menu_import(self, context):
    self.layout.operator(FAE_OT_import_weapon.bl_idname, text="Furious Auto Exporter (.cast)")


CLASSES = (FAE_OT_import_weapon, FAE_OT_rebuild_shaders, FAE_OT_apply_camo, FAE_OT_remove_camo, FAE_OT_rename_camo, FAE_OT_toggle_link, FAE_OT_fpp_scene, FAE_OT_save_preset, FAE_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.fae_camo_dir = StringProperty(
        name="Camos folder", subtype="DIR_PATH",
        description="Saluki's exported_files\\<game>\\camos folder (found automatically next to models)")
    bpy.types.Scene.fae_last_camo = StringProperty()
    bpy.types.Scene.fae_camo_filter = StringProperty(name="Filter", description="Filter camos by name")
    bpy.types.Scene.fae_camo_pick = EnumProperty(name="Camo", items=_pick_enum, update=_pick_update,
                                                 description="Click a camo to apply it")
    bpy.types.TOPBAR_MT_file_import.append(menu_import)
    link.start()


def unregister():
    link.stop()
    bpy.types.TOPBAR_MT_file_import.remove(menu_import)
    del bpy.types.Scene.fae_camo_dir
    del bpy.types.Scene.fae_last_camo
    del bpy.types.Scene.fae_camo_filter
    del bpy.types.Scene.fae_camo_pick
    global _previews
    if _previews is not None:
        from bpy.utils import previews
        previews.remove(_previews)
        _previews = None
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
