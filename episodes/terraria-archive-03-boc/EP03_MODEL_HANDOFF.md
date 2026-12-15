# 《泰拉瑞亚现实异常档案 #03（克苏鲁之脑）》全套 3D 资产与动画交付说明（V3.1 完整生产版）

> **适配版本**：Blender 5.0+（实测 **Blender 5.3.1**，EEVEE + AgX Medium High Contrast）  
> **格式约定**：所有 `.blend` 文件均已执行 `pack_all()` 打包贴图并开启 Zstd 压缩，打开后默认进入 **Layout / 相机渲染预览视图**，双击即可直接审查。  
> **剧本对标**：100% 匹配 [`EP03_SCRIPT_AND_DESIGN.md`](EP03_SCRIPT_AND_DESIGN.md) v3.0（纯现实恐怖，无泰拉人，无木梁矿轨，强视觉区分 EP02）。

---

## 一、8 个核心 `.blend` 交付清单（可直接双击预览）

| 分类 | 文件路径（相对 `episodes/terraria-archive-03-boc/`） | 大小 | 内容与看点 |
| :--- | :--- | :---: | :--- |
| **1. Boss 建模（V3.1）** | `models/boc_showcase.blend`<br>（已同步至 `shared-models/blends/asset_boc_v1_showcase.blend`） | 23.0 MB | 3 展台同屏：Bay 0 一阶段完整形态（2.6m 宽 + 4 飞眼环绕）、Bay 1 二阶段裂脑本体 + 半透明幻影对照（`alpha=0.45`，验证 1 真 3 幻无穿帮）、Bay 2 三联飞眼群。181 帧闭合呼吸/脉动/裂脑/飞眼循环动画，按空格即可播放。 |
| **2. 小眼睛建模（独立）** | `models/creeper_showcase.blend` | 1.5 MB | 独立飞眼特写展台：2K 高精度毛细血管虹膜贴图、不规则撕裂肉膜后鞘、平滑根部神经触须、64 段无棱角眼睑、181 帧游弋与眨眼循环。 |
| **3. 人物建模（老陈 V2）** | `models/laochen_containment_rig.blend` | ~6.6 MB | 基于 Mixamo 官方开源特警防毒面具底模（`Gas_Mask.fbx`）深度改造：**彻底移除外圈头盔与大腿枪套**，改为**纯黑色双滤罐防毒面具紧裹白色褶皱 Tyvek 防化服兜帽**；完整保留真实 sculpted 3D 特警战术胸挂/马甲、前胸口袋、左肩对讲机+天线、战术腰带；在真实马甲背部 UV 烘焙高清 **`异常封控 / SECTOR-0516 // CONTAIN-03`** 与橙红 3M 应急反光条（随骨架自然变形零浮板），配胸挂双管橙红信号枪、2 枚手榴弹与左肩荧光渗液伤痕（`Ichor_Glow`）。 |
| **4. 动作建模（17 段纯动捕）** | `models/laochen_actions_showcase.blend` | ~14 MB | 全部采用 **Mixamo 真实人类光学动捕 FBX（17 段纯动捕，零手 K 僵硬叠层）**，套用 EP02 质检流水线（四元数半球统一防翻转、水平位移归中、每段自动鞋底贴地校准 `min_z>=0`、持枪/扔雷自动握拳+掌心绑定），通过双轨 10 帧平滑交叉淡入淡出串联在 `1..1232 帧`（41.1s）Master NLA 时间轴上，附带 3D 字幕 HUD、Timeline Markers 与自动拔枪/掏雷显隐联动。按空格即可连播！ |
| **5. 核心道具总览** | `models/ep03_props_showcase.blend` | 0.5 MB | 双管信号枪、燃烧信号弹、破片手榴弹、完整/炸裂猩红之心、猩红碎片、3 枚组织样本、老赵残破亮灯黄头盔（带真实 Spot 光束）、大锤、烧焦炸药残端、猩红左轮 `The Undertaker`、1998 壁挂生命雷达（高清 **`[!] TARGET LOST / 信号清零·生物特征消失`** CRT）。 |
| **6. 环境 A（猩红溶洞）** | `models/master_crimson_cavern_v1.blend` | 12.4 MB | **零木梁、零水平矿车轨**！湿润黑曜猩红有机溶洞（复用 2K `rock_face_03` + `brown_mud_rocks_01` 真 PBR + 域扭曲生物血管脉络）：S01 狂奔通道（2 个破碎空穴 + 22 块发光猩红碎片）→ 左壁第 3 颗新鲜裂心与老赵遗物现场（亮灯裂头盔/大锤/炸药/左轮）→ 右壁冷白光生锈钢制竖井电梯入口。 |
| **7. 环境 B（竖井升降机）** | `models/master_elevator_shaft_v1.blend` | 5.2 MB | 原点锁定 `(0,0,0)` 工业钢笼（**下 1.0m 全封闭防破片钢板裙边 + 上 1.55m 28cm 大间距粗方管格栅** + 晃动防爆冷白吊灯 + 壁挂生命雷达 & 红色上升拉杆 + 导轨摩擦火花）+ 外部 12m 无缝下拉循环竖井（180 帧循环），内置 **`Shaft_Concrete_Blend`**（`f1..95` 猩红肉岩 → `f135..180` 冰冷水泥，直接体现 `-38m` 出生态触发 Boss 退散！）。 |
| **8. 环境 C（夜雨地面井架）** | `models/master_surface_headframe_v1.blend` | 5.3 MB | 11.2m 高锈蚀黑钢工字梁井架 + 双天轮 + 钢索 + 旋转红警示灯 + 升至 `0m` 的半开钢笼 + 夜雨冷蓝月光与雨丝 + 笼门外湿润水泥地上的 **3 枚抽动组织样本** + **`Crimson_Spread_Factor`** 节点驱动的暗红有机血管向干净水泥蔓延！ |

---

## 二、老陈 17 段纯真人光学动捕库目录（`laochen_actions_showcase.blend`）

所有动作均来源于 Mixamo 真实人类光学动捕库（`Linzhan/Mixamo-Animations-Characters`），已保存在 `bpy.data.actions`（勾选 `Fake User`）并串联在 `EP03_Mocap_TrackA / TrackB` 双轨 10 帧淡入淡出 NLA 轨道上：

1. `EP03_01a_S01_Fast_Run`（`Fast_Run.fbx`）— S01 狂奔冲向惨叫声
2. `EP03_01b_S01_Point_Call_Ahead`（`Pointing_Forward.fbx`）— S01 前指呼喊“老赵！怎么了？！”
3. `EP03_02a_S01_Run_To_Stop`（`Run_To_Stop_3.fbx`）— S01 急刹停步
4. `EP03_02b_S01_LookDown_Headlamp`（`Looking_Down.fbx`）— S01 低头震惊盯着亮灯空头盔与第 3 颗裂心
5. `EP03_03_S01_Terrified_20Eyes`（`Terrified.fbx`）— S01 抬头惊见 20 眼与半透明大脑惊骇后退
6. `EP03_04a_S02_Draw_FlareGun`（`Drawing_Gun.fbx`）— S02 拔出双管信号枪
7. `EP03_04b_S02_Shoot_FlareGun_P1`（`Shooting_Pistol.fbx`）— S02 双手瞄准击发信号弹（真实后坐力动捕）
8. `EP03_05a_S02_Shoulder_Hit_Slash`（`Hit_Reaction_6.fbx`）— S02 左肩被飞眼划伤受击剧震
9. `EP03_05b_S02_Push_POV_InCage`（`Push.fbx`）— S02 奋力推 POV 进电梯钢笼
10. `EP03_06a_S02_Throw_Grenade_P1`（`Throw_Grenade_2.fbx`）— S02 蹲姿拔栓高抛手榴弹（真实扔雷动捕）
11. `EP03_06b_S02_Duck_Blast_Cover`（`Ducking_2.fbx`）— S02 蹲在防破片钢板后抱头躲爆
12. `EP03_07a_S03_Pull_Ascent_Lever`（`Pulling_Lever.fbx`）— S03 猛拉电梯上升拉杆（真实拉杆动捕）
13. `EP03_07b_S03_Check_Radar_Panic`（`Nervously_Look_Around.fbx`）— S03 紧张环顾盯生命雷达 `[!] TARGET LOST`
14. `EP03_08a_S04_Panic_Double_Flare`（`Gunplay_2.fbx`）— S04 电梯内跪姿慌乱双发信号弹点真脑
15. `EP03_08b_S04_Drop_Last_Grenade`（`Toss_Grenade.fbx`）— S04 垂直丢下最后一颗手榴弹
16. `EP03_09a_S05_Kneel_Exhausted`（`Kneeling_Down.fbx`）— S05 冲出地面脱力跪倒
17. `EP03_09b_S05_Exhausted_Breathing`（`Kneeling_Idle.fbx`）— S05 双膝跪地喘息平复

---

## 三、关键着色器与动画驱动接口（可直接 K 帧控制）

| 资产 | 节点 / 骨骼名称 | 用途与取值 |
| :--- | :--- | :--- |
| **Boss（一/二阶段）** | 物体 `obj.color[3]` × 材质 `BoC_Fade_Alpha` | 瞬移虚化 / 1 真 3 幻分身透明度（`0.0` 完全透明 ~ `1.0` 实体，发光眼同步衰减） |
| **Boss 二阶段骨骼** | `Lobe_L` / `Lobe_R` / `Heart_Core` / `Heart_Eye` | 裂脑开合（绕 Z 轴 ±25° 展开 10 根肋骨与动脉筋膜）、心脏搏动、内部琥珀眼球独立追踪 |
| **老陈左肩伤痕** | `LaoChen_AlienIchor_Mat` → `Ichor_Glow` | 被飞眼划伤前设为 `0.0`，S02 被划伤后 K 帧至 `0.85` 渗出暗红荧光黏液 |
| **环境 B 竖井生态切换** | `EP03_ShaftWall_BiomeSwitch_Mat` → `Shaft_Concrete_Blend` | `0.0` = 湿润猩红血肉岩壁；`1.0` = 冰冷水泥衬砌（`-38m` 离开猩红区） |
| **环境 C 终极反转蔓延** | `EP03_SurfaceConcrete_Infect_Mat` → `Crimson_Spread_Factor` | `0.0` = 干净夜雨水泥；`1.0` = 暗红有机血管从 3 枚组织样本向四周水泥疯狂扩散 |

---

## 四、5 个粗剪镜头工程清单（Windows 直接双击精修，总计 `1,941` 帧 / `64.7s @ 30fps`）

> 所有 5 个镜头工程均已完成 `pack_all()` 打包（`unpacked=0`、`broken_tex=0`、无外部库链接），Windows 端 `git pull` 后直接用 Blender 5.0+ 打开即可精修灯光、运镜、材质与渲染，零粉图、零路径报错。

| 镜号 | 工程文件（`shots/`） | 帧数 / 时长 | 核心内容与接手精修要点 |
| :--- | :--- | :---: | :--- |
| **S01** | `shots/shot01_sprint_hearts_reveal.blend` | `1..186`<br>(`6.2s`) | 开放式 T 字猩红矿道底端直接开跑（真跑步抖动 + 左三分位 `异常封控` 老陈 + 左下朝内生物扫描仪）→ 右转案发腔室急刹盯破头盔 → `0.3s` 猛抬头见 20 飞眼与 P1 克脑 → `1.07s` 防跳出潜水员戴夫黄定格卡（`audio/sfx_dave_yellow_card.wav`）→ 破冰扑脸。 |
| **S02** | `shots/shot02_p1_swarm_grenade.blend` | `1..375`<br>(`12.5s`) | 低头一把抄起老赵旁边的暗红左轮 `The Undertaker` 抬头 5 连射点爆 5 只飞眼 → 沿 T 字横道左撤进北壁“马头门”铁笼 → 门口第 6 枪 + 老陈左肩划破 + `0.8s` 黑暗暗角 → 老陈扔第 1 枚手榴弹清光剩余飞眼爆出 3 块组织样本 → P1 克脑凝实交棒 S03。 |
| **S03** | `shots/shot03_p2_split_radar.blend` | `1..285`<br>(`9.5s`) | 实拍骨骼裂脑（`Lobe_L/R` 撕开露 10 根弯曲骨肋 + 跳动猩红心脏 + 锁定 POV 的琥珀独眼）→ 老陈 0.2s 极限摔铁栅门 + 猛拍急升闸火星四溅 → 推镜锁焦笼壁 1998 复古生物雷达屏 **`[!] TARGET LOST / 信号清零`**。 |
| **S04** | `shots/shot04_shaft_4brains_combat.blend` | `1..645`<br>(`21.5s`) | 竖井急升 4 组强反差切镜：四脑（1 真 + 3 假）穿墙现形 → 老陈恐慌双管信号枪第 1 枪穿虚影、第 2 枪引燃真身 `On Fire!` → 探出笼沿垂直俯拍砸最后 1 枚手榴弹轰飞真身 `-7.5m`（唯一吃击退 Boss）→ 燃烧真脑反扑 + 3 幻影急速凝实（`alpha 0.38→0.90`）。 |
| **S05** | `shots/shot05_boundary_surface_ending.blend` | `1..450`<br>(`15.0s`) | `-38m` 灰岩分界切换（`Shaft_Concrete_Blend 0→1`）四脑骤停抬头死盯 1 秒后沉入深渊脱战 → `X=+60m` 夜雨黑钢井架出井（旋转红警灯 + 雨丝）→ 瘫坐老陈破袖渗琥珀孢液 → 3 块组织样本把湿水泥染红蔓延（`Crimson_Spread_Factor 0.02→1`）+ HUD 警报 `地表异常源：0→1（正在蔓延）` → `3.0s` 卷宗封存黑卡。 |

---

## 五、Windows 一键重跑脚本

在 `episodes/terraria-archive-03-boc/` 下双击或在终端运行（`assets/props/boss_card/`、`assets/textures/ep03_ui/` 与 `audio/` 均已随仓提交）：

```bat
:: 仅重跑 Boss + 飞眼（自动同步至 shared-models）
rebuild_win.bat --boss

:: 仅重跑老陈角色 + 核心道具 + 17段动作
rebuild_win.bat --char

:: 仅重跑 3 大主环境场景（含开放式 T 字溶洞）
rebuild_win.bat --env

:: 仅重新生成全部 5 个镜头粗剪工程 (shots\shot01..05_*.blend)
rebuild_win.bat --shots

:: 全部模型 + 全部 5 镜重建
rebuild_win.bat --all-shots
```

> 预渲染质检图存放在本地 `episodes/terraria-archive-03-boc/previews/`（已按 `.gitignore` 忽略不进 Git，保持仓库轻量）。
