# 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》逐镜制片清单（S01–S07）

> **母版资产基座**：  
> - 主矿井环境：[master_mine_v1.blend](master_mine_v1.blend)（主隧道 `Y = -36m..+6.8m`，净宽 `3.35m` / 净高 `3.0m`；左右防爆掩体凹槽 `Y = -1.6m..+2.0m`；双态集合 `03_S01_Ebonstone_Wall_Intact` / `04_S02_Ebonstone_Cavern_Breached`）  
> - 矿工绑定库：[laozhou_miner_rig.blend](assets/miner/laozhou_miner_rig.blend)（老周 1.75m，含 19 套已校准 Mixamo 真人动捕 + 铁镐 + 雷管 + 真实 Spot 头灯）  
> - Boss 模块库：[prop_eow_v1.py](src/prop_eow_v1.py)（72 节 356 眼世界吞噬怪，支持任意 3D S 型样条盘行与 `EoW_Eye_Awake_Glow` 睁眼发光驱动）  
> - 渲染引擎：`BLENDER_EEVEE` @ `30fps`（双相机同步配置：`MINECAM_16x9` `1920×1080` 用于 B 站 + `MINECAM_9x16` `1080×1920` 用于抖音）

---

## 一、全片 7 镜头总览表（总计 `55.0 秒` / `1,650 帧 @ 30fps`）

| 镜号 | 片长 / 帧数 | 独立工程文件 | 场景图层与空间区间 | 机位 & 运镜 | 人物 / Boss 与精确动作 | 新增道具 / 特效 |
|---|---|---|---|---|---|---|
| **S01**<br>炸紫石 | `0:00.0–0:05.5`<br>`165 帧` | `shots/shot01_blast_ebonstone.blend` | `master_mine_v1`：`03_S01_Intact` **ON**（`f=150` 爆炸白闪瞬间切为 `04_S02_Breached`）；区间 `Y = -1.5m .. +6.5m` + **左防爆凹槽** | `22mm` 第一人称 `MINECAM-07`：从通道 `(-0.35, 0.9, 1.56)` 拍老周砸紫石 → 随老周贴雷管后撤进**左防爆凹槽** `(-2.35, 0.35, 1.28)` 探头偷看 → `f=148` 强爆破闪白高频震屏 | **老周**：<br>① `02_S01_Pickaxe_2H_WallHit`（砸紫石 2 记火星四溅）<br>② `03_S01_Kneel_Plant_Bomb`（紫石缝埋红雷管）<br>③ `09_S06_Fast_Run` 冲进左凹槽<br>④ `04_S01_Duck_Blast_Cover` 捂耳蹲躲 | 砸石橙白火星粒子、墙缝固定点燃雷管+引信火星、爆破强光球+冲击波烟尘碎石 |
| **S02**<br>紫球碎壳<br>+ 地震 | `0:05.5–0:10.5`<br>`150 帧` | `shots/shot02_shadow_orb_quake.blend` | `master_mine_v1`：`03_S01` **OFF**、`04_S02_Breached` **ON**；区间 `Y = +0.4m .. +8.5m` | `22mm` 第一人称：走出左防爆凹槽跟随老周沿铁轨前探至 `(-0.6, 3.5, 1.48)`，低头推进拍冒紫烟的**破碎暗影珠**与两侧旧碎壳 → `f=75` 突发矿井地震剧烈震屏+壁灯狂闪 | **老周**：<br>① `Bonus_S02_Careful_Walk` 沿铁轨前探<br>② `Bonus_S02_Kneel_Inspect` 蹲看碎紫球<br>③ `12_S06_Stumble_Back_Alt` 地震失衡扶木柱 | 爆后飘散尘雾、冒紫烟破碎珠壳、地震天花板落石碎屑、全矿道壁灯电压狂闪动画 |
| **S03**<br>复古终端<br>三重告警 | `0:10.5–0:15.5`<br>`150 帧` | `shots/shot03_terminal_alert.blend` | `master_mine_v1`：`04_S02_Breached` **ON**；区间 `Y = +3.2m .. +12m` | `22mm` 第一人称浅景深（对焦 `0.55m` 终端屏，右侧老周自然虚化）：左下方举起 **3D 复古军绿终端** → 三重绿字转紫字花屏 → `f=132` 猛放下终端仰头甩向黑洞 | **老周（背景右半画幅）**：<br>`Bonus_S02_Careful_Walk` 从 `Y=4.8 → 6.5` 一步步凑近炸穿的黑洞，冷白头灯探入深渊 | **3D `FieldTerminalRoot` 复古军绿终端**（带动态 3 帧高清中文字屏幕贴图 + 高频红闪 LED + 柔绿屏幕溢光） |
| **S04**<br>扭曲复眼<br>巨虫现身 | `0:15.5–0:25.5`<br>`300 帧` | `shots/shot04_winding_eyes_reveal.blend` | `master_mine_v1`：`04_S02_Breached` **ON** + 扩展深洞暗区 `Y = +4m .. +24m` | `22mm` 第一人称：头灯扫入黑暗深洞，先慢扫左侧凸起灰紫躯干 → 猛拉亮双头灯照满 S 型扭曲体节 → 惊恐后退半步，仰拍世吞破木梁直立张颚咆哮（定格末帧无缝接 `S05`） | **老周**：`07_S04_Terrified_Eyes`（僵直）→ `08_S04_Walk_Backwards`（踉跄后退 `Y=6.0→3.8`）<br>**世吞（72 节）**：`prop_eow_v1` 沿**不规则 3D S 型曲线**在矿道内扭曲盘行（严禁规则圆环！），`EoW_Eye_Awake_Glow` 从 `0.03 → 1.45` 齐刷刷亮眼睁开并向前突进咆哮 | 世吞 3D 样条游动与睁眼 K 帧、粘液微反光、被撞断飞散的木支架碎木块、口部毒绿雾气 |
| **S05**<br>戴夫式<br>警示黄卡 | `0:25.5–0:26.9`<br>`42 帧` | `shots/shot05_yellow_boss_card.blend` *(及合成脚本直接渲染 `42` 帧)* | 直接基于已锁定零错字 [ref_04_s05_dave_yellow_boss_card.jpg](storyboard_refs/ref_04_s05_dave_yellow_boss_card.jpg) | `0.12s` 急推闪切 → `1.18s` 胶片噪点 + RGB 微色散 + 低频微震定格 → `0.10s` VHS 撕裂解冻 | 静止高反差世吞咆哮定格卡（`世界吞噬怪 / EATER OF WORLDS / 检测到 72 处独立生命体征`） | 合成层直接制作（100% 锁定 `ref_04` 质感，无需重复建模） |
| **S06**<br>矿道狂奔<br>1变2封路 | `0:26.9–0:45.5`<br>`558 帧` | `shots/shot06_run_split_blockade.blend` | `master_mine_v1` 完整 `42m` 长矿道（`Y = +3.5m → -28.0m`），`04_S02` **ON** | `22mm` 第一人称剧烈奔跑颠簸：`180°` 猛转身沿 `-Y` 追着前方 4m 老周狂奔 → `f=150..255` 急回头甩出最后一捆雷管看爆炸 → 甩回前方目睹第 2 条巨虫破右壁封死出口 → 踩滑摔地黑屏 | **老周**：`09_S06_Fast_Run`（`Y=+3.5 → -17.5`）→ `10_S06_Run_To_Stop` → `11_S06_Fall_To_Knees`（停在 `Y=-19.8`，**距前方巨虫保持 5–6m 绝不咬人！**）<br>**世吞（双曲线分裂）**：<br>① 追兵 1 号沿主矿道紧追，中段被炸隐藏 3 节爆出鳞片并断口长出新头逼近<br>② 分裂 2 号在 `Y=-25.5` 右侧岩壁破墙横贯铁轨封死退路 | 抛出点燃红雷管、炸断火球与发光**暗影鳞片**粒子、**酸绿魔唾液**喷射、老周脱飞滚落铁轨的**独立带灯黄色安全帽** |
| **S07**<br>摔地残镜<br>腐化蔓延 | `0:45.5–0:55.0`<br>`285 帧` | `shots/shot07_corruption_spread.blend` | `master_mine_v1` 矿道中深段 `Y = -17m .. -24m` 贴地泥洼视角 | `28mm` 贴地倾斜机位（`Z = 0.14m`，Roll `14°` 模拟碎屏头盔倒在泥水里），几乎固定仅伴极微弱呼吸/电流颤动 | 无活体人物与 Boss（前方 2 米铁轨旁静躺老周裂痕空安全帽，残存冷白头灯斜照右侧灰岩壁） | 裂痕黄色安全帽 + 地面散落发光**暗影鳞片** + 右侧湿灰岩壁**程序化紫黑脉络「腐化蔓延」遮罩动画**（Noise + ColorRamp 逐帧吞噬扩散） |

---

## 二、复用与新建小道具清单（统一封装在 `src/ep02_shot_utils.py`）

为了保证 7 个镜头视觉统一且一键可重跑，所有跨镜头共用组件集中在 [ep02_shot_utils.py](src/ep02_shot_utils.py)：
1. **第一人称记录仪套件**：自动创建 `MINECAM_16x9` + `MINECAM_9x16` 双相机、挂载持机者冷白 `Cam_Headlamp_Spot` 头灯、支持程序化呼吸微抖 / 狂奔颠簸 / 地震 / 爆炸高频震屏；
2. **老周 NLA 编排器**：按需从 `laozhou_miner_rig.blend` 加载动作、自动平滑拼接 NLA Strip、同步切换 `Props_Pickaxe` / `Props_Dynamite` 显隐与根位移路径；
3. **公共轻量特效道具**：
   - `build_field_terminal()`：1998 复古军绿手持终端 + Python 生成的高清三阶段告警屏 PNG（`S03`）；
   - `build_planted_dynamite()` + `spawn_blast_fx()`：墙缝/抛掷雷管、爆破强光球、碎石与火星（`S01`、`S06`）；
   - `build_shadow_scales_and_spit()`：深靛紫暗影鳞片与酸绿魔唾液（`S06`、`S07`）；
   - `build_fallen_cracked_hardhat()`：可独立翻滚/静躺且自带实光头灯的裂痕安全帽（`S06`、`S07`）；
   - `attach_corruption_spread_driver()`：给右侧矿壁材质注入可 K 帧的暗紫脉络蔓延节点（`S07`）。

---

## 三、逐镜推进顺序与 QA 验收标准

每个镜头单独脚本生成 `shots/shot0X_*.blend`，并在 `previews/shots/s0X_*.png` 输出 4 张关键帧验证图（开头 / 转折 / 高潮 / 结尾）人工视觉核验通过后再推进下一镜：
1. `shot01_blast_ebonstone.blend`（先打通全套 `ep02_shot_utils.py` 底座与双相机规范）
2. `shot02_shadow_orb_quake.blend`
3. `shot03_terminal_alert.blend`
4. `shot04_winding_eyes_reveal.blend` + `shot05_yellow_boss_card.blend`
5. `shot06_run_split_blockade.blend`
6. `shot07_corruption_spread.blend`
7. 全片 1080p 渲染 → `apply_cctv_vhs_video.py` 后期合成（1998 时间码 + VHS 噪点 + 警示黄卡无缝切入 + 音频混音）→ 输出 B 站 16:9 与抖音 9:16 双成片！
