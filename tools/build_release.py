"""
StrinovaPet 一键打包与扩展包构建工具
用法：
  1. 打包完整绿色 EXE + 同时产出【网盘加密包】与【GitHub免加密包】：
       python tools/build_release.py --full --default-char yvette_cookie --password 是邦布特调哦
  2. 仅打包单个轻量角色扩展包（~10~15MB .zip，老玩家直接右键导入秒解锁新角色！）：
       python tools/build_release.py --char-pack yvette_cookie
"""

import os
import sys
import json
import time
import shutil
import zipfile
import argparse
import tempfile
import subprocess

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAR_ROOT = os.path.join(ENGINE_DIR, "characters")
RELEASES_DIR = os.path.join(ENGINE_DIR, "releases")
BANDIZIP_CLI = r"C:\Program Files\Bandizip\bz.exe"


def copy_clean_character(char_id: str, dst_dir: str):
    sdir = os.path.join(CHAR_ROOT, char_id)
    if not os.path.isfile(os.path.join(sdir, "character.json")):
        raise FileNotFoundError(f"未找到角色包：{sdir}")
    os.makedirs(dst_dir, exist_ok=True)
    for fn in ("character.json", "icon.png"):
        fp = os.path.join(sdir, fn)
        if os.path.isfile(fp):
            shutil.copy2(fp, os.path.join(dst_dir, fn))
    for sub in ("layers", "expressions"):
        sub_s = os.path.join(sdir, sub)
        if os.path.isdir(sub_s):
            sub_d = os.path.join(dst_dir, sub)
            os.makedirs(sub_d, exist_ok=True)
            for fn in sorted(os.listdir(sub_s)):
                if fn.lower().endswith(".png") and not fn.lower().endswith(".orig.png"):
                    shutil.copy2(os.path.join(sub_s, fn), os.path.join(sub_d, fn))


def build_char_pack(char_id: str):
    """Build a lightweight ~10-15MB expansion pack .zip for existing players to hot-import!"""
    os.makedirs(RELEASES_DIR, exist_ok=True)
    out_zip = os.path.join(RELEASES_DIR, f"角色扩展包_{char_id}.zip")
    with tempfile.TemporaryDirectory(prefix="sp_cpack_") as tmp:
        cdir = os.path.join(tmp, char_id)
        copy_clean_character(char_id, cdir)
        if os.path.isfile(out_zip):
            os.remove(out_zip)
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as zf:
            for root, _dirs, files in os.walk(cdir):
                for fn in files:
                    full = os.path.join(root, fn)
                    zf.write(full, os.path.relpath(full, tmp))
    with zipfile.ZipFile(out_zip, "r") as zf:
        assert zf.testzip() is None, "扩展包校验失败！"
    print(f"CHAR_PACK_OK: {out_zip} ({os.path.getsize(out_zip)/(1024*1024):.2f} MB)")
    return out_zip


def build_full_release(default_char: str, exe_name: str, password: str, include_chars=None):
    os.makedirs(RELEASES_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sp_build_") as tmp:
        # 1. Build multi-size .ico from default character's icon.png
        ico_path = os.path.join(tmp, "app.ico")
        icon_png = os.path.join(CHAR_ROOT, default_char, "icon.png")
        icon_arg = []
        if os.path.isfile(icon_png):
            try:
                from PIL import Image
                Image.open(icon_png).convert("RGBA").save(
                    ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
                )
                icon_arg = ["--icon", ico_path]
            except Exception as e:
                print("ICO_WARN:", e)

        dist_dir = os.path.join(tmp, "dist")
        work_dir = os.path.join(tmp, "work")
        spec_dir = os.path.join(tmp, "spec")
        excludes = [
            "matplotlib", "numpy", "scipy", "PIL", "tkinter", "unittest", "pydoc",
            "email", "http", "xmlrpc", "multiprocessing",
            "PyQt6.QtWebEngineCore", "PyQt6.QtWebEngineWidgets", "PyQt6.QtNetwork",
            "PyQt6.QtSql", "PyQt6.QtMultimedia", "PyQt6.QtQml", "PyQt6.QtQuick",
            "PyQt6.QtSvg", "PyQt6.QtPrintSupport", "PyQt6.QtOpenGL", "PyQt6.QtOpenGLWidgets",
        ]
        cmd = [
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
            "--name", exe_name, *icon_arg,
            "--distpath", dist_dir, "--workpath", work_dir, "--specpath", spec_dir,
        ]
        for ex in excludes:
            cmd.extend(["--exclude-module", ex])
        cmd.append(os.path.join(ENGINE_DIR, "pet_engine.py"))

        print("Running PyInstaller...", flush=True)
        subprocess.run(cmd, check=True)

        # 2. Assemble release stage folder
        stage_root = os.path.join(tmp, "stage")
        pkg_folder_name = f"{exe_name}_绿包"
        pkg_dir = os.path.join(stage_root, pkg_folder_name)
        shutil.copytree(os.path.join(dist_dir, exe_name), pkg_dir)

        trans_dir = os.path.join(pkg_dir, "_internal", "PyQt6", "Qt6", "translations")
        if os.path.isdir(trans_dir):
            shutil.rmtree(trans_dir)

        # Include selected (or all discovered) character packs cleanly
        allowed = set(include_chars) if include_chars else None
        for entry in sorted(os.listdir(CHAR_ROOT)):
            if allowed is not None and entry not in allowed:
                continue
            if os.path.isfile(os.path.join(CHAR_ROOT, entry, "character.json")):
                copy_clean_character(entry, os.path.join(pkg_dir, "characters", entry))

        clean_settings = {
            "character_id": default_char,
            "pet_size": 340,
            "lock_position": False,
            "show_key_bubble": True,
        }
        with open(os.path.join(pkg_dir, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(clean_settings, f, ensure_ascii=False, indent=2)

        readme = f"""========================================================
  StrinovaPet 多角色键盘桌宠（免安装绿包）
========================================================
免费声明：同人二创，完全免费分享，严禁任何形式倒卖商用！

【1. 启动方法】
- 请完整解压压缩包后再双击【{exe_name}.exe】启动（勿删 _internal 与 characters 文件夹）。
- 玩《卡拉彼丘》请右键程序 →「以管理员身份运行」，游戏画面设「无边框窗口化」。

【2. 特色功能与快捷键】
- Ctrl + Alt + P  ：一键鼠标穿透（再按一次或双击托盘图标恢复）
- Ctrl + 滚轮     ：自由缩放桌宠大小
- Ctrl + Alt + 0~5：手动切换 6 套动态表情
- 右键菜单        ：
    * 👗 切换角色 / 📦 导入轻量角色扩展包 (.zip)
    * ⏱️ 自定义表情持续时间（每个角色独立保存，可一键恢复默认）
    * 🐻 帽子独立微摆（关闭则只晃耳朵）
"""
        with open(os.path.join(pkg_dir, "使用说明（必看）.txt"), "w", encoding="utf-8-sig") as f:
            f.write(readme)

        # 3. Smoke-test compiled EXE (--allow-multi so it doesn't collide with any running pet)
        exe_path = os.path.join(pkg_dir, f"{exe_name}.exe")
        p = subprocess.Popen([exe_path, "--allow-multi"], cwd=pkg_dir)
        time.sleep(2.2)
        alive = (p.poll() is None)
        if alive:
            p.terminate()
            try:
                p.wait(timeout=3)
            except Exception:
                p.kill()
        if not alive:
            raise RuntimeError(f"编译后的 EXE 启动测试失败！exit_code={p.poll()}")
        print("EXE_SMOKE_TEST_OK: True", flush=True)

        # Reset clean settings.json after smoke test
        with open(os.path.join(pkg_dir, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(clean_settings, f, ensure_ascii=False, indent=2)

        # 4. Build Unencrypted ZIP (for GitHub Release)
        zip_plain = os.path.join(RELEASES_DIR, f"{exe_name}_免加密.zip")
        if os.path.isfile(zip_plain):
            os.remove(zip_plain)
        with zipfile.ZipFile(zip_plain, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as zf:
            for root, _dirs, files in os.walk(pkg_dir):
                for fn in files:
                    full = os.path.join(root, fn)
                    zf.write(full, os.path.relpath(full, stage_root))
        with zipfile.ZipFile(zip_plain, "r") as zf:
            assert zf.testzip() is None
        print(f"PLAIN_ZIP_OK: {zip_plain} ({os.path.getsize(zip_plain)/(1024*1024):.2f} MB)")

        # 5. Build Password-Protected ZIP (for Bilibili / Quark Cloud) via Bandizip CLI
        if password:
            if not os.path.isfile(BANDIZIP_CLI):
                print("WARN: 未找到 Bandizip CLI，跳过加密包生成。")
            else:
                zip_enc = os.path.join(RELEASES_DIR, f"{exe_name}_加密.zip")
                if os.path.isfile(zip_enc):
                    os.remove(zip_enc)
                r1 = subprocess.run(
                    [BANDIZIP_CLI, "c", f"-p:{password}", "-l:7", "-y", zip_enc, pkg_folder_name],
                    cwd=stage_root, stdin=subprocess.DEVNULL, capture_output=True, timeout=120
                )
                r2 = subprocess.run(
                    [BANDIZIP_CLI, "t", f"-p:{password}", zip_enc],
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=45
                )
                if r1.returncode != 0 or r2.returncode != 0:
                    raise RuntimeError(f"Bandizip 加密/校验失败 rc1={r1.returncode} rc2={r2.returncode}")
                print(f"ENCRYPTED_ZIP_OK: {zip_enc} ({os.path.getsize(zip_enc)/(1024*1024):.2f} MB)")


def main():
    ap = argparse.ArgumentParser(description="StrinovaPet 一键打包与轻量角色扩展包工具")
    ap.add_argument("--full", action="store_true", help="编译完整 EXE 并产出免加密 + 加密双压缩包")
    ap.add_argument("--default-char", default="yvette_cookie", help="默认启动角色 ID")
    ap.add_argument("--exe-name", default="StrinovaPet_双角色键盘桌宠", help="输出 EXE 与压缩包前缀名")
    ap.add_argument("--password", default="", help="可选网盘加密包密码（如 是邦布特调哦）")
    ap.add_argument("--char-pack", default="", help="仅打包指定角色为 ~10MB 轻量扩展包 (.zip)")
    ap.add_argument("--chars", default="", help="逗号分隔指定要打进全量包的角色 ID 列表（留空则打包全部）")
    args = ap.parse_args()

    if args.char_pack:
        build_char_pack(args.char_pack)
    elif args.full:
        inc = [s.strip() for s in args.chars.split(",") if s.strip()] if args.chars else None
        build_full_release(args.default_char, args.exe_name, args.password, include_chars=inc)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
