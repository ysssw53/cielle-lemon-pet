# Agent 构建与定制指南（AGENTS）

本文件用于指导本地 AI Agent 快速理解仓库结构、完成源码运行/打包，或帮助用户定制新角色与新表情。

## 仓库结构

- `cielle_pet.py`：单文件核心程序（包含 Win32 `RawInputListener` 后台消息线程、1D 弹簧物理、2D 解析 IK 双臂绑定、眨眼掩护表情状态机与 60FPS `QPainter` 渲染管线）。
- `layers_clean/`：19 张 `1024×1024` 预对齐透明 RGBA 基础分层部件（运行时自动紧裁剪空白透明边以降低内存与像素填充）。
- `expressions/`：7 张 `1024×1024` 预对齐手绘动态表情部件。
- `requirements.txt`：唯一运行时依赖为 `PyQt6`。

## 安全与隐私约束

- 保持**纯本地运行**：不要引入任何联网请求、遥测、账号登录或按键日志落盘逻辑。
- 不要修改用户系统的全局配置或其他应用设置。
- 如需构建独立 EXE，按 `BUILD.md` 中的 `--onedir --windowed` 命令执行，并在打包后验证可正常启动。

## 常见定制入口（`cielle_pet.py`）

- **表情概率与持续时间**：位于 `CiellePetWindow._tick()` 的 `auto_random_expr` 分支。
- **红温阈值与冷静期**：`self.heat > 0.72`、`self.hongwen_duration >= 20.0`、`self.hongwen_cooldown_until = now + 30.0`。
- **双臂 IK 锚点**：位于 `render_scene()` 中左臂 `sx0, sy0 / hx0, hy0` 与右臂 `rsx0, rsy0 / rhx0, rhy0`。
- **按键映射与气泡坐标**：位于文件顶部的 `KEY_MAP` 字典与 `_draw_key_bubble()`。
