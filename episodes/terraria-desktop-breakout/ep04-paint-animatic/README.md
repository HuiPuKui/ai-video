# EP04-PaintBreaker｜《泰拉主角 × 画图工具箱 · 桌面决战》150 BPM 全线条动态分镜 Demo

> **状态**：v1 全线条卡点动态分镜（Animatic）已完成并验收  
> **规格**：48.0 秒 · 严格 **150 BPM**（`0.40s/拍` · `1.60s/小节` · 共 30 小节 / 120 拍）· 原生双画幅导出（16:9 + 9:16）· 原创零版权芯片摇滚 Boss 战燃曲 + 卡点音效  
> **前置立项与数据依据**：[EP04_TASKBAR_HERO_AUDIT_AND_PAINT_BREAKER_DECISION.md](../EP04_TASKBAR_HERO_AUDIT_AND_PAINT_BREAKER_DECISION.md)

---

## 一、目录文件总览

| 文件 | 规格 / 用途 |
|---|---|
| [STORYBOARD_EP04_PAINT_BREAKER.md](./STORYBOARD_EP04_PAINT_BREAKER.md) | 48 秒 6 幕导演分镜剧本、精准卡点拍表与终版像素素材清单 |
| [render_animatic.py](./render_animatic.py) | 完整 Python 渲染引擎（骨骼线条主角、7 表情骷髅王、MS Paint 画图工具栏、弹幕反击、黑白冲击帧、顿帧、150 BPM 合成燃曲、虚拟变焦双端导出） |
| [storyboard_contact.jpg](./storyboard_contact.jpg) | 20 格关键帧总览图（4×5），1 秒核查 6 幕构图与表情 |
| [ep04_animatic_16x9.mp4](./ep04_animatic_16x9.mp4) | B 站横屏版动态分镜（`1280×720 @ 30fps`，48s，带 150 BPM 燃曲+音效） |
| [ep04_animatic_9x16.mp4](./ep04_animatic_9x16.mp4) | 抖音竖屏特写版动态分镜（`720×1280 @ 30fps`，48s，带 150 BPM 燃曲+音效） |
| [ep04_animatic_16x9.gif](./ep04_animatic_16x9.gif) | 静音横屏预览 GIF（`640×360 @ 15fps`，顶部带红色 150 BPM 节拍脉冲点） |
| [ep04_animatic_9x16.gif](./ep04_animatic_9x16.gif) | 静音竖屏预览 GIF（`360×640 @ 15fps`，顶部带红色 150 BPM 节拍脉冲点） |
| [ep04_ost_sfx_150bpm.wav](./ep04_ost_sfx_150bpm.wav) | 独立 48 秒 150 BPM 芯片摇滚 Boss 战 OST + 音效混音轨（`44.1kHz`） |

---

## 二、150 BPM 精确卡点结构（30 小节总控表）

| 幕次 | 时间段（小节） | 音乐编排与急停留白 | 核心画面卡点 |
|---|---|---|---|
| **ACT 1** | `00:00.0 – 06.4`（Bar 1–4） | 紧迫鼓点+八度贝斯驱动 | `00.05s` 砸穿泰拉窗；`03.20s / 03.60s` 两记 `-1` 刮痧卡拍 |
| **ACT 2** | `06.4 – 14.4`（Bar 5–9） | **`08.40–10.00s` 音乐彻底急停留白** → `10.40–12.80s` 军鼓滚奏爬升 → **`12.80s` 副歌 DROP** | `08.40s` `1px` 细线折成软面条；`10.40s` 棘轮卡八分音符拉满 `粗细 MAX`；`12.80s` 64px 定海神针凌空挽棍花！ |
| **ACT 3** | `14.4 – 24.0`（Bar 10–15） | 全功率芯片摇滚主旋律 → **`21.60–22.40s` 2 拍硬断重低音** | **`16.00 / 16.40 / 16.80s`** 三连全垒打弹反紫焰骷髅弹幕；`19.20s` 蹬墙二段跳；**`21.60s` 黑白冲击帧 + 5 帧顿帧 `-999 CRIT!`** |
| **ACT 4** | `24.0 – 32.0`（Bar 16–20） | 双踩暗黑狂暴 Riff | `24.00s` 红眼高速转头；`26.40s` 长棍崩碎；`27.60s` 抢走 `[橡皮擦]` 横扫白痕 |
| **ACT 5** | `32.0 – 41.6`（Bar 21–26） | 利落反击律动 + 滑音升高 + 重拍泼溅 | `33.60s` `[选框]` 锁死；`35.20–37.40s` 压成 `1/4` 小骷髅；**`38.40s`** 芭比粉油漆桶糊脸 |
| **ACT 6** | `41.6 – 48.0`（Bar 27–30） | 终极爬升滚奏 → **`44.40–44.80s` 1 拍全场死寂** → **`44.80s` 核爆 DROP** → `46.40s` 胜利和弦 | **`44.80s`** 炽白光矛黑白冲击帧 + 6 帧顿帧贯穿轰回泰拉窗；**`46.40s`** `Ctrl+Z` 洁白复原酷帅收招 |

---

## 三、本地一键复现渲染（Mac / Windows 通用）

需要 `ffmpeg` 与 `uv`（或已安装 `Pillow`、`numpy` 的 Python 3.9+）：

```bash
# 1. 生成 20 格分镜图 + 150 BPM 音频 + 16:9 & 9:16 双版 MP4（约 25 秒）
uv run --with pillow --with numpy python3 episodes/terraria-desktop-breakout/ep04-paint-animatic/render_animatic.py

# 2. 可选：转出静音预览 GIF
DIR=episodes/terraria-desktop-breakout/ep04-paint-animatic
ffmpeg -y -i "$DIR/ep04_animatic_16x9.mp4" -vf "fps=15,scale=640:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3" "$DIR/ep04_animatic_16x9.gif"
ffmpeg -y -i "$DIR/ep04_animatic_9x16.mp4" -vf "fps=15,scale=360:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3" "$DIR/ep04_animatic_9x16.gif"
```

---

## 四、下个会话直接推进终版 60fps 原版像素成片的交接清单

线条 Demo 节奏确认后，**无需改动 150 BPM 时间轴与虚拟镜头参数**，按以下 4 步直接升级终版：
1. **导出原版泰拉贴图（Windows tModLoader 一次性完成）**：从 `%TEMP%\TerrariaDesktopBreakout` 取出 `skeletron_head.png`、`skeletron_hand.png`、`bone_arm.png`、`proj_skull.png`，并补充导出主角分件（或一次性全亮 `RenderTarget2D` 8 帧主角表）+ 短剑 PNG 放入本地 `assets/`。
2. **制作 6 张 `2×2` 网格 Boss 表情遮罩**：`smug`、`confused`、`laugh`、`shock`、`rage`、`dizzy`（锁定 6–12 色、严格 `2×2` 虚拟像素网格，参考 `TerrariaChaosLab/Assets/Textures/BubbleConfused.png`）。
3. **准备 1 张真实 Win11 高清背景截图**：实机截取 `1920×1080` Win11 桌面 + 左侧真泰拉窗 + 右侧真 `mspaint.exe`（仅把画布白框替换为代码实时像素缓冲，保持工具栏与桌面 100% 实机真实感）。
4. **升帧 60fps + 终版配乐**：`FPS = 60`（`150 BPM` = 严格 `24 帧/拍`），保留或替换为母带级 150 BPM 泰拉/灾厄燃曲（保留 `08.4s`、`21.6s`、`44.4s` 三处急停留白），同步补齐 B 站合集与双端封面发布。
