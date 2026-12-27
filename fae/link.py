"""Launcher side of the live link: talks to the add-on running inside Blender.

The add-on listens on 127.0.0.1:24282. Each connection sends one JSON line and
reads one JSON line back (see blender/furious_auto_exporter/link.py).
"""
import json, socket

PORT = 24282


def send(msg, timeout=300.0):
    with socket.create_connection(("127.0.0.1", PORT), timeout=2.0) as s:
        s.settimeout(timeout)
        s.sendall((json.dumps(msg) + "\n").encode("utf-8"))
        data = b""
        while not data.endswith(b"\n"):
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
    if not data.strip():
        return {"ok": False, "error": "no reply from Blender"}
    return json.loads(data.decode("utf-8"))


def ping():
    """Returns the Blender version string if a linked Blender is running, else None."""
    try:
        reply = send({"cmd": "ping"}, timeout=3.0)
    except (OSError, ValueError):
        return None
    return reply.get("blender") if reply.get("ok") else None


def send_model(path, camo=None, scale=None):
    msg = {"cmd": "import", "path": str(path)}
    if camo:
        msg["camo"] = camo
    if scale:
        msg["scale"] = scale
    return send(msg)
