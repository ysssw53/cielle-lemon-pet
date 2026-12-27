import os
import sys
import json
import math
import time
import random
import ctypes
import shutil
import zipfile
import tempfile
import threading
from ctypes import wintypes

from PyQt6.QtCore import Qt, QTimer, QPoint, QPointF, QRectF, QLocale
from PyQt6.QtGui import (
    QPixmap, QImage, QBitmap, QRegion, QPainter, QColor, QPen, QBrush,
    QFont, QFontMetricsF, QPainterPath, QAction, QIcon, QTransform, QPolygonF
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QMenu, QSystemTrayIcon,
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QDoubleSpinBox, QPushButton, QGroupBox, QFileDialog, QMessageBox
)

ENGINE_VERSION = "v2.1"
IS_FROZEN = bool(getattr(sys, "frozen", False))
RUNTIME_TAG = f"StrinovaPet {ENGINE_VERSION} · {'正式 EXE 版' if IS_FROZEN else '源码调试版'}"

# ---------------------------------------------------------------------------
# Paths (supports both source .py and PyInstaller frozen .exe!)
# Note: characters/ & settings.json live next to the executable so users can
# drop new character pack folders right in without recompiling!
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = APP_DIR

CHARACTERS_DIR = os.path.join(APP_DIR, "characters")
if not os.path.isdir(CHARACTERS_DIR) and os.path.isdir(os.path.join(BUNDLE_DIR, "characters")):
    CHARACTERS_DIR = os.path.join(BUNDLE_DIR, "characters")
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")

# ---------------------------------------------------------------------------
# Win32 API: Global Input + Pure-Win32 Raw Input Thread (FPS Game Ready)
# ---------------------------------------------------------------------------
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WM_INPUT = 0x00FF
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
RID_INPUT = 0x10000003
RIM_TYPEMOUSE = 0
RIM_TYPEKEYBOARD = 1
RIDEV_INPUTSINK = 0x00000100
RI_KEY_BREAK = 0x0001
RI_MOUSE_LEFT_BUTTON_DOWN = 0x0001
RI_MOUSE_LEFT_BUTTON_UP = 0x0002
RI_MOUSE_RIGHT_BUTTON_DOWN = 0x0004
RI_MOUSE_RIGHT_BUTTON_UP = 0x0008
MOUSE_MOVE_ABSOLUTE = 0x0001
CURSOR_SHOWING = 0x00000001

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", wintypes.HANDLE),
        ("ptScreenPos", POINT),
    ]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [
        ("usUsagePage", wintypes.USHORT),
        ("usUsage", wintypes.USHORT),
        ("dwFlags", wintypes.DWORD),
        ("hwndTarget", wintypes.HWND),
    ]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD),
        ("dwSize", wintypes.DWORD),
        ("hDevice", wintypes.HANDLE),
        ("wParam", wintypes.WPARAM),
    ]


class _RAWMOUSE_BUTTONS(ctypes.Structure):
    _fields_ = [
        ("usButtonFlags", wintypes.USHORT),
        ("usButtonData", wintypes.USHORT),
    ]


class _RAWMOUSE_UNION(ctypes.Union):
    _fields_ = [
        ("ulButtons", wintypes.ULONG),
        ("buttons", _RAWMOUSE_BUTTONS),
    ]


class RAWMOUSE(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("usFlags", wintypes.USHORT),
        ("u", _RAWMOUSE_UNION),
        ("ulRawButtons", wintypes.ULONG),
        ("lLastX", wintypes.LONG),
        ("lLastY", wintypes.LONG),
        ("ulExtraInformation", wintypes.ULONG),
    ]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [
        ("MakeCode", wintypes.USHORT),
        ("Flags", wintypes.USHORT),
        ("Reserved", wintypes.USHORT),
        ("VKey", wintypes.USHORT),
        ("Message", wintypes.UINT),
        ("ExtraInformation", wintypes.ULONG),
    ]


class _RAWINPUT_DATA(ctypes.Union):
    _fields_ = [
        ("mouse", RAWMOUSE),
        ("keyboard", RAWKEYBOARD),
    ]


class RAWINPUT(ctypes.Structure):
    _fields_ = [
        ("header", RAWINPUTHEADER),
        ("data", _RAWINPUT_DATA),
    ]


kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = wintypes.ATOM
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = ctypes.c_ssize_t
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None
user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT]
user32.RegisterRawInputDevices.restype = wintypes.BOOL
user32.GetRawInputData.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
user32.GetRawInputData.restype = wintypes.UINT
user32.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
user32.GetCursorInfo.restype = wintypes.BOOL


def is_vk_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def is_cursor_visible() -> bool:
    ci = CURSORINFO()
    ci.cbSize = ctypes.sizeof(CURSORINFO)
    if user32.GetCursorInfo(ctypes.byref(ci)):
        return bool(ci.flags & CURSOR_SHOWING)
    return True


def get_cursor_norm():
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    sw = max(1, user32.GetSystemMetrics(0))
    sh = max(1, user32.GetSystemMetrics(1))
    nx = max(-1.0, min(1.0, (pt.x / sw) * 2.0 - 1.0))
    ny = max(-1.0, min(1.0, (pt.y / sh) * 2.0 - 1.0))
    return nx, ny


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def lerp(a, b, t):
    return a + (b - a) * t


def build_default_key_map():
    km = {
        0x57: ("W", (594, 915)),
        0x41: ("A", (646, 882)),
        0x53: ("S", (600, 880)),
        0x44: ("D", (554, 879)),
        0x20: ("Space", (562, 839)),
        0x10: ("Shift", (688, 895)),
        0x11: ("Ctrl", (702, 855)),
        0x12: ("Alt", (622, 845)),
        0x51: ("Q", (638, 918)),
        0x45: ("E", (546, 913)),
        0x52: ("R", (503, 910)),
        0x54: ("T", (458, 908)),
        0x46: ("F", (510, 876)),
        0x47: ("G", (468, 873)),
        0x5A: ("Z", (634, 850)),
        0x58: ("X", (592, 848)),
        0x43: ("C", (548, 846)),
        0x56: ("V", (506, 844)),
        0x42: ("B", (465, 842)),
        0x31: ("1", (616, 946)),
        0x32: ("2", (570, 944)),
        0x33: ("3", (526, 941)),
        0x34: ("4", (482, 938)),
        0x35: ("5", (440, 936)),
        0x09: ("Tab", (676, 922)),
        0x1B: ("Esc", (665, 948)),
        0x0D: ("Enter", (445, 868)),
        0x08: ("Back", (445, 936)),
    }
    for vk in range(0x41, 0x5B):
        if vk not in km:
            km[vk] = (chr(vk), (540 + ((vk * 37) % 120) - 60, 885 + ((vk * 19) % 45) - 20))
    for vk in range(0x30, 0x3A):
        if vk not in km:
            km[vk] = (chr(vk), (520, 940))
    return km


DEFAULT_KEY_MAP = build_default_key_map()


class RawInputListener:
    """
    Dedicated pure-Win32 HWND_MESSAGE thread listening to RIDEV_INPUTSINK Raw Input
    for both Mouse (FPS camera-locked deltas + clicks) and Keyboard (hardware make/break).
    """
    def __init__(self, key_map):
        self._key_map = key_map
        self._lock = threading.Lock()
        self._hwnd = None
        self._wndproc_ref = None
        self._thread = None
        self._raw_buf = ctypes.create_string_buffer(128)
        self._raw_ptr = ctypes.cast(self._raw_buf, ctypes.POINTER(RAWINPUT))
        self._hdr_size = ctypes.sizeof(RAWINPUTHEADER)
        self.ready_event = threading.Event()
        self.ok = False

        self._acc_dx = 0
        self._acc_dy = 0
        self._last_abs_pos = None
        self.rel_x = 0.0
        self.rel_y = 0.0
        self.rel_active_until = 0.0
        self.ml_down = False
        self.mr_down = False
        self.down_vks = {}

    def start(self):
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="PetRawInput", daemon=True)
        self._thread.start()

    def stop(self):
        hwnd = self._hwnd
        if hwnd:
            try:
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass

    def _wndproc(self, hwnd, msg, wParam, lParam):
        if msg == WM_INPUT:
            try:
                size = wintypes.UINT(128)
                got = user32.GetRawInputData(
                    ctypes.c_void_p(lParam), RID_INPUT, self._raw_buf, ctypes.byref(size), self._hdr_size
                )
                if got != 0xFFFFFFFF and got >= self._hdr_size:
                    raw = self._raw_ptr.contents
                    if raw.header.dwType == RIM_TYPEMOUSE:
                        m = raw.data.mouse
                        bf = m.buttons.usButtonFlags
                        dx = m.lLastX if (m.usFlags & MOUSE_MOVE_ABSOLUTE) == 0 else 0
                        dy = m.lLastY if (m.usFlags & MOUSE_MOVE_ABSOLUTE) == 0 else 0
                        if bf or dx or dy:
                            with self._lock:
                                if bf & RI_MOUSE_LEFT_BUTTON_DOWN:
                                    self.ml_down = True
                                elif bf & RI_MOUSE_LEFT_BUTTON_UP:
                                    self.ml_down = False
                                if bf & RI_MOUSE_RIGHT_BUTTON_DOWN:
                                    self.mr_down = True
                                elif bf & RI_MOUSE_RIGHT_BUTTON_UP:
                                    self.mr_down = False
                                self._acc_dx += dx
                                self._acc_dy += dy
                    elif raw.header.dwType == RIM_TYPEKEYBOARD:
                        kb = raw.data.keyboard
                        vk = int(kb.VKey)
                        is_up = bool(kb.Flags & RI_KEY_BREAK)
                        now = time.perf_counter()
                        with self._lock:
                            if is_up:
                                self.down_vks.pop(vk, None)
                            elif vk in self._key_map:
                                self.down_vks[vk] = now
            except Exception:
                pass
            return 0
        elif msg == WM_CLOSE:
            user32.DestroyWindow(hwnd)
            return 0
        elif msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wParam, lParam)

    def _run(self):
        try:
            hinst = kernel32.GetModuleHandleW(None)
            cls_name = f"StrinovaPetRawSink_{os.getpid()}_{id(self)}"
            self._wndproc_ref = WNDPROC(self._wndproc)
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = self._wndproc_ref
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassExW(ctypes.byref(wc))

            hwnd_message = ctypes.c_void_p(-3)
            hwnd = user32.CreateWindowExW(
                0, cls_name, "StrinovaPetRawSink", 0,
                0, 0, 0, 0,
                hwnd_message, None, hinst, None,
            )
            self._hwnd = hwnd
            if hwnd:
                devices = (RAWINPUTDEVICE * 2)(
                    RAWINPUTDEVICE(0x01, 0x02, RIDEV_INPUTSINK, hwnd),
                    RAWINPUTDEVICE(0x01, 0x06, RIDEV_INPUTSINK, hwnd),
                )
                self.ok = bool(user32.RegisterRawInputDevices(devices, 2, ctypes.sizeof(RAWINPUTDEVICE)))
            self.ready_event.set()
            if not hwnd:
                return
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            self.ok = False
            self.ready_event.set()

    def snapshot_and_decay(self, now: float, dt: float):
        with self._lock:
            acc_dx = self._acc_dx
            acc_dy = self._acc_dy
            self._acc_dx = 0
            self._acc_dy = 0
            ml = self.ml_down
            mr = self.mr_down
            stale = [vk for vk, ts in self.down_vks.items() if (now - ts) > 8.0 and not is_vk_down(vk)]
            for vk in stale:
                self.down_vks.pop(vk, None)
            vks = set(self.down_vks.keys())

        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        sw = max(1, user32.GetSystemMetrics(0))
        sh = max(1, user32.GetSystemMetrics(1))
        cur_abs = (pt.x, pt.y)
        cursor_vis = is_cursor_visible()

        moved_abs = (
            self._last_abs_pos is not None
            and (abs(cur_abs[0] - self._last_abs_pos[0]) > 1 or abs(cur_abs[1] - self._last_abs_pos[1]) > 1)
        )
        pinned_center = (
            self._last_abs_pos is not None
            and not moved_abs
            and (16 < cur_abs[0] < sw - 16)
            and (16 < cur_abs[1] < sh - 16)
        )
        self._last_abs_pos = cur_abs

        if acc_dx != 0 or acc_dy != 0:
            if (not cursor_vis) or (pinned_center and (abs(acc_dx) + abs(acc_dy) >= 8)):
                self.rel_x = clamp(self.rel_x + acc_dx * 0.0085, -1.0, 1.0)
                self.rel_y = clamp(self.rel_y + acc_dy * 0.0085, -1.0, 1.0)
                self.rel_active_until = now + 0.45
            elif cursor_vis and moved_abs:
                self.rel_active_until = 0.0

        rel_active = now < self.rel_active_until
        rx, ry = self.rel_x, self.rel_y
        if rel_active:
            decay = math.exp(-4.2 * dt)
            self.rel_x *= decay
            self.rel_y *= decay
        else:
            self.rel_x = lerp(self.rel_x, 0.0, min(1.0, dt * 8.0))
            self.rel_y = lerp(self.rel_y, 0.0, min(1.0, dt * 8.0))

        abs_nx = max(-1.0, min(1.0, (pt.x / sw) * 2.0 - 1.0))
        abs_ny = max(-1.0, min(1.0, (pt.y / sh) * 2.0 - 1.0))
        return rel_active, rx, ry, abs_nx, abs_ny, ml, mr, vks


def crop_alpha_image(img: QImage):
    """Tight-crop a 1024x1024 RGBA image to its non-transparent bounding box (+2px pad) in C++."""
    mask = img.createAlphaMask()
    bbox = QRegion(QBitmap.fromImage(mask)).boundingRect()
    if bbox.isEmpty():
        return img.copy(0, 0, 1, 1), QRectF(0.0, 0.0, 1.0, 1.0)
    x0 = max(0, bbox.left() - 2)
    y0 = max(0, bbox.top() - 2)
    x1 = min(img.width(), bbox.right() + 3)
    y1 = min(img.height(), bbox.bottom() + 3)
    w = max(1, x1 - x0)
    h = max(1, y1 - y0)
    return img.copy(x0, y0, w, h), QRectF(float(x0), float(y0), float(w), float(h))


class Spring1D:
    def __init__(self, stiffness=140.0, damping=11.0):
        self.pos = 0.0
        self.vel = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def step(self, target: float, dt: float) -> float:
        force = (target - self.pos) * self.stiffness
        self.vel += force * dt
        self.vel *= math.exp(-self.damping * dt)
        self.pos += self.vel * dt
        return self.pos


# ---------------------------------------------------------------------------
# Character Pack Discovery & Data-Driven Config Loader
# ---------------------------------------------------------------------------
def discover_characters():
    """Scan characters/*/character.json and return list of (char_id, display_name, folder_path)."""
    found = []
    if not os.path.isdir(CHARACTERS_DIR):
        return found
    for entry in sorted(os.listdir(CHARACTERS_DIR)):
        cdir = os.path.join(CHARACTERS_DIR, entry)
        cfg_path = os.path.join(cdir, "character.json")
        if os.path.isdir(cdir) and os.path.isfile(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                cid = str(data.get("id") or entry)
                name = str(data.get("name") or cid)
                found.append((cid, name, cdir))
            except Exception:
                continue
    return found


class CharacterPack:
    """Data-driven configuration + tight-cropped RGBA sprites loaded from character.json."""
    def __init__(self, folder: str):
        self.folder = folder
        self.config_path = os.path.join(folder, "character.json")
        with open(self.config_path, "r", encoding="utf-8") as f:
            self.cfg = json.load(f)

        self.id = str(self.cfg.get("id") or os.path.basename(folder))
        self.name = str(self.cfg.get("name") or self.id)
        self.game = str(self.cfg.get("game") or "")
        self.canvas_size = float(self.cfg.get("canvas_size", 1024))

        # Icon path
        icon_name = self.cfg.get("icon", "icon.png")
        self.icon_path = os.path.join(folder, icon_name) if icon_name else ""
        if not os.path.isfile(self.icon_path):
            fallback = os.path.join(APP_DIR, "app_icon.ico")
            self.icon_path = fallback if os.path.isfile(fallback) else ""

        # Theme colors (RGB tuples)
        th = self.cfg.get("theme", {})
        self.bubble_outline = QColor(*th.get("bubble_outline", [82, 43, 36]), 255)
        self.bubble_ring = QColor(*th.get("bubble_ring", [255, 212, 71]), 255)
        self.bubble_bg = QColor(*th.get("bubble_bg", [255, 251, 232]), 248)
        self.bubble_text = QColor(*th.get("bubble_text", [242, 134, 48]), 255)
        self.key_glow_outer = th.get("key_glow_outer", [255, 224, 58])
        self.key_glow_inner = th.get("key_glow_inner", [255, 248, 160])

        # Rig anchors (defaults match standard 1024 chibi desk pose template)
        rig = self.cfg.get("rig", {})
        self.head_pivot = tuple(float(v) for v in rig.get("head_pivot", [512.0, 520.0]))
        self.body_pivot = tuple(float(v) for v in rig.get("body_pivot", [520.0, 810.0]))
        self.mouse_pivot = tuple(float(v) for v in rig.get("mouse_pivot", [272.0, 872.0]))
        self.eye_l_pivot = tuple(float(v) for v in rig.get("eye_l_pivot", [406.0, 504.0]))
        self.eye_r_pivot = tuple(float(v) for v in rig.get("eye_r_pivot", [612.0, 498.0]))
        self.brow_l_pivot = tuple(float(v) for v in rig.get("brow_l_pivot", [400.0, 375.0]))
        self.brow_r_pivot = tuple(float(v) for v in rig.get("brow_r_pivot", [610.0, 355.0]))
        self.mouth_pivot = tuple(float(v) for v in rig.get("mouth_pivot", [508.0, 592.0]))
        self.accessory_pivot = tuple(float(v) for v in rig.get("accessory_pivot", [510.0, 215.0]))
        self.ear_l_pivot = tuple(float(v) for v in rig.get("ear_l_pivot", [340.0, 210.0]))
        self.ear_r_pivot = tuple(float(v) for v in rig.get("ear_r_pivot", [685.0, 200.0]))
        self.sleepy_bubble_pivot = tuple(float(v) for v in rig.get("sleepy_bubble_pivot", [480.0, 560.0]))

        lik = rig.get("left_arm_ik", {})
        self.l_shoulder = tuple(float(v) for v in lik.get("shoulder", [400.0, 746.0]))
        self.l_hand = tuple(float(v) for v in lik.get("hand", [272.0, 845.0]))
        self.l_thickness = float(lik.get("thickness_scale", 1.04))
        self.mouse_range = tuple(float(v) for v in lik.get("mouse_range", [22.0, 14.0]))
        self.l_bend_arm = bool(lik.get("bend_arm", False))
        self.l_mesh_arm = bool(lik.get("mesh_arm", False))
        self.l_tri_mesh_arm = bool(lik.get("tri_mesh_arm", False))
        self.l_tri_grid = tuple(max(1, int(v)) for v in lik.get("tri_grid", [6, 2])[:2])
        self.l_cuff_t = float(lik.get("cuff_t", 0.27))
        self.l_wrist_t = float(lik.get("wrist_t", 0.78))

        rik = rig.get("right_arm_ik", {})
        self.r_shoulder = tuple(float(v) for v in rik.get("shoulder", [676.0, 752.0]))
        self.r_hand = tuple(float(v) for v in rik.get("hand", [608.0, 882.0]))
        self.r_paw_rest = tuple(float(v) for v in rik.get("paw_rest", [602.0, 882.0]))
        self.r_bend_arm = bool(rik.get("bend_arm", False))
        self.r_mesh_arm = bool(rik.get("mesh_arm", False))
        self.r_tri_mesh_arm = bool(rik.get("tri_mesh_arm", False))
        self.r_tri_grid = tuple(max(1, int(v)) for v in rik.get("tri_grid", [6, 2])[:2])
        self.r_cuff_t = float(rik.get("cuff_t", 0.27))
        self.r_wrist_t = float(rik.get("wrist_t", 0.78))

        # Behavior parameters
        beh = self.cfg.get("behavior", {})
        self.hood_sway = bool(beh.get("hood_sway", False))
        self.default_weight = float(beh.get("default_weight", 0.50))
        self.default_duration = float(beh.get("default_duration", 8.0))
        self.idle_sleepy_seconds = float(beh.get("idle_sleepy_seconds", 45.0))
        self.heat_expr = str(beh.get("heat_expr", "hongwen"))
        self.heat_latch = bool(beh.get("heat_latch", False))
        self.hongwen_heat_threshold = float(beh.get("heat_threshold", beh.get("hongwen_heat_threshold", 0.72)))
        self.hongwen_max_duration = float(beh.get("heat_max_duration", beh.get("hongwen_max_duration", 20.0)))
        self.hongwen_cooldown = float(beh.get("heat_cooldown", beh.get("hongwen_cooldown", 30.0)))
        self.kb_arm_retract_seconds = float(beh.get("kb_arm_retract_seconds", 10.0))
        self.showcase_interval = float(beh.get("showcase_interval", 5.0))

        # Key map (merge optional per-character key_positions overrides)
        self.key_map = dict(DEFAULT_KEY_MAP)
        custom_keys = self.cfg.get("key_positions", {})
        label_to_vk = {lbl.upper(): vk for vk, (lbl, _) in DEFAULT_KEY_MAP.items()}
        for k_label, xy in custom_keys.items():
            vk = label_to_vk.get(str(k_label).upper())
            if vk is not None and isinstance(xy, (list, tuple)) and len(xy) == 2:
                self.key_map[vk] = (self.key_map[vk][0], (float(xy[0]), float(xy[1])))

        # Load base layers & expression sprites (tight-cropped in RAM!)
        self.raw_layers = {}
        layers_dir = os.path.join(folder, "layers")
        expr_dir = os.path.join(folder, "expressions")
        trim_y = self.cfg.get("arm_kb_trim_y", None)

        for role, filename in self.cfg.get("layers", {}).items():
            if not filename:
                continue
            path = os.path.join(layers_dir, filename)
            if not os.path.isfile(path):
                continue
            img = QImage(path)
            if img.isNull():
                continue
            img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            if role == "arm_kb" and trim_y is not None and int(trim_y) > 0:
                pt = QPainter(img)
                pt.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                pt.fillRect(0, 0, img.width(), int(trim_y), Qt.GlobalColor.transparent)
                pt.end()
            self.raw_layers[role] = crop_alpha_image(img)

        # Expressions list (only activate expressions whose image files actually exist!)
        self.expressions = []
        self.expr_by_id = {}
        self.replace_eye_ids = set()
        for ex in self.cfg.get("expressions", []):
            eid = str(ex.get("id", "")).strip()
            if not eid:
                continue
            loaded_any = False
            file_keys = {}
            for fk in ("face_file", "bubble_file", "parts_file", "fx_file"):
                fn = ex.get(fk)
                if fn:
                    ep = os.path.join(expr_dir, fn)
                    if os.path.isfile(ep):
                        eimg = QImage(ep)
                        if not eimg.isNull():
                            eimg = eimg.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                            sprite_key = f"expr:{eid}:{fk}"
                            self.raw_layers[sprite_key] = crop_alpha_image(eimg)
                            file_keys[fk] = sprite_key
                            loaded_any = True
            if not loaded_any:
                continue
            spec = {
                "id": eid,
                "label": str(ex.get("label") or eid),
                "hotkey_digit": str(ex.get("hotkey_digit") or ""),
                "mode": str(ex.get("mode") or "overlay"),
                "weight": float(ex.get("weight", 0.10)),
                "duration": float(ex.get("duration", 6.0)),
                "files": file_keys,
            }
            self.expressions.append(spec)
            self.expr_by_id[eid] = spec
            if spec["mode"] == "replace_eyes":
                self.replace_eye_ids.add(eid)

        # Snapshot factory default timing so players can customize & reset anytime
        self.factory_timing = self.export_timing()

    def export_timing(self) -> dict:
        return {
            "default_duration": float(self.default_duration),
            "expr_durations": {ex["id"]: float(ex["duration"]) for ex in self.expressions},
            "idle_sleepy_seconds": float(self.idle_sleepy_seconds),
            "heat_max_duration": float(self.hongwen_max_duration),
            "heat_cooldown": float(self.hongwen_cooldown),
            "kb_arm_retract_seconds": float(self.kb_arm_retract_seconds),
            "showcase_interval": float(self.showcase_interval),
        }

    def apply_timing_overrides(self, ov: dict):
        if not isinstance(ov, dict):
            return
        if "default_duration" in ov:
            self.default_duration = float(clamp(float(ov["default_duration"]), 1.0, 300.0))
        ed = ov.get("expr_durations")
        if isinstance(ed, dict):
            for ex in self.expressions:
                if ex["id"] in ed:
                    ex["duration"] = float(clamp(float(ed[ex["id"]]), 1.0, 300.0))
        if "idle_sleepy_seconds" in ov:
            self.idle_sleepy_seconds = float(clamp(float(ov["idle_sleepy_seconds"]), 5.0, 600.0))
        if "heat_max_duration" in ov:
            self.hongwen_max_duration = float(clamp(float(ov["heat_max_duration"]), 1.0, 120.0))
        if "heat_cooldown" in ov:
            self.hongwen_cooldown = float(clamp(float(ov["heat_cooldown"]), 0.0, 300.0))
        if "kb_arm_retract_seconds" in ov:
            self.kb_arm_retract_seconds = float(clamp(float(ov["kb_arm_retract_seconds"]), 0.5, 120.0))
        if "showcase_interval" in ov:
            self.showcase_interval = float(clamp(float(ov["showcase_interval"]), 1.0, 60.0))


class TimingSettingsDialog(QDialog):
    """Per-character expression duration & interaction timing editor."""
    def __init__(self, pet_win):
        super().__init__(None)
        self.pet_win = pet_win
        pk = pet_win.pack
        self.setWindowTitle(f"⏱️ 自定义表情持续时间 · {pk.name}")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumWidth(450)
        if pk.icon_path and os.path.isfile(pk.icon_path):
            self.setWindowIcon(QIcon(pk.icon_path))

        bg_hex = pk.bubble_bg.name()
        ring_hex = pk.bubble_ring.name()
        text_hex = pk.bubble_text.name()
        self.setStyleSheet(f"""
            QDialog {{
                background: #F6FAFF;
                font-family: "Microsoft YaHei UI";
                font-size: 13px;
                color: #1F2D3D;
            }}
            QLabel {{
                color: #1F2D3D;
                background: transparent;
                font-family: "Microsoft YaHei UI";
                font-size: 13px;
            }}
            QGroupBox {{
                background: #FFFFFF;
                border: 2px solid {ring_hex};
                border-radius: 12px;
                margin-top: 14px;
                padding: 16px 14px 12px 14px;
                font-family: "Microsoft YaHei UI";
                font-size: 13px;
                font-weight: bold;
                color: {text_hex};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 14px;
                padding: 0 6px;
                background: #F6FAFF;
                color: {text_hex};
            }}
            QDoubleSpinBox {{
                background: {bg_hex};
                border: 1.5px solid {ring_hex};
                border-radius: 7px;
                padding: 4px 8px;
                min-width: 86px;
                max-width: 98px;
                min-height: 24px;
                font-family: "Segoe UI", "Microsoft YaHei UI";
                font-size: 13px;
                font-weight: bold;
                color: #1A2838;
                selection-background-color: {ring_hex};
                selection-color: #FFFFFF;
            }}
            QPushButton#stepBtn {{
                min-width: 28px;
                max-width: 28px;
                min-height: 28px;
                max-height: 28px;
                padding: 0px;
                border-radius: 7px;
                font-size: 15px;
                font-weight: bold;
                border: 1.5px solid {ring_hex};
                background: #FFFFFF;
                color: {text_hex};
            }}
            QPushButton#stepBtn:hover {{
                background: {bg_hex};
            }}
            QPushButton {{
                border-radius: 8px;
                padding: 7px 14px;
                font-family: "Microsoft YaHei UI";
                font-size: 13px;
                font-weight: bold;
                border: 1.5px solid {ring_hex};
                background: #FFFFFF;
                color: {text_hex};
            }}
            QPushButton:hover {{
                background: {bg_hex};
            }}
            QPushButton#saveBtn {{
                background: {ring_hex};
                color: #FFFFFF;
                border: none;
            }}
            QPushButton#saveBtn:hover {{
                background: {text_hex};
            }}
        """)

        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(16, 14, 16, 14)

        tip = QLabel(f"当前角色：{pk.name}（修改后立即生效，按角色自动保存）")
        tip.setStyleSheet(f"color: {text_hex}; font-weight: bold; padding-bottom: 2px;")
        root.addWidget(tip)

        # Group 1: Expression durations
        g_expr = QGroupBox("🎭 随机轮换 · 各表情持续时间")
        f_expr = QFormLayout(g_expr)
        f_expr.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        f_expr.setHorizontalSpacing(14)
        f_expr.setVerticalSpacing(8)

        def make_spin_row(val: float, lo: float, hi: float, step: float = 1.0):
            sb = QDoubleSpinBox()
            sb.setLocale(QLocale.c())
            sb.setDecimals(1)
            sb.setRange(lo, hi)
            sb.setSingleStep(step)
            sb.setSuffix(" 秒")
            sb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            sb.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
            sb.setValue(val)

            row_w = QWidget()
            row_w.setStyleSheet("background: transparent;")
            hl = QHBoxLayout(row_w)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(6)
            hl.addStretch(1)
            btn_m = QPushButton("−")
            btn_m.setObjectName("stepBtn")
            btn_m.clicked.connect(sb.stepDown)
            btn_p = QPushButton("+")
            btn_p.setObjectName("stepBtn")
            btn_p.clicked.connect(sb.stepUp)
            hl.addWidget(btn_m)
            hl.addWidget(sb)
            hl.addWidget(btn_p)
            return sb, row_w

        self.spin_default, row_def = make_spin_row(pk.default_duration, 1.0, 300.0)
        f_expr.addRow("✨ 默认常规表情", row_def)

        self.expr_spins = {}
        for ex in pk.expressions:
            sb, rw = make_spin_row(ex["duration"], 1.0, 300.0)
            self.expr_spins[ex["id"]] = sb
            f_expr.addRow(ex["label"], rw)
        root.addWidget(g_expr)

        # Group 2: Trigger & interaction durations
        g_beh = QGroupBox("⚡ 特殊触发与交互时间")
        f_beh = QFormLayout(g_beh)
        f_beh.setHorizontalSpacing(14)
        f_beh.setVerticalSpacing(8)

        self.spin_idle, row_idle = make_spin_row(pk.idle_sleepy_seconds, 5.0, 600.0, 5.0)
        f_beh.addRow("😴 挂机多久自动打瞌睡", row_idle)

        self.spin_heat_dur = None
        self.spin_heat_cd = None
        if pk.heat_expr in pk.expr_by_id:
            hlbl = pk.expr_by_id[pk.heat_expr]["label"]
            self.spin_heat_dur, row_hd = make_spin_row(pk.hongwen_max_duration, 1.0, 120.0)
            self.spin_heat_cd, row_hc = make_spin_row(pk.hongwen_cooldown, 0.0, 300.0, 5.0)
            f_beh.addRow(f"⚡ 狂敲触发持续 ({hlbl})", row_hd)
            f_beh.addRow("❄️ 狂敲触发冷却期", row_hc)

        self.spin_retract = None
        if "arm_kb_down" in pet_win.layers:
            self.spin_retract, row_ret = make_spin_row(pk.kb_arm_retract_seconds, 0.5, 120.0)
            f_beh.addRow("🖐️ 松键后右手收回桌沿", row_ret)

        self.spin_showcase, row_show = make_spin_row(pk.showcase_interval, 1.0, 60.0)
        f_beh.addRow("🔁 预览模式轮播间隔", row_show)
        root.addWidget(g_beh)

        # Buttons
        btn_row = QHBoxLayout()
        btn_reset = QPushButton("↩️ 恢复角色默认")
        btn_reset.clicked.connect(self._reset_defaults)
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("✅ 保存并生效")
        btn_save.setObjectName("saveBtn")
        btn_save.clicked.connect(self._apply_and_accept)
        btn_row.addWidget(btn_reset)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        root.addLayout(btn_row)

    def _reset_defaults(self):
        ft = self.pet_win.pack.factory_timing
        self.spin_default.setValue(ft["default_duration"])
        for eid, sb in self.expr_spins.items():
            if eid in ft["expr_durations"]:
                sb.setValue(ft["expr_durations"][eid])
        self.spin_idle.setValue(ft["idle_sleepy_seconds"])
        if self.spin_heat_dur is not None:
            self.spin_heat_dur.setValue(ft["heat_max_duration"])
        if self.spin_heat_cd is not None:
            self.spin_heat_cd.setValue(ft["heat_cooldown"])
        if self.spin_retract is not None:
            self.spin_retract.setValue(ft["kb_arm_retract_seconds"])
        self.spin_showcase.setValue(ft["showcase_interval"])

    def _apply_and_accept(self):
        ov = {
            "default_duration": self.spin_default.value(),
            "expr_durations": {eid: sb.value() for eid, sb in self.expr_spins.items()},
            "idle_sleepy_seconds": self.spin_idle.value(),
            "showcase_interval": self.spin_showcase.value(),
        }
        if self.spin_heat_dur is not None:
            ov["heat_max_duration"] = self.spin_heat_dur.value()
        if self.spin_heat_cd is not None:
            ov["heat_cooldown"] = self.spin_heat_cd.value()
        if self.spin_retract is not None:
            ov["kb_arm_retract_seconds"] = self.spin_retract.value()
        self.pet_win.apply_and_save_timing(ov)
        self.accept()


def load_settings():
    if os.path.isfile(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_settings(data: dict):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Generic Multi-Character 60FPS Desktop Pet Window
# ---------------------------------------------------------------------------
class GenericPetWindow(QWidget):
    def __init__(self, initial_char_id=None, headless=False):
        super().__init__()
        self.headless = headless
        self.settings = load_settings()

        self.always_on_top = bool(self.settings.get("always_on_top", True))
        self.click_through = False
        self.lock_position = bool(self.settings.get("lock_position", False))
        self.show_key_bubble = bool(self.settings.get("show_key_bubble", True))
        self.hood_sway_enabled = False
        self.auto_idle_sleepy = bool(self.settings.get("auto_idle_sleepy", True))
        self.auto_random_expr = bool(self.settings.get("auto_random_expr", True))
        self.auto_hongwen_enabled = bool(self.settings.get("auto_hongwen_enabled", True))
        self.showcase_5s_cycle = False
        self.manual_expr = None

        self.pet_size = int(clamp(self.settings.get("pet_size", 340), 180, 680))
        self.dragging = False
        self.drag_offset = QPoint()

        # Discover & load character pack
        self.available_chars = discover_characters()
        if not self.available_chars:
            raise FileNotFoundError(f"未在 {CHARACTERS_DIR} 找到任何有效的 character.json 角色包！")

        target_id = initial_char_id or self.settings.get("character_id")
        chosen_folder = self.available_chars[0][2]
        for cid, _name, cdir in self.available_chars:
            if cid == target_id:
                chosen_folder = cdir
                break

        self.pack = None
        self.layers = {}
        self.bend_arm_l = None
        self.bend_arm_r = None
        self._cached_render_res = 0
        self.eye_l_buf = None
        self.eye_r_buf = None
        self.eye_l_rect = QRectF()
        self.eye_r_rect = QRectF()
        self.ss_buf = None

        # Input listener
        self.cur_x, self.cur_y = get_cursor_norm()
        self.mouse_l_val = 0.0
        self.mouse_r_val = 0.0
        self.raw_listener = RawInputListener(DEFAULT_KEY_MAP)
        if not self.headless:
            self.raw_listener.start()

        self._apply_window_flags(show_now=False)

        # Animation state
        self.start_time = time.perf_counter()
        self.last_time = self.start_time
        self.head_x_spring = Spring1D(stiffness=95.0, damping=12.0)
        self.head_y_spring = Spring1D(stiffness=95.0, damping=12.0)
        self.head_x_spring.pos = self.cur_x
        self.head_y_spring.pos = self.cur_y
        self.head_bob_spring = Spring1D(stiffness=210.0, damping=13.0)
        self.glasses_spring = Spring1D(stiffness=150.0, damping=10.5)
        self.ear_l_spring = Spring1D(stiffness=112.0, damping=6.8)
        self.ear_r_spring = Spring1D(stiffness=105.0, damping=6.4)
        self.hood_spring = Spring1D(stiffness=78.0, damping=7.5)

        self.prev_down_vks = set()
        self.key_press_order = {}
        self.active_key_label = ""
        self.active_key_pos = (594.0, 915.0)
        self.kb_press_val = 0.0
        self.kb_target_dx = 0.0
        self.kb_target_dy = 0.0
        self.kb_cur_dx = 0.0
        self.kb_cur_dy = 0.0
        self.bubble_alpha = 0.0
        self.bubble_scale = 0.7
        self.last_key_time = -1000.0
        self.kb_arm_extended = False

        self.blink_open = 1.0
        self.next_blink_time = self.start_time + random.uniform(2.0, 4.5)
        self.blink_phase = 0.0

        self.active_expr = None
        self.pending_expr = None
        self.in_blink_swap = False
        self.expr_alpha = 0.0
        self.last_activity_time = self.start_time
        self.heat = 0.0
        self.hongwen_duration = 0.0
        self.hongwen_cooldown_until = 0.0
        self.heat_active_until = 0.0
        self.random_expr_name = None
        self.random_expr_until = self.start_time + 8.0
        self._prev_hotkeys = {}

        # Load character pack assets
        self.tray = None
        self._timing_dialog = None
        self._load_character_folder(chosen_folder, rebuild_tray=False)

        # Restore saved geometry or default bottom-right
        self._restore_or_reset_geometry()

        if not self.headless:
            self._setup_tray()
            self.last_time = time.perf_counter()
            self.timer = QTimer(self)
            self.timer.setTimerType(Qt.TimerType.PreciseTimer)
            self.timer.timeout.connect(self._tick)
            self.timer.start(16)

    def _load_character_folder(self, folder: str, rebuild_tray: bool = True):
        if self._timing_dialog is not None:
            self._timing_dialog.close()
            self._timing_dialog = None
        self.pack = CharacterPack(folder)
        saved_ov = self.settings.get("timing_overrides", {}).get(self.pack.id)
        if isinstance(saved_ov, dict):
            self.pack.apply_timing_overrides(saved_ov)
        self.raw_listener._key_map = self.pack.key_map
        self.setWindowTitle(f"{self.pack.game} · {self.pack.name} 键盘桌宠" if self.pack.game else f"{self.pack.name} 键盘桌宠")

        # Reset expression state safely for new character
        self.manual_expr = None
        self.active_expr = None
        self.pending_expr = None
        self.in_blink_swap = False
        self.expr_alpha = 0.0
        self.random_expr_name = None
        self.random_expr_until = time.perf_counter() + self.pack.default_duration
        self.heat = 0.0
        self.hongwen_duration = 0.0
        self.hongwen_cooldown_until = 0.0
        self.heat_active_until = 0.0
        hood_ov = self.settings.get("hood_sway_overrides", {})
        if isinstance(hood_ov, dict) and self.pack.id in hood_ov:
            self.hood_sway_enabled = bool(hood_ov[self.pack.id])
        else:
            self.hood_sway_enabled = self.pack.hood_sway

        self._cached_render_res = 0
        self.layers = {}
        self._rebuild_mipmaps(510)

        if self.pack.icon_path and os.path.isfile(self.pack.icon_path):
            icon = QIcon(self.pack.icon_path)
            self.setWindowIcon(icon)
            if self.tray is not None:
                self.tray.setIcon(icon)
                self.tray.setToolTip(f"{self.pack.name} 键盘桌宠 (右键菜单 / Ctrl+Alt+P 穿透)")

        self.settings["character_id"] = self.pack.id
        if not self.headless:
            save_settings(self.settings)
        if rebuild_tray and self.tray is not None:
            self.tray.setContextMenu(self._build_menu())
        self.update()

    def switch_character(self, char_id: str):
        self.available_chars = discover_characters()
        for cid, _name, cdir in self.available_chars:
            if cid == char_id:
                self._load_character_folder(cdir, rebuild_tray=True)
                return

    def reload_current_character(self):
        self.available_chars = discover_characters()
        if self.pack and os.path.isdir(self.pack.folder):
            self._load_character_folder(self.pack.folder, rebuild_tray=True)

    def open_characters_folder(self):
        try:
            os.startfile(CHARACTERS_DIR)
        except Exception:
            pass

    def import_character_pack_dialog(self):
        """Import a lightweight character expansion pack (.zip) safely and hot-switch to it."""
        zip_path, _ = QFileDialog.getOpenFileName(
            None, "选择轻量角色扩展包 (.zip)", APP_DIR, "角色扩展包 (*.zip)"
        )
        if not zip_path:
            return
        try:
            cid, cname = self.import_character_zip(zip_path)
            self.switch_character(cid)
            QMessageBox.information(
                None, "角色导入成功",
                f"已成功导入并切换到新角色：\n{cname} ({cid})\n\n以后可在右键「👗 切换角色」菜单随时切换！"
            )
        except Exception as e:
            QMessageBox.warning(None, "导入失败", f"无法导入该角色扩展包：\n{e}")

    def import_character_zip(self, zip_path: str):
        """Extract a character .zip safely (Zip-Slip protected) into characters/<id>/."""
        with tempfile.TemporaryDirectory(prefix="strinova_imp_") as tmp:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for info in zf.infolist():
                    norm = os.path.normpath(info.filename).replace("\\", "/")
                    if norm.startswith("..") or norm.startswith("/") or ":" in norm:
                        raise ValueError(f"压缩包包含非法路径：{info.filename}")
                zf.extractall(tmp)

            # Locate character.json either at root or one folder deep
            found_dir = None
            if os.path.isfile(os.path.join(tmp, "character.json")):
                found_dir = tmp
            else:
                for entry in os.listdir(tmp):
                    cand = os.path.join(tmp, entry)
                    if os.path.isdir(cand) and os.path.isfile(os.path.join(cand, "character.json")):
                        found_dir = cand
                        break
            if not found_dir:
                raise ValueError("压缩包内未找到 character.json，请确认是否为有效的角色扩展包。")

            with open(os.path.join(found_dir, "character.json"), "r", encoding="utf-8") as f:
                cfg = json.load(f)
            cid = str(cfg.get("id") or os.path.basename(found_dir)).strip()
            if not cid or any(c in cid for c in r'\/:*?"<>|'):
                raise ValueError(f"角色 ID 不合法：{cid}")
            cname = str(cfg.get("name") or cid)

            os.makedirs(CHARACTERS_DIR, exist_ok=True)
            dst_dir = os.path.join(CHARACTERS_DIR, cid)
            if os.path.isdir(dst_dir):
                shutil.rmtree(dst_dir)
            shutil.copytree(found_dir, dst_dir)
            return cid, cname

    def _rebuild_mipmaps(self, render_res: int):
        canvas_sz = self.pack.canvas_size
        render_res = int(clamp(render_res, 240, 1024))
        if abs(render_res - self._cached_render_res) < 24 and self.layers and self.ss_buf is not None:
            return
        self._cached_render_res = render_res
        scale = render_res / canvas_sz
        for key, (img, rect) in self.pack.raw_layers.items():
            if render_res < int(canvas_sz):
                tw = max(1, int(round(rect.width() * scale)))
                th = max(1, int(round(rect.height() * scale)))
                scaled = img.scaled(
                    tw, th,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self.layers[key] = (QPixmap.fromImage(scaled), rect)
            else:
                self.layers[key] = (QPixmap.fromImage(img), rect)

        # Pre-align continuous Live2D-style bend/mesh/trimesh arms if enabled in character.json
        self.bend_arm_l = None
        self.bend_arm_r = None
        if (self.pack.l_bend_arm or self.pack.l_mesh_arm or self.pack.l_tri_mesh_arm) and "arm_mouse" in self.pack.raw_layers:
            img_l, rect_l = self.pack.raw_layers["arm_mouse"]
            self.bend_arm_l = self._prepare_bend_arm(img_l, rect_l, self.pack.l_shoulder, self.pack.l_hand, scale)
        r_key = "arm_kb_down" if "arm_kb_down" in self.pack.raw_layers else ("arm_kb" if "arm_kb" in self.pack.raw_layers else None)
        if (self.pack.r_bend_arm or self.pack.r_mesh_arm or self.pack.r_tri_mesh_arm) and r_key is not None:
            img_r, rect_r = self.pack.raw_layers[r_key]
            self.bend_arm_r = self._prepare_bend_arm(img_r, rect_r, self.pack.r_shoulder, self.pack.r_hand, scale)

        if "eye_l_white" in self.layers:
            self.eye_l_rect = self.layers["eye_l_white"][1]
            self.eye_l_buf = QImage(
                max(4, int(math.ceil(self.eye_l_rect.width() * scale))),
                max(4, int(math.ceil(self.eye_l_rect.height() * scale))),
                QImage.Format.Format_ARGB32_Premultiplied,
            )
        else:
            self.eye_l_buf = None

        if "eye_r_white" in self.layers:
            self.eye_r_rect = self.layers["eye_r_white"][1]
            self.eye_r_buf = QImage(
                max(4, int(math.ceil(self.eye_r_rect.width() * scale))),
                max(4, int(math.ceil(self.eye_r_rect.height() * scale))),
                QImage.Format.Format_ARGB32_Premultiplied,
            )
        else:
            self.eye_r_buf = None

        self.ss_buf = QImage(render_res, render_res, QImage.Format.Format_ARGB32_Premultiplied)

    def _apply_window_flags(self, show_now=True):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if self.click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        if show_now:
            self.show()

    def _restore_or_reset_geometry(self):
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            px = self.settings.get("pos_x")
            py = self.settings.get("pos_y")
            if isinstance(px, int) and isinstance(py, int):
                x = int(clamp(px, geo.left() - self.pet_size // 2, geo.right() - self.pet_size // 2))
                y = int(clamp(py, geo.top() - self.pet_size // 2, geo.bottom() - self.pet_size // 2))
                self.setGeometry(x, y, self.pet_size, self.pet_size)
                return
        self.reset_geometry()

    def reset_geometry(self):
        self.pet_size = 340
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = geo.right() - self.pet_size - 24
            y = geo.bottom() - self.pet_size - 16
            self.setGeometry(x, y, self.pet_size, self.pet_size)
            self._save_geometry()
        else:
            self.resize(self.pet_size, self.pet_size)

    def _save_geometry(self):
        if self.headless:
            return
        g = self.geometry()
        self.settings["pet_size"] = self.pet_size
        self.settings["pos_x"] = g.x()
        self.settings["pos_y"] = g.y()
        save_settings(self.settings)

    def _setup_tray(self):
        icon = QIcon(self.pack.icon_path) if (self.pack.icon_path and os.path.isfile(self.pack.icon_path)) else QIcon()
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(f"{self.pack.name} 键盘桌宠 (右键菜单 / Ctrl+Alt+P 穿透)")
        self.tray.setContextMenu(self._build_menu())
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.toggle_click_through(False)
            self.raise_()

    def _build_menu(self) -> QMenu:
        menu = QMenu(self)

        # Runtime & Version badge (distinguishes source debug vs packaged EXE at a glance!)
        act_ver = QAction(f"{'🏷️' if IS_FROZEN else '🛠️'} {RUNTIME_TAG}", self)
        act_ver.setEnabled(False)
        menu.addAction(act_ver)
        menu.addSeparator()

        # Dynamic Character Switcher submenu!
        self.available_chars = discover_characters()
        char_menu = menu.addMenu(f"👗 切换角色 ({self.pack.name})")
        for cid, cname, _cdir in self.available_chars:
            act_c = QAction(cname, self, checkable=True)
            act_c.setChecked(cid == self.pack.id)
            act_c.triggered.connect(lambda _ch, target=cid: self.switch_character(target))
            char_menu.addAction(act_c)
        char_menu.addSeparator()
        act_import = QAction("📦 导入角色扩展包 (.zip)...", self)
        act_import.triggered.connect(self.import_character_pack_dialog)
        char_menu.addAction(act_import)
        act_reload = QAction("🔄 热重载当前角色（调试改图必用）", self)
        act_reload.triggered.connect(self.reload_current_character)
        char_menu.addAction(act_reload)
        act_open_dir = QAction("📂 打开角色包目录 (characters/)", self)
        act_open_dir.triggered.connect(self.open_characters_folder)
        char_menu.addAction(act_open_dir)

        menu.addSeparator()

        act_ct = QAction("🖱️ 鼠标穿透 (Ctrl+Alt+P)", self, checkable=True)
        act_ct.setChecked(self.click_through)
        act_ct.triggered.connect(lambda checked: self.toggle_click_through(checked))
        menu.addAction(act_ct)

        act_lock = QAction("🔒 锁定位置（防误拖）", self, checkable=True)
        act_lock.setChecked(self.lock_position)
        act_lock.triggered.connect(self.toggle_lock_position)
        menu.addAction(act_lock)

        act_top = QAction("📌 始终置顶", self, checkable=True)
        act_top.setChecked(self.always_on_top)
        act_top.triggered.connect(self.toggle_always_on_top)
        menu.addAction(act_top)

        act_bub = QAction("💬 显示按键气泡", self, checkable=True)
        act_bub.setChecked(self.show_key_bubble)
        act_bub.triggered.connect(self.toggle_key_bubble)
        menu.addAction(act_bub)

        if "ear_l" in self.layers or "ear_r" in self.layers:
            act_hsway = QAction("🐻 帽子独立微摆（关闭则只晃耳朵）", self, checkable=True)
            act_hsway.setChecked(self.hood_sway_enabled)
            act_hsway.triggered.connect(self.toggle_hood_sway)
            menu.addAction(act_hsway)

        act_timing = QAction("⏱️ 自定义表情持续时间...", self)
        act_timing.triggered.connect(self.open_timing_settings)
        menu.addAction(act_timing)

        act_show = QAction(f"🔁 每 {self.pack.showcase_interval:g} 秒轮流切换所有表情（预览模式）", self, checkable=True)
        act_show.setChecked(self.showcase_5s_cycle)
        act_show.triggered.connect(lambda c: setattr(self, "showcase_5s_cycle", c))
        menu.addAction(act_show)

        if "sleepy" in self.pack.expr_by_id:
            act_idle = QAction(f"😴 挂机 {int(self.pack.idle_sleepy_seconds)} 秒自动打瞌睡", self, checkable=True)
            act_idle.setChecked(self.auto_idle_sleepy)
            act_idle.triggered.connect(self.toggle_auto_idle_sleepy)
            menu.addAction(act_idle)

        if self.pack.expressions:
            act_rand = QAction("🎲 自动随机表情轮换", self, checkable=True)
            act_rand.setChecked(self.auto_random_expr)
            act_rand.triggered.connect(self.toggle_auto_random_expr)
            menu.addAction(act_rand)

        if self.pack.heat_expr in self.pack.expr_by_id:
            h_lbl = self.pack.expr_by_id[self.pack.heat_expr]["label"]
            act_hw = QAction(
                f"⚡ 狂敲键盘触发 {h_lbl} ({int(self.pack.hongwen_max_duration)}s/冷却{int(self.pack.hongwen_cooldown)}s)",
                self, checkable=True,
            )
            act_hw.setChecked(self.auto_hongwen_enabled)
            act_hw.triggered.connect(self.toggle_auto_hongwen)
            menu.addAction(act_hw)

        if self.pack.expressions:
            menu.addSeparator()
            act_def = QAction("✨ 自动默认星星眼 (Ctrl+Alt+0)", self, checkable=True)
            act_def.setChecked(self.manual_expr is None)
            act_def.triggered.connect(lambda _c: self.set_manual_expr(None))
            menu.addAction(act_def)
            for ex in self.pack.expressions:
                hk = f" (Ctrl+Alt+{ex['hotkey_digit']})" if ex["hotkey_digit"] else ""
                act = QAction(f"{ex['label']}{hk}", self, checkable=True)
                act.setChecked(self.manual_expr == ex["id"])
                act.triggered.connect(lambda _c, k=ex["id"]: self.set_manual_expr(k))
                menu.addAction(act)

        menu.addSeparator()

        act_reset = QAction("📐 重置位置与大小", self)
        act_reset.triggered.connect(self.reset_geometry)
        menu.addAction(act_reset)

        act_quit = QAction("❌ 退出桌宠", self)
        act_quit.triggered.connect(QApplication.instance().quit)
        menu.addAction(act_quit)

        return menu

    def toggle_click_through(self, enabled: bool):
        self.click_through = enabled
        self._apply_window_flags()
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_always_on_top(self, enabled: bool):
        self.always_on_top = enabled
        self.settings["always_on_top"] = enabled
        if not self.headless:
            save_settings(self.settings)
        self._apply_window_flags()
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_lock_position(self, enabled: bool):
        self.lock_position = enabled
        self.settings["lock_position"] = enabled
        if not self.headless:
            save_settings(self.settings)
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_key_bubble(self, enabled: bool):
        self.show_key_bubble = enabled
        self.settings["show_key_bubble"] = enabled
        if not self.headless:
            save_settings(self.settings)
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_hood_sway(self, enabled: bool):
        self.hood_sway_enabled = enabled
        hood_ov = self.settings.get("hood_sway_overrides")
        if not isinstance(hood_ov, dict):
            hood_ov = {}
        hood_ov[self.pack.id] = enabled
        self.settings["hood_sway_overrides"] = hood_ov
        if not self.headless:
            save_settings(self.settings)
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_auto_idle_sleepy(self, enabled: bool):
        self.auto_idle_sleepy = enabled
        self.settings["auto_idle_sleepy"] = enabled
        if not self.headless:
            save_settings(self.settings)
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_auto_random_expr(self, enabled: bool):
        self.auto_random_expr = enabled
        self.settings["auto_random_expr"] = enabled
        if not self.headless:
            save_settings(self.settings)
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def toggle_auto_hongwen(self, enabled: bool):
        self.auto_hongwen_enabled = enabled
        self.settings["auto_hongwen_enabled"] = enabled
        if not self.headless:
            save_settings(self.settings)
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    def open_timing_settings(self):
        if self._timing_dialog is not None and self._timing_dialog.isVisible():
            self._timing_dialog.raise_()
            self._timing_dialog.activateWindow()
            return
        self._timing_dialog = TimingSettingsDialog(self)
        self._timing_dialog.show()
        self._timing_dialog.raise_()
        self._timing_dialog.activateWindow()

    def apply_and_save_timing(self, overrides: dict):
        self.pack.apply_timing_overrides(overrides)
        all_ov = self.settings.get("timing_overrides")
        if not isinstance(all_ov, dict):
            all_ov = {}
        all_ov[self.pack.id] = self.pack.export_timing()
        self.settings["timing_overrides"] = all_ov
        if not self.headless:
            save_settings(self.settings)
        now = time.perf_counter()
        if self.random_expr_name is None:
            self.random_expr_until = min(self.random_expr_until, now + self.pack.default_duration)
        elif self.random_expr_name in self.pack.expr_by_id:
            self.random_expr_until = min(
                self.random_expr_until,
                now + self.pack.expr_by_id[self.random_expr_name]["duration"],
            )
        if self.tray is not None:
            self.tray.setContextMenu(self._build_menu())

    def set_manual_expr(self, expr):
        self.manual_expr = expr
        if self.tray:
            self.tray.setContextMenu(self._build_menu())

    # -----------------------------------------------------------------------
    # Drag / Ctrl+Wheel Resize / Context Menu
    # -----------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if not self.lock_position:
                self.dragging = True
                self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._build_menu().exec(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging and not self.lock_position and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self.drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.dragging:
                self.dragging = False
                self._save_geometry()
            event.accept()

    def wheelEvent(self, event):
        if not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            event.ignore()
            return
        delta = event.angleDelta().y()
        step = 24 if delta > 0 else -24
        new_size = int(clamp(self.pet_size + step, 180, 680))
        if new_size != self.pet_size:
            old_geo = self.geometry()
            new_x = old_geo.right() - new_size + 1
            new_y = old_geo.bottom() - new_size + 1
            self.pet_size = new_size
            self.setGeometry(new_x, new_y, self.pet_size, self.pet_size)
            self._save_geometry()
        event.accept()

    # -----------------------------------------------------------------------
    # Global Hotkey Polling (Ctrl+Alt+P / 0..9)
    # -----------------------------------------------------------------------
    def _poll_hotkeys(self):
        ctrl = is_vk_down(0x11)
        alt = is_vk_down(0x12)
        if not (ctrl and alt):
            self._prev_hotkeys.clear()
            return
        combos = {
            0x50: lambda: self.toggle_click_through(not self.click_through),
            0x30: lambda: self.set_manual_expr(None),
        }
        for ex in self.pack.expressions:
            d = ex["hotkey_digit"]
            if len(d) == 1 and "1" <= d <= "9":
                vk = ord(d)
                combos[vk] = (lambda k=ex["id"]: self.set_manual_expr(k))
        for vk, cb in combos.items():
            down = is_vk_down(vk)
            if down and not self._prev_hotkeys.get(vk, False):
                cb()
            self._prev_hotkeys[vk] = down

    # -----------------------------------------------------------------------
    # Weighted Expression Roll (100% driven by character.json!)
    # -----------------------------------------------------------------------
    def _roll_next_random_expr(self, now: float, heat_on_cooldown: bool):
        heat_eid = self.pack.heat_expr
        choices = [(None, self.pack.default_weight, self.pack.default_duration)]
        for ex in self.pack.expressions:
            w = ex["weight"]
            if w <= 0.0:
                continue
            if heat_on_cooldown and ex["id"] == heat_eid:
                choices[0] = (None, choices[0][1] + w, choices[0][2])
            else:
                choices.append((ex["id"], w, ex["duration"]))
        total_w = sum(c[1] for c in choices)
        if total_w <= 0.0:
            self.random_expr_name = None
            self.random_expr_until = now + self.pack.default_duration
            return
        r = random.random() * total_w
        acc = 0.0
        for eid, w, dur in choices:
            acc += w
            if r <= acc:
                self.random_expr_name = eid
                self.random_expr_until = now + dur
                return
        self.random_expr_name = None
        self.random_expr_until = now + self.pack.default_duration

    # -----------------------------------------------------------------------
    # 60 FPS Tick
    # -----------------------------------------------------------------------
    def _tick(self):
        now = time.perf_counter()
        dt = clamp(now - self.last_time, 0.001, 0.05)
        self.last_time = now

        self._poll_hotkeys()

        # 1. Mouse tracking (Hybrid Desktop Absolute + FPS Raw Input Relative)
        rel_active, rel_x, rel_y, abs_nx, abs_ny, raw_ml, raw_mr, raw_vks = self.raw_listener.snapshot_and_decay(now, dt)
        nx, ny = (rel_x, rel_y) if rel_active else (abs_nx, abs_ny)

        prev_cx, prev_cy = self.cur_x, self.cur_y
        self.cur_x = lerp(self.cur_x, nx, min(1.0, dt * 18.0))
        self.cur_y = lerp(self.cur_y, ny, min(1.0, dt * 18.0))
        if abs(nx - prev_cx) > 0.015 or abs(ny - prev_cy) > 0.015:
            self.last_activity_time = now

        ml = 1.0 if (is_vk_down(0x01) or raw_ml) else 0.0
        mr = 1.0 if (is_vk_down(0x02) or raw_mr) else 0.0
        if ml > 0.5 or mr > 0.5:
            self.last_activity_time = now
        if ml > 0.5 and self.mouse_l_val < 0.5:
            self.heat = min(1.4, self.heat + 0.06)
        self.mouse_l_val = lerp(self.mouse_l_val, ml, min(1.0, dt * 28.0))
        self.mouse_r_val = lerp(self.mouse_r_val, mr, min(1.0, dt * 28.0))

        # 2. Keyboard tracking + multi-key combo labels
        key_map = self.pack.key_map
        down_vks = set(raw_vks)
        newest_vk = None
        for vk in key_map:
            if is_vk_down(vk):
                down_vks.add(vk)
        for vk in list(self.key_press_order.keys()):
            if vk not in down_vks:
                self.key_press_order.pop(vk, None)
        for vk in down_vks:
            if vk not in self.prev_down_vks:
                newest_vk = vk
                self.key_press_order[vk] = now
            elif vk not in self.key_press_order:
                self.key_press_order[vk] = now

        if newest_vk is not None and newest_vk in key_map:
            _lbl, (kx, ky) = key_map[newest_vk]
            self.active_key_pos = (float(kx), float(ky))
            self.last_key_time = now
            self.bubble_scale = 0.72
            self.last_activity_time = now
            self.heat = min(1.5, self.heat + 0.12)
            self.head_bob_spring.vel += random.choice([-1.0, 1.0]) * 18.0
            self.ear_l_spring.vel += random.uniform(-16.0, 16.0)
            self.ear_r_spring.vel += random.uniform(-16.0, 16.0)

        any_key_down = len(down_vks) > 0
        if any_key_down:
            self.last_key_time = now
            mod_rank = {0x11: 0, 0x12: 1, 0x10: 2}
            ordered_vks = sorted(
                (v for v in down_vks if v in key_map),
                key=lambda v: (0 if v in mod_rank else 1, mod_rank.get(v, 99), self.key_press_order.get(v, 0.0), key_map[v][0]),
            )
            if ordered_vks:
                self.active_key_label = "+".join(key_map[v][0] for v in ordered_vks[:4])
                if newest_vk is None and down_vks != self.prev_down_vks:
                    last_vk = ordered_vks[-1]
                    self.active_key_pos = (float(key_map[last_vk][1][0]), float(key_map[last_vk][1][1]))
            kx, ky = self.active_key_pos
            prx, pry = self.pack.r_paw_rest
            self.kb_target_dx = clamp((kx - prx) * 0.34, -30.0, 30.0)
            self.kb_target_dy = clamp((ky - pry) * 0.30 + 6.0, -16.0, 22.0)
            self.kb_press_val = lerp(self.kb_press_val, 1.0, min(1.0, dt * 36.0))
        else:
            self.kb_target_dx = 0.0
            self.kb_target_dy = -5.0 if (now - self.last_key_time) < self.pack.kb_arm_retract_seconds else 0.0
            self.kb_press_val = lerp(self.kb_press_val, 0.0, min(1.0, dt * 18.0))

        self.kb_arm_extended = any_key_down or ((now - self.last_key_time) < self.pack.kb_arm_retract_seconds)

        self.prev_down_vks = down_vks
        self.kb_cur_dx = lerp(self.kb_cur_dx, self.kb_target_dx, min(1.0, dt * 30.0))
        self.kb_cur_dy = lerp(self.kb_cur_dy, self.kb_target_dy, min(1.0, dt * 30.0))

        if any_key_down or (now - self.last_key_time) < 0.42:
            self.bubble_alpha = lerp(self.bubble_alpha, 1.0, min(1.0, dt * 24.0))
            self.bubble_scale = lerp(self.bubble_scale, 1.0, min(1.0, dt * 22.0))
        else:
            self.bubble_alpha = lerp(self.bubble_alpha, 0.0, min(1.0, dt * 10.0))

        # 3. Springs (head, accessories, bouncy ears!)
        self.head_x_spring.step(self.cur_x, dt)
        self.head_y_spring.step(self.cur_y, dt)
        self.head_bob_spring.step(0.0, dt)
        self.glasses_spring.step(self.head_x_spring.pos * 2.5 + self.head_bob_spring.pos * 0.3, dt)
        t_now = now - self.start_time
        ear_base = -self.head_x_spring.pos * 5.2 - clamp((self.cur_x - prev_cx) / dt * 1.4, -10.0, 10.0)
        self.ear_l_spring.step(ear_base + math.sin(t_now * 2.1) * 1.4, dt)
        self.ear_r_spring.step(ear_base * 0.92 + math.cos(t_now * 1.9) * 1.4, dt)
        hood_target = -self.head_x_spring.pos * 1.8 - clamp((self.cur_x - prev_cx) / dt * 0.65, -4.0, 4.0) + math.sin(t_now * 1.5) * 0.7
        self.hood_spring.step(hood_target, dt)

        # 4. Natural blinking + Blink-Masked Expression Swap
        if self.blink_phase <= 0.0 and now >= self.next_blink_time:
            self.blink_phase = 0.001
        if self.blink_phase > 0.0:
            prev_phase = self.blink_phase
            blink_dur = 0.14 if self.in_blink_swap else 0.16
            self.blink_phase += dt / blink_dur
            if self.in_blink_swap and prev_phase < 0.5 <= self.blink_phase:
                self.active_expr = self.pending_expr
                self.in_blink_swap = False
                self.expr_alpha = 1.0 if self.active_expr is not None else 0.0
                self.head_bob_spring.vel += 10.0
            if self.blink_phase >= 1.0:
                self.blink_phase = 0.0
                self.blink_open = 1.0
                self.next_blink_time = now + random.uniform(2.6, 5.4)
            else:
                self.blink_open = max(0.04, abs(math.cos(self.blink_phase * math.pi)))

        # 5. Expression State Machine
        heat_eid = self.pack.heat_expr
        heat_on_cooldown = now < self.hongwen_cooldown_until
        if heat_on_cooldown:
            self.heat = 0.0
            self.heat_active_until = 0.0
        else:
            self.heat = max(0.0, self.heat - dt * 0.22)

        if self.pack.heat_latch:
            # Latch mode (e.g. Yvette): rapid typing triggers heat_expr for exact max_duration, then enters cooldown
            if (
                self.manual_expr is None
                and not self.showcase_5s_cycle
                and self.auto_hongwen_enabled
                and (heat_eid in self.pack.expr_by_id)
                and not heat_on_cooldown
                and self.heat_active_until <= 0.0
                and self.heat > self.pack.hongwen_heat_threshold
            ):
                self.heat_active_until = now + self.pack.hongwen_max_duration
                self.heat = 0.0
            if self.heat_active_until > 0.0 and now >= self.heat_active_until:
                self.heat_active_until = 0.0
                self.hongwen_cooldown_until = now + self.pack.hongwen_cooldown
                heat_on_cooldown = True
                self.heat = 0.0
                if self.random_expr_name == heat_eid:
                    self.random_expr_name = None
                    self.random_expr_until = now + self.pack.default_duration
            heat_triggered = (self.heat_active_until > now) and (self.manual_expr is None) and (not self.showcase_5s_cycle)
        else:
            # Continuous cap mode (e.g. Cielle): stays active while mashing up to max_duration, then cooldown
            if self.manual_expr is None and not self.showcase_5s_cycle and self.active_expr == heat_eid:
                self.hongwen_duration += dt
                if self.hongwen_duration >= self.pack.hongwen_max_duration:
                    self.hongwen_cooldown_until = now + self.pack.hongwen_cooldown
                    heat_on_cooldown = True
                    self.hongwen_duration = 0.0
                    self.heat = 0.0
                    if self.random_expr_name == heat_eid:
                        self.random_expr_name = None
                        self.random_expr_until = now + self.pack.default_duration
            else:
                self.hongwen_duration = 0.0
            heat_triggered = (not heat_on_cooldown) and (self.heat > self.pack.hongwen_heat_threshold)

        idle_sec = now - self.last_activity_time
        t_elapsed = now - self.start_time

        desired_expr = None
        if self.manual_expr is not None and self.manual_expr in self.pack.expr_by_id:
            desired_expr = self.manual_expr
        elif self.showcase_5s_cycle and self.pack.expressions:
            cycle_list = [None] + [ex["id"] for ex in self.pack.expressions]
            interval = max(1.0, self.pack.showcase_interval)
            desired_expr = cycle_list[int(t_elapsed // interval) % len(cycle_list)]
        elif self.auto_hongwen_enabled and (heat_eid in self.pack.expr_by_id) and heat_triggered:
            desired_expr = heat_eid
        elif self.auto_idle_sleepy and ("sleepy" in self.pack.expr_by_id) and idle_sec >= self.pack.idle_sleepy_seconds:
            desired_expr = "sleepy"
        elif self.auto_random_expr and self.pack.expressions:
            if now >= self.random_expr_until:
                self._roll_next_random_expr(now, heat_on_cooldown)
            desired_expr = None if (heat_on_cooldown and self.random_expr_name == heat_eid) else self.random_expr_name

        if desired_expr != self.active_expr:
            needs_blink_swap = (desired_expr in self.pack.replace_eye_ids) or (self.active_expr in self.pack.replace_eye_ids)
            if needs_blink_swap:
                self.pending_expr = desired_expr
                if not self.in_blink_swap:
                    self.in_blink_swap = True
                    self.blink_phase = 0.001
            else:
                self.active_expr = desired_expr
                self.expr_alpha = 0.0 if desired_expr is not None else self.expr_alpha
                self.head_bob_spring.vel += 8.0

        target_ea = 1.0 if self.active_expr is not None else 0.0
        self.expr_alpha = lerp(self.expr_alpha, target_ea, min(1.0, dt * 11.0))

        self.update()

    # -----------------------------------------------------------------------
    # Tight-Cropped Sprite Drawing Helpers
    # -----------------------------------------------------------------------
    def _prepare_bend_arm(self, img: QImage, rect: QRectF, shoulder, hand, scale: float):
        """Pre-rotate unbroken arm sprite into arm-local space once for zero-seam C1 Live2D bending."""
        sx, sy = shoulder
        hx, hy = hand
        vx, vy = hx - sx, hy - sy
        L = max(1.0, math.hypot(vx, vy))
        ang_deg = math.degrees(math.atan2(vy, vx))
        x_min, x_max = -44.0, L + 98.0
        y_min, y_max = -96.0, 96.0
        loc_w, loc_h = x_max - x_min, y_max - y_min
        pm_w = max(8, int(math.ceil(loc_w * scale)))
        pm_h = max(8, int(math.ceil(loc_h * scale)))
        buf = QImage(pm_w, pm_h, QImage.Format.Format_ARGB32_Premultiplied)
        buf.fill(Qt.GlobalColor.transparent)
        lp = QPainter(buf)
        lp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        lp.scale(pm_w / loc_w, pm_h / loc_h)
        lp.translate(-x_min, -y_min)
        lp.rotate(-ang_deg)
        lp.translate(-sx, -sy)
        lp.drawImage(rect, img, QRectF(0, 0, img.width(), img.height()))
        lp.end()
        # Tight-crop vertical alpha bounds in local space so 2D mesh quads stay compact (zero self-intersection!)
        mask = buf.createAlphaMask()
        bb = QRegion(QBitmap.fromImage(mask)).boundingRect()
        if not bb.isEmpty():
            y0_px = max(0, bb.top() - 2)
            y1_px = min(pm_h, bb.bottom() + 3)
        else:
            y0_px, y1_px = 0, pm_h
        y0_loc = y_min + y0_px * (loc_h / pm_h)
        y1_loc = y_min + y1_px * (loc_h / pm_h)
        return {
            "pm": QPixmap.fromImage(buf),
            "x_min": x_min, "y_min": y_min,
            "loc_w": loc_w, "loc_h": loc_h,
            "pm_w": float(pm_w), "pm_h": float(pm_h),
            "y0_px": float(y0_px), "y1_px": float(y1_px),
            "y0_loc": y0_loc, "y1_loc": y1_loc,
            "L": L, "ang_rad": math.radians(ang_deg),
            "shoulder": (sx, sy),
        }

    def _draw_affine_tri(self, p: QPainter, pm: QPixmap, s0, s1, s2, d0, d1, d2, dilate_px: float = 0.65):
        """Pure-CPU 2D affine triangle rasterizer with 0.65px centroid dilation to eliminate AA seams."""
        ax, ay = s1[0] - s0[0], s1[1] - s0[1]
        bx, by = s2[0] - s0[0], s2[1] - s0[1]
        det = ax * by - ay * bx
        if abs(det) < 1e-6:
            return
        inv = 1.0 / det
        dx1, dy1 = d1[0] - d0[0], d1[1] - d0[1]
        dx2, dy2 = d2[0] - d0[0], d2[1] - d0[1]
        m11 = (dx1 * by - dx2 * ay) * inv
        m21 = (dx2 * ax - dx1 * bx) * inv
        m12 = (dy1 * by - dy2 * ay) * inv
        m22 = (dy2 * ax - dy1 * bx) * inv
        m31 = d0[0] - m11 * s0[0] - m21 * s0[1]
        m32 = d0[1] - m12 * s0[0] - m22 * s0[1]

        # Dilate destination clip triangle outward from centroid by dilate_px to prevent seam cracks
        cx = (d0[0] + d1[0] + d2[0]) / 3.0
        cy = (d0[1] + d1[1] + d2[1]) / 3.0
        pts = []
        for dx, dy in (d0, d1, d2):
            vx, vy = dx - cx, dy - cy
            vl = max(1e-6, math.hypot(vx, vy))
            pts.append(QPointF(dx + vx / vl * dilate_px, dy + vy / vl * dilate_px))

        clip = QPainterPath()
        clip.moveTo(pts[0])
        clip.lineTo(pts[1])
        clip.lineTo(pts[2])
        clip.closeSubpath()

        min_sx = max(0.0, min(s0[0], s1[0], s2[0]) - 2.0)
        min_sy = max(0.0, min(s0[1], s1[1], s2[1]) - 2.0)
        max_sx = min(float(pm.width()), max(s0[0], s1[0], s2[0]) + 2.0)
        max_sy = min(float(pm.height()), max(s0[1], s1[1], s2[1]) + 2.0)
        srect = QRectF(min_sx, min_sy, max(1.0, max_sx - min_sx), max(1.0, max_sy - min_sy))

        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setClipPath(clip)
        p.setTransform(QTransform(m11, m12, m21, m22, m31, m32), True)
        p.drawPixmap(srect, pm, srect)
        p.restore()

    def _draw_trimesh_arm(self, p: QPainter, arm_data: dict, s_dx: float, s_dy: float,
                          h_dx: float, h_dy: float, cuff_t: float = 0.27, wrist_t: float = 0.78,
                          tri_grid=(6, 2)):
        """
        A-Tier Pure-CPU Localized Multi-Triangle Mesh Skinning (0 OpenGL, 0 Black-Box Risk):
        - Shoulder puff sleeve (0..cuff_t): 1 rigid block locked to shoulder (0 triangles -> 0 double-ruffle!)
        - Elbow fabric zone (cuff_t..wrist_t): nx x ny x 2 triangles (default 6x2 = 24 triangles) with
          inner-elbow fold / outer-elbow volume arc + Jacobian-positive clamp + 0.65px anti-seam dilation!
        - Paw (wrist_t..1.0): 1 rigid block smoothly following wrist angle (0 triangles -> 0 paw distortion!)
        """
        pm = arm_data["pm"]
        x_min = arm_data["x_min"]
        loc_w, pm_w = arm_data["loc_w"], arm_data["pm_w"]
        y0_px, y1_px = arm_data["y0_px"], arm_data["y1_px"]
        y0_loc, y1_loc = arm_data["y0_loc"], arm_data["y1_loc"]
        L = arm_data["L"]
        sx, sy = arm_data["shoulder"]
        ang0 = arm_data["ang_rad"]
        ca, sa = math.cos(ang0), math.sin(ang0)
        orig_nx, orig_ny = -sa, ca
        px_scale = pm_w / loc_w
        sh_px = y1_px - y0_px

        nx_cells = max(2, int(tri_grid[0]))
        ny_cells = max(1, int(tri_grid[1]))

        # Compute exact elbow-hinge forearm angle from lace cuff (c0) to live hand target (H1)
        c0, c1 = cuff_t * L, wrist_t * L
        span = max(1e-6, c1 - c0)
        e0_x = sx + c0 * ca + s_dx
        e0_y = sy + c0 * sa + s_dy
        h1_x = sx + L * ca + h_dx
        h1_y = sy + L * sa + h_dy

        forearm_ang = math.atan2(h1_y - e0_y, h1_x - e0_x)
        arm_deflect = forearm_ang - ang0
        while arm_deflect > math.pi:
            arm_deflect -= 2.0 * math.pi
        while arm_deflect < -math.pi:
            arm_deflect += 2.0 * math.pi

        # When wrist_t <= 0.60 (whole-forearm elbow-hinge mode), let the entire forearm swing naturally
        # up to ~85% of the exact elbow-to-hand angle; otherwise use gentle wrist follow.
        hinge_gain = 0.85 if wrist_t <= 0.60 else 0.44
        max_swing = 0.34 if wrist_t <= 0.60 else 0.22
        target_wrist_ang = clamp(arm_deflect * hinge_gain, -max_swing, max_swing)

        # Rigid forearm start point at lx = c1 so that the hand at lx = L lands EXACTLY on (h1_x, h1_y)!
        ax_f = math.cos(ang0 + target_wrist_ang)
        ay_f = math.sin(ang0 + target_wrist_ang)
        rem_to_hand = max(0.0, L - c1)
        c1_x = h1_x - ax_f * rem_to_hand
        c1_y = h1_y - ay_f * rem_to_hand

        xs = [c0 + span * (i / nx_cells) for i in range(nx_cells + 1)]
        # Cubic Hermite centerline from (e0, dir=ang0) to (c1_pt, dir=ang0+target_wrist_ang)
        m_len = math.hypot(c1_x - e0_x, c1_y - e0_y)
        t0_x, t0_y = ca * m_len, sa * m_len
        t1_x, t1_y = ax_f * m_len, ay_f * m_len

        centers, weights = [], []
        for i, _lx in enumerate(xs):
            u = i / nx_cells
            u2 = u * u
            u3 = u2 * u
            h00 = 2.0 * u3 - 3.0 * u2 + 1.0
            h10 = u3 - 2.0 * u2 + u
            h01 = -2.0 * u3 + 3.0 * u2
            h11 = u3 - u2
            weights.append(h01)
            centers.append((
                h00 * e0_x + h10 * t0_x + h01 * c1_x + h11 * t1_x,
                h00 * e0_y + h10 * t0_y + h01 * c1_y + h11 * t1_y,
            ))

        thetas = [w * target_wrist_ang for w in weights]
        R_rad = max(abs(y0_loc), abs(y1_loc), 1.0)
        for i in range(nx_cells):
            ds = math.hypot(centers[i + 1][0] - centers[i][0], centers[i + 1][1] - centers[i][1])
            max_dt = clamp(0.45 * ds / R_rad, 0.0, 0.14)
            dt = thetas[i + 1] - thetas[i]
            if abs(dt) > max_dt:
                thetas[i + 1] = thetas[i] + math.copysign(max_dt, dt)

        # 1. Shoulder puff sleeve (0 triangles — 1 rigid quad welded 100% to shoulder)
        px_c0 = (c0 - x_min) * px_scale
        if px_c0 > 0.5:
            p0_cx = sx + x_min * ca + s_dx
            p0_cy = sy + x_min * sa + s_dy
            c0_cx, c0_cy = centers[0]
            pad_px = 0.6
            ext = pad_px / max(1e-6, px_c0)
            c0p_x = c0_cx + (c0_cx - p0_cx) * ext
            c0p_y = c0_cy + (c0_cy - p0_cy) * ext
            src_q = QPolygonF([
                QPointF(0.0, y0_px), QPointF(px_c0 + pad_px, y0_px),
                QPointF(px_c0 + pad_px, y1_px), QPointF(0.0, y1_px),
            ])
            dst_q = QPolygonF([
                QPointF(p0_cx + orig_nx * y0_loc, p0_cy + orig_ny * y0_loc),
                QPointF(c0p_x + orig_nx * y0_loc, c0p_y + orig_ny * y0_loc),
                QPointF(c0p_x + orig_nx * y1_loc, c0p_y + orig_ny * y1_loc),
                QPointF(p0_cx + orig_nx * y1_loc, p0_cy + orig_ny * y1_loc),
            ])
            tf = QTransform()
            if QTransform.quadToQuad(src_q, dst_q, tf):
                p.save()
                p.setTransform(tf, True)
                p.drawPixmap(QRectF(0.0, y0_px, px_c0 + pad_px, sh_px), pm, QRectF(0.0, y0_px, px_c0 + pad_px, sh_px))
                p.restore()

        # 2. Elbow soft fabric zone: (nx_cells x ny_cells x 2) affine triangles with 2D cloth bulge
        src_grid = []
        dst_grid = []
        for i in range(nx_cells + 1):
            u = i / nx_cells
            px_i = (xs[i] - x_min) * px_scale
            cx_i, cy_i = centers[i]
            th = thetas[i]
            ct, st = math.cos(th), math.sin(th)
            nx_i = orig_nx * ct - orig_ny * st
            ny_i = orig_nx * st + orig_ny * ct
            # Subtle natural 2D cloth volume preservation on outer bend arc
            bend_bulge = math.sin(math.pi * u) * clamp(abs(arm_deflect), 0.0, 0.35) * 0.12
            s_col, d_col = [], []
            for j in range(ny_cells + 1):
                v = j / ny_cells
                py_j = y0_px + (y1_px - y0_px) * v
                yl_j = (y0_loc + (y1_loc - y0_loc) * v) * (1.0 + bend_bulge)
                s_col.append((px_i, py_j))
                d_col.append((cx_i + nx_i * yl_j, cy_i + ny_i * yl_j))
            src_grid.append(s_col)
            dst_grid.append(d_col)

        for i in range(nx_cells):
            for j in range(ny_cells):
                s00, s10 = src_grid[i][j], src_grid[i + 1][j]
                s01, s11 = src_grid[i][j + 1], src_grid[i + 1][j + 1]
                d00, d10 = dst_grid[i][j], dst_grid[i + 1][j]
                d01, d11 = dst_grid[i][j + 1], dst_grid[i + 1][j + 1]
                self._draw_affine_tri(p, pm, s00, s10, s11, d00, d10, d11)
                self._draw_affine_tri(p, pm, s00, s11, s01, d00, d11, d01)

        # 3. Rigid paw (0 triangles — rotates cleanly with final wrist angle)
        px_c1 = (c1 - x_min) * px_scale
        sw_paw = pm_w - px_c1
        if sw_paw > 0.5:
            th_w = thetas[-1]
            ct_w, st_w = math.cos(th_w), math.sin(th_w)
            nx_w = orig_nx * ct_w - orig_ny * st_w
            ny_w = orig_nx * st_w + orig_ny * ct_w
            ax_w = ca * ct_w - sa * st_w
            ay_w = ca * st_w + sa * ct_w
            c1_cx, c1_cy = centers[-1]
            paw_len = (x_min + loc_w) - c1
            p1_cx = c1_cx + ax_w * paw_len
            p1_cy = c1_cy + ay_w * paw_len
            src_q = QPolygonF([
                QPointF(px_c1, y0_px), QPointF(pm_w, y0_px),
                QPointF(pm_w, y1_px), QPointF(px_c1, y1_px),
            ])
            dst_q = QPolygonF([
                QPointF(c1_cx + nx_w * y0_loc, c1_cy + ny_w * y0_loc),
                QPointF(p1_cx + nx_w * y0_loc, p1_cy + ny_w * y0_loc),
                QPointF(p1_cx + nx_w * y1_loc, p1_cy + ny_w * y1_loc),
                QPointF(c1_cx + nx_w * y1_loc, c1_cy + ny_w * y1_loc),
            ])
            tf = QTransform()
            if QTransform.quadToQuad(src_q, dst_q, tf):
                p.save()
                p.setTransform(tf, True)
                p.drawPixmap(QRectF(px_c1, y0_px, sw_paw, sh_px), pm, QRectF(px_c1, y0_px, sw_paw, sh_px))
                p.restore()

    def _draw_mesh_arm(self, p: QPainter, arm_data: dict, s_dx: float, s_dy: float,
                       h_dx: float, h_dy: float, cuff_t: float = 0.27, wrist_t: float = 0.78, n_mid: int = 8):
        """
        2D Dual-Bone LBS Quad-Mesh Skinning (Live2D ArtMesh style):
        - Shoulder puff sleeve (t <= cuff_t): Bone 0 locked to body shoulder (zero double ruffle!)
        - Forearm sleeve (cuff_t < t < wrist_t): Smooth tangential cross-section rotation with natural
          inner-bend compression & outer-bend stretch (using tight-cropped sleeve radius -> zero self-intersection!)
        - Paw (t >= wrist_t): Rigid translation + subtle wrist follow angle -> zero paw distortion!
        """
        pm = arm_data["pm"]
        x_min = arm_data["x_min"]
        loc_w, pm_w = arm_data["loc_w"], arm_data["pm_w"]
        y0_px, y1_px = arm_data["y0_px"], arm_data["y1_px"]
        y0_loc, y1_loc = arm_data["y0_loc"], arm_data["y1_loc"]
        L = arm_data["L"]
        sx, sy = arm_data["shoulder"]
        ca, sa = math.cos(arm_data["ang_rad"]), math.sin(arm_data["ang_rad"])
        orig_nx, orig_ny = -sa, ca

        xs = [x_min, cuff_t * L]
        for i in range(1, n_mid):
            xs.append((cuff_t + (wrist_t - cuff_t) * (i / n_mid)) * L)
        xs.append(wrist_t * L)
        xs.append(x_min + loc_w)

        c0, c1 = cuff_t * L, wrist_t * L
        span = max(1e-6, c1 - c0)
        centers = []
        weights = []
        for lx in xs:
            t_w = clamp((lx - c0) / span, 0.0, 1.0)
            w = t_w * t_w * (3.0 - 2.0 * t_w)
            weights.append(w)
            centers.append((
                sx + lx * ca + s_dx * (1.0 - w) + h_dx * w,
                sy + lx * sa + s_dy * (1.0 - w) + h_dy * w,
            ))

        # Smooth C1 dual-bone cross-section angle profile (Shoulder=0 -> Forearm=smoothstep -> Paw=gentle wrist follow)
        # Guaranteed Jacobian > 0 (zero quad foldover / bow-tie self-intersection even under extreme inward reach!)
        ang0 = arm_data["ang_rad"]
        dx_arm = L * ca + (h_dx - s_dx)
        dy_arm = L * sa + (h_dy - s_dy)
        arm_deflect = math.atan2(dy_arm, dx_arm) - ang0
        # Wrap delta angle into [-pi, pi]
        while arm_deflect > math.pi:
            arm_deflect -= 2.0 * math.pi
        while arm_deflect < -math.pi:
            arm_deflect += 2.0 * math.pi
        target_wrist_ang = clamp(arm_deflect * 0.42, -0.20, 0.20)

        thetas = [w * target_wrist_ang for w in weights]
        # Strict non-folding safety clamp per quad strip: R * |dtheta| <= 0.42 * ds
        R_rad = max(abs(y0_loc), abs(y1_loc), 1.0)
        for i in range(len(xs) - 1):
            ds = math.hypot(centers[i + 1][0] - centers[i][0], centers[i + 1][1] - centers[i][1])
            max_dt = clamp(0.42 * ds / R_rad, 0.0, 0.10)
            dt = thetas[i + 1] - thetas[i]
            if abs(dt) > max_dt:
                thetas[i + 1] = thetas[i] + math.copysign(max_dt, dt)

        normals = []
        for th in thetas:
            ct, st = math.cos(th), math.sin(th)
            normals.append((orig_nx * ct - orig_ny * st, orig_nx * st + orig_ny * ct))

        px_scale = pm_w / loc_w
        sh_px = y1_px - y0_px
        for i in range(len(xs) - 1):
            px0 = (xs[i] - x_min) * px_scale
            px1 = (xs[i + 1] - x_min) * px_scale
            sw = px1 - px0
            if sw < 0.4:
                continue
            pad = 0.5 if i < len(xs) - 2 else 0.0
            cx0, cy0 = centers[i]
            cx1, cy1 = centers[i + 1]
            nx0, ny0 = normals[i]
            nx1, ny1 = normals[i + 1]
            if pad > 0.0:
                ext = pad / max(1e-6, sw)
                cx1p = cx1 + (cx1 - cx0) * ext
                cy1p = cy1 + (cy1 - cy0) * ext
            else:
                cx1p, cy1p = cx1, cy1

            src_q = QPolygonF([
                QPointF(px0, y0_px),
                QPointF(px1 + pad, y0_px),
                QPointF(px1 + pad, y1_px),
                QPointF(px0, y1_px),
            ])
            dst_q = QPolygonF([
                QPointF(cx0 + nx0 * y0_loc, cy0 + ny0 * y0_loc),
                QPointF(cx1p + nx1 * y0_loc, cy1p + ny1 * y0_loc),
                QPointF(cx1p + nx1 * y1_loc, cy1p + ny1 * y1_loc),
                QPointF(cx0 + nx0 * y1_loc, cy0 + ny0 * y1_loc),
            ])
            tf = QTransform()
            if QTransform.quadToQuad(src_q, dst_q, tf):
                p.save()
                p.setTransform(tf, True)
                p.drawPixmap(QRectF(px0, y0_px, sw + pad, sh_px), pm, QRectF(px0, y0_px, sw + pad, sh_px))
                p.restore()

    def _draw_bend_arm(self, p: QPainter, arm_data: dict, s_dx: float, s_dy: float,
                       h_dx: float, h_dy: float, cuff_t: float = 0.27, wrist_t: float = 0.78, n_mid: int = 14):
        """Draw unbroken arm with C1 smooth affine shear from frozen shoulder cuff to rigid paw."""
        pm = arm_data["pm"]
        x_min, y_min = arm_data["x_min"], arm_data["y_min"]
        loc_w, loc_h = arm_data["loc_w"], arm_data["loc_h"]
        pm_w, pm_h = arm_data["pm_w"], arm_data["pm_h"]
        L = arm_data["L"]
        sx, sy = arm_data["shoulder"]
        ca, sa = math.cos(arm_data["ang_rad"]), math.sin(arm_data["ang_rad"])
        nx, ny = -sa, ca
        inv_sx = loc_w / pm_w
        inv_sy = loc_h / pm_h

        xs = [x_min, cuff_t * L]
        for i in range(1, n_mid):
            xs.append((cuff_t + (wrist_t - cuff_t) * (i / n_mid)) * L)
        xs.append(wrist_t * L)
        xs.append(x_min + loc_w)

        c0, c1 = cuff_t * L, wrist_t * L
        span = max(1e-6, c1 - c0)
        centers = []
        for lx in xs:
            t_w = clamp((lx - c0) / span, 0.0, 1.0)
            w = t_w * t_w * (3.0 - 2.0 * t_w)
            centers.append((
                sx + lx * ca + s_dx * (1.0 - w) + h_dx * w,
                sy + lx * sa + s_dy * (1.0 - w) + h_dy * w,
            ))

        for i in range(len(xs) - 1):
            px0 = (xs[i] - x_min) * (pm_w / loc_w)
            px1 = (xs[i + 1] - x_min) * (pm_w / loc_w)
            sw = px1 - px0
            if sw < 0.25:
                continue
            cx0, cy0 = centers[i]
            cx1, cy1 = centers[i + 1]
            m11 = (cx1 - cx0) / sw
            m12 = (cy1 - cy0) / sw
            m21 = nx * inv_sy
            m22 = ny * inv_sy
            ox = cx0 + nx * y_min - m11 * px0
            oy = cy0 + ny * y_min - m12 * px0
            tf = QTransform(m11, m12, m21, m22, ox, oy)
            pad = 0.55 if i < len(xs) - 2 else 0.0
            p.save()
            p.setTransform(tf, True)
            p.drawPixmap(QRectF(px0, 0.0, sw + pad, pm_h), pm, QRectF(px0, 0.0, sw + pad, pm_h))
            p.restore()

    def _draw_sprite(self, p: QPainter, sprite, dx=0.0, dy=0.0):
        pm, rect = sprite
        if dx == 0.0 and dy == 0.0:
            p.drawPixmap(rect, pm, QRectF(0, 0, pm.width(), pm.height()))
        else:
            p.drawPixmap(rect.translated(dx, dy), pm, QRectF(0, 0, pm.width(), pm.height()))

    def _draw_pivoted(self, p: QPainter, sprite, px: float, py: float,
                      dx=0.0, dy=0.0, rot=0.0, sx=1.0, sy=1.0, opacity=1.0):
        if opacity <= 0.01:
            return
        p.save()
        if opacity < 0.999:
            p.setOpacity(opacity)
        p.translate(px + dx, py + dy)
        if abs(rot) > 0.001:
            p.rotate(rot)
        if abs(sx - 1.0) > 0.001 or abs(sy - 1.0) > 0.001:
            p.scale(sx, sy)
        p.translate(-px, -py)
        self._draw_sprite(p, sprite)
        p.restore()

    def _render_clipped_eye(self, buf: QImage, eye_rect: QRectF, white_sprite, pupil_sprite,
                            gaze_x: float, gaze_y: float):
        buf.fill(Qt.GlobalColor.transparent)
        ep = QPainter(buf)
        ep.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        sx = buf.width() / eye_rect.width()
        sy = buf.height() / eye_rect.height()
        ep.scale(sx, sy)
        ep.translate(-eye_rect.left(), -eye_rect.top())
        self._draw_sprite(ep, white_sprite)
        ep.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
        self._draw_sprite(ep, pupil_sprite, gaze_x, gaze_y)
        ep.end()

    # -----------------------------------------------------------------------
    # 60 FPS Render Pipeline (1.5x Mipmapped Supersample -> Zero-Alloc Blit)
    # -----------------------------------------------------------------------
    def paintEvent(self, event):
        dpr = self.devicePixelRatioF()
        phys_size = max(1, int(round(min(self.width(), self.height()) * dpr)))
        ss_res = int(clamp(round(phys_size * 1.5), 384, 1024))
        self._rebuild_mipmaps(ss_res)

        self.ss_buf.fill(Qt.GlobalColor.transparent)
        bp = QPainter(self.ss_buf)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        bp.scale(ss_res / self.pack.canvas_size, ss_res / self.pack.canvas_size)
        self.render_scene(bp)
        bp.end()

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(QRectF(0, 0, self.width(), self.height()), self.ss_buf)
        p.end()

    def render_scene(self, p: QPainter):
        t = time.perf_counter() - self.start_time
        pk = self.pack
        hx = self.head_x_spring.pos
        hy = self.head_y_spring.pos
        ea = self.expr_alpha
        expr = self.active_expr

        # Expression-synced breathing & head/body motion
        breath_speed = 2.0
        breath_amp = 3.2
        if expr == "hongwen":
            breath_speed = 2.4
            breath_amp = 4.6
        elif expr == "sleepy":
            breath_speed = 1.45
            breath_amp = 4.2

        breath = math.sin(t * breath_speed)
        breath_y = breath * breath_amp
        breath_sy = 1.0 + breath * (0.015 if expr != "hongwen" else 0.026)

        extra_dx = extra_dy = extra_rot = 0.0
        body_extra_dy = body_extra_rot = body_extra_sy = 0.0

        if expr == "sleepy":
            nod = math.sin(t * 1.45)
            extra_dy += (5.0 + nod * 4.5) * ea
            extra_rot += math.sin(t * 0.9) * 3.2 * ea
            body_extra_dy += (2.5 + nod * 2.0) * ea
            body_extra_rot += math.sin(t * 0.9) * 1.4 * ea
        elif expr == "cry":
            sob = abs(math.sin(t * 1.9))
            sway = math.sin(t * 1.9)
            extra_dx += sway * 1.8 * ea
            extra_dy += (2.0 + sob * 3.2) * ea
            extra_rot += sway * 1.9 * ea
            body_extra_dy += sob * 3.4 * ea
            body_extra_sy += sob * 0.016 * ea
            body_extra_rot += sway * 0.9 * ea
        elif expr == "hongwen":
            huff = math.sin(t * 2.4)
            extra_dx += huff * 1.1 * ea
            extra_dy += -abs(huff) * 1.8 * ea
            extra_rot += huff * 1.4 * ea
            body_extra_dy += -abs(huff) * 2.0 * ea
            body_extra_rot += huff * 0.8 * ea
        elif expr == "blush":
            sway = math.sin(t * 1.4)
            extra_dx += sway * 0.9 * ea
            extra_dy += (2.5 + math.sin(t * 2.8) * 0.6) * ea
            extra_rot += (-2.0 + sway * 1.0) * ea
            body_extra_dy += 1.5 * ea
            body_extra_rot += (-0.9 + sway * 0.45) * ea
        elif expr == "teary":
            sway = math.sin(t * 1.25)
            sniff = abs(math.sin(t * 1.6))
            extra_dx += sway * 0.75 * ea
            extra_dy += (2.5 + sniff * 0.9) * ea
            extra_rot += (-1.8 + sway * 0.85) * ea
            body_extra_dy += (1.5 + sniff * 0.5) * ea
            body_extra_rot += (-0.8 + sway * 0.4) * ea
        else:
            sway = math.sin(t * 1.15)
            extra_dx += sway * 0.85
            extra_dy += math.sin(t * 2.3) * 0.65
            extra_rot += sway * 0.95
            body_extra_rot += sway * 0.4

        body_dx = hx * 5.2 + clamp(self.head_bob_spring.pos * 0.12, -2.5, 2.5)
        body_dy = breath_y + body_extra_dy - abs(self.head_bob_spring.pos) * 0.14
        body_rot = hx * 1.8 + clamp(self.head_bob_spring.pos * 0.14, -2.5, 2.5) + body_extra_rot
        body_sy = breath_sy + body_extra_sy

        head_dx = hx * 9.5 + extra_dx
        head_dy = hy * 6.5 + body_dy * 1.12 - abs(self.head_bob_spring.pos) * 0.30 + extra_dy
        head_rot = hx * 4.8 + clamp(self.head_bob_spring.pos * 0.42, -7.0, 7.0) + extra_rot

        gaze_x = clamp(hx * 11.5, -12.0, 12.0)
        gaze_y = clamp(hy * 7.5, -8.0, 8.0)

        mrx, mry = pk.mouse_range
        mx = clamp(self.cur_x * mrx, -mrx, mrx)
        my = clamp(self.cur_y * mry, -mry, mry)
        click_press = max(self.mouse_l_val, self.mouse_r_val)
        mouse_squash_y = 1.0 - click_press * 0.07
        mouse_click_dy = click_press * 3.5

        hpx, hpy = pk.head_pivot
        bpx, bpy = pk.body_pivot

        # 1. Back Hair / Plush Hood + Optional Independent Bouncy Ears (ears inherit hood sway -> zero seam!)
        hood_extra_rot = clamp(self.hood_spring.pos, -3.2, 3.2) if self.hood_sway_enabled else 0.0
        hood_rot = head_rot + hood_extra_rot
        if "hair_back" in self.layers:
            self._draw_pivoted(p, self.layers["hair_back"], hpx, hpy, dx=head_dx, dy=head_dy, rot=hood_rot)

        if "ear_l" in self.layers or "ear_r" in self.layers:
            p.save()
            p.translate(hpx + head_dx, hpy + head_dy)
            p.rotate(hood_rot)
            p.translate(-hpx, -hpy)
            if "ear_l" in self.layers:
                el_rot = clamp(self.ear_l_spring.pos, -10.0, 10.0)
                el_sy = 1.0 - abs(self.head_bob_spring.pos) * 0.008
                self._draw_pivoted(p, self.layers["ear_l"], *pk.ear_l_pivot, rot=el_rot, sy=el_sy)
            if "ear_r" in self.layers:
                er_rot = clamp(self.ear_r_spring.pos, -10.0, 10.0)
                er_sy = 1.0 - abs(self.head_bob_spring.pos) * 0.008
                self._draw_pivoted(p, self.layers["ear_r"], *pk.ear_r_pivot, rot=er_rot, sy=er_sy)
            p.restore()

        # 2. Upper Body
        if "body" in self.layers:
            self._draw_pivoted(p, self.layers["body"], bpx, bpy, dx=body_dx, dy=body_dy, rot=body_rot, sy=body_sy)

        # 3. Desk + Keyboard + Keycap Glow
        if "desk_kb" in self.layers:
            self._draw_sprite(p, self.layers["desk_kb"])

        if self.kb_press_val > 0.03:
            kx, ky = self.active_key_pos
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*pk.key_glow_outer, int(195 * self.kb_press_val)))
            p.drawEllipse(QPointF(kx, ky), 25.0, 16.0)
            p.setBrush(QColor(*pk.key_glow_inner, int(160 * self.kb_press_val)))
            p.drawEllipse(QPointF(kx, ky), 14.0, 9.0)
            p.restore()

        # 4. Mouse + Left Mouse Arm (2-Point Analytical IK)
        if "mouse" in self.layers:
            mpx, mpy = pk.mouse_pivot
            self._draw_pivoted(
                p, self.layers["mouse"], mpx, mpy,
                dx=mx, dy=my + mouse_click_dy,
                sx=1.0 + click_press * 0.03, sy=mouse_squash_y,
            )

        def _body_pt_disp(px, py):
            rx, ry = px - bpx, (py - bpy) * body_sy
            rad = math.radians(body_rot)
            c_r, s_r = math.cos(rad), math.sin(rad)
            return (bpx + body_dx + rx * c_r - ry * s_r - px,
                    bpy + body_dy + rx * s_r + ry * c_r - py)

        if self.bend_arm_l is not None:
            ls_dx, ls_dy = _body_pt_disp(*pk.l_shoulder)
            if pk.l_tri_mesh_arm:
                self._draw_trimesh_arm(
                    p, self.bend_arm_l, ls_dx, ls_dy, mx, my + mouse_click_dy * 0.85,
                    cuff_t=pk.l_cuff_t, wrist_t=pk.l_wrist_t, tri_grid=pk.l_tri_grid,
                )
            else:
                fn_l = self._draw_mesh_arm if pk.l_mesh_arm else self._draw_bend_arm
                fn_l(
                    p, self.bend_arm_l, ls_dx, ls_dy, mx, my + mouse_click_dy * 0.85,
                    cuff_t=pk.l_cuff_t, wrist_t=pk.l_wrist_t,
                )
        elif "arm_mouse" in self.layers:
            sx0, sy0 = pk.l_shoulder
            hx0, hy0 = pk.l_hand
            sx1, sy1 = sx0 + body_dx, sy0 + body_dy
            hx1, hy1 = hx0 + mx, hy0 + my + mouse_click_dy * 0.85
            v0x, v0y = hx0 - sx0, hy0 - sy0
            v1x, v1y = hx1 - sx1, hy1 - sy1
            l0 = max(1.0, math.hypot(v0x, v0y))
            l1 = max(20.0, math.hypot(v1x, v1y))
            a0 = math.degrees(math.atan2(v0y, v0x))
            a1 = math.degrees(math.atan2(v1y, v1x))
            p.save()
            p.translate(sx1, sy1)
            p.rotate(a1)
            p.scale(l1 / l0, pk.l_thickness)
            p.rotate(-a0)
            p.translate(-sx0, -sy0)
            self._draw_sprite(p, self.layers["arm_mouse"])
            p.restore()

        # 5. Right Keyboard Arm:
        #    - If optional "arm_kb_down" exists: classic BongoCat dual-pose (idle paw on rim -> extended arm tapping keys!)
        #    - Supports continuous Live2D-style mesh bending when bend_arm=true!
        if "arm_kb_down" in self.layers:
            if self.kb_arm_extended or self.kb_press_val > 0.12:
                if self.bend_arm_r is not None:
                    rs_dx, rs_dy = _body_pt_disp(*pk.r_shoulder)
                    if pk.r_tri_mesh_arm:
                        self._draw_trimesh_arm(
                            p, self.bend_arm_r, rs_dx, rs_dy, self.kb_cur_dx, self.kb_cur_dy,
                            cuff_t=pk.r_cuff_t, wrist_t=pk.r_wrist_t, tri_grid=pk.r_tri_grid,
                        )
                    else:
                        fn_r = self._draw_mesh_arm if pk.r_mesh_arm else self._draw_bend_arm
                        fn_r(
                            p, self.bend_arm_r, rs_dx, rs_dy, self.kb_cur_dx, self.kb_cur_dy,
                            cuff_t=pk.r_cuff_t, wrist_t=pk.r_wrist_t,
                        )
                else:
                    rsx0, rsy0 = pk.r_shoulder
                    rhx0, rhy0 = pk.r_hand
                    rsx1, rsy1 = rsx0 + body_dx, rsy0 + body_dy
                    rhx1, rhy1 = rhx0 + self.kb_cur_dx, rhy0 + self.kb_cur_dy
                    rv0x, rv0y = rhx0 - rsx0, rhy0 - rsy0
                    rv1x, rv1y = rhx1 - rsx1, rhy1 - rsy1
                    rl0 = max(1.0, math.hypot(rv0x, rv0y))
                    rl1 = max(20.0, math.hypot(rv1x, rv1y))
                    ra0 = math.degrees(math.atan2(rv0y, rv0x))
                    ra1 = math.degrees(math.atan2(rv1y, rv1x))
                    p.save()
                    p.translate(rsx1, rsy1)
                    p.rotate(ra1)
                    p.scale(clamp(rl1 / rl0, 0.86, 1.09), 1.0)
                    p.rotate(-ra0)
                    p.translate(-rsx0, -rsy0)
                    self._draw_sprite(p, self.layers["arm_kb_down"])
                    p.restore()
            elif "arm_kb" in self.layers:
                self._draw_sprite(p, self.layers["arm_kb"], dx=body_dx * 0.35, dy=body_dy * 0.45)
        elif "arm_kb" in self.layers:
            if self.bend_arm_r is not None:
                rs_dx, rs_dy = _body_pt_disp(*pk.r_shoulder)
                if pk.r_tri_mesh_arm:
                    self._draw_trimesh_arm(
                        p, self.bend_arm_r, rs_dx, rs_dy, self.kb_cur_dx, self.kb_cur_dy,
                        cuff_t=pk.r_cuff_t, wrist_t=pk.r_wrist_t, tri_grid=pk.r_tri_grid,
                    )
                else:
                    fn_r = self._draw_mesh_arm if pk.r_mesh_arm else self._draw_bend_arm
                    fn_r(
                        p, self.bend_arm_r, rs_dx, rs_dy, self.kb_cur_dx, self.kb_cur_dy,
                        cuff_t=pk.r_cuff_t, wrist_t=pk.r_wrist_t,
                    )
            else:
                rsx0, rsy0 = pk.r_shoulder
                rhx0, rhy0 = pk.r_hand
                rsx1, rsy1 = rsx0 + body_dx, rsy0 + body_dy
                rhx1, rhy1 = rhx0 + self.kb_cur_dx, rhy0 + self.kb_cur_dy
                rv0x, rv0y = rhx0 - rsx0, rhy0 - rsy0
                rv1x, rv1y = rhx1 - rsx1, rhy1 - rsy1
                rl0 = max(1.0, math.hypot(rv0x, rv0y))
                rl1 = max(20.0, math.hypot(rv1x, rv1y))
                ra0 = math.degrees(math.atan2(rv0y, rv0x))
                ra1 = math.degrees(math.atan2(rv1y, rv1x))
                p.save()
                p.translate(rsx1, rsy1)
                p.rotate(ra1)
                p.scale(rl1 / rl0, 1.0)
                p.rotate(-ra0)
                p.translate(-rsx0, -rsy0)
                self._draw_sprite(p, self.layers["arm_kb"])
                p.restore()

        # 6. Optional Front Sleeves (cuffs covering elbow/shoulder joints!)
        if "sleeves_front" in self.layers:
            self._draw_pivoted(p, self.layers["sleeves_front"], bpx, bpy, dx=body_dx, dy=body_dy, rot=body_rot, sy=body_sy)
        if "sleeves_front_kb" in self.layers and (self.kb_arm_extended or self.kb_press_val > 0.12):
            self._draw_pivoted(p, self.layers["sleeves_front_kb"], bpx, bpy, dx=body_dx, dy=body_dy, rot=body_rot, sy=body_sy)

        # 7. Head Group
        p.save()
        p.translate(hpx + head_dx, hpy + head_dy)
        p.rotate(head_rot)
        p.translate(-hpx, -hpy)

        if "face" in self.layers:
            self._draw_sprite(p, self.layers["face"])

        ex_spec = pk.expr_by_id.get(expr) if expr else None
        replaced_eye_mode = bool(ex_spec and ex_spec["mode"] == "replace_eyes")

        # Under-eye overlay parts (blush / hongwen / custom overlays)
        if ex_spec and ex_spec["mode"] == "overlay" and ea > 0.01:
            parts_key = ex_spec["files"].get("parts_file")
            if parts_key and parts_key in self.layers:
                self._draw_pivoted(p, self.layers[parts_key], hpx, hpy, opacity=ea)

        if not replaced_eye_mode:
            # Live mouse-tracking eyes
            if self.eye_l_buf is not None and "eye_l_white" in self.layers and "eye_l_pupil" in self.layers:
                self._render_clipped_eye(
                    self.eye_l_buf, self.eye_l_rect,
                    self.layers["eye_l_white"], self.layers["eye_l_pupil"], gaze_x, gaze_y,
                )
                elx, ely = pk.eye_l_pivot
                p.save()
                p.translate(elx, ely + (1.0 - self.blink_open) * 14.0)
                p.scale(1.0, self.blink_open)
                p.translate(-elx, -ely)
                p.drawImage(self.eye_l_rect, self.eye_l_buf, QRectF(0, 0, self.eye_l_buf.width(), self.eye_l_buf.height()))
                if "eye_l_lash" in self.layers:
                    self._draw_sprite(p, self.layers["eye_l_lash"])
                p.restore()

            if self.eye_r_buf is not None and "eye_r_white" in self.layers and "eye_r_pupil" in self.layers:
                self._render_clipped_eye(
                    self.eye_r_buf, self.eye_r_rect,
                    self.layers["eye_r_white"], self.layers["eye_r_pupil"], gaze_x, gaze_y,
                )
                erx, ery = pk.eye_r_pivot
                p.save()
                p.translate(erx, ery + (1.0 - self.blink_open) * 14.0)
                p.scale(1.0, self.blink_open)
                p.translate(-erx, -ery)
                p.drawImage(self.eye_r_rect, self.eye_r_buf, QRectF(0, 0, self.eye_r_buf.width(), self.eye_r_buf.height()))
                if "eye_r_lash" in self.layers:
                    self._draw_sprite(p, self.layers["eye_r_lash"])
                p.restore()

            # Default brows & mouth (fade out cleanly when overlay expression draws its own)
            brow_op = 1.0 if expr is None else clamp(1.0 - ea * 1.2, 0.0, 1.0)
            if brow_op > 0.01:
                if "brow_l" in self.layers:
                    self._draw_pivoted(p, self.layers["brow_l"], *pk.brow_l_pivot, opacity=brow_op)
                if "brow_r" in self.layers:
                    self._draw_pivoted(p, self.layers["brow_r"], *pk.brow_r_pivot, opacity=brow_op)

            mouth_op = 1.0 if expr is None else clamp(1.0 - ea * 1.3, 0.0, 1.0)
            if mouth_op > 0.01 and "mouth_smile" in self.layers:
                mouth_sy = 1.0 + self.kb_press_val * 0.08
                self._draw_pivoted(p, self.layers["mouth_smile"], *pk.mouth_pivot, sy=mouth_sy, opacity=mouth_op)
        else:
            # Blink-masked full-eye replacement expressions
            expr_open = self.blink_open if expr == "teary" else max(0.25, self.blink_open)
            p.save()
            p.translate(hpx, hpy - 18.0 + (1.0 - expr_open) * 10.0)
            p.scale(1.0, expr_open)
            p.translate(-hpx, -(hpy - 18.0))
            face_key = ex_spec["files"].get("face_file")
            if expr == "sleepy":
                if face_key and face_key in self.layers:
                    self._draw_pivoted(p, self.layers[face_key], hpx, hpy, opacity=1.0)
                bub_key = ex_spec["files"].get("bubble_file")
                if bub_key and bub_key in self.layers:
                    bub_wave = 0.5 + 0.5 * math.sin(t * 2.1 - 0.6)
                    bub_s = 0.72 + 0.46 * bub_wave
                    self._draw_pivoted(
                        p, self.layers[bub_key], *pk.sleepy_bubble_pivot,
                        sx=bub_s, sy=bub_s * (1.0 + math.sin(t * 4.2) * 0.03),
                        rot=math.sin(t * 2.1) * 4.0, opacity=1.0,
                    )
            elif expr == "cry":
                if face_key and face_key in self.layers:
                    cry_sy = 1.0 + math.sin(t * 11.5) * 0.024
                    cry_dy = math.sin(t * 11.5) * 2.2
                    self._draw_pivoted(p, self.layers[face_key], hpx, hpy - 20.0, dy=cry_dy, sy=cry_sy, opacity=1.0)
            elif expr == "teary":
                if face_key and face_key in self.layers:
                    self._draw_pivoted(p, self.layers[face_key], hpx, hpy, dx=gaze_x * 0.25, dy=gaze_y * 0.25, opacity=1.0)
            else:
                if face_key and face_key in self.layers:
                    self._draw_pivoted(p, self.layers[face_key], hpx, hpy, opacity=1.0)
            p.restore()

        # Front bangs
        if "hair_front" in self.layers:
            self._draw_sprite(p, self.layers["hair_front"])

        # Optional Head Accessory (sunglasses / hat / ears)
        if "head_accessory" in self.layers:
            self._draw_pivoted(
                p, self.layers["head_accessory"], *pk.accessory_pivot,
                dy=-abs(self.head_bob_spring.pos) * 0.18,
                rot=self.glasses_spring.pos * 0.45,
            )

        # Optional Top-layer FX above bangs (e.g. hongwen '#' vein + steam, or cry waterfall tears!)
        if ex_spec and ea > 0.01:
            fx_key = ex_spec["files"].get("fx_file")
            if fx_key and fx_key in self.layers:
                if expr == "cry":
                    cry_sy = 1.0 + math.sin(t * 11.5) * 0.024
                    cry_dy = math.sin(t * 11.5) * 2.2
                    self._draw_pivoted(p, self.layers[fx_key], hpx, hpy - 20.0, dy=cry_dy, sy=cry_sy, opacity=1.0)
                else:
                    fx_pulse = 1.0 + math.sin(t * 2.6) * 0.035
                    fx_bob = math.sin(t * 2.4) * 2.8
                    self._draw_pivoted(p, self.layers[fx_key], hpx, hpy - 60.0, dy=fx_bob, sx=fx_pulse, sy=fx_pulse, opacity=ea)

        p.restore()  # End Head Group

        # 8. Theme-Colored Key Combo Bubble
        if self.show_key_bubble and self.bubble_alpha > 0.02 and self.active_key_label:
            self._draw_key_bubble(p, self.active_key_label, self.bubble_alpha, self.bubble_scale)

    def _draw_key_bubble(self, p: QPainter, label: str, alpha: float, scale: float):
        pk = self.pack
        if len(label) <= 2:
            font_pt = 54
        elif len(label) <= 5:
            font_pt = 44
        elif len(label) <= 9:
            font_pt = 35
        else:
            font_pt = 28
        font = QFont("Segoe UI", font_pt, QFont.Weight.Bold)
        fm = QFontMetricsF(font)
        text_w = fm.horizontalAdvance(label)
        bw = clamp(text_w + 76.0, 152.0, 420.0)
        bh = 136.0
        bx = min(832.0, 994.0 - bw / 2.0)
        by = 176.0

        p.save()
        p.setOpacity(alpha)
        p.translate(bx, by)
        p.scale(scale, scale)
        p.translate(-bx, -by)

        tail = QPainterPath()
        tail.moveTo(bx - bw / 2 + 28, by + bh / 2 - 14)
        tail.lineTo(bx - bw / 2 - 12, by + bh / 2 + 32)
        tail.lineTo(bx - bw / 2 + 66, by + bh / 2 - 5)
        tail.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pk.bubble_outline)
        p.drawPath(tail)

        p.drawRoundedRect(QRectF(bx - bw / 2 - 7, by - bh / 2 - 7, bw + 14, bh + 14), 38, 38)
        p.setBrush(pk.bubble_ring)
        p.drawRoundedRect(QRectF(bx - bw / 2, by - bh / 2, bw, bh), 31, 31)
        p.setBrush(pk.bubble_bg)
        p.drawRoundedRect(QRectF(bx - bw / 2 + 8, by - bh / 2 + 8, bw - 16, bh - 16), 24, 24)

        tail_in = QPainterPath()
        tail_in.moveTo(bx - bw / 2 + 32, by + bh / 2 - 16)
        tail_in.lineTo(bx - bw / 2 + 1, by + bh / 2 + 20)
        tail_in.lineTo(bx - bw / 2 + 58, by + bh / 2 - 12)
        tail_in.closeSubpath()
        p.drawPath(tail_in)

        p.setFont(font)
        p.setPen(QPen(pk.bubble_text))
        p.drawText(QRectF(bx - bw / 2, by - bh / 2, bw, bh), Qt.AlignmentFlag.AlignCenter, label)
        p.restore()


# ---------------------------------------------------------------------------
# QA 3x3 Microscope Inspection Sheet (400% Elbow + Keys + Expressions!)
# ---------------------------------------------------------------------------
def render_qa_sheet(win: GenericPetWindow, out_path: str):
    tile = 340
    sheet = QImage(tile * 3, tile * 3, QImage.Format.Format_ARGB32_Premultiplied)
    sheet.fill(QColor(22, 24, 30, 255))
    sp = QPainter(sheet)
    sp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    sp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    win._rebuild_mipmaps(1024)
    full = QImage(1024, 1024, QImage.Format.Format_ARGB32_Premultiplied)
    by_lbl = {lbl: pos for _vk, (lbl, pos) in win.pack.key_map.items()}
    lsx, lsy = win.pack.l_shoulder
    rsx, rsy = win.pack.r_shoulder
    l_crop = (int(clamp(lsx - 120, 0, 824)), int(clamp(lsy - 40, 0, 824)), 200, 200)
    r_crop = (int(clamp(rsx - 80, 0, 824)), int(clamp(rsy - 40, 0, 824)), 200, 200)
    ex_ids = [ex["id"] for ex in win.pack.expressions[:3]]
    while len(ex_ids) < 3:
        ex_ids.append(None)

    # (caption, mx, my, expr, key_lbl, ext, press, crop_rect_or_None)
    scenarios = [
        ("1. 默认待机 (Idle)",         0.0,  0.0, None,       None, False, 0.0, None),
        ("2. 400% 左肘甩鼠最左",      -1.0,  0.0, None,       None, True,  0.0, l_crop),
        ("3. 400% 左肘甩鼠最右",       1.0,  0.0, None,       None, True,  0.0, l_crop),
        ("4. 400% 右肘按 A",           0.0,  0.0, None,       "A",  True,  1.0, r_crop),
        ("5. 400% 右肘按 G",           0.0,  0.0, None,       "G",  True,  1.0, r_crop),
        ("6. 按键 1 + 光晕气泡",       0.2, -0.1, None,       "1",  True,  1.0, None),
        (f"7. 表情 ({ex_ids[0]})",     0.3,  0.1, ex_ids[0],  None, True,  0.0, None),
        (f"8. 表情 ({ex_ids[1]})",    -0.3,  0.1, ex_ids[1],  None, True,  0.0, None),
        (f"9. 表情 ({ex_ids[2]})",     0.0,  0.0, ex_ids[2],  None, True,  0.0, None),
    ]
    font = QFont("Microsoft YaHei UI", 12, QFont.Weight.Bold)
    prx, pry = win.pack.r_paw_rest
    for idx, (caption, cx, cy, expr, kname, ext, press, crop_rect) in enumerate(scenarios):
        win.cur_x = cx
        win.cur_y = cy
        win.head_x_spring.pos = cx
        win.head_y_spring.pos = cy
        win.active_expr = expr
        win.expr_alpha = 1.0 if expr else 0.0
        win.kb_arm_extended = ext
        win.kb_press_val = press
        if kname and kname in by_lbl:
            kx, ky = by_lbl[kname]
            win.active_key_pos = (float(kx), float(ky))
            win.active_key_label = kname
            win.bubble_alpha = 1.0 if crop_rect is None else 0.0
            win.bubble_scale = 1.0
            win.kb_cur_dx = clamp((kx - prx) * 0.34, -30.0, 30.0)
            win.kb_cur_dy = clamp((ky - pry) * 0.30 + 6.0, -16.0, 22.0)
        else:
            win.active_key_label = ""
            win.bubble_alpha = 0.0
            win.kb_cur_dx = 0.0
            win.kb_cur_dy = -5.0 if ext else 0.0

        full.fill(Qt.GlobalColor.transparent)
        bp = QPainter(full)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        win.render_scene(bp)
        bp.end()

        src_img = full.copy(*crop_rect) if crop_rect is not None else full
        col, row = idx % 3, idx // 3
        x0, y0 = col * tile, row * tile
        sp.drawImage(QRectF(x0, y0, tile, tile), src_img)
        sp.setBrush(Qt.BrushStyle.NoBrush)
        sp.setPen(QPen(QColor(80, 86, 100), 1))
        sp.drawRect(x0, y0, tile, tile)
        sp.setPen(Qt.PenStyle.NoPen)
        sp.setBrush(QColor(0, 0, 0, 175))
        sp.drawRoundedRect(QRectF(x0 + 8, y0 + 8, 220, 26), 8, 8)
        sp.setFont(font)
        sp.setPen(QColor(180, 235, 255))
        sp.drawText(QRectF(x0 + 16, y0 + 8, 208, 26), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, caption)

    sp.end()
    sheet.save(out_path)
    print("QA_SHEET_OK:", out_path)


def acquire_single_instance_mutex():
    """Prevent accidental overlapping desktop pet instances via Windows Named Mutex."""
    try:
        handle = kernel32.CreateMutexW(None, False, "Local\\StrinovaPet_Engine_SingleInstance_Mutex")
        err = ctypes.GetLastError()
        ERROR_ALREADY_EXISTS = 183
        if err == ERROR_ALREADY_EXISTS:
            if handle:
                kernel32.CloseHandle(handle)
            return None
        return handle
    except Exception:
        return True


def main():
    args = sys.argv[1:]
    char_id = None
    qa_out = None
    test_render = "--test-render" in args
    allow_multi = "--allow-multi" in args
    for i, a in enumerate(args):
        if a == "--character" and i + 1 < len(args):
            char_id = args[i + 1]
        elif a == "--qa-sheet" and i + 1 < len(args):
            qa_out = args[i + 1]

    headless = test_render or (qa_out is not None)
    mutex_handle = None
    if not headless and not allow_multi:
        mutex_handle = acquire_single_instance_mutex()
        if mutex_handle is None:
            app_msg = QApplication(sys.argv)
            QMessageBox.information(
                None, "桌宠已在运行中",
                "桌面上已经有一只 StrinovaPet 桌宠在运行啦！\n请查看屏幕右下角系统托盘图标（避免重复运行两只重叠）。"
            )
            sys.exit(0)

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    win = GenericPetWindow(initial_char_id=char_id, headless=headless)

    if qa_out:
        render_qa_sheet(win, qa_out)
        sys.exit(0)
    if test_render:
        out = os.path.join(APP_DIR, "pet_test_render.png")
        render_qa_sheet(win, out)
        sys.exit(0)

    app.aboutToQuit.connect(win.raw_listener.stop)
    win.show()
    rc = app.exec()
    if isinstance(mutex_handle, int) and mutex_handle:
        try:
            kernel32.CloseHandle(mutex_handle)
        except Exception:
            pass
    sys.exit(rc)


if __name__ == "__main__":
    main()
