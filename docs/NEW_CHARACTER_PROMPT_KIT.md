# StrinovaPet 新角色标准化出图与制作 SOP（Google Flow Prompt Kit）

> 沉淀自「夏日柠檬汐」「熊熊曲奇伊薇特」与「晴霄涡灵·忧雾（蜗蜗，46 分钟最速传说）」三次实战踩坑经验。
> 核心原则：**源头一次画对，后期少修 2 小时；手臂绝不硬切袖口，交给 v2.2 引擎的连续弯曲 / 局部 24 三角网格蒙皮自动驱动。**

---

## 零、用 Google Flow 免费额度生图与拆图（零成本实操）

推荐直接在 **[Google Flow](https://flow.google.com/)** 完成全部主图生成与 1:1 分层拆图：

- **免费额度**：标准 Google 账号（支持地区、满 18 岁）每天自带 **50 个免费额度**（当日重置不累计），Pro 会员另有每月 1,000 点数，且**普通静态生图 / 改图目前基本不扣视频点数**，非常适合拿来画 Q 版主图与逐层剥离。
- **最省时间工作流（实测 45 分钟从零做完一只完整新角色）**：
  1. **抽 1 张完美 `master.png`（1024×1024 纯白底）**：先上传角色三视图/立绘，定好画风、桌面高度、4 排紧凑键盘与双臂姿态；局部小元素（如挂坠、桌边小宠）若没抽中，只需单抽局部覆盖即可，无需整张重来。
  2. **1:1 像素锁定逐层剥离（严禁 2×2 四宫格！）**：每一步只上传 `master.png`，要求 `STRICT 1:1 PIXEL-LOCKED ERASURE (DO NOT zoom in, DO NOT enlarge, exact same 1024x1024 coordinates)`，把不需要的部分擦成透明或纯绿/纯白。
  3. **左右对称部件合并抽 + 右手自动镜像**：眼白、瞳孔、睫毛、眉毛、双耳/触角都「原地左右一起留在一张图里」，本地脚本 1 秒按中线切左右；右手敲键臂直接把左手 `07_arm_mouse.png` 水平翻转对齐，省近一半抽卡次数且 100% 对称。
  4. **自动穿模自检**：素材放进 `characters/<角色ID>/` 后立刻跑 `python tools/qa_bug_check.py --character <角色ID>`，确保 `FAIL=0, WARN=0` 再打包。

---

## 一、主图（`master.png`）四大黄金红线

在 Google Flow 生成主图时，务必检查下面 4 条全部满足再进入拆图环节：

1. **桌面/控制台贴近胸口高度**：桌面上沿位于角色胸口偏下位置（参考 Bongo Cat 构图），避免桌面太低导致手臂悬空或太高挡住衣服特征。
2. **按键区紧凑 4 排、不要多余空方块**：键盘/全息面板只画紧凑的 4 排主要按键（数字 `1234` + `QWER` + `ASDF` + `ZXCV`），**严禁**在字母区上方多画一排装饰性的无字大空框（否则按 `1/2/3/4` 时手臂会被拉得极长）。
3. **键帽字母朝向角色**：键帽上的 `WASD` 等文字应朝向角色本人（面向屏幕上方略带透视倾斜），视觉更自然。
4. **若要做「双形态/换装开关」（如戴帽/脱帽、换外套）**：必须在主图阶段就让 AI **基于同一构图同时出两版对齐底图**，不要后期靠“凭空擦除帽子/外套”补画，否则极易暴露多余发际线或色差。

### 主图参考提示词模板（直接复制修改 `[方括号]` 内容）

```text
Cute 2D chibi anime desk pet illustration in clean cel-shaded Bongo Cat style, pure solid bright chroma green background (#00FF00), front-facing bust-up view.
Character: [角色名称与服装特征，如：Yvette in Bear Cookie knit brown cardigan with bear-ear hood and cream ruffle collar], sitting directly behind a sleek [桌面/控制台描述，如：deep navy-blue holographic console desk] raised up to her lower chest level.
On the right side of the desk is a compact 4-row keyboard/keypad with clean glowing keycaps (NO extra blank boxes or spacer rows above the number keys, keycap letters facing toward the character).
Her left hand rests naturally on the left mouse/trackpad area, and her right hand rests slightly above the right keyboard area.
Clean bold dark-brown outlines, flat cel shading, crisp edges, no drop shadows, no background clutter, no text watermarks.
```

---

## 二、分层拆图清单（严禁四宫格 · 必须 1:1 原坐标剥离！）

> 🚨 **铁律（知更鸟实战踩坑教训）**：**绝对不要用「2×2 四宫格」一次抽 4 个主图层或表情！** 四宫格会强迫 AI 把零件缩小重排、自由发挥重画脸型与眼嘴间距，拼回 1024×1024 后会出现黑洞缝隙、脸型走形和嘴巴掉到下巴外面。
> ✅ **正确提速法（小熊 100% 还原同款）**：每一张都保持 **1:1 原坐标剥离**（`exact same 1:1 canvas coordinates and scale`）；只把**左右对称成对部件**（双眼白、双瞳孔、双睫毛、双眉毛、双耳/双小翅膀）**原地左右合并成 1 张**，再用脚本 1 秒切中线，同时右手臂从左手 1:1 自动镜像，既省近一半抽卡次数、又保证 **0 像素误差 100% 神还原**！

v2.1 引擎已内置 **`bend_arm`（14 切片 C¹ 连续弯曲）**、**`mesh_arm`** 和 **`tri_mesh_arm`（局部 24 块三角网格整臂摆动）**，**不再需要把泡泡袖/花边硬切成两层**！

| 文件名（放入 `layers/`） | 必需 | 出图策略（最省时间！） |
| :--- | :---: | :--- |
| `01_hair_back.png` | ✅ | 后发 / 马尾 / 头后装饰（随头部轻微呼吸摆动） |
| `04_body.png` | ✅ | **无双臂的纯躯干**（注意保留完整的肩膀泡泡袖/领口轮廓，**不要硬擦掉肩部花边**） |
| `05_desk_kb.png` | ✅ | **纯桌面 + 紧凑键盘/面板**（把主图里的手擦干净即可） |
| `06_mouse.png` | 选填 | 鼠标独立图层（若使用触摸板或全息面板可省略） |
| `07_arm_mouse.png` | ✅ | **只画好左侧鼠标手这一只完整手臂**（含完整袖子与小手，不要拆上下臂！） |
| `08_arm_kb_down.png` | ✅ | **推荐用脚本直接 1:1 水平镜像 `07_arm_mouse.png` 自动生成！** 彻底杜绝左右手大小不一、粗细不对称 |
| `10_face.png` | ✅ | **无五官空白脸底**（透明底，严格 1024×1024 对齐） |
| `11`~`20` 五官图层 | ✅ | 眼白/瞳孔/睫毛/眉毛/微笑嘴（按 `character.json` 规范拆分，支持实时目光追鼠与眨眼） |
| `23_hair_front.png` | ✅ | 前发刘海（可含帽子主体；若帽子或耳朵需独立晃动，再拆 `24_ear_l.png` / `25_ear_r.png` / `head_accessory`） |

> 💡 **1:1 自动镜像右手臂小技巧**：
> 只要把 `07_arm_mouse.png` 画得圆润对称，直接用 PIL 水平翻转 (`Image.FLIP_LEFT_RIGHT`) 并微调平移/旋转 5°~8° 对齐右肩，即可得到大小 100% 一致的 `08_arm_kb_down.png`，完全不用去 Flow 里抽卡赌左右手比例！

---

## 三、表情覆盖层提示词包（安全区防遮挡版）

所有表情图均只上传 `master.png` 作为参考，生成后抠透明底，严格保持与主图 1024×1024 坐标一致。

### 1. 大哭表情（`expr_cry.png` · 脸颊安全区防头发遮挡版）

> ⚠️ **避坑提醒**：绝对不要画“从眼角直垂到下巴的两条瀑布长泪”，90% 会被两侧鬓角头发挡住！改用 **`> <` 挤眼 + 脸颊内侧大滴晶莹泪珠**，永远稳稳落在面部安全区内。

```text
Anime chibi facial expression overlay ONLY, strictly aligned to the character's face in the reference image, solid bright green background (#00FF00).
Expression: cute dramatic crying face — tightly squeezed "> <" closed eyes, trembling downturned wavy mouth, soft pink blush, and big sparkling translucent teardrop beads glistening right inside the inner cheeks and eye corners (keep all tears compact within the inner cheek area so side hair bangs will NOT cover them).
Do NOT draw head, hair, ears, body, or desk — draw ONLY the facial expression features in exact matching position and cel-shaded line style.
```

### 2. 红温生气（`expr_hongwen.png` + `expr_hongwen_fx.png` · 外移蒸汽防挡脸版）

> ⚠️ **避坑提醒**：生气蒸汽云必须画在**脸颊最外侧偏下（靠近耳侧外沿）**，`#` 青筋画在**额头右上外侧空白处**，避开眼睛和发卡！

```text
Anime chibi facial expression overlay ONLY, strictly aligned to the character's face in the reference image, solid bright green background (#00FF00).
Expression: cute flustered angry / steaming-mad face — furrowed angled eyebrows, wide sparkly annoyed eyes, pouting triangular open mouth, strong rosy cheek blush.
Add two small cute puffy white steam clouds floating clearly OUTSIDE the left and right lower cheek edges (far away from the eyes), and one small red anime anger vein mark "#" placed near the upper-right outer hairline (not overlapping hairpins or eyes).
Do NOT draw head, hair, body, or desk — ONLY the expression and comic FX in exact matching position.
```

### 3. 委屈含泪（`expr_teary.png` · 狂按键盘触发）

```text
Anime chibi facial expression overlay ONLY, strictly aligned to the character's face in the reference image, solid bright green background (#00FF00).
Expression: cute teary-eyed aggrieved face — big shimmering watery eyes with bright glossy highlight tears pooling at the lower eyelids, worried upturned inner eyebrows, tiny wobbly pouty mouth, soft pink blush.
Do NOT draw head, hair, body, or desk — ONLY the facial features in exact matching position.
```

### 4. 犯困打盹（`expr_sleepy.png` + `expr_sleepy_bubble.png`）

```text
Anime chibi facial expression overlay ONLY, strictly aligned to the character's face in the reference image, solid bright green background (#00FF00).
Expression: peaceful sleepy dozing face — gentle curved downward closed eyes, tiny relaxed open mouth, soft blush, and one cute translucent light-blue sleeping snot bubble near the nose/mouth area.
Do NOT draw head, hair, body, or desk — ONLY the facial features in exact matching position.
```

### 5. 脸红羞涩（`expr_blush.png` · 右键摸摸头/互动触发）

```text
Anime chibi facial expression overlay ONLY, strictly aligned to the character's face in the reference image, solid bright green background (#00FF00).
Expression: super cute shy blushing face — happy soft sparkling eyes (or gentle smiling "^ ^" eyes), tiny shy "w" cat mouth, vivid warm pink blush ovals with delicate diagonal anime blush lines across both cheeks.
Do NOT draw head, hair, body, or desk — ONLY the facial features in exact matching position.
```

---

## 四、新角色 4 步全自动流水线命令

把切好的透明底 PNG 放进 `characters/<角色ID>/layers/` 后，全程只需 **4~5 条命令**即可完成绑定、质检、宣传视频与打包！

```powershell
# 进入引擎目录
cd StrinovaPet_Engine

# 第 1 步：初始化角色目录骨架（可选，也可手动建目录）
python tools/new_character.py --id my_new_char --name "新角色展示名"

# 第 2 步：启动可视化打点工具 Rig Studio（点肩膀/手心 + 框选键盘四角自动生成 26 键位）
python tools/rig_studio.py --character my_new_char

# 第 3 步：运行自动穿模与素材 Bug 自检（自动写入 qa_bug_report.log）
python tools/qa_bug_check.py --character my_new_char

# 第 4 步：一键生成 3x3 400% 显微质检图（自动验收最左/最右/A/G/1 键和全部表情）
python pet_engine.py --character my_new_char --qa-sheet videos/qa_my_new_char.png

# 第 5 步：一键渲染 1080P60 主题宣传视频 + GitHub 动图封面
python tools/render_showcase.py --character my_new_char --with-webp

# 第 6 步：一键打包！
# 6a) 仅打包轻量角色扩展包（老玩家右键菜单「导入轻量角色扩展包」即插即用）
python tools/build_release.py --char-pack my_new_char

# 6b) 全量编译独立 EXE + 自动冒烟验收（可用 --chars 指定白名单角色，避免误打本地测试角色）
python tools/build_release.py --full --default-char my_new_char --chars "cielle_lemon,yvette_cookie,yvette_cookie_trimesh,snail_wowo"
```

---

## 五、手臂模式选择建议（`character.json`）

- **`"tri_mesh_arm": true, "tri_grid": [6, 2]`（v2.2 推荐 · 忧雾蜗蜗 & 小熊网格版同款）**：纯 CPU 局部 24 块三角网格肘部蒙皮（0% GPU、约 1ms/帧、完全兼容 Windows 透明无边框窗口），整条前臂从手肘自然摆动，零断层、零双层花边。
- **`"bend_arm": true`（经典模式）**：14 切片 C¹ 连续弯曲，适合泡泡袖/宽松针织袖。
- **`"mesh_arm": true`（进阶四边形网格）**：双骨骼线性混合蒙皮，自带 35% 阻尼切线截面旋转。

---

## 六、忧雾（蜗蜗）实战新增 4 条必看避坑

1. **深色桌面抠图「去白毛边（Color Decontamination）」**：从纯白底主图抠小物件（如桌边小蜗牛/吉祥物）时，不要只靠阈值 `>240` 泛洪删白，否则拖到黑色壁纸上边缘会有一圈锯齿白毛边！务必对最外 2 像素抗锯齿边缘按深色描边做**白底反混色去污**，黑白底才能同样丝滑。
2. **去掉下眼睑静态横线（防活眼追鼠重影）**：拆分 `15_eye_l_lash.png` / `16_eye_r_lash.png` 时，如果 AI 在下眼眶正下方画了一条棕色弧线，眼球向下看时瞳孔下缘会与它撞成奇怪的双层重线。**只保留上睫毛 + 眼尾 1~2 颗小点点**（参考小熊伊薇特），活眼追鼠标最自然清爽。
3. **红温蒸汽云 & `💢` 青筋尺寸控制**：AI 直出的蒸汽云和青筋往往偏大（容易盖住发夹或兜帽）。建议把左右喷气云缩到约 `70×60 px` 贴着腮帮子外侧，红温 `💢` 缩到约 `75×75 px` 放在刘海空白处，完美避开发饰。
4. **脸红红晕内缩裁剪**：对 `expr_blush_parts.png` / `expr_hongwen_parts.png` 用脸底 `10_face.png` 腐蚀内缩约 `9px` 做软遮罩裁剪，可 100% 杜绝红晕溢出盖住脸颊深色描边线。
