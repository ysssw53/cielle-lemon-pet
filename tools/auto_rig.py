"""
auto_rig.py — 自动扫描角色包内的透明分层 PNG 包围盒，自动估算 IK 锚点与五官枢轴，
写入/更新 character.json，并调用 pet_engine.py 生成 2x2 极限姿态质检图 (qa_check.png)！

用法：
  python tools/auto_rig.py characters/<角色目录名> [--dry-run] [--no-qa]
"""
import os
import sys
import json
import subprocess

from PyQt6.QtGui import QImage, QBitmap, QRegion
from PyQt6.QtWidgets import QApplication

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def alpha_bbox(path: str):
    """Return (x0, y0, x1, y1, cx, cy) of non-transparent pixels in a PNG, or None."""
    if not os.path.isfile(path):
        return None
    img = QImage(path)
    if img.isNull():
        return None
    mask = img.createAlphaMask()
    r = QRegion(QBitmap.fromImage(mask)).boundingRect()
    if r.isEmpty():
        return None
    x0, y0, x1, y1 = float(r.left()), float(r.top()), float(r.right()), float(r.bottom())
    return (x0, y0, x1, y1, (x0 + x1) * 0.5, (y0 + y1) * 0.5)


def auto_detect_layers(layers_dir: str):
    """Match standard role names by prefix or exact filename inside layers/."""
    role_hints = {
        "hair_back": ["01_hair_back", "hair_back"],
        "body": ["04_body", "body"],
        "desk_kb": ["05_desk_kb", "desk_kb"],
        "mouse": ["06_mouse", "mouse"],
        "arm_mouse": ["07_arm_mouse", "arm_mouse"],
        "arm_kb_down": ["08_arm_kb_down", "arm_kb_down"],
        "arm_kb": ["08_arm_kb.png", "08_arm_kb"],
        "sleeves_front": ["09_sleeves_front", "sleeves_front"],
        "face": ["10_face", "face"],
        "eye_l_white": ["11_eye_l_white", "eye_l_white"],
        "eye_r_white": ["12_eye_r_white", "eye_r_white"],
        "eye_l_pupil": ["13_eye_l_pupil", "eye_l_pupil"],
        "eye_r_pupil": ["14_eye_r_pupil", "eye_r_pupil"],
        "eye_l_lash": ["15_eye_l_lash", "eye_l_lash"],
        "eye_r_lash": ["16_eye_r_lash", "eye_r_lash"],
        "brow_l": ["17_brow_l", "brow_l"],
        "brow_r": ["18_brow_r", "brow_r"],
        "mouth_smile": ["20_mouth_smile", "mouth_smile"],
        "hair_front": ["23_hair_front", "hair_front"],
        "ear_l": ["24_ear_l", "ear_l"],
        "ear_r": ["25_ear_r", "ear_r"],
        "head_accessory": ["24_lemon", "24_accessory", "head_accessory", "sunglasses", "hat"],
    }
    files = sorted(f for f in os.listdir(layers_dir) if f.lower().endswith(".png")) if os.path.isdir(layers_dir) else []
    detected = {}
    for role, hints in role_hints.items():
        for fn in files:
            low = fn.lower()
            if any(h in low for h in hints):
                detected[role] = fn
                break
    return detected


def estimate_rig(char_dir: str, layers_map: dict):
    layers_dir = os.path.join(char_dir, "layers")
    expr_dir = os.path.join(char_dir, "expressions")

    def lb(role):
        fn = layers_map.get(role)
        return alpha_bbox(os.path.join(layers_dir, fn)) if fn else None

    face = lb("face")
    body = lb("body")
    mouse = lb("mouse")
    arm_m = lb("arm_mouse")
    arm_k = lb("arm_kb_down") or lb("arm_kb")
    el = lb("eye_l_white")
    er = lb("eye_r_white")
    bl = lb("brow_l")
    br = lb("brow_r")
    mouth = lb("mouth_smile")
    acc = lb("head_accessory")
    ear_l = lb("ear_l")
    ear_r = lb("ear_r")
    bub = alpha_bbox(os.path.join(expr_dir, "expr_sleepy_bubble.png"))

    rig = {
        "head_pivot": [round(face[4], 1), round(face[1] + (face[3] - face[1]) * 0.72, 1)] if face else [512.0, 520.0],
        "body_pivot": [round(body[4], 1), round(body[1] + (body[3] - body[1]) * 0.68, 1)] if body else [520.0, 810.0],
        "mouse_pivot": [round(mouse[4], 1), round(mouse[5], 1)] if mouse else [272.0, 872.0],
        "eye_l_pivot": [round(el[4], 1), round(el[5], 1)] if el else [406.0, 504.0],
        "eye_r_pivot": [round(er[4], 1), round(er[5], 1)] if er else [612.0, 498.0],
        "brow_l_pivot": [round(bl[4], 1), round(bl[5], 1)] if bl else [400.0, 375.0],
        "brow_r_pivot": [round(br[4], 1), round(br[5], 1)] if br else [610.0, 355.0],
        "mouth_pivot": [round(mouth[4], 1), round(mouth[5], 1)] if mouth else [508.0, 592.0],
        "accessory_pivot": [round(acc[4], 1), round(acc[5], 1)] if acc else [510.0, 215.0],
        "ear_l_pivot": [round(ear_l[0] + (ear_l[2] - ear_l[0]) * 0.72, 1), round(ear_l[1] + (ear_l[3] - ear_l[1]) * 0.78, 1)] if ear_l else [340.0, 210.0],
        "ear_r_pivot": [round(ear_r[0] + (ear_r[2] - ear_r[0]) * 0.28, 1), round(ear_r[1] + (ear_r[3] - ear_r[1]) * 0.78, 1)] if ear_r else [685.0, 200.0],
        "sleepy_bubble_pivot": [round(bub[0] + (bub[2] - bub[0]) * 0.72, 1), round(bub[1] + (bub[3] - bub[1]) * 0.32, 1)] if bub else [480.0, 560.0],
    }

    # Left arm (viewer's left -> mouse): shoulder at upper-right, hand over mouse
    if arm_m:
        l_sx = round(arm_m[0] + (arm_m[2] - arm_m[0]) * 0.84, 1)
        l_sy = round(arm_m[1] + (arm_m[3] - arm_m[1]) * 0.16, 1)
        l_hx = round(mouse[4], 1) if mouse else round(arm_m[0] + (arm_m[2] - arm_m[0]) * 0.24, 1)
        l_hy = round(mouse[5] - 25.0, 1) if mouse else round(arm_m[1] + (arm_m[3] - arm_m[1]) * 0.78, 1)
    else:
        l_sx, l_sy, l_hx, l_hy = 400.0, 746.0, 272.0, 845.0

    # Right arm (viewer's right -> keyboard): shoulder at upper-right, paw at lower-left
    if arm_k:
        r_sx = round(arm_k[0] + (arm_k[2] - arm_k[0]) * 0.72, 1)
        r_sy = round(arm_k[1] + (arm_k[3] - arm_k[1]) * 0.16, 1)
        r_hx = round(arm_k[0] + (arm_k[2] - arm_k[0]) * 0.30, 1)
        r_hy = round(arm_k[1] + (arm_k[3] - arm_k[1]) * 0.82, 1)
    else:
        r_sx, r_sy, r_hx, r_hy = 676.0, 752.0, 608.0, 882.0

    rig["left_arm_ik"] = {
        "shoulder": [l_sx, l_sy],
        "hand": [l_hx, l_hy],
        "thickness_scale": 1.04,
        "mouse_range": [22.0, 14.0],
    }
    rig["right_arm_ik"] = {
        "shoulder": [r_sx, r_sy],
        "hand": [r_hx, r_hy],
        "paw_rest": [round(r_hx - 6.0, 1), r_hy],
    }
    return rig


def main():
    args = sys.argv[1:]
    if not args:
        print("用法: python tools/auto_rig.py characters/<角色目录> [--dry-run] [--no-qa]")
        sys.exit(1)

    char_dir = os.path.abspath(args[0])
    dry_run = "--dry-run" in args
    no_qa = "--no-qa" in args

    if not os.path.isdir(char_dir):
        print("错误：目录不存在 ->", char_dir)
        sys.exit(1)

    app = QApplication(sys.argv)
    cfg_path = os.path.join(char_dir, "character.json")
    if os.path.isfile(cfg_path):
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    else:
        cid = os.path.basename(char_dir)
        cfg = {
            "id": cid,
            "name": cid,
            "game": "卡拉彼丘",
            "version": "1.0.0",
            "canvas_size": 1024,
            "icon": "icon.png",
        }

    detected = auto_detect_layers(os.path.join(char_dir, "layers"))
    layers_map = cfg.get("layers", {})
    layers_map.update(detected)
    cfg["layers"] = layers_map

    estimated_rig = estimate_rig(char_dir, layers_map)
    print(f"[auto_rig] 角色: {cfg.get('name')} ({cfg.get('id')})")
    print(f"[auto_rig] 检测到图层数: {len(layers_map)}")
    print(json.dumps(estimated_rig, ensure_ascii=False, indent=2))

    if not dry_run:
        cfg["rig"] = estimated_rig
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        print("[auto_rig] 已更新 ->", cfg_path)

    if not no_qa and not dry_run:
        qa_path = os.path.join(char_dir, "qa_check.png")
        engine_py = os.path.join(ENGINE_DIR, "pet_engine.py")
        rc = subprocess.call([sys.executable, engine_py, "--character", cfg["id"], "--qa-sheet", qa_path])
        if rc == 0:
            print("[auto_rig] 2x2 极限姿态质检图已生成 ->", qa_path)
        else:
            print("[auto_rig] 质检图生成失败，请检查图层完整性！")
            sys.exit(rc)


if __name__ == "__main__":
    main()
