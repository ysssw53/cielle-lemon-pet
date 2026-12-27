"""
StrinovaPet Automated Bug & Clipping Self-Check Logger (qa_bug_check.py)
自动检测桌宠角色的：
  1. 图层尺寸/透明通道异常（假白底、绿幕残留、非 1024x1024 错位）
  2. 抠图悬浮残渣/杂色孤岛（Stray dust islands）
  3. 穿模与遮挡风险（前发刘海遮挡大哭眼泪/红温青筋比例、手掌/光环出画裁切）
  4. 极限姿态断臂/裂缝自检（甩鼠最左/最右、按 1/A/G/Z 时肩-腕连续性检测）
并将完整自检报告写入 characters/<char_id>/qa_bug_report.log ！

用法：
    python tools/qa_bug_check.py --character yvette_cookie
"""

import argparse
import datetime
import json
import math
import os
import sys

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHARACTERS_DIR = os.path.join(ENGINE_DIR, "characters")
sys.path.insert(0, ENGINE_DIR)

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter, QColor
from PyQt6.QtWidgets import QApplication

import pet_engine as pe


def _alpha_stats(img: QImage):
    """Return (opaque_count, green_fringe_count, edge_touch_dict, bbox, coarse_islands)."""
    w, h = img.width(), img.height()
    ptr = img.constBits()
    ptr.setsize(h * img.bytesPerLine())
    bpl = img.bytesPerLine()
    raw = bytes(ptr)

    opaque = 0
    green_fringe = 0
    touch = {"top": 0, "bottom": 0, "left": 0, "right": 0}
    min_x, min_y, max_x, max_y = w, h, -1, -1

    # 32x32 coarse grid occupancy (each cell 32x32 px) to detect far-flung dust islands fast
    gw, gh = max(1, w // 32), max(1, h // 32)
    grid = [[0] * gw for _ in range(gh)]

    # Sample every 2nd pixel for fast <40ms scan per 1024x1024 layer, exact on borders
    for y in range(0, h, 2):
        row_off = y * bpl
        gy = min(gh - 1, y // 32)
        for x in range(0, w, 2):
            off = row_off + x * 4
            b, g, r, a = raw[off], raw[off + 1], raw[off + 2], raw[off + 3]
            if a > 16:
                opaque += 1
                grid[gy][min(gw - 1, x // 32)] += 1
                if x < min_x: min_x = x
                if x > max_x: max_x = x
                if y < min_y: min_y = y
                if y > max_y: max_y = y
                # Detect bright green chroma-key leftover (#00FF00 fringe)
                if g > 175 and g > r + 55 and g > b + 55:
                    green_fringe += 1

    # Exact 1px border clip scan
    for x in range(w):
        if raw[x * 4 + 3] > 32:
            touch["top"] += 1
        if raw[(h - 1) * bpl + x * 4 + 3] > 32:
            touch["bottom"] += 1
    for y in range(h):
        if raw[y * bpl + 3] > 32:
            touch["left"] += 1
        if raw[y * bpl + (w - 1) * 4 + 3] > 32:
            touch["right"] += 1

    # Connected components on 32x32 coarse grid (8-neighbor)
    visited = [[False] * gw for _ in range(gh)]
    comps = []
    for gy in range(gh):
        for gx in range(gw):
            if grid[gy][gx] > 0 and not visited[gy][gx]:
                q = [(gx, gy)]
                visited[gy][gx] = True
                cells = []
                total_pts = 0
                while q:
                    cx, cy = q.pop()
                    cells.append((cx, cy))
                    total_pts += grid[cy][cx]
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            nx, ny = cx + dx, cy + dy
                            if 0 <= nx < gw and 0 <= ny < gh and not visited[ny][nx] and grid[ny][nx] > 0:
                                visited[ny][nx] = True
                                q.append((nx, ny))
                comps.append((total_pts, cells))
    comps.sort(key=lambda t: t[0], reverse=True)
    bbox = (min_x, min_y, max_x, max_y) if max_x >= 0 else None
    return opaque, green_fringe, touch, bbox, comps


def _mask_overlap_ratio(fg_img: QImage, occluder_img: QImage) -> float:
    """Fraction of fg_img visible pixels covered by occluder_img (alpha > 120)."""
    w, h = fg_img.width(), fg_img.height()
    if occluder_img.width() != w or occluder_img.height() != h:
        return 0.0
    p1 = fg_img.constBits(); p1.setsize(h * fg_img.bytesPerLine()); r1 = bytes(p1); b1 = fg_img.bytesPerLine()
    p2 = occluder_img.constBits(); p2.setsize(h * occluder_img.bytesPerLine()); r2 = bytes(p2); b2 = occluder_img.bytesPerLine()
    fg_cnt = 0
    occ_cnt = 0
    for y in range(0, h, 2):
        o1, o2 = y * b1, y * b2
        for x in range(0, w, 2):
            if r1[o1 + x * 4 + 3] > 64:
                fg_cnt += 1
                if r2[o2 + x * 4 + 3] > 128:
                    occ_cnt += 1
    return (occ_cnt / fg_cnt) if fg_cnt > 0 else 0.0


def run_bug_check(char_id: str) -> int:
    char_dir = os.path.join(CHARACTERS_DIR, char_id)
    cfg_path = os.path.join(char_dir, "character.json")
    log_path = os.path.join(char_dir, "qa_bug_report.log")

    lines = []
    warns = 0
    fails = 0

    def log(level: str, msg: str):
        nonlocal warns, fails
        if level == "WARN":
            warns += 1
        elif level == "FAIL":
            fails += 1
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [{level:<4}] {msg}"
        lines.append(line)
        print(line)

    log("INFO", f"=== StrinovaPet 穿模与素材 Bug 自动自检开始: {char_id} ===")
    if not os.path.isfile(cfg_path):
        log("FAIL", f"未找到角色配置文件: {cfg_path}")
        return 1

    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    expected_sz = int(cfg.get("canvas_size", 1024))
    layers_cfg = cfg.get("layers", {})
    ldir = os.path.join(char_dir, "layers")
    edir = os.path.join(char_dir, "expressions")

    # 1. Layer Integrity, Resolution, Chroma Fringe & Stray Dust Scan
    loaded_imgs = {}
    for role, fname in layers_cfg.items():
        if not fname:
            continue
        fpath = os.path.join(ldir, fname)
        if not os.path.isfile(fpath):
            log("FAIL", f"缺失基础图层 [{role}]: {fpath}")
            continue
        im = QImage(fpath).convertToFormat(QImage.Format.Format_ARGB32)
        if im.isNull():
            log("FAIL", f"图层无法读取 [{role}]: {fname}")
            continue
        loaded_imgs[role] = im
        if im.width() != expected_sz or im.height() != expected_sz:
            log("FAIL", f"图层尺寸不对齐 [{fname}]: {im.width()}x{im.height()} != {expected_sz}x{expected_sz}")
        op, gf, touch, bbox, comps = _alpha_stats(im)
        if op == 0:
            log("FAIL", f"图层完全空白透明 [{fname}]")
        elif op > (expected_sz * expected_sz // 4) * 0.92:
            log("FAIL", f"图层疑似未抠透明底（不透明率 >92%）[{fname}]")
        if gf > 35:
            log("WARN", f"图层检测到疑似绿幕残留像素 ({gf*4} px) [{fname}]")
        # Dust check for single-piece layers
        if role in ("arm_mouse", "arm_kb", "arm_kb_down", "mouse", "ear_l", "ear_r", "head_accessory"):
            tiny_islands = [c for c in comps[1:] if c[0] <= 6]
            if tiny_islands:
                cell_x, cell_y = tiny_islands[0][1][0]
                log("WARN", f"图层存在悬浮抠图残渣孤岛 ({len(tiny_islands)} 处，首处约在 x≈{cell_x*32}, y≈{cell_y*32}) [{fname}]")

    log("PASS", f"基础图层扫描完成（共校验 {len(loaded_imgs)} 张 PNG）")

    # 2. Expression Hair-Occlusion / Clipping Check (防止大哭眼泪被前发挡住、青筋撞发卡!)
    hair_front = loaded_imgs.get("hair_front")
    for ex in cfg.get("expressions", []):
        ex_id = ex.get("id", "?")
        for fk, fname in ex.items():
            if not fk.endswith("_file") or not fname:
                continue
            fpath = os.path.join(edir, fname)
            if not os.path.isfile(fpath):
                log("FAIL", f"缺失表情图层 [{ex_id}.{fk}]: {fpath}")
                continue
            eim = QImage(fpath).convertToFormat(QImage.Format.Format_ARGB32)
            if eim.width() != expected_sz or eim.height() != expected_sz:
                log("FAIL", f"表情尺寸不对齐 [{fname}]: {eim.width()}x{eim.height()}")
            op, gf, _t, _bb, comps = _alpha_stats(eim)
            if gf > 20:
                log("WARN", f"表情检测到绿幕残留 ({gf*4} px) [{fname}]")
            # Note: fx_file draws ABOVE hair_front; face_file/parts_file draws BELOW hair_front!
            if hair_front is not None and fk != "fx_file":
                occ_ratio = _mask_overlap_ratio(eim, hair_front)
                if occ_ratio > 0.30:
                    log("WARN", f"穿模遮挡预警：表情 [{fname}] 有 {occ_ratio*100:.1f}% 像素被前发刘海遮挡（检查眼泪/腮红是否被头发挡住）！")
                else:
                    log("PASS", f"表情遮挡自检通过 [{fname}]（前发重叠率 {occ_ratio*100:.1f}%）")

    # 3. Offscreen Extreme-Pose Clipping & Arm Continuity Check
    win = pe.GenericPetWindow(initial_char_id=char_id, headless=True)
    win.hide()
    win._rebuild_mipmaps(1024)
    by_lbl = {lbl: pos for _vk, (lbl, pos) in win.pack.key_map.items()}
    prx, pry = win.pack.r_paw_rest

    poses = [
        ("Idle_待机",       0.0,  0.0, None,  False, 0.0),
        ("Mouse_甩鼠最左", -1.0,  0.0, None,  True,  0.0),
        ("Mouse_甩鼠最右",  1.0,  0.0, None,  True,  0.0),
        ("Key_远端数字1",   0.0,  0.0, "1",   True,  1.0),
        ("Key_近端字母A",   0.0,  0.0, "A",   True,  1.0),
        ("Key_内弯字母G",   0.0,  0.0, "G",   True,  1.0),
        ("Key_边角字母Z",   0.0,  0.0, "Z",   True,  1.0),
    ]

    frame = QImage(1024, 1024, QImage.Format.Format_ARGB32_Premultiplied)
    lsx, lsy = win.pack.l_shoulder
    lhx0, lhy0 = win.pack.l_hand
    rsx, rsy = win.pack.r_shoulder
    rhx0, rhy0 = win.pack.r_hand

    for pname, cx, cy, kname, ext, press in poses:
        win.cur_x, win.cur_y = cx, cy
        win.head_x_spring.pos, win.head_y_spring.pos = cx, cy
        win.active_expr = None
        win.expr_alpha = 0.0
        win.kb_arm_extended = ext
        win.kb_press_val = press
        if kname and kname in by_lbl:
            kx, ky = by_lbl[kname]
            win.active_key_pos = (float(kx), float(ky))
            win.active_key_label = kname
            win.bubble_alpha = 0.0
            win.kb_cur_dx = pe.clamp((kx - prx) * 0.34, -30.0, 30.0)
            win.kb_cur_dy = pe.clamp((ky - pry) * 0.30 + 6.0, -16.0, 22.0)
        else:
            win.active_key_label = ""
            win.bubble_alpha = 0.0
            win.kb_cur_dx = 0.0
            win.kb_cur_dy = -5.0 if ext else 0.0

        frame.fill(Qt.GlobalColor.transparent)
        p = QPainter(frame)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        win.render_scene(p)
        p.end()

        raw_f = frame.convertToFormat(QImage.Format.Format_ARGB32)
        _op, _gf, touch, _bb, _cp = _alpha_stats(raw_f)
        # Top/Left/Right canvas clipping check (head halo / wings / mouse paw cut off by 1024 border!)
        if touch["top"] > 8:
            log("WARN", f"出画裁切预警 [{pname}]：头顶/光环触碰画布上边界 ({touch['top']} px)，晃动时可能被削顶！")
        if touch["left"] > 12 or touch["right"] > 12:
            log("WARN", f"出画裁切预警 [{pname}]：左右两侧触碰画布边界 (L={touch['left']} px, R={touch['right']} px)！")

        # Arm centerline continuity check (sample 16 points from shoulder -> live hand; ensure zero transparent break!)
        mx_rng, my_rng = win.pack.mouse_range
        lhx = lhx0 + cx * mx_rng
        lhy = lhy0 + cy * my_rng
        gaps_l = 0
        for s_i in range(2, 15):
            u = s_i / 16.0
            px = int(pe.clamp(lsx + (lhx - lsx) * u, 0, 1023))
            py = int(pe.clamp(lsy + (lhy - lsy) * u, 0, 1023))
            if QColor.fromRgba(raw_f.pixel(px, py)).alpha() < 32:
                gaps_l += 1
        if gaps_l > 0:
            log("FAIL", f"断臂/穿模裂缝检测 [{pname}]：左手肩→腕轴线发现 {gaps_l} 处透明断裂空洞！")

        if ext:
            rhx = rhx0 + win.kb_cur_dx
            rhy = rhy0 + win.kb_cur_dy
            gaps_r = 0
            for s_i in range(2, 15):
                u = s_i / 16.0
                px = int(pe.clamp(rsx + (rhx - rsx) * u, 0, 1023))
                py = int(pe.clamp(rsy + (rhy - rsy) * u, 0, 1023))
                if QColor.fromRgba(raw_f.pixel(px, py)).alpha() < 32:
                    gaps_r += 1
            if gaps_r > 0:
                log("FAIL", f"断臂/穿模裂缝检测 [{pname}]：右手肩→腕轴线发现 {gaps_r} 处透明断裂空洞！")

    win.close()
    status = "PASS" if (fails == 0 and warns == 0) else ("WARN" if fails == 0 else "FAIL")
    log(status, f"=== 自检完成: FAIL={fails}, WARN={warns} | 日志已写入 {log_path} ===")

    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 1 if fails > 0 else 0


def main():
    ap = argparse.ArgumentParser(description="StrinovaPet 穿模与素材 Bug 自动自检日志工具")
    ap.add_argument("--character", required=True, help="角色目录 ID，例如 yvette_cookie 或 robin_star")
    args = ap.parse_args()
    app = QApplication(sys.argv)
    code = run_bug_check(args.character)
    sys.exit(code)


if __name__ == "__main__":
    main()
