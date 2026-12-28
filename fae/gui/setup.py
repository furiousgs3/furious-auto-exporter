"""First-run setup (also opened from Settings): game, Cordycep, Saluki and Blender."""
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QFileDialog, QButtonGroup,
                               QScrollArea, QFrame, QComboBox)
from . import theme
from .widgets import label, title, button, card, logo_pixmap, restyle, icon
from .workers import Job
from .. import discover
from .. import blender
from ..cordycep import CordycepSession

STEPS = ("Game folder", "Cordycep", "Saluki", "Blender")


class PathRow(QWidget):
    changed = Signal()

    def __init__(self, value, pick_file=None):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.edit = QLineEdit(value)
        self.edit.setProperty("kind", "path")
        self.edit.textChanged.connect(self.changed)
        lay.addWidget(self.edit, 1)
        b = button("Browse")
        b.clicked.connect(lambda: self._browse(pick_file))
        lay.addWidget(b)
        self.extra = lay

    def _browse(self, pick_file):
        if pick_file:
            p, _ = QFileDialog.getOpenFileName(self, "Choose file", self.text(), pick_file)
        else:
            p = QFileDialog.getExistingDirectory(self, "Choose folder", self.text())
        if p:
            self.edit.setText(str(Path(p)))

    def text(self):
        return self.edit.text().strip().rstrip("\\/")


class Section(QFrame):
    def __init__(self, name):
        super().__init__()
        self.setProperty("role", "card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(20, 18, 20, 18)
        self.lay.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(title(name, 17))
        head.addStretch()
        self.status = label("")
        head.addWidget(self.status)
        self.lay.addLayout(head)

    def set_status(self, text, kind):
        color = {"ok": theme.OK, "wait": theme.WAIT, "bad": theme.BAD}.get(kind, theme.MUTED)
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 600;")
        self.setProperty("active", "true" if kind in ("wait", "bad") else "false")
        restyle(self)
        return kind == "ok"


class SetupPage(QWidget):
    finished = Signal()
    busy = Signal(str, str)      # title, detail: the window shows its loading overlay
    idle = Signal()
    language_changed = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg, self.blenders, self.jobs = cfg, [], []
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        aside = QWidget()
        aside.setObjectName("detail")
        aside.setAttribute(Qt.WA_StyledBackground, True)
        aside.setStyleSheet(f"#detail {{ background: {theme.SIDE}; border-right: 1px solid {theme.LINE}; border-left: 0; }}")
        aside.setFixedWidth(340)
        al = QVBoxLayout(aside)
        al.setContentsMargins(36, 40, 36, 40)
        al.setSpacing(18)
        logo = label("")
        logo.setPixmap(logo_pixmap(64))
        al.addWidget(logo)
        self.heading = title("Let's get you set up", 28)
        al.addWidget(self.heading)
        self.intro = label("Point the launcher at your game and tools once. Everything else, "
                           "including the Blender add-on, is installed for you.", "body", wrap=True)
        al.addWidget(self.intro)
        al.addSpacing(8)
        self.step_rows = []
        for i, s in enumerate(STEPS, 1):
            l = label(f"{i}   {s}")
            self.step_rows.append(l)
            al.addWidget(l)
        al.addStretch()
        outer.addWidget(aside)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        main = QWidget()
        ml = QVBoxLayout(main)
        ml.setContentsMargins(44, 36, 44, 32)
        ml.setSpacing(16)

        self.game = Section("Call of Duty HQ folder")
        self.game_path = PathRow(cfg.game_dir)
        self.game.lay.addWidget(self.game_path)
        self.game_note = label("", "muted")
        self.game.lay.addWidget(self.game_note)
        ml.addWidget(self.game)

        self.cord = Section("Cordycep")
        self.cord_path = PathRow(cfg.cordycep_dir)
        self.dump_btn = button("Dump again")
        self.dump_btn.setToolTip("Close the game and Steam first, and go offline.")
        self.dump_btn.clicked.connect(self.dump)
        self.cord_path.extra.addWidget(self.dump_btn)
        self.cord.lay.addWidget(self.cord_path)
        self.cord.lay.addWidget(label("Tip: close Steam and go offline before dumping. The launcher loads the "
                                      "common files for you on start.", "muted", wrap=True))
        ml.addWidget(self.cord)

        self.sal = Section("Saluki")
        self.sal_path = PathRow(cfg.saluki_exe, "Saluki (Saluki.exe)")
        self.sal.lay.addWidget(self.sal_path)
        self.sal.lay.addWidget(label("Export folder the launcher watches", "muted"))
        default_exp = str(Path(cfg.saluki_exe).parent / "exported_files") if cfg.saluki_exe else ""
        self.exp_path = PathRow(cfg.export_dir or default_exp)
        self.sal.lay.addWidget(self.exp_path)
        self.sal.lay.addWidget(label("Recommended Saluki settings: Cast models, PNG images in material folders, "
                                     "material info on.", "muted", wrap=True))
        ml.addWidget(self.sal)

        self.bl = Section("Blender")
        self.bl_row = QHBoxLayout()
        self.bl_row.setSpacing(10)
        self.bl_group = QButtonGroup(self)
        self.bl.lay.addLayout(self.bl_row)
        self.bl_note = label("The Furious Auto Exporter add-on is installed into the selected Blender. "
                             "Other add-ons stay untouched.", "muted", wrap=True)
        self.bl.lay.addWidget(self.bl_note)
        ml.addWidget(self.bl)

        self.lang = Section("Language")
        self.lang_combo = QComboBox()
        for code, name in (("en", "English"), ("es", "Español")):
            self.lang_combo.addItem(icon("language", theme.TEXT2), name, code)
        from .. import i18n
        self.lang_combo.setCurrentIndex(1 if i18n.current() == "es" else 0)
        self.lang_combo.currentIndexChanged.connect(
            lambda _i: self.language_changed.emit(self.lang_combo.currentData()))
        self.lang.lay.addWidget(self.lang_combo)
        self.lang.lay.addWidget(label("The launcher restarts in the language you pick.", "muted"))
        ml.addWidget(self.lang)
        ml.addStretch()

        bottom = QHBoxLayout()
        bottom.addStretch()
        self.back = button("Back")
        self.back.clicked.connect(self.finished)
        self.finish = button("Install add-on and finish", "primary")
        self.finish.setMinimumWidth(260)
        self.finish.clicked.connect(self.install_and_finish)
        bottom.addWidget(self.back)
        bottom.addWidget(self.finish)
        ml.addLayout(bottom)
        scroll.setWidget(main)
        outer.addWidget(scroll, 1)

        for row in (self.game_path, self.cord_path, self.sal_path, self.exp_path):
            row.changed.connect(self.validate)
        self._sal_last = self.sal_path.text()
        self.sal_path.changed.connect(self._saluki_changed)
        self.bl.set_status("Looking for Blender...", "wait")
        self.run(lambda job: blender.find_blenders(), self.got_blenders)
        self.run(lambda job: discover.find_all(self.cfg), self.got_found, lambda _m: None)
        self.validate()

    def _saluki_changed(self):
        """The export folder follows Saluki while it is the default one next to Saluki.exe."""
        old_default = str(Path(self._sal_last).parent / "exported_files") if self._sal_last else ""
        exp = self.exp_path.text()
        if not exp or exp == old_default.rstrip("\\/") or not Path(exp).is_absolute():
            self.exp_path.edit.setText(str(Path(self.sal_path.text()).parent / "exported_files"))
        self._sal_last = self.sal_path.text()

    def got_found(self, found):
        """Fills in the game, Cordycep and Saluki found on this PC (only where the path was missing)."""
        for key, row in (("game_dir", self.game_path), ("saluki_exe", self.sal_path), ("cordycep_dir", self.cord_path)):
            if found.get(key):
                row.edit.setText(found[key])
        self.validate()

    # -- jobs ----------------------------------------------------------------
    def run(self, fn, on_done, on_fail=None):
        job = Job(fn, self)
        job.done.connect(on_done)
        job.failed.connect(on_fail or (lambda msg: self.bl_note.setText(msg)))
        job.finished.connect(lambda: self.jobs.remove(job))
        self.jobs.append(job)
        job.start()

    def got_blenders(self, found):
        self.blenders = found
        while self.bl_row.count():
            it = self.bl_row.takeAt(0)
            it.widget() and it.widget().deleteLater()
        pick = self.cfg.blender_exe
        usable = [exe for exe, v in found if v[:2] >= blender.MIN_VERSION]
        if pick not in usable:
            pick = usable[0] if usable else ""
        for exe, v in found:
            ok = v[:2] >= blender.MIN_VERSION
            b = button(".".join(map(str, v)) + ("" if ok else "\nToo old"), "chip", checkable=True)
            b.setMinimumHeight(56)
            b.setStyleSheet("border-radius: 10px;")
            b.setToolTip(exe)
            b.setEnabled(ok)
            b.setProperty("exe", exe)
            b.setChecked(exe == pick)
            self.bl_group.addButton(b)
            self.bl_row.addWidget(b, 1)
        self.validate()

    def dump(self):
        exe = Path(self.game_path.text()) / "cod.exe"
        self.cord.set_status("Dumping, keep the game closed...", "wait")
        self.dump_btn.setEnabled(False)
        self.busy.emit("Dumping the game", "Keep Call of Duty and Steam closed. This can take a few minutes.")

        def done(_):
            self.idle.emit()
            self.dump_btn.setEnabled(True)
            self.cord.set_status("Dump finished", "ok")

        def fail(msg):
            self.idle.emit()
            self.dump_btn.setEnabled(True)
            self.cord.set_status("Dump failed: " + msg[:60], "bad")
        self.run(lambda job: CordycepSession(self.cord_path.text()).dump(exe), done, fail)

    # -- state -----------------------------------------------------------------
    def selected_blender(self):
        b = self.bl_group.checkedButton()
        return b.property("exe") if b else ""

    def set_mode(self, first_run):
        """First run: a guided setup. Later: the same page as Settings, green where all is ready."""
        if first_run:
            return
        self.heading.setText("Settings")
        self.intro.setText("Your game and tools. A green step is ready; a red one needs a look.")
        self.finish.setText("Save and update the add-on")

    def validate(self):
        g = Path(self.game_path.text())
        parts = [n for n, d in (("Multiplayer (cod26)", "cod26"), ("Campaign (sp26)", "sp26")) if (g / d).is_dir()]
        ok = [self.game.set_status("Found" if parts else "Not a Call of Duty HQ folder", "ok" if parts else "bad")]
        self.game_note.setText((" and ".join(parts) + " detected.") if parts else "Pick the folder that has cod.exe.")
        cexe = Path(self.cord_path.text()) / "Cordycep.CLI.exe"
        ok.append(self.cord.set_status("Ready" if cexe.is_file() else "Cordycep.CLI.exe not found",
                                       "ok" if cexe.is_file() else "bad"))
        sexe = Path(self.sal_path.text())
        sal_ok = sexe.is_file() and sexe.suffix.lower() == ".exe"
        exp = Path(self.exp_path.text())
        exp_ok = exp.is_dir() or (exp.name.lower() == "exported_files" and exp.parent.is_dir())  # made on finish
        ok.append(self.sal.set_status("Ready" if sal_ok and exp_ok else
                                      "Saluki.exe not found" if not sal_ok else "Check the export folder",
                                      "ok" if sal_ok and exp_ok else "bad" if not sal_ok else "wait"))
        if self.blenders or not any(j.isRunning() for j in self.jobs):
            has = bool(self.selected_blender())
            ok.append(self.bl.set_status(f"{len(self.blenders)} versions found" if has else
                                         "No Blender 4.2 or newer found", "ok" if has else "bad"))
        else:
            ok.append(False)
        for i, (row, good) in enumerate(zip(self.step_rows, ok)):
            row.setStyleSheet(f"color: {theme.OK if good else theme.TEXT2}; font-size: 14px;")
        self.finish.setEnabled(all(ok[:3]))
        return ok

    def apply(self):
        c = self.cfg
        c.game_dir, c.cordycep_dir, c.saluki_exe = self.game_path.text(), self.cord_path.text(), self.sal_path.text()
        exp = self.exp_path.text()
        c.export_dir = "" if Path(exp) == Path(c.saluki_exe).parent / "exported_files" else exp
        c.blender_exe = self.selected_blender() or c.blender_exe
        c.save()

    def install_and_finish(self):
        self.apply()
        try:
            self.cfg.saluki_export_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        exe = self.selected_blender()
        if not exe:
            self.finished.emit()
            return
        self.finish.setEnabled(False)
        self.finish.setText("Installing add-on...")
        self.busy.emit("Installing the Blender add-on", "Furious Auto Exporter is being added to Blender. "
                       "Your other add-ons stay untouched.")

        def done(res):
            self.idle.emit()
            ok, out = res
            self.finish.setEnabled(True)
            self.finish.setText("Install add-on and finish")
            if ok:
                self.bl.set_status("Add-on installed", "ok")
                self.finished.emit()
            else:
                self.bl.set_status("Install failed", "bad")
                self.bl_note.setText(out[-400:])
        def fail(msg):
            self.idle.emit()
            self.finish.setEnabled(True)
            self.finish.setText("Install add-on and finish")
            self.bl_note.setText(msg)
        self.run(lambda job: blender.install_addon(exe), done, fail)
