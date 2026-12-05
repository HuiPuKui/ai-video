# 完整制作流程示例项目（`workflow-example/` · 以 EP07《竹蜻蜓》为标准模板）

> **本目录定位**：这是留给后续每一期新作品（以及新会话 AI 助手）的**端到端标准参考模板**。  
> 之所以选用 **EP07《假如你戴上「竹蜻蜓」，真实情况会怎么样？》** 作为唯一全流程示例：
> 1. **数据验证最强结构之一**：抖音 6,787 播放、5s 完播率 **58.98%**（全号第一）、平均播放时长 **14.75s**、点赞率 0.99%、涨粉 2 人；
> 2. **链路最齐全**：同时覆盖 **Python 程序化建模 → 分镜独立 `.blend` → TTS 口播+音效混音 → 1080×1920 高清渲染+安全区字幕/HUD → 4 尺寸封面 → 双端发布文档** 全部 6 个环节；
> 3. **体积极轻量**：已剔除全部 5.8 GB 中间渲染帧与草稿预览，仅保留干净的 10 个 `.blend` 工程（7.2 MB）、最终生产脚本、成品视频、4 尺寸封面与发布记录。

---

## 一、示例目录结构（后续新项目参照此规范）

```text
workflow-example/
├── README.md                              # 【示例项目介绍文档】即本文档
├── blend/                                 # 【什么样的建模文件】10 个按镜头拆分的轻量化 .blend（共 7.2 MB）
│   ├── shot01_pov_wig.blend               # 镜 01：第一人称戴竹蜻蜓扯飞假发
│   ├── shot02_bald_helmet.blend           # 镜 02：光头震惊 + 20 倍大气压头皮拉力
│   ├── shot03a_spin_washer.blend          # 镜 03a：无尾桨反扭矩 280 转/分滚筒洗衣机
│   ├── shot03b_bystander_rec.blend        # 镜 03b：路人举手机围观社死视角
│   ├── shot04_mach_boom.blend             # 镜 04：2.6 马赫超音速音爆 + 3 倍台风下洗气流
│   ├── shot05_v6_engine.blend             # 镜 05：96.7kW / 132 马力 SUV 发动机压顶
│   ├── shot06_battery_boom.blend          # 镜 06：5000mAh 电池 0.71 秒热失控爆炸
│   ├── shot07_legal_takeoff.blend         # 镜 07：4 米共轴旋翼 + 40kg 动力包物理合法版
│   ├── shot08_city_compare.blend          # 镜 08：城市高空“空中绞肉机”对比原版竹蜻蜓
│   └── shot09_titanium_finale.blend       # 镜 09：0.3s 静音冷切 + 大雄钛合金头骨反转
├── src/                                   # 【完整生产代码流水线】
│   ├── b_utils.py                         # 公共 Blender 工具库（源自 shared-models/core/）
│   ├── rig_xiaojiu_v4.py                  # 主角小九 v4 绑定（源自 shared-models/characters/）
│   ├── npc_characters.py                  # 路人 NPC 生成器（源自 shared-models/characters/）
│   ├── ep07_props.py                      # 本期专属道具建模（竹蜻蜓、V6发动机、4米双旋翼等）
│   ├── shot01_pov_wig_build.py ~ shot09_titanium_finale_build.py  # 逐镜构建并导出 blend/*.blend
│   ├── gen_ep07_v4_sel7_voice.py          # Edge-TTS 口播生成与时间轴 manifest
│   ├── render_ep07_v4_master_preview.py   # 低分辨率快速预览 + 安全区 RGBA HUD/字幕绘制引擎
│   ├── render_ep07_final_1080p.py         # 1080×1920 最终成片渲染 + FFmpeg 音画封装总控脚本
│   ├── render_ep07_cover_bases.py         # Blender 渲染 4 比例裸封面底图
│   └── gen_ep07_covers.py                 # PIL 叠加封面大字与钩子，输出 4 尺寸终版封面
├── video/                                 # 【导出的视频文件夹】最终发布版 1080×1920 成片
│   └── EP07_BambooCopter_9x16_1080p.mp4
├── covers/                                # 【封面文件夹】全平台 4 尺寸终版封面
│   ├── EP07_Cover_16x9.png                # 1920×1080（B 站主页横屏主封）
│   ├── EP07_Cover_4x3.png                 # 1600×1200（B 站首页推荐双列卡）
│   ├── EP07_Cover_3x4.png                 # 1200×1600（抖音主页精选封面 / 小红书）
│   └── EP07_Cover_9x16.png                # 1080×1920（抖音全屏流 / 视频号）
├── docs/                                  # 【导出的文案文档】
│   └── PUBLISH_RECORD.md                  # 本期 B 站/抖音实际发布文案 + 真实数据档案
└── guides/                                # 【跨期创作方法论与起号规范】
    ├── 01_B站实测纠偏复盘与起号执行总纲.md # 最高优先级起号铁律、排重黑名单、黄金五幕结构
    ├── 02_抖音起号诊断与12原创选题总案.md  # 12 个原创选题库与物理验算模板
    ├── 03_Blender电影级镜头导演手册.md     # 运镜焦段、打击感 4 拍、景别跃迁规范
    └── 04_B站调研与数据核查手册.md         # 竞品与 B 站数据复核方法
```

---

## 二、标准 6 步制片流程（后续做新作品直接照着跑）

### Step 1：定选题、验算物理与写分镜脚本
- 先核查 `guides/01_B站实测纠偏复盘与起号执行总纲.md` 中的**对标排重黑名单**，严禁撞题；
- 锚定已验证主航道：**「童年神器 / 超能力真实物理打假」**（目标成片 **42–50 秒**，9:16 竖屏 `1080×1920`）；
- 必含 4 个核心要素：
  1. `0–2s` 零片头卡直接给冲突/灾难结果；
  2. 全程高密度吐槽口播 + 2~3 个画面内可视化硬核物理数字；
  3. 至少 1 个**路人视角社死喜剧反差镜头**；
  4. 结尾 `0.3s` 静音冷切 + **直接做进视频口播/大字的“防杠挑衅辩论钩子”** + `1.5s` 下期具象预告。

### Step 2：分镜程序化建模，导出独立 `.blend`
- 从 `../shared-models/` 复制或引用 `b_utils.py`、`rig_xiaojiu_v4.py`、`npc_characters.py` 及所需场景脚本；
- 编写本期专属道具模块（参考 `src/ep07_props.py`）；
- 每个镜头单独写一个 `shotXX_xxx_build.py`，用无头 Blender 执行生成对应的 `blend/shotXX_xxx.blend`：
  ```bash
  blender --background --python src/shot01_pov_wig_build.py
  ```
- **建模规范**：
  - 按镜头拆 `.blend`，单文件保持 `0.4–2.0 MB`，方便随时单独返工某一镜而不互相破坏；
  - 色彩管理统一 `AgX - Medium High Contrast`，渲染引擎 `EEVEE Next`；
  - 保持干净软胶低模风，每 `2.5–4s` 必须切换景别/运镜。

### Step 3：生成口播 TTS、音效与 BGM 混音
- 参考 `src/gen_ep07_v4_sel7_voice.py` 生成 Edge-TTS 口播与精确时间轴；
- 混入分段 BGM + 强打击感/爆炸/警报 SFX + 结尾 `0.3s` 静音冷切；
- 响度统一标准化至 **`-14 LUFS / -1.5 dBTP`**（48kHz WAV / AAC 256kbps）。

### Step 4：低分预览定剪 → 1080×1920 正式渲染与封装
- 先用低分辨率快速预览（参考 `src/render_ep07_v4_master_preview.py`）检查节奏、动作穿模与安全区字幕（严禁遮挡抖音右侧 15% 与底部 22% UI 区）；
- 定版后运行 `src/render_ep07_final_1080p.py`：
  - 逐镜以 `1080×1920 @ 30fps`、`24–32 samples` 渲染原始帧；
  - 叠加原生 `1080×1920` RGBA 字幕与左上角极简 HUD；
  - 用 FFmpeg（`libx264`, `crf 17`, `yuv420p`, `+faststart`）合成最终成片到 `video/`。

### Step 5：导出全平台 4 尺寸封面
- 参考 `src/render_ep07_cover_bases.py` + `src/gen_ep07_covers.py`，从最具喜剧/灾难反差的镜头单独渲染 4 比例封面底图并排版大字：
  - `16:9`（B 站横屏主封，主体靠右）
  - `4:3`（B 站首页双列推荐卡）
  - `3:4`（抖音主页精选封面 / 小红书）
  - `9:16`（抖音全屏流封面）

### Step 6：发布、记录真实数据、归档并清理中间文件
1. 发布后在 `episodes/epXX-xxx/PUBLISH_RECORD.md` 中如实记录 **B 站实际发布的标题/分区/标签/简介/BV号** 与 **抖音实际正文**，并在发布后 24h / 72h 补录真实播放与互动数据（标注统计日期）；
2. **清理中间垃圾（极为重要）**：每期发布定稿后，删除临时渲染帧目录（`frames/`、`renders/`）、中间预览 `.mp4`、未使用的中间 `.wav` 与临时贴图——只把最终 `video/`、`covers/` 和 `PUBLISH_RECORD.md` 归档进 `episodes/epXX-xxx/`，把可复用的新角色/场景模型抽回 `shared-models/`，避免项目膨胀到几十 GB。
