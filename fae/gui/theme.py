"""Colors, fonts and the Qt style sheet (matches the approved design)."""
import sys
from pathlib import Path
from PySide6.QtGui import QFontDatabase, QFont

GROUND, SIDE, CARD, PANEL, LINE, LINE2 = "#0E0F12", "#121418", "#16181D", "#1E2127", "#22252B", "#2E333B"
TEXT, TEXT2, MUTED = "#F5F5F4", "#C4C8CF", "#9BA1AB"
EMBER, EMBER_TEXT, EMBER_DARK = "#FF5A1F", "#FF7A45", "#2A1A12"
OK, WAIT, BAD = "#3DDC97", "#FFB020", "#FF4D4D"


def root() -> Path:
    """Project root (or PyInstaller's unpack folder)."""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if base else Path(__file__).resolve().parents[2]


def asset(*parts) -> str:
    return str(root().joinpath("assets", *parts))


def load_fonts():
    for name in ("SpaceGrotesk-500", "SpaceGrotesk-700", "Inter-400", "Inter-500", "Inter-600", "Inter-700"):
        QFontDatabase.addApplicationFont(asset("fonts", name + ".ttf"))


def title_font(size, weight=QFont.Bold):
    f = QFont("Space Grotesk")
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


QSS = f"""
* {{ font-family: "Inter"; font-size: 13px; color: {TEXT}; }}
QMainWindow, #ground {{ background: {GROUND}; }}
#header {{ background: {GROUND}; border-bottom: 1px solid {LINE}; }}
#sidebar {{ background: {GROUND}; border-right: 1px solid {LINE}; }}
#detail {{ background: {SIDE}; border-left: 1px solid {LINE}; }}
QLabel {{ background: transparent; }}
QLabel[role="lbl"] {{ color: {MUTED}; font-size: 11px; font-weight: 600; letter-spacing: 1.3px; }}
QLabel[role="muted"] {{ color: {MUTED}; font-size: 12px; }}
QLabel[role="body"] {{ color: {TEXT2}; font-size: 13px; }}
QLabel[role="mono"] {{ color: {MUTED}; font-family: "Consolas", "Cascadia Mono", monospace; font-size: 12px; }}
QPushButton {{ background: transparent; border: 1px solid {LINE2}; border-radius: 10px; padding: 0 16px; min-height: 40px; color: {TEXT}; }}
QPushButton:hover {{ border-color: #4A505A; background: {PANEL}; }}
QPushButton:disabled {{ color: #6A707A; border-color: {LINE}; }}
QPushButton[kind="primary"] {{ border: 0; color: {GROUND}; font-family: "Space Grotesk"; font-size: 15px; font-weight: 700;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FF7A35, stop:1 #F04A12); min-height: 50px; border-radius: 12px; }}
QPushButton[kind="primary"]:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FF8A4A, stop:1 #FF5A1F); }}
QPushButton[kind="primary"]:disabled {{ background: #3A2A22; color: #8A7A70; }}
QPushButton[kind="card"] {{ min-height: 172px; max-height: 172px; border: 0; padding: 0; background: transparent; }}
QPushButton[kind="nav"] {{ border: 0; text-align: left; padding: 0 14px; min-height: 44px; color: {TEXT2}; font-weight: 500; font-size: 14px; }}
QPushButton[kind="nav"]:hover {{ background: {CARD}; }}
QPushButton[kind="nav"]:checked {{ background: {PANEL}; color: {TEXT}; }}
QPushButton[kind="chip"] {{ min-height: 32px; border-radius: 16px; padding: 0 14px; color: {TEXT2}; }}
QPushButton[kind="chip"]:checked {{ border-color: {EMBER}; background: {EMBER_DARK}; color: {EMBER_TEXT}; }}
QPushButton[kind="donate"] {{ border-color: {EMBER}; color: {EMBER_TEXT}; font-weight: 600; }}
QPushButton[kind="link"] {{ border: 0; color: {EMBER_TEXT}; min-height: 24px; padding: 0; }}
QPushButton[kind="pill"] {{ border: 0; border-radius: 14px; background: {PANEL}; min-height: 28px; padding: 0 12px; color: {TEXT2}; font-size: 12px; }}
QPushButton[kind="pill"]:hover {{ background: #272B32; }}
QLineEdit {{ background: {CARD}; border: 1px solid {LINE2}; border-radius: 12px; padding: 0 14px; min-height: 46px; font-size: 14px; selection-background-color: {EMBER}; }}
QLineEdit:focus {{ border-color: {EMBER}; }}
QLineEdit[kind="path"] {{ background: {GROUND}; border-radius: 10px; min-height: 42px; font-family: "Consolas", monospace; font-size: 12px; color: {TEXT2}; }}
QComboBox {{ background: {CARD}; border: 1px solid {LINE2}; border-radius: 10px; padding: 0 12px; min-height: 40px; }}
QComboBox:hover {{ border-color: #4A505A; }}
QComboBox::drop-down {{ border: 0; width: 26px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 1px solid {LINE2}; selection-background-color: {EMBER_DARK}; selection-color: {EMBER_TEXT}; outline: 0; padding: 4px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {LINE2}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QFrame[role="card"] {{ background: {CARD}; border: 1px solid #262A31; border-radius: 14px; }}
QFrame[role="card"][active="true"] {{ border-color: {EMBER}; }}
QPlainTextEdit {{ background: {GROUND}; border: 1px solid {LINE}; border-radius: 10px; font-family: "Consolas", monospace; font-size: 11px; color: {MUTED}; }}
QProgressBar {{ background: {PANEL}; border: 0; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {EMBER}; border-radius: 3px; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE2}; padding: 6px; }}
"""

QSS += f"""
QDialog {{ background: {GROUND}; color: {TEXT}; }}
QListWidget {{ background: {CARD}; border: 1px solid {LINE2}; border-radius: 8px; color: {TEXT}; padding: 4px; }}
QListWidget::item {{ padding: 4px; }}
QSlider::groove:horizontal {{ height: 4px; background: {LINE2}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {EMBER}; width: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::sub-page:horizontal {{ background: {EMBER_DARK}; border-radius: 2px; }}
"""
