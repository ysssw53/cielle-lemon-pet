"""
StrinovaPet 通用主题演示视频生成器（100% 由 character.json 驱动！）
用法：
    python tools/render_showcase.py --character yvette_cookie --preview
    python tools/render_showcase.py --character yvette_cookie --with-webp
    python tools/render_showcase.py --character cielle_lemon --with-webp

以后每做完一个新卡丘角色，只需一行命令即可自动按角色主题色直出：
  1. videos/<id>_桌宠展示视频_1080p60.mp4（31秒：20s主展示 + 5s自定义时长弹窗特写 + 6s使用说明片尾）
  2. 可选 --with-webp 自动输出 <9MB GitHub README 自动播放动图 videos/<id>_cover.webp
"""

import os
import sys
import math
import time
import argparse
import subprocess

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEOS_DIR = os.path.join(ENGINE_DIR, "videos")
sys.path.insert(0, ENGINE_DIR)

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QImage, QPainter, QColor, QPen, QFont, QPainterPath,
    QLinearGradient, QRadialGradient
)
from PyQt6.QtWidgets import QApplication

import pet_engine as pe

W, H = 1920, 1080
FPS = 60
MAIN_DURATION = 20.0
SPOTLIGHT_DURATION = 5.0
OUTRO_DURATION = 6.0
FADE_DURATION = 0.60
DURATION = MAIN_DURATION + SPOTLIGHT_DURATION + OUTRO_DURATION
TOTAL_FRAMES = int(FPS * DURATION)


def mix_color(c1: QColor, c2: QColor, t: float, alpha: int = 255) -> QColor:
    return QColor(
        int(round(c1.red() * (1 - t) + c2.red() * t)),
        int(round(c1.green() * (1 - t) + c2.green() * t)),
        int(round(c1.blue() * (1 - t) + c2.blue() * t)),
        alpha,
    )


def draw_outlined_text(p: QPainter, x: float, y: float, text: str, font: QFont,
                       fill_color: QColor, outline_color: QColor, outline_w: float = 4.0):
    path = QPainterPath()
    path.addText(QPointF(x, y), font, text)
    p.save()
    p.setPen(QPen(outline_color, outline_w * 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill_color)
    p.drawPath(path)
    p.restore()


class VirtualPetDriver:
    def __init__(self, win: pe.GenericPetWindow, mode: str, seed_offset: float = 0.0):
        self.win = win
        self.mode = mode
        self.seed = seed_offset
        self.cur_x = self.prev_cx = self.cur_y = 0.0
        self.mouse_l_val = self.mouse_r_val = 0.0
        self.head_x_spring = pe.Spring1D(stiffness=95.0, damping=12.0)
        self.head_y_spring = pe.Spring1D(stiffness=95.0, damping=12.0)
        self.head_bob_spring = pe.Spring1D(stiffness=210.0, damping=13.0)
        self.glasses_spring = pe.Spring1D(stiffness=150.0, damping=10.5)
        self.ear_l_spring = pe.Spring1D(stiffness=112.0, damping=6.8)
        self.ear_r_spring = pe.Spring1D(stiffness=105.0, damping=6.4)
        self.hood_spring = pe.Spring1D(stiffness=78.0, damping=7.5)

        self.active_key_label = ""
        self.active_key_pos = win.pack.r_paw_rest
        self.kb_press_val = 0.0
        self.kb_cur_dx = self.kb_cur_dy = 0.0
        self.kb_arm_extended = False
        self.bubble_alpha = 0.0
        self.bubble_scale = 1.0
        self.last_key_time = -1000.0
        self.blink_open = 1.0
        self.blink_phase = 0.0
        self.next_blink_t = 1.8 + (seed_offset % 1.9)

        self.expr_ids = [ex["id"] for ex in win.pack.expressions]
        self.active_expr = self._desired_expr(0.0)
        self.pending_expr = None
        self.in_blink_swap = False
        self.expr_alpha = 1.0 if self.active_expr is not None else 0.0
        self.show_key_bubble = (mode == "hero")

        by_lbl = {lbl: pos for _vk, (lbl, pos) in win.pack.key_map.items()}
        kpos = lambda name: by_lbl.get(name, win.pack.r_paw_rest)
        self._hero_keys = [
            (0.9,  1.6,  "W",         kpos("W")),
            (1.8,  2.5,  "D",         kpos("D")),
            (2.8,  3.8,  "Alt+W",     kpos("W")),
            (4.1,  4.8,  "1",         kpos("1")),
            (5.1,  6.1,  "Shift+W+D", kpos("D")),
            (6.4,  7.0,  "Q",         kpos("Q")),
            (7.3,  8.0,  "2",         kpos("2")),
            (8.3,  9.0,  "R",         kpos("R")),
            (9.4,  10.2, "A",         kpos("A")),
            (10.5, 11.4, "W+Space",   kpos("Space")),
            (11.8, 12.6, "3",         kpos("3")),
            (13.0, 13.8, "Ctrl+W",    kpos("W")),
            (14.1, 14.9, "S",         kpos("S")),
        ]
        self._prev_key_idx = -1

    def _desired_expr(self, t: float):
        if self.mode.startswith("expr:"):
            eid = self.mode.split(":", 1)[1]
            return eid if eid in self.win.pack.expr_by_id else None
        if self.mode.startswith("trans:"):
            a, b = self.mode.split(":", 1)[1].split(",")
            ea = None if a == "default" else (a if a in self.win.pack.expr_by_id else None)
            eb = None if b == "default" else (b if b in self.win.pack.expr_by_id else None)
            return ea if int(t // 4.2) % 2 == 0 else eb
        if self.mode == "outro_happy":
            b = "blush" if "blush" in self.win.pack.expr_by_id else (self.expr_ids[0] if self.expr_ids else None)
            return None if int(t // 3.2) % 2 == 0 else b
        if self.mode == "hero":
            seq = [None, self.win.pack.heat_expr, "blush", "cry", "sleepy"]
            seq = [e if (e is None or e in self.win.pack.expr_by_id) else None for e in seq]
            idx = min(len(seq) - 1, int(t // 4.0))
            return seq[idx]
        return None

    def step(self, t: float, dt: float):
        if self.mode == "hero":
            if t < 16.0:
                nx = math.sin(t * 1.65) * 0.85 + math.sin(t * 3.3) * 0.14
                ny = math.cos(t * 1.2) * 0.65
                ml = 1.0 if (math.sin(t * 5.2) > 0.70 and t < 15.2) else 0.0
            else:
                nx, ny, ml = 0.0, 0.1, 0.0
        else:
            nx = math.sin(t * 1.35 + self.seed) * 0.70
            ny = math.sin(t * 0.85 + self.seed * 1.3) * 0.42
            ml = 0.0

        self.prev_cx = self.cur_x
        self.cur_x = pe.lerp(self.cur_x, nx, min(1.0, dt * 14.0))
        self.cur_y = pe.lerp(self.cur_y, ny, min(1.0, dt * 14.0))
        self.mouse_l_val = pe.lerp(self.mouse_l_val, ml, min(1.0, dt * 24.0))

        if self.mode == "hero":
            cur_idx = -1
            for i, (s, e, lbl, pos) in enumerate(self._hero_keys):
                if s <= t <= e:
                    cur_idx = i
                    break
            prx, pry = self.win.pack.r_paw_rest
            if cur_idx >= 0:
                _, _, lbl, (kx, ky) = self._hero_keys[cur_idx]
                self.last_key_time = t
                if cur_idx != self._prev_key_idx:
                    self.active_key_label = lbl
                    self.active_key_pos = (float(kx), float(ky))
                    self.bubble_scale = 0.72
                    self.head_bob_spring.vel += (18.0 if cur_idx % 2 == 0 else -18.0)
                    self.ear_l_spring.vel += (15.0 if cur_idx % 2 == 0 else -15.0)
                    self.ear_r_spring.vel += (-14.0 if cur_idx % 2 == 0 else 14.0)
                kx, ky = self.active_key_pos
                tdx = pe.clamp((kx - prx) * 0.34, -30.0, 30.0)
                tdy = pe.clamp((ky - pry) * 0.30 + 6.0, -16.0, 22.0)
                self.kb_press_val = pe.lerp(self.kb_press_val, 1.0, min(1.0, dt * 36.0))
                self.kb_cur_dx = pe.lerp(self.kb_cur_dx, tdx, min(1.0, dt * 28.0))
                self.kb_cur_dy = pe.lerp(self.kb_cur_dy, tdy, min(1.0, dt * 28.0))
            else:
                stay = (t - self.last_key_time) < 1.6
                self.kb_press_val = pe.lerp(self.kb_press_val, 0.0, min(1.0, dt * 18.0))
                self.kb_cur_dx = pe.lerp(self.kb_cur_dx, 0.0, min(1.0, dt * 24.0))
                self.kb_cur_dy = pe.lerp(self.kb_cur_dy, -5.0 if stay else 0.0, min(1.0, dt * 24.0))
            self.kb_arm_extended = (cur_idx >= 0) or ((t - self.last_key_time) < 1.6)
            self._prev_key_idx = cur_idx
            if cur_idx >= 0 or (t - self.last_key_time) < 0.42:
                self.bubble_alpha = pe.lerp(self.bubble_alpha, 1.0, min(1.0, dt * 24.0))
                self.bubble_scale = pe.lerp(self.bubble_scale, 1.0, min(1.0, dt * 22.0))
            else:
                self.bubble_alpha = pe.lerp(self.bubble_alpha, 0.0, min(1.0, dt * 10.0))

        self.head_x_spring.step(self.cur_x, dt)
        self.head_y_spring.step(self.cur_y, dt)
        self.head_bob_spring.step(0.0, dt)
        self.glasses_spring.step(self.head_x_spring.pos * 2.5 + self.head_bob_spring.pos * 0.3, dt)
        ear_base = -self.head_x_spring.pos * 5.2 - pe.clamp((self.cur_x - self.prev_cx) / dt * 1.4, -10.0, 10.0)
        self.ear_l_spring.step(ear_base + math.sin((t + self.seed) * 2.1) * 1.4, dt)
        self.ear_r_spring.step(ear_base * 0.92 + math.cos((t + self.seed) * 1.9) * 1.4, dt)
        self.hood_spring.step(0.0, dt)

        if self.blink_phase <= 0.0 and t >= self.next_blink_t:
            self.blink_phase = 0.001
        if self.blink_phase > 0.0:
            prev_p = self.blink_phase
            self.blink_phase += dt / (0.14 if self.in_blink_swap else 0.16)
            if self.in_blink_swap and prev_p < 0.5 <= self.blink_phase:
                self.active_expr = self.pending_expr
                self.in_blink_swap = False
                self.expr_alpha = 1.0 if self.active_expr is not None else 0.0
                self.head_bob_spring.vel += 10.0
            if self.blink_phase >= 1.0:
                self.blink_phase = 0.0
                self.blink_open = 1.0
                self.next_blink_t = t + 3.1
            else:
                self.blink_open = max(0.04, abs(math.cos(self.blink_phase * math.pi)))

        desired = self._desired_expr(t)
        if desired != self.active_expr:
            needs_blink = (desired in self.win.pack.replace_eye_ids) or (self.active_expr in self.win.pack.replace_eye_ids)
            if needs_blink:
                self.pending_expr = desired
                if not self.in_blink_swap:
                    self.in_blink_swap = True
                    self.blink_phase = 0.001
            else:
                self.active_expr = desired
                self.expr_alpha = 0.0 if desired is not None else self.expr_alpha
                self.head_bob_spring.vel += 8.0
        self.expr_alpha = pe.lerp(self.expr_alpha, 1.0 if self.active_expr is not None else 0.0, min(1.0, dt * 11.0))

    def render_into(self, p: QPainter, t: float):
        w = self.win
        w.start_time = time.perf_counter() - (t + self.seed * 0.35)
        w.cur_x = self.cur_x
        w.cur_y = self.cur_y
        w.mouse_l_val = self.mouse_l_val
        w.mouse_r_val = self.mouse_r_val
        w.head_x_spring = self.head_x_spring
        w.head_y_spring = self.head_y_spring
        w.head_bob_spring = self.head_bob_spring
        w.glasses_spring = self.glasses_spring
        w.ear_l_spring = self.ear_l_spring
        w.ear_r_spring = self.ear_r_spring
        w.hood_spring = self.hood_spring
        w.active_key_label = self.active_key_label
        w.active_key_pos = self.active_key_pos
        w.kb_press_val = self.kb_press_val
        w.kb_cur_dx = self.kb_cur_dx
        w.kb_cur_dy = self.kb_cur_dy
        w.kb_arm_extended = self.kb_arm_extended
        w.bubble_alpha = self.bubble_alpha
        w.bubble_scale = self.bubble_scale
        w.show_key_bubble = self.show_key_bubble
        w.hood_sway_enabled = False
        w.blink_open = self.blink_open
        w.active_expr = self.active_expr
        w.expr_alpha = self.expr_alpha
        w.render_scene(p)


def build_themed_backdrop(p: QPainter, pk: pe.CharacterPack):
    ring = pk.bubble_ring
    bg_soft = pk.bubble_bg
    accent = pk.bubble_text
    grad = QLinearGradient(0, 0, W, H)
    grad.setColorAt(0.0, mix_color(QColor(255, 255, 255), bg_soft, 0.35))
    grad.setColorAt(0.55, bg_soft)
    grad.setColorAt(1.0, mix_color(bg_soft, ring, 0.32))
    p.fillRect(0, 0, W, H, grad)

    p.save()
    p.setPen(QPen(QColor(ring.red(), ring.green(), ring.blue(), 30), 1.2))
    for gx in range(0, W, 64):
        p.drawLine(gx, 0, gx, H)
    for gy in range(0, H, 64):
        p.drawLine(0, gy, W, gy)
    p.restore()

    rg = QRadialGradient(1460, 560, 440)
    rg.setColorAt(0.0, QColor(ring.red(), ring.green(), ring.blue(), 55))
    rg.setColorAt(1.0, QColor(ring.red(), ring.green(), ring.blue(), 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(rg)
    p.drawEllipse(QPointF(1460, 560), 440, 440)

    p.setPen(QPen(QColor(ring.red(), ring.green(), ring.blue(), 220), 4.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(22, 22, W - 44, H - 44), 22, 22)
    p.setPen(QPen(QColor(ring.red(), ring.green(), ring.blue(), 130), 1.8))
    p.drawRoundedRect(QRectF(32, 32, W - 64, H - 64), 16, 16)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 220))
    for dx, dy in [(46, 46), (W - 46, 46), (46, H - 46), (W - 46, H - 46)]:
        dia = QPainterPath()
        dia.moveTo(dx, dy - 10); dia.lineTo(dx + 10, dy); dia.lineTo(dx, dy + 10); dia.lineTo(dx - 10, dy)
        dia.closeSubpath()
        p.drawPath(dia)


def main():
    parser = argparse.ArgumentParser(description="StrinovaPet 通用 1080P60 演示视频生成器")
    parser.add_argument("--character", required=True, help="角色包文件夹名，如 yvette_cookie / cielle_lemon")
    parser.add_argument("--author", default="是邦布特调哦", help="UP主署名（留空则隐藏）")
    parser.add_argument("--preview", action="store_true", help="仅导出 3 张预览图不编码 MP4")
    parser.add_argument("--with-webp", action="store_true", help="额外生成 <9MB GitHub 动态预览 .webp")
    args = parser.parse_args()

    os.makedirs(VIDEOS_DIR, exist_ok=True)
    app = QApplication(["render_showcase.py"])
    win = pe.GenericPetWindow(initial_char_id=args.character, headless=True)
    win._rebuild_mipmaps(880)
    pk = win.pack

    # Grab live TimingSettingsDialog of THIS character automatically!
    dlg = pe.TimingSettingsDialog(win)
    dlg.adjustSize()
    dlg_img = dlg.grab().toImage()

    # Build 3 backgrounds automatically themed from character.json!
    ring, bg_soft, text_col, out_col = pk.bubble_ring, pk.bubble_bg, pk.bubble_text, pk.bubble_outline
    author_line = f"角色来源：《{pk.game}》{pk.name}" + (f"  |  UP主：{args.author} × 芥末泥猫猫" if args.author else "") + "  |  完全免费 · 严禁倒卖"

    # 1. Main BG
    main_bg = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    main_bg.fill(Qt.GlobalColor.transparent)
    p = QPainter(main_bg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    build_themed_backdrop(p, pk)
    p.setFont(QFont("Segoe UI", 15, QFont.Weight.DemiBold))
    p.setPen(text_col)
    p.drawText(QRectF(0, 42, W, 36), Qt.AlignmentFlag.AlignCenter,
               f"✦  STRINOVAPET · {pk.id.upper()} LIVE DESKTOP PET SHOWCASE  ✦")
    draw_outlined_text(p, 68, 128, pk.id.replace("_", " ").title(), QFont("Segoe UI", 50, QFont.Weight.Black),
                       QColor(255, 253, 248), text_col, 4.8)
    draw_outlined_text(p, 70, 186, f"{pk.name} · 键盘桌宠展示", QFont("Microsoft YaHei UI", 34, QFont.Weight.Black),
                       mix_color(ring, QColor(255, 255, 255), 0.35), out_col, 3.5)
    p.setFont(QFont("Microsoft YaHei UI", 16, QFont.Weight.DemiBold))
    p.setPen(out_col)
    p.drawText(QPointF(72, 226), author_line)
    p.setPen(QPen(ring, 12.0)); p.setBrush(QColor(255, 255, 255, 225))
    p.drawEllipse(QPointF(1456.0, 526.0), 336.0, 336.0)
    cap_rect = QRectF(1042, 968, 822, 52)
    p.setPen(QPen(ring, 2.5)); p.setBrush(QColor(255, 255, 255, 238))
    p.drawRoundedRect(cap_rect, 26, 26)
    p.setFont(QFont("Microsoft YaHei UI", 16, QFont.Weight.Bold)); p.setPen(text_col)
    p.drawText(cap_rect, Qt.AlignmentFlag.AlignCenter,
               "⌨️ 全局键鼠同步 · 柔性弯曲双臂 · 自定义表情时长 · 6套动态表情 · 多角色热切换")
    p.end()

    # 2. Spotlight BG (Live Custom Timing UI!)
    spot_bg = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    spot_bg.fill(Qt.GlobalColor.transparent)
    p = QPainter(spot_bg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    build_themed_backdrop(p, pk)
    draw_outlined_text(p, 88, 146, f"⏱️ 可视化面板 · 自定义每个表情持续时间（{pk.name}）",
                       QFont("Microsoft YaHei UI", 38, QFont.Weight.Black),
                       mix_color(ring, QColor(255, 255, 255), 0.35), out_col, 3.8)
    card_r = QRectF(120, 200, 1080, 730)
    p.setPen(QPen(ring, 3.5)); p.setBrush(QColor(255, 255, 255, 248))
    p.drawRoundedRect(card_r, 24, 24)
    sc_d = min(560.0 / dlg_img.width(), 670.0 / dlg_img.height())
    dw, dh = dlg_img.width() * sc_d, dlg_img.height() * sc_d
    p.drawImage(QRectF(160, 230 + (670 - dh) / 2, dw, dh), dlg_img)
    p.setFont(QFont("Microsoft YaHei UI", 22, QFont.Weight.Bold)); p.setPen(text_col)
    p.drawText(QRectF(750, 260, 420, 50), Qt.AlignmentFlag.AlignLeft, "✨ 自由掌控每个表情节奏")
    p.setFont(QFont("Microsoft YaHei UI", 17, QFont.Weight.Medium)); p.setPen(out_col)
    p.drawText(QRectF(750, 330, 410, 520), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
               "• 分别调节默认表情与全部 5 套动态表情持续秒数\n\n"
               "• 自定义挂机打瞌睡、狂敲触发持续与冷却期\n\n"
               "• 支持点 - / +、滚轮或直接输入数字，立即生效\n\n"
               "• 按角色独立保存到 settings.json，互不干扰\n\n"
               "• 一键「恢复角色默认」随时回到出厂手感")
    p.setPen(QPen(ring, 10.0)); p.setBrush(QColor(255, 255, 255, 225))
    p.drawEllipse(QPointF(1585.0, 560.0), 235.0, 235.0)
    p.end()

    # 3. Outro BG
    outro_bg = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    outro_bg.fill(Qt.GlobalColor.transparent)
    p = QPainter(outro_bg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    build_themed_backdrop(p, pk)
    draw_outlined_text(p, 96, 152, f"✨ {pk.name} · 使用方法与注意事项",
                       QFont("Microsoft YaHei UI", 40, QFont.Weight.Black),
                       mix_color(ring, QColor(255, 255, 255), 0.35), out_col, 3.8)
    card = QRectF(92, 196, 1188, 726)
    p.setPen(QPen(ring, 3.5)); p.setBrush(QColor(255, 255, 255, 248))
    p.drawRoundedRect(card, 28, 28)
    items = [
        ("1. 先完整解压再运行", "请将压缩包完整解压后再双击运行，勿删除 _internal 与 characters 文件夹。"),
        ("2. 打游戏联动设置", "玩《卡拉彼丘》请右键「以管理员身份运行」，游戏画面设为「无边框窗口化」。"),
        ("3. 鼠标穿透 & 右键菜单", "按 Ctrl+Alt+P 开启鼠标穿透防误触；右键菜单支持切换角色、导入新角色包与自定义表情时长！"),
        ("4. 常用操作与快捷键", "左键拖动位置  |  Ctrl+滚轮缩放  |  Ctrl+Alt+0~5 手动切 6 套表情。"),
        ("5. 安全与免费声明", "纯本地零联网、GPU 0%、CPU 约 1%~2%。同人二创完全免费分享，严禁倒卖商用！"),
    ]
    yc = 232.0
    for head, desc in items:
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(bg_soft)
        p.drawRoundedRect(QRectF(132, yc, 360, 38), 19, 19)
        p.setFont(QFont("Microsoft YaHei UI", 21, QFont.Weight.Bold)); p.setPen(text_col)
        p.drawText(QRectF(150, yc - 1, 460, 40), Qt.AlignmentFlag.AlignVCenter, head)
        p.setFont(QFont("Microsoft YaHei UI", 17, QFont.Weight.Medium)); p.setPen(out_col)
        p.drawText(QRectF(146, yc + 44, 1094, 68), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, desc)
        yc += 130.0
    p.setPen(QPen(ring, 10.0)); p.setBrush(QColor(255, 255, 255, 225))
    p.drawEllipse(QPointF(1585.0, 560.0), 235.0, 235.0)
    p.end()

    # Auto-build 6 cards from character.json expressions!
    ex_list = pk.expressions
    card_specs = [
        ("trans:default,blush", "✨ 默认 ⇄ 😳 害羞", "切换演示", 0.2),
        ("expr:sleepy",         "😴 困困打瞌睡",      None,      1.1),
        ("expr:blush",          "😳 害羞斜眼脸红",    None,      2.0),
        ("trans:teary,cry",     "🥺 委屈 ⇄ 😭 哭哭",  "切换演示", 2.9),
        ("expr:cry",            "😭 > < 哭哭表情",    None,      3.7),
        ("expr:hongwen",        "🔥 气鼓鼓红温",      None,      4.6),
    ]
    cards = [VirtualPetDriver(win, m, s) for m, _, _, s in card_specs]
    hero = VirtualPetDriver(win, "hero", 0.0)
    outro_pet = VirtualPetDriver(win, "outro_happy", 0.5)

    card_w, card_h, label_h = 294.0, 344.0, 52.0
    cols, rows = [64.0, 382.0, 700.0], [272.0, 646.0]
    card_rects = [QRectF(cols[c], rows[r], card_w, card_h) for r in range(2) for c in range(3)]
    card_buf = QImage(384, 384, QImage.Format.Format_ARGB32_Premultiplied)
    hero_buf = QImage(840, 840, QImage.Format.Format_ARGB32_Premultiplied)
    f_a = QImage(W, H, QImage.Format.Format_RGBA8888)
    f_b = QImage(W, H, QImage.Format.Format_RGBA8888)
    frame_img = QImage(W, H, QImage.Format.Format_RGBA8888)
    lbl_font = QFont("Microsoft YaHei UI", 16, QFont.Weight.Bold)
    tag_font = QFont("Microsoft YaHei UI", 12, QFont.Weight.Bold)

    def render_main(dst, t):
        p = QPainter(dst)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(0, 0, main_bg)
        for inst, rect, (_, title, tag_txt, _) in zip(cards, card_rects, card_specs):
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(255, 255, 255))
            p.drawRoundedRect(rect, 24, 24)
            card_buf.fill(Qt.GlobalColor.transparent)
            cp = QPainter(card_buf)
            cp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            s = 384.0 / 760.0
            cp.scale(s, s); cp.translate(-132.0, -48.0)
            inst.render_into(cp, t); cp.end()
            p.save()
            clip = QPainterPath(); clip.addRoundedRect(rect, 24, 24); p.setClipPath(clip)
            p.drawImage(QRectF(rect.left(), rect.top(), rect.width(), rect.height() - label_h), card_buf)
            lr = QRectF(rect.left(), rect.bottom() - label_h, rect.width(), label_h)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(bg_soft); p.drawRect(lr)
            p.setFont(lbl_font); p.setPen(out_col); p.drawText(lr, Qt.AlignmentFlag.AlignCenter, title)
            if tag_txt:
                tr = QRectF(rect.right() - 86, rect.top() + 10, 76, 26)
                p.setBrush(text_col); p.drawRoundedRect(tr, 13, 13)
                p.setFont(tag_font); p.setPen(QColor(255, 255, 255)); p.drawText(tr, Qt.AlignmentFlag.AlignCenter, tag_txt)
            p.restore()
            p.setPen(QPen(ring, 3.0)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRoundedRect(rect, 24, 24)
        hero_buf.fill(Qt.GlobalColor.transparent)
        hp = QPainter(hero_buf)
        hp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        hp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        hp.scale(840.0 / pk.canvas_size, 840.0 / pk.canvas_size)
        hero.render_into(hp, t); hp.end()
        p.drawImage(QRectF(1050.0, 128.0, 812.0, 812.0), hero_buf)
        p.end()

    def render_bg_with_pet(dst, bg, t):
        p = QPainter(dst)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(0, 0, bg)
        hero_buf.fill(Qt.GlobalColor.transparent)
        hp = QPainter(hero_buf)
        hp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        hp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        hp.scale(840.0 / pk.canvas_size, 840.0 / pk.canvas_size)
        outro_pet.render_into(hp, t); hp.end()
        p.drawImage(QRectF(1310.0, 305.0, 550.0, 550.0), hero_buf)
        p.end()

    t_spot_end = MAIN_DURATION + SPOTLIGHT_DURATION

    def render_frame(t):
        if t < MAIN_DURATION - FADE_DURATION:
            render_main(frame_img, t)
        elif t < MAIN_DURATION:
            a = (t - (MAIN_DURATION - FADE_DURATION)) / FADE_DURATION
            render_main(f_a, t); render_bg_with_pet(f_b, spot_bg, t)
            p = QPainter(frame_img); p.drawImage(0, 0, f_a); p.setOpacity(a); p.drawImage(0, 0, f_b); p.end()
        elif t < t_spot_end - FADE_DURATION:
            render_bg_with_pet(frame_img, spot_bg, t)
        elif t < t_spot_end:
            a = (t - (t_spot_end - FADE_DURATION)) / FADE_DURATION
            render_bg_with_pet(f_a, spot_bg, t); render_bg_with_pet(f_b, outro_bg, t)
            p = QPainter(frame_img); p.drawImage(0, 0, f_a); p.setOpacity(a); p.drawImage(0, 0, f_b); p.end()
        else:
            render_bg_with_pet(frame_img, outro_bg, t)

    dt = 1.0 / FPS
    if args.preview:
        targets = {int(5.4 * FPS): "main", int(22.5 * FPS): "spotlight", int(28.5 * FPS): "outro"}
        for f in range(max(targets) + 1):
            t = f * dt
            for inst in cards: inst.step(t, dt)
            hero.step(t, dt); outro_pet.step(t, dt)
            if f in targets:
                render_frame(t)
                op = os.path.join(VIDEOS_DIR, f"{pk.id}_preview_{targets[f]}.png")
                frame_img.save(op)
                print("PREVIEW_SAVED:", op)
        return

    out_mp4 = os.path.join(VIDEOS_DIR, f"{pk.id}_桌宠展示视频_1080p60.mp4")
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    nbytes = W * H * 4
    for f in range(TOTAL_FRAMES):
        t = f * dt
        for inst in cards: inst.step(t, dt)
        hero.step(t, dt); outro_pet.step(t, dt)
        render_frame(t)
        ptr = frame_img.constBits(); ptr.setsize(nbytes)
        proc.stdin.write(ptr.asstring(nbytes))
        if (f + 1) % 300 == 0:
            print(f"PROGRESS: {f+1}/{TOTAL_FRAMES} ({(f+1)/FPS:.1f}s)", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        print("FFMPEG_ERR:", proc.stderr.read().decode("utf-8", errors="ignore")[-600:])
        sys.exit(rc)
    print("MP4_DONE:", out_mp4, "MB:", round(os.path.getsize(out_mp4) / (1024 * 1024), 2))

    if args.with_webp:
        out_webp = os.path.join(VIDEOS_DIR, f"{pk.id}_cover.webp")
        subprocess.run([
            "ffmpeg", "-y", "-i", out_mp4,
            "-filter_complex", "[0:v]trim=start=0.8:end=14.8,setpts=PTS-STARTPTS[v1];[0:v]trim=start=20.4:end=24.4,setpts=PTS-STARTPTS[v2];[v1][v2]concat=n=2:v=1:a=0,fps=12,scale=768:432:flags=lanczos[out]",
            "-map", "[out]", "-c:v", "libwebp", "-lossless", "0", "-q:v", "55", "-compression_level", "6", "-loop", "0", "-an", out_webp
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("WEBP_DONE:", out_webp, "MB:", round(os.path.getsize(out_webp) / (1024 * 1024), 2))


if __name__ == "__main__":
    main()
