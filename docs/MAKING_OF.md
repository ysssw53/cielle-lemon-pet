# 🛠️ 幕后制作全流程与技术拆解（0 Live2D / 0 PS 纯代码手搓）

> **总耗时**：约 12 小时  
> **算力消耗**：约 35% Pro 订阅周额度（模型：**Gemini Neon**）＋ **Google Flow（免费）**  
> **全程未使用**：`Live2D Cubism`、`Photoshop（PS）`、`BongoCat`

---

## 一、团队分工

### 🎨 总策划 / 美术监修 / 实机质检：B站 @是邦布特调哦
* 确定《卡拉彼丘》夏日柠檬汐的 Q 版二头身造型、桌面配件（冰柠檬茶、柠檬鼠标垫、WASD 机械键盘）与 6 套动态表情创意；
* 使用 **Google Flow（Nano Banana 3，原生透明 RGBA 出图）** 完成 20+ 张分层部件与 6 套手绘表情的抽卡与精修；
* 全程逐帧把关：排查手臂/袖口穿模、打磨表情节奏与切换丝滑度，并在《卡拉彼丘》实战中验证游戏内联动手感。

### 🐱 程序开发 / 物理绑定 / 打包渲染：芥末泥猫猫（AI 协作）
* 编写统一坐标与画风锁定的拆图提示词、用 Python 自动完成透明边缘清理与袖口空心抠切；
* 从零编写 **Python + PyQt6 60FPS 透明渲染引擎**（`cielle_pet.py`）；
* 解决 FPS 游戏权限隔离与锁准星问题（Win32 Raw Input 独立线程）、极限性能优化（CPU 10.2% → **1.6%**，内存 301MB → **66MB**，GPU **0%**），并离线直出 1080P 60FPS 宣传视频与免安装 EXE 绿包。

---

## 二、4 步诞生全流程

### Step 1：主图定稿 & 原生透明分层
1. 先定稿一张 1:1 的夏日柠檬汐主图，锁定粗深棕描边 + 平涂赛璐璐画风；
2. 基于主图在 Google Flow 中按固定 1:1 坐标逐层拆出 **19 个透明图层**（后发、身体、桌面键鼠、白色鼠标、鼠标臂、键盘臂、前层荷叶袖口、脸部、左右眼白/瞳孔/睫毛/眉毛、微笑嘴、前刘海、柠檬墨镜）与 **7 张手绘表情部件**（打瞌睡脸、独立呼吸鼻涕泡、害羞腮红猫嘴、水汪汪委屈眼、瀑布大哭、气鼓鼓红温部件、`#` 青筋与蒸汽）。
3. **关键细节**：用代码精准掏空左袖口内衬形成 **3D 空心袖口**，并裁掉右臂过高的肩部余量，为后续零穿模打下物理基础。

### Step 2：纯代码 60FPS 动画与物理绑定
放弃 Live2D 繁琐的网格蒙皮，直接用 PyQt6 `QPainter` + 阻尼弹簧系统（`Spring1D`）实现丝滑拟真动效：
* **双臂 2D 解析反向动力学（2-Point Analytical IK）**：
  * 固定肩部锚点在袖口内部（跟随身体呼吸/倾斜），手掌末端精确追踪鼠标坐标或当前按下的键帽坐标；
  * 实时计算两点之间的旋转角与长度缩放，保证无论怎么极限甩鼠标或狂敲键盘，**肩部永不脱袖、手掌永不偏离键鼠**。
* **眼部动态裁剪**：使用 `CompositionMode_SourceAtop` 将瞳孔实时裁剪进眼白遮罩，实现灵动追鼠标，并配合自然眨眼。
* **眨眼掩护切表情（Blink-Masked Swap）**：切入或切出整眼替换型表情（打瞌睡 / 委屈 / 大哭）时，先触发 0.14 秒快速闭眼，在完全闭眼瞬间替换图层再睁开，彻底消灭双层眼睛重影。

### Step 3：FPS 游戏实战适配 & 性能压榨
1. **解决游戏内失灵的两大坑**：
   * **UIPI 权限隔离**：反作弊游戏以管理员运行，桌宠右键「以管理员身份运行」即可读取按键；
   * **FPS 锁准星**：在独立 daemon 线程创建纯 Win32 `HWND_MESSAGE` 隐形窗口，注册 `RIDEV_INPUTSINK` 硬件 Raw Input（避开 PyQt6 `nativeEvent` 在 64 位 Windows 上的崩溃隐患），结合 `GetCursorInfo` 判断光标是否隐藏，做到**桌面绝对追踪 + FPS 锁准星相对甩枪无缝切换**。
2. **从 10.2% CPU / 301MB RAM 优化到 1.6% CPU / 66MB RAM**：
   * **启动时 C++ 级自动紧裁剪（`createAlphaMask` + `QRegion.boundingRect`）**：去掉所有图层周围 80%~97% 的空白透明像素；
   * **眼部迷你缓冲**：左右眼离屏缓冲从全画布缩小到实际眼部包围盒，像素填充量骤降 40 倍；
   * **消除每帧多线程 `QImage.scaled` 风暴**：改为 1.5× 预降采样 Mipmap + `QPainter.drawImage` 单遍抗锯齿直绘，零堆内存分配。

### Step 4：免安装 EXE 打包（PyInstaller）
使用 `--onedir --windowed` 打包并剔除未使用的 `opengl32sw.dll`（约 20MB）及未引用的 Qt 子模块，再对内置 PNG 做无损重压缩，最终压缩包仅 **44.7 MB**：

```powershell
python -m PyInstaller --noconfirm --clean --onedir --windowed `
  --name "夏日柠檬汐桌宠" --icon "cielle_icon.ico" `
  --add-data "layers_clean;layers_clean" `
  --add-data "expressions;expressions" `
  --add-data "cover.png;." --add-data "cielle_icon.ico;." `
  --exclude-module PIL --exclude-module tkinter `
  --exclude-module PyQt6.QtNetwork --exclude-module PyQt6.QtSql `
  --exclude-module PyQt6.QtSvg --exclude-module PyQt6.QtQml `
  --exclude-module PyQt6.QtQuick --exclude-module PyQt6.QtMultimedia `
  --exclude-module PyQt6.QtPrintSupport --exclude-module PyQt6.QtOpenGL `
  cielle_pet.py
```

---

## 三、致谢

感谢所有喜欢《卡拉彼丘》与夏日柠檬汐的小伙伴！如果你基于本项目二创了其他角色的桌宠，欢迎在 GitHub 点个 ⭐ Star 或在 B 站 **@是邦布特调哦** 评论区交流～
