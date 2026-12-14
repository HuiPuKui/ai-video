# 公共建模与资产库（`shared-models/`）

> 本目录集中存放整个「假如系列」3D 动画跨期复用的核心建模代码、角色骨骼绑定（Rig）、程序化场景生成器与基础 `.blend` 文件。  
> **新建任意一期作品时，直接从本目录引用或复制对应资产，无需从零重造角色和基础场景。**

---

## 目录清单

### 1. 核心工具库（`core/`）
| 文件 | 说明 |
|---|---|
| `core/b_utils.py` | 全系列通用 Blender（5.3 EEVEE）核心工具库：场景清空、AgX 色彩管理、三点布光/背光、PBR 材质封装、倒角与摄像机运镜辅助函数（EP03–EP09 统一标准版）。 |
| `core/apply_cctv_vhs_video.py` | 泰拉瑞亚伪纪录片系列通用 1998 胸挂/监控 VHS 后处理管线：动态噪点、色差、CRT 扫描线、实时时间码、硬字幕与镜头碎裂效果（来自 `terraria-archive-01-eoc`）。 |

### 2. 公共角色建模与绑定（`characters/`）
| 文件 | 适用风格 / 说明 |
|---|---|
| `characters/rig_xiaojiu_v4.py` | **主力标准版主角「小九」**（天蓝连帽卫衣 + 挂脖耳机 + 翘呆毛 + 软胶低模风；含 EP07 升级的可拆头发/头盔/夸张表情控制），**新建物理打假正片优先使用此版本**。 |
| `characters/rig_xiaojiu_ep03.py` | 主角「小九」扩展版（来自 EP09《记忆面包》：含反光白框眼镜、吃撑鼓肚变形、红温发光等喜剧变形节点）。 |
| `characters/npc_characters.py` | 通用路人 / 室友 NPC 程序化生成器（黄/红卫衣室友、街头路人、围观群众，EP04–EP07 统一复用）。 |
| `characters/rig_xiaojiu_v5_voxel.py` | 体素（Minecraft 方块风）小九角色模型（仅 MC 题材专用）。 |
| `characters/rig_creeper.py` | 苦力怕 3D 绑定模型（MC 题材专用）。 |
| `characters/rig_naiwa.py` | 奶蛙配角 3D 绑定模型（来自 EP06）。 |
| `characters/prop_eoc_v3.py` | **克苏鲁之眼 V8.2 全绑定生物模型**（一阶段双层眼球 + 二阶段单蒙皮内弯利齿巨口 + 小克眼仆从 + 28 根独立四节骨骼触须，来自 `terraria-archive-01-eoc`）。 |
| `characters/prop_boc_v1.py` | **克苏鲁之脑 & 飞眼怪（小眼睛）V2.5 全绑定生物模型**（图灵迷宫脑回一阶段 + 裂脑骨肋/猩红之心/紫蓝上腔静脉/琥珀金瞳二阶段 + 20 只环绕飞眼怪 + 瞬移透明淡出节点，来自 `terraria-archive-03-boc`）。 |

### 3. 公共场景生成器（`scenes/`）
| 文件 | 说明 |
|---|---|
| `scenes/scene_dorm_study.py` | 大学宿舍书桌学习环境（台灯、书架、电脑桌、日历、时钟、宿舍床铺，来自 EP09）。 |
| `scenes/world_dorm_act1.py` | 寝室基础空间生成器（上下铺、地板、门窗，来自 EP04）。 |
| `scenes/world_bathroom.py` | 宿舍/校园卫生间基础场景生成器（来自 EP04）。 |
| `scenes/shot01_v2_street.py` | 城市商业街/人行道/路灯/商铺外景生成器（EP05《透视眼镜》与 EP06 共用）。 |
| `scenes/shot01_v2_street_tex.py` | 与 `shot01_v2_street.py` 配套的街道程序化贴图生成脚本。 |
| `scenes/mc_world_kit.py` | Minecraft 风格草地/树木/土坑/火把基础场景套件（来自 EP08）。 |
| `scenes/terraria_forest_master.py` | 太平洋西北针叶林 + 140m 高空木桥 + 护林员木屋与夜雾灯光基础场景生成器（来自 `terraria-archive-01-eoc`）。 |

### 4. 基础 `.blend` 模型文件（`blends/`）
| 文件 | 体积 | 说明 |
|---|---:|---|
| `blends/dorm_study_base.blend` | 1.99 MB | 可直接在 Blender 打开的大学宿舍书桌基础工程（来自 EP09）。 |
| `blends/asset_xiaojiu_v5_showcase.blend` | 0.36 MB | 体素风小九展示与检查工程（来自 EP08）。 |
| `blends/asset_creeper_showcase.blend` | 0.16 MB | 苦力怕模型展示工程（来自 EP08）。 |
| `blends/asset_mc_meadow_hero.blend` | 0.27 MB | MC 草地与树木基础场景工程（来自 EP08）。 |
| `blends/asset_eoc_v4_showcase.blend` | 6.97 MB | 克苏鲁之眼（二阶段巨口 + 仆从 + 一阶段备选）带动画独立展示工程（来自 `terraria-archive-01-eoc`）。 |
| `blends/asset_boc_v1_showcase.blend` | ~16 MB | 克苏鲁之脑一/二阶段 + 20 只环绕飞眼怪（含打包贴图、Zstd 压缩、双展示区动画）独立展示工程（来自 `terraria-archive-03-boc`）。 |

---

## 新建一期作品的调用建议

1. **优先复用脚本而非裸改旧 `.blend`**：在新一期目录 `src/` 中引入 `shared-models/core/b_utils.py`、`shared-models/characters/rig_xiaojiu_v4.py` 和 `shared-models/characters/npc_characters.py`，通过 Python 批量生成每一镜独立的 `.blend` 文件（详见 `../workflow-example/README.md`）。
2. **新增公共资产回流规范**：如果未来某期新做了高复用角色或高频场景（例如教室、实验室、厨房），完工清理中间帧前，请把通用脚本和干净的 base `.blend` 复制归档回本目录。
