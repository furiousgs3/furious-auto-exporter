"""Background jobs so the window never freezes."""
import re, threading, time, traceback
from pathlib import Path
from PySide6.QtCore import QThread, Signal

from .. import link, saluki, blender
from ..cordycep import CordycepSession, CordycepError
from ..merge import merge_parts


class Job(QThread):
    """Runs fn(job) in a thread. fn can call job.say(text) and job.step(i, text)."""
    message = Signal(str)
    stepped = Signal(int, str)
    hinted = Signal(str)          # instructions for the user, shown big on the overlay
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn, self.cancelled = fn, False

    def say(self, text):
        self.message.emit(text)

    def step(self, i, text):
        self.check()
        self.stepped.emit(i, text)

    def hint(self, text):
        self.hinted.emit(text)
        self.message.emit(text)

    def check(self):
        if self.cancelled:
            raise RuntimeError("Cancelled")

    def run(self):
        try:
            self.done.emit(self.fn(self))
        except Exception as exc:  # shown to the user, details in the log
            self.message.emit(traceback.format_exc())
            self.failed.emit(str(exc) or exc.__class__.__name__)


class CordycepJob(QThread):
    """Starts Cordycep with the game's common files and keeps it open until stop()."""
    state = Signal(str, str)      # text, color key: wait / ok / bad
    line = Signal(str)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg, self.session, self._stop = cfg, None, False
        self.own = False          # False when another Cordycep was already open
        self.loaded_weapons = set()
        self.ready = threading.Event()   # set once the common files finished (or failed)

    def run(self):
        self.state.emit("Loading game files...", "wait")
        self.session = CordycepSession(self.cfg.cordycep_dir, on_output=self.line.emit)
        try:
            self.session.start(self.cfg.handler, self.cfg.game_dir, self.cfg.locale_prefix)
            for pat in self.cfg.extra_load_patterns:
                self.session.load_wildcard(pat)
        except CordycepError as exc:
            if "code 0" in str(exc):
                # Cordycep only runs once: another copy is already open and Saluki can use it.
                self.state.emit("Using the Cordycep that is already open", "ok")
                self.line.emit("Another Cordycep is already running; the launcher will use that one.")
                self.ready.set()
                return
            self.state.emit("Game files: failed, click to retry", "bad")
            self.line.emit(str(exc))
            self.ready.set()
            return
        self.own = True
        self.ready.set()
        self.state.emit("Game files loaded", "ok")
        while not self._stop and self.session.running:
            time.sleep(0.5)
        if not self._stop:
            self.state.emit("Cordycep closed, click to load again", "bad")

    def load_weapon(self, codename):
        """Weapon models live in their own fastfiles (mp_aw_att_rex_wm_..._<short>_...).
        Returns the pattern used, or None when we don't own a Cordycep to send it to."""
        short = weapon_short_name(codename)
        if short in self.loaded_weapons:
            return f"*{short}*"
        self.ready.wait(1800)    # the common files may still be loading
        if not (self.own and self.session and self.session.running):
            return None
        self.session.load_wildcard(f"*{short}*")
        self.loaded_weapons.add(short)
        return f"*{short}*"

    def load_pattern(self, pattern):
        """Loads extra fastfiles by wildcard (characters, camos...). Returns False if we can't."""
        if pattern in self.loaded_weapons:
            return True
        self.ready.wait(1800)
        if not (self.own and self.session and self.session.running):
            return False
        self.session.load_wildcard(pattern)
        self.loaded_weapons.add(pattern)
        return True

    def stop(self):
        self._stop = True
        if self.session:
            self.session.close()


class ExportWatcher(QThread):
    """Watches Saluki's export folder for .cast files you export yourself. Emits each batch once
    it has stopped growing. While `muted` (a launcher export is running) new files are absorbed."""
    batch = Signal(list)

    def __init__(self, folder, parent=None, settle=5.0):
        super().__init__(parent)
        self.folder, self.settle, self.muted = folder, settle, False

    def run(self):
        before = saluki.snapshot(self.folder)
        pending, last = {}, None
        while not self.isInterruptionRequested():
            for _ in range(20):
                if self.isInterruptionRequested():
                    return
                time.sleep(0.1)
            try:
                now = saluki.snapshot(self.folder)
            except OSError:
                continue
            if self.muted:
                before, pending, last = now, {}, None
                continue
            new = {p: m for p, m in now.items() if before.get(p) != m}
            if new != pending:
                pending, last = new, time.monotonic()
            elif pending and time.monotonic() - last >= self.settle:
                self.batch.emit(sorted(str(p) for p in pending))
                before, pending, last = now, {}, None


class LinkWatcher(QThread):
    """Pings the add-on inside Blender every few seconds."""
    changed = Signal(object)   # Blender version string or None

    def run(self):
        last = "start"
        while not self.isInterruptionRequested():
            v = link.ping()
            if v != last:
                self.changed.emit(v)
                last = v
            for _ in range(30):
                if self.isInterruptionRequested():
                    return
                time.sleep(0.1)


def auto_flow(job, cfg, files, names):
    """Handles a batch the ExportWatcher found: merges weapon parts, records skins, sends to Blender."""
    from .. import autodetect, history
    groups = autodetect.classify(files)
    export_dir = Path(cfg.saluki_export_dir)
    send = cfg.auto_send and link.ping()
    res = {"weapons": [], "characters": [], "animations": len(groups["animations"]), "sent": 0}
    for code, parts in groups["weapons"].items():
        rec = autodetect.receiver_for(export_dir / "models", code, parts)
        parts = parts + ([rec] if rec else [])
        w = names.get(code) or {}
        name = (w.get("name") or code).replace(" ", "_").replace("/", "-")
        out = export_dir / "merged" / f"{name}_merged.cast"
        out.parent.mkdir(parents=True, exist_ok=True)
        merge_parts([str(p) for p in parts], out)
        job.say(f"Merged {len(parts)} {w.get('name') or code} parts")
        history.add("weapon", w.get("name") or code, [str(out)], code, w.get("class", ""))
        res["weapons"].append({"codename": code, "path": str(out), "weapon": w})
        if send and link.send_model(out, None, blender.WEAPON_SCALE).get("ok"):
            res["sent"] += 1
    for skin, parts in groups["characters"].items():
        parts = sorted(parts, key=lambda p: ("_body_" not in p.name, "_head_" not in p.name))
        op_name, skin_name = autodetect.skin_names(names, parts) or (autodetect.skin_label(skin), "")
        history.add("character", op_name, [str(p) for p in parts], skin.split("_")[0], skin_name, picture_key=skin)
        res["characters"].append(skin)
        bodies = [p for p in parts if "_vm_arms_" not in p.name] or parts
        if send:
            for p in bodies:
                res["sent"] += bool(link.send_model(p, None, blender.WEAPON_SCALE).get("ok"))
    return res


def weapon_short_name(codename):
    """ar_mike4 -> mike4, sm_spier9 -> spier9 (fastfiles use the name without the class)."""
    return codename.split("_", 1)[1] if "_" in codename else codename


def model_names(weapon, chosen):
    """Full Saluki names of the chosen parts: barhvy -> att_rex_vm_ar_mike4_barhvy_v0."""
    pre = weapon["viewmodel_prefix"]
    return [pre + (p if re.search(r"_v\d+$", p) else p + "_v0") for p in chosen.values()]


def pick_files(found, weapon, chosen):
    """Keeps the newest export of each chosen part (LOD0 when there are LODs)."""
    code = weapon["codename"]
    out = []
    for slot, part in chosen.items():
        if not re.search(r"_v\d+$", part):
            part += "_v0"
        tag = f"_{code}_{part}_"
        hits = [f for f in found if tag in Path(f).name.lower() + "_" or tag in (Path(f).parent.name.lower() + "_")]
        lod0 = [f for f in hits if "lod0" in Path(f).name.lower()]
        hits = lod0 or hits
        if hits:
            out.append(max(hits, key=lambda f: Path(f).stat().st_mtime))
    return out or list(found)


def already_exported(files, weapon, chosen):
    """{slot: newest .cast} for the chosen parts that are already in Saluki's export folder."""
    code = weapon["codename"]
    out = {}
    for slot, part in chosen.items():
        if not re.search(r"_v\d+$", part):
            part += "_v0"
        tag = f"_{code}_{part}_"
        hits = [Path(f) for f in files if Path(f).suffix.lower() == ".cast"
                and (tag in Path(f).name.lower() + "_" or tag in Path(f).parent.name.lower() + "_")]
        hits = [f for f in hits if "lod0" in f.name.lower()] or hits
        if hits:
            out[slot] = max(hits, key=lambda f: f.stat().st_mtime)
    return out


def export_flow(job, cfg, weapon, chosen, camo, send, blender_exe, cordycep=None):
    """1 game files  2 Saluki export  3 merge  4 Blender."""
    query = weapon["viewmodel_prefix"]
    export_dir = cfg.saluki_export_dir
    short = weapon_short_name(weapon["codename"])
    have = already_exported(saluki.snapshot(export_dir), weapon, chosen)
    if len(have) == len(chosen):
        job.say(f"All {len(chosen)} parts were already exported, skipping Saluki.")
        return _merge_and_send(job, export_dir, weapon, list(have.values()), camo, send, blender_exe)
    missing = {s: p for s, p in chosen.items() if s not in have}
    job.step(0, "Loading the weapon's game files")
    if cordycep is not None and not cordycep.ready.is_set():
        job.say("Waiting for the common game files to finish loading...")
    already = cordycep is not None and short in cordycep.loaded_weapons
    pattern = cordycep.load_weapon(weapon["codename"]) if cordycep else None
    if pattern is None:
        job.say(f"The launcher can't reach Cordycep. In your Cordycep window type: loadwc *{short}*")
    elif not already:
        job.say(f"Loaded the {short} files. If Saluki was already open, press Load Game in it again.")
    job.step(1, "Waiting for your export in Saluki")
    saluki.copy_to_clipboard(query)
    before = saluki.snapshot(export_dir)
    saluki.open_saluki(cfg.saluki_exe)
    def checklist():
        # every chosen part; the ones already exported get a green check
        return "\n".join(("✓ " if s in have else "") + n
                         for s, n in zip(chosen, model_names(weapon, chosen)))

    def hint(first=False):
        text = ("In Saluki: press Load Game if it was already open, paste (Ctrl+V) in the search box:\n"
                f"{query}\n\nThen export these {len(chosen) - len(have)} models:\n" + checklist())
        job.hint(text) if first else job.hinted.emit(text)

    def arrived(p):
        job.say(f"New file: {Path(p).name}")
        for s, f in already_exported([p], weapon, missing).items():
            have.setdefault(s, f)
        hint()

    hint(first=True)
    found = saluki.wait_for_new_casts(export_dir, before, expected=len(missing),
                                      on_found=arrived, should_stop=lambda: job.cancelled)
    job.check()
    if not found:
        raise RuntimeError("No .cast files arrived from Saluki")
    files = [str(f) for f in already_exported(found, weapon, missing).values()] + \
        [str(f) for s, f in have.items() if s not in missing]
    files = files or pick_files(found, weapon, missing)
    return _merge_and_send(job, export_dir, weapon, files, camo, send, blender_exe)


def _merge_and_send(job, export_dir, weapon, files, camo, send, blender_exe):
    job.step(2, "Merging parts")
    name = (weapon.get("name") or weapon["codename"]).replace(" ", "_")
    out = Path(export_dir) / "merged" / f"{name}_merged.cast"
    out.parent.mkdir(parents=True, exist_ok=True)
    rep = merge_parts([str(f) for f in files], out)
    job.say(f"Merged {len(rep['attached'])} parts into {out}")
    for part, tag in rep["skipped"]:
        job.say(f"Warning: {part} had no {tag} to attach to, left at the origin")
    if not send:
        job.step(4, "Done")
        return {"path": str(out)}
    job.step(3, "Sending to Blender")
    if link.ping():
        reply = link.send_model(out, camo, blender.WEAPON_SCALE)
        if not reply.get("ok"):
            raise RuntimeError(reply.get("error", "Blender refused the model"))
        job.say(f"Blender imported it ({reply.get('shaders', 0)} shaders"
                + (f", camo on {reply.get('camo_materials')} materials" if camo else "") + ")")
    else:
        exe = blender_exe or (blender.find_blenders() or [(None, None)])[0][0]
        if not exe:
            raise RuntimeError("No Blender found. Pick one in Settings.")
        blender.open_with_model(exe, out, camo, blender.WEAPON_SCALE)
        job.say("Opening Blender with the model...")
    job.step(4, "Done")
    return {"path": str(out)}


def character_flow(job, cfg, op, send, blender_exe, cordycep=None):
    """1 load the operator's files  2 export the skin's models in Saluki  3 Blender (no merge needed)."""
    export_dir = cfg.saluki_export_dir
    code = op["codename"]
    models = op.get("models") or []
    job.step(0, "Loading the operator's game files")
    pattern = f"*{op.get('model_op') or code}*"
    if not (cordycep and cordycep.load_pattern(pattern)):
        job.say(f"The launcher can't reach Cordycep. In your Cordycep window type: loadwc {pattern}")
    job.step(1, "Waiting for your export in Saluki")
    query = models[0] if len(models) == 1 else (op.get("skin") or code)
    saluki.copy_to_clipboard(query)
    before = saluki.snapshot(export_dir)
    saluki.open_saluki(cfg.saluki_exe)
    job.hint("In Saluki: press Load Game, paste (Ctrl+V) in the search box:\n"
             f"{query}\n\nThen export these {len(models)} models:\n" + "\n".join(models))
    found = saluki.wait_for_new_casts(export_dir, before, expected=max(len(models), 1), settle=8.0,
                                      on_found=lambda p: job.say(f"New file: {Path(p).name}"),
                                      should_stop=lambda: job.cancelled)
    job.check()
    if not found:
        raise RuntimeError("No .cast files arrived from Saluki")
    lod0 = [f for f in found if "lod0" in Path(f).name.lower()] or found
    mine = [f for f in lod0 if any(m in (Path(f).name.lower() + Path(f).parent.name.lower()) for m in models)]
    lod0 = mine or lod0
    if not send:
        job.step(4, "Done")
        return {"path": str(lod0[0]), "files": [str(f) for f in lod0]}
    job.step(3, "Sending to Blender")
    if link.ping():
        for f in lod0:
            reply = link.send_model(f, None, blender.WEAPON_SCALE)
            if not reply.get("ok"):
                raise RuntimeError(reply.get("error", "Blender refused the model"))
            job.say(f"Blender imported {Path(f).name}")
    else:
        exe = blender_exe or (blender.find_blenders() or [(None, None)])[0][0]
        if not exe:
            raise RuntimeError("No Blender found. Pick one in Settings.")
        blender.open_with_model(exe, lod0, scale=blender.WEAPON_SCALE)
        job.say("Opening Blender with " + ", ".join(Path(f).name for f in lod0))
    job.step(4, "Done")
    return {"path": str(lod0[0]), "files": [str(f) for f in lod0]}
