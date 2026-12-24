"""Our own .cast importer, so the add-on does not need the Cast plugin.

It follows the conventions of the official Cast importer (collection per model, armature
named after the model with data "Joints", "Armature Rig" modifier, UV v flipped, packed
RGBA vertex colors), so tools built for it keep working on our imports.
"""
import os
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import castfile, materials, shader

Id = castfile.Id
NO_PARENT = 0xFFFFFFFF


def _arr(node, name, dtype=np.float32):
    p = node.props.get(name)
    if p is None:
        return None
    return np.asarray(p.values, dtype=dtype)


def _quat(xyzw):
    x, y, z, w = xyzw
    return Quaternion((w, x, y, z))


def _skeleton(name, skel, collection, context):
    bones = skel.of(Id.BONE)
    if not bones:
        return None, []
    arm = bpy.data.armatures.new("Joints")
    arm.display_type = "STICK"
    obj = bpy.data.objects.new(name, arm)
    obj.show_in_front = True
    collection.objects.link(obj)

    prev_active = context.view_layer.objects.active
    prev_mode = prev_active.mode if prev_active else "OBJECT"
    if prev_mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    handles, names = [], []
    for b in bones:
        eb = arm.edit_bones.new(b.get("n") or "bone")
        eb.tail = (0.0, 0.0025, 0.0)
        eb.inherit_scale = "NONE" if b.get("ssc") else "FULL"
        wp = b.props.get("wp")
        wr = b.props.get("wr")
        loc = Vector(wp.values[:3]) if wp else Vector()
        rot = _quat(wr.values[:4]) if wr else Quaternion()
        eb.matrix = Matrix.LocRotScale(loc, rot, None)
        handles.append(eb)
        names.append(eb.name)
    for b, eb in zip(bones, handles):
        parent = b.get("p")
        if parent is not None and parent != NO_PARENT and parent < len(handles):
            eb.parent = handles[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    context.view_layer.objects.active = prev_active or obj
    return obj, names


def _material(cast_mat, textures):
    name = cast_mat.get("n") or "material"
    mat = bpy.data.materials.new(name)
    tex = textures.get(name)
    if tex:
        shader.build_material(mat, tex)
    return mat


def _mesh(node, mats, arm_obj, bone_names, collection):
    vp = _arr(node, "vp")
    faces = _arr(node, "f", np.int32)
    if vp is None or faces is None or len(faces) < 3:
        return None
    me = bpy.data.meshes.new("polySurfaceMesh")
    obj = bpy.data.objects.new(node.get("n") or "CastMesh", me)

    nverts = len(vp) // 3
    me.vertices.add(nverts)
    me.vertices.foreach_set("co", vp)

    tris = faces[: len(faces) - len(faces) % 3].reshape(-1, 3)[:, (1, 2, 0)]  # Blender winding
    loops = tris.ravel()
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(tris))
    me.polygons.foreach_set("loop_start", np.arange(0, len(loops), 3, dtype=np.int32))

    uv_count = node.get("ul") or 0
    for i in range(uv_count):
        uv = _arr(node, "u%d" % i)
        if uv is None:
            continue
        uv = uv.reshape(-1, 2).copy()
        uv[:, 1] = 1.0 - uv[:, 1]
        layer = me.uv_layers.new(name="map%d" % (i + 1) if i else "map1", do_init=False)
        layer.data.foreach_set("uv", uv[loops].ravel())

    color_count = node.get("cl") or 0
    for i in range(color_count):
        p = node.props.get("c%d" % i)
        if p is None:
            continue
        if p.kind == b"i\x00":
            packed = np.asarray(p.values, dtype=np.uint32)
            col = packed.view(np.uint8).reshape(-1, 4).astype(np.float32) / 255.0
        else:
            col = np.asarray(p.values, dtype=np.float32).reshape(-1, 4)
        attr = me.color_attributes.new("Color" if i == 0 else "Color%d" % i, "FLOAT_COLOR", "CORNER")
        attr.data.foreach_set("color", col[loops].ravel())

    me.validate(clean_customdata=False)
    vn = _arr(node, "vn")
    if vn is not None and len(vn) == len(vp):
        me.normals_split_custom_set_from_vertices(vn.reshape(-1, 3))
    me.update()

    mat = mats.get(node.get("m"))
    if mat:
        me.materials.append(mat)

    if arm_obj is not None and bone_names:
        mi = node.get("mi") or 0
        wb = _arr(node, "wb", np.int64)
        if mi and wb is not None:
            groups = [obj.vertex_groups.new(name=n) for n in bone_names]
            wv = _arr(node, "wv")
            if mi == 1 or wv is None:
                wv = np.ones(len(wb), dtype=np.float32)
            wb = wb[: nverts * mi].reshape(nverts, mi)
            wv = wv[: nverts * mi].reshape(nverts, mi)
            for slot in range(mi):
                b, w = wb[:, slot], wv[:, slot]
                for bone in np.unique(b[w > 0]):
                    if bone >= len(groups):
                        continue
                    sel = (b == bone) & (w > 0)
                    verts = np.nonzero(sel)[0]
                    # one call per distinct weight keeps this fast for rigid weapon parts
                    for weight in np.unique(w[sel]):
                        idx = verts[w[verts] == weight]
                        groups[bone].add(idx.tolist(), float(weight), "ADD")
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature Rig", "ARMATURE")
        mod.object = arm_obj
        mod.use_bone_envelopes = False
        mod.use_vertex_groups = True
        mod.use_deform_preserve_volume = node.get("sm") == "quaternion"

    collection.objects.link(obj)
    return obj


def import_cast(context, path):
    """Imports every model of a .cast file. Returns (collections, material count with shader)."""
    textures = materials.texture_sets(path, castfile)
    stem = os.path.splitext(os.path.basename(path))[0]
    collections, built = [], 0
    for root in castfile.load(path):
        for model in root.of(Id.MODEL):
            name = model.get("n") or stem
            col = bpy.data.collections.new(name)
            context.scene.collection.children.link(col)
            col["fae_cast_path"] = path
            skels = model.of(Id.SKELETON)
            arm_obj, bone_names = _skeleton(name, skels[0], col, context) if skels else (None, [])
            mats = {}
            for m in model.of(Id.MATERIAL):
                mats[m.hash] = _material(m, textures)
                built += 1 if textures.get(m.get("n")) else 0
            objs = [_mesh(mesh, mats, arm_obj, bone_names, col) for mesh in model.of(Id.MESH)]
            if is_character(name):
                if arm_obj is not None:
                    arm_obj.show_in_front = False   # a body has ~180 joints: in front they cover it in dots
                    attach_parts(context, arm_obj)
            else:
                _rest_on_floor(arm_obj, [o for o in objs if o])
            collections.append(col)
    return collections, built


def is_character(name):
    n = name.lower()
    return any(k in n for k in ("_body_", "_head_", "_viewlegs_", "rex_body", "rex_head"))


def _root_bone(arm_obj):
    return next((b for b in arm_obj.data.bones if b.parent is None), None)


def _snap(child, parent):
    """Places armature `child` so its root bone sits on the bone of the same name in `parent`,
    and parents it there (keeps following the body when moved). Returns True if it matched."""
    root = _root_bone(child)
    target = parent.data.bones.get(root.name) if root else None
    if target is None or target.parent is None:     # only attach onto a non-root bone (neck, spine...)
        return False
    child.parent = None
    child.matrix_world = parent.matrix_world @ target.matrix_local @ root.matrix_local.inverted()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return True


def attach_parts(context, arm_obj):
    """Character models are exported apart: the head's skeleton starts at j_spine4 at the origin,
    while the body has j_spine4 at chest height. Snap whichever arrived second onto the other."""
    others = [o for o in context.scene.objects
              if o.type == "ARMATURE" and o is not arm_obj and o.parent is None and is_character(o.name)]
    for other in others:
        if _snap(arm_obj, other):
            return other
    for other in others:                # the body came second: pull the head(s) onto it
        _snap(other, arm_obj)
    return None


def _rest_on_floor(arm_obj, objs):
    """Lifts the weapon so its lowest point sits on the floor. Parts hanging below z = 0
    (magazine, grip, stock) otherwise look see-through because the floor grid draws over them."""
    if arm_obj is None or not objs:
        return
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box)
    if low < 0:
        arm_obj.location.z -= low
