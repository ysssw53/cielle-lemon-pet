"""
new_character.py — 一键初始化新角色包目录 + 生成专属 Google Flow 拆图提示词清单！

用法：
  python tools/new_character.py --id michele --name "米雪儿" --theme blue
可选主题色：lemon | blue | pink | purple | mint | crimson
"""
import os
import sys
import json
import argparse

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHARACTERS_DIR = os.path.join(ENGINE_DIR, "characters")

THEME_PRESETS = {
    "lemon": {
        "bubble_outline": [82, 43, 36],
        "bubble_ring": [255, 212, 71],
        "bubble_bg": [255, 251, 232],
        "bubble_text": [242, 134, 48],
        "key_glow_outer": [255, 224, 58],
        "key_glow_inner": [255, 248, 160],
    },
    "blue": {
        "bubble_outline": [36, 52, 86],
        "bubble_ring": [96, 184, 255],
        "bubble_bg": [238, 248, 255],
        "bubble_text": [42, 118, 226],
        "key_glow_outer": [88, 182, 255],
        "key_glow_inner": [196, 234, 255],
    },
    "pink": {
        "bubble_outline": [88, 40, 58],
        "bubble_ring": [255, 148, 188],
        "bubble_bg": [255, 242, 248],
        "bubble_text": [228, 76, 134],
        "key_glow_outer": [255, 140, 188],
        "key_glow_inner": [255, 214, 232],
    },
    "purple": {
        "bubble_outline": [56, 38, 86],
        "bubble_ring": [178, 136, 255],
        "bubble_bg": [248, 242, 255],
        "bubble_text": [126, 74, 224],
        "key_glow_outer": [174, 132, 255],
        "key_glow_inner": [226, 210, 255],
    },
    "mint": {
        "bubble_outline": [34, 72, 62],
        "bubble_ring": [98, 222, 186],
        "bubble_bg": [238, 255, 248],
        "bubble_text": [34, 158, 124],
        "key_glow_outer": [92, 224, 186],
        "key_glow_inner": [198, 255, 236],
    },
    "crimson": {
        "bubble_outline": [84, 32, 36],
        "bubble_ring": [255, 112, 112],
        "bubble_bg": [255, 242, 242],
        "bubble_text": [216, 56, 64],
        "key_glow_outer": [255, 108, 108],
        "key_glow_inner": [255, 206, 206],
    },
}


def build_prompt_guide(name: str, game: str) -> str:
    return f"""# 🎨 {name}（{game}）· Google Flow 1:1 透明拆图提示词清单

> **通用铁律**：
> 1. 所有图层均以 **Step 0 定稿主图** 为参考图，在 Google Flow（Nano Banana 3）中保持 **1:1 比例 + 原生透明 RGBA 背景** 出图；
> 2. 拆完直接按下方文件名丢进 `layers/` 和 `expressions/` 文件夹，再运行 `python tools/auto_rig.py characters/<id>` 即可自动算好全部 IK 锚点并生成质检图！

---

## Step 0 · 先用「角色三视图 + 汐汐坐姿构图参考」生成 1:1 主图
> 上传：**{name} 的三视图** + **夏日柠檬汐主图（锁定二头身比例、桌面、鼠标垫、WASD 键盘位置）**

```text
2D flat cel-shaded anime chibi illustration with thick dark-brown outlines, 1:1 square canvas, pure transparent RGBA background. Draw the character {name} from the attached turnaround sheet in the EXACT same chibi BongoCat sitting-at-desk composition, proportions, head size, desk angle, left-side mousepad + white mouse, and right-side tilted WASD keyboard as the reference layout. Replace the outfit, hairstyle, eyes, and desk accessories to faithfully match {name}. Make sure the WASD keycaps are clearly readable facing the viewer's direction.
```

---

## Step 1 · 基础分层拆图（保存到 `layers/`，每次只上传 Step 0 主图）

1. **`01_hair_back.png`**（后发）
   `Extract ONLY the back hair behind the head and shoulders onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background. Keep thick dark-brown outlines and flat 2D chibi cel-shading.`
2. **`04_body.png`**（上半身躯干，去掉双臂与头）
   `Extract ONLY the character's upper torso and outfit behind the desk (remove head, hair, both arms, desk, mouse, and keyboard) onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
3. **`05_desk_kb.png`**（桌面 + 摆件 + 鼠标垫 + 键盘，去掉人物和白色鼠标）
   `Extract ONLY the white desk surface, desk drink/prop, mousepad, and WASD keyboard (completely remove the character, hands, and white mouse) onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
4. **`06_mouse.png`**（白色鼠标）
   `Extract ONLY the cute white computer mouse onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
5. **`07_arm_mouse.png`**（画面左侧操作鼠标的手臂与手掌）
   `2D Live2D game asset on a 1:1 pure transparent RGBA background, flat cel-shaded anime chibi illustration with thick dark-brown outlines: extract ONLY the chibi left arm and mitten paw resting on the mouse on the viewer's left side of the attached image, keeping exact coordinates and scale.`
6. **`08_arm_kb.png`**（画面右侧敲键盘的手臂与手掌）
   `2D Live2D game asset on a 1:1 pure transparent RGBA background, flat cel-shaded anime chibi illustration with thick dark-brown outlines: extract ONLY the chibi right arm and mitten paw hovering over the keyboard on the viewer's right side of the attached image, keeping exact coordinates and scale.`
7. **`09_sleeves_front.png`**（可选：前层袖口，用于 3D 空心套袖）
   `Extract ONLY the front ruffled sleeves covering the shoulders onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
8. **`10_face.png`**（纯脸底，去掉眼睛、眉毛、嘴巴和前刘海）
   `Extract ONLY the clean chibi head/face skin base and ears (completely remove eyes, eyebrows, mouth, blush, and front bangs) onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
9. **`11_eye_l_white.png` / `12_eye_r_white.png`**（左右眼白）
   `Extract ONLY the left/right white sclera shape of the eye onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
10. **`13_eye_l_pupil.png` / `14_eye_r_pupil.png`**（左右瞳孔）
    `Extract ONLY the left/right colorful iris and pupil highlights onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
11. **`15_eye_l_lash.png` / `16_eye_r_lash.png`**（左右睫毛眼框）
    `Extract ONLY the left/right upper and lower dark eyelash outline onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
12. **`17_brow_l.png` / `18_brow_r.png`**（左右眉毛）
    `Extract ONLY the left/right eyebrow onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
13. **`20_mouth_smile.png`**（默认微笑嘴）
    `Extract ONLY the open happy smiling chibi mouth onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
14. **`23_hair_front.png`**（前刘海与鬓角）
    `Extract ONLY the front bangs and side hair locks in front of the face onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`
15. **`24_accessory.png`**（可选：头顶墨镜 / 帽子 / 发饰）
    `Extract ONLY the headwear / hair accessory on top of the head onto the exact same 1:1 canvas coordinates and scale, pure transparent RGBA background.`

---

## Step 2 · 5 套手绘动态表情拆图（保存到 `expressions/`）

1. **困困打瞌睡**：`expr_sleepy_face.png`（闭眼 + 哈欠小嘴）+ `expr_sleepy_bubble.png`（独立半透明呼吸鼻涕泡）
2. **害羞脸红**：`expr_blush_parts.png`（只含深红腮红、害羞八字眉、猫嘴 ω，**不要画眼睛**，留给活眼追鼠标！）
3. **水汪汪委屈**：`expr_teary.png`（含泪大眼 + 委屈波浪嘴 + 眉毛）
4. **`> <` 瀑布大哭**：`expr_cry.png`（`> <` 紧闭双眼 + 两条蓝色瀑布眼泪 + 大哭张嘴）
5. **气鼓鼓红温**：`expr_hongwen_parts.png`（生气倒八字眉 + 鼓腮撅嘴 + 脸红，**不要画眼睛**）+ `expr_hongwen_fx.png`（头顶 `#` 青筋 + 脸颊两侧白色蒸汽）

---

## Step 3 · 一键自动绑定并预览！

```powershell
python tools/auto_rig.py characters/<你的角色id>
```
生成 `qa_check.png` 检查无穿模后，打开桌宠右键 **「👗 切换角色」** 即可秒切新角色！
"""


def main():
    parser = argparse.ArgumentParser(description="初始化新角色包目录与拆图提示词清单")
    parser.add_argument("--id", required=True, help="角色英文ID（如 michele, kokona, celestia）")
    parser.add_argument("--name", required=True, help="角色中文显示名（如 米雪儿）")
    parser.add_argument("--game", default="卡拉彼丘", help="所属游戏名")
    parser.add_argument("--theme", default="blue", choices=sorted(THEME_PRESETS.keys()), help="按键气泡主题色")
    args = parser.parse_args()

    char_dir = os.path.join(CHARACTERS_DIR, args.id)
    os.makedirs(os.path.join(char_dir, "layers"), exist_ok=True)
    os.makedirs(os.path.join(char_dir, "expressions"), exist_ok=True)

    cfg = {
        "id": args.id,
        "name": args.name,
        "game": args.game,
        "version": "1.0.0",
        "canvas_size": 1024,
        "icon": "icon.png",
        "theme": THEME_PRESETS[args.theme],
        "layers": {
            "hair_back": "01_hair_back.png",
            "body": "04_body.png",
            "desk_kb": "05_desk_kb.png",
            "mouse": "06_mouse.png",
            "arm_mouse": "07_arm_mouse.png",
            "arm_kb": "08_arm_kb.png",
            "sleeves_front": "09_sleeves_front.png",
            "face": "10_face.png",
            "eye_l_white": "11_eye_l_white.png",
            "eye_r_white": "12_eye_r_white.png",
            "eye_l_pupil": "13_eye_l_pupil.png",
            "eye_r_pupil": "14_eye_r_pupil.png",
            "eye_l_lash": "15_eye_l_lash.png",
            "eye_r_lash": "16_eye_r_lash.png",
            "brow_l": "17_brow_l.png",
            "brow_r": "18_brow_r.png",
            "mouth_smile": "20_mouth_smile.png",
            "hair_front": "23_hair_front.png",
            "head_accessory": "24_accessory.png",
        },
        "arm_kb_trim_y": None,
        "rig": {
            "head_pivot": [512.0, 520.0],
            "body_pivot": [520.0, 810.0],
            "mouse_pivot": [272.0, 872.0],
            "eye_l_pivot": [406.0, 504.0],
            "eye_r_pivot": [612.0, 498.0],
            "brow_l_pivot": [400.0, 375.0],
            "brow_r_pivot": [610.0, 355.0],
            "mouth_pivot": [508.0, 592.0],
            "accessory_pivot": [510.0, 215.0],
            "sleepy_bubble_pivot": [480.0, 560.0],
            "left_arm_ik": {"shoulder": [400.0, 746.0], "hand": [272.0, 845.0], "thickness_scale": 1.04, "mouse_range": [22.0, 14.0]},
            "right_arm_ik": {"shoulder": [676.0, 752.0], "hand": [608.0, 882.0], "paw_rest": [602.0, 882.0]},
        },
        "behavior": {
            "default_weight": 0.50,
            "default_duration": 8.0,
            "idle_sleepy_seconds": 45.0,
            "hongwen_heat_threshold": 0.72,
            "hongwen_max_duration": 20.0,
            "hongwen_cooldown": 30.0,
        },
        "expressions": [
            {"id": "sleepy", "label": "😴 困困打瞌睡 + 呼吸鼻涕泡", "hotkey_digit": "1", "mode": "replace_eyes", "weight": 0.10, "duration": 6.0, "face_file": "expr_sleepy_face.png", "bubble_file": "expr_sleepy_bubble.png"},
            {"id": "blush", "label": "😳 害羞斜眼脸红", "hotkey_digit": "2", "mode": "overlay", "weight": 0.10, "duration": 6.0, "parts_file": "expr_blush_parts.png"},
            {"id": "teary", "label": "🥺 水汪汪委屈含泪", "hotkey_digit": "3", "mode": "replace_eyes", "weight": 0.10, "duration": 6.0, "face_file": "expr_teary.png"},
            {"id": "cry", "label": "😭 > < 瀑布大哭", "hotkey_digit": "4", "mode": "replace_eyes", "weight": 0.10, "duration": 6.0, "face_file": "expr_cry.png"},
            {"id": "hongwen", "label": "🔥 气鼓鼓红温冒热气", "hotkey_digit": "5", "mode": "overlay", "weight": 0.10, "duration": 6.0, "parts_file": "expr_hongwen_parts.png", "fx_file": "expr_hongwen_fx.png"},
        ],
    }

    cfg_path = os.path.join(char_dir, "character.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    guide_path = os.path.join(char_dir, "拆图提示词清单.md")
    with open(guide_path, "w", encoding="utf-8") as f:
        f.write(build_prompt_guide(args.name, args.game))

    print("NEW_CHAR_READY:", char_dir)
    print("  - 配置文件:", cfg_path)
    print("  - 拆图提示词:", guide_path)


if __name__ == "__main__":
    main()
