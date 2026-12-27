# StrinovaPet 新角色标准化出图与制作 SOP（Google Flow Prompt Kit）

> 沉淀自「柠檬汁汐汐」与「熊熊曲奇伊薇特」两次实战踩坑经验。
> 核心原则：**源头一次画对，后期少修 2 小时；手臂绝不硬切袖口，交给 v2.1 引擎的连续弯曲 / 网格蒙皮自动驱动。**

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
cd "C:\Users\ikun\Desktop\gemini哈基米专用\图片\bongocat\StrinovaPet_Engine"

# 第 1 步：初始化角色目录骨架（可选，也可手动建目录）
python tools/new_character.py --id my_new_char --name "新角色展示名"

# 第 2 步：启动可视化打点工具 Rig Studio（点肩膀/手心 + 框选键盘四角自动生成 26 键位）
python tools/rig_studio.py --character my_new_char

# 第 3 步：一键生成 3x3 400% 显微质检图（自动验收最左/最右/A/G/1 键和全部表情）
python pet_engine.py --character my_new_char --qa-sheet videos/qa_my_new_char.png

# 第 4 步：一键渲染 1080P60 主题宣传视频 + GitHub <9MB 动图封面
python tools/render_showcase.py --character my_new_char --with-webp

# 第 5 步：一键打包！
# 5a) 仅打包 ~10MB 轻量角色扩展包（用户右键菜单「导入角色扩展包」即插即用）
python tools/build_release.py --char-pack my_new_char

# 5b) 全量编译独立 EXE + 自动冒烟验收 + 输出免密 & 加密压缩包
python tools/build_release.py --full --password "是邦布特调哦"
```

---

## 五、手臂模式选择建议（`character.json`）

- **`"bend_arm": true`（默认推荐）**：14 切片 C¹ 连续弯曲，像橡皮泥/Live2D 一样顺滑跟随肩膀，绝不断裂、无色差，最适合泡泡袖/宽松针织袖。
- **`"mesh_arm": true`（v2.1 新增进阶模式）**：双骨骼（肩-肘-腕）线性混合四边形网格蒙皮，自带 35% 阻尼切线截面旋转，适合长袖或需要更强“肘部自然微弯”立体感的角色。切换后用 `--qa-sheet` 放大 400% 对比选出最佳效果即可！
