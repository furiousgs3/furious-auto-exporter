"""First-person scene in one click: viewmodel arms posed by a weapon animation, the weapon in
the hand, a camera on the eye and three lights.

Saluki exports viewmodel animations (vm_p01_ar_mike4_idle.cast) as Cast curves per bone:
  rq  rotation, mode "absolute"  -> the bone's local rotation (in its parent's space)
  tx/ty/tz translation, mode "relative" -> an offset added to the bone's rest local position
The rig is the arms' rig plus the weapon's bones. In it the weapon root j_gun hangs from the
right wrist, and after posing tag_view (the eye) sits at the origin looking down +X.
Models are in centimeters; the scene root scales them to meters so light values feel normal.
"""
import math
import os
import bpy
from mathutils import Matrix, Quaternion, Vector

from . import castfile

ANIM = 0x6D696E61       # "anim"
CURVE = 0x76727563      # "curv"
ROOT_NAME = "FAE FPP"


def read_anim(path):
    """{bone: {"rq"|"tx"|"ty"|"tz": (mode, [frames], [values])}}, frame rate."""
    bones, rate = {}, 30.0
    for root in castfile.load(path):
        for anim in (c for c in root.children if c.id == ANIM):
            fr = anim.props.get("fr")
            rate = float(fr.values[0]) if fr else rate
            for c in anim.children:
                if c.id != CURVE or "nn" not in c.props:
                    continue
                p = c.props
                kp = p["kp"].values
                frames = list(p["kb"].values) if "kb" in p else [0]
                vals = list(p["kv"].values) if "kv" in p else []
                if kp == "rq":
                    vals = [tuple(vals[i:i + 4]) for i in range(0, len(vals), 4)]
                mode = p["m"].values if "m" in p else "absolute"
                bones.setdefault(p["nn"].values, {})[kp] = (mode, frames, vals)
    return bones, rate


def _sample(curve, frame):
    """Value of a curve at a frame (holds between keys, linear for floats, nlerp for quats)."""
    _mode, frames, vals = curve
    if not vals:
        return None
    if frame <= frames[0] or len(frames) == 1:
        return vals[0]
    for i in range(1, len(frames)):
        if frame <= frames[i]:
            f0, f1 = frames[i - 1], frames[i]
            t = (frame - f0) / max(f1 - f0, 1e-6)
            a, b = vals[i - 1], vals[i]
            if isinstance(a, tuple):
                qa = Quaternion((a[3], a[0], a[1], a[2])); qb = Quaternion((b[3], b[0], b[1], b[2]))
                q = qa.slerp(qb, t)
                return (q.x, q.y, q.z, q.w)
            return a + (b - a) * t
    return vals[-1]


def _rest_local(bone):
    return (bone.parent.matrix_local.inverted() @ bone.matrix_local) if bone.parent else bone.matrix_local.copy()


def apply_anim(arm_obj, anim, rate=30.0, skip=(), name="FAE Pose"):
    """Keys the animation on the armature's pose bones that it has. Returns how many bones moved."""
    act = bpy.data.actions.new(name)
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    moved = 0
    for pb in arm_obj.pose.bones:
        curves = anim.get(pb.name)
        if not curves or pb.name in skip:
            continue
        rest = _rest_local(pb.bone)
        r_loc, r_rot, _ = rest.decompose()
        frames = sorted({f for c in curves.values() for f in c[1]})
        pb.rotation_mode = "QUATERNION"
        for f in frames:
            rot = r_rot
            if "rq" in curves:
                x, y, z, w = _sample(curves["rq"], f)
                rot = Quaternion((w, x, y, z))
            loc = r_loc.copy()
            for i, k in enumerate(("tx", "ty", "tz")):
                if k in curves:
                    v = _sample(curves[k], f)
                    loc[i] = (r_loc[i] + v) if curves[k][0] != "absolute" else v
            basis = rest.inverted() @ Matrix.LocRotScale(loc, rot, None)
            b_loc, b_rot, _ = basis.decompose()
            pb.location, pb.rotation_quaternion = b_loc, b_rot
            frame = 1 + f
            pb.keyframe_insert("location", frame=frame, group=pb.name)
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=pb.name)
        moved += 1
    return moved


def find_rigs(context):
    """(arms, weapon) armatures in the scene: arms have tag_view and a right wrist; the weapon's
    root bone is j_gun."""
    arms = weapon = None
    for o in context.scene.objects:
        if o.type != "ARMATURE":
            continue
        bones = o.data.bones
        if "tag_view" in bones and ("j_wrist_ri" in bones or "j_wrist_le" in bones):
            arms = arms or o
        else:
            root = next((b for b in bones if b.parent is None), None)
            if root and root.name == "j_gun":
                weapon = o if weapon is None or o.name > weapon.name else weapon
    return arms, weapon


def _parent_to_bone(obj, arm, bone, world):
    obj.parent = arm
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = world


# camera looks down its -Z with +Y up; CoD's view bone looks down +X with +Z up
_CAM_FROM_VIEW = Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def build_scene(context, anim_path, lens=22.0, pitch=-22.0, yaw=-12.0, offset=(-5.0, 10.0, 4.0)):
    arms, weapon = find_rigs(context)
    if arms is None:
        raise RuntimeError("Import first-person arms first (an armature with tag_view)")
    anim, rate = read_anim(anim_path)
    sc = context.scene

    root = bpy.data.objects.get(ROOT_NAME)
    if root is None:
        root = bpy.data.objects.new(ROOT_NAME, None)
        sc.collection.objects.link(root)
    root.scale = (0.01, 0.01, 0.01)          # centimeters -> meters
    arms.parent, arms.matrix_parent_inverse = root, Matrix()
    arms.location, arms.rotation_euler = (0, 0, 0), (0, 0, 0)

    n = apply_anim(arms, anim, rate, name=os.path.splitext(os.path.basename(anim_path))[0])
    frames = [f for c in anim.values() for k in c.values() for f in k[1]]
    sc.frame_start, sc.frame_end = 1, 1 + int(max(frames or [0]))
    sc.render.fps = int(round(rate))
    sc.frame_set(1)
    context.view_layer.update()

    hand = "j_gun" if "j_gun" in arms.pose.bones else "tag_weapon_right"
    if weapon is not None and hand in arms.pose.bones:
        wroot = next(b for b in weapon.data.bones if b.parent is None)
        apply_anim(weapon, anim, rate, skip={wroot.name}, name="FAE Weapon Pose")   # bolt, mag, trigger...
        world = arms.matrix_world @ arms.pose.bones[hand].matrix @ wroot.matrix_local.inverted()
        _parent_to_bone(weapon, arms, hand, world)

    view = "tag_view" if "tag_view" in arms.pose.bones else "tag_camera"
    cam = bpy.data.objects.get("FAE FPP Camera")
    if cam is None:
        cam = bpy.data.objects.new("FAE FPP Camera", bpy.data.cameras.new("FAE FPP Camera"))
        sc.collection.objects.link(cam)
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.005, 200.0
    eye = arms.matrix_world @ arms.pose.bones[view].matrix
    # The game draws the viewmodel with its own field of view and hip offset, which are not in the
    # files: a camera exactly on the eye looks straight down the top of the weapon. Move it a little
    # back, left and up (offset, cm: forward, left, up), then tilt down and turn toward the weapon.
    tilt = Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-pitch), 4, "Y")
    loc, rot, _ = (eye @ Matrix.Translation(Vector(offset)) @ tilt @ _CAM_FROM_VIEW).decompose()
    _parent_to_bone(cam, arms, view, Matrix.LocRotScale(loc, rot, None))
    sc.camera = cam

    context.view_layer.update()
    if weapon is not None:      # middle of the weapon's joints (the meshes' bounds ignore the pose)
        pts = [weapon.matrix_world @ b.head_local for b in weapon.data.bones]
        target = sum(pts, Vector()) / len(pts)
    else:
        target = loc + rot @ Vector((0, 0, -0.4))
    _lights(context, target, loc, rot)
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    return {"bones": n, "weapon": weapon.name if weapon else None}


def _lights(context, target, cam_loc, cam_rot):
    """Key (20 W), rim (30 W, the white edge) and fill (5 W) area lights aimed at the weapon."""
    col = bpy.data.collections.get("FAE FPP Lights")
    if col is None:
        col = bpy.data.collections.new("FAE FPP Lights")
        context.scene.collection.children.link(col)
    aim = bpy.data.objects.get("FAE Light Target")
    if aim is None:
        aim = bpy.data.objects.new("FAE Light Target", None)
        col.objects.link(aim)
    aim.location = target
    right, up, fwd = cam_rot @ Vector((1, 0, 0)), cam_rot @ Vector((0, 1, 0)), cam_rot @ Vector((0, 0, -1))
    for name, watts, size, offset in (("Key", 20.0, 0.25, right * 0.35 + up * 0.30 - fwd * 0.05),
                                      ("Rim", 30.0, 0.15, -right * 0.30 + up * 0.15 + fwd * 0.45),
                                      ("Fill", 5.0, 0.40, -right * 0.40 - up * 0.05 - fwd * 0.10)):
        obj = bpy.data.objects.get("FAE " + name)
        if obj is None:
            data = bpy.data.lights.new("FAE " + name, "AREA")
            obj = bpy.data.objects.new("FAE " + name, data)
            col.objects.link(obj)
        obj.data.energy, obj.data.shape, obj.data.size = watts, "DISK", size
        obj.location = target + offset
        con = obj.constraints.get("FAE Aim") or obj.constraints.new("TRACK_TO")
        con.name, con.target = "FAE Aim", aim
        con.track_axis, con.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"


def default_anim_dir(context):
    """exported_files/<game>/animations, found next to an imported model's folder."""
    for col in bpy.data.collections:
        p = col.get("fae_cast_path")
        while p and os.path.dirname(p) != p:
            p = os.path.dirname(p)
            cand = os.path.join(p, "animations")
            if os.path.isdir(cand):
                return cand
    return ""
