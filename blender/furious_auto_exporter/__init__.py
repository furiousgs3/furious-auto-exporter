"""Furious Auto Exporter: Blender side.

Imports a merged MW4 weapon (.cast) with the official Cast plugin and gives every
material a PBR shader built from Saluki's textures.
"""
import os
import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper
from . import castfile, materials, shader


def _cast_plugin_ready():
    return hasattr(bpy.ops.import_scene, "cast")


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
    """Import a merged weapon .cast and build its shaders"""
    bl_idname = "fae.import_weapon"
    bl_label = "Import Weapon (.cast)"
    bl_options = {"REGISTER", "UNDO"}
    filename_ext = ".cast"
    filter_glob: StringProperty(default="*.cast", options={"HIDDEN"})

    def execute(self, context):
        if not _cast_plugin_ready():
            self.report({"ERROR"}, "Install and enable the Cast add-on (github.com/dtzxporter/Cast) first")
            return {"CANCELLED"}
        before = set(bpy.data.materials)
        before_cols = set(bpy.data.collections)
        bpy.ops.import_scene.cast(filepath=self.filepath)
        new_mats = [m for m in bpy.data.materials if m not in before]
        for col in set(bpy.data.collections) - before_cols:
            col["fae_cast_path"] = self.filepath
        built = apply_shaders(self.filepath, new_mats)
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


class FAE_PT_panel(bpy.types.Panel):
    bl_label = "Furious Auto Exporter"
    bl_idname = "FAE_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FAE"

    def draw(self, context):
        col = self.layout.column(align=True)
        if not _cast_plugin_ready():
            col.label(text="Cast add-on not found", icon="ERROR")
        col.operator(FAE_OT_import_weapon.bl_idname, icon="IMPORT")
        col.operator(FAE_OT_rebuild_shaders.bl_idname, icon="SHADING_TEXTURE")


def menu_import(self, context):
    self.layout.operator(FAE_OT_import_weapon.bl_idname, text="FAE Weapon (.cast)")


CLASSES = (FAE_OT_import_weapon, FAE_OT_rebuild_shaders, FAE_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.TOPBAR_MT_file_import.append(menu_import)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_import)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
