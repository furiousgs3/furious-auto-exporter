"""Furious Auto Exporter: Blender side.

Imports MW4 models (.cast) with its own importer and gives every material a PBR shader
built from Saluki's textures. No other add-on is needed.
"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from . import camos, castfile, importer, materials, shader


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
        data = camos.read_camo(root, self.camo)
        if not data:
            self.report({"ERROR"}, f"No textures found for {self.camo}")
            return {"CANCELLED"}
        done = sum(shader.apply_camo(m, data) for m in _target_materials(context))
        context.scene.fae_last_camo = self.camo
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


class FAE_PT_panel(bpy.types.Panel):
    bl_label = "Furious Auto Exporter"
    bl_idname = "FAE_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FAE"

    def draw(self, context):
        col = self.layout.column(align=True)
        col.operator(FAE_OT_import_weapon.bl_idname, icon="IMPORT")
        col.operator(FAE_OT_rebuild_shaders.bl_idname, icon="SHADING_TEXTURE")

        box = self.layout.box()
        box.label(text="Camo", icon="TEXTURE")
        box.prop(context.scene, "fae_camo_dir", text="")
        if not context.scene.fae_camo_dir and camo_root(context):
            box.label(text="Using " + os.path.basename(os.path.dirname(camo_root(context))) + "\\camos")
        row = box.row(align=True)
        row.operator(FAE_OT_apply_camo.bl_idname, icon="VIEWZOOM")
        row.operator(FAE_OT_remove_camo.bl_idname, text="", icon="X")
        if context.scene.fae_last_camo:
            box.label(text=camos.pretty(context.scene.fae_last_camo))
        if shader.UV_GROUP in bpy.data.node_groups:
            ctrl = box.column(align=True)
            for name, sock in shader.camo_controls().items():
                ctrl.prop(sock, "default_value", text=name)


def menu_import(self, context):
    self.layout.operator(FAE_OT_import_weapon.bl_idname, text="Furious Auto Exporter (.cast)")


CLASSES = (FAE_OT_import_weapon, FAE_OT_rebuild_shaders, FAE_OT_apply_camo, FAE_OT_remove_camo, FAE_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.fae_camo_dir = StringProperty(
        name="Camos folder", subtype="DIR_PATH",
        description="Saluki's exported_files\\<game>\\camos folder (found automatically next to models)")
    bpy.types.Scene.fae_last_camo = StringProperty()
    bpy.types.TOPBAR_MT_file_import.append(menu_import)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_import)
    del bpy.types.Scene.fae_camo_dir
    del bpy.types.Scene.fae_last_camo
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
