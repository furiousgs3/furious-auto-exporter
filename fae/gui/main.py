"""Main window: header with status, sidebar, Weapons and Setup screens."""
import os, re, sys
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QUrl, QTimer
from PySide6.QtGui import QPixmap, QIcon, QDesktopServices, QShortcut, QKeySequence
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
                               QButtonGroup, QLabel, QMenu)
from . import theme
from .widgets import StatusPill, button, label, logo_pixmap, icon, app_icon, FadeStack
from .weapons import WeaponsPage, DetailPanel
from .maps import MapsPage
from .setup import SetupPage
from .camos import CamosPage
from .characters import CharactersPage, skin_picture
from .exports import ExportsPage
from .studio import StudioPage
from .palette import Palette, Entry
from .characters import skin_label
from .busy import BusyOverlay
from .workers import Job, CordycepJob, LinkWatcher, ExportWatcher, export_flow, character_flow, auto_flow
from ..config import Config
from ..names import NameDB
from .. import thumbs, blender, history, camolib, link, updater, studio, i18n, organize
from ..names import BUNDLED
from ..autodetect import skin_label as skin_label_auto

from .. import __version__ as VERSION
DONATE_URL = "https://paypal.me/FuriousGS"
GUIDE_URL = "https://github.com/furiousgs3/furious-auto-exporter/blob/main/GUIDE.md"
COLORS = {"ok": theme.OK, "wait": theme.WAIT, "bad": theme.BAD, "off": theme.MUTED}


def dark_title_bar(win):
    if sys.platform != "win32":
        return
    try:
        import ctypes
        v = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(int(win.winId()), 20, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:
        pass
    native_icon(win)


def native_icon(win):
    """Gives the window the exe's own icon (all sizes) through Windows itself, so the taskbar and
    Alt+Tab show the logo too, not only the title bar."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    try:
        import ctypes
        big, small = ctypes.c_void_p(), ctypes.c_void_p()
        if ctypes.windll.shell32.ExtractIconExW(sys.executable, 0, ctypes.byref(big), ctypes.byref(small), 1):
            hwnd = int(win.winId())
            ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, big)      # WM_SETICON, ICON_BIG
            ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, small)    # ICON_SMALL
    except Exception:
        pass


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = Config.load()
        self.first_run = not Config.exists()
        self.cordycep, self.job, self.weapon = None, None, None
        self.setWindowTitle("Furious Auto Exporter")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        root = QWidget()
        root.setObjectName("ground")
        rl = QVBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self._header())
        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self._sidebar())
        self.stack = FadeStack()
        body.addWidget(self.stack, 1)
        rl.addLayout(body, 1)
        self.setCentralWidget(root)
        self.palette = Palette(root, self.palette_entries)
        self.palette.chosen.connect(self.open_key)
        QShortcut(QKeySequence("Ctrl+K"), self, self.palette.open)
        QShortcut(QKeySequence("Ctrl+F"), self, self.palette.open)
        self.overlay = BusyOverlay(root)
        self.overlay.cancel_clicked.connect(self.cancel_job)

        # Weapons screen = list + detail panel
        self.weapons = WeaponsPage(NameDB())
        self.detail = DetailPanel()
        wpage = QWidget()
        wl = QHBoxLayout(wpage)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)
        wl.addWidget(self.weapons, 1)
        wl.addWidget(self.detail)
        self.stack.addWidget(wpage)
        self.weapons.selected.connect(self.pick_weapon)
        self.detail.export_clicked.connect(self.export)
        self.detail.queue_clicked.connect(self.queue_weapon)
        self.detail.starred.connect(self.weapons.refresh_cards)
        self.detail.set_camos(self.cfg.saluki_export_dir / "camos")
        self.detail.set_step(0, loaded=False)
        self.load_pictures()
        self.update_addon()

        self.camos = CamosPage()
        self.stack.addWidget(self.camos)
        self.camos.use_camo.connect(self.use_camo)
        self.camos.open_folder.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.cfg.saluki_export_dir / "camos"))))
        self._camos_loaded = False

        self.characters = CharactersPage()
        self.stack.addWidget(self.characters)
        self.characters.export_clicked.connect(self.export_character)
        self.characters.queue_clicked.connect(self.queue_character)

        self.exports = ExportsPage(self.export_picture)
        self.stack.addWidget(self.exports)
        self.exports.reopen.connect(self.reopen_export)
        self.exports.view3d.connect(self.show_3d)

        self.maps = MapsPage()
        self.stack.addWidget(self.maps)
        self.maps.build_clicked.connect(self.map_build)
        self.maps.open_clicked.connect(self.map_open)
        self.maps.folder_clicked.connect(lambda m, size: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self._map_blend(m).parent))))
        self._maps_loaded = False

        self.studio = StudioPage(self.cfg)
        self.stack.addWidget(self.studio)
        self.studio.build_clicked.connect(self.studio_build)
        self.studio.render_clicked.connect(self.studio_render)
        self.studio.series_clicked.connect(self.studio_series)
        self.studio.share_clicked.connect(self.share_discord)
        self.studio.weapon_files_wanted.connect(self.load_weapon_files)

        self.setup = None
        self.link = LinkWatcher(self)
        self.link.changed.connect(self.link_changed)
        self.link.start()
        self.watcher = ExportWatcher(self.cfg.saluki_export_dir, self)
        self.watcher.batch.connect(self.exported_by_hand)
        self.watcher.start()
        self._auto_job = None
        if self.first_run:
            self.open_setup()
        else:
            self.weapons.select_first()
            self.load_game()
        QTimer.singleShot(4000, self.check_updates)

    # -- layout pieces ------------------------------------------------------------
    def _header(self):
        h = QWidget()
        h.setObjectName("header")
        h.setAttribute(Qt.WA_StyledBackground, True)
        h.setFixedHeight(56)
        l = QHBoxLayout(h)
        l.setContentsMargins(20, 0, 20, 0)
        l.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(28))
        l.addWidget(logo)
        word = QLabel(f'<span style="font-family:\'Space Grotesk\'; font-weight:700; font-size:16px;">FURIOUS</span>'
                      f'&nbsp;<span style="font-family:\'Space Grotesk\'; font-size:12px; color:{theme.EMBER_TEXT}; '
                      f'letter-spacing:2px;">AUTO EXPORTER</span>')
        l.addWidget(word)
        l.addStretch()
        find = button("  Search everything      Ctrl+K", "pill", "search")
        find.setToolTip("Weapons, operators, skins and camos in one search")
        find.clicked.connect(lambda: self.palette.open())
        l.addWidget(find)
        l.addSpacing(6)
        self.queue, self._queue_running, self._queue_total = [], False, 0
        self.pill_queue = StatusPill("Queue")
        self.pill_queue.setToolTip("Exports lined up: click to start them or edit the list")
        self.pill_queue.clicked.connect(self.queue_menu)
        self.pill_queue.hide()
        l.addWidget(self.pill_queue)
        self.pill_game = StatusPill("Game files not loaded")
        self.pill_game.setToolTip("Click to load (or reload) the game files with Cordycep")
        self.pill_game.clicked.connect(self.load_game)
        self.pill_saluki = StatusPill("Saluki · idle")
        self.pill_saluki.clicked.connect(self.open_exports)
        self.pill_saluki.setToolTip("Open the export folder")
        self.pill_blender = StatusPill("Blender · not linked")
        self.pill_blender.setToolTip("Open Blender with the Furious Auto Exporter add-on to link it")
        self.pill_auto = StatusPill("")
        self.pill_auto.setToolTip("When on, whatever you export in Saluki yourself is picked up: weapon parts "
                                  "are merged and models go straight to Blender")
        self.pill_auto.clicked.connect(self.toggle_auto)
        self._show_auto()
        for p in (self.pill_game, self.pill_saluki, self.pill_auto, self.pill_blender):
            l.addWidget(p)
        return h

    def switch_language(self, lang):
        self.cfg.language = lang
        self.cfg.save()
        from PySide6.QtCore import QProcess
        args = sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv
        QProcess.startDetached(sys.executable, args)
        self.close()

    def _show_auto(self):
        self.pill_auto.set("Auto-send · on" if self.cfg.auto_send else "Auto-send · off",
                           theme.OK if self.cfg.auto_send else theme.MUTED)

    def toggle_auto(self):
        self.cfg.auto_send = not self.cfg.auto_send
        self.cfg.save()
        self._show_auto()

    def exported_by_hand(self, files):
        """New .cast files that Saluki wrote outside a launcher export."""
        if self.job is not None or (self._auto_job is not None and self._auto_job.isRunning()):
            return
        names = NameDB()

        def work(job):
            return auto_flow(job, self.cfg, files, names)
        self._auto_job = Job(work, self)
        self._auto_job.message.connect(lambda t: self.pill_saluki.set("Saluki · " + t, theme.WAIT))
        self._auto_job.done.connect(self._auto_done)
        self._auto_job.failed.connect(lambda m: self.pill_saluki.set("Saluki · could not use the export", theme.BAD))
        self._auto_job.start()

    def _auto_done(self, res):
        bits = [w["weapon"].get("name") or w["codename"] for w in res["weapons"]]
        bits += [skin_label_auto(s) for s in res["characters"]]
        if res["animations"]:
            bits.append(f"{res['animations']} animation{'s' if res['animations'] != 1 else ''}")
            self.studio.refresh()
        if not bits:
            return
        sent = f", {res['sent']} sent to Blender" if res["sent"] else ""
        self.pill_saluki.set("Saluki · got " + ", ".join(bits)[:60] + sent, theme.OK)
        for w in res["weapons"]:
            if w["weapon"]:
                self.render_picture(w["weapon"], w["path"])
        self.exports.load()

    def _sidebar(self):
        s = QWidget()
        s.setObjectName("sidebar")
        s.setAttribute(Qt.WA_StyledBackground, True)
        s.setFixedWidth(220)
        l = QVBoxLayout(s)
        l.setContentsMargins(12, 16, 12, 16)
        l.setSpacing(4)
        self.nav = QButtonGroup(self)
        self.nav_buttons = {}
        # what you export, then what you make with it; Settings sits apart at the bottom
        for key, text in (("weapons", "Weapons"), ("characters", "Characters"), ("camos", "Camos"),
                          ("maps", "Maps"), (None, "CREATE"), ("studio", "Studio"), ("exports", "Exports")):
            if key is None:
                l.addSpacing(10)
                h = label(text, "lbl")
                h.setContentsMargins(12, 0, 0, 4)
                l.addWidget(h)
                continue
            b = button(text, "nav", key, checkable=True)
            self.nav.addButton(b)
            self.nav_buttons[key] = b
            l.addWidget(b)
        settings_btn = button("Settings", "nav", "settings", checkable=True)
        self.nav.addButton(settings_btn)
        self.nav_buttons["settings"] = settings_btn
        self.nav_buttons["weapons"].setChecked(True)
        for key, b in self.nav_buttons.items():
            b.toggled.connect(lambda on, key=key, b=b: b.setIcon(icon(key, theme.EMBER if on else theme.TEXT2)))
        self.nav_buttons["weapons"].setIcon(icon("weapons", theme.EMBER))
        self.nav_buttons["weapons"].clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.nav_buttons["characters"].clicked.connect(lambda: self.stack.setCurrentWidget(self.characters))
        self.nav_buttons["camos"].clicked.connect(self.open_camos)
        self.nav_buttons["settings"].clicked.connect(self.open_setup)
        self.nav_buttons["exports"].clicked.connect(self.open_library)
        self.nav_buttons["studio"].clicked.connect(self.open_studio)
        self.nav_buttons["maps"].clicked.connect(self.open_maps)
        # Ctrl+1..6 go to the screens in sidebar order, Ctrl+, to Settings
        for i, key in enumerate(("weapons", "characters", "camos", "maps", "studio", "exports"), 1):
            b = self.nav_buttons[key]
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, b.click)
            b.setToolTip(f"Ctrl+{i}")
        QShortcut(QKeySequence("Ctrl+,"), self, self.nav_buttons["settings"].click)
        self.nav_buttons["settings"].setToolTip("Ctrl+,")
        l.addStretch()
        guide = button("Quick guide", "nav", "guide")
        guide.setToolTip("How to export weapons and skins and make first-person renders")
        guide.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GUIDE_URL)))
        l.addWidget(guide)
        l.addWidget(settings_btn)
        if DONATE_URL:
            d = button("Support the project", "donate")
            d.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(DONATE_URL)))
            l.addWidget(d)
        self.update_btn = button("Update available", "primary")
        self.update_btn.hide()
        self.update_btn.clicked.connect(self.install_update)
        l.addWidget(self.update_btn)
        v = label(f"v{VERSION} · free and open source", "muted")
        v.setAlignment(Qt.AlignCenter)
        l.addWidget(v)
        return s

    # -- screens ------------------------------------------------------------------------
    def open_studio(self):
        self.nav_buttons["studio"].setChecked(True)
        self.studio.refresh()
        self.stack.setCurrentWidget(self.studio)

    # -- maps ------------------------------------------------------------------------------------
    def _map_blend(self, m, size=None):
        from .. import maps
        return maps.blend_path(self.cfg, m["code"])

    def open_maps(self):
        self.nav_buttons["maps"].setChecked(True)
        self.stack.setCurrentWidget(self.maps)
        if not self._maps_loaded:
            from .. import maps
            found = [dict(code=i.code, name=i.name, big=i.big, size_mb=i.size_mb)
                     for i in maps.list_maps(self.cfg.game_dir)]
            thumb = lambda m: maps.thumb_path(self.cfg, m["code"])
            self.maps.set_maps(found, lambda m, size: self._map_blend(m).is_file(),
                               lambda m: thumb(m) if thumb(m).is_file() else None)
            self._maps_loaded = True
            missing = [(code, blend, maps.thumb_path(self.cfg, code)) for code, _n, blend in maps.exported_maps(self.cfg)
                       if not maps.thumb_path(self.cfg, code).is_file()]
            exe = maps.pick_blender(self.cfg) if missing else None
            if exe:
                from .maps import ThumbThread
                self._thumbs = ThumbThread(exe, missing, self)
                self._thumbs.done.connect(self.maps.thumb_ready)
                self._thumbs.start()

    def map_build(self, m, size):
        if self.job:
            return
        from .. import maps
        exe = maps.pick_blender(self.cfg)
        if not exe:
            self.maps.state.setText("Maps need Blender 5 or later. Install it and pick it in Settings.")
            return
        self.overlay.start(f"Exporting {m['name']}", "GrayWolf reads the map from the game files. "
                           "The first time it reads the whole game, which takes a few minutes.")

        def work(job):
            if maps.find_graywolf(self.cfg) is None:
                maps.install_graywolf(on_line=job.say)
            blend = maps.build(self.cfg, m["code"], size, on_line=job.say, should_stop=lambda: job.cancelled)
            maps.open_map(exe, blend)
            return str(blend)
        self.job = Job(work, self)
        self.job.message.connect(self.overlay.set_status)
        self.job.done.connect(lambda path: (self.maps.mark_ready(m), self.maps.state.setText(
            "Opening Blender with " + Path(path).name), self._end_job()))
        self.job.failed.connect(lambda msg: (self.maps.state.setText("Could not export it: " + msg[-300:]),
                                             self._end_job()))
        self.job.start()

    def map_open(self, m, size):
        from .. import maps
        exe = maps.pick_blender(self.cfg)
        if not exe:
            self.maps.state.setText("Maps need Blender 5 or later. Install it and pick it in Settings.")
            return
        maps.open_map(exe, self._map_blend(m))
        self.maps.state.setText("Opening Blender...")

    def _blender_exe(self):
        return self.cfg.blender_exe or (blender.find_blenders() or [(None, None)])[0][0]

    def studio_build(self, msg):
        if self.job:
            return
        self.studio.log.clear()
        self.studio.set_busy(True)

        def work(job):
            if link.ping():
                job.say("Building the scene in your Blender...")
                reply = studio.send_to_blender(msg)
                if not reply.get("ok"):
                    raise RuntimeError(reply.get("error", "Blender could not build the scene"))
                moved = reply.get("settled", {}).get("le")
                return ("Scene ready in Blender: " + str(reply.get("bones", 0)) + " bones posed"
                        + (f", left hand moved {moved} cm off the handguard" if moved else ""))
            exe = self._blender_exe()
            if not exe:
                raise RuntimeError("No Blender found. Pick one in Settings.")
            studio.open_new_blender(exe, msg)
            return "Opening Blender with the scene..."
        self.job = Job(work, self)
        self.job.message.connect(self.studio.log.appendPlainText)
        self.job.done.connect(lambda text: (self.studio.log.appendPlainText(text), self._end_studio()))
        self.job.failed.connect(lambda m: (self.studio.log.appendPlainText("Failed: " + m), self._end_studio()))
        self.job.start()

    def studio_render(self, msg, out, video):
        if self.job:
            return
        self.studio.log.clear()
        self.studio.set_busy(True)
        what = "video" if video else "picture"
        self.overlay.start(f"Rendering the {what}", "Blender renders in the background; this can take a few minutes.",
                           cancellable=True)

        def work(job):
            exe = self._blender_exe()
            if not exe:
                raise RuntimeError("No Blender found. Pick one in Settings.")
            frames = {"n": 0}

            def line(text):
                p = studio.progress_of(text)
                if p is not None:
                    job.stepped.emit(int(p * 100), "")
                if text.startswith("Fra:") or "Saved:" in text:
                    if "Saved:" in text:
                        frames["n"] += 1
                        job.say(f"Frame {frames['n']} done" if video else "Saved")
            done = studio.render(exe, msg, out, video, on_line=line, should_stop=lambda: job.cancelled)
            return self._with_background(msg, done, video)
        self.job = Job(work, self)
        self.job.stepped.connect(lambda pct, _t: self.studio.bar.setValue(pct))
        self.job.message.connect(lambda t: ("\n" not in t and self.overlay.set_status(t),
                                            self.studio.log.appendPlainText(t[-400:])))
        self.job.done.connect(lambda path: (self.studio.render_done(path), self._end_studio()))
        self.job.failed.connect(lambda m: (self.studio.log.appendPlainText("Failed: " + m[-600:]), self._end_studio()))
        self.job.start()

    @staticmethod
    def _with_background(msg, path, video):
        if not msg.get("background") or video:
            return path
        from .. import compose
        return compose.over_background(path, msg["background"], dim=0.12)

    def share_discord(self, path, ask):
        from PySide6.QtWidgets import QInputDialog
        from .. import share
        hook = self.cfg.discord_webhook
        if ask or not share.valid_webhook(hook):
            text, ok = QInputDialog.getText(
                self, "Share to Discord",
                "Paste your channel's webhook link.\nIn Discord: channel settings > Integrations > Webhooks > "
                "New Webhook > Copy Webhook URL.", text=hook)
            if not ok:
                return
            if not share.valid_webhook(text):
                self.studio.log.appendPlainText("That is not a Discord webhook link.")
                return
            self.cfg.discord_webhook = text.strip()
            self.cfg.save()
            hook = self.cfg.discord_webhook
        self.studio.log.appendPlainText("Sending to Discord...")

        def work(job):
            share.post(hook, path, "Made with Furious Auto Exporter")
            return "Posted to Discord"
        j = Job(work, self)
        j.done.connect(self.studio.log.appendPlainText)
        j.failed.connect(lambda m: self.studio.log.appendPlainText("Discord: " + m))
        self._share_job = j
        j.start()

    def studio_series(self, jobs, video):
        if self.job:
            return
        self.studio.log.clear()
        self.studio.set_busy(True)
        total = len(jobs)
        self.overlay.start(f"Rendering a series of {total}", "One Blender renders them all in the background. "
                           "You can keep using your PC.", cancellable=True)

        def work(job):
            exe = self._blender_exe()
            if not exe:
                raise RuntimeError("No Blender found. Pick one in Settings.")
            state = {"i": 0}

            def line(text):
                if text.startswith("FAE-JOB "):
                    state["i"] = int(text.split()[1].split("/")[0])
                    job.say(f"Rendering {state['i']} of {total}: {Path(text.split(' ', 2)[2]).stem}")
                p = studio.progress_of(text)
                if p is not None:
                    job.stepped.emit(int(((state["i"] - 1 + p) / total) * 100), "")
                if text.startswith("FAE-FAIL "):
                    job.say("Skipped " + Path(text[9:].split(":")[0]).stem)
            done = studio.render_batch(exe, jobs, video, on_line=line, should_stop=lambda: job.cancelled)
            msgs = {o: m for m, o in jobs}
            return [self._with_background(msgs.get(d, {}), d, video) for d in done]
        self.job = Job(work, self)
        self.job.stepped.connect(lambda pct, _t: self.studio.bar.setValue(pct))
        self.job.message.connect(lambda t: (self.overlay.set_status(t), self.studio.log.appendPlainText(t)))
        self.job.done.connect(lambda paths: (self.studio.log.appendPlainText(f"{len(paths)} of {total} done"),
                                             paths and self.studio.render_done(paths[-1]), self._end_studio()))
        self.job.failed.connect(lambda m: (self.studio.log.appendPlainText("Failed: " + m[-600:]), self._end_studio()))
        self.job.start()

    def _end_studio(self):
        self.overlay.stop()
        self.job = None
        self.studio.set_busy(False)

    def open_setup(self):
        if self.setup is None:
            self.setup = SetupPage(self.cfg)
            self.setup.finished.connect(self.setup_done)
            self.setup.language_changed.connect(self.switch_language)
            self.setup.busy.connect(lambda t, d: self.overlay.start(t, d))
            self.setup.idle.connect(self.overlay.stop)
            self.stack.addWidget(self.setup)
        self.setup.back.setVisible(not self.first_run)
        self.setup.set_mode(self.first_run)
        self.nav_buttons["settings"].setChecked(True)
        self.stack.setCurrentWidget(self.setup)

    def setup_done(self):
        self.setup.apply()
        self.nav_buttons["weapons"].setChecked(True)
        self.stack.setCurrentIndex(0)
        self.detail.set_camos(self.cfg.saluki_export_dir / "camos")
        self.watcher.folder = self.cfg.saluki_export_dir
        self._camos_loaded = False
        if self.first_run:
            self.first_run = False
            self.weapons.select_first()
        if not (self.cordycep and self.cordycep.isRunning()):
            self.load_game()

    def open_camos(self):
        if not self._camos_loaded:
            self._camos_loaded = True
            self.camos.load(self.cfg.saluki_export_dir / "camos")
        self.stack.setCurrentWidget(self.camos)

    def use_camo(self, codename):
        self.detail.set_camos(self.cfg.saluki_export_dir / "camos")
        i = self.detail.camo.findData(codename)
        if i >= 0:
            self.detail.camo.setCurrentIndex(i)
        self.nav_buttons["weapons"].setChecked(True)
        self.stack.setCurrentIndex(0)

    # -- updates ---------------------------------------------------------------------------
    def check_updates(self):
        def work(job):
            return {"data": updater.update_data(BUNDLED), "release": updater.latest_release()}
        self._update_job = Job(work, self)
        self._update_job.done.connect(self._updates_found)
        self._update_job.start()

    def _updates_found(self, res):
        if res.get("data"):
            self.weapons.reload(NameDB())
            self.detail.add_log("A newer name list was downloaded and is in use now.")
        rel = res.get("release")
        if rel and updater.install_dir():
            self._release = rel
            self.update_btn.setText(f"Update to v{rel['version']}")
            self.update_btn.setToolTip(rel.get("notes", "")[:600])
            self.update_btn.show()

    def install_update(self):
        rel = getattr(self, "_release", None)
        if not rel or self.job:
            return
        self.overlay.start(f"Downloading v{rel['version']}", "The launcher restarts by itself when it is done.")

        def work(job):
            return str(updater.download_and_stage(rel["url"], lambda f: job.say(f"{int(f * 100)}%")))
        self.job = Job(work, self)
        self.job.message.connect(self.overlay.set_status)
        self.job.done.connect(self._apply_update)
        self.job.failed.connect(lambda msg: (self._end_job(), self.detail.add_log("Update failed: " + msg[-300:])))
        self.job.start()

    def _apply_update(self, new_dir):
        try:
            updater.apply_and_restart(new_dir)
        except Exception as e:
            self._end_job()
            self.detail.add_log(f"Update failed: {e}")
            return
        self.job = None
        self.close()

    # -- Ctrl+K ----------------------------------------------------------------------------
    def palette_entries(self):
        out = []
        for w in self.weapons.weapons:
            out.append(Entry("weapon", w["codename"], w["name"], w["class"], " ".join(w.get("aliases", [])),
                             picture=lambda c=w["codename"]: self.weapons.picture_of(c)))
        for c in self.characters.cards:
            op = c.op
            out.append(Entry("operator", op["codename"], op["name"], f"{len(op['skins'])} skins",
                             picture=lambda c=c: c.picture))
            for sk, info in op["skins"].items():
                def pic(sk=sk):
                    path = skin_picture(sk, small=True)
                    return QPixmap(path) if path else None
                out.append(Entry("skin", f"{op['codename']}/{sk}", skin_label(sk, info),
                                 op["name"] + (f" · {info['rarity']}" if info.get("rarity") else ""), sk, picture=pic))
        root = self.cfg.saluki_export_dir / "camos"
        for n in camolib.list_camos(root):
            def cpic(n=n):
                gi = camolib.game_icon(n)
                return QPixmap(gi) if gi else None
            out.append(Entry("camo", n, camolib.pretty(n), camolib.info(n).get("weapon", ""), picture=cpic))
        return out

    def open_key(self, key):
        kind, _, ident = key.partition(":")
        if kind == "weapon":
            card = next((c for c in self.weapons.cards if c.weapon["codename"] == ident), None)
            if card:
                self.nav_buttons["weapons"].setChecked(True)
                self.stack.setCurrentIndex(0)
                self.weapons.search.clear()
                card.setChecked(True)
                self.pick_weapon(card.weapon)
                self.weapons.show_card(card)
        elif kind in ("operator", "skin"):
            code, _, skin = ident.partition("/")
            card = next((c for c in self.characters.cards if c.op["codename"] == code), None)
            if card:
                self.nav_buttons["characters"].setChecked(True)
                self.stack.setCurrentWidget(self.characters)
                card.setChecked(True)
                self.characters.select(card.op)
                if skin:
                    self.characters.select_skin(skin)
        elif kind == "camo":
            self.nav_buttons["camos"].setChecked(True)
            self.open_camos()
            self.camos.search.setText(camolib.pretty(ident))
            card = next((c for c in self.camos.cards if c.codename == ident), None)
            if card:
                card.setChecked(True)
                self.camos.select(card)

    def open_library(self):
        names = {organize.safe_name(w.get("name") or w["codename"]).replace(" ", "_"): w for w in self.weapons.weapons}
        try:
            history.scan_merged(self.cfg.saluki_export_dir, names)
        except OSError:
            pass
        self.exports.load()
        self.stack.setCurrentWidget(self.exports)

    def load_weapon_files(self, codename):
        """Loads a weapon's fastfiles in the launcher's Cordycep (in the background) so Saluki shows
        its models and animations after Load Game."""
        cord = self.cordycep
        if not (cord and cord.isRunning()):
            self.studio.log.appendPlainText("Cordycep isn't running from the launcher. In your Cordycep "
                                            f"window type: loadwc *{codename.split('_', 1)[-1]}*")
            return
        import threading
        threading.Thread(target=lambda: cord.load_weapon(codename), daemon=True).start()

    def export_picture(self, entry):
        key = entry.get("picture_key") or entry.get("codename")
        if entry.get("kind") == "character":
            path = skin_picture(key, small=True)
            return QPixmap(path) if path else QPixmap()
        return self.weapons.picture_of(key)

    def reopen_export(self, entry):
        if self.job:
            return
        files, camo = entry.get("files", []), entry.get("camo") or None
        exe = self.cfg.blender_exe
        scale = blender.WEAPON_SCALE

        def work(job):
            if link.ping():
                for i, f in enumerate(files):
                    reply = link.send_model(f, camo if i == 0 else None, scale)
                    if not reply.get("ok"):
                        raise RuntimeError(reply.get("error", "Blender refused the model"))
                return "Sent to your open Blender"
            b = exe or (blender.find_blenders() or [(None, None)])[0][0]
            if not b:
                raise RuntimeError("No Blender found. Pick one in Settings.")
            blender.open_with_model(b, files, camo, scale)
            return "Opening Blender..."
        self.overlay.start("Opening " + entry.get("name", "") + " in Blender", "")
        self.job = Job(work, self)
        self.job.done.connect(lambda msg: (history.touch(entry["id"]), self.exports.sel.setText(msg), self._end_job()))
        self.job.failed.connect(lambda msg: (self.exports.sel.setText("Could not open it: " + msg[-200:]), self._end_job()))
        self.job.start()

    def show_3d(self, entry):
        from .view3d import View3D
        exe = self._blender_exe()
        dlg = View3D(entry.get("name", "3D view") + (f"  ·  {entry['camo_name']}" if entry.get("camo_name") else ""),
                     self)
        dlg.show()
        if not exe:
            dlg.failed("No Blender found. Pick one in Settings.")
            return
        cast, camo = entry["files"][0], entry.get("camo", "")

        def work(job):
            return str(thumbs.turntable(exe, cast, camo, on_frame=lambda d, t: job.stepped.emit(d, str(t)),
                                        should_stop=lambda: job.cancelled))
        j = Job(work, self)
        j.stepped.connect(lambda d, t: dlg.progress(d, t))
        j.done.connect(dlg.ready)
        j.failed.connect(dlg.failed)
        dlg.finished.connect(lambda _r: setattr(j, "cancelled", True))
        self._view_jobs = [x for x in getattr(self, "_view_jobs", []) if x.isRunning()] + [j]
        j.start()

    def open_exports(self):
        folder = self.cfg.saluki_export_dir / "merged"
        if not folder.is_dir():
            folder = self.cfg.saluki_export_dir
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # -- status ---------------------------------------------------------------------------
    def load_game(self):
        if self.cordycep and self.cordycep.isRunning():
            return
        self.cordycep = CordycepJob(self.cfg, self)
        self.cordycep.state.connect(self.game_state)
        self.cordycep.line.connect(self._cordycep_line)
        # No blocking overlay here: you can browse while the files load (exports wait for them).
        self.cordycep.start()

    def _cordycep_line(self, t):
        t = t.strip()
        if not t:
            return
        self.detail.add_log("cordycep> " + t)
        m = re.search(r"Loading: \S+ \((\d+)/(\d+)\)", t)
        if m and not getattr(self, "game_loaded", False):
            self.pill_game.set(f"Loading game files {m.group(1)}/{m.group(2)}", COLORS["wait"])
        if self.overlay.isVisible():
            self.overlay.set_status(t.split("]", 1)[-1].strip())

    def game_state(self, text, kind):
        self.pill_game.set(text, COLORS[kind])
        self.pill_game.setToolTip({
            "ok": "The game files are loaded: weapons and skins can be exported. Click to reload them.",
            "wait": "Cordycep is loading the game files. Exports wait until it finishes.",
        }.get(kind, "The game files are not loaded, so Saluki can't see the models. Click to load them "
                    "with Cordycep (check its folder in Settings if this keeps failing)."))
        self.game_loaded = kind == "ok"
        if kind != "wait" and not self.job:
            self.overlay.stop()
        if not self.job:
            self.detail.set_step(0, loaded=self.game_loaded)

    def link_changed(self, version):
        if version:
            self.pill_blender.set(f"Blender {version} · linked", theme.OK)
            self.pill_blender.setToolTip("Models go straight into this open Blender.")
        else:
            self.pill_blender.set("Blender · not linked", theme.MUTED)
            self.pill_blender.setToolTip("No Blender with the add-on is open: exports open a new Blender. "
                                         "Open Blender yourself to send models into it instead.")

    # -- export -----------------------------------------------------------------------------
    def pick_weapon(self, w):
        self.weapon = w
        try:
            from ..names import learn_parts
            if learn_parts(w, self.cfg.saluki_export_dir):
                self.detail.add_log("Found more parts of this weapon in your Saluki exports.")
        except OSError:
            pass
        self.detail.show_weapon(w, self.hero_picture(w["codename"]))

    def update_addon(self):
        exe = self.cfg.blender_exe

        def work(job):
            e = exe or (blender.find_blenders() or [(None, None)])[0][0]
            return blender.update_addon_if_old(e) if e else ""
        self._addon_job = Job(work, self)
        self._addon_job.done.connect(lambda msg: msg and self.detail.add_log(msg))
        self._addon_job.start()

    # -- weapon pictures ------------------------------------------------------------------
    def load_pictures(self):
        """Own renders right away, then the game icons found in the export folder."""
        for c in self.weapons.cards:
            own = thumbs.thumbs_dir() / f"{c.weapon['codename']}.png"
            if own.is_file():
                c.set_picture(str(own))
        export_dir = self.cfg.saluki_export_dir
        self._icons = Job(lambda job: thumbs.index_icons(export_dir), self)
        self._icons.done.connect(self._icons_found)
        self._icons.start()

    def _icons_found(self, found):
        self.characters.reload_pictures()
        self.detail.set_camos(self.cfg.saluki_export_dir / "camos")     # camo icons in the list
        if self._camos_loaded:
            self.camos.load(self.cfg.saluki_export_dir / "camos")
        self.fetch_wiki_pictures()
        for c in self.weapons.cards:
            if c.weapon["codename"] in found:     # the game's icon wins: same style for every weapon
                c.set_picture(found[c.weapon["codename"]])
        if self.weapon:
            self.detail.hero.set_picture(self.hero_picture(self.weapon["codename"]))

    def fetch_wiki_pictures(self):
        """Skins and blueprints without a game icon get their picture from the wiki (cached)."""
        items = {}
        for op in self.characters.cards:
            for key, info in op.op["skins"].items():
                if info.get("wiki_image") and not thumbs.icon(f"op_{key}", f"op_{key}_mid", f"op_{key}_sm"):
                    items[key] = (info["wiki_image"], True)
        for w in self.weapons.weapons:
            for v, nm in (w.get("blueprint_names") or {}).items():
                if nm.get("wiki_image") and not thumbs.icon(f"wpn_bp_{w['codename']}_{v}", f"wpn_color_bp_{w['codename']}_{v}"):
                    items[f"bp:{w['codename']}_{v}"] = (nm["wiki_image"], False)
        if not items:
            return

        def work(job):
            n = 0
            def got(_key):
                nonlocal n
                n += 1
                if n % 8 == 0:
                    job.say("refresh")
            thumbs.fetch_wiki(items, got, should_stop=lambda: getattr(self, "_closing", False))
            return n
        self._wiki_job = Job(work, self)
        self._wiki_job.message.connect(lambda _t: self.characters.reload_pictures())
        self._wiki_job.done.connect(lambda _n: (self.characters.reload_pictures(), self._refresh_weapon()))
        self._wiki_job.start()

    def _refresh_weapon(self):
        if self.weapon:
            self.detail.show_weapon(self.weapon, self.hero_picture(self.weapon["codename"]))

    def hero_picture(self, code):
        """The game's showcase render of the weapon if it was exported, else the card picture."""
        show = thumbs.icon(f"wpn_showcase_{code}")
        return QPixmap(show) if show else self.weapons.picture_of(code)

    def render_picture(self, w, cast_path):
        exe = self.cfg.blender_exe
        code = w["codename"]

        def work(job):
            nonlocal exe
            exe = exe or (blender.find_blenders() or [(None, None)])[0][0]
            if not exe:
                raise RuntimeError("no Blender")
            return thumbs.render(exe, cast_path, code)
        t = Job(work, self)
        t.done.connect(lambda path: self._picture_ready(code, path))
        t.failed.connect(lambda msg: self.detail.add_log("Could not render the weapon picture: " + msg[-200:]))
        self._thumb_jobs = [j for j in getattr(self, "_thumb_jobs", []) if j.isRunning()] + [t]
        t.start()

    def _picture_ready(self, code, path):
        if code in thumbs.game_icons():
            return
        card = self.weapons.set_picture(code, path)
        if self.weapon and self.weapon["codename"] == code and card:
            self.detail.hero.set_picture(card.picture)
        self.detail.add_log("Saved a picture of the weapon for its card.")

    # -- export queue --------------------------------------------------------------------
    def queue_weapon(self, chosen, camo, bp=""):
        w = self.weapon
        name = organize.weapon_label(w, bp)
        self.queue.append({"kind": "weapon", "weapon": w, "chosen": chosen, "camo": camo, "bp": bp,
                           "label": name + (" · " + camolib.pretty(camo) if camo else "")})
        self._queue_changed(f"Added {name} to the queue.")

    def queue_character(self, op):
        self.queue.append({"kind": "character", "op": op,
                           "label": op["name"] + (" · " + op["skin_name"] if op.get("skin_name") else "")})
        self._queue_changed(f"Added {op['name']} to the queue.")

    def _queue_changed(self, note=""):
        n = len(self.queue)
        self.pill_queue.setVisible(bool(n) or self._queue_running)
        if self._queue_running:
            done = self._queue_total - n
            self.pill_queue.set(f"Queue · {done} of {self._queue_total}", theme.WAIT)
        else:
            self.pill_queue.set(f"Queue · {n} ready", theme.EMBER)
        if note:
            self.detail.add_log(note)
            self.characters.log.appendPlainText(note)

    def queue_menu(self):
        m = QMenu(self)
        for i, item in enumerate(self.queue):
            sub = m.addMenu(f"{i + 1}.  {item['label']}")
            sub.addAction("Remove", lambda i=i: (self.queue.pop(i), self._queue_changed()))
        if self.queue:
            m.addSeparator()
            start = m.addAction(f"Start the queue ({len(self.queue)})", self.run_queue)
            start.setEnabled(not self.job and not self._queue_running)
            m.addAction("Clear the queue", lambda: (self.queue.clear(), self._queue_changed()))
        if self._queue_running:
            m.addAction("Stop after the current one", self.stop_queue)
        m.exec(self.pill_queue.mapToGlobal(self.pill_queue.rect().bottomLeft()))

    def run_queue(self):
        if self.job or not self.queue:
            return
        self._queue_running, self._queue_total = True, len(self.queue)
        self._queue_next()

    def stop_queue(self):
        self._queue_running = False
        self._queue_changed()

    def _queue_next(self):
        if not (self._queue_running and self.queue) or self.job:
            self._queue_running = False
            self._queue_changed()
            return
        item = self.queue.pop(0)
        self._queue_changed()
        if item["kind"] == "weapon":
            self.export(item["chosen"], item["camo"], True, item.get("bp", ""), weapon=item["weapon"])
        else:
            self.export_character(item["op"], True)

    def _queue_prefix(self):
        if not self._queue_running:
            return ""
        return f"{self._queue_total - len(self.queue)} of {self._queue_total}  ·  "

    def export(self, chosen, camo, send, bp="", weapon=None):
        if self.job:
            return
        w = self._export_weapon = weapon or self.weapon
        self._export_camo, self._export_bp = camo, bp
        self.detail.log.clear()
        if not getattr(self, "game_loaded", False):
            self.detail.add_log("Note: the game files are not loaded yet; Saluki needs them.")
        self.detail.set_busy(True)
        self.pill_saluki.set("Saluki · waiting for export", theme.WAIT)
        self.watcher.muted = True
        self.job = Job(lambda job: export_flow(job, self.cfg, w, chosen, camo, send, self.cfg.blender_exe, self.cordycep, bp), self)
        self.job.message.connect(self.detail.add_log)
        self.job.message.connect(lambda t: "\n" not in t and self.overlay.set_status(t))
        self.job.hinted.connect(self.overlay.set_detail)
        self.job.stepped.connect(lambda i, t: (self.detail.set_step(i), self.detail.add_log(t + "..."),
                                               self.overlay.set_title(t), self.overlay.set_detail("")))
        self.overlay.start(self._queue_prefix() + "Getting " + (w.get("name") or w["codename"]) + " ready", "",
                           cancellable=True)
        self.job.done.connect(self.export_done)
        self.job.failed.connect(self.export_failed)
        self.job.start()

    def export_character(self, op, send):
        if self.job:
            return
        self.characters.log.clear()
        self.characters.set_busy(True)
        self.pill_saluki.set("Saluki · waiting for export", theme.WAIT)
        self.watcher.muted = True
        self.job = Job(lambda job: character_flow(job, self.cfg, op, send, self.cfg.blender_exe, self.cordycep), self)
        self.job.message.connect(self.characters.log.appendPlainText)
        self.job.message.connect(lambda t: "\n" not in t and self.overlay.set_status(t))
        self.job.hinted.connect(self.overlay.set_detail)
        self.job.stepped.connect(lambda i, t: (self.overlay.set_title(t), self.overlay.set_detail("")))
        self.overlay.start(self._queue_prefix() + "Getting " + op["name"]
                           + (" · " + op["skin_name"] if op.get("skin_name") else "") + " ready", "", cancellable=True)
        self.job.done.connect(lambda res: (self.characters.log.appendPlainText("Done: " + res["path"]),
                                           history.add("character", op["name"], res.get("files") or [res["path"]],
                                                       op["codename"], op.get("skin_name", ""),
                                                       picture_key=op.get("skin", "")),
                                           self.render_skin(op, res.get("files") or [res["path"]]),
                                           self.pill_saluki.set("Saluki · exported", theme.OK), self._end_job()))
        self.job.failed.connect(lambda msg: (self.characters.log.appendPlainText("Failed: " + msg),
                                             self.pill_saluki.set("Saluki · export failed", theme.BAD),
                                             self._end_job()))
        self.job.start()

    def render_skin(self, op, casts):
        """Front picture of the exported skin for its tile (unless the game's icon is there)."""
        code, skin = op["codename"], op.get("skin")
        if not skin or thumbs.skin_icon(skin):
            return
        body = [c for c in casts if "_body_" in Path(c).name.lower() or "_head_" in Path(c).name.lower()] or casts
        exe = self.cfg.blender_exe

        def work(job):
            nonlocal exe
            exe = exe or (blender.find_blenders() or [(None, None)])[0][0]
            if not exe:
                raise RuntimeError("no Blender")
            return thumbs.render(exe, body, code, out=thumbs.char_thumb(skin), kind="character")
        t = Job(work, self)
        t.done.connect(lambda _p: self.characters.reload_pictures())
        t.failed.connect(lambda msg: self.characters.log.appendPlainText("Could not render the skin picture: " + msg[-200:]))
        self._thumb_jobs = [j for j in getattr(self, "_thumb_jobs", []) if j.isRunning()] + [t]
        t.start()

    def export_done(self, res):
        self.detail.add_log("Done: " + res["path"])
        w, camo = self._export_weapon, getattr(self, "_export_camo", "")
        history.add("weapon", organize.weapon_label(w, res.get("bp", "")), [res["path"]], w["codename"], w.get("class", ""),
                    camo, camo_name=camolib.pretty(camo) if camo else "")
        self.render_picture(self._export_weapon, res["path"])
        self.pill_saluki.set("Saluki · exported", theme.OK)
        self._end_job()

    def export_failed(self, msg):
        self.detail.add_log("Failed: " + msg)
        self.pill_saluki.set("Saluki · export failed", theme.BAD)
        self._end_job()

    def cancel_job(self):
        self._queue_running = False      # cancelling also stops the queue (what is left stays in it)
        if self.job:
            self.job.cancelled = True
            self.overlay.cancel.setEnabled(False)
            self.overlay.set_title("Cancelling...")

    def _end_job(self):
        self.overlay.stop()
        self.job = None
        self.watcher.muted = False
        self.detail.set_busy(False)
        self.characters.set_busy(False)
        if self._queue_running:
            QTimer.singleShot(600, self._queue_next)
        else:
            self._queue_changed()

    def closeEvent(self, e):
        self.link.requestInterruption()
        self.watcher.requestInterruption()
        self.watcher.wait(3000)
        self.camos.stop()
        if self.cordycep:
            self.cordycep.stop()
            self.cordycep.wait(15000)
        self.link.wait(2000)
        self._closing = True
        up = getattr(self, "_update_job", None)
        if up is not None and up.isRunning():
            up.wait(17000)           # two GitHub requests with an 8 s timeout each
        for j in [getattr(self, "_wiki_job", None), getattr(self, "_icons", None)] + getattr(self, "_thumb_jobs", []):
            if j is not None and j.isRunning():
                j.wait(3000)
        super().closeEvent(e)


def run():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Furious.AutoExporter")
        except Exception:
            pass
    app = QApplication.instance() or QApplication(sys.argv)
    cfg = Config.load()
    i18n.set_language(cfg.language or i18n.system_language())
    i18n.install(app)
    theme.load_fonts()
    app.setStyleSheet(theme.QSS)
    app.setWindowIcon(app_icon())
    w = MainWindow()
    w.show()
    dark_title_bar(w)
    return app.exec()
