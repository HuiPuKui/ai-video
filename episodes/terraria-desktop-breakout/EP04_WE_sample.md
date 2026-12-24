# 第四期能发 Wallpaper Engine 吗？

2026-12-24 · 纯桌面版。本文取代上一稿中的骷髅王战斗及游戏内回血桥段。

**推荐先做 Windows 互动网页壁纸小样，保留试播片和体验版的同一套交互。** 没有在本次检索中看到能直接证实「喂养泰拉克眼」的同款。桌宠交互有先例，克眼题材也有先例，两者相加后会有多少人订阅、多少人关注账号仍未知。

## 22 秒拍法

《我从回收站捡回了一只克苏鲁之眼》。桌面右下角是画出来的小桶，旁边留一块空地，远离真正的系统图标。

| 时间 | 动作 | 观众也能复现的操作 |
|---|---|---|
| 0–4 秒 | 每次鼠标靠近，桶后面的眼睛就缩回去。第三次，它慌得把桶一起拖走了 | 移动鼠标 |
| 4–9 秒 | 鼠标留下一颗红心就退开。它猛地张嘴叼走心，没吃 | 在窝旁空地单击 |
| 9–15 秒 | 你把它往桶的方向拎，它闭眼挣扎。你越过桶放在旁边的新窝，名字叫「小眼的家」 | 在壁纸内用左键拖放。也可点一次选中，再点小窝 |
| 15–22 秒 | 鼠标像开头那样靠近。它不躲了，把心推到你面前，把窝里的空位让给你，名字变成「我们的家」 | 靠近触发。心、桶、窝、文字都由壁纸绘制 |

如果想做更有辨识度的动作，让它把那颗心当成第二个枕头。它先给自己垫好，看到鼠标，又把枕头推给你。删掉一次撞墙或转圈，给观众时间看它犹豫。拍摄时放大特写。桌宠在日常使用时可以调小，留出可重播开关。

## 实现与发布边界

- [Web 环境](https://docs.wallpaperengine.io/en/web/first/environment.html)在桌面图标下方。鼠标经过其他窗口也可能传回坐标，点击其他窗口不会传入。点真实桌面图标也会把左键传给壁纸，建议把投喂限定在画出的食盆附近。不要依赖右键、滚轮、键盘或真实文件事件。无法在软件窗口上层跟随或主动拽走系统鼠标。只做壁纸内的小窝改名。桌面版 Web [不支持 Android 传输](https://docs.wallpaperengine.io/en/web/overview.html)。
- [创建 Web 壁纸](https://docs.wallpaperengine.io/en/web/first/gettingstarted.html)，独立目录仅放页面、逻辑和已获权素材。上传会带上整个目录，包括隐藏文件。保留本地工程备份，不要直接选原拍摄工程。按[发布说明](https://docs.wallpaperengine.io/en/scene/first/publishing.html)在编辑器选择 Workshop → Share Wallpaper on Workshop，设置年龄分级、准确预览、说明和可见性。确认权利后先用 Steam 好友可见测试，再公开。好友可见不等于任意群友拿链接就能访问。
- [Steam 订户协议第 6.D 节](https://store.steampowered.com/subscriber_agreement/?l=english)、[Wallpaper Engine 工坊附加条款](https://store.steampowered.com/workshopeula/431960/?l=english)与[泰拉论坛工具规则](https://forums.terraria.org/index.php?threads/modding-pc-only-rules-guidelines.286/)没有为此次克眼独立壁纸提供已确认的角色许可。用原版形象、贴图、音效前逐项核对权利，必要时[向 Re-Logic 询问](https://re-logic.com/#contact)，明确写 Wallpaper Engine、免费公开订阅、好友测试、展示视频和素材来源。已有他人作品不能代替授权。若要尽快发，可用独立设计、有完整权利的小怪物。不要带入拍摄版 EXE、导出纹理和操作真实回收站的逻辑。工坊预览避免广告或不可复现的演出。
- 试播与试用分开判断。抖音第一期每万播约 1.04 个归因关注。按相同平台和发布时长记录 24 小时、48 小时、7 天的新增关注、播放、主动问角色后续和求下载人数。没有同龄基线就从这期建表。工坊当前订阅数单独观察。不能把关注增长归功于工坊，也不要把当前订阅除以历史订阅当作固定日期留存。

## 样本审核

主检索按下列 13 个查询的第一页各最多 30 条，取 Steam app 431960、公开、Everyone、未封禁、Wallpaper 条目，按 ID 去重。表中为 [Steam 公开接口](https://partner.steamgames.com/doc/webapi/ISteamRemoteStorage#GetPublishedFileDetails) 及工坊作品页的当前订阅与收藏快照。互动据作者说明，未下载安装。日期按 UTC。CSV 保留首次命中词、位置和独立复核补充项。排序、语言、版本重复和作品年龄均有影响，不能据此估计普遍成功率。

独立复核后，11 条克眼关键词结果中，仅取标题明确含 Terraria 且为同类型 Scene 的五条。Quake Champions 同名作品、非同类型视频、未标明游戏的同名作品和变体另列。五条不能代表所有泰拉壁纸。「真克眼」虽为 Web，也不能由此推断它能投喂。

13 个 Web 桌宠标题样本有 12 位作者。去掉不足 30 天的新稿，剩 10 条，中位数 532.5，8 条不足千订阅。其中《深海女仆》普通和高清两版内容相同；再去掉高清版，余 9 条中位数 674，7 条不足千订阅。投喂、拖入窝、摸头等功能并不保证高订阅。

## 旧数据还能支撑什么

[神吞喂食](https://www.bilibili.com/video/BV18vtE6gEPJ/) 7,357 播与 107 分享，[同作者桌面召唤](https://www.bilibili.com/video/BV1uwto6jEyL/) 2,291 播与 4 分享。能支持把喂食拍成易读动作。另看[尝试删除桌宠](https://www.youtube.com/shorts/Hs02enyJ9VE)约 1,456 播，和同频道 8 条中位数 1,370.5 很接近，回收站题材没有必然优势。跨平台数字不要合并。[前一轮取样](./EP04_RESCUED_EYE.md)中的战斗报恩故事仅作背景。

## 泰拉克眼，同类场景壁纸

5 项，当前订阅中位数 114，范围 23–807，低于 1000 的有 5 项。

| 作品 | 发布 | 类型 | 当前订阅 | 收藏 |
|---|---|---|---:|---:|
| [Terraria Eye of Cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=3517428630) | 2025-07-05 | Scene | 23 | 1 |
| [Terraria EyeofCthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=3715320570) | 2026-04-27 | Scene | 104 | 6 |
| [The Eye Of Cthulhu (Terraria)](https://steamcommunity.com/sharedfiles/filedetails/?id=2414714571) | 2021-03-04 | Scene | 114 | 11 |
| [Terraria Eye Of Cthulhu（泰拉瑞亚克苏鲁之眼）](https://steamcommunity.com/sharedfiles/filedetails/?id=2029739668) | 2020-03-21 | Scene | 317 | 15 |
| [Hystar x Terraria - Eye of Cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=3596364243) | 2025-10-30 | Scene | 807 | 46 |

## Web 类型，标题含桌宠、桌面宠物、desktop pet、virtual pet 或 tamagotchi

13 项，当前订阅中位数 358，范围 13–2697，低于 1000 的有 11 项。

| 作品 | 发布 | 类型 | 当前订阅 | 收藏 |
|---|---|---|---:|---:|
| [【Steins;Gate】未来道具研究所 4k 昼夜交替 音频响应 桌宠互动](https://steamcommunity.com/sharedfiles/filedetails/?id=3861557090) | 2026-12-23 | Web | 13 | 2 |
| [大肥鱼的小屋 · 鲸鱼女仆桌宠](https://steamcommunity.com/sharedfiles/filedetails/?id=3846083140) | 2026-11-26 | Web | 19 | 2 |
| [若叶睦 -白天黑夜双背景-自带可互动桌宠（详细介绍在评论区按需观看）](https://steamcommunity.com/sharedfiles/filedetails/?id=3852293175) | 2026-12-07 | Web | 87 | 7 |
| [Desktop pet - dinosaur](https://steamcommunity.com/sharedfiles/filedetails/?id=3496932397) | 2025-06-11 | Web | 113 | 2 |
| [【DeepSeek｜DSH｜大肥鱼】音乐一响，鲸鱼娘开炮！🐳💥｜音乐律动·弹幕桌宠](https://steamcommunity.com/sharedfiles/filedetails/?id=3832209531) | 2026-11-02 | Web | 156 | 6 |
| [Taokaka desktop pet](https://steamcommunity.com/sharedfiles/filedetails/?id=3761621299) | 2026-07-10 | Web | 191 | 14 |
| [大肥鱼 深海女仆 · 桌宠 · 高清版](https://steamcommunity.com/sharedfiles/filedetails/?id=3837647806) | 2026-11-11 | Web | 358 | 24 |
| [Pikachu Tamagotchi](https://steamcommunity.com/sharedfiles/filedetails/?id=2077778460) | 2020-04-29 | Web | 391 | 8 |
| [大肥鱼 深海女仆 · 桌宠](https://steamcommunity.com/sharedfiles/filedetails/?id=3833641869) | 2026-11-04 | Web | 674 | 29 |
| [Live2D桌宠模型丨DS鲸鱼娘（自用）](https://steamcommunity.com/sharedfiles/filedetails/?id=3821479234) | 2026-10-17 | Web | 853 | 26 |
| [Virtual Pet](https://steamcommunity.com/sharedfiles/filedetails/?id=2998619072) | 2023-07-03 | Web | 894 | 80 |
| [少前桌宠](https://steamcommunity.com/sharedfiles/filedetails/?id=2162455102) | 2020-07-11 | Web | 1904 | 318 |
| [Dragon Egg pet : Karence 桌面宠物](https://steamcommunity.com/sharedfiles/filedetails/?id=838582166) | 2017-01-09 | Web | 2697 | 48 |

## 延伸案例，按题材选取，未计入中位数

单独列出供复核。

| 作品 | 发布 | 类型 | 当前订阅 | 收藏 |
|---|---|---|---:|---:|
| [Terraria True Eye of Cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=2744146130) | 2022-02-05 | Web | 129 | 6 |
| [Isaac interactive wallpaper](https://steamcommunity.com/sharedfiles/filedetails/?id=2473674542) | 2021-05-01 | Web | 17821 | 841 |
| [Devourer of Gods Calamity Terraria (Customisable)](https://steamcommunity.com/sharedfiles/filedetails/?id=3267658708) | 2024-06-14 | Scene | 18200 | 1146 |
| [桌面鱼池](https://steamcommunity.com/sharedfiles/filedetails/?id=3810169247) | 2026-09-29 | Web | 29669 | 1189 |
| [NEEDY GIRL OVERDOSE 【Interactive】](https://steamcommunity.com/sharedfiles/filedetails/?id=3091643707) | 2023-11-22 | Scene | 34017 | 3371 |
| [Interactive Dragon Cursor](https://steamcommunity.com/sharedfiles/filedetails/?id=3544761534) | 2025-08-08 | Web | 71893 | 3488 |
| [DDLC Interactive Chibis](https://steamcommunity.com/sharedfiles/filedetails/?id=1237159528) | 2017-12-20 | Web | 104583 | 10470 |
| [Interactive Reptile Cursor](https://steamcommunity.com/sharedfiles/filedetails/?id=3544773177) | 2025-08-08 | Web | 191963 | 6641 |
| [INTERACTIVE Cat](https://steamcommunity.com/sharedfiles/filedetails/?id=864286576) | 2017-02-15 | Web | 468893 | 25525 |

## 关键词命中但未计入泰拉场景组

单独列出供复核。

| 作品 | 发布 | 类型 | 当前订阅 | 收藏 |
|---|---|---|---:|---:|
| [克苏鲁之眼](https://steamcommunity.com/sharedfiles/filedetails/?id=3708997816) | 2026-04-18 | Scene | 2 | 0 |
| [Eye of Cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=3350384957) | 2024-10-17 | Scene | 16 | 2 |
| [Terraria remix eye of cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=1632429530) | 2019-01-22 | Video | 26 | 0 |
| [克苏鲁之眼](https://steamcommunity.com/sharedfiles/filedetails/?id=3192778332) | 2024-03-20 | Video | 47 | 4 |
| [eye of cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=2789444328) | 2022-04-04 | Scene | 87 | 5 |
| [Eye of Cthulhu](https://steamcommunity.com/sharedfiles/filedetails/?id=2119210024) | 2020-06-04 | Video | 481 | 52 |

## 检索入口

- [桌宠（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=%E6%A1%8C%E5%AE%A0&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [虚拟宠物（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=%E8%99%9A%E6%8B%9F%E5%AE%A0%E7%89%A9&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [互动桌宠（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=%E4%BA%92%E5%8A%A8%E6%A1%8C%E5%AE%A0&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [desktop pet（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=desktop+pet&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [virtual pet（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=virtual+pet&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [tamagotchi（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=tamagotchi&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [interactive cat（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=interactive+cat&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [pet simulator（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=pet+simulator&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [eye of cthulhu](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=eye+of+cthulhu&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english)
- [克苏鲁之眼](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=%E5%85%8B%E8%8B%8F%E9%B2%81%E4%B9%8B%E7%9C%BC&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english)
- [泰拉瑞亚 桌宠](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=%E6%B3%B0%E6%8B%89%E7%91%9E%E4%BA%9A+%E6%A1%8C%E5%AE%A0&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english)
- [terraria interactive（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=terraria+interactive&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
- [mouse pet（限 Web）](https://steamcommunity.com/workshop/browse/?appid=431960&searchtext=mouse+pet&browsesort=textsearch&section=readytouseitems&p=1&numperpage=30&l=english&requiredtags%5B%5D=Web)
