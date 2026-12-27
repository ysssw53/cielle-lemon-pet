"""
StrinovaPet Rig Studio — 可视化锚点与键盘 4 角透视自动标点器
用法：
    python tools/rig_studio.py --character yvette_cookie
    或直接双击/运行 python tools/rig_studio.py 选择角色包！

功能：
  1. 实时叠加展示角色所有基础图层（含双臂、键鼠、五官）
  2. 左侧点击选择锚点（左肩/左手/右肩/右手/鼠标/头/身/左右耳）后，直接在图上点击即可精准定位
  3. 「⌨️ 键盘 4 角自动透视标定」：只需依次点击 B(左上) -> Z(右上) -> 1(右下) -> 5(左下) 四个角，
     自动用单应性透视矩阵算出全部 20 个字母数字键 + Shift/Ctrl/Space/Alt 精确坐标！
  4. 点击「💾 保存写入 character.json」立即落盘，并可一键触发 3x3 400% 显微镜体检！
"""

import os
import sys
import json
import subprocess

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHARACTERS_DIR = os.path.join(ENGINE_DIR, "characters")
sys.path.insert(0, ENGINE_DIR)

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QImage, QPixmap, QPainter, QColor, QPen, QFont
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QComboBox, QMessageBox, QGroupBox, QScrollArea
)


def solve_homography(src_pts, dst_pts):
    """Solve 3x3 homography mapping src(u, v) -> dst(x, y) via 8x8 Gaussian elimination."""
    M, B = [], []
    for (u, v), (x, y) in zip(src_pts, dst_pts):
        M.append([u, v, 1, 0, 0, 0, -x * u, -x * v])
        B.append(x)
        M.append([0, 0, 0, u, v, 1, -y * u, -y * v])
        B.append(y)
    n = 8
    A = [row[:] + [B[i]] for i, row in enumerate(M)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        A[col], A[piv] = A[piv], A[col]
        div = A[col][col]
        if abs(div) < 1e-9:
            return None
        for j in range(col, n + 1):
            A[col][j] /= div
        for r in range(n):
            if r != col:
                fac = A[r][col]
                for j in range(col, n + 1):
                    A[r][j] -= fac * A[col][j]
    return [A[i][n] for i in range(n)]


def apply_homography(h, u, v):
    a, b, c, d, e, f, g, k = h
    den = g * u + k * v + 1.0
    return ((a * u + b * v + c) / den, (d * u + e * v + f) / den)


ANCHOR_DEFS = [
    ("left_arm_ik.shoulder",  "左肩锚点 (L-Shoulder)", QColor(255, 92, 92)),
    ("left_arm_ik.hand",      "左手掌心 (L-Hand)",     QColor(255, 148, 72)),
    ("right_arm_ik.shoulder", "右肩锚点 (R-Shoulder)", QColor(72, 198, 255)),
    ("right_arm_ik.hand",     "右手掌心 (R-Hand)",     QColor(96, 232, 168)),
    ("right_arm_ik.paw_rest", "键盘中心 (Paw Rest)",   QColor(186, 138, 255)),
    ("mouse_pivot",           "鼠标中心 (Mouse)",      QColor(255, 224, 92)),
    ("head_pivot",            "头部支点 (Head)",       QColor(255, 128, 212)),
    ("body_pivot",            "身体支点 (Body)",       QColor(255, 196, 142)),
    ("ear_l_pivot",           "左耳支点 (Ear L)",      QColor(142, 236, 255)),
    ("ear_r_pivot",           "右耳支点 (Ear R)",      QColor(142, 236, 255)),
]


class RigCanvas(QWidget):
    def __init__(self, parent_win):
        super().__init__()
        self.parent_win = parent_win
        self.setMinimumSize(768, 768)
        self.setMaximumSize(768, 768)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.composite = QImage(1024, 1024, QImage.Format.Format_ARGB32_Premultiplied)
        self.composite.fill(QColor(24, 28, 38, 255))

    def load_layers(self, char_dir: str, cfg: dict):
        self.composite.fill(QColor(24, 28, 38, 255))
        p = QPainter(self.composite)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        ldir = os.path.join(char_dir, "layers")
        layers = cfg.get("layers", {})
        draw_order = [
            "hair_back", "ear_l", "ear_r", "body", "desk_kb", "mouse",
            "arm_mouse", "arm_kb_down", "arm_kb", "sleeves_front",
            "face", "eye_l_white", "eye_r_white", "eye_l_pupil", "eye_r_pupil",
            "eye_l_lash", "eye_r_lash", "brow_l", "brow_r", "mouth_smile",
            "hair_front", "head_accessory",
        ]
        # Avoid drawing idle arm_kb if arm_kb_down exists so user aligns typing arm directly
        has_down = bool(layers.get("arm_kb_down")) and os.path.isfile(os.path.join(ldir, layers["arm_kb_down"]))
        for role in draw_order:
            if role == "arm_kb" and has_down:
                continue
            fn = layers.get(role)
            if not fn:
                continue
            fp = os.path.join(ldir, fn)
            if os.path.isfile(fp):
                im = QImage(fp)
                if not im.isNull():
                    p.drawImage(0, 0, im)
        p.end()
        self.update()

    def mousePressEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        pt = ev.position()
        scale = 1024.0 / self.width()
        cx = round(pt.x() * scale, 1)
        cy = round(pt.y() * scale, 1)
        self.parent_win.on_canvas_click(cx, cy)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(QRectF(0, 0, self.width(), self.height()), self.composite)

        sc = self.width() / 1024.0
        cfg = self.parent_win.cfg
        if not cfg:
            p.end()
            return

        # 1. Draw all key_positions in translucent cyan dots + tiny labels
        kfont = QFont("Segoe UI", 8, QFont.Weight.Bold)
        p.setFont(kfont)
        for k, xy in cfg.get("key_positions", {}).items():
            if not isinstance(xy, (list, tuple)) or len(xy) != 2:
                continue
            x, y = xy[0] * sc, xy[1] * sc
            p.setPen(QPen(QColor(255, 255, 255, 210), 1.2))
            p.setBrush(QColor(42, 186, 255, 190))
            p.drawEllipse(QPointF(x, y), 6.0, 6.0)
            p.setPen(QColor(255, 255, 255))
            p.drawText(QRectF(x - 18, y - 16, 36, 14), Qt.AlignmentFlag.AlignCenter, k)

        # 2. Draw 4-corner calibration picks if active
        if self.parent_win.kb_quad_pts:
            p.setPen(QPen(QColor(255, 230, 72), 2.5))
            p.setBrush(QColor(255, 120, 48, 220))
            for idx, (qx, qy) in enumerate(self.parent_win.kb_quad_pts):
                p.drawEllipse(QPointF(qx * sc, qy * sc), 7.5, 7.5)
                p.drawText(QPointF(qx * sc + 9, qy * sc + 4), f"角{idx+1}")

        # 3. Draw rig anchors
        afont = QFont("Microsoft YaHei UI", 9, QFont.Weight.Bold)
        p.setFont(afont)
        rig = cfg.get("rig", {})
        for key, _lbl, col in ANCHOR_DEFS:
            val = self.parent_win.get_anchor_val(rig, key)
            if not val:
                continue
            x, y = val[0] * sc, val[1] * sc
            is_sel = (self.parent_win.active_mode == key)
            r = 8.0 if is_sel else 5.5
            p.setPen(QPen(QColor(255, 255, 255), 2.2 if is_sel else 1.4))
            p.setBrush(col)
            p.drawEllipse(QPointF(x, y), r, r)
            if is_sel:
                p.setPen(QPen(col, 1.8, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(x - 16, y), QPointF(x + 16, y))
                p.drawLine(QPointF(x, y - 16), QPointF(x, y + 16))
        p.end()


class RigStudioWindow(QMainWindow):
    def __init__(self, initial_char=None):
        super().__init__()
        self.setWindowTitle("StrinovaPet Rig Studio · 可视化锚点与 4 角键盘透视标点器")
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #181D27; color: #E8F1FA; font-family: "Microsoft YaHei UI"; font-size: 13px; }
            QGroupBox { border: 1.5px solid #35465E; border-radius: 10px; margin-top: 12px; padding: 12px 10px 8px 10px; font-weight: bold; color: #82D2FF; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; }
            QPushButton { background: #243042; border: 1.5px solid #3A4F6B; border-radius: 7px; padding: 6px 10px; color: #E8F1FA; text-align: left; }
            QPushButton:hover { background: #2F4058; border-color: #62C2FF; }
            QPushButton:checked { background: #1B6CA8; border-color: #84D8FF; font-weight: bold; }
            QPushButton#primary { background: #1E88E5; border: none; text-align: center; font-weight: bold; padding: 9px; }
            QPushButton#primary:hover { background: #299BFF; }
            QPushButton#kbBtn { background: #6A3D9A; border: 1.5px solid #A46EE2; text-align: center; font-weight: bold; padding: 8px; }
            QPushButton#kbBtn:checked { background: #8E44AD; border-color: #E2B8FF; }
            QComboBox { background: #243042; border: 1.5px solid #3A4F6B; border-radius: 6px; padding: 5px 8px; color: #FFFFFF; }
        """)

        self.char_id = None
        self.char_dir = None
        self.cfg_path = None
        self.cfg = {}
        self.active_mode = "left_arm_ik.shoulder"
        self.kb_quad_pts = []
        self.mode_buttons = {}

        central = QWidget()
        self.setCentralWidget(central)
        hl = QHBoxLayout(central)
        hl.setContentsMargins(12, 12, 12, 12)
        hl.setSpacing(12)

        # Left control panel
        left = QVBoxLayout()
        left.setSpacing(8)

        self.char_combo = QComboBox()
        self._scan_chars()
        self.char_combo.currentIndexChanged.connect(self._on_char_changed)
        left.addWidget(QLabel("选择角色包 (characters/):"))
        left.addWidget(self.char_combo)

        # 4-Corner Keyboard Homography Calibrator
        gb_kb = QGroupBox("⌨️ 键盘 4 角自动透视标定 (30秒搞定)")
        v_kb = QVBoxLayout(gb_kb)
        self.btn_kb4 = QPushButton("🎯 点选键盘 4 角 (B→Z→1→5)")
        self.btn_kb4.setObjectName("kbBtn")
        self.btn_kb4.setCheckable(True)
        self.btn_kb4.clicked.connect(self._start_kb4_mode)
        v_kb.addWidget(self.btn_kb4)
        self.lbl_kb_hint = QLabel("依次点 4 个键中心：B(左上) → Z(右上) → 1(右下) → 5(左下)，自动算出全部 26 键！")
        self.lbl_kb_hint.setWordWrap(True)
        self.lbl_kb_hint.setStyleSheet("color: #A8C0D8; font-size: 11px;")
        v_kb.addWidget(self.lbl_kb_hint)
        left.addWidget(gb_kb)

        # Rig Anchor Buttons
        gb_rig = QGroupBox("🦴 骨骼枢轴点 (点击按钮后再点画布)")
        v_rig = QVBoxLayout(gb_rig)
        v_rig.setSpacing(4)
        for key, lbl, _col in ANCHOR_DEFS:
            b = QPushButton(lbl)
            b.setCheckable(True)
            b.clicked.connect(lambda _c, k=key: self._select_mode(k))
            self.mode_buttons[key] = b
            v_rig.addWidget(b)
        left.addWidget(gb_rig)

        self.lbl_status = QLabel("就绪：点击右侧画布即可更新选中锚点坐标")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("color: #FFE082; font-size: 12px;")
        left.addWidget(self.lbl_status)

        left.addStretch(1)

        btn_save = QPushButton("💾 保存写入 character.json")
        btn_save.setObjectName("primary")
        btn_save.clicked.connect(self._save_json)
        left.addWidget(btn_save)

        btn_qa = QPushButton("🔬 一键生成 3×3 400% 显微镜体检图")
        btn_qa.clicked.connect(self._run_qa)
        left.addWidget(btn_qa)

        left_w = QWidget()
        left_w.setFixedWidth(290)
        left_w.setLayout(left)
        hl.addWidget(left_w)

        # Right Canvas
        self.canvas = RigCanvas(self)
        hl.addWidget(self.canvas)

        if initial_char:
            idx = self.char_combo.findData(initial_char)
            if idx >= 0:
                self.char_combo.setCurrentIndex(idx)
        self._on_char_changed()
        self._select_mode("left_arm_ik.shoulder")

    def _scan_chars(self):
        self.char_combo.clear()
        if os.path.isdir(CHARACTERS_DIR):
            for entry in sorted(os.listdir(CHARACTERS_DIR)):
                cdir = os.path.join(CHARACTERS_DIR, entry)
                if os.path.isfile(os.path.join(cdir, "character.json")):
                    self.char_combo.addItem(entry, entry)

    def _on_char_changed(self):
        cid = self.char_combo.currentData()
        if not cid:
            return
        self.char_id = cid
        self.char_dir = os.path.join(CHARACTERS_DIR, cid)
        self.cfg_path = os.path.join(self.char_dir, "character.json")
        with open(self.cfg_path, "r", encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.kb_quad_pts = []
        self.canvas.load_layers(self.char_dir, self.cfg)

    def get_anchor_val(self, rig: dict, key: str):
        if "." in key:
            p, k = key.split(".", 1)
            return rig.get(p, {}).get(k)
        return rig.get(key)

    def set_anchor_val(self, rig: dict, key: str, val):
        if "." in key:
            p, k = key.split(".", 1)
            rig.setdefault(p, {})[k] = val
        else:
            rig[key] = val

    def _select_mode(self, key: str):
        self.active_mode = key
        self.kb_quad_pts = []
        self.btn_kb4.setChecked(False)
        for k, b in self.mode_buttons.items():
            b.setChecked(k == key)
        self.lbl_status.setText(f"当前标定：{key} — 直接点击画布定位")
        self.canvas.update()

    def _start_kb4_mode(self):
        self.active_mode = "__kb4__"
        self.kb_quad_pts = []
        for b in self.mode_buttons.values():
            b.setChecked(False)
        self.btn_kb4.setChecked(True)
        self.lbl_status.setText("键盘 4 角模式 [1/4]：请点击左上角按键【B】的中心")
        self.canvas.update()

    def on_canvas_click(self, cx: float, cy: float):
        if self.active_mode == "__kb4__":
            self.kb_quad_pts.append((cx, cy))
            prompts = [
                "键盘 4 角模式 [2/4]：请点击右上角按键【Z】的中心",
                "键盘 4 角模式 [3/4]：请点击右下角按键【1】的中心",
                "键盘 4 角模式 [4/4]：请点击左下角按键【5】的中心",
            ]
            if len(self.kb_quad_pts) < 4:
                self.lbl_status.setText(prompts[len(self.kb_quad_pts) - 1])
            else:
                self._compute_26_keys_from_quad(self.kb_quad_pts)
                self.kb_quad_pts = []
                self.btn_kb4.setChecked(False)
                self._select_mode("right_arm_ik.paw_rest")
            self.canvas.update()
            return

        rig = self.cfg.setdefault("rig", {})
        self.set_anchor_val(rig, self.active_mode, [cx, cy])
        self.lbl_status.setText(f"已更新 {self.active_mode} = [{cx}, {cy}]（记得点保存！）")
        self.canvas.update()

    def _compute_26_keys_from_quad(self, quad):
        """
        quad = [B(u=0,v=0), Z(u=4,v=0), 1(u=4,v=3), 5(u=0,v=3)]
        Grid rows (v=0..3) x cols (u=0..4, viewer left->right for upside-down keyboard facing character!):
          v=0: B, V, C, X, Z
          v=1: G, F, D, S, A
          v=2: T, R, E, W, Q
          v=3: 5, 4, 3, 2, 1
        """
        src = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
        h = solve_homography(src, quad)
        if not h:
            QMessageBox.warning(self, "标定失败", "4 个点不能共线，请重新点选！")
            return
        grid = [
            ["B", "V", "C", "X", "Z"],
            ["G", "F", "D", "S", "A"],
            ["T", "R", "E", "W", "Q"],
            ["5", "4", "3", "2", "1"],
        ]
        kpos = {}
        for v, row in enumerate(grid):
            for u, lbl in enumerate(row):
                kx, ky = apply_homography(h, float(u), float(v))
                kpos[lbl] = [round(kx), round(ky)]
        # Modifier keys extrapolated cleanly around the 5x4 grid
        for lbl, (u, v) in [
            ("Ctrl",  (5.05, 0.0)),
            ("Shift", (5.05, 1.0)),
            ("Tab",   (4.95, 2.0)),
            ("Esc",   (4.95, 3.0)),
            ("Space", (2.0, -0.25)),
            ("Alt",   (3.0, -0.20)),
        ]:
            kx, ky = apply_homography(h, u, v)
            kpos[lbl] = [round(kx), round(ky)]
        self.cfg["key_positions"] = kpos
        # Auto-center paw_rest on S/W midpoint
        sx, sy = kpos["S"]
        wx, wy = kpos["W"]
        self.cfg.setdefault("rig", {}).setdefault("right_arm_ik", {})["paw_rest"] = [round((sx + wx) / 2.0, 1), round((sy + wy) / 2.0, 1)]
        self.lbl_status.setText("✅ 已通过 4 角透视自动生成全部 26 个按键坐标！请点击「💾 保存写入 character.json」")

    def _save_json(self):
        if not self.cfg_path:
            return
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        self.lbl_status.setText(f"✅ 已保存至 {self.cfg_path}")

    def _run_qa(self):
        if not self.char_id:
            return
        self._save_json()
        qa_out = os.path.join(self.char_dir, "qa_microscope_3x3.png")
        r = subprocess.run(
            [sys.executable, os.path.join(ENGINE_DIR, "pet_engine.py"), "--character", self.char_id, "--qa-sheet", qa_out],
            cwd=ENGINE_DIR, capture_output=True, text=True
        )
        if r.returncode == 0 and os.path.isfile(qa_out):
            self.lbl_status.setText(f"✅ 体检图已生成：{qa_out}")
            try:
                os.startfile(qa_out)
            except Exception:
                pass
        else:
            QMessageBox.warning(self, "体检失败", r.stderr[:400])


def main():
    char_id = None
    for i, a in enumerate(sys.argv[1:]):
        if a == "--character" and i + 2 < len(sys.argv):
            char_id = sys.argv[i + 2]
    app = QApplication(sys.argv)
    win = RigStudioWindow(initial_char=char_id)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
