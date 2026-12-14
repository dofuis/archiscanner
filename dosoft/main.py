# Modified for Dorganizer from LuframeCode's Dosoft (Apache License 2.0).
import os
import sys
import json
import ctypes
from pathlib import Path
import threading
import keyboard
import time
from queue import Queue, SimpleQueue
import win32api
import win32con
import win32gui
import win32process
from PIL import Image
import tkinter as tk
import customtkinter as ctk
import pystray
from pystray import MenuItem as item
import asyncio
import requests
import unicodedata
from uuid import uuid4
from tkinter import messagebox 
from app_version import APP_TITLE, ICON_PATH

# --- FORCAGE DU DPI AWARENESS (Règle les soucis 4K / Zoom Windows) ---
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except:
    try: ctypes.windll.user32.SetProcessDPIAware()
    except: pass

try:
    from winsdk.windows.ui.notifications.management import UserNotificationListener
    from winsdk.windows.ui.notifications import NotificationKinds
    WINSDK_AVAILABLE = True
except ImportError:
    WINSDK_AVAILABLE = False

from config_manager import Config
from logic import DofusLogic
from gui import OrganizerGUI
from radial_menu import RadialMenu
from shortcut_conflicts import conflicts_with_archiscanner
from i18n_manager import I18nManager
from keyboard_layout_manager import KeyboardLayoutManager
from debug_log import initialize as initialize_debug_log, record as debug_record


def try_load_windows_layout(layout_name):
    layout_map = {
        "azerty_fr": "0000040C",
        "qwerty_us": "00000409",
    }
    layout_code = layout_map.get(layout_name)
    if not layout_code:
        return
    try:
        ctypes.windll.user32.LoadKeyboardLayoutW(layout_code, 1 | 0x00000100)
    except Exception:
        pass


class OrganizerApp:
    def __init__(self, parent_pid=None):
        self.debug_log_path = initialize_debug_log()
        self.parent_pid = parent_pid
        self._parent_handle = None
        if parent_pid:
            try:
                self._parent_handle = ctypes.windll.kernel32.OpenProcess(0x00101000, False, int(parent_pid)) or None
            except Exception:
                self._parent_handle = None
        self._quitting = False
        self.tray_actions = SimpleQueue()
        self.control_dir = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ArchiScanner" / "Dosoft"
        self.config = Config()
        # Earlier builds opted every discovered tab into the cycle. Migrate
        # that default once, while preserving explicit choices made afterward.
        if not self.config.data.get("browser_tabs_default_unchecked_v1"):
            for row in self.config.data.setdefault("browser_tab_settings", {}).values():
                row["selected"] = False
            self.config.data["browser_tabs_default_unchecked_v1"] = True
            self.config.save()
        self._last_logged_cycle_signature = None
        debug_record(
            "config_loaded",
            dosoft_main=os.path.abspath(__file__),
            config_path=self.config.filename,
            browser_tab_rows=len(self.config.data.get("browser_tab_settings", {})),
            selected_rows=sum(bool(row.get("selected", False)) for row in self.config.data.get("browser_tab_settings", {}).values()),
            saved_tab_shortcuts=sum(bool(row.get("shortcut")) for row in self.config.data.get("browser_tab_settings", {}).values()),
            previous_key=self.config.data.get("prev_key"), next_key=self.config.data.get("next_key"),
            log_path=self.debug_log_path,
        )
        self.shortcuts_enabled = bool(self.config.data.get("shortcuts_enabled", True))
        self.i18n = I18nManager(self.config.data.get("language", "fr"))
        self.keymaps = KeyboardLayoutManager(self.config.data.get("keyboard_layout", "azerty_fr"))
        try_load_windows_layout(self.config.data.get("keyboard_layout", "azerty_fr"))
        self.logic = DofusLogic(self.config)
        self.browser_tabs = []
        self._last_received_tab_signature = None
        self.gui = OrganizerGUI(self)
        self.current_idx = 0
        self.pending_browser_focus_key = None
        self.pending_browser_focus_until = 0.0
        self.pending_browser_origin = None
        self.last_cycle_foreground = None
        self.browser_submit_lock = threading.Lock()
        self.focus_generation = 0
        self.focus_generation_lock = threading.Lock()
        self.cycle_lock = threading.RLock()
        self.pressed_hotkey_scans = set()
        self.browser_hotkey_handles = []
        self.hotkey_handles = []
        self.hotkey_registration_failures = []
        self.hotkey_action_queue = Queue()
        self.cycle_key_events = SimpleQueue()
        self.cycle_key_scans = {}
        self.browser_bridge_url = os.environ.get("ARCHISCANNER_BROWSER_BRIDGE_URL", "").rstrip("/")
        self.browser_bridge_code = os.environ.get("ARCHISCANNER_BROWSER_BRIDGE_CODE", "")
        self.browser_tabs_fetching = False
        self.hotkey_actions = {} 
        self.mouse_hotkeys = {}
        self.mouse_states = {}
        
        self.radial_focus = RadialMenu(self.gui.root, self.on_radial_focus_select, accent_color="#2ecc71", hover_color="#27ae60", center_icon_path="skin/character.png")
        threading.Thread(target=self.hotkey_action_worker, daemon=True).start()
        threading.Thread(target=self.log_cycle_key_events, daemon=True).start()
        
        saved_vol = self.config.data.get("volume_level", 50) / 100.0
        self.radial_focus.set_base_volume(saved_vol)
        
        threading.Thread(target=self.background_listener, daemon=True).start()
        
        self.setup_hotkeys()
        self.refresh()
        self.start_notification_listener()
        self.setup_system_tray()
        
        self.gui.root.after(1000, self.check_conflicting_software)
        self.gui.root.after(1200, self.refresh_browser_tabs)
        self.gui.root.after(1200, self.refresh_dofus_windows)

        if not self.config.data.get("tutorial_done", False):
            self.gui.root.after(800, self.gui.launch_tutorial)
        self.gui.root.after(150, self._poll_control_and_tray)
    
    def setup_system_tray(self):
        try: image = Image.open(ICON_PATH)
        except: image = Image.new('RGB', (64, 64), color=(44, 62, 80))

        menu = pystray.Menu(
            item(self.i18n.t("tray_show", "Afficher"), self.show_from_tray, default=True),
            item(self.i18n.t("tray_toggle", "Afficher/Cacher"), self.toggle_from_tray),
            item(self.i18n.t("tray_sort", "Trier Barre Windows"), self.sort_taskbar_from_tray),
            item(self.i18n.t("tray_refresh", "Rafraîchir"), self.refresh_from_tray),
            item(self.i18n.t("tray_quit", "Quitter"), self.quit_from_tray)
        )
        self.tray_icon = pystray.Icon("dorganizer_switcher_tray", image, "Dorganizer Switcher", menu)
        self.tray_icon.run_detached()

    def show_from_tray(self, icon, item):
        self.tray_actions.put("show")

    def toggle_from_tray(self, icon, item):
        self.tray_actions.put("toggle")

    def refresh_from_tray(self, icon, item):
        self.tray_actions.put("refresh")

    def sort_taskbar_from_tray(self, icon, item):
        self.tray_actions.put("sort")

    def quit_from_tray(self, icon, item):
        self.tray_actions.put("quit")

    def _consume_flag(self, filename):
        path = self.control_dir / filename
        if not path.exists():
            return False
        try:
            path.unlink()
        except OSError:
            pass
        return True

    def _poll_control_and_tray(self):
        if self._quitting:
            return
        while not self.tray_actions.empty():
            action = self.tray_actions.get()
            if action == "show":
                self.gui.show_window()
            elif action == "toggle":
                self.gui.toggle_visibility()
            elif action == "refresh":
                self.refresh()
            elif action == "sort":
                self.gui.trigger_sort_taskbar()
            elif action == "quit":
                self.quit_app()
                return
        if self._consume_flag("stop-switcher.flag"):
            self.quit_app()
            return
        if self._consume_flag("show-switcher.flag"):
            self.gui.show_window()
        if self._parent_handle and ctypes.windll.kernel32.WaitForSingleObject(self._parent_handle, 0) == 0:
            self.quit_app()
            return
        self.gui.root.after(150, self._poll_control_and_tray)

    def update_volume(self, volume_val):
        self.config.data["volume_level"] = volume_val
        self.config.save()
        vol_float = volume_val / 100.0
        self.radial_focus.set_base_volume(vol_float)

    def toggle_shortcuts(self):
        self.shortcuts_enabled = not self.shortcuts_enabled
        self.config.data["shortcuts_enabled"] = self.shortcuts_enabled
        self.config.save()
        if not self.shortcuts_enabled and self.radial_focus.is_open:
            self.radial_focus.hovered_index = -1
            self.gui.root.after(0, self.radial_focus.hide)
        self.gui.root.after(0, self.gui.update_shortcuts_button)

    def check_conflicting_software(self):
        if self.config.data.get("ignore_organizer_warning", False):
            return
        try:
            output = os.popen('tasklist /FI "IMAGENAME eq organizer.exe" /NH').read().lower()
            if "organizer.exe" in output:
                self.show_conflict_popup()
        except Exception: pass

    def show_conflict_popup(self):
        popup = ctk.CTkToplevel(self.gui.root)
        popup.title(self.i18n.t("popup_conflict_title", "⚠️ Conflit de logiciels détecté"))
        popup.geometry("480x250")
        popup.attributes("-topmost", True)
        popup.resizable(False, False)
        popup.transient(self.gui.root)
        
        popup.update_idletasks()
        x = self.gui.root.winfo_x() + (self.gui.root.winfo_width() // 2) - (480 // 2)
        y = self.gui.root.winfo_y() + (self.gui.root.winfo_height() // 2) - (250 // 2)
        popup.geometry(f"+{x}+{y}")

        msg = self.i18n.t(
            "popup_conflict_text",
            "Le logiciel 'Organizer' est actuellement ouvert.\nL'utilisation de deux gestionnaires de pages simultanément\nva créer des bugs et des conflits de focus sur Dorganizer Switcher.\n\nNous vous recommandons fortement de le fermer."
        )
        
        lbl = ctk.CTkLabel(popup, text=msg, justify="center", font=ctk.CTkFont(size=13))
        lbl.pack(pady=(20, 15))

        var_ignore = ctk.BooleanVar(value=False)
        chk = ctk.CTkCheckBox(popup, text=self.i18n.t("popup_conflict_ignore", "Ne plus m'afficher cet avertissement"), variable=var_ignore)
        chk.pack(pady=(0, 20))

        frame_btn = ctk.CTkFrame(popup, fg_color="transparent")
        frame_btn.pack(fill="x", padx=20)

        def on_close_organizer():
            if var_ignore.get():
                self.config.data["ignore_organizer_warning"] = True
                self.config.save()
            os.system("taskkill /F /IM organizer.exe /T")
            popup.destroy()
            self.gui.show_temporary_message(self.i18n.t("msg_organizer_closed", "✅ Organizer fermé avec succès !"), "#2ecc71")

        def on_keep_organizer():
            if var_ignore.get():
                self.config.data["ignore_organizer_warning"] = True
                self.config.save()
            popup.destroy()

        btn_close = ctk.CTkButton(frame_btn, text=self.i18n.t("btn_close_organizer", "Fermer Organizer"), fg_color="#27ae60", hover_color="#2ecc71", command=on_close_organizer)
        btn_close.pack(side="left", expand=True, padx=10)

        btn_keep = ctk.CTkButton(frame_btn, text=self.i18n.t("btn_keep_running", "Conserver"), fg_color="#7f8c8d", hover_color="#95a5a6", command=on_keep_organizer)
        btn_keep.pack(side="right", expand=True, padx=10)
        
        popup.grab_set()

    def get_vk(self, key_str):
        key_str = key_str.lower().strip()
        mapping = {
            "alt": win32con.VK_MENU, "ctrl": win32con.VK_CONTROL, "shift": win32con.VK_SHIFT,
            "left_click": 0x01, "right_click": 0x02, "middle_click": 0x04,
            "mouse4": 0x05, "mouse5": 0x06
        }
        if key_str in mapping: return mapping[key_str]
        
        scan_code = self.keymaps.key_to_scan(key_str)
        if scan_code is not None:
            vk = ctypes.windll.user32.MapVirtualKeyW(scan_code, 1) 
            if vk: return vk
            
        if len(key_str) == 1:
            vk_scan = ctypes.windll.user32.VkKeyScanW(ord(key_str))
            vk = vk_scan & 0xFF
            if vk != 0xFF:
                return vk
            return ord(key_str.upper())
        if key_str.startswith('f') and key_str[1:].isdigit():
            return 0x6F + int(key_str[1:])
        return None

    def is_hotkey_pressed(self, hk_str):
        if not hk_str: return False
        parts = hk_str.split('+')
        for p in parts:
            token = p.lower().strip()
            if token in {"ctrl", "alt", "shift"}:
                vk = self.get_vk(token)
                if vk is None or win32api.GetAsyncKeyState(vk) >= 0:
                    return False
                continue

            mouse_vk = self.get_vk(token) if "click" in token or "mouse" in token else None
            if mouse_vk is not None:
                if win32api.GetAsyncKeyState(mouse_vk) >= 0:
                    return False
                continue

            scan_code = self.keymaps.resolve_scan_code(token)
            if scan_code is not None:
                if not keyboard.is_pressed(scan_code):
                    return False
            elif not keyboard.is_pressed(token):
                return False
        return True

    def background_listener(self):
        radial_was_open = False
        
        while True:
            if not self.shortcuts_enabled:
                if radial_was_open:
                    radial_was_open = False
                    self.radial_focus.hovered_index = -1
                    self.gui.root.after(0, self.radial_focus.hide)
                self.mouse_states.clear()
                time.sleep(0.05)
                continue
            # Gestion des macros de souris (MB4, MB5, Clics)
            if hasattr(self, 'mouse_hotkeys'):
                for hk_str, func in self.mouse_hotkeys.items():
                    is_pressed = self.is_hotkey_pressed(hk_str)
                    was_pressed = self.mouse_states.get(hk_str, False)
                    
                    if is_pressed and not was_pressed:
                        self.mouse_states[hk_str] = True
                        def safe_mouse_execute(f=func):
                            self.release_modifiers()
                            f()
                        threading.Thread(target=safe_mouse_execute, daemon=True).start()
                    elif not is_pressed and was_pressed:
                        self.mouse_states[hk_str] = False

            # Gestion de la roue radiale
            radial_hk = self.config.data.get("radial_menu_hotkey", "")
            radial_active = self.config.data.get("radial_menu_active", True)
            
            if radial_active and radial_hk:
                is_pressed = self.is_hotkey_pressed(radial_hk)
                
                if is_pressed and not radial_was_open:
                    radial_was_open = True
                    is_retro = self.config.data.get("game_version", "Unity") == "Rétro"
                    
                    # Préparation des têtes Retro ou Unity
                    active_accs = []
                    for acc in self.logic.get_cycle_list():
                        cls = acc.get('classe', 'Inconnu')
                        if is_retro and cls != "Inconnu": cls = f"{cls}_retro"
                        active_accs.append({'name': acc['name'], 'classe': cls, 'hwnd': acc['hwnd']})
                    
                    fg_hwnd = win32gui.GetForegroundWindow()
                    current_name = None
                    for acc in active_accs:
                        if acc['hwnd'] == fg_hwnd:
                            current_name = acc['name']
                            break
                            
                    x, y = win32api.GetCursorPos()
                    self.gui.root.after(0, self.radial_focus.show, x, y, active_accs, current_name)
                    
                elif radial_was_open and not is_pressed:
                    radial_was_open = False
                    self.gui.root.after(0, self.radial_focus.hide)

            # Synchronisation de l'index au clic manuel
            try:
                self.sync_cycle_index_from_foreground()
            except Exception: pass
            time.sleep(0.01)

    def on_radial_focus_select(self, target_name):
        for acc in self.logic.all_accounts:
            if acc['name'] == target_name:
                self.logic.focus_window(acc['hwnd'])
                break
        
        cycle_list = self.get_switch_cycle()
        for index, item in enumerate(cycle_list):
            if item.get("kind") == "dofus" and item["target"]["name"] == target_name:
                self.current_idx = index
                break

    @staticmethod
    def browser_tab_key(tab):
        return tab["_dosoft_key"]

    def resolve_browser_tab_key(self, stale_tab):
        """Resolve a row callback to the current key after a browser refresh."""
        client_id = str(stale_tab.get("client_id", ""))
        tab_id = int(stale_tab.get("id", -1))
        exact = [tab for tab in self.browser_tabs
                 if str(tab.get("client_id", "")) == client_id
                 and int(tab.get("id", -2)) == tab_id]
        if exact:
            return self.browser_tab_key(exact[0])

        return None

    def set_browser_tabs(self, tabs):
        settings = self.config.data.setdefault("browser_tab_settings", {})
        changed = False
        next_order = max((int(row.get("order", -1)) for row in settings.values()), default=-1) + 1
        saved_keys = {
            (row.get("client_id"), row.get("tab_id")): key for key, row in settings.items()
        }
        prepared_tabs = [dict(tab) for tab in tabs]
        for tab in prepared_tabs:
            handle = (tab["client_id"], tab["id"])
            key = saved_keys.get(handle)
            if key is None:
                key = uuid4().hex
                saved_keys[handle] = key
                settings[key] = {
                    "client_id": handle[0], "tab_id": handle[1],
                    "selected": False, "shortcut": "", "order": next_order,
                }
                next_order += 1
                changed = True
            tab["_dosoft_key"] = key
        self.browser_tabs = prepared_tabs
        tab_signature = tuple((tab.get("_dosoft_key"), tab.get("id"), tab.get("browser"))
                              for tab in prepared_tabs)
        if tab_signature != self._last_received_tab_signature:
            self._last_received_tab_signature = tab_signature
            debug_record(
                "browser_tabs_received",
                count=len(prepared_tabs),
                tabs=[{
                    "key": tab.get("_dosoft_key"),
                    "tab_id": tab.get("id"),
                    "selected": bool(settings.get(tab.get("_dosoft_key"), {}).get("selected", False)),
                    "shortcut": settings.get(tab.get("_dosoft_key"), {}).get("shortcut", ""),
                } for tab in prepared_tabs],
            )
        if changed:
            self.config.save()

    def get_switch_cycle(self):
        items = [{"kind": "dofus", "key": acc["hwnd"], "target": acc}
                 for acc in self.logic.get_cycle_list()]
        settings = self.config.data.get("browser_tab_settings", {})
        selected = []
        for tab in self.browser_tabs:
            key = self.browser_tab_key(tab)
            row = settings.get(key, {})
            if row.get("selected", False):
                selected.append((key, tab, row))
        selected.sort(key=lambda item: int(item[2].get("order", 0)))
        items.extend({"kind": "browser", "key": key, "target": tab}
                     for key, tab, _settings in selected)
        cycle_signature = tuple((item["kind"], item.get("key")) for item in items)
        if cycle_signature != self._last_logged_cycle_signature:
            self._last_logged_cycle_signature = cycle_signature
            debug_record("cycle_members_changed", items=cycle_signature)
        return items

    def update_browser_tab_setting(self, key, **changes):
        row = self.config.data.setdefault("browser_tab_settings", {}).get(key)
        if row is None:
            debug_record("tab_setting_rejected_missing_key", key=key, changes=changes)
            return False
        with self.cycle_lock:
            old_cycle = self.get_switch_cycle()
            old_item = old_cycle[self.current_idx] if 0 <= self.current_idx < len(old_cycle) else None
            before = {name: row.get(name) for name in changes}
            row.update(changes)
            new_cycle = self.get_switch_cycle()
            if old_item is not None:
                old_identity = (old_item["kind"], old_item.get("key"),
                                old_item["target"].get("name") if old_item["kind"] == "dofus" else None)
                self.current_idx = next((index for index, item in enumerate(new_cycle)
                                         if (item["kind"], item.get("key"),
                                             item["target"].get("name") if item["kind"] == "dofus" else None)
                                         == old_identity),
                                        min(self.current_idx, max(0, len(new_cycle) - 1)))
            else:
                self.current_idx = 0
            self.config.save()
            debug_record(
                "tab_setting_saved",
                key=key,
                before=before,
                after={name: row.get(name) for name in changes},
                old_browser_count=sum(item["kind"] == "browser" for item in old_cycle),
                new_browser_count=sum(item["kind"] == "browser" for item in new_cycle),
                config_selected=bool(row.get("selected", False)),
                current_index=self.current_idx,
            )
        return True

    def set_browser_tab_shortcut(self, key, shortcut):
        shortcut = "+".join(part.strip() for part in str(shortcut or "").lower().split("+"))
        settings = self.config.data.setdefault("browser_tab_settings", {})
        row = settings.get(key)
        if row is None:
            debug_record("shortcut_rejected_missing_tab", key=key, shortcut=shortcut)
            return False
        debug_record("shortcut_assignment_started", key=key, shortcut=shortcut)
        if shortcut:
            parts = [part.strip() for part in shortcut.split("+") if part.strip()]
            modifiers = {"ctrl", "alt", "shift"}
            main_keys = [part for part in parts if part not in modifiers]
            blocked_system_shortcuts = {
                "alt+tab", "alt+esc", "alt+f4", "alt+space", "ctrl+esc",
                "ctrl+alt+delete", "ctrl+alt+del", "ctrl+shift+esc",
            }
            if (not parts or len(main_keys) != 1
                    or not (set(parts) & modifiers)
                    or any("click" in part or "mouse" in part for part in parts)
                    or shortcut in blocked_system_shortcuts):
                debug_record("shortcut_rejected_invalid", key=key, shortcut=shortcut)
                self.gui.show_temporary_message(
                    self.i18n.t(
                        "browser_tab_shortcut_invalid",
                        "Choisissez un raccourci clavier avec Ctrl, Alt ou Maj. Les clics et raccourcis système sont refusés.",
                    ),
                    "#c0392b",
                )
                return False
            reserved = {
                str(value).strip().lower()
                for name, value in self.config.data.items()
                if (name.endswith("_key") or name.endswith("_hotkey")) and value
            }
            reserved.update(str(value).strip().lower()
                            for value in self.config.data.get("cycle_row_binds", []) if value)
            reserved.update(str(value).strip().lower()
                            for value in self.config.data.get("persistent_character_binds", {}).values() if value)
            reserved.update(
                str(other.get("shortcut", "")).strip().lower()
                for other_key, other in settings.items() if other_key != key and other.get("shortcut")
            )
            if shortcut in reserved or conflicts_with_archiscanner(shortcut):
                debug_record("shortcut_rejected_conflict", key=key, shortcut=shortcut,
                             conflicts_with_archiscanner=conflicts_with_archiscanner(shortcut),
                             reserved_match=shortcut in reserved)
                self.gui.show_temporary_message(
                    self.i18n.t("browser_tab_shortcut_conflict", "Ce raccourci est déjà utilisé."),
                    "#c0392b",
                )
                return False
        previous_shortcut = row.get("shortcut", "")
        row["shortcut"] = shortcut
        self.setup_hotkeys()
        if shortcut and shortcut in self.hotkey_registration_failures:
            debug_record("shortcut_registration_failed", key=key, shortcut=shortcut,
                         failures=self.hotkey_registration_failures)
            row["shortcut"] = previous_shortcut
            self.setup_hotkeys()
            self.gui.show_temporary_message(
                self.i18n.t(
                    "browser_tab_shortcut_registration_failed",
                    "Windows could not register that shortcut. Choose another key combination.",
                ),
                "#c0392b",
            )
            return False
        self.config.save()
        debug_record("shortcut_assignment_saved", key=key, shortcut=shortcut,
                     registered=bool(shortcut), failures=self.hotkey_registration_failures)
        return True

    def register_action(self, hk_str, func, modifier_workaround=True):
        if not hk_str: return
        hk_str = hk_str.lower().strip()
        
        if 'click' in hk_str or 'mouse' in hk_str:
            self.mouse_hotkeys[hk_str] = func
            return
            
        parts = [part.strip() for part in hk_str.split('+') if part.strip()]
        modifiers = [part for part in parts[:-1] if part in ('ctrl', 'alt', 'shift')]
        if len(modifiers) != len(parts) - 1:
            self.hotkey_registration_failures.append(hk_str)
            debug_record("hotkey_registration_invalid_parts", shortcut=hk_str, parts=parts)
            return False
        main_scan = self.keymaps.resolve_scan_code(parts[-1])
        if main_scan is None:
            self.hotkey_registration_failures.append(hk_str)
            debug_record("hotkey_registration_no_scan_code", shortcut=hk_str, key=parts[-1])
            return False
        # Use physical scan codes from the selected keyboard layout. Suppression
        # prevents Tab and assigned shortcuts from also reaching the game/browser.
        # keyboard.add_hotkey accepts a tuple of physical scan codes, but its
        # internal registration table uses the supplied object as a dict key.
        # A list registers a hook and then raises TypeError when it is stored.
        hotkey = tuple([*modifiers, main_scan])
        try:
            handle = keyboard.add_hotkey(
                hotkey,
                lambda action=func, registered_key=hk_str:
                    self.enqueue_registered_action(action, registered_key, modifier_workaround),
                suppress=True,
                trigger_on_release=True,
            )
            self.hotkey_handles.append(handle)
            debug_record("hotkey_registered", shortcut=hk_str, scan_code=main_scan)
            return True
        except Exception as error:
            self.hotkey_registration_failures.append(hk_str)
            debug_record("hotkey_registration_exception", shortcut=hk_str,
                         error=repr(error))
            return False

    def enqueue_registered_action(self, action, shortcut="", modifier_workaround=True):
        if not self.shortcuts_enabled or getattr(self.gui, "is_listening", False):
            debug_record("hotkey_trigger_ignored", shortcut=shortcut,
                         enabled=self.shortcuts_enabled,
                         listening=getattr(self.gui, "is_listening", False))
            return
        debug_record("hotkey_triggered", shortcut=shortcut)
        mods = set()
        if modifier_workaround:
            if win32api.GetAsyncKeyState(win32con.VK_CONTROL) < 0: mods.add("ctrl")
            if win32api.GetAsyncKeyState(win32con.VK_MENU) < 0: mods.add("alt")
            if win32api.GetAsyncKeyState(win32con.VK_SHIFT) < 0: mods.add("shift")
        self.enqueue_hotkey_action(action, mods)

    def observe_cycle_key(self, event):
        shortcut = self.cycle_key_scans.get(event.scan_code)
        if shortcut is not None:
            self.cycle_key_events.put((shortcut, event.scan_code, event.event_type, time.monotonic(),
                                       win32gui.GetForegroundWindow(), self.gui.is_listening,
                                       self.shortcuts_enabled))
        return True

    def log_cycle_key_events(self):
        while True:
            shortcut, scan, event_type, observed_at, foreground, listening, enabled = self.cycle_key_events.get()
            debug_record("cycle_key_input", shortcut=shortcut, scan=scan, event_type=event_type,
                         observed_at=observed_at, foreground=foreground, listening=listening, enabled=enabled)

    def _execute_advanced_and_update(self, mode, identifier):
        with self.cycle_lock:
            cycle = self.get_switch_cycle()
            if mode == "cycle":
                index = int(identifier)
            else:
                index = next((i for i, item in enumerate(cycle)
                              if item["kind"] == "dofus" and item["target"]["name"] == str(identifier)), -1)
            if not 0 <= index < len(cycle):
                return
            self.current_idx = index
            item = cycle[index]
        self.focus_switch_item(item)

    def release_modifiers(self):
        """Force Windows à relâcher les touches Ctrl, Alt et Shift après la saisie."""
        try:
            win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
            win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)
            win32api.keybd_event(win32con.VK_SHIFT, 0, win32con.KEYEVENTF_KEYUP, 0)
        except: pass

    def restore_modifiers(self, mods):
        try:
            if 'alt' in mods: win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
            if 'ctrl' in mods: win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
            if 'shift' in mods: win32api.keybd_event(win32con.VK_SHIFT, 0, 0, 0)
        except: pass

    def global_hook_listener(self, event):
        if event.event_type == keyboard.KEY_UP:
            self.pressed_hotkey_scans.discard(event.scan_code)
            return
        if not self.shortcuts_enabled:
            return
        if event.event_type != keyboard.KEY_DOWN: return
        if getattr(self.gui, "is_listening", False):
            return
        
        current_mods = set()
        if win32api.GetAsyncKeyState(win32con.VK_CONTROL) < 0: current_mods.add('ctrl')
        if win32api.GetAsyncKeyState(win32con.VK_MENU) < 0: current_mods.add('alt')
        if win32api.GetAsyncKeyState(win32con.VK_SHIFT) < 0: current_mods.add('shift')
        
        key = (frozenset(current_mods), event.scan_code)
        if key in self.hotkey_actions:
            if event.scan_code in self.pressed_hotkey_scans:
                return
            self.pressed_hotkey_scans.add(event.scan_code)
            action = self.hotkey_actions[key]
            self.enqueue_hotkey_action(action, current_mods)

    def enqueue_hotkey_action(self, action, mods=None):
        self.hotkey_action_queue.put((action, set(mods or [])))

    def hotkey_action_worker(self):
        while True:
            action, mods = self.hotkey_action_queue.get()
            try:
                if mods:
                    self.release_modifiers()
                action()
                time.sleep(0.05)
            except Exception as error:
                debug_record("hotkey_action_exception", action=getattr(action, "__name__", "callback"),
                             error=repr(error))
            finally:
                self.restore_modifiers(mods)
                self.hotkey_action_queue.task_done()

    def setup_hotkeys(self):
        keyboard.unhook_all()
        self.pressed_hotkey_scans.clear()
        self.browser_hotkey_handles.clear()
        self.hotkey_handles.clear()
        self.hotkey_registration_failures.clear()
        self.hotkey_actions = {} 
        self.mouse_hotkeys = {} 
        self.mouse_states = {}  
        
        cfg = self.config.data
        self.cycle_key_scans = {}
        for config_key in ("prev_key", "next_key"):
            shortcut = cfg.get(config_key, "")
            if shortcut and "click" not in shortcut and "mouse" not in shortcut:
                scan = self.keymaps.resolve_scan_code(shortcut.rsplit("+", 1)[-1])
                if scan is not None:
                    self.cycle_key_scans[scan] = shortcut
        if self.cycle_key_scans:
            keyboard.hook(self.observe_cycle_key, suppress=True)
        
        # Binds avancés dynamiques
        mode = cfg.get("advanced_bind_mode", "cycle")
        if mode == "cycle":
            row_binds = cfg.get("cycle_row_binds", [])
            for index, bind_str in enumerate(row_binds):
                if bind_str:
                    self.register_action(bind_str, lambda idx=index: self._execute_advanced_and_update("cycle", idx),
                                         modifier_workaround=False)
        elif mode == "bind":
            char_binds = cfg.get("persistent_character_binds", {})
            for pseudo, bind_str in char_binds.items():
                if bind_str:
                    self.register_action(bind_str, lambda ps=pseudo: self._execute_advanced_and_update("bind", ps))

        for tab_key, row in cfg.get("browser_tab_settings", {}).items():
            bind_str = row.get("shortcut", "")
            if bind_str:
                self.register_action(
                    bind_str,
                    lambda key=tab_key: self.focus_saved_browser_tab(key),
                    modifier_workaround=False,
                )
                    
        try:
            if cfg.get("prev_key"): self.register_action(cfg["prev_key"], self.prev_char, modifier_workaround=False)
            if cfg.get("next_key"): self.register_action(cfg["next_key"], self.next_char, modifier_workaround=False)
            if cfg.get("leader_key"): self.register_action(cfg["leader_key"], self.focus_leader)
            if cfg.get("toggle_app_key"): self.register_action(cfg["toggle_app_key"], lambda: self.gui.root.after(0, self.gui.toggle_visibility))
            if cfg.get('refresh_key'): self.register_action(cfg['refresh_key'], self.refresh)
            if cfg.get('quit_key'):    self.register_action(cfg['quit_key'],   self.quit_app) 
        except Exception as error:
            self.hotkey_registration_failures.append(str(error))
        debug_record("hotkey_setup_finished",
                     registered=len(self.hotkey_handles),
                     failures=self.hotkey_registration_failures)

    def refresh_dofus_windows(self):
        windows = self.logic.find_client_windows()
        if windows != self.logic.last_window_snapshot:
            self.refresh(windows)
        self.gui.root.after(1200, self.refresh_dofus_windows)

    def refresh(self, windows=None):
        with self.cycle_lock:
            slots = self.logic.scan_slots(windows)
        self.gui.root.after(0, self.gui.refresh_list, slots)

    def refresh_browser_tabs(self):
        if not self.browser_bridge_url or not self.browser_bridge_code:
            debug_record("browser_bridge_not_configured",
                         bridge_url=bool(self.browser_bridge_url),
                         bridge_code=bool(self.browser_bridge_code))
            self.gui.root.after(0, self.gui.update_browser_tabs, [], False)
        elif not self.browser_tabs_fetching:
            self.browser_tabs_fetching = True
            threading.Thread(target=self._load_browser_tabs, daemon=True).start()
        if self.gui.root.winfo_exists():
            self.gui.root.after(2500, self.refresh_browser_tabs)

    def _load_browser_tabs(self):
        tabs = []
        available = False
        try:
            response = requests.get(
                f"{self.browser_bridge_url}/tabs",
                params={"code": self.browser_bridge_code}, timeout=2.5,
            )
            response.raise_for_status()
            result = response.json()
            tabs = result.get("tabs", [])
            available = result.get("connected", False)
            debug_record("browser_bridge_tabs_result", connected=available,
                         count=len(tabs), status=response.status_code)
        except Exception as error:
            debug_record("browser_bridge_tabs_error", error=type(error).__name__)
        finally:
            self.browser_tabs_fetching = False
        try:
            self.gui.root.after(0, self.gui.update_browser_tabs, tabs, available)
        except Exception:
            pass

    def focus_browser_tab(self, tab):
        key = self.resolve_browser_tab_key(tab)
        if key:
            self.enqueue_hotkey_action(lambda: self.focus_saved_browser_tab(key))

    def next_focus_generation(self):
        with self.focus_generation_lock:
            self.focus_generation += 1
            return self.focus_generation

    def focus_saved_browser_tab(self, tab_key, generation=None, direction=None, started_at=None):
        with self.cycle_lock:
            tab = next((tab for tab in self.browser_tabs if self.browser_tab_key(tab) == tab_key), None)
            if tab is None or not self.browser_bridge_url or not self.browser_bridge_code:
                debug_record("browser_focus_unavailable", key=tab_key)
                return
            if generation is None:
                generation = self.next_focus_generation()
            for index, item in enumerate(self.get_switch_cycle()):
                if item.get("key") == tab_key:
                    self.current_idx = index
                    break
            origin = win32gui.GetForegroundWindow()
            self.pending_browser_origin = origin
            self.pending_browser_focus_key = tab_key
            self.pending_browser_focus_until = time.monotonic() + 3.0

        threading.Thread(target=self.select_browser_tab,
                         args=(tab, tab_key, generation, origin, direction, started_at),
                         daemon=True).start()

    def select_browser_tab(self, tab, tab_key, generation, origin, direction, started_at):
        payload = {
            "code": self.browser_bridge_code,
            "client_id": tab["client_id"],
            "tab_id": tab["id"],
            "window_id": tab["window_id"],
        }
        activated = False
        sequence = None
        try:
            with self.browser_submit_lock:
                if generation != self.focus_generation:
                    return
                response = requests.post(f"{self.browser_bridge_url}/tab-select", json=payload, timeout=0.75)
                response.raise_for_status()
                sequence = response.json()["sequence"]
            status = requests.get(f"{self.browser_bridge_url}/tab-focus",
                                  params={"code": self.browser_bridge_code,
                                          "sequence": sequence, "wait": 1}, timeout=1.6)
            status.raise_for_status()
            result = status.json()
            activated = result["activated"] is True
            debug_record("browser_focus_result", key=tab_key, tab_id=tab["id"],
                         sequence=sequence, activated=result["activated"], failed_at=result.get("failed_at"))
            if activated and result.get("title"):
                tab = {**tab, "title": result["title"]}
        except (requests.RequestException, KeyError, ValueError) as error:
            debug_record("browser_focus_error", key=tab_key, sequence=sequence, error=type(error).__name__)

        focused = activated and self.focus_native_browser_window(tab, generation, origin)
        with self.cycle_lock:
            if generation != self.focus_generation:
                debug_record("browser_focus_superseded", key=tab_key, generation=generation)
                return
            if not focused:
                # Keep the cursor on the failed destination so the next press can advance.
                self.pending_browser_focus_until = time.monotonic() + 10
        if focused:
            self.gui.root.after(0, self.hide_after_switch, generation)
        if direction is not None:
            self.record_cycle_result(direction, "browser", tab_key, focused, started_at)

    def hide_after_switch(self, generation):
        if generation == self.focus_generation:
            self.gui.hide_to_tray()

    def focus_native_browser_window(self, tab, generation, origin):
        """Use the switcher’s foreground workaround after the extension activates a tab."""
        def normalized_title(value):
            value = "".join(
                char for char in str(value).casefold()
                if unicodedata.category(char) != "Cf"
            )
            return " ".join(value.split())

        title = normalized_title(tab.get("title", ""))
        browser = str(tab.get("browser", "")).casefold()
        browser_suffix = "microsoft edge" if "edge" in browser else "google chrome"
        deadline = time.monotonic() + 0.65
        browser_windows = set()
        while time.monotonic() < deadline:
            with self.focus_generation_lock:
                if generation != self.focus_generation:
                    return
            matches = []

            def inspect_window(hwnd, _parameter):
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                try:
                    if win32gui.GetClassName(hwnd) != "Chrome_WidgetWin_1":
                        return True
                    window_title = normalized_title(win32gui.GetWindowText(hwnd))
                    if browser_suffix not in window_title:
                        return True
                    browser_windows.add(hwnd)
                    if title and title in window_title:
                        matches.append(hwnd)
                except Exception:
                    pass
                return True

            try:
                win32gui.EnumWindows(inspect_window, None)
            except Exception:
                return
            if matches:
                with self.cycle_lock:
                    foreground = win32gui.GetForegroundWindow()
                    if generation != self.focus_generation or foreground != origin:
                        debug_record("browser_focus_abandoned", tab_id=tab["id"], generation=generation)
                        return False
                    target = foreground if foreground in matches else matches[0]
                    self.pending_browser_origin = target
                    if target != foreground:
                        self.logic.focus_window(target)
                    focused = self.wait_for_foreground((target,))
                    debug_record("browser_native_foreground", tab_id=tab["id"], focused=focused)
                    return focused
            time.sleep(0.05)
        debug_record("browser_native_foreground", tab_id=tab.get("id"), focused=False,
                     reason="no_matching_window", browser_window_count=len(browser_windows))
        return False

    @staticmethod
    def wait_for_foreground(handles):
        deadline = time.monotonic() + 0.18
        while win32gui.GetForegroundWindow() not in handles:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.015)
        return True

    def focus_switch_item(self, item, direction=None, started_at=None, generation=None):
        with self.cycle_lock:
            if generation is None:
                generation = self.next_focus_generation()
            self.pending_browser_focus_key = None
            debug_record("cycle_focus_requested", kind=item["kind"], key=item["key"], generation=generation)
            if item["kind"] == "browser":
                self.focus_saved_browser_tab(item["key"], generation, direction, started_at)
                return
        hwnd = item["target"]["hwnd"]
        self.logic.focus_window(hwnd)
        focused = self.wait_for_foreground((hwnd,))
        debug_record("dofus_native_foreground", hwnd=hwnd, focused=focused)
        if focused:
            self.gui.root.after(0, self.hide_after_switch, generation)
        if direction is not None:
            self.record_cycle_result(direction, "dofus", hwnd, focused, started_at)

    @staticmethod
    def record_cycle_result(direction, kind, key, focused, started_at):
        event = "cycle_completed" if focused else "cycle_failed"
        debug_record(event, direction=direction, kind=kind, key=key,
                     elapsed_ms=round((time.monotonic() - started_at) * 1000))

    def sync_cycle_index_from_foreground(self):
        with self.cycle_lock:
            cycle = self.get_switch_cycle()
            if not cycle:
                return
            foreground = win32gui.GetForegroundWindow()
            if foreground != self.last_cycle_foreground:
                self.last_cycle_foreground = foreground
                foreground_class = win32gui.GetClassName(foreground) if foreground else ""
                kind = {"UnityWndClass": "dofus", "Chrome_WidgetWin_1": "chromium"}.get(foreground_class, "other")
                debug_record("cycle_foreground_changed", hwnd=foreground, kind=kind,
                             generation=self.focus_generation, pending_tab=self.pending_browser_focus_key)
            if self.pending_browser_focus_key:
                if foreground != self.pending_browser_origin:
                    self.next_focus_generation()
                    self.pending_browser_focus_key = None
                elif time.monotonic() < self.pending_browser_focus_until:
                    return
                else:
                    self.pending_browser_focus_key = None
            for index, item in enumerate(cycle):
                if item["kind"] == "dofus" and item["target"]["hwnd"] == foreground:
                    self.current_idx = index
                    return
            if not foreground or win32gui.GetClassName(foreground) != "Chrome_WidgetWin_1":
                return
            foreground_title = win32gui.GetWindowText(foreground).casefold()
            for index, item in enumerate(cycle):
                if item["kind"] != "browser":
                    continue
                tab = item["target"]
                browser = str(tab.get("browser", "")).casefold()
                if browser in foreground_title and tab.get("active") and tab.get("window_focused"):
                    self.current_idx = index
                    return
    
    def focus_leader(self):
        hwnd = self.logic.leader_hwnd
        if hwnd:
            self.focus_switch_item({"kind": "dofus", "key": hwnd, "target": {"hwnd": hwnd}})
            leader_name = self.config.data.get("leader_name", "")
            for index, item in enumerate(self.get_switch_cycle()):
                if item["kind"] == "dofus" and item["target"]["name"] == leader_name:
                    self.current_idx = index
                    break

    def next_char(self):
        self.cycle_step(1, "cycle_next")

    def prev_char(self):
        self.cycle_step(-1, "cycle_previous")

    def cycle_step(self, direction, event):
        started_at = time.monotonic()
        with self.cycle_lock:
            self.sync_cycle_index_from_foreground()
            cycle = self.get_switch_cycle()
            if not cycle:
                debug_record(event + "_empty")
                return
            self.current_idx = (self.current_idx + direction) % len(cycle)
            item = cycle[self.current_idx]
            generation = self.next_focus_generation()
            self.pending_browser_focus_key = None
            debug_record(event, index=self.current_idx, count=len(cycle), kind=item["kind"], key=item["key"])
        self.focus_switch_item(item, direction, started_at, generation)

    def quit_app(self):
        if self._quitting:
            return
        self._quitting = True
        try:
            pid_file = self.control_dir / "switcher.pid"
            if pid_file.exists():
                data = json.loads(pid_file.read_text(encoding="utf-8"))
                if int(data.get("pid", 0)) == os.getpid():
                    pid_file.unlink()
        except Exception:
            pass
        if self._parent_handle:
            try:
                ctypes.windll.kernel32.CloseHandle(self._parent_handle)
            except Exception:
                pass
            self._parent_handle = None
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        try:
            self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.gui.root.after(0, self.gui.root.destroy)
        except Exception:
            os._exit(0)

    def start_notification_listener(self):
        if not WINSDK_AVAILABLE:
            return

        def run_async_loop():
            try:
                import pythoncom
                pythoncom.CoInitializeEx(0, pythoncom.COINIT_MULTITHREADED)
            except Exception:
                pass

            mode = self.config.data.get("notif_api_mode", "v2")
            if mode == "v1":
                engine = self.poll_notifications
            elif mode == "v3":
                engine = self._poll_notifications_v3
            else:
                engine = self._poll_notifications_v2

            while True:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(engine())
                except Exception:
                    pass
                finally:
                    try:
                        loop.close()
                    except Exception:
                        pass
                time.sleep(3)

        threading.Thread(target=run_async_loop, daemon=True).start()

    async def poll_notifications(self):
        while True:
            try:
                listener = UserNotificationListener.current
                access = await listener.request_access_async()
                if access != 1:
                    await asyncio.sleep(5)
                    continue

                seen_ids = set()
                first_pass = True

                while True:
                    try:
                        is_retro = self.config.data.get("game_version", "Unity") == "Rétro"
                        is_autofocus_on = self.config.data.get("auto_focus_retro", False)
                        notifs = await listener.get_notifications_async(NotificationKinds.TOAST)
                        current_ids = set()

                        for n in notifs:
                            current_ids.add(n.id)
                            if n.id not in seen_ids:
                                seen_ids.add(n.id)
                                if not first_pass and is_retro and is_autofocus_on:
                                    try:
                                        binding = n.notification.visual.bindings[0]
                                        texts = [t.text for t in binding.get_text_elements()]
                                        for ligne in texts:
                                            if " - Dofus Retro" in ligne:
                                                pseudo = ligne.split(" - ")[0].strip()
                                                cycle_list = self.logic.get_cycle_list()
                                                for index, acc in enumerate(cycle_list):
                                                    if acc['name'] == pseudo:
                                                        self.gui.root.after(0, self.logic.focus_window, acc['hwnd'])
                                                        self.current_idx = index
                                                        break
                                                break
                                    except Exception:
                                        pass

                        seen_ids.intersection_update(current_ids)
                        first_pass = False
                    except Exception:
                        pass
                    await asyncio.sleep(0.5)
            except Exception:
                pass
            await asyncio.sleep(3)

    # ==========================================
    # MOTEUR V2 : AVEC NETTOYAGE NOTIFICATIONS
    # ==========================================
    async def _poll_notifications_v2(self):
        while True:
            try:
                listener = UserNotificationListener.current
                access = await listener.request_access_async()
                if access != 1:
                    await asyncio.sleep(5)
                    continue

                seen_ids = set()
                first_pass = True

                async def remove_notif_delayed(notif_id):
                    await asyncio.sleep(1.0)
                    try:
                        listener.remove_notification(notif_id)
                    except Exception:
                        pass

                while True:
                    try:
                        is_retro = self.config.data.get("game_version", "Unity") == "Rétro"
                        is_autofocus_on = self.config.data.get("auto_focus_retro", False)
                        notifs = await listener.get_notifications_async(NotificationKinds.TOAST)
                        current_ids = set()

                        for n in notifs:
                            current_ids.add(n.id)
                            if n.id not in seen_ids:
                                seen_ids.add(n.id)
                                if not first_pass and is_retro and is_autofocus_on:
                                    try:
                                        binding = n.notification.visual.bindings[0]
                                        texts = [t.text for t in binding.get_text_elements()]
                                        is_dofus_notif = False
                                        for ligne in texts:
                                            if " - Dofus Retro" in ligne:
                                                is_dofus_notif = True
                                                pseudo = ligne.split(" - ")[0].strip()
                                                cycle_list = self.logic.get_cycle_list()
                                                for index, acc in enumerate(cycle_list):
                                                    if acc['name'] == pseudo:
                                                        self.gui.root.after(0, self.logic.focus_window, acc['hwnd'])
                                                        self.current_idx = index
                                                        break
                                                break
                                        if is_dofus_notif:
                                            asyncio.create_task(remove_notif_delayed(n.id))
                                    except Exception:
                                        pass

                        seen_ids.intersection_update(current_ids)
                        first_pass = False
                    except Exception:
                        pass
                    await asyncio.sleep(0.5)
            except Exception:
                pass
            await asyncio.sleep(3)

    # ==========================================
    # MOTEUR V3 : POLLING RAPIDE SANS NETTOYAGE
    # ==========================================
    async def _poll_notifications_v3(self):
        while True:
            try:
                listener = UserNotificationListener.current
                access = await listener.request_access_async()
                if access != 1:
                    await asyncio.sleep(5)
                    continue

                seen_ids = set()
                first_pass = True

                while True:
                    is_retro = self.config.data.get("game_version", "Unity") == "Rétro"
                    is_autofocus_on = self.config.data.get("auto_focus_retro", False)
                    try:
                        notifs = await listener.get_notifications_async(NotificationKinds.TOAST)
                        current_ids = {n.id for n in notifs}

                        for n in notifs:
                            if n.id not in seen_ids:
                                seen_ids.add(n.id)
                                if not first_pass and is_retro and is_autofocus_on:
                                    try:
                                        binding = n.notification.visual.bindings[0]
                                        for t in binding.get_text_elements():
                                            if " - Dofus Retro" in t.text:
                                                pseudo = t.text.split(" - ")[0].strip()
                                                for index, acc in enumerate(self.logic.get_cycle_list()):
                                                    if acc['name'] == pseudo:
                                                        self.gui.root.after(0, self.logic.focus_window, acc['hwnd'])
                                                        self.current_idx = index
                                                        break
                                                break
                                    except Exception:
                                        pass

                        seen_ids.intersection_update(current_ids)
                    except Exception:
                        pass

                    first_pass = False
                    await asyncio.sleep(0.3)
            except Exception:
                pass
            await asyncio.sleep(3)
                

def is_admin():
    try: return ctypes.windll.shell32.IsUserAnAdmin()
    except: return False

def run_as_admin():
    if getattr(sys, 'frozen', False):
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv[1:]), None, 1)
    else:
        script = os.path.abspath(sys.argv[0])
        params = ' '.join([f'"{arg}"' for arg in sys.argv[1:]])
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{script}" {params}', None, 1)

def handle_multiple_instances():
    i18n = I18nManager(Config().data.get("language", "fr"))
    mutex_name = "DOSOFT_SINGLE_INSTANCE_MUTEX"
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)
    if ctypes.windll.kernel32.GetLastError() == 183:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        rep = messagebox.askyesno(i18n.t("header_instace_off", "Instance détectée"),i18n.t("popup_conflict_instance_text","Une instance de Dorganizer Switcher est déjà en cours d'exécution !\n\nVoulez-vous fermer l'ancienne instance pour ouvrir celle-ci ?"))
        if rep:
           
            hwnd = win32gui.FindWindow(None, APP_TITLE)
            if hwnd:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    handle = ctypes.windll.kernel32.OpenProcess(1, False, pid)
                    ctypes.windll.kernel32.TerminateProcess(handle, 0)
                    ctypes.windll.kernel32.CloseHandle(handle)
                except: pass
            time.sleep(0.5) 
            root.destroy()
        else:
            root.destroy()
            sys.exit(0)
    return mutex

def start_application():
    if not is_admin():
        run_as_admin()
        sys.exit() 
    _app_mutex = handle_multiple_instances()

    app = OrganizerApp()
    app.gui.run()

if __name__ == "__main__":
    start_application()
