import os
import sys
import math
import time
import random
import ctypes
import threading
from ctypes import wintypes

from PyQt6.QtCore import Qt, QTimer, QPoint, QPointF, QRectF
from PyQt6.QtGui import (
    QPixmap, QImage, QBitmap, QRegion, QPainter, QColor, QPen, QBrush, QFont, QFontMetricsF,
    QPainterPath, QAction, QIcon, QTransform
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QMenu, QSystemTrayIcon
)

# ---------------------------------------------------------------------------
# Paths & Constants (supports both source .py and PyInstaller frozen .exe!)
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LAYERS_DIR = os.path.join(BASE_DIR, "layers_clean")
EXPR_DIR = os.path.join(BASE_DIR, "expressions")
_ICON_CANDIDATES = [
    os.path.join(BASE_DIR, "cielle_icon.ico"),
    os.path.join(BASE_DIR, "cover.png"),
    os.path.join(BASE_DIR, "BongoCat_Pack", "img", "standard", "resources", "cover.png"),
]
COVER_PATH = next((p for p in _ICON_CANDIDATES if os.path.exists(p)), _ICON_CANDIDATES[-1])

CANVAS_SIZE = 1024.0

# Win32 API for global keyboard & mouse state + Raw Input (works inside FPS games!)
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


CURSOR_SHOWING = 0x00000001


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


def is_cursor_visible() -> bool:
    ci = CURSORINFO()
    ci.cbSize = ctypes.sizeof(CURSORINFO)
    if user32.GetCursorInfo(ctypes.byref(ci)):
        return bool(ci.flags & CURSOR_SHOWING)
    return True


class RawInputListener:
    """
    Dedicated pure-Win32 HWND_MESSAGE thread listening to RIDEV_INPUTSINK Raw Input
    for both Mouse (relative FPS aiming deltas + clicks) and Keyboard (hardware key down/up).
    Uses a pre-allocated buffer (zero per-packet heap allocs) and defers cursor-lock
    detection to the 60Hz main loop so 1000Hz+ gaming mice never cause jitter or GIL contention.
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
        self.down_vks = {}  # vk -> last_down_perf_counter

    def start(self):
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="CielleRawInput", daemon=True)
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
            cls_name = f"CielleRawInputSink_{os.getpid()}_{id(self)}"
            self._wndproc_ref = WNDPROC(self._wndproc)
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = self._wndproc_ref
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassExW(ctypes.byref(wc))

            hwnd_message = ctypes.c_void_p(-3)
            hwnd = user32.CreateWindowExW(
                0, cls_name, "CielleRawInputSink", 0,
                0, 0, 0, 0,
                hwnd_message, None, hinst, None,
            )
            self._hwnd = hwnd
            if hwnd:
                devices = (RAWINPUTDEVICE * 2)(
                    RAWINPUTDEVICE(0x01, 0x02, RIDEV_INPUTSINK, hwnd),  # Mouse
                    RAWINPUTDEVICE(0x01, 0x06, RIDEV_INPUTSINK, hwnd),  # Keyboard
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

        # Detect FPS cursor-lock mode cleanly once per frame (never false-triggers on desktop!)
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


# Virtual-Key -> (Display Label, Keyboard target (x, y) on 1024x1024 canvas)
KEY_MAP = {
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
# Also track remaining letters A-Z & digits 0-9 generically
for vk in range(0x41, 0x5B):
    if vk not in KEY_MAP:
        ch = chr(vk)
        KEY_MAP[vk] = (ch, (540 + ((vk * 37) % 120) - 60, 885 + ((vk * 19) % 45) - 20))
for vk in range(0x30, 0x3A):
    if vk not in KEY_MAP:
        KEY_MAP[vk] = (chr(vk), (520, 940))


def is_vk_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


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
    """Simple critically/under-damped spring for juicy Live2D-style physics."""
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


class CiellePetWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("卡拉彼丘 · 夏日柠檬汐 键盘桌宠")
        self.always_on_top = True
        self.click_through = False
        self.lock_position = False
        self.show_key_bubble = True
        self.auto_idle_sleepy = True
        self.auto_random_expr = True
        self.auto_hongwen_enabled = True
        self.showcase_5s_cycle = False  # Off by default for daily use; toggle in right-click menu for showcase recordings

        # Manual expression lock: None | 'sleepy' | 'blush' | 'teary' | 'cry' | 'hongwen'
        self.manual_expr = None

        # Window size & drag state
        self.pet_size = 340
        self.dragging = False
        self.drag_offset = QPoint()

        # Mouse & Raw Input listener state (seed with real cursor pos for zero startup snap)
        self.cur_x, self.cur_y = get_cursor_norm()
        self.mouse_l_val = 0.0
        self.mouse_r_val = 0.0
        self.raw_listener = RawInputListener(KEY_MAP)
        if "--test-render" not in sys.argv:
            self.raw_listener.start()

        self._apply_window_flags(show_now=False)

        # Load pre-aligned RGBA layers (tight-cropped in RAM for ultra-low memory & fast 60FPS rendering!)
        self.raw_layers = {}   # name -> (cropped_QImage, QRectF in 1024 canvas space)
        self.layers = {}       # name -> (mipmapped_QPixmap, QRectF in 1024 canvas space)
        self._cached_render_res = 0
        self.eye_l_buf = None
        self.eye_r_buf = None
        self.eye_l_rect = QRectF()
        self.eye_r_rect = QRectF()
        self.ss_buf = None
        self._load_layers()

        # Animation state
        self.start_time = time.perf_counter()
        self.last_time = self.start_time

        # Head & physics springs
        self.head_x_spring = Spring1D(stiffness=95.0, damping=12.0)
        self.head_y_spring = Spring1D(stiffness=95.0, damping=12.0)
        self.head_x_spring.pos = self.cur_x
        self.head_y_spring.pos = self.cur_y
        self.head_bob_spring = Spring1D(stiffness=210.0, damping=13.0)
        self.twintail_l_spring = Spring1D(stiffness=68.0, damping=5.8)
        self.twintail_r_spring = Spring1D(stiffness=64.0, damping=5.5)
        self.glasses_spring = Spring1D(stiffness=150.0, damping=10.5)

        # Keyboard tapping state
        self.prev_down_vks = set()
        self.key_press_order = {}  # vk -> press timestamp for consistent combo ordering
        self.active_key_label = ""
        self.active_key_pos = (594.0, 915.0)
        self.kb_press_val = 0.0
        self.kb_target_dx = 0.0
        self.kb_target_dy = 0.0
        self.kb_cur_dx = 0.0
        self.kb_cur_dy = 0.0
        self.bubble_alpha = 0.0
        self.bubble_scale = 0.7
        self.last_key_time = -10.0

        # Blinking state
        self.blink_open = 1.0
        self.next_blink_time = self.start_time + random.uniform(2.0, 4.5)
        self.blink_phase = 0.0  # >0 while blinking

        # Expression & activity state (with smooth Blink-Masked Transitions!)
        self.happy_alpha = 0.0
        self.active_expr = None        # currently displayed expression
        self.pending_expr = None       # target expression waiting for blink-peak swap
        self.in_blink_swap = False     # True during blink-masked eye-shape transition
        self.expr_alpha = 0.0          # smooth fade for shared-eye overlays (wink/blush/hongwen)
        self.wink_r_close = 0.0        # 0..1 smooth right-eye close for Wink
        self.last_activity_time = self.start_time
        self.heat = 0.0
        self.hongwen_duration = 0.0
        self.hongwen_cooldown_until = 0.0

        # Weighted auto expression scheduler:
        # 50% starry eyes (8s), 10% each for sleepy/blush/teary/cry/hongwen (6s)
        self.random_expr_name = None
        self.random_expr_until = self.start_time + 8.0

        # Global hotkey edge detector
        self._prev_hotkeys = {}

        # Position at bottom-right of primary screen
        self.reset_geometry()

        # System tray icon (essential so user can always toggle click-through off!)
        self._setup_tray()

        # 60 FPS animation loop (PreciseTimer prevents Windows coarse-timer stutter right after startup!)
        self.last_time = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def _load_layers(self):
        # Load only actively rendered layers, tight-cropped to their non-transparent bounding boxes
        names = [
            "01_hair_back", "04_body",
            "05_desk_kb", "06_mouse", "07_arm_mouse", "08_arm_kb",
            "09_sleeves_front", "10_face", "11_eye_l_white", "12_eye_r_white",
            "13_eye_l_pupil", "14_eye_r_pupil", "15_eye_l_lash", "16_eye_r_lash",
            "17_brow_l", "18_brow_r", "20_mouth_smile",
            "23_hair_front", "24_lemon_sunglasses",
        ]
        for n in names:
            short = n.split("_", 1)[1]
            path = os.path.join(LAYERS_DIR, f"{n}.png")
            img = QImage(path)
            if img.isNull():
                raise FileNotFoundError(f"Failed to load layer: {path}")
            # Convert to premultiplied ARGB32 for artifact-free alpha compositing on dark backgrounds
            img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            if short == "arm_kb":
                # Trim the excessive upper-arm stub above y=725 so right arm never pokes above shoulder
                pt = QPainter(img)
                pt.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                pt.fillRect(0, 0, 1024, 725, Qt.GlobalColor.transparent)
                pt.end()
            self.raw_layers[short] = crop_alpha_image(img)
        expr_files = [
            "expr_cry", "expr_blush_parts", "expr_teary",
            "expr_sleepy_face", "expr_sleepy_bubble",
            "expr_hongwen_parts", "expr_hongwen_fx",
        ]
        for ef in expr_files:
            ep = os.path.join(EXPR_DIR, f"{ef}.png")
            if os.path.exists(ep):
                eimg = QImage(ep)
                if not eimg.isNull():
                    eimg = eimg.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                    self.raw_layers[ef] = crop_alpha_image(eimg)
        self._rebuild_mipmaps(510)

    def _rebuild_mipmaps(self, render_res: int):
        """
        Pre-scale each tight-cropped layer with high-quality SmoothTransformation to match render_res,
        keeping outlines razor-smooth while slashing RAM (~70% less) and pixel fill (~5x faster)!
        """
        render_res = int(clamp(render_res, 240, 1024))
        if abs(render_res - self._cached_render_res) < 24 and self.layers and self.ss_buf is not None:
            return
        self._cached_render_res = render_res
        scale = render_res / CANVAS_SIZE
        for short, (img, rect) in self.raw_layers.items():
            if render_res < 1024:
                tw = max(1, int(round(rect.width() * scale)))
                th = max(1, int(round(rect.height() * scale)))
                scaled = img.scaled(
                    tw, th,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self.layers[short] = (QPixmap.fromImage(scaled), rect)
            else:
                self.layers[short] = (QPixmap.fromImage(img), rect)
        # Tiny eye-only offscreen buffers (~100x100 instead of full canvas!)
        self.eye_l_rect = self.layers["eye_l_white"][1]
        self.eye_r_rect = self.layers["eye_r_white"][1]
        el_w = max(4, int(math.ceil(self.eye_l_rect.width() * scale)))
        el_h = max(4, int(math.ceil(self.eye_l_rect.height() * scale)))
        er_w = max(4, int(math.ceil(self.eye_r_rect.width() * scale)))
        er_h = max(4, int(math.ceil(self.eye_r_rect.height() * scale)))
        self.eye_l_buf = QImage(el_w, el_h, QImage.Format.Format_ARGB32_Premultiplied)
        self.eye_r_buf = QImage(er_w, er_h, QImage.Format.Format_ARGB32_Premultiplied)
        self.ss_buf = QImage(render_res, render_res, QImage.Format.Format_ARGB32_Premultiplied)

    def _apply_window_flags(self, show_now=True):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
        )
        if self.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if self.click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        if show_now:
            self.show()

    def reset_geometry(self):
        self.pet_size = 340
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = geo.right() - self.pet_size - 24
            y = geo.bottom() - self.pet_size - 16
            self.setGeometry(x, y, self.pet_size, self.pet_size)
        else:
            self.resize(self.pet_size, self.pet_size)

    def _setup_tray(self):
        icon = QIcon(COVER_PATH) if os.path.exists(COVER_PATH) else QIcon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("卡拉彼丘 · 夏日柠檬汐 键盘桌宠 (右键菜单 / Ctrl+Alt+P 穿透)")
        self.tray.setContextMenu(self._build_menu())
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.toggle_click_through(False)
            self.raise_()

    def _build_menu(self) -> QMenu:
        menu = QMenu(self)

        act_ct = QAction("🖱️ 鼠标穿透 (Ctrl+Alt+P)", self, checkable=True)
        act_ct.setChecked(self.click_through)
        act_ct.triggered.connect(lambda checked: self.toggle_click_through(checked))
        menu.addAction(act_ct)

        act_lock = QAction("🔒 锁定位置（防误拖）", self, checkable=True)
        act_lock.setChecked(self.lock_position)
        act_lock.triggered.connect(lambda c: setattr(self, "lock_position", c))
        menu.addAction(act_lock)

        act_top = QAction("📌 始终置顶", self, checkable=True)
        act_top.setChecked(self.always_on_top)
        act_top.triggered.connect(self.toggle_always_on_top)
        menu.addAction(act_top)

        act_bub = QAction("💬 显示按键气泡", self, checkable=True)
        act_bub.setChecked(self.show_key_bubble)
        act_bub.triggered.connect(lambda c: setattr(self, "show_key_bubble", c))
        menu.addAction(act_bub)

        act_show = QAction("🔁 每 5 秒轮流切换所有表情（预览模式）", self, checkable=True)
        act_show.setChecked(self.showcase_5s_cycle)
        act_show.triggered.connect(lambda c: setattr(self, "showcase_5s_cycle", c))
        menu.addAction(act_show)

        act_idle = QAction("😴 挂机 45 秒自动打瞌睡吹泡", self, checkable=True)
        act_idle.setChecked(self.auto_idle_sleepy)
        act_idle.triggered.connect(lambda c: setattr(self, "auto_idle_sleepy", c))
        menu.addAction(act_idle)

        act_rand = QAction("🎲 自动随机表情 (50%星星眼8s / 5表情各10%·6s)", self, checkable=True)
        act_rand.setChecked(self.auto_random_expr)
        act_rand.triggered.connect(lambda c: setattr(self, "auto_random_expr", c))
        menu.addAction(act_rand)

        act_hw = QAction("🔥 狂敲键盘自动气鼓鼓红温", self, checkable=True)
        act_hw.setChecked(self.auto_hongwen_enabled)
        act_hw.triggered.connect(lambda c: setattr(self, "auto_hongwen_enabled", c))
        menu.addAction(act_hw)

        menu.addSeparator()

        for label, key in [
            ("✨ 自动默认星星眼 (Ctrl+Alt+0)", None),
            ("😴 困困打瞌睡 + 呼吸鼻涕泡 (Ctrl+Alt+1)", "sleepy"),
            ("😳 害羞斜眼脸红 (Ctrl+Alt+2)", "blush"),
            ("🥺 水汪汪委屈含泪 (Ctrl+Alt+3)", "teary"),
            ("😭 > < 瀑布大哭 (Ctrl+Alt+4)", "cry"),
            ("🔥 气鼓鼓红温冒热气 (Ctrl+Alt+5)", "hongwen"),
        ]:
            act = QAction(label, self, checkable=True)
            act.setChecked(self.manual_expr == key)
            act.triggered.connect(lambda _c, k=key: self.set_manual_expr(k))
            menu.addAction(act)

        menu.addSeparator()

        act_reset = QAction("📐 重置位置与大小", self)
        act_reset.triggered.connect(self.reset_geometry)
        menu.addAction(act_reset)

        act_quit = QAction("❌ 退出汐汐桌宠", self)
        act_quit.triggered.connect(QApplication.instance().quit)
        menu.addAction(act_quit)

        return menu

    def toggle_click_through(self, enabled: bool):
        self.click_through = enabled
        self._apply_window_flags()
        self.tray.setContextMenu(self._build_menu())

    def toggle_always_on_top(self, enabled: bool):
        self.always_on_top = enabled
        self._apply_window_flags()
        self.tray.setContextMenu(self._build_menu())

    def set_manual_expr(self, expr):
        self.manual_expr = expr
        self.tray.setContextMenu(self._build_menu())

    # -----------------------------------------------------------------------
    # Mouse drag / wheel zoom / context menu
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
            self.dragging = False
            event.accept()

    def wheelEvent(self, event):
        # Require Ctrl + Wheel so normal scrolling in games/apps never resizes Cielle!
        if not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            event.ignore()
            return
        delta = event.angleDelta().y()
        step = 24 if delta > 0 else -24
        new_size = int(clamp(self.pet_size + step, 180, 680))
        if new_size != self.pet_size:
            old_geo = self.geometry()
            # Keep bottom-right anchor steady while resizing
            new_x = old_geo.right() - new_size + 1
            new_y = old_geo.bottom() - new_size + 1
            self.pet_size = new_size
            self.setGeometry(new_x, new_y, self.pet_size, self.pet_size)
        event.accept()

    # -----------------------------------------------------------------------
    # Global Hotkey Polling (Ctrl+Alt+P / 0 / 1 / 2 / 3)
    # -----------------------------------------------------------------------
    def _poll_hotkeys(self):
        ctrl = is_vk_down(0x11)
        alt = is_vk_down(0x12)
        if not (ctrl and alt):
            self._prev_hotkeys.clear()
            return
        combos = {
            0x50: lambda: self.toggle_click_through(not self.click_through),  # P
            0x30: lambda: self.set_manual_expr(None),       # 0
            0x31: lambda: self.set_manual_expr("sleepy"),   # 1
            0x32: lambda: self.set_manual_expr("blush"),    # 2
            0x33: lambda: self.set_manual_expr("teary"),    # 3
            0x34: lambda: self.set_manual_expr("cry"),      # 4
            0x35: lambda: self.set_manual_expr("hongwen"),  # 5
        }
        for vk, cb in combos.items():
            down = is_vk_down(vk)
            if down and not self._prev_hotkeys.get(vk, False):
                cb()
            self._prev_hotkeys[vk] = down

    # -----------------------------------------------------------------------
    # 60 FPS Physics & Input Update
    # -----------------------------------------------------------------------
    def _tick(self):
        now = time.perf_counter()
        dt = clamp(now - self.last_time, 0.001, 0.05)
        self.last_time = now

        self._poll_hotkeys()

        # 1. Global mouse cursor & button state (Hybrid: Absolute desktop + FPS Raw Input delta when cursor is locked!)
        rel_active, rel_x, rel_y, abs_nx, abs_ny, raw_ml, raw_mr, raw_vks = self.raw_listener.snapshot_and_decay(now, dt)
        if rel_active:
            # In FPS camera-locked mode: drive hand & eyes from Raw Input aiming deltas with gentle recentering!
            nx, ny = rel_x, rel_y
        else:
            nx, ny = abs_nx, abs_ny

        prev_cx, prev_cy = self.cur_x, self.cur_y
        self.cur_x = lerp(self.cur_x, nx, min(1.0, dt * 18.0))
        self.cur_y = lerp(self.cur_y, ny, min(1.0, dt * 18.0))
        mouse_vx = (self.cur_x - prev_cx) / dt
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

        # 2. Global keyboard state (merge Win32 Raw Input + GetAsyncKeyState for maximum game compatibility!)
        down_vks = set(raw_vks)
        newest_vk = None
        for vk in KEY_MAP:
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

        if newest_vk is not None:
            _label, (kx, ky) = KEY_MAP[newest_vk]
            self.active_key_pos = (float(kx), float(ky))
            self.last_key_time = now
            self.bubble_scale = 0.72
            # Playful head bob impulse + activity & heat buildup
            self.last_activity_time = now
            self.heat = min(1.5, self.heat + 0.12)
            self.head_bob_spring.vel += random.choice([-1.0, 1.0]) * 18.0
            self.twintail_l_spring.vel += random.uniform(-10.0, 10.0)

        any_key_down = len(down_vks) > 0
        if any_key_down:
            # Build combo label like "Alt+W", "Shift+W+D", "Ctrl+Alt+P" (modifiers first, then press order)
            mod_rank = {0x11: 0, 0x12: 1, 0x10: 2}
            ordered_vks = sorted(
                down_vks,
                key=lambda v: (0 if v in mod_rank else 1, mod_rank.get(v, 99), self.key_press_order.get(v, 0.0), KEY_MAP[v][0]),
            )
            labels = [KEY_MAP[v][0] for v in ordered_vks[:4]]
            self.active_key_label = "+".join(labels)
            if newest_vk is None and down_vks != self.prev_down_vks:
                # Move paw smoothly toward the most recently pressed remaining key
                last_vk = ordered_vks[-1]
                self.active_key_pos = (float(KEY_MAP[last_vk][1][0]), float(KEY_MAP[last_vk][1][1]))
            kx, ky = self.active_key_pos
            # Compute gentle tapping offset toward keycap (resting paw tip ~602, 882)
            self.kb_target_dx = clamp((kx - 602.0) * 0.42, -38.0, 38.0)
            self.kb_target_dy = clamp((ky - 882.0) * 0.35 + 11.0, -14.0, 26.0)
            self.kb_press_val = lerp(self.kb_press_val, 1.0, min(1.0, dt * 36.0))
        else:
            self.kb_target_dx = 0.0
            self.kb_target_dy = 0.0
            self.kb_press_val = lerp(self.kb_press_val, 0.0, min(1.0, dt * 18.0))

        self.prev_down_vks = down_vks

        self.kb_cur_dx = lerp(self.kb_cur_dx, self.kb_target_dx, min(1.0, dt * 30.0))
        self.kb_cur_dy = lerp(self.kb_cur_dy, self.kb_target_dy, min(1.0, dt * 30.0))

        # Bubble fade & pop spring
        if any_key_down or (now - self.last_key_time) < 0.42:
            self.bubble_alpha = lerp(self.bubble_alpha, 1.0, min(1.0, dt * 24.0))
            self.bubble_scale = lerp(self.bubble_scale, 1.0, min(1.0, dt * 22.0))
        else:
            self.bubble_alpha = lerp(self.bubble_alpha, 0.0, min(1.0, dt * 10.0))

        # 3. Springs: head, twin-tails, sunglasses
        self.head_x_spring.step(self.cur_x, dt)
        self.head_y_spring.step(self.cur_y, dt)
        self.head_bob_spring.step(0.0, dt)

        # Twin-tails respond to head tilt + cursor whip + subtle idle breeze
        t = now - self.start_time
        breeze = math.sin(t * 1.7) * 1.4
        tt_target = -self.head_x_spring.pos * 7.5 - clamp(mouse_vx * 2.2, -16.0, 16.0) + breeze
        self.twintail_l_spring.step(tt_target, dt)
        self.twintail_r_spring.step(tt_target * 0.92 + math.cos(t * 1.5) * 1.1, dt)
        self.glasses_spring.step(self.head_x_spring.pos * 2.5 + self.head_bob_spring.pos * 0.3, dt)

        # 4. Natural blinking + Blink-Masked Expression Swap (zero double-eye ghosting!)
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
                self.blink_open = abs(math.cos(self.blink_phase * math.pi))
                self.blink_open = max(0.04, self.blink_open)

        # 5. Expression state machine (wink removed; natural blink-masked swap for sleepy/teary/cry!)
        # Track continuous hongwen duration: after 20s nonstop, enforce a 30s cooldown before re-entering hongwen
        if self.manual_expr is None and not self.showcase_5s_cycle and self.active_expr == "hongwen":
            self.hongwen_duration += dt
            if self.hongwen_duration >= 20.0:
                self.hongwen_cooldown_until = now + 30.0
                self.hongwen_duration = 0.0
                self.heat = 0.0
                if self.random_expr_name == "hongwen":
                    self.random_expr_name = None
                    self.random_expr_until = now + 8.0
        else:
            self.hongwen_duration = 0.0

        hongwen_on_cooldown = now < self.hongwen_cooldown_until
        if hongwen_on_cooldown:
            self.heat = 0.0
        else:
            self.heat = max(0.0, self.heat - dt * 0.22)

        idle_sec = now - self.last_activity_time
        t_elapsed = now - self.start_time

        desired_expr = None
        if self.manual_expr is not None:
            desired_expr = self.manual_expr
        elif self.showcase_5s_cycle:
            cycle_list = [None, "blush", "hongwen", "teary", "cry", "sleepy"]
            desired_expr = cycle_list[int(t_elapsed // 5.0) % len(cycle_list)]
        elif self.auto_hongwen_enabled and (not hongwen_on_cooldown) and self.heat > 0.72:
            desired_expr = "hongwen"
        elif self.auto_idle_sleepy and idle_sec >= 45.0:
            desired_expr = "sleepy"
        elif self.auto_random_expr:
            if now >= self.random_expr_until:
                r = random.random()
                if r < 0.50:
                    self.random_expr_name = None
                    self.random_expr_until = now + 8.0
                elif r < 0.60:
                    self.random_expr_name = "sleepy"
                    self.random_expr_until = now + 6.0
                elif r < 0.70:
                    self.random_expr_name = "blush"
                    self.random_expr_until = now + 6.0
                elif r < 0.80:
                    self.random_expr_name = "teary"
                    self.random_expr_until = now + 6.0
                elif r < 0.90:
                    self.random_expr_name = "cry"
                    self.random_expr_until = now + 6.0
                else:
                    if hongwen_on_cooldown:
                        self.random_expr_name = None
                        self.random_expr_until = now + 8.0
                    else:
                        self.random_expr_name = "hongwen"
                        self.random_expr_until = now + 6.0
            desired_expr = None if (hongwen_on_cooldown and self.random_expr_name == "hongwen") else self.random_expr_name

        replaced_eye_set = {"sleepy", "teary", "cry"}
        if desired_expr != self.active_expr:
            needs_blink_swap = (desired_expr in replaced_eye_set) or (self.active_expr in replaced_eye_set)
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
        self.wink_r_close = 0.0
        self.happy_alpha = 0.0

        self.update()

    # -----------------------------------------------------------------------
    # Helper: Draw tight-cropped sprite (pixmap, canvas_rect)
    # -----------------------------------------------------------------------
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
    # Main 60 FPS Render Pipeline (1.5x mipmapped supersample -> zero-alloc fast blit!)
    # -----------------------------------------------------------------------
    def paintEvent(self, event):
        dpr = self.devicePixelRatioF()
        phys_size = max(1, int(round(min(self.width(), self.height()) * dpr)))
        # 1.5x mipmapped supersampling + single-pass SmoothPixmapTransform blit:
        # razor-smooth anti-aliased edges with ZERO per-frame QImage.scaled() CPU overhead!
        ss_res = int(clamp(round(phys_size * 1.5), 384, 960))
        self._rebuild_mipmaps(ss_res)

        self.ss_buf.fill(Qt.GlobalColor.transparent)
        bp = QPainter(self.ss_buf)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        bp.scale(ss_res / CANVAS_SIZE, ss_res / CANVAS_SIZE)
        self.render_scene(bp)
        bp.end()

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(QRectF(0, 0, self.width(), self.height()), self.ss_buf)
        p.end()

    def render_scene(self, p: QPainter):
        t = time.perf_counter() - self.start_time

        # Breathing & unified upper-body vitality
        hx = self.head_x_spring.pos
        hy = self.head_y_spring.pos
        ea = self.expr_alpha
        expr = self.active_expr

        # Expression-synced breathing rate & body motion so head + shoulders move together naturally!
        breath_speed = 2.0
        breath_amp = 3.2
        if expr == "hongwen":
            breath_speed = 2.4  # slow huffy puffed breath
            breath_amp = 4.6
        elif expr == "sleepy":
            breath_speed = 1.45  # slow deep drowsy breath
            breath_amp = 4.2

        breath = math.sin(t * breath_speed)
        breath_y = breath * breath_amp
        breath_sy = 1.0 + breath * (0.015 if expr != "hongwen" else 0.026)

        extra_dx = 0.0
        extra_dy = 0.0
        extra_rot = 0.0
        body_extra_dy = 0.0
        body_extra_rot = 0.0
        body_extra_sy = 0.0

        if expr == "sleepy":
            # Gentle drowsy nodding (head + torso gently droop together)
            nod = math.sin(t * 1.45)
            extra_dy += (5.0 + nod * 4.5) * ea
            extra_rot += math.sin(t * 0.9) * 3.2 * ea
            body_extra_dy += (2.5 + nod * 2.0) * ea
            body_extra_rot += math.sin(t * 0.9) * 1.4 * ea
        elif expr == "cry":
            # Soft, slow rhythmic sobbing & gentle sway
            sob = abs(math.sin(t * 1.9))
            sway = math.sin(t * 1.9)
            extra_dx += sway * 1.8 * ea
            extra_dy += (2.0 + sob * 3.2) * ea
            extra_rot += sway * 1.9 * ea
            body_extra_dy += sob * 3.4 * ea
            body_extra_sy += sob * 0.016 * ea
            body_extra_rot += sway * 0.9 * ea
        elif expr == "hongwen":
            # Slow, gentle grumpy huffing rhythm
            huff = math.sin(t * 2.4)
            extra_dx += huff * 1.1 * ea
            extra_dy += -abs(huff) * 1.8 * ea
            extra_rot += huff * 1.4 * ea
            body_extra_dy += -abs(huff) * 2.0 * ea
            body_extra_rot += huff * 0.8 * ea
        elif expr == "wink":
            extra_rot += 4.2 * ea
            body_extra_rot += 1.8 * ea
        elif expr == "blush":
            # Very subtle shy head sway & gentle tilt
            sway = math.sin(t * 1.4)
            extra_dx += sway * 0.9 * ea
            extra_dy += (2.5 + math.sin(t * 2.8) * 0.6) * ea
            extra_rot += (-2.0 + sway * 1.0) * ea
            body_extra_dy += 1.5 * ea
            body_extra_rot += (-0.9 + sway * 0.45) * ea
        elif expr == "teary":
            # Very subtle vulnerable sway & tiny sniffle bob
            sway = math.sin(t * 1.25)
            sniff = abs(math.sin(t * 1.6))
            extra_dx += sway * 0.75 * ea
            extra_dy += (2.5 + sniff * 0.9) * ea
            extra_rot += (-1.8 + sway * 0.85) * ea
            body_extra_dy += (1.5 + sniff * 0.5) * ea
            body_extra_rot += (-0.8 + sway * 0.4) * ea
        else:
            # Default starry eyes: ultra-subtle cheerful idle sway
            sway = math.sin(t * 1.15)
            extra_dx += sway * 0.85
            extra_dy += math.sin(t * 2.3) * 0.65
            extra_rot += sway * 0.95
            body_extra_rot += sway * 0.4

        # Unified torso transform (follows mouse + typing bob + expression so body is ALIVE with head!)
        body_dx = hx * 5.2 + clamp(self.head_bob_spring.pos * 0.12, -2.5, 2.5)
        body_dy = breath_y + body_extra_dy - abs(self.head_bob_spring.pos) * 0.14
        body_rot = hx * 1.8 + clamp(self.head_bob_spring.pos * 0.14, -2.5, 2.5) + body_extra_rot
        body_sy = breath_sy + body_extra_sy

        head_dx = hx * 9.5 + extra_dx
        head_dy = hy * 6.5 + body_dy * 1.12 - abs(self.head_bob_spring.pos) * 0.30 + extra_dy
        head_rot = hx * 4.8 + clamp(self.head_bob_spring.pos * 0.42, -7.0, 7.0) + extra_rot

        # Gaze inside eyes
        gaze_x = clamp(hx * 11.5, -12.0, 12.0)
        gaze_y = clamp(hy * 7.5, -8.0, 8.0)

        # Mouse & Mouse-Hand transform (FULL lively glide across lemon mousepad!)
        mx = clamp(self.cur_x * 22.0, -22.0, 22.0)
        my = clamp(self.cur_y * 14.0, -14.0, 14.0)
        click_press = max(self.mouse_l_val, self.mouse_r_val)
        mouse_squash_y = 1.0 - click_press * 0.07
        mouse_click_dy = click_press * 3.5

        # -------------------------------------------------------------------
        # 1. Back Hair locked 1:1 to the exact Head Group pivot (512, 520)
        #    -> Zero hard cuts, zero double-hair ghosting, smooth unified head bob & tilt!
        # -------------------------------------------------------------------
        self._draw_pivoted(p, self.layers["hair_back"], 512, 520,
                           dx=head_dx, dy=head_dy, rot=head_rot)

        # -------------------------------------------------------------------
        # 2. Upper Body (behind desk — breathes, tilts, shrugs & sways naturally with head!)
        # -------------------------------------------------------------------
        self._draw_pivoted(p, self.layers["body"], 520, 810,
                           dx=body_dx, dy=body_dy, rot=body_rot, sy=body_sy)

        # -------------------------------------------------------------------
        # 3. Desk + Iced Lemon Drink + Lemon Mousepad + WASD Keyboard
        # -------------------------------------------------------------------
        self._draw_sprite(p, self.layers["desk_kb"])

        # Keycap highlight glow when pressing a key!
        if self.kb_press_val > 0.03:
            kx, ky = self.active_key_pos
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 224, 58, int(195 * self.kb_press_val)))
            p.drawEllipse(QPointF(kx, ky), 25.0, 16.0)
            p.setBrush(QColor(255, 248, 160, int(160 * self.kb_press_val)))
            p.drawEllipse(QPointF(kx, ky), 14.0, 9.0)
            p.restore()

        # -------------------------------------------------------------------
        # 4. White Mouse & Viewer-Left Mouse Hand (slides + clicks!)
        # -------------------------------------------------------------------
        self._draw_pivoted(p, self.layers["mouse"], 272, 872,
                           dx=mx, dy=my + mouse_click_dy,
                           sx=1.0 + click_press * 0.03, sy=mouse_squash_y)

        # Left arm: Exact 2-point analytical IK!
        # Shoulder end S0=(394, 752) stays 100% pinned inside the left yellow sleeve (S1 = S0 + body offset),
        # while the hand paw H0=(272, 845) tracks the FULL mouse movement H1 = H0 + (mx, my + click)!
        # Zero gap at the sleeve AND zero lag/slip on the mouse at ANY extreme angle!
        sx0, sy0 = 400.0, 746.0
        hx0, hy0 = 272.0, 845.0
        sx1, sy1 = sx0 + body_dx, sy0 + body_dy
        hx1, hy1 = hx0 + mx, hy0 + my + mouse_click_dy * 0.85

        v0x, v0y = hx0 - sx0, hy0 - sy0
        v1x, v1y = hx1 - sx1, hy1 - sy1
        l0 = math.hypot(v0x, v0y)
        l1 = max(20.0, math.hypot(v1x, v1y))
        a0 = math.degrees(math.atan2(v0y, v0x))
        a1 = math.degrees(math.atan2(v1y, v1x))

        p.save()
        p.translate(sx1, sy1)
        p.rotate(a1)
        p.scale(l1 / l0, 1.04)
        p.rotate(-a0)
        p.translate(-sx0, -sy0)
        self._draw_sprite(p, self.layers["arm_mouse"])
        p.restore()

        # -------------------------------------------------------------------
        # 5. Viewer-Right Keyboard Hand: Exact 2-point analytical IK!
        #    Shoulder socket R_S0=(676, 752) stays 100% pinned inside the right yellow sleeve,
        #    while paw R_H0=(608, 882) taps directly onto each pressed key (zero shoulder/sleeve clipping!)
        # -------------------------------------------------------------------
        rsx0, rsy0 = 676.0, 752.0
        rhx0, rhy0 = 608.0, 882.0
        rsx1, rsy1 = rsx0 + body_dx, rsy0 + body_dy
        rhx1, rhy1 = rhx0 + self.kb_cur_dx, rhy0 + self.kb_cur_dy

        rv0x, rv0y = rhx0 - rsx0, rhy0 - rsy0
        rv1x, rv1y = rhx1 - rsx1, rhy1 - rsy1
        rl0 = math.hypot(rv0x, rv0y)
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

        # -------------------------------------------------------------------
        # 6. Front Ruffled Sleeves (exact same transform as body -> zero gap!)
        # -------------------------------------------------------------------
        self._draw_pivoted(p, self.layers["sleeves_front"], 520, 810,
                           dx=body_dx, dy=body_dy, rot=body_rot, sy=body_sy)

        # -------------------------------------------------------------------
        # 7. Head Group (Face -> Clipped Eyes / Happy Eyes -> Mouth -> Blush -> Hongwen -> Front Hair -> Lemon Sunglasses)
        # -------------------------------------------------------------------
        p.save()
        p.translate(512 + head_dx, 520 + head_dy)
        p.rotate(head_rot)
        p.translate(-512, -520)

        # Face base
        self._draw_sprite(p, self.layers["face"])

        replaced_eye_mode = self.active_expr in ("sleepy", "teary", "cry")
        shared_eye_expr = self.active_expr in ("wink", "blush", "hongwen")

        # 1) Under-eye hand-drawn blush/brows/mouth layer for blush & hongwen (so live eyes sit cleanly on top!)
        if self.active_expr == "blush" and self.expr_alpha > 0.01 and "expr_blush_parts" in self.layers:
            self._draw_pivoted(p, self.layers["expr_blush_parts"], 510, 520, opacity=self.expr_alpha)
        elif self.active_expr == "hongwen" and self.expr_alpha > 0.01 and "expr_hongwen_parts" in self.layers:
            self._draw_pivoted(p, self.layers["expr_hongwen_parts"], 508, 500, opacity=self.expr_alpha)

        # 2) LIVE MOUSE-TRACKING EYES (active in default, wink [left eye], blush [both eyes], hongwen [both eyes]!)
        if not replaced_eye_mode:
            normal_eye_op = clamp(1.0 - self.happy_alpha * 1.15, 0.0, 1.0)
            if normal_eye_op > 0.01:
                self._render_clipped_eye(self.eye_l_buf, self.eye_l_rect, self.layers["eye_l_white"],
                                         self.layers["eye_l_pupil"], gaze_x, gaze_y)
                self._render_clipped_eye(self.eye_r_buf, self.eye_r_rect, self.layers["eye_r_white"],
                                         self.layers["eye_r_pupil"], gaze_x, gaze_y)

                # Left eye: always live mouse-tracking + natural blink!
                p.save()
                if normal_eye_op < 0.999:
                    p.setOpacity(normal_eye_op)
                p.translate(406.0, 504.0 + (1.0 - self.blink_open) * 14.0)
                p.scale(1.0, self.blink_open)
                p.translate(-406.0, -504.0)
                p.drawImage(self.eye_l_rect, self.eye_l_buf,
                            QRectF(0, 0, self.eye_l_buf.width(), self.eye_l_buf.height()))
                self._draw_sprite(p, self.layers["eye_l_lash"])
                p.restore()

                # Right eye: smoothly closes down when entering Wink, otherwise live mouse-tracking + natural blink!
                r_open = max(0.03, self.blink_open * (1.0 - self.wink_r_close))
                r_op = normal_eye_op * clamp(1.0 - self.wink_r_close * 1.15, 0.0, 1.0)
                if r_op > 0.01:
                    p.save()
                    if r_op < 0.999:
                        p.setOpacity(r_op)
                    p.translate(612.0, 498.0 + (1.0 - r_open) * 14.0)
                    p.scale(1.0, r_open)
                    p.translate(-612.0, -498.0)
                    p.drawImage(self.eye_r_rect, self.eye_r_buf,
                                QRectF(0, 0, self.eye_r_buf.width(), self.eye_r_buf.height()))
                    self._draw_sprite(p, self.layers["eye_r_lash"])
                    p.restore()

            # Wink right closed lash + playful tongue mouth!
            if self.active_expr == "wink" and self.wink_r_close > 0.05 and "expr_wink_parts" in self.layers:
                self._draw_pivoted(p, self.layers["expr_wink_parts"], 510, 520, opacity=self.wink_r_close)

            # Happy curved eyes (^ ^) — 0.3s idle flash
            if self.happy_alpha > 0.01 and "eye_happy" in self.layers:
                p.save()
                p.setOpacity(self.happy_alpha)
                self._draw_sprite(p, self.layers["eye_happy"])
                p.restore()

            # Default eyebrows (shown in default & wink; hidden in blush/hongwen which draw their own brows!)
            brow_op = 1.0 if self.active_expr in (None, "wink") else clamp(1.0 - self.expr_alpha * 1.2, 0.0, 1.0)
            if brow_op > 0.01:
                brow_dy = -self.happy_alpha * 6.0
                self._draw_pivoted(p, self.layers["brow_l"], 400, 375, dy=brow_dy, opacity=brow_op)
                self._draw_pivoted(p, self.layers["brow_r"], 610, 355, dy=brow_dy, opacity=brow_op)

            # Default smiling mouth (fades out cleanly when wink/blush/hongwen draws its own mouth!)
            mouth_op = 1.0 if self.active_expr is None else clamp(1.0 - self.expr_alpha * 1.3, 0.0, 1.0)
            if mouth_op > 0.01:
                mouth_sy = 1.0 + self.kb_press_val * 0.08 + self.happy_alpha * 0.1
                self._draw_pivoted(p, self.layers["mouth_smile"], 508, 592, sy=mouth_sy, opacity=mouth_op)

        else:
            # 3) Blink-Masked Full-Eye Replacement Expressions (sleepy, teary, cry) — with smooth blink squash!
            #    During blink-in/out around the swap, squash vertically so eyes smoothly open into the new expression!
            expr_open = self.blink_open if self.active_expr in ("teary",) else max(0.25, self.blink_open)
            p.save()
            p.translate(510.0, 502.0 + (1.0 - expr_open) * 10.0)
            p.scale(1.0, expr_open)
            p.translate(-510.0, -502.0)
            if self.active_expr == "sleepy":
                if "expr_sleepy_face" in self.layers:
                    self._draw_pivoted(p, self.layers["expr_sleepy_face"], 510, 520, opacity=1.0)
                if "expr_sleepy_bubble" in self.layers:
                    bub_wave = 0.5 + 0.5 * math.sin(t * 2.1 - 0.6)
                    bub_s = 0.72 + 0.46 * bub_wave
                    self._draw_pivoted(
                        p, self.layers["expr_sleepy_bubble"], 480, 560,
                        sx=bub_s, sy=bub_s * (1.0 + math.sin(t * 4.2) * 0.03),
                        rot=math.sin(t * 2.1) * 4.0, opacity=1.0
                    )
            elif self.active_expr == "cry":
                if "expr_cry" in self.layers:
                    # Faster lively gushing tear-stream ripple while head stays slow & gentle!
                    cry_sy = 1.0 + math.sin(t * 11.5) * 0.024
                    cry_dy = math.sin(t * 11.5) * 2.2
                    self._draw_pivoted(p, self.layers["expr_cry"], 510, 500, dy=cry_dy, sy=cry_sy, opacity=1.0)
            elif self.active_expr == "teary":
                if "expr_teary" in self.layers:
                    # Slight subtle gaze shift on teary eyes too!
                    self._draw_pivoted(p, self.layers["expr_teary"], 510, 520,
                                       dx=gaze_x * 0.25, dy=gaze_y * 0.25, opacity=1.0)
            p.restore()

        # Front bangs (locked cleanly to head so zero double-vision ghosting!)
        self._draw_sprite(p, self.layers["hair_front"])

        # Lemon-slice sunglasses (cute bouncy delay!)
        self._draw_pivoted(p, self.layers["lemon_sunglasses"], 510, 215,
                           dy=-abs(self.head_bob_spring.pos) * 0.18,
                           rot=self.glasses_spring.pos * 0.45)

        # Top-layer FX (hongwen anger vein '#' + slow huffing cheek steam puffs ABOVE bangs!)
        if self.active_expr == "hongwen" and self.expr_alpha > 0.01 and "expr_hongwen_fx" in self.layers:
            fx_pulse = 1.0 + math.sin(t * 2.6) * 0.035
            fx_bob = math.sin(t * 2.4) * 2.8
            self._draw_pivoted(p, self.layers["expr_hongwen_fx"], 512, 460,
                               dy=fx_bob, sx=fx_pulse, sy=fx_pulse, opacity=self.expr_alpha)

        p.restore()  # End Head Group

        # -------------------------------------------------------------------
        # 8. Cute Lemon Key Bubble (top-right corner, pops smoothly on keypress)
        # -------------------------------------------------------------------
        if self.show_key_bubble and self.bubble_alpha > 0.02 and self.active_key_label:
            self._draw_key_bubble(p, self.active_key_label, self.bubble_alpha, self.bubble_scale)

    def _draw_key_bubble(self, p: QPainter, label: str, alpha: float, scale: float):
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
        # Expand leftward for wider combo strings (e.g. Alt+W, Shift+W+D) so right edge never clips!
        bx = min(832.0, 994.0 - bw / 2.0)
        by = 176.0

        p.save()
        p.setOpacity(alpha)
        p.translate(bx, by)
        p.scale(scale, scale)
        p.translate(-bx, -by)

        outline = QColor(82, 43, 36, 255)
        lemon_ring = QColor(255, 212, 71, 255)
        cream_bg = QColor(255, 251, 232, 248)
        text_col = QColor(242, 134, 48, 255)

        # Speech tail
        tail = QPainterPath()
        tail.moveTo(bx - bw / 2 + 28, by + bh / 2 - 14)
        tail.lineTo(bx - bw / 2 - 12, by + bh / 2 + 32)
        tail.lineTo(bx - bw / 2 + 66, by + bh / 2 - 5)
        tail.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(outline)
        p.drawPath(tail)

        # Outer dark-brown pill
        p.drawRoundedRect(QRectF(bx - bw / 2 - 7, by - bh / 2 - 7, bw + 14, bh + 14), 38, 38)
        # Lemon yellow ring
        p.setBrush(lemon_ring)
        p.drawRoundedRect(QRectF(bx - bw / 2, by - bh / 2, bw, bh), 31, 31)
        # Cream interior
        p.setBrush(cream_bg)
        p.drawRoundedRect(QRectF(bx - bw / 2 + 8, by - bh / 2 + 8, bw - 16, bh - 16), 24, 24)

        # Cover tail seam inside
        tail_in = QPainterPath()
        tail_in.moveTo(bx - bw / 2 + 32, by + bh / 2 - 16)
        tail_in.lineTo(bx - bw / 2 + 1, by + bh / 2 + 20)
        tail_in.lineTo(bx - bw / 2 + 58, by + bh / 2 - 12)
        tail_in.closeSubpath()
        p.drawPath(tail_in)

        # Bold text
        p.setFont(font)
        p.setPen(QPen(text_col))
        p.drawText(QRectF(bx - bw / 2, by - bh / 2, bw, bh), Qt.AlignmentFlag.AlignCenter, label)

        p.restore()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    win = CiellePetWindow()

    # Optional self-test mode: render at extreme mouse bottom-left onto black bg at 340px to verify zero sleeve gap & smooth AA
    if "--test-render" in sys.argv:
        win.cur_x = -1.0
        win.cur_y = 1.0
        win.head_x_spring.pos = -1.0
        win.head_y_spring.pos = 1.0
        win.active_key_label = "S"
        win.bubble_alpha = 1.0
        win.bubble_scale = 1.0
        win.kb_press_val = 1.0
        win._rebuild_mipmaps(680)
        win.ss_buf.fill(Qt.GlobalColor.transparent)
        bp = QPainter(win.ss_buf)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        bp.scale(680 / CANVAS_SIZE, 680 / CANVAS_SIZE)
        win.render_scene(bp)
        bp.end()
        down = win.ss_buf.scaled(340, 340, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        bg = QImage(340, 340, QImage.Format.Format_ARGB32_Premultiplied)
        bg.fill(QColor(18, 20, 24, 255))
        gp = QPainter(bg)
        gp.drawImage(0, 0, down)
        gp.end()
        out = os.path.join(BASE_DIR, "pet_test_render.png")
        bg.save(out)
        print("TEST_RENDER_OK:", out)
        sys.exit(0)

    app.aboutToQuit.connect(win.raw_listener.stop)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
