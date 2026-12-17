"""Kuzmix AI — Windows edition.

Faithful desktop build of the Kuzmix AI app: Home, Chats, Chat, Tools and
Profile, a Material-3-style bottom bar, the same dark/orange design language,
the same offline knowledge core, and Text to Speech with a voice picker.

Native PySide6. No web view, no network.
"""

from __future__ import annotations

import faulthandler
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    QPointF, QProcess, QProcessEnvironment, QRectF, QSize, Qt, QThread, QTimer, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut,
)
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPlainTextEdit, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QStackedWidget, QVBoxLayout, QWidget,
)

from engine import Engine

try:
    from local_llm import LocalLLM
except Exception:  # pragma: no cover
    LocalLLM = None

try:
    from imagegen import (
        ImageGenWorker, discover_models, find_sd_cli, models_dir,
        recommend_text as sd_recommend_text,
    )
except Exception:  # pragma: no cover
    ImageGenWorker = None

try:
    from PySide6.QtTextToSpeech import QTextToSpeech
    TTS_AVAILABLE = True
except Exception:  # pragma: no cover
    TTS_AVAILABLE = False


APP_NAME = "Kuzmix AI"
APP_VERSION = "2.0.6"
APP_DIR = Path(os.environ.get("KUZMIX_APP_DIR", Path(os.environ.get("APPDATA", Path.home())) / "KuzmixAI"))
CHATS_FILE = APP_DIR / "chats.json"
MAX_VOICE_TEXT = 4000

# Material 3 style tokens (mirrors app/src/main/java/.../ui/theme)
DARK = dict(
    bg="#0A0A0F", surface="#14141C", elevated="#1C1C28", variant="#222230",
    border="#2A2A38", hairline="#1E1E29", text="#F5F6F8", secondary="#9CA3AF",
    tertiary="#6B7280", accent="#FF8C00", accent_dim="rgba(255,140,0,0.14)",
    on_accent="#0A0A0F", bubble="#171724", success="#34D399", danger="#F87171",
)
LIGHT = dict(
    bg="#F7F8FA", surface="#FFFFFF", elevated="#FFFFFF", variant="#EEF0F5",
    border="#E1E4EB", hairline="#EDEFF4", text="#101828", secondary="#4B5563",
    tertiary="#98A2B3", accent="#FF8C00", accent_dim="rgba(255,140,0,0.10)",
    on_accent="#FFFFFF", bubble="#F1F3F8", success="#059669", danger="#DC2626",
)

THEME: dict[str, str] = dict(DARK)


# ==========================================================================
# Icons — monoline, drawn (no emoji chrome anywhere)
# ==========================================================================

def _pen(color: str, w: float = 1.7) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def draw_icon(p: QPainter, kind: str, color: str, size: float = 22.0) -> None:
    p.setPen(_pen(color))
    p.setBrush(Qt.NoBrush)
    s, m = size, size * 0.5

    if kind == "home":
        path = QPainterPath()
        path.moveTo(3.0, 10.0)
        path.lineTo(m, 3.6)
        path.lineTo(s - 3.0, 10.0)
        p.drawPath(path)
        p.drawRoundedRect(QRectF(5.0, 10.0, s - 10.0, s - 13.0), 2.2, 2.2)
    elif kind == "chat":
        p.drawRoundedRect(QRectF(2.6, 4.0, s - 5.2, s - 9.0), 3.4, 3.4)
        path = QPainterPath()
        path.moveTo(7.4, s - 5.2)
        path.lineTo(7.4, s - 1.6)
        path.lineTo(11.6, s - 5.2)
        p.drawPath(path)
    elif kind == "tools":
        for dx, dy in ((2.8, 2.8), (11.4, 2.8), (2.8, 11.4), (11.4, 11.4)):
            p.drawRoundedRect(QRectF(dx, dy, 7.6, 7.6), 2.0, 2.0)
    elif kind == "profile":
        p.drawEllipse(QPointF(m, 7.6), 3.5, 3.5)
        path = QPainterPath()
        path.moveTo(4.4, s - 3.4)
        path.arcTo(QRectF(3.2, 12.0, s - 6.4, s - 5.0), 180, -180)
        p.drawPath(path)
    elif kind == "plus":
        p.drawLine(QPointF(m, 4.0), QPointF(m, s - 4.0))
        p.drawLine(QPointF(4.0, m), QPointF(s - 4.0, m))
    elif kind == "back":
        path = QPainterPath()
        path.moveTo(13.0, 4.0)
        path.lineTo(6.6, m)
        path.lineTo(13.0, s - 4.0)
        p.drawPath(path)
    elif kind == "speaker":
        path = QPainterPath()
        path.moveTo(4.0, 9.0)
        path.lineTo(7.4, 9.0)
        path.lineTo(11.6, 4.8)
        path.lineTo(11.6, s - 4.8)
        path.lineTo(7.4, s - 9.0)
        path.lineTo(4.0, s - 9.0)
        path.closeSubpath()
        p.drawPath(path)
        p.drawArc(QRectF(11.0, 7.0, 6.4, 8.0), -60 * 16, 120 * 16)
    elif kind == "search":
        p.drawEllipse(QPointF(9.6, 9.6), 5.4, 5.4)
        p.drawLine(QPointF(13.8, 13.8), QPointF(18.4, 18.4))
    elif kind == "image":
        p.drawRoundedRect(QRectF(3.0, 4.2, s - 6.0, s - 8.4), 2.6, 2.6)
        p.drawEllipse(QPointF(7.8, 8.6), 1.3, 1.3)
        path = QPainterPath()
        path.moveTo(4.4, s - 5.4)
        path.lineTo(9.2, 11.4)
        path.lineTo(12.6, 14.4)
        path.lineTo(17.0, 9.8)
        p.drawPath(path)
    elif kind == "doc":
        path = QPainterPath()
        path.moveTo(6.0, 3.2)
        path.lineTo(13.4, 3.2)
        path.lineTo(17.0, 6.8)
        path.lineTo(17.0, s - 3.2)
        path.lineTo(6.0, s - 3.2)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(8.6, 11.0), QPointF(14.4, 11.0))
        p.drawLine(QPointF(8.6, 14.4), QPointF(14.4, 14.4))
    elif kind == "globe":
        p.drawEllipse(QPointF(m, m), s * 0.36, s * 0.36)
        p.drawLine(QPointF(2.6, m), QPointF(s - 2.6, m))
        p.drawEllipse(QPointF(m, m), s * 0.16, s * 0.36)
    elif kind == "edit":
        path = QPainterPath()
        path.moveTo(5.0, s - 5.0)
        path.lineTo(5.6, 14.8)
        path.lineTo(9.2, 18.0)
        path.lineTo(s - 4.6, 7.4)
        path.lineTo(13.6, 3.4)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "grid_more":
        for i in range(3):
            p.drawEllipse(QPointF(6.0, 6.0 + i * 5.6), 1.2, 1.2)
    elif kind == "settings":
        p.drawEllipse(QPointF(m, m), 3.2, 3.2)
        p.drawEllipse(QPointF(m, m), s * 0.36, s * 0.36)
    elif kind == "lock":
        p.drawRoundedRect(QRectF(5.0, 10.0, s - 10.0, s - 13.0), 2.4, 2.4)
        path = QPainterPath()
        path.moveTo(7.6, 10.0)
        path.lineTo(7.6, 8.2)
        path.arcTo(QRectF(7.6, 4.6, 6.8, 6.8), 180, -180)
        path.lineTo(14.4, 10.0)
        p.drawPath(path)
    elif kind == "database":
        p.drawEllipse(QRectF(4.4, 3.6, s - 8.8, 4.6))
        p.drawLine(QPointF(4.4, 6.0), QPointF(4.4, s - 6.0))
        p.drawLine(QPointF(s - 4.4, 6.0), QPointF(s - 4.4, s - 6.0))
        p.drawArc(QRectF(4.4, s - 8.6, s - 8.8, 4.6), 180 * 16, 180 * 16)
    elif kind == "info":
        p.drawEllipse(QPointF(m, m), s * 0.36, s * 0.36)
        p.drawLine(QPointF(m, 10.4), QPointF(m, 15.6))
        p.drawEllipse(QPointF(m, 7.6), 0.9, 0.9)
    elif kind == "bell":
        path = QPainterPath()
        path.moveTo(5.8, 15.4)
        path.lineTo(16.2, 15.4)
        path.lineTo(14.8, 12.8)
        path.lineTo(14.8, 9.0)
        path.arcTo(QRectF(5.8, 3.4, 8.4, 8.4), 0, 180)
        path.lineTo(7.2, 12.8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawArc(QRectF(9.2, 15.6, 3.6, 3.6), 180 * 16, 180 * 16)
    elif kind == "logout":
        p.drawRoundedRect(QRectF(3.4, 4.4, 8.0, s - 8.8), 2.2, 2.2)
        p.drawLine(QPointF(11.4, m), QPointF(19.0, m))
        path = QPainterPath()
        path.moveTo(16.2, 6.8)
        path.lineTo(19.2, m)
        path.lineTo(16.2, s - 6.8)
        p.drawPath(path)
    elif kind == "trash":
        p.drawLine(QPointF(4.0, 6.4), QPointF(s - 4.0, 6.4))
        p.drawLine(QPointF(9.0, 4.0), QPointF(13.0, 4.0))
        path = QPainterPath()
        path.moveTo(5.6, 6.4)
        path.lineTo(6.6, s - 4.0)
        path.lineTo(s - 6.6, s - 4.0)
        path.lineTo(s - 5.6, 6.4)
        p.drawPath(path)
        p.drawLine(QPointF(9.8, 9.6), QPointF(9.8, s - 6.6))
        p.drawLine(QPointF(12.2, 9.6), QPointF(12.2, s - 6.6))


def icon(kind: str, color: str | None = None, size: int = 22) -> QIcon:
    color = color or THEME["secondary"]
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    draw_icon(p, kind, color, size)
    p.end()
    return QIcon(pm)


# ==========================================================================
# Knowledge engine + intent layer
# ==========================================================================

def find_db() -> Path | None:
    exe_dir = Path(sys.executable).resolve().parent
    meipass = Path(getattr(sys, "_MEIPASS", exe_dir))
    for c in (
        meipass / "assets" / "kuzmix_knowledge.sqlite",
        exe_dir / "assets" / "kuzmix_knowledge.sqlite",
        meipass / "kuzmix_knowledge.sqlite",
        exe_dir / "kuzmix_knowledge.sqlite",
        Path(__file__).resolve().parent.parent / "app" / "src" / "main" / "assets" / "kuzmix_knowledge.sqlite",
    ):
        if c.exists():
            return c
    return None


STOP = {
    "a", "an", "the", "of", "in", "on", "to", "for", "and", "or", "is", "are",
    "was", "were", "be", "been", "it", "its", "this", "that", "these", "those",
    "do", "does", "did", "can", "could", "will", "would", "should", "may",
    "might", "must", "you", "your", "i", "me", "my", "we", "our", "they",
    "them", "what", "which", "who", "how", "when", "where", "why", "please",
    "tell", "give", "show", "about", "with", "as", "at", "by", "from", "not",
    "no", "yes", "kuzmix", "explain", "define", "mean", "meaning", "please",
}

RE_GREET = re.compile(r"^(hi+|hey+|hello+|yo|sup|how far|good (morning|afternoon|evening|day)|greetings)\b", re.I)
RE_THANKS = re.compile(r"\b(thanks|thank you|thx|appreciate)\b", re.I)
RE_BYE = re.compile(r"\b(bye|goodbye|see you|later)\b", re.I)
RE_IDENTITY = re.compile(r"\b(who are you|what are you|your name|what is kuzmix|about you)\b", re.I)
RE_HELP = re.compile(r"\b(what can you do|help me|how do you work|capabilities)\b", re.I)


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower())
            if len(t) > 1 and t not in STOP]


def tidy(text: str) -> str:
    """Turn ALL-CAPS syllabus dumps into readable sentence case."""
    def fix(m: re.Match) -> str:
        chunk = m.group(0)
        letters = [c for c in chunk if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.75 and len(chunk) > 24:
            return chunk.capitalize()
        return chunk
    text = re.sub(r"[A-Z][A-Z0-9 ,'\-&/]{20,}", fix, text)
    return re.sub(r"[ \t]{2,}", " ", text)


class Store:
    def __init__(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.chats: list[dict] = []
        self.current = 0
        if CHATS_FILE.exists():
            try:
                self.chats = json.loads(CHATS_FILE.read_text(encoding="utf-8"))
            except Exception:
                self.chats = []
        if not self.chats:
            self.chats = [{"title": "New chat", "messages": []}]

    def save(self):
        try:
            CHATS_FILE.write_text(json.dumps(self.chats, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
        except Exception:
            pass

    def new(self):
        self.chats.insert(0, {"title": "New chat", "messages": []})
        self.current = 0
        self.save()

    def add(self, role: str, text: str):
        chat = self.chats[self.current]
        chat["messages"].append({"role": role, "text": text,
                                 "at": datetime.now().strftime("%H:%M")})
        if role == "user" and chat["title"] == "New chat":
            chat["title"] = text.strip()[:44] or "New chat"
        self.save()

    def delete(self, idx: int) -> None:
        if 0 <= idx < len(self.chats):
            self.chats.pop(idx)
        if not self.chats:
            self.chats = [{"title": "New chat", "messages": []}]
        self.current = min(max(self.current if self.current < idx else self.current - 1, 0),
                           len(self.chats) - 1)
        if self.current < 0:
            self.current = 0
        self.save()

    def messages(self) -> list[dict]:
        return self.chats[self.current]["messages"]


# ==========================================================================
# Widgets
# ==========================================================================

def qss(c: dict) -> str:
    return f"""
    * {{ font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif; }}
    QWidget#root, QWidget#page {{ background: {c['bg']}; }}
    QWidget#bar {{ background: {c['bg']}; border-top: 1px solid {c['hairline']}; }}
    QFrame#card {{ background: {c['surface']}; border-radius: 16px; }}
    QFrame#cardLine {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}
    QLabel {{ color: {c['text']}; }}
    QLabel#h1 {{ font-size: 26px; font-weight: 700; }}
    QLabel#h2 {{ font-size: 17px; font-weight: 650; }}
    QLabel#h3 {{ font-size: 14px; font-weight: 600; }}
    QLabel#body {{ font-size: 14px; line-height: 1.55; }}
    QLabel#meta {{ color: {c['secondary']}; font-size: 12px; }}
    QLabel#faint {{ color: {c['tertiary']}; font-size: 11px; }}
    QLabel#pill {{ color: {c['accent']}; background: {c['accent_dim']};
                   border-radius: 12px; padding: 4px 10px; font-size: 11px; font-weight: 600; }}
    QPushButton {{ background: {c['surface']}; color: {c['text']};
                   border: 1px solid {c['border']}; border-radius: 12px;
                   padding: 9px 14px; font-size: 13px; }}
    QPushButton:hover {{ background: {c['elevated']}; }}
    QPushButton:pressed {{ background: {c['variant']}; }}
    QPushButton#primary {{ background: {c['accent']}; color: {c['on_accent']};
                           border: none; font-weight: 650; }}
    QPushButton#primary:hover {{ background: #FF9D1F; }}
    QPushButton#primary:disabled {{ background: #4A3418; color: #9A7B4A; }}
    QPushButton#ghost {{ background: transparent; border: none; color: {c['secondary']}; }}
    QPushButton#ghost:hover {{ color: {c['text']}; }}
    QPushButton#nav {{ background: transparent; border: none; padding: 4px; }}
    QPushButton#nav:hover {{ background: {c['surface']}; border-radius: 12px; }}
    QPushButton#navOn {{ background: transparent; border: none; padding: 4px; }}
    QLineEdit, QPlainTextEdit {{ background: {c['elevated']}; color: {c['text']};
        border: 1px solid {c['border']}; border-radius: 14px; padding: 11px 13px;
        font-size: 14px; selection-background-color: {c['accent']};
        selection-color: {c['on_accent']}; }}
    QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {c['accent']}; }}
    QComboBox {{ background: {c['elevated']}; color: {c['text']};
                 border: 1px solid {c['border']}; border-radius: 10px;
                 padding: 8px 10px; font-size: 12px; }}
    QComboBox QAbstractItemView {{ background: {c['elevated']}; color: {c['text']};
                 selection-background-color: {c['accent']}; selection-color: {c['on_accent']}; }}
    QScrollArea {{ border: none; background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 5px; min-height: 32px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['border']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0;
        border-radius: 8px; background: {c['accent']}; }}
    """


class Card(QFrame):
    def __init__(self, lined: bool = False):
        super().__init__()
        self.setObjectName("cardLine" if lined else "card")


class IconButton(QPushButton):
    def __init__(self, kind: str, size: int = 40, tip: str = ""):
        super().__init__()
        self.setFixedSize(size, size)
        self.setIconSize(QSize(22, 22))
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("ghost")
        self._kind = kind
        self.refresh()
        if tip:
            self.setToolTip(tip)

    def refresh(self, color: str | None = None):
        self.setIcon(icon(self._kind, color or THEME["secondary"]))


class Hairline(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(1)
        self.setStyleSheet(f"background: {THEME['hairline']};")


class SettingsRow(QWidget):
    def __init__(self, kind: str, label: str, value: str | None, on_click, danger: bool = False):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.on_click = on_click
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 12, 4, 12)
        lay.setSpacing(14)
        ico = QLabel()
        ico.setPixmap(icon(kind, THEME["accent"] if danger else THEME["secondary"]).pixmap(20, 20))
        ico.setFixedWidth(22)
        lay.addWidget(ico)
        text = QLabel(label)
        text.setStyleSheet("font-size:14px;" + ("color:#FF8C00;" if danger else ""))
        lay.addWidget(text, 1)
        if value:
            v = QLabel(value)
            v.setObjectName("meta")
            lay.addWidget(v)
        chev = QLabel("›")
        chev.setStyleSheet(f"color:{THEME['tertiary']};font-size:17px;")
        lay.addWidget(chev)

    def mousePressEvent(self, e):  # noqa: N802
        self.on_click()


class ToolCard(QFrame):
    def __init__(self, kind: str, title: str, subtitle: str, on_click):
        super().__init__()
        self.setObjectName("card")
        self.setCursor(Qt.PointingHandCursor)
        self.on_click = on_click
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 15, 16, 15)
        lay.setSpacing(14)
        badge = QLabel()
        badge.setFixedSize(42, 42)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f"background:{THEME['accent_dim']};border-radius:12px;")
        badge.setPixmap(icon(kind, THEME["accent"]).pixmap(22, 22))
        lay.addWidget(badge)
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("h3")
        s = QLabel(subtitle)
        s.setObjectName("meta")
        s.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(s)
        lay.addLayout(col, 1)
        chev = QLabel("›")
        chev.setStyleSheet(f"color:{THEME['tertiary']};font-size:17px;")
        lay.addWidget(chev)

    def mousePressEvent(self, e):  # noqa: N802
        self.on_click()


class QuickCard(QFrame):
    def __init__(self, kind: str, title: str, subtitle: str, on_click):
        super().__init__()
        self.setObjectName("cardLine")
        self.setCursor(Qt.PointingHandCursor)
        self.on_click = on_click
        self.setMinimumHeight(96)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        ico = QLabel()
        ico.setPixmap(icon(kind, THEME["accent"]).pixmap(22, 22))
        lay.addWidget(ico)
        t = QLabel(title)
        t.setObjectName("h3")
        lay.addWidget(t)
        s = QLabel(subtitle)
        s.setObjectName("meta")
        s.setWordWrap(True)
        lay.addWidget(s)
        lay.addStretch(1)

    def mousePressEvent(self, e):  # noqa: N802
        self.on_click()


def bubble(text: str, mine: bool, at: str = "", win: "Window | None" = None) -> QFrame:
    holder = QFrame()
    outer = QHBoxLayout(holder)
    outer.setContentsMargins(0, 0, 0, 0)

    col = QVBoxLayout()
    col.setSpacing(3)
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
    lbl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
    if mine:
        lbl.setStyleSheet(
            f"background:{THEME['accent']}; color:{THEME['on_accent']};"
            "border-radius:16px; padding:11px 14px; font-size:14px;"
        )
    else:
        lbl.setStyleSheet(
            f"background:{THEME['bubble']}; color:{THEME['text']};"
            f"border:1px solid {THEME['border']}; border-radius:16px;"
            "padding:12px 15px; font-size:14px;"
        )
    col.addWidget(lbl)

    meta = QHBoxLayout()
    meta.setContentsMargins(4, 0, 4, 0)
    meta.setSpacing(4)
    if at:
        stamp = QLabel(at)
        stamp.setStyleSheet(f"color:{THEME['tertiary']};font-size:10px;")
        meta.addWidget(stamp)
    if not mine and win is not None:
        for label, fn in (("Copy", lambda: win.copy_text(text)),
                          ("Speak", lambda: win.speak_text(text))):
            b = QPushButton(label)
            b.setObjectName("ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton{{background:transparent;border:none;"
                            f"color:{THEME['tertiary']};font-size:11px;padding:1px 4px;}}"
                            f"QPushButton:hover{{color:{THEME['accent']};}}")
            b.clicked.connect(fn)
            meta.addWidget(b)
    meta.addStretch(1)

    if mine:
        outer.addStretch(1)
        col.setAlignment(lbl, Qt.AlignRight)
        outer.addLayout(col, 4)
    else:
        outer.addLayout(col, 5)
        outer.addStretch(1)
    col.addLayout(meta)
    return holder


# ==========================================================================
# Pages
# ==========================================================================

class Page(QWidget):
    def __init__(self, win: "Window"):
        super().__init__()
        self.win = win
        self.setObjectName("page")

    def refresh(self):
        pass


class HomePage(Page):
    def __init__(self, win):
        super().__init__(win)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        inner = QWidget()
        inner.setObjectName("page")
        scroll.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(28, 26, 28, 30)
        lay.setSpacing(18)

        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        self.greet = QLabel("Good morning,")
        self.greet.setObjectName("meta")
        col.addWidget(self.greet)
        self.name = QLabel("Student")
        self.name.setObjectName("h1")
        col.addWidget(self.name)
        sub = QLabel(f"Explore {win.engine.count:,}+ concepts completely offline.")
        sub.setObjectName("meta")
        col.addWidget(sub)
        head.addLayout(col, 1)
        self.avatar = QLabel()
        self.avatar.setFixedSize(46, 46)
        head.addWidget(self.avatar, 0, Qt.AlignTop)
        lay.addLayout(head)

        badge = QLabel("●  Local AI   •   Offline Ready")
        badge.setObjectName("pill")
        badge.setFixedWidth(196)
        badge.setAlignment(Qt.AlignCenter)
        lay.addWidget(badge, 0, Qt.AlignLeft)

        search_box = QHBoxLayout()
        sico = QLabel()
        sico.setPixmap(icon("search", THEME["tertiary"]).pixmap(18, 18))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search your chats…")
        self.search.textChanged.connect(self._filter)
        search_box.addWidget(self.search)
        lay.addLayout(search_box)

        lay.addWidget(self._label("Quick actions", "h2"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.addWidget(QuickCard("plus", "New conversation", "Start a fresh chat",
                                 win.start_chat), 0, 0)
        grid.addWidget(QuickCard("tools", "Study & tools", "Plan learning and use tools",
                                 lambda: win.go("tools")), 0, 1)
        lay.addLayout(grid)

        row = QHBoxLayout()
        row.addWidget(self._label("Recent chats", "h2"))
        row.addStretch(1)
        see = QPushButton("See all")
        see.setObjectName("ghost")
        see.setCursor(Qt.PointingHandCursor)
        see.clicked.connect(lambda: win.go("chats"))
        row.addWidget(see)
        lay.addLayout(row)

        self.recent = QVBoxLayout()
        self.recent.setSpacing(6)
        lay.addLayout(self.recent)

        plan = QPushButton("Create a study plan")
        plan.setObjectName("primary")
        plan.setCursor(Qt.PointingHandCursor)
        plan.clicked.connect(win.start_plan)
        lay.addWidget(plan)
        lay.addStretch(1)

    @staticmethod
    def _label(text, name):
        l = QLabel(text)
        l.setObjectName(name)
        return l

    def refresh(self):
        hour = datetime.now().hour
        self.greet.setText("Good morning," if hour < 12 else
                           "Good afternoon," if hour < 17 else "Good evening,")
        self.name.setText(self.win.user_name)
        self.avatar.setPixmap(self.win.avatar_pixmap(46))
        while self.recent.count():
            item = self.recent.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, chat in enumerate(self.win.store.chats[:4]):
            self.recent.addWidget(self._row(chat["title"], i))

    def _row(self, title, idx):
        row = SettingsRow("chat", title, None, lambda i=idx: self.win.open_chat(i))
        return row

    def _filter(self, text):
        q = text.strip().lower()
        while self.recent.count():
            item = self.recent.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, chat in enumerate(self.win.store.chats):
            if q and q not in chat["title"].lower():
                continue
            self.recent.addWidget(self._row(chat["title"], i))


class ChatsPage(Page):
    def __init__(self, win):
        super().__init__(win)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 26, 28, 26)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(self._label("Chats"))
        head.addStretch(1)
        new = QPushButton("  New chat")
        new.setObjectName("primary")
        new.setCursor(Qt.PointingHandCursor)
        new.setIcon(icon("plus", THEME["on_accent"], 16))
        new.clicked.connect(win.start_chat)
        head.addWidget(new)
        lay.addLayout(head)

        self.list = QVBoxLayout()
        self.list.setSpacing(6)
        lay.addLayout(self.list)
        lay.addStretch(1)

    @staticmethod
    def _label(t):
        l = QLabel(t)
        l.setObjectName("h1")
        return l

    def refresh(self):
        while self.list.count():
            item = self.list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not self.win.store.chats:
            empty = QLabel("No chats yet. Start one with the button above.")
            empty.setObjectName("meta")
            self.list.addWidget(empty)
            return
        for i, chat in enumerate(self.win.store.chats):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(4)
            preview = f"{len(chat['messages'])} messages" if chat["messages"] else "empty"
            h.addWidget(SettingsRow("chat", chat["title"], preview,
                                    lambda idx=i: self.win.open_chat(idx)), 1)
            delb = IconButton("trash", 34, "Delete chat")
            delb.refresh(THEME["tertiary"])
            delb.clicked.connect(lambda _=False, idx=i: self.win.delete_chat(idx))
            h.addWidget(delb)
            self.list.addWidget(row)
            self.list.addWidget(Hairline())


class ChatPage(Page):
    def __init__(self, win):
        super().__init__(win)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QWidget()
        bar.setObjectName("bar")
        bar.setStyleSheet(f"background:{THEME['bg']};border-bottom:1px solid {THEME['hairline']};")
        hb = QHBoxLayout(bar)
        hb.setContentsMargins(10, 8, 12, 8)
        back = IconButton("back", 40, "Back")
        back.refresh(THEME["text"])
        back.clicked.connect(lambda: win.go("home"))
        hb.addWidget(back)
        self.title = QLabel("New chat")
        self.title.setObjectName("h2")
        hb.addWidget(self.title, 1)
        self.del_btn = IconButton("trash", 40, "Delete chat")
        self.del_btn.refresh(THEME["tertiary"])
        self.del_btn.clicked.connect(win.delete_current_chat)
        hb.addWidget(self.del_btn)
        self.read = IconButton("speaker", 40, "Read aloud")
        self.read.clicked.connect(win.read_last)
        hb.addWidget(self.read)
        lay.addWidget(bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.holder = QWidget()
        self.holder.setObjectName("page")
        self.msgs = QVBoxLayout(self.holder)
        self.msgs.setContentsMargins(24, 18, 24, 18)
        self.msgs.setSpacing(10)
        self.msgs.addStretch(1)
        self.scroll.setWidget(self.holder)
        lay.addWidget(self.scroll, 1)

        composer = QWidget()
        cl = QHBoxLayout(composer)
        cl.setContentsMargins(20, 8, 20, 14)
        cl.setSpacing(10)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask anything…   (Enter to send)")
        self.input.returnPressed.connect(win.send)
        cl.addWidget(self.input, 1)
        self.send = QPushButton("Send")
        self.send.setObjectName("primary")
        self.send.setFixedSize(88, 42)
        self.send.setCursor(Qt.PointingHandCursor)
        self.send.clicked.connect(win.send)
        cl.addWidget(self.send)
        lay.addWidget(composer)

    def set_thinking(self, busy: bool) -> None:
        """Disable the composer while an answer is being produced."""
        self.input.setEnabled(not busy)
        self.send.setEnabled(not busy)
        self.send.setText("…" if busy else "Send")
        if busy:
            self.input.setPlaceholderText("Thinking…")
        else:
            self.input.setPlaceholderText("Ask anything…   (Enter to send)")
            self.input.setFocus()

    def refresh(self):
        st = self.win.store
        self.title.setText(st.chats[st.current]["title"])
        while self.msgs.count() > 1:
            item = self.msgs.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        msgs = st.messages()
        if not msgs:
            hello = QLabel("Ask me anything — offline, and online when connected.\n"
                           "Try “why is the sky blue”, “solve 2x + 5 = 15”, “John 3:16” "
                           "or “lesson notes on osmosis”.")
            hello.setObjectName("meta")
            hello.setWordWrap(True)
            self.msgs.insertWidget(0, hello)
        for m in msgs:
            self.msgs.insertWidget(self.msgs.count() - 1,
                                   bubble(m["text"], m["role"] == "user",
                                          at=m.get("at", ""), win=self.win))
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))


class ToolsPage(Page):
    def __init__(self, win):
        super().__init__(win)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 26, 28, 26)
        lay.setSpacing(12)
        t = QLabel("Tools")
        t.setObjectName("h1")
        lay.addWidget(t)
        s = QLabel("Powerful tools for your everyday needs")
        s.setObjectName("meta")
        lay.addWidget(s)
        lay.addSpacing(4)
        lay.addWidget(ToolCard("image", "Image Generator",
                               "Create images offline with a local model (CPU)", win.show_imagegen))
        lay.addWidget(ToolCard("speaker", "Text to Speech",
                               "Read text aloud · choose voice, speed & pitch", win.show_tts))
        lay.addWidget(ToolCard("doc", "Summarizer", "Summarise articles and long text",
                               win.start_summary))
        lay.addWidget(ToolCard("globe", "Translator", "Translate text in a chat",
                               win.start_translate))
        lay.addWidget(ToolCard("edit", "Grammar Check", "Improve your writing offline",
                               win.show_grammar))
        lay.addWidget(ToolCard("grid_more", "More tools", "More useful tools coming soon",
                               lambda: QMessageBox.information(self, APP_NAME,
                                                               "More tools are on the way.")))
        lay.addWidget(ToolCard("database", "Library",
                               "Browse every domain, category and concept offline",
                               lambda: win.go("library")))
        lay.addStretch(1)


class ProfilePage(Page):
    def __init__(self, win):
        super().__init__(win)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        inner = QWidget()
        inner.setObjectName("page")
        scroll.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(28, 26, 28, 30)
        lay.setSpacing(16)

        title = QLabel("Profile")
        title.setObjectName("h1")
        lay.addWidget(title)

        head = QHBoxLayout()
        self.avatar = QLabel()
        self.avatar.setFixedSize(68, 68)
        head.addWidget(self.avatar)
        col = QVBoxLayout()
        col.setSpacing(3)
        self.name = QLabel(win.user_name)
        self.name.setStyleSheet("font-size:19px;font-weight:650;")
        col.addWidget(self.name)
        chip = QLabel("Free Plan")
        chip.setFixedWidth(72)
        chip.setAlignment(Qt.AlignCenter)
        chip.setStyleSheet(f"background:{THEME['accent']};color:{THEME['on_accent']};"
                           "border-radius:6px;font-size:10px;font-weight:650;padding:3px 0;")
        col.addWidget(chip, 0, Qt.AlignLeft)
        self.email = QLabel(win.user_email or "Offline account")
        self.email.setObjectName("meta")
        col.addWidget(self.email)
        head.addLayout(col, 1)
        lay.addLayout(head)

        stats = Card()
        sl = QHBoxLayout(stats)
        sl.setContentsMargins(0, 16, 0, 16)
        self.chats_stat = self._stat(sl, "Chats", "0")
        self._vline(sl)
        self._stat(sl, "Concepts", f"{win.engine.count:,}")
        self._vline(sl)
        self._stat(sl, "Engine", "Local")
        lay.addWidget(stats)

        engine = Card()
        el = QHBoxLayout(engine)
        el.setContentsMargins(16, 14, 16, 14)
        el.setSpacing(14)
        badge = QLabel()
        badge.setFixedSize(40, 40)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f"background:{THEME['accent_dim']};border-radius:11px;")
        badge.setPixmap(icon("settings", THEME["accent"]).pixmap(20, 20))
        el.addWidget(badge)
        ec = QVBoxLayout()
        ec.setSpacing(1)
        t = QLabel("Offline Engine")
        t.setObjectName("h3")
        ec.addWidget(t)
        sub = QLabel(f"DB v10 · {win.engine.count:,} concepts · On-device")
        sub.setObjectName("meta")
        ec.addWidget(sub)
        el.addLayout(ec, 1)
        lay.addWidget(engine)

        self.settings = QVBoxLayout()
        self.settings.setSpacing(0)
        lay.addLayout(self.settings)
        lay.addStretch(1)

        footer = QLabel("Kuzmix AI by The Kreadive Galaxy")
        footer.setObjectName("faint")
        footer.setAlignment(Qt.AlignCenter)
        lay.addWidget(footer)

    def _stat(self, parent, label, value):
        col = QVBoxLayout()
        col.setSpacing(0)
        v = QLabel(value)
        v.setStyleSheet("font-size:19px;font-weight:700;")
        v.setAlignment(Qt.AlignCenter)
        col.addWidget(v)
        l = QLabel(label)
        l.setObjectName("meta")
        l.setAlignment(Qt.AlignCenter)
        col.addWidget(l)
        parent.addLayout(col, 1)
        return v

    def _vline(self, parent):
        line = QFrame()
        line.setFixedWidth(1)
        line.setStyleSheet(f"background:{THEME['border']};")
        parent.addWidget(line)

    def refresh(self):
        self.name.setText(self.win.user_name)
        self.avatar.setPixmap(self.win.avatar_pixmap(68))
        self.chats_stat.setText(str(len(self.win.store.chats)))
        while self.settings.count():
            item = self.settings.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        win = self.win
        rows = [
            ("profile", "Account", None, win.account_info),
            ("settings", "Appearance", win.appearance, win.choose_appearance),
            ("globe", "Language", "English", win.language_info),
            ("globe", "Online knowledge", "On (Wikipedia)" if win.online_enabled else "Off",
             win.toggle_online),
            ("bell", "Notifications", "Daily at 6:00 PM" if win.reminders else "Off",
             win.toggle_reminders),
            ("lock", "Privacy & Security", None, win.privacy_info),
            ("database", "Data & Storage", None, win.data_info),
            ("settings", "AI Model", win.local_model_label(), win.model_info),
            ("info", "About Kuzmix AI", f"v{APP_VERSION}", win.about_info),
        ]
        for kind, label, value, fn in rows:
            self.settings.addWidget(SettingsRow(kind, label, value, fn))
            self.settings.addWidget(Hairline())
        out = SettingsRow("logout", "Log Out", None, win.logout, danger=True)
        self.settings.addWidget(out)


# ==========================================================================
# Dialogs
# ==========================================================================

def _lang_label(raw: str) -> str:
    """SAPI stores LCIDs as hex ('409'); show a readable language instead."""
    if not raw:
        return ""
    key = raw.strip().lower()
    lcid = {
        "409": "en-US", "809": "en-GB", "c09": "en-AU", "1009": "en-CA",
        "1809": "en-IE", "2009": "en-JM", "2809": "en-BZ", "3009": "en-IN",
        "4009": "en-US", "9": "en-US",
    }
    code = lcid.get(key, raw)
    names = {
        "en-US": "English (US)", "en-GB": "English (UK)", "en-AU": "English (AU)",
        "en-CA": "English (CA)", "en-IE": "English (IE)", "en-IN": "English (IN)",
    }
    return names.get(code, code)


class LibraryPage(Page):
    """Browse the whole core: domains → categories → concepts."""

    def __init__(self, win):
        super().__init__(win)
        self.level = 0
        self.domain_id = ""
        self.category_id = ""
        self.domain_name = ""
        self.category_name = ""

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        head = QWidget()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(14, 10, 18, 10)
        self.back = IconButton("back", 40, "Back")
        self.back.refresh(THEME["text"])
        self.back.clicked.connect(self._back)
        hl.addWidget(self.back)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.title = QLabel("Library")
        self.title.setObjectName("h2")
        col.addWidget(self.title)
        self.crumb = QLabel("")
        self.crumb.setObjectName("meta")
        col.addWidget(self.crumb)
        hl.addLayout(col, 1)
        outer.addWidget(head)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll, 1)
        inner = QWidget()
        inner.setObjectName("page")
        scroll.setWidget(inner)
        self.rows = QVBoxLayout(inner)
        self.rows.setContentsMargins(20, 8, 20, 24)
        self.rows.setSpacing(0)

    def refresh(self):
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        stats = self.win.engine.stats()
        if self.level == 0:
            self.title.setText("Library")
            self.crumb.setText(f"{stats['concepts']:,} concepts · {stats['chunks']:,} lesson chunks · "
                               f"{stats['verses']:,} Bible verses")
            for did, name, n in self.win.engine.domains():
                self.rows.addWidget(SettingsRow("database", name, f"{n:,} concepts",
                                                lambda d=did, nm=name: self._open_domain(d, nm)))
                self.rows.addWidget(Hairline())
        elif self.level == 1:
            self.title.setText(self.domain_name)
            self.crumb.setText("Choose a category")
            for cid, name, n in self.win.engine.categories(self.domain_id):
                self.rows.addWidget(SettingsRow("doc", name, f"{n:,}",
                                                lambda c=cid, nm=name: self._open_category(c, nm)))
                self.rows.addWidget(Hairline())
        else:
            self.title.setText(self.category_name)
            self.crumb.setText("Tap a concept to open its answer")
            for cid, name in self.win.engine.concepts_in(self.category_id):
                self.rows.addWidget(SettingsRow("info", name, None,
                                                lambda c=cid, nm=name: self.win.open_concept(c, nm)))
                self.rows.addWidget(Hairline())
        self.rows.addStretch(1)

    def _open_domain(self, did, name):
        self.level, self.domain_id, self.domain_name = 1, did, name
        self.refresh()

    def _open_category(self, cid, name):
        self.level, self.category_id, self.category_name = 2, cid, name
        self.refresh()

    def _back(self):
        if self.level == 2:
            self.level = 1
            self.refresh()
        elif self.level == 1:
            self.level = 0
            self.refresh()
        else:
            self.win.go("tools")


def list_sapi_voices() -> list[dict]:
    """Every installed Windows voice (including OneCore), via the SAPI registry."""
    import winreg

    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Speech\Voices\Tokens"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Speech\Voices\Tokens"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Speech\Voices\Tokens"),
    ]
    out: list[dict] = []
    seen: set[str] = set()
    for hive, path in roots:
        try:
            key = winreg.OpenKey(hive, path)
        except OSError:
            continue
        i = 0
        while True:
            try:
                sub = winreg.EnumKey(key, i)
            except OSError:
                break
            i += 1
            name = gender = language = ""
            try:
                with winreg.OpenKey(key, sub + r"\Attributes") as attr:
                    try:
                        name = str(winreg.QueryValueEx(attr, "Name")[0])
                    except OSError:
                        name = sub
                    try:
                        gender = str(winreg.QueryValueEx(attr, "Gender")[0])
                    except OSError:
                        gender = ""
                    try:
                        language = str(winreg.QueryValueEx(attr, "Language")[0])
                    except OSError:
                        language = ""
            except OSError:
                continue
            if not name or name in seen:
                continue
            seen.add(name)
            out.append({"name": name, "gender": gender, "language": _lang_label(language)})
    out.sort(key=lambda v: (
        0 if (v["language"] or "").lower().startswith("en") else 1,
        v["gender"],
        v["name"],
    ))
    return out


class TtsDialog(QDialog):
    """Text to Speech with every installed Windows voice and use-case presets.

    The voice list comes from the SAPI registry (all installed voices, not just
    the few Qt exposes). Playback and WAV export both run through
    System.Speech + SSML, so the chosen voice and prosody always take effect.
    """

    PRESETS = [
        ("Casual chat", 100, 100, None, "Friendly, everyday delivery."),
        ("Documentary narration", 88, 92, "Male", "Measured, cinematic narration."),
        ("Cinematic trailer", 76, 84, "Male", "Deep, slow, dramatic."),
        ("Audiobook", 92, 98, None, "Steady reading pace."),
        ("News anchor", 104, 100, None, "Crisp and brisk."),
        ("Tutorial / explainer", 95, 100, None, "Clear instructional pace."),
        ("Kids storytime", 92, 116, "Female", "Bright and playful."),
        ("Calm / meditation", 78, 96, None, "Slow and soothing."),
    ]

    def __init__(self, win, initial_text: str = ""):
        super().__init__(win)
        self.setWindowTitle("Text to Speech")
        self.setMinimumWidth(620)
        self.proc: QProcess | None = None
        self.voices = list_sapi_voices()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)

        title = QLabel("Text to Speech")
        title.setObjectName("h1")
        lay.addWidget(title)
        sub = QLabel("Read any text aloud with your Windows voices — free and offline. "
                     "Pick a use case, then choose the voice.")
        sub.setObjectName("meta")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("Paste or type the text to read aloud…")
        self.input.setFixedHeight(140)
        if initial_text:
            self.input.setPlainText(initial_text)
        lay.addWidget(self.input)

        use_label = QLabel("Use for")
        use_label.setObjectName("h3")
        lay.addWidget(use_label)
        self.use = QComboBox()
        for name, rate, pitch, gender, desc in self.PRESETS:
            self.use.addItem(name, (rate, pitch, gender))
        lay.addWidget(self.use)
        self.use_hint = QLabel(self.PRESETS[0][4])
        self.use_hint.setObjectName("meta")
        lay.addWidget(self.use_hint)
        self.use.currentIndexChanged.connect(self._apply_preset)

        voice_row = QHBoxLayout()
        voice_label = QLabel("Voice")
        voice_label.setObjectName("h3")
        voice_row.addWidget(voice_label)
        voice_row.addStretch(1)
        count = QLabel(f"{len(self.voices)} installed" if self.voices else "no voices found")
        count.setObjectName("meta")
        voice_row.addWidget(count)
        lay.addLayout(voice_row)

        self.voice = QComboBox()
        self.voice.setMaxVisibleItems(18)
        if self.voices:
            for v in self.voices:
                meta = " · ".join(x for x in (v["gender"], v["language"]) if x)
                self.voice.addItem(f"{v['name']}" + (f"  ({meta})" if meta else ""), v)
        else:
            self.voice.addItem("No Windows voices installed", {"name": "", "gender": "", "language": ""})
        lay.addWidget(self.voice)

        self.rate, self.rate_val = self._slider(lay, "Speed", 50, 200, 100)
        self.pitch, self.pitch_val = self._slider(lay, "Pitch", 50, 200, 100)

        self.status = QLabel("")
        self.status.setObjectName("meta")
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.play = QPushButton("Speak")
        self.play.setObjectName("primary")
        self.play.clicked.connect(self._speak)
        row.addWidget(self.play)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self._stop)
        self.stop_btn.setEnabled(False)
        row.addWidget(self.stop_btn)
        save = QPushButton("Save audio…")
        save.clicked.connect(self._save)
        row.addWidget(save)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

        self._apply_preset(0)

    # ------------------------------------------------------------- helpers
    def _slider(self, parent, label, lo, hi, val):
        box = QVBoxLayout()
        box.setSpacing(2)
        head = QHBoxLayout()
        lab = QLabel(label)
        lab.setObjectName("meta")
        head.addWidget(lab)
        head.addStretch(1)
        v = QLabel(f"{val}%")
        v.setObjectName("meta")
        head.addWidget(v)
        box.addLayout(head)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        s.valueChanged.connect(lambda x: v.setText(f"{x}%"))
        box.addWidget(s)
        parent.addLayout(box)
        return s, v

    def _apply_preset(self, idx: int):
        if idx < 0 or idx >= len(self.PRESETS):
            return
        _, rate, pitch, gender, desc = self.PRESETS[idx]
        self.use_hint.setText(desc)
        self.rate.setValue(rate)
        self.pitch.setValue(pitch)
        if gender:
            self._prefer_gender(gender)
        self.status.setText("")

    def _prefer_gender(self, gender: str):
        for i, v in enumerate(self.voices):
            if (v["gender"] or "").lower() == gender.lower() and \
                    (v["language"] or "").lower().startswith("en"):
                self.voice.setCurrentIndex(i)
                return
        for i, v in enumerate(self.voices):
            if (v["gender"] or "").lower() == gender.lower():
                self.voice.setCurrentIndex(i)
                return

    def _voice_meta(self) -> dict:
        data = self.voice.currentData()
        return data if isinstance(data, dict) else {"name": "", "gender": "", "language": ""}

    def _script(self) -> str:
        # No user values are interpolated into this script; they arrive via env.
        return r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($env:KUZMIX_VOICE) {
    try { $s.SelectVoice($env:KUZMIX_VOICE) } catch { }
}
$text = [IO.File]::ReadAllText($env:KUZMIX_TXT, [Text.Encoding]::UTF8)
$escaped = [System.Security.SecurityElement]::Escape($text)
$ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'>" +
        "<prosody rate='$($env:KUZMIX_RATE)%' pitch='$($env:KUZMIX_PITCH)%'>" +
        $escaped + "</prosody></speak>"
if ($env:KUZMIX_WAV) { $s.SetOutputToWaveFile($env:KUZMIX_WAV) }
$s.SpeakSsml($ssml)
$s.Dispose()
"""

    def _temp_inputs(self) -> tuple[str, str]:
        fd, txt = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(self.input.toPlainText().strip()[:MAX_VOICE_TEXT])
        fd2, ps = tempfile.mkstemp(suffix=".ps1")
        with os.fdopen(fd2, "w", encoding="utf-8-sig") as f:
            f.write(self._script())
        return txt, ps

    def _overrides(self, txt: str, wav: str = "") -> dict[str, str]:
        return {
            "KUZMIX_TXT": txt,
            "KUZMIX_WAV": wav,
            "KUZMIX_VOICE": self._voice_meta().get("name", ""),
            "KUZMIX_RATE": str(self.rate.value()),
            "KUZMIX_PITCH": str(self.pitch.value()),
        }

    # ------------------------------------------------------------- actions
    def _speak(self):
        text = self.input.toPlainText().strip()
        if not text:
            self.status.setText("Type or paste some text first.")
            return
        self._stop()
        txt, ps = self._temp_inputs()
        envp = QProcessEnvironment.systemEnvironment()
        for k, v in self._overrides(txt).items():
            envp.insert(k, v)

        self.proc = QProcess(self)
        self.proc.setProcessEnvironment(envp)
        self.proc.finished.connect(lambda *_: self._cleanup(txt, ps))
        self.proc.start("powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps])
        self.proc.waitForStarted(4000)
        self.status.setText(f"Speaking with {self._voice_meta().get('name') or 'default voice'}…")
        self.play.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def _cleanup(self, txt: str, ps: str):
        for p in (txt, ps):
            try:
                os.unlink(p)
            except OSError:
                pass
        self.play.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status.setText("Finished.")

    def _stop(self):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.proc.kill()
        self.play.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def _save(self):
        text = self.input.toPlainText().strip()
        if not text:
            self.status.setText("Type or paste some text first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save audio", "kuzmix-speech.wav",
                                              "WAV audio (*.wav)")
        if not path:
            return
        txt, ps = self._temp_inputs()
        env = dict(os.environ, **self._overrides(txt, path))
        try:
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps],
                           env=env, check=False, timeout=300,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.status.setText(f"Saved to {path}")
        except Exception as exc:
            self.status.setText(f"Could not save audio: {exc}")
        finally:
            for p in (txt, ps):
                try:
                    os.unlink(p)
                except OSError:
                    pass


class ImageGenDialog(QDialog):
    """Offline text-to-image using stable-diffusion.cpp on the local CPU."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.worker = None
        self.last_path: str | None = None
        self.cli = find_sd_cli() if ImageGenWorker is not None else None
        self.model = None

        self.setWindowTitle("Image Generator")
        self.setMinimumWidth(700)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)

        t = QLabel("Image Generator")
        t.setObjectName("h2")
        lay.addWidget(t)
        self.engine_label = QLabel("")
        self.engine_label.setObjectName("meta")
        self.engine_label.setWordWrap(True)
        lay.addWidget(self.engine_label)
        self.model_label = QLabel("")
        self.model_label.setObjectName("meta")
        self.model_label.setWordWrap(True)
        lay.addWidget(self.model_label)

        self.prompt = QPlainTextEdit()
        self.prompt.setPlaceholderText("Describe the image you want… e.g. “a red apple on a wooden table, photo”")
        self.prompt.setFixedHeight(84)
        lay.addWidget(self.prompt)

        self.negative = QLineEdit()
        self.negative.setPlaceholderText("Avoid (optional): blurry, low quality, text…")
        lay.addWidget(self.negative)

        row = QHBoxLayout()
        row.setSpacing(10)
        size_col = QVBoxLayout()
        size_col.addWidget(QLabel("Size"))
        self.size = QComboBox()
        self.sizes = [(256, 256), (384, 384), (512, 512), (512, 768), (768, 512)]
        for w, h in self.sizes:
            self.size.addItem(f"{w} × {h}" + ("  (fastest)" if (w, h) == (256, 256) else ""))
        size_col.addWidget(self.size)
        row.addLayout(size_col, 1)

        steps_col = QVBoxLayout()
        sh = QHBoxLayout()
        sh.addWidget(QLabel("Steps"))
        sh.addStretch(1)
        self.steps_val = QLabel("4")
        self.steps_val.setObjectName("meta")
        sh.addWidget(self.steps_val)
        steps_col.addLayout(sh)
        self.steps = QSlider(Qt.Horizontal)
        self.steps.setRange(1, 20)
        self.steps.setValue(4)
        self.steps.valueChanged.connect(lambda v: self.steps_val.setText(str(v)))
        steps_col.addWidget(self.steps)
        row.addLayout(steps_col, 1)

        cfg_col = QVBoxLayout()
        ch = QHBoxLayout()
        ch.addWidget(QLabel("Guidance"))
        ch.addStretch(1)
        self.cfg_val = QLabel("7.0")
        self.cfg_val.setObjectName("meta")
        ch.addWidget(self.cfg_val)
        cfg_col.addLayout(ch)
        self.cfg = QSlider(Qt.Horizontal)
        self.cfg.setRange(10, 100)
        self.cfg.setValue(70)
        self.cfg.valueChanged.connect(lambda v: self.cfg_val.setText(f"{v/10:.1f}"))
        cfg_col.addWidget(self.cfg)
        row.addLayout(cfg_col, 1)

        seed_col = QVBoxLayout()
        seed_col.addWidget(QLabel("Seed (blank = random)"))
        self.seed = QLineEdit()
        self.seed.setPlaceholderText("random")
        seed_col.addWidget(self.seed)
        row.addLayout(seed_col, 1)
        lay.addLayout(row)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        lay.addWidget(self.bar)
        self.status = QLabel("Ready.")
        self.status.setObjectName("meta")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        self.preview = QLabel("Your image will appear here.")
        self.preview.setObjectName("meta")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(300)
        self.preview.setStyleSheet(
            f"background:{THEME['bubble']};border:1px solid {THEME['border']};border-radius:14px;")
        lay.addWidget(self.preview, 1)

        note = QLabel(sd_recommend_text() if ImageGenWorker is not None else "Image engine not bundled.")
        note.setObjectName("meta")
        note.setWordWrap(True)
        note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(note)

        btns = QHBoxLayout()
        self.gen_btn = QPushButton("Generate")
        self.gen_btn.setObjectName("primary")
        self.gen_btn.clicked.connect(self._generate)
        btns.addWidget(self.gen_btn)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel)
        btns.addWidget(self.cancel_btn)
        choose = QPushButton("Choose model…")
        choose.clicked.connect(self._choose_model)
        btns.addWidget(choose)
        folder = QPushButton("Open models folder")
        folder.clicked.connect(self._open_folder)
        btns.addWidget(folder)
        self.save_btn = QPushButton("Save image…")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save_image)
        btns.addWidget(self.save_btn)
        btns.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        btns.addWidget(close)
        lay.addLayout(btns)

        self._refresh_engine()

    def _refresh_engine(self):
        if self.cli is not None:
            self.engine_label.setText("Image engine: ready (stable-diffusion.cpp, runs offline on your CPU).")
        else:
            self.engine_label.setText("Image engine: sd-cli.exe not found in this build.")
        self._pick_default_model()

    def _pick_default_model(self):
        saved = getattr(self.win, "sd_model", None)
        if saved and Path(saved).exists():
            self.model = Path(saved)
        else:
            found = discover_models() if ImageGenWorker is not None else []
            self.model = found[0] if found else None
        if self.model is not None:
            self.model_label.setText(f"Model: {self.model.name}  ({self.model.stat().st_size/1e6:.0f} MB)")
        else:
            self.model_label.setText(
                f"Model: none yet — download a .gguf (see links below) into  {models_dir() if ImageGenWorker is not None else 'the models folder'}, "
                "or click “Choose model…”.")

    def _choose_model(self):
        start = str(models_dir()) if ImageGenWorker is not None else ""
        path, _ = QFileDialog.getOpenFileName(self, "Choose image model", start,
                                              "Diffusion models (*.gguf *.safetensors)")
        if not path:
            return
        self.model = Path(path)
        self.win.sd_model = str(self.model)
        try:
            self.win._save_settings()
        except Exception:
            pass
        self._pick_default_model()

    def _open_folder(self):
        try:
            d = models_dir()
            os.startfile(str(d))  # type: ignore[attr-defined]
        except Exception:
            pass

    def _generate(self):
        if ImageGenWorker is None or self.cli is None:
            self.status.setText("The image engine is not bundled in this build.")
            return
        prompt = self.prompt.toPlainText().strip()
        if not prompt:
            self.status.setText("Describe the image first.")
            return
        if self.model is None or not self.model.exists():
            self.status.setText("No model selected — download one (links below) and click “Choose model…”.")
            return
        w, h = self.sizes[self.size.currentIndex()]
        seed_txt = self.seed.text().strip()
        try:
            seed = int(seed_txt) if seed_txt else int.from_bytes(os.urandom(4), "little") & 0x7FFFFFFF
        except ValueError:
            seed = 42
        out_dir = APP_DIR / "generated"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"kuzmix-{int(time.time())}.png"
        self.bar.setValue(0)
        self.status.setText(f"Loading model and generating {w}×{h} with {self.steps.value()} steps… "
                            "(CPU generation can take a few minutes on slower computers)")
        self.gen_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.save_btn.setEnabled(False)
        self.worker = ImageGenWorker(
            self.cli, self.model, prompt, self.negative.text().strip(),
            w, h, self.steps.value(), self.cfg.value() / 10.0, seed, out)
        self.worker.progress.connect(self._on_progress)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_progress(self, pct: int, msg: str):
        self.bar.setValue(pct)
        self.status.setText(msg)

    def _on_done(self, path: str, secs: float):
        self.last_path = path
        pm = QPixmap(path)
        if not pm.isNull():
            self.preview.setPixmap(pm.scaled(430, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.status.setText(f"Done in {secs:.0f}s — saved to {path}")
        self.gen_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.save_btn.setEnabled(True)

    def _on_failed(self, msg: str):
        self.status.setText(msg)
        self.gen_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def _cancel(self):
        if self.worker is not None:
            self.worker.cancel()
            self.status.setText("Cancelling…")

    def _save_image(self):
        if not self.last_path or not Path(self.last_path).exists():
            return
        dest, _ = QFileDialog.getSaveFileName(self, "Save image", "kuzmix-image.png", "PNG image (*.png)")
        if dest:
            try:
                Path(dest).write_bytes(Path(self.last_path).read_bytes())
                self.status.setText(f"Saved to {dest}")
            except Exception as exc:
                self.status.setText(f"Could not save: {exc}")

    def closeEvent(self, e):  # noqa: N802
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(3000)
        super().closeEvent(e)


class GrammarDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.setWindowTitle("Grammar Check")
        self.setMinimumSize(540, 440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)
        t = QLabel("Grammar Check")
        t.setObjectName("h1")
        lay.addWidget(t)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Paste or type your text…")
        lay.addWidget(self.editor, 1)
        self.result = QLabel("")
        self.result.setObjectName("meta")
        self.result.setWordWrap(True)
        lay.addWidget(self.result)
        row = QHBoxLayout()
        run = QPushButton("Check")
        run.setObjectName("primary")
        run.clicked.connect(self._check)
        row.addWidget(run)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

    def _check(self):
        text = self.editor.toPlainText()
        issues = []
        if re.search(r"[ \t]{2,}", text.strip()):
            issues.append("• Extra spaces between words.")
        for m in re.finditer(r"\b(\w+)\s+\1\b", text, re.I):
            issues.append(f"• Repeated word: “{m.group(1)}”.")
        if re.search(r"[.!?]\s+[a-z]", text):
            issues.append("• Sentence starts with a lowercase letter.")
        if re.search(r"\bi\b", text):
            issues.append("• “i” should be capitalised as “I”.")
        if re.search(r"\s+[,.!?]", text):
            issues.append("• Space before punctuation.")
        self.result.setText("\n".join(issues) if issues else "No issues found.")


# ==========================================================================
# Window
# ==========================================================================

class AnswerWorker(QThread):
    """Runs engine.answer off the UI thread so online lookups never freeze it."""

    done = Signal(str, str)

    def __init__(self, engine: Engine, question: str):
        super().__init__()
        self.engine = engine
        self.question = question

    def run(self):  # noqa: D401
        try:
            title, body = self.engine.answer(self.question)
        except Exception as exc:  # pragma: no cover
            title, body = "", f"Sorry — something went wrong while answering: {exc}"
        self.done.emit(title or "", body or "")


class Window(QMainWindow):
    def __init__(self, engine: Engine):
        super().__init__()
        global THEME
        THEME = dict(DARK)
        self.engine = engine
        self.store = Store()
        self.appearance = "Dark"
        self.user_name = "Student"
        self.user_email = ""
        self.reminders = True
        self.settings_file = APP_DIR / "settings.json"
        self.online_enabled = True
        self.gguf_path = None
        self.sd_model = None
        self.local_llm = None
        self._load_settings()
        self._init_llm()
        self.setWindowTitle(f"{APP_NAME} — Offline Study Assistant")
        self.resize(1040, 780)
        self.setMinimumSize(860, 640)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.pages = {
            "home": HomePage(self), "chats": ChatsPage(self),
            "chat": ChatPage(self), "tools": ToolsPage(self),
            "profile": ProfilePage(self), "library": LibraryPage(self),
        }
        for key in ("home", "chats", "chat", "tools", "profile", "library"):
            self.stack.addWidget(self.pages[key])

        bar = QWidget()
        bar.setObjectName("bar")
        nav = QHBoxLayout(bar)
        nav.setContentsMargins(22, 6, 22, 8)
        nav.setSpacing(6)
        self.nav_items: dict[str, QPushButton] = {}
        for key, kind, label in (("home", "home", "Home"), ("chats", "chat", "Chats")):
            nav.addWidget(self._nav_button(key, kind, label), 1)
        plus = QPushButton()
        plus.setFixedSize(48, 48)
        plus.setIcon(icon("plus", THEME["on_accent"], 22))
        plus.setCursor(Qt.PointingHandCursor)
        plus.setStyleSheet(f"background:{THEME['accent']};border:none;border-radius:24px;")
        plus.setToolTip("New chat")
        plus.clicked.connect(self.start_chat)
        nav.addWidget(plus, 0, Qt.AlignCenter)
        for key, kind, label in (("tools", "tools", "Tools"), ("profile", "profile", "Profile")):
            nav.addWidget(self._nav_button(key, kind, label), 1)
        outer.addWidget(bar)

        self._busy = False
        self._worker = None
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self.start_chat)
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self._focus_search)

        self.apply_theme("Dark")
        self.go("home")

    def _focus_search(self):
        self.go("home")
        self.pages["home"].search.setFocus()

    def _nav_button(self, key, kind, label) -> QPushButton:
        b = QPushButton(label)
        b.setObjectName("nav")
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedHeight(54)
        b.setIconSize(QSize(22, 22))
        b.setIcon(icon(kind, THEME["tertiary"]))
        b.setStyleSheet("QPushButton{background:transparent;border:none;"
                        f"color:{THEME['tertiary']};font-size:11px;padding-top:2px;}}")
        b.clicked.connect(lambda _=False, k=key: self.go(k))
        b.setProperty("kind", kind)
        self.nav_items[key] = b
        return b

    # ------------------------------------------------------------- theme
    def apply_theme(self, mode: str):
        global THEME
        self.appearance = mode
        dark = mode == "Dark" or (mode == "System" and self._system_dark())
        THEME = dict(DARK if dark else LIGHT)
        self.setStyleSheet(qss(THEME))
        for key, b in self.nav_items.items():
            active = getattr(self, "_current", "home") == key
            b.setIcon(icon(b.property("kind"), THEME["accent"] if active else THEME["tertiary"]))
            b.setStyleSheet(
                "QPushButton{background:transparent;border:none;font-size:11px;padding-top:2px;"
                f"color:{THEME['accent'] if active else THEME['tertiary']};"
                f"font-weight:{'650' if active else '400'};}}"
            )
        for page in self.pages.values():
            page.refresh()

    @staticmethod
    def _system_dark() -> bool:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        except Exception:
            return True

    def avatar_pixmap(self, size: int) -> QPixmap:
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 140, 0, 46))
        p.drawEllipse(0, 0, size, size)
        p.setPen(QColor(THEME["accent"]))
        p.setFont(QFont("Segoe UI", int(size * 0.34), QFont.DemiBold))
        p.drawText(pm.rect(), Qt.AlignCenter, self.initials())
        p.end()
        return pm

    def initials(self) -> str:
        parts = [p for p in re.split(r"\s+", self.user_name.strip()) if p]
        return "".join(p[0].upper() for p in parts[:2]) or "S"

    # -------------------------------------------------------- navigation
    def go(self, key: str):
        self._current = key
        self.stack.setCurrentWidget(self.pages[key])
        for k, b in self.nav_items.items():
            active = k == key
            b.setIcon(icon(b.property("kind"), THEME["accent"] if active else THEME["tertiary"]))
            b.setStyleSheet(
                "QPushButton{background:transparent;border:none;font-size:11px;padding-top:2px;"
                f"color:{THEME['accent'] if active else THEME['tertiary']};"
                f"font-weight:{'650' if active else '400'};}}"
            )
        self.pages[key].refresh()

    # ---------------------------------------------------------- chatting
    def start_chat(self):
        self.store.new()
        self.open_chat(0)

    def open_chat(self, idx: int):
        if 0 <= idx < len(self.store.chats):
            self.store.current = idx
            self._current = "chat"
            self.stack.setCurrentWidget(self.pages["chat"])
            self.pages["chat"].refresh()
            self.pages["chat"].input.setFocus()

    def send(self):
        if getattr(self, "_busy", False):
            return
        page = self.pages["chat"]
        text = page.input.text().strip()
        if not text:
            return
        page.input.clear()
        self.store.add("user", text)
        page.refresh()
        self._busy = True
        page.set_thinking(True)
        self._worker = AnswerWorker(self.engine, text)
        self._worker.done.connect(self._answer_ready)
        self._worker.start()

    def _answer_ready(self, title: str, body: str):
        self._busy = False
        page = self.pages["chat"]
        page.set_thinking(False)
        text = f"{title}\n\n{body}" if title and not body.startswith(title) else body
        self.store.add("assistant", text)
        page.refresh()

    def copy_text(self, text: str):
        QApplication.clipboard().setText(text)

    def speak_text(self, text: str):
        dlg = TtsDialog(self)
        dlg.input.setPlainText(text)
        dlg.exec()

    def delete_chat(self, idx: int):
        self.store.delete(idx)
        self.pages["chats"].refresh()
        self.pages["home"].refresh()
        if self._current == "chat":
            self.open_chat(self.store.current)

    def delete_current_chat(self):
        self.delete_chat(self.store.current)
        self.go("home")

    def read_last(self):
        for m in reversed(self.store.messages()):
            if m["role"] == "assistant":
                dlg = TtsDialog(self)
                dlg.input.setPlainText(m["text"])
                dlg.exec()
                return
        QMessageBox.information(self, APP_NAME, "Nothing to read yet.")

    def start_summary(self):
        self.store.new()
        self.store.chats[0]["title"] = "Summarizer"
        self.open_chat(0)
        self.pages["chat"].input.setText("Summarise this: ")

    def start_translate(self):
        self.store.new()
        self.store.chats[0]["title"] = "Translator"
        self.open_chat(0)
        self.pages["chat"].input.setText("Translate to English: ")

    def start_plan(self):
        self.store.new()
        self.store.chats[0]["title"] = "Study Plan"
        self.open_chat(0)
        self.pages["chat"].input.setText("Create a study plan for ")

    def open_concept(self, cid: str, name: str):
        """Open a Library concept as a fresh chat with its full answer."""
        self.store.new()
        self.store.chats[0]["title"] = name[:44]
        self.store.current = 0
        title, body = self.engine.answer_by_id(cid)
        text = f"{title}\n\n{body}" if title else body
        self.store.add("assistant", text)
        self.open_chat(0)

    # ---------------------------------------------------------- settings
    def _load_settings(self):
        try:
            if self.settings_file.exists():
                data = json.loads(self.settings_file.read_text(encoding="utf-8"))
                self.online_enabled = bool(data.get("online", True))
                if data.get("appearance"):
                    self.appearance = data["appearance"]
                self.reminders = bool(data.get("reminders", True))
                if data.get("user_name"):
                    self.user_name = str(data["user_name"])[:40]
                if data.get("gguf_path"):
                    self.gguf_path = str(data["gguf_path"])
                if data.get("sd_model"):
                    self.sd_model = str(data["sd_model"])
        except Exception:
            pass
        try:
            self.engine.online_enabled = self.online_enabled
        except Exception:
            pass

    def _save_settings(self):
        try:
            self.settings_file.write_text(json.dumps({
                "online": self.online_enabled,
                "appearance": self.appearance,
                "reminders": self.reminders,
                "user_name": self.user_name,
                "gguf_path": self.gguf_path,
                "sd_model": self.sd_model,
            }, indent=2), encoding="utf-8")
        except Exception:
            pass

    def toggle_online(self):
        self.online_enabled = not self.online_enabled
        self.engine.online_enabled = self.online_enabled
        self._save_settings()
        self.pages["profile"].refresh()

    def choose_appearance(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Appearance")
        dlg.setMinimumWidth(300)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(8)
        for option in ("Dark", "Light", "System"):
            b = QPushButton(("●  " if self.appearance == option else "○  ") + option)
            b.setStyleSheet("text-align:left;padding:10px;")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, o=option: (self._set_appearance(o), dlg.accept()))
            lay.addWidget(b)
        dlg.exec()

    def _set_appearance(self, option: str):
        self.apply_theme(option)
        self._save_settings()
        self.pages["profile"].refresh()

    def toggle_reminders(self):
        self.reminders = not self.reminders
        self._save_settings()
        QMessageBox.information(
            self, "Notifications",
            "Daily study reminder is ON (6:00 PM), shown while the app is open."
            if self.reminders else "Notifications are OFF.")
        self.pages["profile"].refresh()

    def account_info(self):
        name, ok = QInputDialog.getText(
            self, "Account", "Display name (used on Home and Profile):",
            QLineEdit.Normal, self.user_name)
        if ok and name.strip():
            self.user_name = name.strip()[:40]
            self._save_settings()
            self.pages["profile"].refresh()
            self.pages["home"].refresh()
        QMessageBox.information(
            self, "Account",
            f"{self.user_name}\nOffline account\n\n"
            "Chats and voice recordings stay on this device.")

    def language_info(self):
        QMessageBox.information(self, "Language",
                                "Kuzmix AI follows Windows' language settings.\n\n"
                                "Change it in Windows Settings → Time & Language.")

    def privacy_info(self):
        QMessageBox.information(self, "Privacy & Security",
                                "Kuzmix AI's study engine runs offline. Questions and chats "
                                "never leave this computer.")

    def data_info(self):
        QMessageBox.information(self, "Data & Storage",
                                f"Chats are stored locally at:\n{CHATS_FILE}\n\n"
                                f"The offline knowledge base ({self.engine.count:,} concepts) "
                                "ships with the app.")

    def _init_llm(self):
        self.local_llm = None
        if LocalLLM is not None:
            try:
                self.local_llm = LocalLLM(self.gguf_path)
            except Exception:
                self.local_llm = None
        try:
            self.engine.set_llm(self.local_llm)
        except Exception:
            pass

    def local_model_label(self) -> str:
        if self.local_llm is not None and getattr(self.local_llm, "available", False):
            return self.local_llm.note
        return "Knowledge base"

    def model_info(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("AI Model")
        dlg.setMinimumWidth(560)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(10)
        t = QLabel("AI Model")
        t.setObjectName("h2")
        lay.addWidget(t)

        status = self.local_llm.note if self.local_llm else "No local model detected."
        active = self.local_llm is not None and getattr(self.local_llm, "available", False)
        s = QLabel(("Local LLM: " if active else "Local LLM not active — ") + status)
        s.setWordWrap(True)
        s.setStyleSheet(f"color:{'#34D399' if active else THEME['secondary']};font-size:13px;")
        lay.addWidget(s)

        kb = QLabel(f"Offline knowledge core: {self.engine.count:,} concepts — always available, "
                    "even with no local model.")
        kb.setObjectName("meta")
        kb.setWordWrap(True)
        lay.addWidget(kb)

        help_box = QLabel(
            "Make Kuzmix smarter with a free, fully-offline LLM (no API keys):\n"
            "• Ollama (easiest): install from ollama.com, then run  ollama pull qwen2.5:3b  "
            "and keep Ollama running — Kuzmix detects it automatically.\n"
            "• Or llama-cpp-python + a GGUF file:  pip install llama-cpp-python  then choose "
            "a model below (e.g. Qwen2.5-3B-Instruct Q4, Llama-3.2-3B-Instruct Q4).\n"
            "A 3B model uses ~2 GB of RAM; 7B needs ~4.5 GB."
        )
        help_box.setWordWrap(True)
        help_box.setObjectName("meta")
        lay.addWidget(help_box)

        row = QHBoxLayout()
        choose = QPushButton("Choose GGUF model…")
        choose.clicked.connect(self._choose_gguf)
        row.addWidget(choose)
        recheck = QPushButton("Re-check Ollama")
        recheck.clicked.connect(self._recheck_llm)
        row.addWidget(recheck)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(dlg.accept)
        row.addWidget(close)
        lay.addLayout(row)
        dlg.exec()

    def _choose_gguf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a GGUF model", "",
                                              "GGUF model (*.gguf)")
        if not path:
            return
        self.gguf_path = path
        self._save_settings()
        self._init_llm()
        self.pages["profile"].refresh()
        QMessageBox.information(self, "AI Model",
                                f"Selected: {Path(path).name}\n\nStatus: {self.local_llm.note if self.local_llm else 'not loaded'}")

    def _recheck_llm(self):
        self._init_llm()
        self.pages["profile"].refresh()
        QMessageBox.information(self, "AI Model",
                                f"Status: {self.local_llm.note if self.local_llm else 'No local model detected.'}")

    def about_info(self):
        QMessageBox.information(self, "About Kuzmix AI",
                                f"Kuzmix AI v{APP_VERSION}\nby The Kreadive Galaxy\n\n"
                                f"Offline AI assistant with a {self.engine.count:,}-concept "
                                "onboard knowledge base.")

    def logout(self):
        QMessageBox.information(self, "Log Out",
                                "Kuzmix AI desktop runs offline — there is no account "
                                "to sign out of. Your chats stay on this computer.")

    # ------------------------------------------------------------- tools
    def show_imagegen(self):
        ImageGenDialog(self).exec()

    def show_tts(self):
        TtsDialog(self).exec()

    def show_grammar(self):
        GrammarDialog(self).exec()

    def image_info(self):
        QMessageBox.information(self, "Image Generator",
                                "Image generation needs an on-device image model, which is "
                                "not installed.\nText answers work fully offline.")

    def closeEvent(self, e):  # noqa: N802
        self.store.save()
        super().closeEvent(e)


# ==========================================================================
# Entry point
# ==========================================================================

def main() -> int:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        faulthandler.enable(open(APP_DIR / "crash.log", "a", encoding="utf-8"))
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    def fail(msg: str):
        try:
            QMessageBox.critical(None, APP_NAME, msg)
        except Exception:
            pass

    def hook(t, e, tb):
        detail = "".join(traceback.format_exception(t, e, tb))
        try:
            (APP_DIR / "error.log").open("a", encoding="utf-8").write(
                f"\n--- {datetime.now().isoformat(timespec='seconds')} ---\n{detail}")
        except Exception:
            pass
        fail(f"Kuzmix AI hit an unexpected error:\n\n{e}\n\nLog: {APP_DIR / 'error.log'}")
        sys.__excepthook__(t, e, tb)

    sys.excepthook = hook

    db = find_db()
    if db is None:
        fail("The offline knowledge core was not found.\n\n"
             "Keep 'Kuzmix AI.exe' together with its '_internal' folder.")
        return 2
    try:
        win = Window(Engine(db))
        win.show()
        win.raise_()
        win.activateWindow()
        return app.exec()
    except Exception:
        hook(*sys.exc_info())
        return 1


if __name__ == "__main__":
    sys.exit(main())
