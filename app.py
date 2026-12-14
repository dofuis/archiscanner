"""Dorganizer Windows desktop entry point."""
import ctypes
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
import time
from datetime import datetime
from ctypes import wintypes
from pathlib import Path, PureWindowsPath
from math import ceil
from time import monotonic
from urllib.parse import urlparse

import pywintypes
import win32con
import win32gui
from win32com.propsys import propsys, pscon

WIN = ctypes.windll.user32
KERNEL = ctypes.windll.kernel32
WIN.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
WIN.IsWindowVisible.argtypes = [wintypes.HWND]
WIN.IsWindowVisible.restype = wintypes.BOOL
WIN.IsWindow.argtypes = [wintypes.HWND]
WIN.IsWindow.restype = wintypes.BOOL
WIN.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
WIN.GetClassNameW.restype = ctypes.c_int
WIN.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
WIN.GetCursorPos.restype = wintypes.BOOL
KERNEL.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
KERNEL.OpenProcess.restype = wintypes.HANDLE
KERNEL.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
KERNEL.WaitForSingleObject.restype = wintypes.DWORD
KERNEL.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
KERNEL.TerminateProcess.restype = wintypes.BOOL
KERNEL.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
]
KERNEL.CloseHandle.argtypes = [wintypes.HANDLE]
WIN.GetForegroundWindow.restype = wintypes.HWND
WIN.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
WIN.RegisterHotKey.restype = wintypes.BOOL
WIN.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
WIN.UnregisterHotKey.restype = wintypes.BOOL
WIN.WindowFromPoint.argtypes = [wintypes.POINT]
WIN.WindowFromPoint.restype = wintypes.HWND
WIN.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
WIN.GetAncestor.restype = wintypes.HWND

APP_NAME = "Dorganizer"
APP_DIR = Path(__file__).resolve().parent
APP_ICON = APP_DIR / "assets" / "dorganizer.png"
WINDOW_ICON = APP_ICON.with_suffix(".ico")
BROWSER_EXTENSION_DIR = (
    Path(sys.executable).resolve().parent / "browser-extension"
    if getattr(sys, "frozen", False) else APP_DIR / "browser-extension"
)
DOSOFT_RUNTIME_DIR = (
    Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)) / "dosoft"
    if getattr(sys, "frozen", False) else APP_DIR / "dosoft"
)
DOSOFT_CONTROL_DIR = Path(
    os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
) / "ArchiScanner" / "Dosoft"


@lru_cache(maxsize=2)
def load_window_icon(width, height):
    return win32gui.LoadImage(0, str(WINDOW_ICON), win32con.IMAGE_ICON, width, height, win32con.LR_LOADFROMFILE)


def set_native_window_icons(hwnd, app_id, switcher=False):
    # Keep the HICONs alive for the lifetime of the process.
    for kind, width, height in ((0, 49, 50), (1, 11, 12)):
        icon = load_window_icon(WIN.GetSystemMetrics(width), WIN.GetSystemMetrics(height))
        win32gui.SendMessage(hwnd, win32con.WM_SETICON, kind, icon)
    if not getattr(sys, "frozen", False):
        return
    try:
        store = propsys.SHGetPropertyStoreForWindow(hwnd)
        command = [sys.executable]
        if switcher:
            command.append("--switcher")
        for key, value in (
            (pscon.PKEY_AppUserModel_RelaunchCommand, subprocess.list2cmdline(command)),
            (pscon.PKEY_AppUserModel_RelaunchDisplayNameResource, "Dorganizer Switcher" if switcher else APP_NAME),
            (pscon.PKEY_AppUserModel_RelaunchIconResource, f"{sys.executable},-1"),
            (pscon.PKEY_AppUserModel_ID, app_id),
        ):
            store.SetValue(key, propsys.PROPVARIANTType(value))
        store.Commit()
    except pywintypes.com_error:
        pass


def _is_pid_running(pid):
    if not pid or pid <= 0:
        return False
    handle = KERNEL.OpenProcess(0x00101000, False, int(pid))
    if handle:
        try:
            return KERNEL.WaitForSingleObject(handle, 0) == 258
        finally:
            KERNEL.CloseHandle(handle)
    return ctypes.GetLastError() == 5


def _read_switcher_state():
    pid_file = DOSOFT_CONTROL_DIR / "switcher.pid"
    if not pid_file.exists():
        return None
    try:
        data = json.loads(pid_file.read_text(encoding="utf-8"))
        pid = int(data.get("pid", 0))
        hwnd = int(data.get("hwnd", 0))
        if _is_pid_running(pid) or (hwnd and WIN.IsWindow(hwnd)):
            return {"pid": pid, "hwnd": hwnd}
    except (OSError, ValueError, TypeError):
        pass
    return None


def _write_switcher_state(pid, hwnd=0):
    DOSOFT_CONTROL_DIR.mkdir(parents=True, exist_ok=True)
    pid_file = DOSOFT_CONTROL_DIR / "switcher.pid"
    tmp = pid_file.with_suffix(".pid.tmp")
    tmp.write_text(json.dumps({"pid": int(pid), "hwnd": int(hwnd or 0)}), encoding="utf-8")
    tmp.replace(pid_file)


def _write_control_flag(name):
    DOSOFT_CONTROL_DIR.mkdir(parents=True, exist_ok=True)
    (DOSOFT_CONTROL_DIR / name).write_text(str(os.getpid()), encoding="utf-8")


def _clear_control_flag(name):
    path = DOSOFT_CONTROL_DIR / name
    if path.exists():
        try:
            path.unlink()
        except OSError:
            pass


def _parse_parent_pid():
    for index, arg in enumerate(sys.argv):
        if arg == "--parent-pid" and index + 1 < len(sys.argv):
            try:
                return int(sys.argv[index + 1])
            except ValueError:
                return None
    return None


def _run_switcher_entrypoint():
    if not DOSOFT_RUNTIME_DIR.is_dir():
        raise FileNotFoundError(f"Switcher runtime folder is missing: {DOSOFT_RUNTIME_DIR}")
    os.chdir(DOSOFT_RUNTIME_DIR)
    sys.path.insert(0, str(DOSOFT_RUNTIME_DIR))
    from main import OrganizerApp, is_admin, run_as_admin
    if not is_admin():
        run_as_admin()
        raise SystemExit(0)

    # Windows elevation can start the switcher with a fresh environment. Recover
    # the bridge pairing code from the extension's generated local config.
    if not os.environ.get("ARCHISCANNER_BROWSER_BRIDGE_CODE"):
        try:
            pairing_config = json.loads(
                (BROWSER_EXTENSION_DIR / "pairing-code.json").read_text(encoding="utf-8")
            )
            pairing_code = pairing_config.get("pairing_code", "")
            if pairing_code:
                os.environ["ARCHISCANNER_BROWSER_BRIDGE_CODE"] = pairing_code
        except (OSError, ValueError, TypeError):
            pass
    os.environ.setdefault("ARCHISCANNER_BROWSER_BRIDGE_URL", "http://127.0.0.1:47651")

    existing = _read_switcher_state()
    if existing and existing["pid"] != os.getpid():
        _write_control_flag("stop-switcher.flag")
        deadline = time.monotonic() + 0.8
        while time.monotonic() < deadline and _is_pid_running(existing["pid"]):
            time.sleep(0.05)
        if _is_pid_running(existing["pid"]):
            handle = KERNEL.OpenProcess(1, False, existing["pid"])
            if handle:
                try:
                    KERNEL.TerminateProcess(handle, 0)
                finally:
                    KERNEL.CloseHandle(handle)
                time.sleep(0.2)
    _clear_control_flag("stop-switcher.flag")
    _clear_control_flag("show-switcher.flag")

    app_id = "Dorganizer.Windows.Switcher" if getattr(sys, "frozen", False) else "Dorganizer.Switcher"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    _write_switcher_state(os.getpid(), 0)
    switcher = OrganizerApp(parent_pid=_parse_parent_pid())
    root = switcher.gui.root

    def set_switcher_icons(event):
        if event.widget is root:
            hwnd = WIN.GetAncestor(root.winfo_id(), 2)  # GA_ROOT: Tk's outer window.
            if hwnd:
                set_native_window_icons(hwnd, app_id, switcher=True)
                _write_switcher_state(os.getpid(), hwnd)

    root.bind("<Map>", set_switcher_icons, add="+")
    try:
        switcher.gui.run()
    finally:
        existing = _read_switcher_state()
        if existing and existing["pid"] == os.getpid():
            _clear_control_flag("switcher.pid")


if __name__ == "__main__" and ("--switcher" in sys.argv or "--dosoft" in sys.argv):
    _run_switcher_entrypoint()
    sys.exit(0)

import keyring
import pyautogui
from PySide6.QtCore import QAbstractNativeEventFilter, QPoint, QLockFile, QMimeData, QSize, Qt, QTimer, QUrl, QThread, Signal
from PySide6.QtGui import QColor, QCursor, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QHeaderView, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QTableWidget, QKeySequenceEdit, QToolTip,
    QTableWidgetItem, QStyle, QToolButton, QVBoxLayout, QWidget,
)

from metamob import MetaMob, name_key
from model import CATALOG, ROOT, Store, merge, new_id, queue_for, record, set_selection
from overlay import Area
from presentation import AccentButton
from portraits import PORTRAIT_ROLE, PortraitDelegate, Portraits
from scanner import StoneCounter, capture, read_cursor_tooltip, window_rect
from browser_focus import BrowserFocusBridge

ROLE = Qt.ItemDataRole.UserRole
SUPPORT_URL = "https://ko-fi.com/nix818"
SEARCH_SETTLE_MS = 2100
POLL_INTERVAL_MS = 220
NOMINAL_SECONDS_PER_MONSTER = 3.0
NEXT_ACTION_COLOR = "#49c9b2"
MIN_SCAN_SPEED = 0.8
MAX_SCAN_SPEED = 1.2
SCAN_SPEED_STEP = 0.1
START_COUNTDOWN_SECONDS = 3
FAST_FARM_HOTKEY_ID = 0xA551
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
STYLE = """
QWidget { background:#202126; color:#f2f2e9; font:14px 'Segoe UI'; }
QLabel#title { font-size:30px; font-weight:bold; color:#f0cb72; }
QLabel#stage { color:#f0ca79; font-weight:bold; font-size:16px; }
QCheckBox { spacing:9px; }
QCheckBox::indicator { width:17px; height:17px; border:1px solid #a8b5a9;
  border-radius:4px; background:#282931; }
QCheckBox::indicator:hover { border-color:#f0cc72; }
QCheckBox::indicator:checked { border-color:#f0cc72; background:#f0cc72;
  image:url(CHECKMARK_PATH); }
QComboBox { padding-right:28px; }
QComboBox::down-arrow { image:url(CHEVRON_PATH); width:10px; height:6px; }
QComboBox::drop-down { subcontrol-origin:padding; subcontrol-position:top right;
  width:26px; border-left:1px solid #505361; }
QComboBox QAbstractItemView { background:#252f29; color:#f2f2e9;
  border:1px solid #566956; selection-background-color:#4b5d43; outline:0; padding:5px; }
QToolButton { color:#efdbad; background:#2e3038; border:1px solid #435749;
  border-radius:7px; padding:7px 11px; text-align:left; }
QToolButton:hover { background:#40424e; }
QTableWidget { background:#282931; alternate-background-color:#2e3038; border:1px solid #464958;
  border-radius:7px; gridline-color:#41434d; }
QHeaderView::section { background:#373943; color:#f5dfb4; padding:8px; border:0; font-weight:bold; }
QScrollBar:vertical { background:#19211b; width:10px; margin:0; }
QScrollBar::handle:vertical { background:#556a56; border-radius:5px; min-height:24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:none; }
QLabel#hint { color:#c4cdc2; }
QLabel#search { color:#f0cc72; font-weight:bold; }
QLabel#results { color:#a1cc7c; font-weight:bold; }
QPushButton, QLineEdit, QComboBox { background:#2c2e37; border:1px solid #505361;
  border-radius:7px; padding:8px 12px; }
QPushButton:hover { background:#414450; }
QPushButton#operation:checked { color:#ffe2a2; background:#4a3a29; border:2px solid #d5b16b; }
QPushButton#primary { background:#e8ae3a; color:#251e12; font-weight:bold; }
QPushButton#primary:hover { background:#f1d48e; }
QPushButton#next { background:#49c9b2; color:#10221e; border:1px solid #75e0cd; font-weight:bold; }
QPushButton#next:hover { background:#77dfcf; }
QPushButton#danger { background:#452a29; color:#ffd9d0; border-color:#80534d; }
QPushButton#danger:hover { background:#643b37; }
QPushButton#support { background:#571e31; color:#fff3f6; border-color:#ef506e; font-weight:bold; }
QPushButton#support:hover { background:#853147; border-color:#ff7890; }
QCheckBox#category { background:#30323b; padding:10px 14px; border:1px solid #565967; border-radius:8px; }
QCheckBox#category:checked { border-color:#e8ae3a; background:#403328; }
QListWidget::indicator { width:16px; height:16px; border:1px solid #9395a4; border-radius:4px; }
QListWidget::indicator:checked { border-color:#f0cc72; background:#f0cc72; image:url(CHECKMARK_PATH); }
QPushButton:focus, QComboBox:focus, QLineEdit:focus { border:1px solid #e8ae3a; }
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#danger:disabled,
QPushButton#support:disabled { background:#262c26; color:#a0a89f; border-color:#3a453a; }
QListWidget { background:#272930; border:1px solid #464958; border-radius:8px; padding:6px; }
QListWidget::item { padding:4px; }
QListWidget::item:selected { background:#494150; }
QProgressBar { text-align:center; border:1px solid #505361; border-radius:5px; }
QProgressBar::chunk { background:#677e50; }
""".replace("CHEVRON_PATH", (ROOT / "assets" / "chevron.png").as_posix()).replace(
    "CHECKMARK_PATH", (ROOT / "assets" / "checkmark.png").as_posix()
)


def center(rect):
    x, y, width, height = rect
    return x + width // 2, y + height // 2


def root_at(point):
    handle = WIN.WindowFromPoint(wintypes.POINT(*point))
    return WIN.GetAncestor(handle, 2) if handle else None


def is_dofus(handle):
    if not handle:
        return False
    pid = wintypes.DWORD()
    WIN.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    process = KERNEL.OpenProcess(0x1000, False, pid.value)
    if not process:
        return False
    try:
        path = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(path))
        if not KERNEL.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(length)):
            return False
        return PureWindowsPath(path.value).name.casefold() == "dofus.exe"
    finally:
        KERNEL.CloseHandle(process)


def normalize_shortcut_text(value):
    return str(value or "").replace(" ", "").casefold()


def dosoft_reserved_shortcuts():
    reserved = {"tab", "²", "f1", "f5", "f10", "f12", "alt+left_click"}
    reserved.update(f"ctrl+f{index}" for index in range(1, 9))
    data_root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    settings_file = data_root / "ArchiScanner" / "Dosoft" / "settings.json"
    try:
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return reserved
    for key in ("prev_key", "next_key", "leader_key", "toggle_app_key", "refresh_key", "quit_key",
                "radial_menu_hotkey"):
        if settings.get(key):
            reserved.add(normalize_shortcut_text(settings[key]))
    for value in settings.get("cycle_row_binds", []):
        if value:
            reserved.add(normalize_shortcut_text(value))
    for value in settings.get("persistent_character_binds", {}).values():
        if value:
            reserved.add(normalize_shortcut_text(value))
    return reserved


class ScanPanel(QWidget):
    def closeEvent(self, event):
        self.owner.set_overlay_visible(False)
        event.accept()


class FastFarmHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callbacks):
        super().__init__()
        self.callbacks = callbacks

    def nativeEventFilter(self, event_type, message):
        native = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
        if native.message == WM_HOTKEY and native.wParam in self.callbacks:
            QTimer.singleShot(0, self.callbacks[native.wParam])
            return True, 0
        return False, 0


def detect_monster_name(text):
    def normalize(value):
        value = unicodedata.normalize("NFD", value.casefold())
        value = "".join(char for char in value if not unicodedata.combining(char))
        return re.sub(r"[^a-z0-9]+", " ", value).strip()

    lines = [normalize(line) for line in text.splitlines() if normalize(line)]
    words = normalize(text).split()
    matches = []
    for key, row in CATALOG.items():
        name = normalize(row["name"])
        if not name:
            continue
        if f" {name} " in f" {' '.join(words)} ":
            matches.append((1.0, key))
            continue
        name_words = name.split()
        windows = []
        for line in lines + [" ".join(words)]:
            tokens = line.split()
            for size in range(max(1, len(name_words) - 1), len(name_words) + 2):
                windows.extend(" ".join(tokens[start:start + size])
                               for start in range(max(0, len(tokens) - size + 1)))
        score = max((SequenceMatcher(None, name, candidate).ratio() for candidate in windows), default=0)
        matches.append((score, key))
    matches.sort(reverse=True)
    if not matches or matches[0][0] < 0.78:
        return None
    if len(matches) > 1 and matches[0][0] - matches[1][0] < 0.025:
        return None
    return matches[0][1]


class FastFarmDialog(QDialog):
    def __init__(self, candidate, cursor, tr, destination, notice=None, quantity=1,
                 submit_label=None, edit_mode=False):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Fast Farm")
        self.setStyleSheet("""
            QDialog { background: transparent; }
            QWidget#fastFarmCard { background: rgba(32,33,38,242); color:#f2f2e9;
                border:1px solid #49c9b2; border-radius:12px; }
            QLabel { background: transparent; }
            QComboBox, QSpinBox { background:#2c2e37; border:1px solid #505361;
                border-radius:7px; padding:8px; color:#f2f2e9; }
            QSpinBox { padding-right:25px; min-height:20px; }
            QSpinBox::up-button, QSpinBox::down-button {
                subcontrol-origin:border; subcontrol-position:right; width:20px;
                border-left:1px solid #505361; background:#3c404b; }
            QSpinBox::up-button { subcontrol-position:right top; border-top-right-radius:6px; }
            QSpinBox::down-button { subcontrol-position:right bottom; border-bottom-right-radius:6px; }
            QSpinBox::up-arrow { image:none; width:0; height:0;
                border-left:4px solid transparent; border-right:4px solid transparent;
                border-bottom:5px solid #f2f2e9; }
            QSpinBox::down-arrow { image:none; width:0; height:0;
                border-left:4px solid transparent; border-right:4px solid transparent;
                border-top:5px solid #f2f2e9; }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover { background:#555a68; }
            QPushButton { background:#2c2e37; border:1px solid #505361;
                border-radius:7px; padding:8px 12px; color:#f2f2e9; }
            QPushButton#fastFarmSubmit { background:#49c9b2; color:#10221e;
                border-color:#75e0cd; font-weight:bold; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        card = QWidget()
        card.setObjectName("fastFarmCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        known = CATALOG.get(candidate) if candidate else None
        title = QLabel(f"{known['name']}" if known else tr("Choose the detected monster", "Choisissez le monstre détecté"))
        title.setStyleSheet("font-size:16px; font-weight:bold; color:#f0cb72;")
        layout.addWidget(title)
        if edit_mode:
            help_text = tr("Correct the monster or quantity. MetaMob will be updated to match this entry.",
                           "Corrigez le monstre ou la quantité. MetaMob sera mis à jour selon cette ligne.")
        else:
            help_text = tr("Correct the match if needed, then enter the number of stones.",
                           "Corrigez le monstre si nécessaire, puis saisissez le nombre de pierres.")
        layout.addWidget(QLabel(help_text))
        if notice:
            help_label = QLabel(notice)
            help_label.setStyleSheet("color:#f0cc72; font-size:12px;")
            layout.addWidget(help_label)
        destination_label = QLabel(tr(f"MetaMob target: {destination}", f"Cible MetaMob : {destination}"))
        destination_label.setStyleSheet("color:#a9b3c3; font-size:12px;")
        layout.addWidget(destination_label)
        self.monster = QComboBox()
        self.monster.setEditable(True)
        self.monster.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.monster.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        for key, row in CATALOG.items():
            self.monster.addItem(row["name"], key)
        index = self.monster.findData(candidate)
        if index >= 0:
            self.monster.setCurrentIndex(index)
        else:
            self.monster.setCurrentIndex(-1)
            self.monster.setCurrentText("")
        layout.addWidget(self.monster)
        amount_row = QHBoxLayout()
        amount_row.addWidget(QLabel(tr("Captured", "Capturées")))
        self.quantity = QSpinBox()
        self.quantity.setRange(1, 99)
        self.quantity.setValue(quantity)
        self.quantity.setFixedWidth(78)
        self.quantity.lineEdit().returnPressed.connect(self.accept)
        amount_row.addWidget(self.quantity)
        amount_row.addStretch()
        layout.addLayout(amount_row)
        buttons = QHBoxLayout()
        cancel = QPushButton(tr("Cancel", "Annuler"))
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        submit = QPushButton(submit_label or tr("Add to MetaMob", "Ajouter à MetaMob"))
        submit.setObjectName("fastFarmSubmit")
        submit.setDefault(True)
        submit.clicked.connect(self.accept)
        buttons.addWidget(submit)
        layout.addLayout(buttons)
        root.addWidget(card)
        self.setFixedWidth(340)
        self.adjustSize()
        screen = QApplication.screenAt(QPoint(cursor[0], cursor[1])) or QApplication.primaryScreen()
        bounds = screen.availableGeometry()
        x = min(max(bounds.left() + 8, cursor[0] + 16), bounds.right() - self.width() - 8)
        y = min(max(bounds.top() + 8, cursor[1] + 16), bounds.bottom() - self.height() - 8)
        self.move(x, y)
        self.quantity.setFocus()
        self.quantity.selectAll()

    def selection(self):
        index = self.monster.findText(self.monster.currentText(), Qt.MatchFlag.MatchFixedString)
        key = self.monster.itemData(index) if index >= 0 else None
        return key, self.quantity.value()


class FastFarmProgressDialog(QDialog):
    def __init__(self, cursor, tr):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Fast Farm · recherche")
        self.setStyleSheet("""
            QDialog { background: transparent; }
            QWidget#fastFarmProgressCard { background: rgba(32,33,38,242); color:#f2f2e9;
                border:1px solid #49c9b2; border-radius:10px; }
            QLabel { background: transparent; color:#e8eee9; font-size:13px; }
            QProgressBar { background:#292c33; border:0; border-radius:2px; min-height:4px;
                max-height:4px; text-align:center; }
            QProgressBar::chunk { background:#49c9b2; border-radius:2px; }
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QWidget()
        card.setObjectName("fastFarmProgressCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(13, 9, 13, 9)
        layout.setSpacing(7)
        self.message = QLabel(tr("Searching around the cursor…", "Recherche autour du curseur…"))
        layout.addWidget(self.message)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        layout.addWidget(self.bar)
        outer.addWidget(card)
        self.setFixedWidth(245)
        self.adjustSize()
        screen = QApplication.screenAt(QPoint(cursor[0], cursor[1])) or QApplication.primaryScreen()
        bounds = screen.availableGeometry()
        x = min(max(bounds.left() + 8, cursor[0] + 16), bounds.right() - self.width() - 8)
        y = min(max(bounds.top() + 8, cursor[1] + 16), bounds.bottom() - self.height() - 8)
        self.move(x, y)


class FastFarmOCRWorker(QThread):
    result_ready = Signal(str, object, str)

    def __init__(self, fallback_cursor):
        super().__init__()
        self.fallback_cursor = fallback_cursor

    def run(self):
        try:
            text, _bounds, cursor = read_cursor_tooltip()
            self.result_ready.emit(text, cursor, "")
        except Exception as error:
            self.result_ready.emit("", self.fallback_cursor, str(error))


class App(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.state = store.state
        self.sessions = self.state["sessions"]
        self.state.setdefault("fast_farm_sessions", [])
        previous_fast_farm_session = self.state.get("fast_farm_current_session_id")
        if previous_fast_farm_session:
            for previous_session in self.state["fast_farm_sessions"]:
                if previous_session.get("id") == previous_fast_farm_session:
                    previous_session.setdefault("ended_at", datetime.now().isoformat(timespec="minutes"))
                    break
        self.fast_farm_session_id = new_id()
        self.state["fast_farm_current_session_id"] = self.fast_farm_session_id
        self.state["fast_farm_sessions"].insert(0, {
            "id": self.fast_farm_session_id,
            "started_at": datetime.now().isoformat(timespec="minutes"),
            "scan_count": 0,
        })
        self.store.save()
        self.active = self.clipboard = self.api = None
        self.quests = []
        self.portraits = Portraits(self)
        self.welcomed = False
        self.counter = StoneCounter()
        self.running = self.editing = False
        self.run_started_at = None
        self.run_start_cursor = 0
        try:
            self.scan_speed = min(MAX_SCAN_SPEED, max(
                MIN_SCAN_SPEED, float(self.state.get("scan_speed", 1.0))))
        except (TypeError, ValueError):
            self.scan_speed = 1.0
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.tick)
        self.quest_refresh_timer = QTimer(self)
        self.quest_refresh_timer.setInterval(5 * 60 * 1000)
        self.quest_refresh_timer.timeout.connect(self.refresh_quests_automatically)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(WINDOW_ICON)))
        bounds = QApplication.primaryScreen().availableGeometry()
        self.resize(min(680, bounds.width() - 24), min(610, bounds.height() - 70))
        self.move(bounds.left() + 12, bounds.top() + 12)
        self.overlay_visible = self.state.get("overlay_visible", bool(self.state["areas"]))
        self.areas = {}
        for name, default, tint in (("names", [110, 110, 180, 24], "#f0cc72"),
                                    ("grid", [110, 160, 230, 400], "#a1cc7c")):
            self.areas[name] = Area(self.state["areas"].get(name, default), tint)
            self.areas[name].hide()
        self.panel = ScanPanel(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.panel.owner = self
        self.panel.setWindowTitle(APP_NAME)
        self.panel_layout = QVBoxLayout(self.panel)
        self.panel_layout.setContentsMargins(6, 4, 6, 4)
        self.panel_layout.setSpacing(4)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(24, 20, 24, 20)
        self.layout.setSpacing(12)
        self.hotkey_registered = False
        self.fast_farm_filter = None
        self.hotkey_callbacks = {}
        self.browser_hotkey_ids = set()
        self.browser_searches = {}
        self.dosoft_process = None
        self.dosoft_focus_attempts = 0
        self.fast_farm_busy = False
        self.fast_farm_worker = None
        self.fast_farm_progress = None
        self.sync_choosing = False
        if not self.state.get("browser_pairing_code"):
            self.state["browser_pairing_code"] = secrets.token_urlsafe(18)
            self.store.save()
        self.browser_pairing_file_error = ""
        try:
            BROWSER_EXTENSION_DIR.mkdir(parents=True, exist_ok=True)
            pairing_file = BROWSER_EXTENSION_DIR / "pairing-code.json"
            temporary_pairing_file = pairing_file.with_suffix(".json.tmp")
            temporary_pairing_file.write_text(
                json.dumps({"pairing_code": self.state["browser_pairing_code"]}),
                encoding="utf-8",
            )
            temporary_pairing_file.replace(pairing_file)
        except OSError as error:
            self.browser_pairing_file_error = str(error)
        self.browser_bridge = BrowserFocusBridge(self.state["browser_pairing_code"])
        try:
            self.browser_bridge.start()
            self.browser_bridge_status = "running"
        except OSError as error:
            self.browser_bridge_status = str(error)
        self.build()
        self.register_saved_fast_farm_hotkey()
        failed_browser_shortcuts = self.register_saved_browser_shortcuts()
        if failed_browser_shortcuts:
            self.browser_extension_status.setText(self.tr(
                f"Windows could not register {len(failed_browser_shortcuts)} saved browser shortcut(s). They may be used by another app.",
                f"Windows n’a pas pu enregistrer {len(failed_browser_shortcuts)} raccourci(s) navigateur. Ils sont peut-être utilisés par une autre application."
            ))
        QTimer.singleShot(0, self.load_saved_fast_farm_api)
        screen = QApplication.primaryScreen().availableGeometry()
        self.panel.adjustSize()
        self.panel.move(screen.right() - self.panel.width() - 20, screen.top() + 25)
        self.panel.hide()

    def tr(self, en, fr):
        return fr if self.state["language"] == "Français" else en

    @property
    def session(self):
        return self.sessions.get(self.active)

    def button(self, label, callback, primary=False, *, role="", hint="", icon=None, next_step=False):
        if primary or role == "support" or next_step:
            color = NEXT_ACTION_COLOR if next_step else "#e8ae3a" if primary else "#ff4165"
            button = AccentButton(label, color, resting=0.43 if role == "support" else 0)
        else:
            button = QPushButton(label)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setObjectName("next" if next_step else "primary" if primary else role)
        if icon is not None:
            button.setIcon(QApplication.style().standardIcon(icon))
        if hint:
            button.setToolTip(hint)
        button.clicked.connect(callback)
        return button

    def label(self, text="", name=""):
        widget = QLabel(text)
        widget.setObjectName(name)
        widget.setWordWrap(True)
        return widget

    def clear(self, layout):
        while layout.count():
            widget = layout.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

    def build(self):
        t = self.tr
        self.clear(self.layout)
        self.clear(self.panel_layout)
        header = QWidget()
        bar = QHBoxLayout(header)
        bar.setContentsMargins(0, 0, 0, 0)
        emblem = self.label()
        emblem.setPixmap(QIcon(str(APP_ICON)).pixmap(40, 40))
        bar.addWidget(emblem)
        bar.addWidget(self.label(APP_NAME, "title"), 1)
        language = QComboBox()
        language.addItems(["English", "Français"])
        language.setCurrentText(self.state["language"])
        language.currentTextChanged.connect(self.language)
        self.overlay_toggle = self.button("", lambda: self.set_overlay_visible(not self.overlay_visible))
        self.update_overlay_label()
        support = self.button(t("Support", "Soutenir"), self.open_support, role="support",
                              hint=t("Open Dorganizer’s Ko-fi page.",
                                     "Ouvrir la page Ko-fi de Dorganizer."))
        support.setIcon(QIcon(str(ROOT / "assets" / "kofi.png")))
        support.setIconSize(QSize(20, 20))
        if not self.support_url().isValid() or self.support_url().isEmpty():
            support.setEnabled(False)
            support.setToolTip(t("Donation page coming soon.", "Page de dons bientôt disponible."))
        bar.addWidget(support)
        self.dosoft_button = self.button(t("Switcher", "Comptes et onglets"), self.launch_dosoft,
                                         icon=QStyle.StandardPixmap.SP_ComputerIcon,
                                         hint=t("Open Dorganizer’s game and browser switcher.",
                                                "Ouvrir le basculeur de comptes et d’onglets de Dorganizer."))
        self.dosoft_button.setIcon(QIcon(str(APP_ICON)))
        bar.addWidget(self.dosoft_button)
        self.dosoft_stop_button = self.button("", self.stop_dosoft,
                                              role="danger", icon=QStyle.StandardPixmap.SP_MediaStop,
                                              hint=t("Stop the switcher and its shortcuts.",
                                                     "Arrêter le basculeur et ses raccourcis."))
        self.dosoft_stop_button.setFixedWidth(40)
        self.dosoft_stop_button.setEnabled(False)
        bar.addWidget(self.dosoft_stop_button)
        bar.addWidget(self.overlay_toggle)
        bar.addWidget(language)
        self.layout.addWidget(header)
        self.stage = self.label(name="stage")
        self.layout.addWidget(self.stage)
        self.pages = QStackedWidget()
        self.layout.addWidget(self.pages, 1)
        self.setup_page()
        self.scan_page()
        self.review_page()
        self.sync_page()
        self.welcome_page()
        self.panel_status = self.label()
        self.panel_status.setWordWrap(True)
        self.panel_status.setMinimumWidth(300)
        self.panel_status.setMaximumWidth(430)
        self.panel_eta = self.label(name="hint")
        self.panel_eta.setMinimumWidth(118)
        self.panel_eta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        status_row = QWidget()
        status_layout = QHBoxLayout(status_row)
        status_layout.setContentsMargins(2, 0, 2, 0)
        status_layout.setSpacing(8)
        status_layout.addWidget(self.panel_status, 1)
        status_layout.addWidget(self.panel_eta)
        controls_row = QWidget()
        controls_layout = QHBoxLayout(controls_row)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(6)
        self.adjust_button = self.button(t("Adjust areas", "Régler les zones"), self.adjust,
                                         icon=QStyle.StandardPixmap.SP_FileDialogDetailedView,
                                         next_step=True)
        self.run_button = self.button(t("Resume", "Reprendre"), self.toggle, True,
                                      icon=QStyle.StandardPixmap.SP_MediaPlay,
                                      hint=t("Pause or resume from this mini-window.",
                                             "Mettez en pause ou reprenez depuis cette mini-fenêtre."))
        self.speed_slower = self.button("−", lambda: self.change_scan_speed(-SCAN_SPEED_STEP),
                                        hint=t("Decrease scan speed.", "Ralentir le scan."))
        self.speed_slower.setAccessibleName(t("Decrease scan speed", "Ralentir le scan"))
        self.speed_label = self.label()
        self.speed_label.setMinimumWidth(104)
        self.speed_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.speed_faster = self.button("+", lambda: self.change_scan_speed(SCAN_SPEED_STEP),
                                        hint=t("Increase scan speed.", "Accélérer le scan."))
        self.speed_faster.setAccessibleName(t("Increase scan speed", "Accélérer le scan"))
        open_app = self.button(t("Open app", "Ouvrir l’application"), self.open_from_panel,
                               icon=QStyle.StandardPixmap.SP_DialogOpenButton)
        for widget in (self.adjust_button, self.run_button, self.speed_slower,
                       self.speed_label, self.speed_faster, open_app):
            controls_layout.addWidget(widget)
        self.update_speed_label()
        self.panel_layout.addWidget(status_row)
        self.panel_layout.addWidget(controls_row)
        self.go(0 if self.welcomed else 4)
        self.status(t("Ready", "Prêt"))

    def welcome_page(self):
        t = self.tr
        page = self.page()
        page.addWidget(self.label(t("Connect your MetaMob account", "Connectez votre compte MetaMob"), "title"))
        page.addWidget(self.label(t(
            "Your key loads monster portraits and lets you preview or send counts to your MetaMob quests.",
            "Votre clé charge les portraits et permet de prévisualiser ou d’envoyer les quantités vers vos quêtes."
        ), "hint"))
        page.addWidget(self.label(t("Get your API key", "Obtenir votre clé API"), "stage"))
        page.addWidget(self.label(t(
            "1. Sign in to MetaMob.\n2. Open Settings → API Key.\n3. Generate or copy your key and paste it below.",
            "1. Connectez-vous à MetaMob.\n2. Ouvrez Paramètres → Clé API.\n3. Générez ou copiez votre clé et collez-la ci-dessous."
        )))
        page.addWidget(self.button(t("Open MetaMob key instructions", "Voir les instructions MetaMob"),
                                   lambda: QDesktopServices.openUrl(QUrl("https://www.metamob.fr/help/api"))))
        self.welcome_key = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.welcome_key.setPlaceholderText(t("Paste a MetaMob key or use your saved key",
                                              "Collez une clé MetaMob ou utilisez la clé enregistrée"))
        self.welcome_key.setAccessibleName(t("MetaMob API key", "Clé API MetaMob"))
        self.welcome_key.returnPressed.connect(self.connect_welcome)
        page.addWidget(self.welcome_key)
        page.addWidget(self.label(t("Windows Credential Manager keeps your key on this PC.",
                                    "Le Gestionnaire d’informations d’identification Windows conserve la clé sur ce PC."), "hint"))
        page.addWidget(self.button(t("Connect and continue", "Connecter et continuer"), self.connect_welcome, True))
        page.addWidget(self.button(t("Continue offline", "Continuer hors ligne"), self.finish_welcome,
                                   hint=t("Scan locally. Connect later to load new portraits and sync.",
                                          "Scannez localement. Connectez-vous plus tard pour les nouveaux portraits et la synchronisation.")))
        page.addStretch()

    def connect_welcome(self):
        if self.refresh_quests(supplied_key=self.welcome_key.text().strip()):
            self.welcome_key.clear()
            self.finish_welcome()

    def finish_welcome(self):
        self.welcomed = True
        for area in self.areas.values():
            area.setVisible(self.overlay_visible)
        self.panel.setVisible(self.overlay_visible)
        self.go(0)

    @staticmethod
    def support_url():
        url = QUrl(SUPPORT_URL.strip())
        return url if url.scheme() == "https" and url.host() else QUrl()

    def open_support(self):
        url = self.support_url()
        if not url.isEmpty() and not QDesktopServices.openUrl(url):
            self.warn(self.tr("Could not open the donation page.", "Impossible d’ouvrir la page de dons."))

    def launch_dosoft(self):
        _clear_control_flag("stop-switcher.flag")
        if _read_switcher_state() is not None:
            _write_control_flag("show-switcher.flag")
            self.dosoft_stop_button.setEnabled(True)
            return
        if self.dosoft_process is not None and self.dosoft_process.poll() is None:
            self.dosoft_focus_attempts = 0
            QTimer.singleShot(300, self.focus_dosoft_window)
            return
        dosoft_dir = DOSOFT_RUNTIME_DIR
        if not dosoft_dir.is_dir():
            self.warn(self.tr("The switcher files are missing from this build.",
                              "Les fichiers du basculeur sont absents de cette version."))
            return
        if getattr(sys, "frozen", False):
            command = [sys.executable, "--switcher", "--parent-pid", str(os.getpid())]
            launch_cwd = Path(sys.executable).resolve().parent
        else:
            pythonw = Path(sys.executable).with_name("pythonw.exe")
            executable = pythonw if pythonw.exists() else Path(sys.executable)
            command = [str(executable), str(ROOT / "app.py"), "--switcher", "--parent-pid", str(os.getpid())]
            launch_cwd = ROOT
        try:
            dosoft_environment = os.environ.copy()
            dosoft_environment["ARCHISCANNER_BROWSER_BRIDGE_URL"] = "http://127.0.0.1:47651"
            dosoft_environment["ARCHISCANNER_BROWSER_BRIDGE_CODE"] = self.state["browser_pairing_code"]
            self.dosoft_process = subprocess.Popen(
                command, cwd=str(launch_cwd),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                env=dosoft_environment,
            )
            self.dosoft_focus_attempts = 0
            self.dosoft_stop_button.setEnabled(True)
            QTimer.singleShot(400, self.focus_dosoft_window)
        except OSError as error:
            self.warn(self.tr(f"Could not start the switcher: {error}", f"Impossible de démarrer le basculeur : {error}"))

    def focus_dosoft_window(self):
        state = _read_switcher_state()
        if state is not None and state.get("hwnd"):
            _write_control_flag("show-switcher.flag")
            self.dosoft_stop_button.setEnabled(True)
            return
        if self.dosoft_process is not None and self.dosoft_process.poll() is None:
            target_pid = self.dosoft_process.pid
            matches = []
            callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def inspect_window(handle, _parameter):
                pid = wintypes.DWORD()
                WIN.GetWindowThreadProcessId(handle, ctypes.byref(pid))
                if pid.value == target_pid and WIN.IsWindowVisible(handle):
                    length = WIN.GetWindowTextLengthW(handle)
                    title = ctypes.create_unicode_buffer(max(1, length + 1))
                    WIN.GetWindowTextW(handle, title, len(title))
                    class_name = ctypes.create_unicode_buffer(256)
                    WIN.GetClassNameW(handle, class_name, len(class_name))
                    hidden_tk_monitor = (
                        title.value.casefold() == "ttkmonitorwindow"
                        or class_name.value.casefold() == "ttkmonitorclass"
                    )
                    if title.value and not hidden_tk_monitor:
                        matches.append(handle)
                return True

            WIN.EnumWindows(callback_type(inspect_window), 0)
            if matches:
                WIN.ShowWindow(matches[0], 9)
                WIN.SetForegroundWindow(matches[0])
                self.dosoft_stop_button.setEnabled(True)
                return
        self.dosoft_focus_attempts += 1
        if self.dosoft_focus_attempts < 40:
            QTimer.singleShot(300, self.focus_dosoft_window)
        elif _read_switcher_state() is None:
            self.dosoft_stop_button.setEnabled(False)

    def stop_dosoft(self):
        _write_control_flag("stop-switcher.flag")
        process = self.dosoft_process
        self.dosoft_process = None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
        self.dosoft_stop_button.setEnabled(False)

    def language(self, text):
        self.pause()
        if self.editing:
            self.adjust()
        self.state["language"] = text
        self.store.save()
        current = self.pages.currentIndex()
        self.build()
        if current == 2:
            self.review()
        elif current:
            self.go(current)

    def page(self, sticky_footer=False):
        widget = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(widget)
        if sticky_footer:
            shell = QWidget()
            self.sync_footer = QVBoxLayout(shell)
            self.sync_footer.setContentsMargins(0, 0, 0, 0)
            self.sync_footer.setSpacing(8)
            self.sync_footer.addWidget(scroll, 1)
            self.pages.addWidget(shell)
        else:
            self.pages.addWidget(scroll)
        layout = QVBoxLayout(widget)
        layout.setSpacing(7)
        layout.setContentsMargins(0, 0, 0, 0)
        return layout

    def selection_fields(self, layout, kinds, steps):
        t = self.tr
        archi = QCheckBox(t("Archimonsters", "Archimonstres"), checked="archi" in kinds)
        boss = QCheckBox(t("Bosses", "Boss"), checked="boss" in kinds)
        types = QHBoxLayout()
        for box in (archi, boss):
            box.setObjectName("category")
            box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            types.addWidget(box, 1)
        layout.addLayout(types)
        disclosure = QToolButton(checkable=True)
        disclosure.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        disclosure.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(disclosure)
        options = QWidget()
        options_layout = QVBoxLayout(options)
        options_layout.setContentsMargins(6, 0, 6, 0)
        layout.addWidget(options)
        options.hide()
        grid = QGridLayout()
        boxes = {}
        for step in range(1, 20):
            box = QCheckBox(str(step), checked=step in steps)
            grid.addWidget(box, (step - 1) // 7, (step - 1) % 7)
            boxes[step] = box
        options_layout.addLayout(grid)
        actions = QHBoxLayout()
        actions.addWidget(self.button(t("Clear steps", "Effacer les étapes"),
                                      lambda: self.check_steps(boxes, False)))
        actions.addWidget(self.button(t("All steps", "Toutes les étapes"),
                                      lambda: self.check_steps(boxes, True)))
        actions.addStretch()
        options_layout.addLayout(actions)

        def update_disclosure(*_):
            selected = sum(box.isChecked() for box in boxes.values())
            disclosure.setText(t(f"Quest steps · {selected}/19 selected",
                                 f"Étapes de quête · {selected}/19 sélectionnées"))
            disclosure.setArrowType(Qt.ArrowType.DownArrow if disclosure.isChecked() else Qt.ArrowType.RightArrow)

        disclosure.toggled.connect(options.setVisible)
        disclosure.toggled.connect(update_disclosure)
        for box in boxes.values():
            box.toggled.connect(update_disclosure)
        update_disclosure()
        return {"archi": archi, "boss": boss}, boxes

    @staticmethod
    def check_steps(boxes, checked):
        for box in boxes.values():
            box.setChecked(checked)

    def setup_page(self):
        t = self.tr
        page = self.page()
        page.addWidget(self.label(t("Open Dofus and show the inventory or bank. Position both frames before scanning.",
                                    "Ouvrez Dofus et affichez l’inventaire ou la banque. Placez les deux cadres avant le scan."), "hint"))
        self.fast_farm_overview = self.label(name="hint")
        page.addWidget(self.fast_farm_overview)
        self.build_fast_farm_section(page)
        self.build_browser_focus_section(page)
        legend = QHBoxLayout()
        for title, detail, border in (
            (t("Gold frame", "Cadre doré"), t("Center it on the Dofus search field.",
                                            "Centrez-le sur le champ de recherche Dofus."), "#f0cc72"),
            (t("Green frame", "Cadre vert"), t("Fit it around the visible item slots.",
                                             "Ajustez-le autour des cases d’objets visibles."), "#a1cc7c"),
        ):
            card = QWidget()
            card.setObjectName("areaLegend")
            card.setStyleSheet(f"QWidget#areaLegend {{ border:1px solid {border}; border-radius:8px; }}")
            column = QVBoxLayout(card)
            column.setContentsMargins(12, 9, 12, 9)
            heading = self.label(title)
            heading.setStyleSheet(f"color:{border}; font-weight:bold;")
            column.addWidget(heading)
            column.addWidget(self.label(detail, "hint"))
            legend.addWidget(card, 1)
        page.addLayout(legend)
        page.addWidget(self.button(t("Position scan areas", "Positionner les zones"), self.adjust,
                                   hint=t("Drag the frames, resize their edges, then click Done.",
                                          "Déplacez les cadres, redimensionnez-les puis cliquez sur Terminé."),
                                   icon=QStyle.StandardPixmap.SP_FileDialogDetailedView,
                                   next_step=True))
        self.scan_name = QLineEdit()
        self.scan_name.setPlaceholderText(t("Scan name, e.g. Inventory – Banana",
                                            "Nom du scan, p. ex. Inventaire – Banana"))
        self.scan_name.setAccessibleName(t("Scan name", "Nom du scan"))
        page.addWidget(self.scan_name)
        self.fields = self.selection_fields(page, ["archi"], range(1, 20))
        self.create_button = self.button(t("Create scan", "Créer le scan"), self.create, True,
                                         hint=t("Save this selection and open the scan controls.",
                                                "Enregistrer cette sélection et ouvrir les commandes du scan."),
                                         icon=QStyle.StandardPixmap.SP_FileDialogNewFolder)
        self.selection_hint = self.label(name="hint")
        page.addWidget(self.selection_hint)
        page.addWidget(self.create_button)
        self.scan_name.textChanged.connect(self.update_selection_hint)
        for group in self.fields:
            for box in group.values():
                box.toggled.connect(self.update_selection_hint)
        self.update_selection_hint()
        self.saved_title = self.label(t("Saved scans · most recent first",
                                        "Scans enregistrés · le plus récent en premier"), "stage")
        page.addWidget(self.saved_title)
        self.saved = QTableWidget(0, 3)
        self.saved.setHorizontalHeaderLabels([
            t("Scan", "Scan"), t("Progress", "Progression"), t("Results", "Résultats")
        ])
        self.saved.verticalHeader().setVisible(False)
        self.saved.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.saved.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.saved.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.saved.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.saved.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.saved.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.saved.setAlternatingRowColors(True)
        self.saved.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.saved.setMinimumHeight(190)
        self.saved.verticalHeader().setDefaultSectionSize(52)
        self.saved.cellClicked.connect(self.open_saved_row)
        page.addWidget(self.saved, 1)
        self.saved_hint = self.label(name="hint")
        page.addWidget(self.saved_hint)

    def build_fast_farm_section(self, page):
        t = self.tr
        self.fast_farm_disclosure = QToolButton(checkable=True)
        self.fast_farm_disclosure.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.fast_farm_disclosure.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.fast_farm_disclosure.setText(t("Fast Farm · quick capture shortcut",
                                            "Fast Farm · raccourci de capture rapide"))
        self.fast_farm_disclosure.setArrowType(Qt.ArrowType.RightArrow)
        page.addWidget(self.fast_farm_disclosure)
        self.fast_farm_options = QWidget()
        options = QVBoxLayout(self.fast_farm_options)
        options.setContentsMargins(8, 0, 8, 8)
        options.setSpacing(6)
        options.addWidget(self.label(t(
            "Hover a soul stone, press your shortcut, correct the detected monster if needed, and enter the captured quantity. Fast Farm adds it directly to the quest selected below.",
            "Survolez une pierre d’âme, utilisez votre raccourci, corrigez le monstre si besoin, puis saisissez la quantité. Fast Farm l’ajoute directement à la quête choisie ci-dessous."
        ), "hint"))
        api_row = QHBoxLayout()
        self.fast_farm_key = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.fast_farm_key.setAccessibleName(t("MetaMob API key for Fast Farm", "Clé API MetaMob pour Fast Farm"))
        self.fast_farm_key.setPlaceholderText(t(
            "Paste MetaMob API key · saved key can be reused", "Collez la clé API MetaMob · la clé enregistrée peut être réutilisée"
        ))
        self.fast_farm_key.returnPressed.connect(self.connect_fast_farm_api)
        api_row.addWidget(self.fast_farm_key, 1)
        self.fast_farm_connect_button = self.button(t("Load quests", "Charger les quêtes"),
                                                   self.connect_fast_farm_api,
                                                   icon=QStyle.StandardPixmap.SP_DialogApplyButton)
        api_row.addWidget(self.fast_farm_connect_button)
        options.addLayout(api_row)
        self.fast_farm_api_status = self.label(name="hint")
        options.addWidget(self.fast_farm_api_status)
        target_form = QFormLayout()
        self.fast_farm_target_form = QWidget()
        self.fast_farm_target_form.setLayout(target_form)
        self.fast_farm_server = QComboBox()
        self.fast_farm_quest = QComboBox()
        self.fast_farm_server.setAccessibleName(t("Fast Farm server", "Serveur Fast Farm"))
        self.fast_farm_quest.setAccessibleName(t("Fast Farm MetaMob quest", "Quête MetaMob Fast Farm"))
        self.fast_farm_server.currentIndexChanged.connect(self.update_fast_farm_quests)
        self.fast_farm_quest.currentIndexChanged.connect(self.remember_fast_farm_target)
        self.fast_farm_quest.activated.connect(self.remember_fast_farm_target)
        target_form.addRow(t("Fast Farm server", "Serveur Fast Farm"), self.fast_farm_server)
        target_form.addRow(t("Quest to update", "Quête à mettre à jour"), self.fast_farm_quest)
        options.addWidget(self.fast_farm_target_form)
        self.fast_farm_target_form.hide()
        shortcut_row = QHBoxLayout()
        self.fast_farm_shortcut = QKeySequenceEdit()
        self.fast_farm_shortcut.setMaximumSequenceLength(1)
        self.fast_farm_shortcut.setClearButtonEnabled(True)
        self.fast_farm_shortcut.setAccessibleName(t("Fast Farm global shortcut", "Raccourci global Fast Farm"))
        self.fast_farm_shortcut.setToolTip(t("Click here, press your chosen modifier and key, then save.",
                                             "Cliquez ici, appuyez sur la combinaison souhaitée, puis enregistrez-la."))
        saved_shortcut = self.state.get("fast_farm_hotkey", "")
        if saved_shortcut:
            self.fast_farm_shortcut.setKeySequence(QKeySequence(saved_shortcut))
        shortcut_row.addWidget(self.fast_farm_shortcut, 1)
        shortcut_row.addWidget(self.button(t("Save shortcut", "Enregistrer le raccourci"),
                                           self.register_fast_farm_hotkey,
                                           icon=QStyle.StandardPixmap.SP_DialogApplyButton))
        options.addLayout(shortcut_row)
        self.fast_farm_status = self.label(name="hint")
        options.addWidget(self.fast_farm_status)
        self.fast_farm_session_count_label = self.label(name="stage")
        options.addWidget(self.fast_farm_session_count_label)
        options.addWidget(self.label(t(
            "History is grouped by app session. Double-click a recent entry to correct it in MetaMob.",
            "L’historique est regroupé par session de l’application. Double-cliquez sur une entrée récente pour la corriger dans MetaMob."
        ), "hint"))
        self.fast_farm_history_table = QTableWidget(0, 4)
        self.fast_farm_history_table.setHorizontalHeaderLabels([
            t("Time", "Heure"), t("Monster", "Monstre"), t("Captured", "Capturé"), t("Result", "Résultat")
        ])
        self.fast_farm_history_table.verticalHeader().setVisible(False)
        self.fast_farm_history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.fast_farm_history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.fast_farm_history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.fast_farm_history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.fast_farm_history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.fast_farm_history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.fast_farm_history_table.setAlternatingRowColors(True)
        self.fast_farm_history_table.setMinimumHeight(120)
        self.fast_farm_history_table.verticalHeader().setDefaultSectionSize(34)
        self.fast_farm_history_table.cellDoubleClicked.connect(self.edit_fast_farm_history)
        options.addWidget(self.fast_farm_history_table)
        page.addWidget(self.fast_farm_options)
        self.fast_farm_options.hide()
        self.fast_farm_disclosure.toggled.connect(self.fast_farm_options.setVisible)
        self.fast_farm_disclosure.toggled.connect(self.update_fast_farm_disclosure)
        self.update_fast_farm_disclosure(False)
        self.refresh_fast_farm_history()
        self.update_fast_farm_target_choices()
        self.update_fast_farm_status()

    def build_browser_focus_section(self, page):
        t = self.tr
        self.browser_focus_disclosure = QToolButton(checkable=True)
        self.browser_focus_disclosure.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.browser_focus_disclosure.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.browser_focus_disclosure.setText(t("Browser page shortcuts", "Raccourcis vers des pages du navigateur"))
        self.browser_focus_disclosure.setArrowType(Qt.ArrowType.RightArrow)
        page.addWidget(self.browser_focus_disclosure)
        self.browser_focus_options = QWidget()
        options = QVBoxLayout(self.browser_focus_options)
        options.setContentsMargins(8, 0, 8, 8)
        options.setSpacing(6)
        options.addWidget(self.label(t(
            "Give each saved page its own shortcut. The extension checks Chrome and Edge, focuses a matching tab, or opens the URL after both browsers confirm there is no match.",
            "Attribuez un raccourci à chaque page enregistrée. L’extension vérifie Chrome et Edge, active l’onglet correspondant ou ouvre l’adresse après confirmation qu’aucun onglet ne correspond."
        ), "hint"))
        pairing_row = QHBoxLayout()
        pairing_row.addWidget(self.button(t("Open extension folder", "Ouvrir le dossier de l’extension"),
                                          lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(
                                              str(BROWSER_EXTENSION_DIR))),
                                          icon=QStyle.StandardPixmap.SP_DirOpenIcon))
        options.addLayout(pairing_row)
        self.browser_extension_status = self.label(name="hint")
        if self.browser_pairing_file_error:
            connection_message = t(
                f"Could not prepare automatic extension connection: {self.browser_pairing_file_error}",
                f"Impossible de préparer la connexion automatique de l’extension : {self.browser_pairing_file_error}"
            )
        elif self.browser_bridge_status != "running":
            connection_message = t(
                f"Could not start the local browser bridge: {self.browser_bridge_status}",
                f"Impossible de démarrer le pont navigateur local : {self.browser_bridge_status}"
            )
        else:
            connection_message = t(
                "The extension connects automatically when it is loaded from this folder.",
                "L’extension se connecte automatiquement lorsqu’elle est chargée depuis ce dossier."
            )
        self.browser_extension_status.setText(connection_message)
        options.addWidget(self.browser_extension_status)
        self.browser_page_rows = QVBoxLayout()
        self.browser_page_rows.setSpacing(5)
        options.addLayout(self.browser_page_rows)
        options.addWidget(self.button(t("＋ Add page and shortcut", "＋ Ajouter une page et un raccourci"),
                                      self.add_browser_page, icon=QStyle.StandardPixmap.SP_FileDialogNewFolder))
        self.browser_focus_options.hide()
        page.addWidget(self.browser_focus_options)
        self.browser_focus_disclosure.toggled.connect(self.browser_focus_options.setVisible)
        self.browser_focus_disclosure.toggled.connect(
            lambda opened: self.browser_focus_disclosure.setArrowType(
                Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow))
        self.render_browser_page_rows()

    def add_browser_page(self):
        self.state.setdefault("browser_pages", []).append({"url": "", "shortcut": ""})
        self.store.save()
        self.render_browser_page_rows()

    def render_browser_page_rows(self):
        while self.browser_page_rows.count():
            item = self.browser_page_rows.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        t = self.tr
        for index, entry in enumerate(self.state.setdefault("browser_pages", [])):
            row = QWidget()
            layout = QGridLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            url = QLineEdit(entry.get("url", ""))
            url.setPlaceholderText(t("https://example.com/your-page", "https://exemple.fr/votre-page"))
            shortcut = QKeySequenceEdit()
            shortcut.setMaximumSequenceLength(1)
            shortcut.setClearButtonEnabled(True)
            if entry.get("shortcut"):
                shortcut.setKeySequence(QKeySequence(entry["shortcut"]))
            save = self.button(t("Save", "Enregistrer"),
                               lambda _checked=False, i=index, u=url, s=shortcut: self.save_browser_page(i, u, s),
                               icon=QStyle.StandardPixmap.SP_DialogSaveButton)
            remove = self.button("×", lambda _checked=False, i=index: self.remove_browser_page(i))
            remove.setFixedWidth(36)
            layout.addWidget(url, 0, 0, 1, 3)
            layout.addWidget(shortcut, 1, 0, 1, 2)
            layout.addWidget(save, 1, 2)
            layout.addWidget(remove, 0, 3, 2, 1)
            self.browser_page_rows.addWidget(row)

    def save_browser_page(self, index, url_field, shortcut_field):
        url = url_field.text().strip()
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            self.browser_extension_status.setText(self.tr(
                "Enter a complete http:// or https:// page URL.",
                "Saisissez une adresse complète commençant par http:// ou https://."
            ))
            return
        sequence = shortcut_field.keySequence()
        try:
            modifiers, virtual_key, text = self.hotkey_parts(sequence)
        except ValueError as error:
            self.browser_extension_status.setText(str(error))
            return
        normalized = normalize_shortcut_text(text)
        if normalized in dosoft_reserved_shortcuts():
            self.browser_extension_status.setText(self.tr(
                "That key is reserved for the switcher’s default controls. Choose another shortcut.",
                "Cette touche est réservée aux commandes par défaut du basculeur. Choisissez un autre raccourci."
            ))
            return
        if normalize_shortcut_text(self.state.get("fast_farm_hotkey", "")) == normalized:
            self.browser_extension_status.setText(self.tr(
                "That shortcut is already used by Fast Farm.", "Ce raccourci est déjà utilisé par Fast Farm."
            ))
            return
        for other_index, entry in enumerate(self.state["browser_pages"]):
            if other_index != index and normalize_shortcut_text(entry.get("shortcut", "")) == normalized:
                self.browser_extension_status.setText(self.tr(
                    "Each browser page needs a different shortcut.", "Chaque page doit avoir un raccourci différent."
                ))
                return
        self.state["browser_pages"][index] = {"url": url, "shortcut": text}
        self.store.save()
        failed = self.register_saved_browser_shortcuts()
        if failed:
            self.browser_extension_status.setText(self.tr(
                f"Saved the page, but Windows could not register {len(failed)} shortcut(s). A key may already be used by another app.",
                f"Page enregistrée, mais Windows n’a pas pu enregistrer {len(failed)} raccourci(s). Une touche est peut-être déjà utilisée."
            ))
        else:
            self.browser_extension_status.setText(self.tr(
                f"Saved {text} for {url}.", f"Raccourci {text} enregistré pour {url}."
            ))

    def remove_browser_page(self, index):
        pages = self.state.setdefault("browser_pages", [])
        if 0 <= index < len(pages):
            pages.pop(index)
            self.store.save()
            self.register_saved_browser_shortcuts()
            self.render_browser_page_rows()

    def register_saved_browser_shortcuts(self):
        failed = []
        for hotkey_id in self.browser_hotkey_ids:
            WIN.UnregisterHotKey(None, hotkey_id)
            self.hotkey_callbacks.pop(hotkey_id, None)
        self.browser_hotkey_ids.clear()
        for index, entry in enumerate(self.state.get("browser_pages", [])):
            sequence = QKeySequence(entry.get("shortcut", ""))
            if sequence.isEmpty() or not entry.get("url"):
                continue
            try:
                modifiers, virtual_key, _ = self.hotkey_parts(sequence)
            except ValueError:
                continue
            if normalize_shortcut_text(entry.get("shortcut")) in dosoft_reserved_shortcuts():
                failed.append(entry.get("shortcut", ""))
                continue
            hotkey_id = 0xA600 + index
            if WIN.RegisterHotKey(None, hotkey_id, modifiers | MOD_NOREPEAT, virtual_key):
                self.browser_hotkey_ids.add(hotkey_id)
                self.hotkey_callbacks[hotkey_id] = lambda url=entry["url"]: self.focus_browser_page(url)
            else:
                failed.append(entry.get("shortcut", ""))
        self.install_hotkey_filter()
        return failed

    def focus_browser_page(self, url):
        request_id = self.browser_bridge.focus_page(url)
        if request_id is None:
            self.browser_focus_notice(self.tr(
                "Browser connection is unavailable. No new page was opened.",
                "La connexion au navigateur est indisponible. Aucune nouvelle page n’a été ouverte."
            ))
            return
        self.browser_searches[request_id] = {
            "url": url, "deadline": monotonic() + 3.0, "first_match_at": None,
        }
        QTimer.singleShot(100, lambda seq=request_id: self.resolve_browser_page(seq))

    def resolve_browser_page(self, request_id):
        search = self.browser_searches.get(request_id)
        if search is None:
            return
        status = self.browser_bridge.search_status(request_id)
        now = monotonic()
        match = status["match"]
        if match is not None:
            if search["first_match_at"] is None:
                search["first_match_at"] = now
            # Give the second browser a brief chance to report a more recently
            # used matching tab, then activate the best result available.
            if not status["complete"] and now - search["first_match_at"] < 0.35 \
                    and now < search["deadline"]:
                QTimer.singleShot(80, lambda seq=request_id: self.resolve_browser_page(seq))
                return
            self.browser_searches.pop(request_id, None)
            activation_id = self.browser_bridge.activate_match(request_id, match)
            if activation_id is None:
                self.browser_focus_notice(self.tr(
                    "A matching tab was found, but the browser could not switch to it. No new page was opened.",
                    "Un onglet correspondant a été trouvé, mais le navigateur n’a pas pu l’activer. Aucune nouvelle page n’a été ouverte."
                ))
                return
            QTimer.singleShot(250, lambda aid=activation_id, seq=request_id, row=match, tries=0:
                              self.check_browser_activation(aid, seq, row, tries))
            return
        if status["complete"]:
            self.browser_searches.pop(request_id, None)
            QDesktopServices.openUrl(QUrl(search["url"]))
            return
        if now < search["deadline"]:
            QTimer.singleShot(120, lambda seq=request_id: self.resolve_browser_page(seq))
            return
        self.browser_searches.pop(request_id, None)
        self.browser_focus_notice(self.tr(
            "The browser extension did not answer, so no new page was opened. Check that it is enabled and paired in Chrome and Edge.",
            "L’extension navigateur n’a pas répondu : aucune nouvelle page n’a été ouverte. Vérifiez qu’elle est activée et associée dans Chrome et Edge."
        ))

    def check_browser_activation(self, activation_id, request_id, match, attempts):
        result = self.browser_bridge.activation_result(activation_id)
        if result is True:
            return
        if attempts >= 8:
            self.browser_focus_notice(self.tr(
                "A matching tab was found, but the browser did not confirm the switch. No duplicate page was opened.",
                "Un onglet correspondant a été trouvé, mais le navigateur n’a pas confirmé le changement. Aucune page en double n’a été ouverte."
            ))
            return
        if result is False:
            activation_id = self.browser_bridge.activate_match(request_id, match)
            if activation_id is None:
                self.browser_focus_notice(self.tr(
                    "A matching tab was found, but the browser could not switch to it. No new page was opened.",
                    "Un onglet correspondant a été trouvé, mais le navigateur n’a pas pu l’activer. Aucune nouvelle page n’a été ouverte."
                ))
                return
        QTimer.singleShot(250, lambda aid=activation_id, seq=request_id, row=match, tries=attempts + 1:
                          self.check_browser_activation(aid, seq, row, tries))

    def browser_focus_notice(self, message):
        QToolTip.showText(QCursor.pos(), message)

    def install_hotkey_filter(self):
        if self.fast_farm_filter is None:
            self.fast_farm_filter = FastFarmHotkeyFilter(self.hotkey_callbacks)
            QApplication.instance().installNativeEventFilter(self.fast_farm_filter)
        else:
            self.fast_farm_filter.callbacks = self.hotkey_callbacks

    def update_fast_farm_disclosure(self, opened):
        self.fast_farm_disclosure.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        session = next((row for row in self.state.get("fast_farm_sessions", [])
                        if row.get("id") == self.fast_farm_session_id), None)
        count = int((session or {}).get("scan_count", 0))
        self.fast_farm_disclosure.setText(self.tr(
            f"Fast Farm · quick capture · {count} scans this session",
            f"Fast Farm · capture rapide · {count} scans cette session"
        ))
        if hasattr(self, "fast_farm_session_count_label"):
            self.fast_farm_session_count_label.setText(self.tr(
                f"This app session · {count} scans launched",
                f"Cette session de l’application · {count} scans lancés"
            ))

    def update_fast_farm_status(self, message=None):
        if message:
            self.fast_farm_status.setText(message)
            return
        shortcut = self.state.get("fast_farm_hotkey", "")
        target = self.state.get("fast_farm_target")
        status = []
        if self.api is None:
            status.append(self.tr("Enter your MetaMob API key below to load your server and quests.",
                                  "Saisissez votre clé API MetaMob ci-dessous pour charger vos serveurs et quêtes."))
        elif not self.quests:
            status.append(self.tr("No active MetaMob quests were found.", "Aucune quête MetaMob active trouvée."))
        elif not target:
            status.append(self.tr("Select the server and quest Fast Farm should update.",
                                  "Choisissez le serveur et la quête à mettre à jour avec Fast Farm."))
        else:
            status.append(self.tr(f"Target: {target.get('label', target.get('slug', 'MetaMob'))}",
                                  f"Cible : {target.get('label', target.get('slug', 'MetaMob'))}"))
        if shortcut:
            status.append(self.tr(f"Shortcut {shortcut} saved", f"Raccourci {shortcut} enregistré"))
        else:
            status.append(self.tr("Choose a shortcut with Ctrl, Alt, or Windows plus a key, then save it.",
                                  "Choisissez un raccourci avec Ctrl, Alt ou Windows et une touche, puis enregistrez-le."))
        self.fast_farm_status.setText(" · ".join(status))
        if hasattr(self, "fast_farm_api_status"):
            if self.api is not None:
                self.fast_farm_api_status.setText(self.tr(
                    "MetaMob key saved on this PC · quests refresh automatically every five minutes.",
                    "Clé MetaMob enregistrée sur ce PC · actualisation automatique des quêtes toutes les cinq minutes."
                ))
            elif keyring.get_password("ArchiScanner", "metamob"):
                self.fast_farm_api_status.setText(self.tr(
                    "A saved MetaMob key was found. Click Load quests to reuse it.",
                    "Une clé MetaMob enregistrée a été trouvée. Cliquez sur Charger les quêtes pour la réutiliser."
                ))
            else:
                self.fast_farm_api_status.setText(self.tr(
                    "Your API key is stored securely in Windows Credential Manager after connection.",
                    "Après connexion, votre clé API est conservée dans le Gestionnaire d’informations d’identification Windows."
                ))
        if hasattr(self, "fast_farm_overview"):
            if target:
                self.fast_farm_overview.setText(self.tr(
                    f"Fast Farm adds each entered capture directly to {target.get('label', target.get('slug', 'your MetaMob quest'))}.",
                    f"Fast Farm ajoute chaque capture saisie directement à {target.get('label', target.get('slug', 'votre quête MetaMob'))}."
                ))
            else:
                self.fast_farm_overview.setText(self.tr(
                    "Fast Farm: hover an archi/boss soul stone, press your shortcut, enter the count, and add it directly to MetaMob. Select its target in Fast Farm below.",
                    "Fast Farm : survolez une pierre d’âme d’archi/boss, utilisez votre raccourci, saisissez le nombre et ajoutez-le directement à MetaMob. Choisissez la cible Fast Farm ci-dessous."
                ))

    def refresh_fast_farm_history(self):
        history = self.state.get("fast_farm_history", [])
        self.fast_farm_history_table.setRowCount(0)
        sessions = self.state.get("fast_farm_sessions", [])

        def add_session_header(label):
            row = self.fast_farm_history_table.rowCount()
            self.fast_farm_history_table.insertRow(row)
            header = QTableWidgetItem(label)
            header.setBackground(QColor("#363943"))
            header.setForeground(QColor("#f0cb72"))
            self.fast_farm_history_table.setItem(row, 0, header)
            self.fast_farm_history_table.setSpan(row, 0, 1, 4)

        def add_history_entry(entry):
            row = self.fast_farm_history_table.rowCount()
            self.fast_farm_history_table.insertRow(row)
            values = (entry.get("time", ""), entry.get("name", ""),
                      str(entry.get("quantity", "")), entry.get("result", ""))
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setData(Qt.ItemDataRole.UserRole, entry.get("id", ""))
                self.fast_farm_history_table.setItem(row, column, cell)

        remaining = list(history)
        for session in sessions:
            session_id = session.get("id")
            entries = [entry for entry in remaining if entry.get("session_id") == session_id]
            remaining = [entry for entry in remaining if entry.get("session_id") != session_id]
            if not entries and not session.get("scan_count"):
                continue
            started = str(session.get("started_at", "")).replace("T", " ")
            label = self.tr("App session", "Session de l’application")
            if started:
                label += f" · {started}"
            label += self.tr(
                f" · {session.get('scan_count', 0)} scans launched",
                f" · {session.get('scan_count', 0)} scans lancés"
            )
            add_session_header(label)
            for entry in entries:
                add_history_entry(entry)

        if remaining:
            add_session_header(self.tr(
                "Older entries · read-only (original MetaMob quest was not saved)",
                "Anciennes entrées · lecture seule (la quête MetaMob d’origine n’a pas été enregistrée)"
            ))
            for entry in remaining:
                add_history_entry(entry)

    def edit_fast_farm_history(self, row, _column):
        item = self.fast_farm_history_table.item(row, 1)
        if item is None:
            return
        entry_id = item.data(Qt.ItemDataRole.UserRole)
        entry = next((row for row in self.state.get("fast_farm_history", [])
                      if row.get("id") == entry_id), None)
        if entry is None:
            return
        target = entry.get("target") or {}
        if not target.get("slug"):
            self.fast_farm_notice(self.tr(
                "This entry has no saved MetaMob target, so it cannot be updated safely.",
                "Cette ligne n’a pas de cible MetaMob enregistrée ; elle ne peut pas être modifiée sans risque."
            ))
            return
        if self.api is None:
            if not self.refresh_quests(quiet=True):
                self.fast_farm_notice(self.tr(
                    "Connect MetaMob before correcting a capture.",
                    "Connectez MetaMob avant de corriger une capture."
                ))
                return
        pointer = QCursor.pos()
        dialog = FastFarmDialog(
            entry.get("key"), (pointer.x(), pointer.y()), self.tr,
            target.get("label", target.get("slug", "MetaMob")),
            quantity=int(entry.get("quantity", 1)),
            submit_label=self.tr("Save and update MetaMob", "Enregistrer et mettre à jour MetaMob"),
            edit_mode=True,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            key, quantity = dialog.selection()
            if not key:
                self.fast_farm_notice(self.tr("Choose a monster from the list.",
                                              "Choisissez un monstre dans la liste."))
                return
            self.update_fast_farm_history_entry(entry, key, quantity)

    def remember_fast_farm_target(self, index):
        if index < 0:
            return
        server = self.fast_farm_server.currentData()
        slug = self.fast_farm_quest.itemData(index)
        if not server or not slug:
            return
        quest = next((item for item in self.quests if item.get("slug") == slug), None)
        target = {"server": server, "slug": slug, "label": self.fast_farm_quest.itemText(index)}
        if quest:
            target["parallel"] = quest.get("parallel_quests", [])
        self.state["fast_farm_target"] = target
        self.store.save()
        self.update_fast_farm_status()

    def update_fast_farm_target_choices(self):
        if not hasattr(self, "fast_farm_server"):
            return
        target = self.state.get("fast_farm_target") or {}
        if self.api is not None and target and not any(q.get("slug") == target.get("slug") for q in self.quests):
            target = {}
            self.state["fast_farm_target"] = None
            self.store.save()
        servers = {name_key(q["server"]["name"]): q["server"]["name"] for q in self.quests}
        self.fast_farm_server.blockSignals(True)
        self.fast_farm_server.clear()
        for key, label in sorted(servers.items()):
            self.fast_farm_server.addItem(label, key)
        server_index = self.fast_farm_server.findData(target.get("server"))
        self.fast_farm_server.setCurrentIndex(server_index)
        self.fast_farm_server.setEnabled(bool(servers))
        self.fast_farm_server.blockSignals(False)
        self.fast_farm_target_form.setVisible(bool(servers))
        self.update_fast_farm_quests()

    def connect_fast_farm_api(self):
        supplied_key = self.fast_farm_key.text().strip()
        if self.refresh_quests(supplied_key=supplied_key):
            self.fast_farm_key.clear()
            self.fast_farm_key.setPlaceholderText(self.tr(
                "Key saved · paste another only to change it", "Clé enregistrée · collez-en une autre uniquement pour la modifier"
            ))
            self.fast_farm_connect_button.setText(self.tr("Refresh quests", "Actualiser les quêtes"))

    def load_saved_fast_farm_api(self):
        if self.api is None and keyring.get_password("ArchiScanner", "metamob"):
            self.refresh_quests(quiet=True)

    def update_fast_farm_quests(self, *_):
        if not hasattr(self, "fast_farm_quest"):
            return
        server = self.fast_farm_server.currentData()
        target = self.state.get("fast_farm_target") or {}
        self.fast_farm_quest.blockSignals(True)
        self.fast_farm_quest.clear()
        for quest in self.quests:
            if name_key(quest["server"]["name"]) != server:
                continue
            kind = quest["quest_template"]["quest_type"]["name"].get("fr", "")
            name = quest.get("character_name") or kind
            label = f"{name} · {quest['server']['name']} · {kind} · {quest['slug']}"
            self.fast_farm_quest.addItem(label, quest["slug"])
            self.fast_farm_quest.setItemData(self.fast_farm_quest.count() - 1,
                                             quest["server"]["game_version"]["name"],
                                             Qt.ItemDataRole.ToolTipRole)
        quest_index = (self.fast_farm_quest.findData(target.get("slug"))
                       if target.get("server") == server else -1)
        self.fast_farm_quest.setCurrentIndex(quest_index)
        self.fast_farm_quest.setEnabled(bool(server and self.fast_farm_quest.count()))
        self.fast_farm_quest.blockSignals(False)
        self.update_fast_farm_status()

    @staticmethod
    def hotkey_parts(sequence):
        text = sequence.toString(QKeySequence.SequenceFormat.PortableText)
        parts = [part.strip().casefold() for part in text.split("+") if part.strip()]
        if len(parts) < 2:
            raise ValueError("Choose a key together with Ctrl, Alt, or Windows.")
        modifiers = 0
        aliases = {
            "ctrl": 0x0002, "control": 0x0002, "alt": 0x0001, "shift": 0x0004,
            "meta": 0x0008, "win": 0x0008, "windows": 0x0008,
        }
        for modifier in parts[:-1]:
            if modifier not in aliases:
                raise ValueError("Use Ctrl, Alt, Shift, or Windows as shortcut modifiers.")
            modifiers |= aliases[modifier]
        if not modifiers & 0x000B:
            raise ValueError("Add Ctrl, Alt, or Windows so the shortcut works safely in Dofus.")
        key = parts[-1].upper()
        if len(key) == 1 and key.isalnum():
            virtual_key = ord(key)
        elif key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
            virtual_key = 0x70 + int(key[1:]) - 1
        else:
            virtual_key = {
                "SPACE": 0x20, "TAB": 0x09, "INSERT": 0x2D, "DELETE": 0x2E,
                "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22,
                "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27,
            }.get(key)
        if virtual_key is None:
            raise ValueError("Choose a letter, number, function key, or navigation key.")
        return modifiers, virtual_key, text

    def register_fast_farm_hotkey(self):
        sequence = self.fast_farm_shortcut.keySequence()
        if sequence.isEmpty():
            if self.hotkey_registered:
                WIN.UnregisterHotKey(None, FAST_FARM_HOTKEY_ID)
                self.hotkey_registered = False
            self.hotkey_callbacks.pop(FAST_FARM_HOTKEY_ID, None)
            self.install_hotkey_filter()
            self.state["fast_farm_hotkey"] = ""
            self.store.save()
            self.update_fast_farm_status()
            return
        try:
            modifiers, virtual_key, text = self.hotkey_parts(sequence)
        except ValueError as error:
            self.update_fast_farm_status(str(error))
            return
        if normalize_shortcut_text(text) in dosoft_reserved_shortcuts():
            self.update_fast_farm_status(self.tr(
                "That shortcut is reserved by the switcher. Choose another.",
                "Ce raccourci est réservé par le basculeur. Choisissez-en un autre."
            ))
            return
        previous = self.state.get("fast_farm_hotkey", "")
        if self.hotkey_registered:
            WIN.UnregisterHotKey(None, FAST_FARM_HOTKEY_ID)
            self.hotkey_registered = False
        self.hotkey_callbacks.pop(FAST_FARM_HOTKEY_ID, None)
        if not WIN.RegisterHotKey(None, FAST_FARM_HOTKEY_ID, modifiers | MOD_NOREPEAT, virtual_key):
            if previous:
                try:
                    old_modifiers, old_virtual_key, _ = self.hotkey_parts(QKeySequence(previous))
                    self.hotkey_registered = bool(WIN.RegisterHotKey(
                        None, FAST_FARM_HOTKEY_ID, old_modifiers | MOD_NOREPEAT, old_virtual_key
                    ))
                except ValueError:
                    pass
                if self.hotkey_registered:
                    self.hotkey_callbacks[FAST_FARM_HOTKEY_ID] = self.fast_farm_capture
                    self.install_hotkey_filter()
            self.update_fast_farm_status(self.tr(
                "Windows could not register that shortcut. It may already be used by another app; choose another.",
                "Windows n’a pas pu enregistrer ce raccourci. Il est peut-être déjà utilisé ; choisissez-en un autre."
            ))
            return
        self.hotkey_registered = True
        self.hotkey_callbacks[FAST_FARM_HOTKEY_ID] = self.fast_farm_capture
        self.install_hotkey_filter()
        self.state["fast_farm_hotkey"] = text
        self.store.save()
        self.update_fast_farm_status()

    def register_saved_fast_farm_hotkey(self):
        text = self.state.get("fast_farm_hotkey", "")
        if not text:
            self.update_fast_farm_status()
            return
        try:
            modifiers, virtual_key, _ = self.hotkey_parts(QKeySequence(text))
        except ValueError as error:
            self.update_fast_farm_status(str(error))
            return
        if normalize_shortcut_text(text) in dosoft_reserved_shortcuts():
            self.update_fast_farm_status(self.tr(
                "That saved shortcut is reserved by the switcher. Choose another.",
                "Ce raccourci enregistré est réservé par le basculeur. Choisissez-en un autre."
            ))
            return
        if WIN.RegisterHotKey(None, FAST_FARM_HOTKEY_ID, modifiers | MOD_NOREPEAT, virtual_key):
            self.hotkey_registered = True
            self.hotkey_callbacks[FAST_FARM_HOTKEY_ID] = self.fast_farm_capture
            self.install_hotkey_filter()
        else:
            self.update_fast_farm_status(self.tr(
                f"Shortcut {text} could not be registered; choose another in Fast Farm settings.",
                f"Impossible d’enregistrer le raccourci {text} ; choisissez-en un autre dans Fast Farm."
            ))

    def fast_farm_capture(self):
        if self.fast_farm_busy:
            return
        self.run_fast_farm_capture()

    def run_fast_farm_capture(self):
        if self.running or self.editing:
            return
        if not is_dofus(WIN.GetForegroundWindow()):
            self.fast_farm_notice(self.tr(
                "Bring Dofus to the front and hover over the soul stone before using your shortcut.",
                "Affichez Dofus et survolez la pierre d’âme avant d’utiliser votre raccourci."
            ))
            return
        if self.api is None and not self.refresh_quests(quiet=True):
            self.fast_farm_notice(self.tr(
                "Fast Farm needs a MetaMob API key and target quest. Enter the key in the Fast Farm section first.",
                "Fast Farm a besoin d’une clé API MetaMob et d’une quête cible. Saisissez d’abord la clé dans la section Fast Farm."
            ))
            return
        if self.state.get("fast_farm_pending") and self.retry_fast_farm_pending():
            return
        target = self.state.get("fast_farm_target")
        if not target:
            self.fast_farm_notice(self.tr(
                "Fast Farm has no target yet. Open Dorganizer and choose its server and quest in the Fast Farm section on the first page.",
                "Fast Farm n’a pas encore de cible. Ouvrez Dorganizer et choisissez son serveur et sa quête dans la section Fast Farm de la première page."
            ))
            return
        cursor_point = wintypes.POINT()
        WIN.GetCursorPos(ctypes.byref(cursor_point))
        cursor = (cursor_point.x, cursor_point.y)
        self.fast_farm_busy = True
        self.count_fast_farm_launch()
        self.fast_farm_progress = FastFarmProgressDialog(cursor, self.tr)
        self.fast_farm_progress.show()
        self.fast_farm_progress.raise_()
        self.fast_farm_worker = FastFarmOCRWorker(cursor)
        worker = self.fast_farm_worker
        worker.result_ready.connect(
            lambda text, detected_cursor, error, w=worker: self.finish_fast_farm_scan(
                w, text, detected_cursor, error, target
            )
        )
        worker.start()

    def finish_fast_farm_scan(self, worker, text, cursor, error, target):
        if getattr(self, "fast_farm_worker", None) is not worker:
            return
        self.fast_farm_worker = None
        progress = getattr(self, "fast_farm_progress", None)
        self.fast_farm_progress = None
        if progress is not None:
            progress.close()
            progress.deleteLater()
        worker.deleteLater()

        candidate = detect_monster_name(text) if not error else None
        if error:
            notice = self.tr("Could not read the tooltip · choose the monster below.",
                             "Infobulle illisible · choisissez le monstre ci-dessous.")
        elif candidate is None:
            notice = self.tr("Name not recognized automatically · choose the monster below.",
                             "Nom non reconnu automatiquement · choisissez le monstre ci-dessous.")
        else:
            notice = None
        dialog = FastFarmDialog(candidate, cursor, self.tr,
                                target.get("label", target.get("slug", "MetaMob")), notice)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                key, quantity = dialog.selection()
                if not key:
                    self.fast_farm_notice(self.tr(
                        "Choose a monster from the list.", "Choisissez un monstre dans la liste."
                    ))
                else:
                    self.submit_fast_farm(key, quantity)
        finally:
            self.fast_farm_busy = False
        if error:
            self.fast_farm_notice(self.tr(
                f"OCR issue: {error}", f"Problème OCR : {error}"
            ))

    def fast_farm_notice(self, message):
        QToolTip.showText(QCursor.pos(), message)

    def count_fast_farm_launch(self):
        session = next((row for row in self.state.get("fast_farm_sessions", [])
                        if row.get("id") == self.fast_farm_session_id), None)
        if session is None:
            return
        session["scan_count"] = int(session.get("scan_count", 0)) + 1
        self.store.save()
        self.update_fast_farm_disclosure(self.fast_farm_disclosure.isChecked())

    def record_fast_farm(self, key, quantity, result, target=None, submitted=False, session_id=None):
        history = self.state.setdefault("fast_farm_history", [])
        history.insert(0, {
            "id": new_id(),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "session_id": session_id or self.fast_farm_session_id,
            "key": key,
            "name": CATALOG[key]["name"],
            "quantity": quantity,
            "result": result,
            "submitted": bool(submitted),
            "target": dict(target or {}),
        })
        del history[500:]
        self.store.save()
        self.refresh_fast_farm_history()
        self.update_fast_farm_status(result)

    def submit_fast_farm(self, key, quantity):
        target = self.state.get("fast_farm_target") or {}
        try:
            slug = target.get("slug")
            quest = next((item for item in self.quests if item.get("slug") == slug), None)
            if quest is None:
                if not self.refresh_quests(quiet=True):
                    raise ValueError(self.tr("MetaMob could not be refreshed. Check your connection and API key.",
                                             "Impossible d’actualiser MetaMob. Vérifiez la connexion et la clé API."))
                quest = next((item for item in self.quests if item.get("slug") == slug), None)
            if quest is None:
                raise ValueError(self.tr("The saved MetaMob quest is no longer active. Select a quest again.",
                                         "La quête MetaMob enregistrée n’est plus active. Sélectionnez-en une autre."))
            plan = self.api.plan(slug, {key: quantity}, quest.get("parallel_quests", []), "add")
            if plan["missing"] or not plan["changes"]:
                raise ValueError(self.tr(
                    "This monster is not in the selected MetaMob quest. Choose another quest and try again.",
                    "Ce monstre n’est pas dans la quête MetaMob sélectionnée. Choisissez une autre quête puis réessayez."
                ))
            self.state["fast_farm_pending"] = {
                "kind": "capture", "plan": plan, "key": key, "quantity": quantity,
                "target": dict(target), "session_id": self.fast_farm_session_id,
            }
            self.store.save()
            self.api.apply(plan)
            self.state["fast_farm_pending"] = None
            self.store.save()
            self.record_fast_farm(key, quantity, self.tr("Added to MetaMob", "Ajouté à MetaMob"),
                                  target=target, submitted=True)
        except Exception as error:
            self.record_fast_farm(key, quantity, self.tr("Not sent · check MetaMob", "Non envoyé · vérifiez MetaMob"),
                                  target=target, submitted=False)
            self.fast_farm_notice(self.tr(f"Fast Farm update failed: {error}",
                                          f"Échec de l’envoi Fast Farm : {error}"))

    def retry_fast_farm_pending(self):
        pending = self.state.get("fast_farm_pending")
        if not pending or self.api is None:
            return False
        try:
            self.api.apply(pending["plan"])
            self.state["fast_farm_pending"] = None
            self.store.save()
            if pending.get("kind") == "history_edit":
                self.commit_fast_farm_history_edit(pending)
            else:
                self.record_fast_farm(
                    pending["key"], pending["quantity"],
                    self.tr("Added to MetaMob · retried", "Ajouté à MetaMob · nouvel essai"),
                    target=pending.get("target"), submitted=True,
                    session_id=pending.get("session_id"),
                )
            return True
        except Exception as error:
            self.update_fast_farm_status(self.tr(
                f"Previous MetaMob update is still pending: {error}",
                f"Un envoi MetaMob précédent reste en attente : {error}"
            ))
            self.fast_farm_notice(self.tr(f"Fast Farm retry failed: {error}",
                                          f"Nouvel essai Fast Farm échoué : {error}"))
            return True

    def update_fast_farm_history_entry(self, entry, key, quantity):
        if self.state.get("fast_farm_pending"):
            self.fast_farm_notice(self.tr(
                "Resolve the pending MetaMob update before editing another capture.",
                "Terminez l’envoi MetaMob en attente avant de corriger une autre capture."
            ))
            return
        target = entry.get("target") or {}
        slug = target.get("slug")
        quest = next((row for row in self.quests if row.get("slug") == slug), None)
        if quest is None:
            if not self.refresh_quests(quiet=True):
                self.fast_farm_notice(self.tr(
                    "MetaMob could not be refreshed. Check your connection and API key.",
                    "Impossible d’actualiser MetaMob. Vérifiez votre connexion et votre clé API."
                ))
                return
            quest = next((row for row in self.quests if row.get("slug") == slug), None)
        if quest is None:
            self.fast_farm_notice(self.tr(
                "The original MetaMob quest is no longer active, so this capture cannot be corrected.",
                "La quête MetaMob d’origine n’est plus active ; cette capture ne peut pas être corrigée."
            ))
            return

        deltas = {}
        old_key = entry.get("key")
        if old_key not in CATALOG or key not in CATALOG:
            self.fast_farm_notice(self.tr("The saved monster data is incomplete.",
                                          "Les données du monstre enregistré sont incomplètes."))
            return
        if entry.get("submitted"):
            deltas[old_key] = deltas.get(old_key, 0) - int(entry.get("quantity", 0))
        deltas[key] = deltas.get(key, 0) + int(quantity)
        try:
            plan = self.api.plan(
                slug, deltas, target.get("parallel", quest.get("parallel_quests", [])), "add"
            )
            if plan["missing"] or not plan["changes"]:
                raise ValueError(self.tr(
                    "The old or corrected monster is not in the original MetaMob quest.",
                    "L’ancien monstre ou le monstre corrigé n’est pas dans la quête MetaMob d’origine."
                ))
            pending = {
                "kind": "history_edit", "plan": plan, "entry_id": entry.get("id"),
                "key": key, "quantity": int(quantity), "target": target,
            }
            self.state["fast_farm_pending"] = pending
            self.store.save()
            self.api.apply(plan)
            self.state["fast_farm_pending"] = None
            self.store.save()
            self.commit_fast_farm_history_edit(pending)
        except Exception as error:
            self.fast_farm_notice(self.tr(
                f"Could not update MetaMob; the history entry was left unchanged: {error}",
                f"MetaMob n’a pas pu être mis à jour ; l’historique reste inchangé : {error}"
            ))

    def commit_fast_farm_history_edit(self, pending):
        entry = next((row for row in self.state.get("fast_farm_history", [])
                      if row.get("id") == pending.get("entry_id")), None)
        if entry is None:
            return
        key = pending["key"]
        entry.update({
            "key": key,
            "name": CATALOG[key]["name"],
            "quantity": int(pending["quantity"]),
            "result": self.tr("Corrected in MetaMob", "Corrigé dans MetaMob"),
            "submitted": True,
            "target": dict(pending.get("target") or entry.get("target") or {}),
        })
        self.store.save()
        self.refresh_fast_farm_history()
        self.update_fast_farm_status(entry["result"])

    def update_selection_hint(self, *_):
        t = self.tr
        _, _, queue = self.selection(self.fields)
        size = len(queue)
        hint = t(f"{size} monsters in this selection.", f"{size} monstres dans cette sélection.") if queue else t(
            "Choose a monster type and at least one matching quest step.",
            "Choisissez un type de monstre et au moins une étape correspondante."
        )
        named = bool(self.scan_name.text().strip())
        if queue and not named:
            hint += " " + t("Enter a name to create the scan.", "Saisissez un nom pour créer le scan.")
        self.create_button.setEnabled(named and bool(queue))
        self.selection_hint.setText(hint)

    def scan_page(self):
        t = self.tr
        page = self.page()
        self.scan_status = self.label()
        self.progress = QProgressBar()
        page.addWidget(self.scan_status)
        page.addWidget(self.progress)
        self.scan_eta = self.label()
        page.addWidget(self.scan_eta)
        page.addWidget(self.label(t(
            "The scanner clicks the search field for you. Keep both areas clear of other windows.",
            "Le scanner clique dans le champ de recherche. Gardez les deux zones dégagées."
        )))
        self.start_button = self.button(t("Start scan", "Lancer le scan"), self.resume, True,
                                        hint=t("The scanner types each monster name and counts visible soul stones.",
                                               "Le scanner saisit chaque nom et compte les pierres d’âme visibles."),
                                        icon=QStyle.StandardPixmap.SP_MediaPlay)
        page.addWidget(self.start_button)
        page.addWidget(self.button(t("Pause", "Pause"), self.pause,
                                   icon=QStyle.StandardPixmap.SP_MediaPause))
        page.addWidget(self.button(t("Change monster selection", "Modifier la sélection de monstres"), self.reselect,
                                   hint=t("Switch monster types or quest steps. Saved selections keep their place.",
                                          "Changez de type ou d’étape. Chaque sélection conserve sa progression."),
                                   icon=QStyle.StandardPixmap.SP_FileDialogListView))
        self.review_button = self.button(t("Review results", "Voir les résultats"), self.review,
                                         icon=QStyle.StandardPixmap.SP_FileDialogInfoView,
                                         next_step=True)
        navigation = QHBoxLayout()
        navigation.addWidget(self.review_button)
        self.scan_sync_button = self.button(t("Continue to MetaMob", "Continuer vers MetaMob"),
                                            lambda: self.go(3),
                                            icon=QStyle.StandardPixmap.SP_ArrowForward)
        navigation.addWidget(self.scan_sync_button)
        page.addLayout(navigation)
        page.addWidget(self.button(t("Back to sessions", "Retour aux sessions"), lambda: self.go(0),
                                   icon=QStyle.StandardPixmap.SP_ArrowBack))
        page.addStretch()

    def review_page(self):
        t = self.tr
        page = self.page()
        self.review_summary = self.label(name="hint")
        page.addWidget(self.review_summary)
        self.results = QListWidget()
        self.results.setIconSize(QSize(30, 30))
        self.results.setItemDelegate(PortraitDelegate(self.results, self.portraits))
        self.results.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.results.setMinimumHeight(115)
        page.addWidget(self.results, 1)
        row = QHBoxLayout()
        row.addWidget(self.button(t("Resume / scan controls", "Reprendre / commandes du scan"), lambda: self.go(1),
                                  icon=QStyle.StandardPixmap.SP_MediaPlay))
        self.review_sync = self.button(t("Continue to MetaMob", "Continuer vers MetaMob"),
                                       lambda: self.go(3),
                                       icon=QStyle.StandardPixmap.SP_ArrowForward,
                                       next_step=True)
        row.addWidget(self.review_sync)
        page.addLayout(row)
        footer = QHBoxLayout()
        footer.addWidget(self.button(t("Saved scans", "Scans enregistrés"), lambda: self.go(0),
                                     icon=QStyle.StandardPixmap.SP_DirOpenIcon))
        footer.addStretch()
        footer.addWidget(self.button(t("Delete scan", "Supprimer le scan"), self.delete_session,
                                     role="danger", icon=QStyle.StandardPixmap.SP_TrashIcon))
        page.addLayout(footer)

    def go(self, index):
        self.pause()
        t = self.tr
        self.stage.setText([t("1 of 4 · Set up a scan", "1 sur 4 · Préparer le scan"), t("2 of 4 · Scan Dofus", "2 sur 4 · Scanner Dofus"),
                            t("3 of 4 · Review counts", "3 sur 4 · Vérifier les quantités"), t("4 of 4 · Sync to MetaMob", "4 sur 4 · Synchroniser avec MetaMob"),
                            t("Welcome", "Bienvenue")][index])
        self.pages.setCurrentIndex(index)
        self.overlay_toggle.setVisible(index != 4)
        self.run_button.setEnabled(index != 4 and self.session is not None and not self.editing and self.overlay_visible)
        if index == 0:
            self.saved.setRowCount(0)
            for key, item in self.recent_sessions():
                row = self.saved.rowCount()
                self.saved.insertRow(row)
                values = (
                    item["name"],
                    f"{item['cursor']}/{len(item['queue'])}",
                    self.scan_totals(item),
                )
                for column, value in enumerate(values):
                    cell = QTableWidgetItem(value)
                    if column == 0:
                        cell.setData(ROLE, key)
                    self.saved.setItem(row, column, cell)
            count = self.saved.rowCount()
            self.saved_hint.setText(
                t(f"{count} saved scans · select a row to review or resume. The list scrolls as it grows.",
                  f"{count} scans enregistrés · sélectionnez une ligne pour voir ou reprendre. La liste défile quand elle s’allonge.")
                if count else t("No saved scans yet. Create your first scan above.",
                                "Aucun scan enregistré. Créez votre premier scan ci-dessus.")
            )
        if index == 1:
            self.progress_update()
        if index == 3:
            if self.api is None:
                self.refresh_quests(quiet=True)
            else:
                self.refresh_quests(quiet=True)

    def status(self, message, *, panel_message=None):
        panel_message = panel_message or message
        self.panel_status.setToolTip(panel_message)
        self.panel_status.setText(panel_message)
        self.panel_eta.setText(self.remaining_time_text())
        self.scan_status.setText(message)
        self.panel.adjustSize()

    def warn(self, error):
        QMessageBox.warning(self, APP_NAME, str(error))

    def choice(self, message, options):
        dialog = QMessageBox(QMessageBox.Icon.Question, APP_NAME, message, parent=self)
        buttons = {dialog.addButton(label, QMessageBox.ButtonRole.ActionRole): value
                   for value, label in options}
        cancel = dialog.addButton(self.tr("Cancel", "Annuler"), QMessageBox.ButtonRole.RejectRole)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        return buttons.get(dialog.clickedButton())

    def mode(self, message, discard=False):
        t = self.tr
        options = [("update", t("Update", "Mettre à jour")), ("add", t("Add", "Ajouter"))]
        if discard:
            options.append(("discard", t("Discard earlier counts", "Effacer les anciens résultats")))
        return self.choice(message, options)

    @staticmethod
    def selection(fields):
        kinds, steps = ([key for key, box in group.items() if box.isChecked()] for group in fields)
        return kinds, steps, queue_for(kinds, steps)

    def create(self):
        name = self.scan_name.text().strip()
        kinds, steps, queue = self.selection(self.fields)
        if not name or not queue:
            self.warn(self.tr("Enter a scan name and select matching steps.",
                              "Saisissez un nom et sélectionnez des étapes correspondantes."))
            return
        self.active = new_id()
        self.sessions[self.active] = {"name": name, "kinds": kinds, "steps": steps,
                                      "counts": {}}
        set_selection(self.session, queue, "update")
        self.store.save()
        self.scan_name.clear()
        self.go(1)

    def open_saved_row(self, row, _column):
        item = self.saved.item(row, 0)
        if item is not None:
            self.active = item.data(ROLE)
            self.review()

    def open_saved(self, item):
        if item is not None:
            self.active = item.data(ROLE)
            self.review()

    def delete_session(self):
        key = self.active
        if key is None:
            return
        name = self.sessions[key]["name"]
        t = self.tr
        if self.choice(t(f"Delete the scan session ‘{name}’?", f"Supprimer la session « {name} » ?"),
                       [("delete", t("Delete", "Supprimer"))]) != "delete":
            return
        self.pause()
        del self.sessions[key]
        if self.active == key:
            self.active = None
        self.store.save()
        self.go(0)

    def scan_position(self, scan):
        t = self.tr
        cursor, queue = scan["cursor"], scan["queue"]
        position = f"{cursor}/{len(queue)}"
        if cursor:
            position += f" · {t('Last', 'Dernier')} {CATALOG[queue[cursor - 1]]['name']}"
        if cursor < len(queue):
            position += f" · {t('Next', 'Suivant')} {CATALOG[queue[cursor]]['name']}"
        return position

    def recent_sessions(self):
        items = list(self.sessions.items())
        return [item for _, item in sorted(
            enumerate(items),
            key=lambda indexed: (float(indexed[1][1].get("last_scanned_at") or 0), indexed[0]),
            reverse=True,
        )]

    def reselect(self):
        self.pause()
        t = self.tr
        dialog = QDialog(self)
        dialog.setWindowTitle(t("Change selection", "Modifier la sélection"))
        layout = QVBoxLayout(dialog)
        fields = self.selection_fields(layout, self.session["kinds"], self.session["steps"])
        layout.addWidget(self.button(t("Apply selection", "Appliquer la sélection"), dialog.accept,
                                     icon=QStyle.StandardPixmap.SP_DialogApplyButton,
                                     next_step=True))
        layout.addWidget(self.button(t("Cancel", "Annuler"), dialog.reject,
                                     icon=QStyle.StandardPixmap.SP_DialogCancelButton))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        kinds, steps, queue = self.selection(fields)
        if not queue:
            self.warn(t("Select matching monster types and steps.", "Sélectionnez des types et étapes correspondants."))
            return
        session = self.session
        checkpoints = session.setdefault("checkpoints", {})
        current = ",".join(session["queue"])
        requested = ",".join(queue)
        checkpoints[current] = {"cursor": session["cursor"], "mode": session["mode"]}
        checkpoint = checkpoints.get(requested)
        if checkpoint and checkpoint["cursor"]:
            decision = self.choice(t("Resume this selection or start it again?",
                                     "Reprendre cette sélection ou la recommencer ?")
                                   + "\n" + self.scan_position({"queue": queue, **checkpoint}),
                                   [("resume", t("Resume", "Reprendre")),
                                    ("restart", t("Start over", "Recommencer"))])
            if decision == "resume":
                session.update(kinds=kinds, steps=steps, queue=queue, **checkpoint)
                self.store.save()
                self.progress_update()
                return
            if decision != "restart":
                return
        mode = self.mode(t("How should the new scan use earlier counts?",
                           "Que faire des quantités déjà relevées ?"), discard=True) if session["counts"] else "update"
        if mode:
            session.update(kinds=kinds, steps=steps)
            if mode == "discard":
                checkpoints.clear()
            set_selection(session, queue, mode)
            self.store.save()
            self.progress_update()

    def update_overlay_label(self):
        t = self.tr
        self.overlay_toggle.setText(t("Hide scanner", "Masquer le scanner") if self.overlay_visible
                                    else t("Show scanner", "Afficher le scanner"))

    def set_overlay_visible(self, visible):
        self.pause()
        if self.editing:
            self.adjust()
        self.overlay_visible = visible
        for area in self.areas.values():
            area.setVisible(visible)
        self.panel.setVisible(visible)
        self.run_button.setEnabled(visible and self.session is not None)
        self.update_overlay_label()
        self.state["overlay_visible"] = visible
        self.store.save()
        if not visible and self.isMinimized():
            self.showNormal()

    def open_from_panel(self):
        self.pause()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def adjust(self):
        if not self.overlay_visible:
            self.set_overlay_visible(True)
        self.pause()
        self.editing = not self.editing
        for name, area in self.areas.items():
            if not self.editing:
                rect = area.geometry()
                self.state["areas"][name] = [rect.x(), rect.y(), rect.width(), rect.height()]
            area.set_editing(self.editing)
        if not self.editing:
            self.store.save()
        t = self.tr
        self.adjust_button.setText(t("Done", "Terminé") if self.editing else t("Adjust areas", "Régler les zones"))
        icon = (QStyle.StandardPixmap.SP_DialogApplyButton if self.editing else
                QStyle.StandardPixmap.SP_FileDialogDetailedView)
        self.adjust_button.setIcon(QApplication.style().standardIcon(icon))
        self.run_button.setEnabled(self.session is not None and not self.editing)
        self.status(t("Drag or resize, then click Done", "Déplacez ou redimensionnez, puis cliquez sur Terminé")
                    if self.editing else t("Areas saved", "Zones enregistrées"))

    def pause(self):
        self.timer.stop()
        self.restore_clipboard()
        if self.running:
            self.status(self.tr("Paused", "En pause"))
        self.running = False
        self.run_button.setText(self.tr("Resume", "Reprendre"))
        self.run_button.setIcon(QApplication.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))

    def toggle(self):
        if self.running:
            self.pause()
        else:
            self.resume()

    def resume(self):
        if self.running or self.editing or self.session is None:
            return
        if self.session["cursor"] == len(self.session["queue"]):
            self.review()
            return
        if not self.state["areas"]:
            self.warn(self.tr("Position the gold and green frames, then click Done and Start scan.",
                              "Placez les cadres doré et vert, puis cliquez sur Terminé et Lancez le scan."))
            if not self.editing:
                self.adjust()
            return
        if not self.overlay_visible:
            self.set_overlay_visible(True)
        self.go(1)
        self.running = True
        self.run_started_at = None
        self.run_start_cursor = self.session["cursor"]
        self.phase = "countdown"
        self.countdown_deadline = monotonic() + START_COUNTDOWN_SECONDS
        self.run_button.setText("Pause")
        self.run_button.setIcon(QApplication.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause))
        self.status(self.tr(
            f"Starting in {START_COUNTDOWN_SECONDS} seconds · Switch to Dofus and clear the scan areas.",
            f"Démarrage dans {START_COUNTDOWN_SECONDS} secondes · Passez sur Dofus et dégagez les zones de scan."
        ))
        self.showMinimized()
        self.panel.show()
        if not self.clear_panel_from_areas():
            self.pause()
            self.showNormal()
            self.warn(self.tr("Move the floating panel away from the scan areas.",
                              "Éloignez le panneau flottant des zones du scan."))
            return
        self.timer.start(1000)

    def clear_panel_from_areas(self):
        frame = self.panel.frameGeometry()
        areas = [area.geometry() for area in self.areas.values()]
        if not any(frame.intersects(area) for area in areas):
            return True
        for screen in QApplication.screens():
            bounds = screen.availableGeometry().adjusted(12, 12, -12, -12)
            right = bounds.right() - frame.width() + 1
            bottom = bounds.bottom() - frame.height() + 1
            for x, y in ((bounds.left(), bounds.top()), (right, bounds.top()),
                         (bounds.left(), bottom), (right, bottom)):
                frame.moveTopLeft(QPoint(x, y))
                if bounds.contains(frame) and not any(frame.intersects(area) for area in areas):
                    self.panel.move(frame.topLeft())
                    return True
        return False

    def progress_update(self):
        self.update_scan_rate()
        self.progress.setRange(0, len(self.session["queue"]))
        self.progress.setValue(self.session["cursor"])
        t = self.tr
        cursor = self.session["cursor"]
        complete = cursor == len(self.session["queue"])
        self.start_button.setText(t("Review completed scan", "Voir le scan terminé") if complete else
                                  t("Resume scan", "Reprendre le scan") if cursor else
                                  t("Start scan", "Lancer le scan"))
        self.review_button.setEnabled(bool(self.session["counts"]))
        self.scan_sync_button.setEnabled(bool(self.session["counts"]))
        eta = self.scan_eta_text()
        self.scan_eta.setText(eta)
        self.status(self.scan_position(self.session), panel_message=self.panel_scan_position())

    @staticmethod
    def format_duration(seconds):
        seconds = max(0, ceil(seconds))
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours} h {minutes} min"
        if minutes:
            return f"{minutes} min {seconds} s"
        return f"{seconds} s"

    def scan_rate(self):
        session = self.session
        if session is None:
            return NOMINAL_SECONDS_PER_MONSTER / self.scan_speed
        return float(session.get("seconds_per_monster", NOMINAL_SECONDS_PER_MONSTER / self.scan_speed))

    def update_scan_rate(self):
        if not self.running or self.run_started_at is None or self.session is None:
            return
        completed = self.session["cursor"] - self.run_start_cursor
        elapsed = monotonic() - self.run_started_at
        if completed > 0 and elapsed > 0:
            self.session["seconds_per_monster"] = elapsed / completed

    def scan_eta_text(self):
        session = self.session
        if session is None:
            return ""
        queue_length = len(session["queue"])
        cursor = session["cursor"]
        rate = self.scan_rate()
        total = self.format_duration(queue_length * rate)
        remaining = self.format_duration(max(0, queue_length - cursor) * rate)
        t = self.tr
        if cursor >= queue_length:
            return t(f"Estimated total: ~{total} · Complete",
                     f"Durée totale estimée : ~{total} · Terminé")
        return t(f"Estimated total: ~{total} · Remaining: ~{remaining}",
                 f"Durée totale estimée : ~{total} · Restant : ~{remaining}")

    def remaining_time_text(self):
        session = self.session
        if session is None:
            return ""
        remaining = max(0, len(session["queue"]) - session["cursor"])
        text = self.format_duration(remaining * self.scan_rate())
        return self.tr(f"~{text} left", f"~{text} restantes") if remaining else self.tr("Complete", "Terminé")

    def panel_scan_position(self):
        session = self.session
        if session is None:
            return ""
        cursor = session["cursor"]
        queue = session["queue"]
        if cursor < len(queue):
            name = CATALOG[queue[cursor]]["name"]
            return f"{cursor + 1}/{len(queue)} · {name}"
        name = CATALOG[queue[-1]]["name"] if queue else ""
        return f"{cursor}/{len(queue)} · {name}"

    def update_speed_label(self):
        self.speed_label.setText(self.tr(f"Speed {self.scan_speed:.1f}×",
                                         f"Vitesse {self.scan_speed:.1f}×"))
        self.speed_slower.setEnabled(self.scan_speed > MIN_SCAN_SPEED)
        self.speed_faster.setEnabled(self.scan_speed < MAX_SCAN_SPEED)

    def change_scan_speed(self, change):
        previous = self.scan_speed
        self.scan_speed = round(min(MAX_SCAN_SPEED, max(MIN_SCAN_SPEED, previous + change)), 1)
        if self.scan_speed == previous:
            return
        for session in self.sessions.values():
            if "seconds_per_monster" in session:
                session["seconds_per_monster"] *= previous / self.scan_speed
        self.state["scan_speed"] = self.scan_speed
        self.update_speed_label()
        if self.pages.currentIndex() == 1:
            self.scan_eta.setText(self.scan_eta_text())
            self.status(self.scan_position(self.session), panel_message=self.panel_scan_position())
        self.store.save()

    def paste(self, name):
        clipboard = QApplication.clipboard()
        original = clipboard.mimeData()
        self.clipboard = QMimeData()
        if original:
            for kind in original.formats():
                self.clipboard.setData(kind, original.data(kind))
        clipboard.setText(name)
        self.pasted_name = name
        pyautogui.hotkey("ctrl", "a")
        pyautogui.hotkey("ctrl", "v")

    def restore_clipboard(self):
        if self.clipboard is not None:
            clipboard = QApplication.clipboard()
            if clipboard.text() == self.pasted_name:
                clipboard.setMimeData(self.clipboard)
            self.clipboard = None

    def tick(self):
        if not self.running:
            return
        t = self.tr
        try:
            if self.phase == "countdown":
                seconds_left = ceil(self.countdown_deadline - monotonic())
                if seconds_left > 0:
                    self.status(t(f"Starting in {seconds_left} seconds · Switch to Dofus and clear the scan areas.",
                                  f"Démarrage dans {seconds_left} secondes · Passez sur Dofus et dégagez les zones de scan."))
                    self.timer.start(1000)
                    return
                self.run_started_at = monotonic()
                self.run_start_cursor = self.session["cursor"]
                self.phase = "target"
                self.status(t("Finding Dofus…", "Recherche de Dofus…"))
            search, grid = (window_rect(self.areas[key]) for key in ("names", "grid"))
            foreground = WIN.GetForegroundWindow()
            starting = self.phase == "target"
            if starting:
                self.target = root_at(center(search))
                if not is_dofus(self.target):
                    raise ValueError(t("Keep Dofus visible and center the gold box on its search field.",
                                       "Affichez Dofus et centrez le cadre doré sur son champ de recherche."))
                self.phase = "type"
            gx, gy, gw, gh = grid
            check_points = (center(search), center(grid), (gx + 3, gy + 3),
                            (gx + gw - 4, gy + 3), (gx + 3, gy + gh - 4),
                            (gx + gw - 4, gy + gh - 4))
            if not starting and foreground != self.target:
                raise ValueError(t("Dofus lost focus. Close this message and click Resume.",
                                   "Dofus a perdu le focus. Fermez ce message et cliquez sur Reprendre."))
            if root_at(check_points[0]) != self.target:
                raise ValueError(t("The search box is obstructed or has moved off Dofus.",
                                   "Le cadre de recherche est masqué ou hors de Dofus."))
            if any(root_at(point) != self.target for point in check_points[1:]):
                raise ValueError(t("Part of the green results box is covered or outside Dofus.",
                                   "Une partie du cadre vert est masquée ou hors de Dofus."))
            cursor = self.session["cursor"]
            row = CATALOG[self.session["queue"][cursor]]
            x, y, width, height = grid
            scan_rect = (x + 2, y + 2, width - 4, height - 4)
            if self.phase == "type":
                self.status(f"{cursor + 1}/{len(self.session['queue'])}   {row['name']}")
                pyautogui.click(*center(search))
                if WIN.GetForegroundWindow() != self.target:
                    raise ValueError(t("Dofus lost focus.", "Dofus a perdu le focus."))
                pyautogui.hotkey("ctrl", "a")
                pyautogui.press("backspace")
                self.phase = "paste"
                self.timer.start(180)
                return
            if self.phase == "paste":
                self.search_before = capture(search)
                self.paste(row["name"])
                self.phase = "settle"
                self.timer.start(round(SEARCH_SETTLE_MS / self.scan_speed))
                return
            self.restore_clipboard()
            image = capture(scan_rect)
            if self.phase == "settle":
                current = capture(search)
                if current.shape != self.search_before.shape:
                    raise ValueError(t("The search area moved.", "La zone de recherche a bougé."))
                if abs(current.astype("float32") - self.search_before).mean() < .35:
                    raise ValueError(t("Search text did not visibly change. Check the gold area.",
                                       "Le texte n’a pas changé. Vérifiez le cadre doré."))
                self.frame = image
                self.attempts = 0
                self.phase = "read"
                self.timer.start(POLL_INTERVAL_MS)
                return
            if image.shape != self.frame.shape or abs(image.astype("float32") - self.frame).mean() > 1:
                self.frame = image
                self.attempts += 1
                if self.attempts >= 10:
                    raise ValueError(t("Results did not settle.", "Les résultats changent encore."))
                self.timer.start(POLL_INTERVAL_MS)
                return
            record(self.session, self.counter.count(image, row["kind"]))
            self.progress_update()
            self.store.save()
            if self.session["cursor"] == len(self.session["queue"]):
                self.showNormal()
                self.review()
                self.status(t("Scan complete", "Scan terminé"))
            else:
                self.phase = "type"
                self.timer.start(25)
        except Exception as error:
            self.pause()
            self.showNormal()
            self.warn(error)

    def scan_totals(self, scan, *, include_checked=False):
        stone_totals = {"archi": 0, "boss": 0}
        checked = {"archi": 0, "boss": 0}
        for key, count in scan["counts"].items():
            kind = CATALOG[key]["kind"]
            stone_totals[kind] += count
            checked[kind] += 1
        text = self.tr(
            f"Stones: {stone_totals['archi']} archi · {stone_totals['boss']} boss",
            f"Pierres : {stone_totals['archi']} archi · {stone_totals['boss']} boss"
        )
        if include_checked:
            text += self.tr(
                f" · Monsters checked: {checked['archi']} archi, {checked['boss']} boss",
                f" · Monstres vérifiés : {checked['archi']} archi, {checked['boss']} boss"
            )
        return text

    def result_item(self, key, count):
        entry = CATALOG[key]
        row = QListWidgetItem(f"{entry['name']}   ·   {count}")
        row.setData(PORTRAIT_ROLE, entry["name"])
        row.setSizeHint(QSize(0, 34))
        return row

    def review(self):
        if self.session is None:
            self.go(0)
            return
        self.go(2)
        self.results.clear()
        t = self.tr
        count = len(self.session["counts"])
        coverage = t("Selection complete", "Sélection terminée") if (
            self.session["cursor"] == len(self.session["queue"])
        ) else t("Partial scan", "Scan partiel")
        self.review_summary.setText(t(
            f"{coverage} · {count} recorded results. Zero means the scanner found no stone.",
            f"{coverage} · {count} résultats enregistrés. Zéro signifie qu’aucune pierre n’a été trouvée."
        ))
        self.review_summary.setText(f"{self.session['name']} · {self.review_summary.text()}\n"
                                    f"{self.scan_totals(self.session, include_checked=True)}")
        self.review_sync.setEnabled(bool(count))
        for key, count in self.session["counts"].items():
            self.results.addItem(self.result_item(key, count))

    def sync_page(self):
        t = self.tr
        page = self.page(sticky_footer=True)
        self.key = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText(t("Paste the key from your MetaMob account",
                                      "Collez la clé de votre compte MetaMob"))
        page.addWidget(self.label(t(
            "Connect MetaMob first. Your existing quests will load automatically.",
            "Connectez MetaMob pour commencer. Vos quêtes existantes seront chargées automatiquement."
        ), "hint"))
        self.key.returnPressed.connect(self.refresh_quests)
        connect = QHBoxLayout()
        self.connection = self.label(name="hint")
        connect.addWidget(self.key, 1)
        self.connect_button = self.button(t("Connect to MetaMob", "Connecter MetaMob"), self.refresh_quests,
                                          True, icon=QStyle.StandardPixmap.SP_DialogApplyButton)
        connect.addWidget(self.connect_button)
        page.addLayout(connect)
        self.key.setAccessibleName(t("MetaMob API key", "Clé API MetaMob"))
        page.addWidget(self.connection)
        self.connected_actions = QHBoxLayout()
        self.refresh_button = self.button(t("Refresh quests", "Actualiser les quêtes"), self.refresh_quests,
                                          icon=QStyle.StandardPixmap.SP_BrowserReload,
                                          hint=t("Refresh now. MetaMob also refreshes automatically every five minutes while Dorganizer is open.",
                                                 "Actualiser maintenant. MetaMob s’actualise aussi toutes les cinq minutes lorsque Dorganizer est ouvert."))
        self.change_key_button = self.button(t("Change API key", "Changer de clé API"), self.change_api_key)
        self.connected_actions.addWidget(self.refresh_button)
        self.connected_actions.addWidget(self.change_key_button)
        self.connected_actions.addStretch()
        page.addLayout(self.connected_actions)
        self.sync_options = QWidget()
        options_layout = QVBoxLayout(self.sync_options)
        options_layout.setContentsMargins(0, 0, 0, 0)
        options_layout.setSpacing(7)
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        self.server = QComboBox()
        self.quest = QComboBox()
        self.server.currentIndexChanged.connect(self.sync_choices)
        self.quest.currentIndexChanged.connect(self.update_sync_access)
        form.addRow(t("Server", "Serveur"), self.server)
        form.addRow(t("MetaMob quest", "Quête MetaMob"), self.quest)
        options_layout.addWidget(form_widget)
        self.scan_choices = QListWidget()
        self.scan_choices.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.scan_choices.setMinimumHeight(84)
        self.scan_choices.setIconSize(QSize(40, 24))
        self.scan_choices.currentItemChanged.connect(self.show_scan_contents)
        self.scan_contents = QListWidget()
        self.scan_contents.setIconSize(QSize(28, 28))
        self.scan_contents.setItemDelegate(PortraitDelegate(self.scan_contents, self.portraits))
        self.scan_contents.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.scan_contents.setAccessibleName(t("Contents of highlighted scan", "Contenu du scan sélectionné"))
        self.scan_contents.hide()
        options_layout.addWidget(self.label(t("Scans to send", "Scans à envoyer"), "stage"))
        options_layout.addWidget(self.label(t("Check scans to combine. Click a scan to see its contents.",
                                              "Cochez les scans à combiner. Cliquez sur un scan pour voir son contenu."), "hint"))
        scan_browser = QHBoxLayout()
        scan_browser.addWidget(self.scan_choices, 3)
        scan_browser.addWidget(self.scan_contents, 2)
        options_layout.addLayout(scan_browser, 1)
        options_layout.addWidget(self.label(t("How should the MetaMob counts change?",
                                              "Comment modifier les quantités dans MetaMob ?"), "stage"))
        modes = QHBoxLayout()
        self.sync_modes = QButtonGroup(self.scan_choices)
        for identifier, title, icon, hint in (
            (0, t("Replace counts", "Remplacer les quantités"),
             QStyle.StandardPixmap.SP_BrowserReload,
             t("Use only the scanned total.", "Utiliser uniquement le total scanné.")),
            (1, t("Add to stock", "Ajouter au stock"),
             QStyle.StandardPixmap.SP_FileDialogNewFolder,
             t("Keep the current amount and add the scan.", "Conserver le stock actuel et ajouter le scan.")),
        ):
            button = self.button(title, lambda: None, role="operation", hint=hint, icon=icon)
            button.setCheckable(True)
            self.sync_modes.addButton(button, identifier)
            modes.addWidget(button, 1)
        options_layout.addLayout(modes)
        options_layout.addWidget(self.label(t(
            "Example: MetaMob currently has 5 and the scan found 2.",
            "Exemple : MetaMob contient actuellement 5 pierres et le scan en trouve 2."
        ), "hint"))
        self.count_example = QTableWidget(2, 4)
        self.count_example.setHorizontalHeaderLabels([
            t("Action", "Action"), t("MetaMob now", "Stock MetaMob"),
            t("Scanned", "Scanné"), t("After", "Après"),
        ])
        self.count_example.verticalHeader().setVisible(False)
        self.count_example.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.count_example.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.count_example.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.count_example.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for column in range(1, 4):
            self.count_example.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.count_example.verticalHeader().setDefaultSectionSize(28)
        self.count_example.setFixedHeight(92)
        examples = (
            (t("Replace counts", "Remplacer"), "5", "2", "2"),
            (t("Add to stock", "Ajouter"), "5", "2", "7"),
        )
        for row, values in enumerate(examples):
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.count_example.setItem(row, column, item)
        self.count_example.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.count_example.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        options_layout.addWidget(self.count_example)
        page.addWidget(self.sync_options, 1)
        row = QHBoxLayout()
        row.addWidget(self.button(t("Back to scan details", "Retour aux détails du scan"), self.review,
                                  icon=QStyle.StandardPixmap.SP_ArrowBack))
        self.preview_sync_button = self.button(t("Preview changes", "Prévisualiser les modifications"), self.sync,
                                               icon=QStyle.StandardPixmap.SP_DialogApplyButton,
                                               next_step=True)
        row.addWidget(self.preview_sync_button)
        self.sync_footer.addLayout(row)
        self.update_sync_access()

    def update_sync_access(self):
        connected = self.api is not None
        has_quests = bool(self.quests)
        self.key.setVisible(not connected or self.key.isVisible())
        self.connect_button.setVisible(not connected or self.key.isVisible())
        self.refresh_button.setVisible(connected and not self.key.isVisible())
        self.change_key_button.setVisible(connected and not self.key.isVisible())
        self.sync_options.setVisible(connected and has_quests)
        self.preview_sync_button.setEnabled(connected and has_quests and bool(self.quest.currentData()))
        if connected and has_quests:
            self.connection.setText(self.tr(
                f"Connected · {len(self.quests)} active MetaMob quests found. Choose a server and quest below.",
                f"Connecté · {len(self.quests)} quêtes MetaMob en cours trouvées. Choisissez un serveur et une quête ci-dessous."
            ))
        elif connected:
            self.connection.setText(self.no_quests())
        elif not self.connection.text():
            self.connection.setText(self.tr("Paste your API key, then connect to load your MetaMob quests.",
                                             "Collez votre clé API, puis connectez-vous pour charger vos quêtes MetaMob."))

    def change_api_key(self):
        self.key.clear()
        self.key.show()
        self.key.setFocus()
        self.update_sync_access()

    def refresh_quests_automatically(self):
        if self.api is not None and not self.running and not self.fast_farm_busy:
            self.refresh_quests(quiet=True)

    def toggle_key_field(self):
        self.key.setVisible(self.key.isHidden())
        if not self.key.isHidden():
            self.key.setFocus()

    def show_scan_contents(self, current, previous):
        self.scan_contents.clear()
        scan = self.sessions.get(current.data(ROLE)) if current else None
        self.scan_contents.setVisible(bool(scan and scan["counts"]))
        self.scan_choices.setWordWrap(True)
        if scan:
            for key, count in scan["counts"].items():
                self.scan_contents.addItem(self.result_item(key, count))

    def refresh_quests(self, *, quiet=False, supplied_key=""):
        t = self.tr
        try:
            key = supplied_key or self.key.text().strip() or keyring.get_password("ArchiScanner", "metamob")
            if not key:
                self.connection.setText(t("Paste your MetaMob API key to connect.",
                                          "Collez votre clé API MetaMob pour vous connecter."))
                if hasattr(self, "fast_farm_api_status"):
                    self.fast_farm_api_status.setText(t("Enter an API key above to load Fast Farm targets.",
                                                        "Saisissez une clé API ci-dessus pour charger les cibles Fast Farm."))
                if not quiet:
                    self.warn(t("Enter your API key.", "Saisissez votre clé API."))
                return False
            api = MetaMob(key)
            self.quests = [q for q in api.quests() if q.get("quest_template")
                           and q["current_step"] <= q["quest_template"]["step_count"]]
            fingerprint = hashlib.sha256(key.encode("utf-8")).hexdigest()
            previous_fingerprint = self.state.get("metamob_key_fingerprint")
            if previous_fingerprint and previous_fingerprint != fingerprint:
                self.state["fast_farm_target"] = None
                self.state["fast_farm_pending"] = None
            self.state["metamob_key_fingerprint"] = fingerprint
            keyring.set_password("ArchiScanner", "metamob", key)
            self.key.clear()
            self.key.hide()
            self.api = api
            self.portraits.load(key)
            self.sync_servers()
            self.update_fast_farm_target_choices()
            if hasattr(self, "fast_farm_key"):
                self.fast_farm_key.clear()
                self.fast_farm_key.setPlaceholderText(t(
                    "Key saved · paste another only to change it",
                    "Clé enregistrée · collez-en une autre uniquement pour la modifier"
                ))
                self.fast_farm_connect_button.setText(t("Refresh quests", "Actualiser les quêtes"))
                self.fast_farm_api_status.setText(t(
                    f"Connected · {len(self.quests)} active quests loaded. Key saved on this PC.",
                    f"Connecté · {len(self.quests)} quêtes en cours chargées. Clé enregistrée sur ce PC."
                ))
            self.key.setPlaceholderText(t("Key saved · enter another to change",
                                         "Clé enregistrée · saisissez-en une autre pour la modifier"))
            self.quest_refresh_timer.start()
            self.update_sync_access()
            return True
        except Exception as error:
            self.connection.setText(t(f"Could not load MetaMob data: {error}",
                                      f"Impossible de charger MetaMob : {error}"))
            if hasattr(self, "fast_farm_api_status"):
                self.fast_farm_api_status.setText(t(f"Could not load quests: {error}",
                                                    f"Impossible de charger les quêtes : {error}"))
                self.fast_farm_target_form.hide()
            if quiet and self.api is None:
                self.update_sync_access()
            elif not quiet:
                self.warn(error)
            return False

    def no_quests(self):
        return self.tr("No ongoing quest found. Create a quest on MetaMob, then refresh.",
                       "Aucune quête en cours. Créez une quête sur MetaMob puis actualisez.")

    def sync_servers(self):
        preferred = self.server.currentData()
        self.server.blockSignals(True)
        self.server.clear()
        servers = {name_key(q["server"]["name"]): q["server"]["name"] for q in self.quests}
        for key, label in sorted(servers.items(), key=lambda entry: entry[0]):
            self.server.addItem(label, key)
        index = self.server.findData(preferred)
        if index >= 0:
            self.server.setCurrentIndex(index)
        self.server.blockSignals(False)
        self.sync_choices()

    def check_item(self, widget, label, key, checked):
        item = QListWidgetItem(label)
        item.setData(ROLE, key)
        item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        widget.addItem(item)

    def sync_choices(self):
        selected_scans = set(self.checked(self.scan_choices))
        self.sync_choosing = True
        self.quest.clear()
        self.scan_choices.clear()
        server = self.server.currentData()
        for quest in self.quests:
            if name_key(quest["server"]["name"]) == server:
                kind = quest["quest_template"]["quest_type"]["name"].get("fr", "")
                name = quest.get("character_name") or kind
                version = quest["server"]["game_version"]["name"]
                label = f"{name} · {quest['server']['name']} · {kind} · {quest['slug']}"
                self.quest.addItem(label, quest["slug"])
                self.quest.setItemData(self.quest.count() - 1, version, Qt.ItemDataRole.ToolTipRole)
        index = self.quest.findData(self.state["links"].get(server))
        if index >= 0:
            self.quest.setCurrentIndex(index)
        self.sync_choosing = False
        t = self.tr
        for key, session in self.recent_sessions():
            position = f"{session['cursor']}/{len(session['queue'])}"
            eligible = bool(session["counts"])
            label = f"{session['name']} · {position}\n{self.scan_totals(session)}"
            if not eligible:
                label += " · " + t("No results yet", "Aucun résultat")
            checked = key in selected_scans if selected_scans else key == self.active
            self.check_item(self.scan_choices, label, key, eligible and checked)
            if not eligible:
                item = self.scan_choices.item(self.scan_choices.count() - 1)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)

    @staticmethod
    def checked(widget):
        return [widget.item(i).data(ROLE) for i in range(widget.count())
                if widget.item(i).checkState() == Qt.CheckState.Checked]

    def sync(self):
        t = self.tr
        if (self.key.text().strip() or not self.api) and not self.refresh_quests():
            return
        try:
            pending = self.state["pending"]
            if pending:
                if not any(q["slug"] == pending["slug"] for q in self.quests):
                    self.warn(t("Connect the MetaMob account for the pending sync.",
                                "Connectez le compte MetaMob de la synchronisation en attente."))
                    return
                mode = self.choice(t(
                    "Retry the pending sync with its saved final quantities, or discard it ?",
                    "Réessayer l’envoi avec les quantités finales enregistrées ou l’abandonner ?"
                ), [("retry", t("Retry", "Réessayer")), ("discard", t("Discard", "Abandonner"))])
                if mode == "retry":
                    self.apply_sync(pending)
                if mode == "discard":
                    self.state["pending"] = None
                    self.store.save()
                return
            slug = self.quest.currentData()
            if not slug:
                self.warn(self.no_quests())
                return
            scans = self.checked(self.scan_choices)
            if not scans:
                self.warn(t("Select at least one scan with results.",
                            "Sélectionnez au moins un scan avec des résultats."))
                return
            quest = next(q for q in self.quests if q["slug"] == slug)
            operation = self.sync_modes.checkedId()
            if operation == -1:
                self.warn(t("Choose Replace counts or Add to stock before previewing.",
                            "Choisissez Remplacer les quantités ou Ajouter au stock avant de prévisualiser."))
                return
            mode = "add" if operation == 1 else "update"
            counts = {}
            for key in scans:
                counts = merge(counts, self.sessions[key]["counts"], "add")
            plan = self.api.plan(slug, counts, quest["parallel_quests"], mode)
            plan["destination"] = self.quest.currentText()
            plan["mode"] = mode
            plan["server"] = self.server.currentData()
            if self.preview(plan):
                self.state["pending"] = plan
                self.store.save()
                self.apply_sync(plan)
        except Exception as error:
            message = str(error)
            if self.state["pending"]:
                message += "\n" + t("The send is saved for retry.", "L’envoi est enregistré pour réessayer.")
            self.warn(message)

    def preview(self, plan):
        t = self.tr
        dialog = QDialog(self)
        dialog.setWindowTitle(t("Review MetaMob changes", "Vérifier les modifications MetaMob"))
        dialog.resize(660, 525)
        layout = QVBoxLayout(dialog)
        mode = t("Add to stock", "Ajouter au stock") if plan["mode"] == "add" else t(
            "Replace counts", "Remplacer les quantités"
        )
        layout.addWidget(self.label(mode, "stage"))
        layout.addWidget(self.label(f"{plan['destination']} · "
                                    f"{t('Parallel quests', 'Quêtes parallèles')} {plan['parallel']}"))
        layout.addWidget(self.label(t(
            "Current is what MetaMob has now. Scanned is the total from your selected scans. After sending is what MetaMob will show once you confirm.",
            "Actuel correspond au stock MetaMob. Scanné est le total de vos scans sélectionnés. Après envoi est le stock qui s’affichera une fois l’envoi confirmé."
        ), "hint"))
        layout.addWidget(self.label(t(
            f"{len(plan['changes'])} matched · {len(plan['missing'])} skipped",
            f"{len(plan['changes'])} correspondances · {len(plan['missing'])} ignorés"
        )))
        table = QTableWidget(len(plan["changes"]) + len(plan["missing"]), 4)
        headers = [t("Monster", "Monstre"), t("Current", "Actuel"),
                   t("Scanned", "Scanné"), t("After sending", "Après envoi")]
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 4):
            table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(33)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setIconSize(QSize(28, 28))
        table.setItemDelegate(PortraitDelegate(table, self.portraits))
        for index, row in enumerate(plan["changes"]):
            name = QTableWidgetItem(row["name"])
            name.setData(PORTRAIT_ROLE, row["name"])
            table.setItem(index, 0, name)
            for column, value in enumerate((row["before"], row["scanned"], row["quantity"]), 1):
                cell = QTableWidgetItem(str(value))
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 3 and value != row["before"]:
                    cell.setForeground(QColor("#a0d6ac" if value > row["before"] else "#ffc399"))
                table.setItem(index, column, cell)
        for index, name in enumerate(plan["missing"], len(plan["changes"])):
            table.setSpan(index, 0, 1, 4)
            skipped = QTableWidgetItem(
                f"{t('Skipped · no unique quest match', 'Ignoré · aucune correspondance')} — {name}"
            )
            skipped.setData(PORTRAIT_ROLE, name)
            table.setItem(index, 0, skipped)
        layout.addWidget(table, 1)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(self.button(t("Cancel", "Annuler"), dialog.reject))
        layout.addLayout(actions)
        send = self.button(t("Send to MetaMob", "Envoyer à MetaMob"), dialog.accept, True)
        send.setEnabled(bool(plan["changes"]))
        if not plan["changes"]:
            layout.addWidget(self.label(t("Nothing to send. Choose another quest or scan.",
                                         "Rien à envoyer. Choisissez une autre quête ou un autre scan."), "hint"))
        actions.addWidget(send)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def apply_sync(self, plan):
        self.api.apply(plan)
        self.state["links"][plan["server"]] = plan["slug"]
        self.state["pending"] = None
        self.store.save()
        QMessageBox.information(self, APP_NAME,
                                self.tr("MetaMob sync complete.", "Synchronisation MetaMob terminée."))

    def closeEvent(self, event):
        self.pause()
        for farm_session in self.state.get("fast_farm_sessions", []):
            if farm_session.get("id") == self.fast_farm_session_id:
                farm_session["ended_at"] = datetime.now().isoformat(timespec="minutes")
                break
        self.state.pop("fast_farm_current_session_id", None)
        self.store.save()
        worker = getattr(self, "fast_farm_worker", None)
        if worker is not None and worker.isRunning():
            worker.wait()
        if self.hotkey_registered:
            WIN.UnregisterHotKey(None, FAST_FARM_HOTKEY_ID)
            self.hotkey_registered = False
        if self.fast_farm_filter is not None:
            QApplication.instance().removeNativeEventFilter(self.fast_farm_filter)
            self.fast_farm_filter = None
        for hotkey_id in self.browser_hotkey_ids:
            WIN.UnregisterHotKey(None, hotkey_id)
        self.browser_hotkey_ids.clear()
        self.hotkey_callbacks.clear()
        self.browser_bridge.stop()
        if self.editing:
            self.adjust()
        for area in self.areas.values():
            area.close()
        self.panel.hide()
        self.stop_dosoft()
        super().closeEvent(event)


if __name__ == "__main__":
    app_id = "Dorganizer.Windows.Desktop" if getattr(sys, "frozen", False) else "Dorganizer.Desktop"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(WINDOW_ICON)))
    app.setStyleSheet(STYLE)
    try:
        store = Store()
        store.path.parent.mkdir(exist_ok=True)
        lock = QLockFile(str(store.path.with_suffix(".lock")))
        if not lock.tryLock(0):
            raise ValueError("Dorganizer is already running / est déjà ouvert.")
        window = App(store)
    except (OSError, ValueError) as error:
        QMessageBox.critical(None, APP_NAME, str(error))
        sys.exit(1)
    set_native_window_icons(int(window.winId()), app_id)
    window.show()
    sys.exit(app.exec())
