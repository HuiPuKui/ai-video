# 泰拉瑞亚现实异常档案 #03（克苏鲁之脑）— 建模资产交接文档

> **用途**：本文件为 EP03 建模阶段独立交接手册，供你在 Windows / macOS 上直接打开、重建或在后续分镜脚本中直接调用克苏鲁之脑（一/二阶段）与飞眼怪（小眼睛）资产，无需凭记忆翻找参数。

---

## 一、Windows / macOS 快速上手

### 1. 直接打开现成工程（最快）
拉取最新代码后直接双击打开：
- 本期工程：`episodes/terraria-archive-03-boc/boc_showcase.blend`
- 公共库归档副本：`shared-models/blends/asset_boc_v1_showcase.blend`

> 工程已执行 `pack_all()` 打包贴图并使用 Zstd 压缩（约 16 MB），**打开即可直接看，不缺贴图**。  
> 工程内置 2 个互不干扰的展示区与 6 台预设机位（小键盘 `0` 进入相机视图，大纲视图 `05_Studio_Stage_And_Cameras` 中切换机位，空格播放 180 帧循环动画）：
> - **Bay 1（`Y = -12m`）**：`1.75m` 矿工身高比例尺 + 克脑一阶段 + 克脑二阶段 + 飞眼怪（正/侧背双视角）
> - **Bay 2（`X = +32m, Y = +12m`）**：克脑一阶段本体 + **20 只环绕飞眼怪护卫阵型**

### 2. Windows 一键重新生成 `.blend`
双击运行：
```bat
episodes\terraria-archive-03-boc\rebuild_win.bat
```
- **默认行为（几秒完成）**：自动扫描本机安装的 Blender 4.2/5.0+（优先新版，无需额外装系统 Python），仅重建并覆盖 `boc_showcase.blend`（不渲染图片）。
- **同时渲染 6 张预览静帧**：在命令行运行：
  ```bat
  rebuild_win.bat --render
  ```
- **同时导出动图序列帧**：
  ```bat
  rebuild_win.bat --gifs
  ```

### 3. macOS 命令行重建
```bash
# 仅重建 .blend（约 5 秒）
/Applications/Blender.app/Contents/MacOS/blender --background --python episodes/terraria-archive-03-boc/src/prop_boc_v1.py -- --no-render

# 重建并渲染 6 张预览图（输出到 previews/）
/Applications/Blender.app/Contents/MacOS/blender --background --python episodes/terraria-archive-03-boc/src/prop_boc_v1.py
```

---

## 二、文件清单与目录说明

| 文件路径 | 说明 |
|---|---|
| `episodes/terraria-archive-03-boc/boc_showcase.blend` | 展示与检查用 Blender 工程（含打包贴图、骨骼动画、6 机位） |
| `episodes/terraria-archive-03-boc/src/prop_boc_v1.py` | **核心程序化建模、骨骼绑定与动画生成器（V2.5，零第三方依赖，仅用 Blender 内置 `numpy`）** |
| `episodes/terraria-archive-03-boc/rebuild_win.bat` | Windows 双击一键重建工具 |
| `episodes/terraria-archive-03-boc/official_sprites/` | 从 Terraria Wiki 拉取的全套官方原版贴图与总对照表 `BOC_SPRITE_REFERENCE_SHEET.png` |
| `shared-models/characters/prop_boc_v1.py` | 公共角色资产库同步副本（跨期复用入口） |
| `shared-models/blends/asset_boc_v1_showcase.blend` | 公共 `.blend` 资产库同步副本 |

---

## 三、资产解剖规格与比例锚点（已对齐二期矿道）

- **参考环境基准（直接复用 EP02）**：
  - 标准矿道净宽 `3.35m`、净高 `3.25m`（`episodes/terraria-archive-02-eow/src/mine_tunnel_kit.py`）
  - 矿工角色身高 `1.75m`（`episodes/terraria-archive-02-eow/src/build_laozhou_miner.py`，不用重新建模）
- **本期 3 个核心生物模型**：
  1. **飞眼怪 / 小眼睛（Creeper）**：
     - 直径 `0.42m`（半径 `0.21m`），正面朝 `-Y`。
     - 双层无白内障眼球（凹陷琥珀金/橙黄纤维虹膜 + 砖红瞳孔内环 + 纯黑无反光深瞳孔 + 独立透明折射角膜）+ 1K 树状分叉猩红血丝巩膜 + 后部撕裂暗红肌肉视神经膜与 6 根卷曲神经触丝。
  2. **克苏鲁之脑・一阶段（Phase 1）**：
     - 宽约 `2.68m ×` 脑体高 `1.66m ×` 前后厚 `1.68m`，加底部垂挂脊柱总高约 `2.90m`（可直接压迫式塞进 `3.35m` 矿道或盘踞在猩红洞厅）。
     - 左右大脑半球各 `40,962` 顶点，采用图灵反应扩散零交线算法雕刻出连续蜿蜒脑回与紧捏深血沟，顶部粉肉色过渡到底部深红颞叶皱褶；后部带横向沟纹双侧小脑，底部居中脑桥 + **5 节锥形骨质脊椎** + **8 根血红神经触须**（前 4 主触须对齐官图 + 后 4 补足 360° 体积）。
  3. **克苏鲁之脑・二阶段（Phase 2）**：
     - 左右脑叶沿纵裂向外掀开并雕出深暗血肉空腔及后壁托底（无穿帮背景）。
     - 裂口边缘长出 **10 根弯曲浅象牙骨肋钩爪**（左 5 右 5）+ 8 根拉伸动脉韧带，悬吊中央跳动的**猩红之心**（非对称左心室隆起、表皮冠脉、左上动脉主动脉弓 + 右上标志性**紫蓝色上腔静脉**）。
     - 心脏中右侧镶嵌湿润暗红杏仁眼睑与**琥珀金瞳独眼**，支持独立盯人追踪。

---

## 四、后续分镜脚本调用接口速查（给后续镜头代码/AI 用）

在任意镜头脚本（如 `shot01_*.py`）中直接导入调用：

```python
import sys, os
sys.path.append(os.path.join(REPO_ROOT, "shared-models", "characters"))
import prop_boc_v1 as boc

# 1. 创建共享小眼睛网格与材质（多只实例化省显存）
creeper_assets = boc.create_creeper_shared_assets(radius=0.21)

# 2. 生成单只小眼睛（可选 look_target 让眼球自动盯住相机或矿工）
cr = boc.build_creeper_v1(
    "Creeper_01", col, shared_assets=creeper_assets,
    location=(0, 5, 1.8), look_target=cam_obj, animate_hover=True
)

# 3. 一键生成 20 只环绕飞眼怪护卫阵型
swarm_root, creepers = boc.spawn_creeper_swarm(
    "BoC_Swarm", center=(0, 8, 2.0), col=col,
    shared_assets=creeper_assets, count=20, look_target=cam_obj
)

# 4. 生成一阶段 / 二阶段克苏鲁之脑（返回 Armature 骨骼对象）
boss_p1 = boc.build_boc_phase1_v1("BoC_P1", col, location=(0, 8, 2.0), scale=1.0, animate=True)
boss_p2 = boc.build_boc_phase2_v1("BoC_P2", col, location=(0, 8, 2.0), scale=1.0, eye_target=cam_obj, animate=True)
```

### 1. 预留的关键帧特效节点（材质中按名称查找即可 K 帧）

| 材质名称 | Value 节点名 | 默认值 | 镜头动画用途 |
|---|---|---|---|
| `BoC_BrainCortex_Mat` / `BoC_ArterialFlesh_Mat` / `BoC_CrimsonHeart_Mat` / `BoC_BloodyBone_Mat` 等全部本体材质 | `BoC_Fade_Alpha` | `1.0` | **瞬移淡入淡出 / 二阶段幻影分身半透明特效**（`0.0` 全隐形 → `1.0` 实体化） |
| `BoC_Creeper_Eye_Mat` | `Creeper_Eye_Glow` | `0.35` | 漆黑矿道中 20 只小眼睛骤然亮起琥珀微光 |
| `BoC_HeartEye_Mat` | `Heart_Eye_Glow` | `0.45` | 二阶段心脏独眼发光暴怒 |
| `BoC_CrimsonHeart_Mat` | `Heart_Pulse_Glow` | `0.05` | 配合心跳节奏的暗红脉冲自发光 |

### 2. 骨骼层级速查（Armature Pose Bones）
- `Root`：整体悬浮位移与微倾
- `Lobe_L` / `Lobe_R`：左右大脑半球呼吸缩放与裂脑开合角度
- `Spine_01` ~ `Spine_05`：底部 5 节脊椎链摆动
- `Tendril_FL_Inner_00..03`、`Tendril_FL_Outer_00..03`、`Tendril_FR_Inner_00..03`、`Tendril_FR_Outer_00..03`（及 4 根后部 `Tendril_RL/RR_*`）：8 根 4 节触须链独立蠕动
- `Heart_Core`（仅二阶段）：心脏双拍（lub-DUB）跳动缩放
- `Heart_Eye`（仅二阶段）：心脏独眼转动（传入 `eye_target` 时自动挂载 `DAMPED_TRACK` 盯人约束）

---

## 五、下一步接续待办（剧本定稿后）

- [ ] 如对脑回密度、颜色深浅、骨肋粗细或小眼睛尺寸有微调需求，直接修改 `prop_boc_v1.py` 并运行 `rebuild_win.bat` 覆盖更新。
- [ ] 根据定稿后的 `EP03_SCRIPT_AND_DESIGN.md`，补充猩红环境改造与道具：
  - 将 EP02 矿道（`mine_tunnel_kit.py`）改造为**猩红矿道 / 猩红裂隙**（猩红石墙 `Crimstone`、血肉菌丝蔓延）
  - 新增召唤道具：**猩红之心（Crimson Heart）**、**组织样本（Tissue Sample）** / **血腥脊椎（Bloody Spine）**
- [ ] 复用 EP02 矿工动捕模型（`build_laozhou_miner.py`）与 EP01/02 手持监测终端 + VHS 后处理管线，进入分镜拼装。
