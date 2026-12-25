# 构建与打包指南（BUILD）

## 环境要求

- **操作系统**：Windows 10 / Windows 11（64 位）
- **Python**：3.10 ～ 3.12
- **核心依赖**：`PyQt6 >= 6.6.0`（运行源码无需安装 Pillow 或 numpy）

## 1. 从源码运行

```powershell
git clone https://github.com/ysssw53/cielle-lemon-pet.git
cd cielle-lemon-pet
pip install -r requirements.txt
python cielle_pet.py
```

也可以直接双击仓库内的 `启动汐汐桌宠.bat`（后台无黑框启动）。

### 自检离线渲染（验证贴图与引擎）

```powershell
python cielle_pet.py --test-render
```

运行成功后会在当前目录输出 `pet_test_render.png` 并打印 `TEST_RENDER_OK`，确认无缺失图层后删除该测试图即可。

## 2. 打包成免安装 Windows EXE（PyInstaller）

安装 PyInstaller（如需要无损重压 PNG 可额外安装 `Pillow`）：

```powershell
pip install pyinstaller
```

执行精简打包（剔除未使用的 PyQt6 子模块与大体积无关库）：

```powershell
python -m PyInstaller --noconfirm --clean --onedir --windowed `
  --name "夏日柠檬汐桌宠" --icon "cielle_icon.ico" `
  --add-data "layers_clean;layers_clean" `
  --add-data "expressions;expressions" `
  --add-data "cover.png;." --add-data "cielle_icon.ico;." `
  --exclude-module PIL --exclude-module tkinter --exclude-module unittest --exclude-module pydoc `
  --exclude-module PyQt6.QtNetwork --exclude-module PyQt6.QtSql --exclude-module PyQt6.QtSvg `
  --exclude-module PyQt6.QtQml --exclude-module PyQt6.QtQuick --exclude-module PyQt6.QtMultimedia `
  --exclude-module PyQt6.QtPrintSupport --exclude-module PyQt6.QtOpenGL --exclude-module PyQt6.QtDBus `
  --exclude-module PyQt6.QtTest --exclude-module PyQt6.QtXml --exclude-module PyQt6.QtWebSockets `
  cielle_pet.py
```

### 体积瘦身（可选）

打包完成后，可删除 `dist\夏日柠檬汐桌宠\_internal\PyQt6\Qt6\bin\opengl32sw.dll`（本程序为纯 QPainter 2D 软渲染，不使用软件 OpenGL，删除可立即减少约 20 MB 体积）。
