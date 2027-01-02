"""Live link: the launcher sends models to the running Blender.

The add-on listens on 127.0.0.1 only. Each connection sends one JSON line, e.g.
  {"cmd": "import", "path": "C:/.../Iso_Nightshade_merged.cast", "camo": "rex_camo_base_a_01"}
  {"cmd": "ping"}
and gets one JSON line back. Work runs on Blender's main thread through a timer.
"""
import json
import os
import queue
import socket
import threading

import bpy

PORT = 24282
_server = None
_jobs = queue.Queue()


def _handle(conn):
    with conn:
        conn.settimeout(5)
        data = b""
        try:
            while not data.endswith(b"\n") and len(data) < 65536:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
            msg = json.loads(data.decode("utf-8"))
        except (OSError, ValueError):
            return
        done = threading.Event()
        box = {}
        _jobs.put((msg, box, done))
        done.wait(300)
        try:
            conn.sendall((json.dumps(box.get("reply", {"ok": False, "error": "timeout"})) + "\n").encode())
        except OSError:
            pass


def _serve(sock):
    while True:
        try:
            conn, _addr = sock.accept()
        except OSError:
            return  # socket closed by stop()
        threading.Thread(target=_handle, args=(conn,), daemon=True).start()


_STARTUP = {"Cube": "MESH", "Camera": "CAMERA", "Light": "LIGHT"}


def _clear_startup_scene(context):
    """An unsaved Blender holding only the startup cube, camera and light: remove them and the
    empty Collection, so the model lands in a clean scene. Any other scene is left alone."""
    objs = list(context.scene.objects)
    if bpy.data.filepath or any(_STARTUP.get(o.name) != o.type for o in objs):
        return
    for o in objs:
        bpy.data.objects.remove(o)
    col = context.scene.collection.children.get("Collection")
    if col is not None and not col.all_objects and not col.children:
        bpy.data.collections.remove(col)


def _run(msg):
    from . import importer, camos, shader  # noqa: F401  (camos used through apply_named_camo)
    from . import apply_named_camo
    cmd = msg.get("cmd")
    if cmd == "ping":
        return {"ok": True, "blender": bpy.app.version_string}
    if cmd == "import":
        path = msg.get("path", "")
        if not path.lower().endswith(".cast") or not os.path.isfile(path):
            return {"ok": False, "error": "not a .cast file: " + path}
        ctx = bpy.context
        if msg.get("scale"):
            _clear_startup_scene(ctx)
        cols, built = importer.import_cast(ctx, path)
        reply = {"ok": True, "collections": [c.name for c in cols], "shaders": built}
        scale = float(msg.get("scale") or 0)
        if scale > 0:
            # scale the top objects (the armature carries the meshes; a head joined to its body
            # follows it); position scales with them
            from . import shader
            for o in {o for c in cols for o in c.all_objects if o.parent is None}:
                o.scale = [v * scale for v in o.scale]
                o.location = o.location * scale
            shader.set_skin_scale([o for c in cols for o in c.all_objects], scale)
        camo = msg.get("camo")
        if camo:
            # apply only to what we just imported
            objs = [o for c in cols for o in c.all_objects]
            for o in ctx.view_layer.objects:
                o.select_set(o in objs)
            reply["camo_materials"] = apply_named_camo(ctx, camo)
        return reply
    if cmd == "studio":
        from . import studio
        keys = ("camo", "camera", "look", "aspect", "transparent", "quality", "ads")
        info = studio.build(bpy.context, msg["arms"], msg["weapon"], msg["anim"],
                            **{k: msg[k] for k in keys if k in msg})
        studio.finish(bpy.context, msg)
        if msg.get("controls", True):
            from . import rig
            info["controls"] = rig.add_controls(bpy.context)
        return {"ok": True, **info}
    if cmd == "character":
        from . import studio
        keys = ("camo", "look", "aspect", "transparent", "quality", "angle", "stance")
        info = studio.build_character(bpy.context, msg["body"], msg.get("head", ""), msg["arms"], msg["weapon"],
                                      msg["anim"], **{k: msg[k] for k in keys if k in msg})
        studio.finish(bpy.context, msg)
        if msg.get("controls", True):
            from . import rig
            info["controls"] = rig.add_controls(bpy.context)
        return {"ok": True, **info}
    if cmd == "render":
        from . import studio
        return {"ok": True, "path": studio.render(bpy.context, msg["out"], bool(msg.get("video")))}
    if cmd == "camo":
        return {"ok": True, "camo_materials": apply_named_camo(bpy.context, msg.get("camo", ""))}
    return {"ok": False, "error": "unknown command"}


def _tick():
    while not _jobs.empty():
        msg, box, done = _jobs.get_nowait()
        try:
            box["reply"] = _run(msg)
        except Exception as exc:  # report back instead of breaking the timer
            box["reply"] = {"ok": False, "error": repr(exc)}
        done.set()
    return 0.25


def start():
    global _server
    if _server is not None:
        return True
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", PORT))
    except OSError:
        sock.close()
        return False  # another Blender already has the link
    sock.listen(4)
    _server = sock
    threading.Thread(target=_serve, args=(sock,), daemon=True).start()
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, persistent=True)
    return True


def stop():
    global _server
    if _server is not None:
        try:
            _server.close()
        except OSError:
            pass
        _server = None
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)


def running():
    return _server is not None
