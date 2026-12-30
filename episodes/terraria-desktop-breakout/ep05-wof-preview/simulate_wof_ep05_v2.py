#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EP05 血肉墙 v2 高密博弈版（42.0s）真桌面实机模拟渲染器
在 v1 基础上压缩全部空拍，并植入 3 个 0.3 秒看懂的「真 Win11 窗口反制」爆点：
  Block 1 (00.0-04.0s): ① 揪向导胸前衣服扔岩浆 -> 左侧破壁冲出 1080p 通天血肉墙（顺手吞掉左桌面文件）
  Block 2 (04.0-08.5s): ② 窗内开枪撞左框弹回 -> 砸穿标题栏站窗顶跨桌面扫射肉山
  Block 3 (08.5-13.5s): ③ 肉山拽出《Windows Defender 防火墙》挡子弹 -> 【新】鼠标飞去点防火墙 × 被饿鬼触手一把拍飞！
  Block 4 (13.5-19.0s): ④ 鼠标拖泰拉窗绕到肉山背后偷袭暴击 -> 肉山双眼 180° 泛红倒转，舌头抡窗回最右（顺路撞飞防火墙）
  Block 5 (19.0-25.0s): ⑤ 【新】肉山双眼爆射招牌紫激光 -> 玩家光速点「最小化 _」缩进任务栏装死 -> 肉山愣住（？），舌头扎进任务栏生生把泰拉窗“钓”回桌面！
  Block 6 (25.0-29.5s): ⑥ 舌头把窗顶主角“扣篮”砸回游戏窗 -> 【新】玩家绝境猛点「最大化 □」，窗口暴涨全屏硬把肉山顶退一截！
  Block 7 (29.5-35.0s): ⑦ 肉山彻底暴走，顶回最大化窗口一路横向挤压（顶不住了！！-> 要扁了！！）至最小宽度碾死主角立碑，冲出右屏退场、窗口复原
  Block 8 (35.0-42.0s): ⑧ 镜像推镜：主角床边极速复活撞见白光真向导（“刚刚谁扔的我？”）-> 向导单手拎起主角扔进岩浆立碑完结！

输出：
  - ep05_wof_simulation_v2.gif         (640x360 @ 12fps 清晰无噪点调色板优化 GIF)
  - ep05_wof_simulation_v2.mp4         (1280x720 @ 20fps 高清预览视频)
  - ep05_wof_storyboard_sheet_v2.jpg   (16 格 4x4 全节奏节点分镜总览图)
"""
from __future__ import annotations

import math
import os
import random
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Paths
SCRIPT_DIR = Path(__file__).resolve().parent
EP_ROOT = SCRIPT_DIR.parent
TEX_DIR = EP_ROOT / "src" / "TerrariaChaosLab" / "Assets" / "Textures"
GUIDE_STRUGGLE_PATH = TEX_DIR / "GuideCollarStruggle.png"
GUIDE_BUBBLE_PATH = TEX_DIR / "GuidePanicBubble.png"

OUT_MP4 = SCRIPT_DIR / "ep05_wof_simulation_v2.mp4"
OUT_GIF = SCRIPT_DIR / "ep05_wof_simulation_v2.gif"
OUT_SHEET = SCRIPT_DIR / "ep05_wof_storyboard_sheet_v2.jpg"

LOG_W, LOG_H = 1920, 1080
OUT_W, OUT_H = 1280, 720
FPS = 20
DURATION = 42.0
TOTAL_FRAMES = int(round(DURATION * FPS))  # 840 frames

ORIG_WIN_X, ORIG_WIN_Y = 1040.0, 225.0
ORIG_WIN_W, ORIG_WIN_H = 800.0, 580.0
TITLE_BAR_H = 36.0
TASKBAR_H = 48.0
TASKBAR_TERRARIA_X = LOG_W * 0.5 + 101.0
TASKBAR_TERRARIA_Y = LOG_H - TASKBAR_H * 0.5

CLIENT_FLOOR_Y = 408.0
LAVA_X1, LAVA_X2 = 120.0, 380.0
BED_X = 635.0


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    t = clamp(t)
    return a + (b - a) * t


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t: float) -> float:
    t = clamp(t)
    return t * t * t


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int, int]
    size: float
    life: float
    max_life: float
    gravity: float = 420.0
    in_client: bool = False


@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    bounced: bool = False
    in_client: bool = False


@dataclass
class Popup:
    x: float
    y: float
    vx: float
    vy: float
    text: str
    color: Tuple[int, int, int]
    life: float
    max_life: float
    size: int = 28
    in_client: bool = False


@dataclass
class FrameState:
    t: float
    frame_idx: int
    cam_zoom: float
    cam_cx: float
    cam_cy: float
    shake_x: float
    shake_y: float

    # Terraria real Win11 window
    win_visible: bool
    win_x: float
    win_y: float
    win_w: float
    win_h: float
    win_alpha: float
    win_title: str
    win_btn_highlight: str  # "", "min", "max", "close"
    win_is_maximized: bool
    win_max_shockwave: float
    player_hp: int
    player_max_hp: int
    chat_lines: List[Tuple[str, Tuple[int, int, int]]]
    taskbar_terraria_flash: float

    # Desktop props (2 left-side files)
    files_alive: Tuple[bool, bool]

    # Inside-window actors
    in_player_visible: bool
    in_player_x: float
    in_player_y: float
    in_player_dir: int
    in_player_walk: float
    in_player_holding_guide: bool
    in_player_gun_aim: int
    in_player_gun_flash: float
    in_player_rot: float
    in_player_hoisted: bool
    in_player_dead: bool
    in_player_respawn_flash: float

    guide_state: str
    guide_x: float
    guide_y: float
    guide_dir: int
    guide_rot: float
    guide_struggle_frame: int
    guide_bubble_frame: int
    guide_walk: float
    guide_respawn_flash: float
    guide_speech: str
    player_speech: str
    tombstones: List[Tuple[float, float]]

    # Wall of Flesh overlay
    wof_visible: bool
    wof_front_x: float
    eye_override_target: Tuple[float, float]  # (-1,-1) = default tracking
    eye_rage: float
    wof_question_bubble: float  # >0 shows giant comic "?" above WoF when window vanishes into taskbar!
    laser_charge: float         # 0..1 purple charge rings on eyes
    laser_active: bool
    laser_end_x: float
    hungry_pos: List[Tuple[float, float]]
    tongue_visible: bool
    tongue_tip: Tuple[float, float]

    # Rooftop player
    rooftop_visible: bool
    rooftop_x: float
    rooftop_y: float
    rooftop_dir: int
    rooftop_walk: float
    rooftop_gun_visible: bool
    rooftop_recoil: float
    rooftop_flash: float

    # Real Win11 Windows Defender Firewall window
    fw_visible: bool
    fw_x: float
    fw_y: float
    fw_w: float
    fw_h: float
    fw_rot: float
    fw_close_hover: bool
    fw_intercepts: int
    fw_shield_flash: float
    fw_shield_pos: Tuple[float, float]

    # Real white mouse cursor
    cursor_visible: bool
    cursor_x: float
    cursor_y: float
    cursor_pressed: bool
    cursor_rot: float

    # Active VFX snapshots
    bullets: List[Tuple[float, float, float, float, bool, bool]]
    particles: List[Tuple[float, float, Tuple[int, int, int, int], float, bool]]
    popups: List[Tuple[float, float, str, Tuple[int, int, int], float, int, bool]]

    block_label: str
    subtitle: str


# ==============================================================================
# Deterministic 8-Block / 12-Beat High-Density Timeline Simulator (42.0s)
# ==============================================================================

def simulate_timeline() -> List[FrameState]:
    rng = random.Random(20261230)
    substeps = 3
    dt_frame = 1.0 / FPS
    dt = dt_frame / substeps

    particles: List[Particle] = []
    bullets: List[Bullet] = []
    popups: List[Popup] = []
    chat_lines: List[Tuple[str, Tuple[int, int, int]]] = []
    tombstones: List[Tuple[float, float]] = []

    hungry_y_frac = [0.14, 0.28, 0.42, 0.58, 0.72, 0.86]
    hungry_phase = [0.0, 1.1, 2.3, 3.4, 4.7, 5.6]
    hungry_pos = [[-220.0, LOG_H * f] for f in hungry_y_frac]

    files_alive = [True, True]
    guide_x, guide_y = 430.0, CLIENT_FLOOR_Y
    guide_vx, guide_vy = 0.0, 0.0
    guide_rot = 0.0
    guide_sacrificed = False

    in_player_x, in_player_y = 480.0, CLIENT_FLOOR_Y
    in_player_vx, in_player_vy = 0.0, 0.0
    in_player_rot = 0.0
    in_player_dead = False
    player_hp = 400
    player_max_hp = 400

    wof_front_x = -260.0
    rooftop_rel_x = 240.0
    rooftop_walk = 0.0
    rooftop_recoil = 0.0
    rooftop_flash = 0.0
    in_gun_flash = 0.0
    next_shot_t = 0.0

    fw_x, fw_y = -460.0, 118.0
    fw_w, fw_h = 390.0, 470.0
    fw_rot = 0.0
    fw_vx, fw_vy = 0.0, 0.0
    fw_recoil = 0.0
    fw_knocked = False
    fw_intercepts = 0
    fw_shield_flash = 0.0
    fw_shield_pos = (0.0, 0.0)

    # Slapped cursor physics (Block 3!)
    cursor_x, cursor_y = 1580.0, 620.0
    cursor_vx, cursor_vy = 0.0, 0.0
    cursor_rot = 0.0

    shake_time = 0.0
    shake_amp = 0.0
    ev: Dict[str, bool] = {}

    def spawn_burst(x: float, y: float, n: int, kind: str, in_client: bool = False):
        for _ in range(n):
            ang = rng.uniform(0.0, math.tau)
            spd = rng.uniform(95.0, 440.0)
            vx = math.cos(ang) * spd
            vy = math.sin(ang) * spd - rng.uniform(60.0, 210.0)
            if kind == "lava":
                col = rng.choice([(255, 110, 20, 255), (255, 185, 40, 255), (255, 240, 120, 255)])
                sz, grav = rng.uniform(5.0, 12.0), 580.0
            elif kind == "blood":
                col = rng.choice([(210, 24, 42, 255), (165, 14, 28, 255), (245, 55, 65, 255)])
                sz, grav = rng.uniform(5.0, 11.0), 560.0
            elif kind == "glass":
                col = rng.choice([(225, 245, 255, 240), (160, 220, 255, 230), (255, 255, 255, 245)])
                sz, grav = rng.uniform(4.0, 10.0), 500.0
            elif kind == "spark":
                col = rng.choice([(255, 225, 75, 255), (255, 130, 30, 255), (255, 250, 200, 255)])
                sz, grav = rng.uniform(4.0, 9.0), 300.0
            elif kind == "purple":
                col = rng.choice([(235, 80, 255, 255), (255, 180, 255, 255), (175, 42, 240, 245)])
                sz, grav = rng.uniform(4.5, 10.0), 260.0
            elif kind == "shield":
                col = rng.choice([(80, 210, 255, 255), (185, 242, 255, 255), (30, 145, 255, 245)])
                sz, grav = rng.uniform(4.0, 9.0), 260.0
            elif kind == "paper":
                col = rng.choice([(248, 248, 250, 255), (245, 215, 90, 255), (220, 230, 242, 255)])
                sz, grav = rng.uniform(7.0, 14.0), 240.0
            elif kind == "cloud":
                col = (248, 252, 255, 235)
                sz, grav = rng.uniform(7.0, 15.0), -40.0
            else:  # sweat
                col = (110, 215, 255, 240)
                sz, grav = rng.uniform(3.5, 6.0), 360.0
            life = rng.uniform(0.30, 0.75)
            particles.append(Particle(x, y, vx, vy, col, sz, life, life, grav, in_client))

    def add_popup(x: float, y: float, text: str, color: Tuple[int, int, int], size: int = 30, in_client: bool = False, life: float = 0.80):
        popups.append(Popup(x, y, rng.uniform(-30.0, 30.0), -115.0, text, color, life, life, size, in_client))

    def add_chat(msg: str, color: Tuple[int, int, int]):
        chat_lines.append((msg, color))
        if len(chat_lines) > 3:
            chat_lines.pop(0)

    def trigger_shake(duration: float, amp: float):
        nonlocal shake_time, shake_amp
        shake_time = max(shake_time, duration)
        shake_amp = max(shake_amp, amp)

    states: List[FrameState] = []

    for f_idx in range(TOTAL_FRAMES):
        for s_idx in range(substeps):
            t = f_idx * dt_frame + s_idx * dt

            if shake_time > 0.0:
                shake_time = max(0.0, shake_time - dt)
            if rooftop_recoil > 0.0:
                rooftop_recoil = max(0.0, rooftop_recoil - dt * 28.0)
            if rooftop_flash > 0.0:
                rooftop_flash = max(0.0, rooftop_flash - dt)
            if in_gun_flash > 0.0:
                in_gun_flash = max(0.0, in_gun_flash - dt)
            if fw_shield_flash > 0.0:
                fw_shield_flash = max(0.0, fw_shield_flash - dt)
            if fw_recoil > 0.0:
                fw_recoil = max(0.0, fw_recoil - dt * 55.0)

            win_visible = True
            win_x, win_y, win_w, win_h = ORIG_WIN_X, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H
            win_alpha = 1.0
            win_title = "Terraria: tModLoader"
            win_btn_highlight = ""
            win_is_maximized = False
            win_max_shockwave = 0.0
            taskbar_terraria_flash = 0.0

            cam_zoom = 1.0
            cam_cx, cam_cy = LOG_W * 0.5, LOG_H * 0.5

            in_player_visible = True
            in_player_dir = -1
            in_player_walk = 0.0
            in_player_holding_guide = False
            in_player_gun_aim = 0
            in_player_hoisted = False
            in_player_respawn_flash = 0.0

            guide_state = "dead"
            guide_dir = 1
            guide_walk = 0.0
            guide_respawn_flash = 0.0
            guide_speech = ""
            player_speech = ""

            wof_visible = False
            eye_override_target = (-1.0, -1.0)
            eye_rage = 0.0
            wof_question_bubble = 0.0
            laser_charge = 0.0
            laser_active = False
            laser_end_x = LOG_W + 40.0
            tongue_visible = False
            tongue_tip = (0.0, 0.0)

            rooftop_visible = False
            rooftop_x, rooftop_y = 0.0, 0.0
            rooftop_dir = -1
            rooftop_gun_visible = True

            fw_visible = False
            fw_close_hover = False

            cursor_visible = False
            cursor_pressed = False
            cursor_rot = 0.0
            slap_tentacle_pos = None  # optional override for Hungry tentacle #1 slapping mouse!

            block_label = ""
            subtitle = ""

            # ==================================================================
            # BLOCK 1 (0.0 - 4.0s): ① 揪向导扔岩浆 -> 左侧破壁冲出肉山吞文件
            # ==================================================================
            if t < 4.0:
                block_label = "Block 1/8 · ① 扔向导召唤左侧血肉墙"
                subtitle = "把向导直接扔进岩浆" if t < 1.95 else "它从屏幕左边出来了！"

                if t < 1.90:
                    cam_zoom = 1.68
                    cam_cx = ORIG_WIN_X + ORIG_WIN_W * 0.46
                    cam_cy = ORIG_WIN_Y + ORIG_WIN_H * 0.56
                elif t < 2.60:
                    k = ease_in_out_cubic((t - 1.90) / 0.70)
                    cam_zoom = lerp(1.68, 1.0, k)
                    cam_cx = lerp(ORIG_WIN_X + ORIG_WIN_W * 0.46, LOG_W * 0.5, k)
                    cam_cy = lerp(ORIG_WIN_Y + ORIG_WIN_H * 0.56, LOG_H * 0.5, k)

                if t < 0.25:
                    guide_state = "stand"
                    guide_x, guide_y = 430.0, CLIENT_FLOOR_Y
                    guide_dir = 1
                    in_player_x, in_player_y = 482.0, CLIENT_FLOOR_Y
                elif t < 1.38:
                    guide_state = "held"
                    in_player_holding_guide = True
                    in_player_x, in_player_y = 448.0, CLIENT_FLOOR_Y
                    ht = t - 0.25
                    guide_rot = math.sin(ht * 12.5) * 0.24 + math.sin(ht * 22.0) * 0.08
                    guide_x = in_player_x - 54.0
                    guide_y = in_player_y - 58.0
                    guide_dir = 1
                    if not ev.get("grab_yell"):
                        ev["grab_yell"] = True
                        add_popup(guide_x + 48, guide_y - 54, "？！", (255, 240, 120), size=36, in_client=True, life=0.40)
                    if t >= 0.58 and not ev.get("grab_yell2"):
                        ev["grab_yell2"] = True
                        add_popup(guide_x + 42, guide_y - 68, "别扔我!!", (255, 232, 105), size=32, in_client=True, life=0.80)
                    if int(t * 10) != int((t - dt) * 10):
                        spawn_burst(guide_x + 4, guide_y - 26, 2, "sweat", in_client=True)
                elif not guide_sacrificed:
                    guide_state = "thrown"
                    in_player_x, in_player_y = 448.0, CLIENT_FLOOR_Y
                    if not ev.get("guide_thrown"):
                        ev["guide_thrown"] = True
                        guide_vx, guide_vy = -275.0, -185.0
                        add_popup(guide_x, guide_y - 40, "啊啊啊啊——!!", (255, 110, 80), size=30, in_client=True, life=0.70)
                    guide_vy += 740.0 * dt
                    guide_x += guide_vx * dt
                    guide_y += guide_vy * dt
                    guide_rot -= 13.0 * dt
                    if guide_y >= CLIENT_FLOOR_Y + 26.0:
                        guide_sacrificed = True
                        guide_state = "dead"
                        spawn_burst(guide_x, CLIENT_FLOOR_Y + 22.0, 48, "lava", in_client=True)
                        spawn_burst(guide_x, CLIENT_FLOOR_Y + 12.0, 22, "blood", in_client=True)
                        add_chat("向导 Andrew 已被杀害！", (255, 65, 65))
                        add_chat("血肉墙苏醒了！", (195, 100, 255))
                        trigger_shake(0.36, 15.0)
                else:
                    in_player_x, in_player_y = 448.0, CLIENT_FLOOR_Y

                if t >= 2.15:
                    wof_visible = True
                    k = ease_out_cubic((t - 2.15) / 1.45)
                    wof_front_x = lerp(-240.0, 375.0, k)
                    if not ev.get("wof_erupt"):
                        ev["wof_erupt"] = True
                        trigger_shake(0.45, 16.0)
                        spawn_burst(24.0, 540.0, 32, "blood")
                    if wof_front_x > 110.0 and files_alive[0]:
                        files_alive[0] = False
                        spawn_burst(86.0, 175.0, 22, "paper")
                        spawn_burst(86.0, 175.0, 16, "blood")
                    if wof_front_x > 130.0 and files_alive[1]:
                        files_alive[1] = False
                        spawn_burst(86.0, 315.0, 22, "paper")
                        spawn_burst(86.0, 315.0, 16, "blood")

            # ==================================================================
            # BLOCK 2 (4.0 - 8.5s): ② 窗内撞左框弹回 -> 砸穿标题栏站窗顶扫射
            # ==================================================================
            elif t < 8.5:
                wof_visible = True
                if t < 5.65:
                    block_label = "Block 2/8 · ② 窗内开枪子弹撞左窗框弹回"
                    subtitle = "子弹撞窗框出不去！"
                    wof_front_x = lerp(375.0, 420.0, (t - 4.0) / 1.65)
                    in_player_visible = True
                    in_player_x, in_player_y = 448.0, CLIENT_FLOOR_Y
                    in_player_gun_aim = -1
                    if t >= next_shot_t:
                        next_shot_t = t + 0.12
                        in_gun_flash = 0.055
                        bullets.append(Bullet(in_player_x - 42.0, in_player_y - 22.0, -1240.0, rng.uniform(-70.0, 70.0), 0.72, False, True))
                elif t < 6.18:
                    block_label = "Block 2/8 · ② 主角砸穿标题栏跳上窗顶！"
                    subtitle = "直接站窗口上面打！"
                    wof_front_x = 420.0
                    in_player_visible = False
                    rooftop_visible = True
                    k = (t - 5.65) / 0.53
                    rooftop_rel_x = lerp(420.0, 250.0, ease_out_cubic(k))
                    jump_arc = -math.sin(k * math.pi) * 120.0 + (1.0 - k) * 65.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0 + jump_arc
                    rooftop_dir = -1
                    if not ev.get("rooftop_smash"):
                        ev["rooftop_smash"] = True
                        spawn_burst(win_x + 380.0, win_y + 6.0, 32, "glass")
                        trigger_shake(0.18, 8.0)
                else:
                    block_label = "Block 2/8 · ② 踩真实标题栏朝左狂扫肉山！"
                    subtitle = "直接站窗口上面打！"
                    wof_front_x = lerp(420.0, 485.0, (t - 6.18) / 2.32)
                    in_player_visible = False
                    rooftop_visible = True
                    wt = t - 6.18
                    rooftop_rel_x = 250.0 - math.sin(wt * 1.9) * 105.0
                    rooftop_walk += dt * 12.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    if t >= next_shot_t:
                        next_shot_t = t + 0.11
                        rooftop_recoil = 6.0
                        rooftop_flash = 0.055
                        bullets.append(Bullet(rooftop_x - 46.0, rooftop_y - 2.0, -1680.0, rng.uniform(-75.0, 75.0), 1.4, False, False))

            # ==================================================================
            # BLOCK 3 (8.5 - 13.5s): ③ 肉山拽防火墙挡子弹 + 【新】鼠标点防火墙 × 被触手拍飞！
            # ==================================================================
            elif t < 13.5:
                wof_visible = True
                in_player_visible = False
                rooftop_visible = True
                fw_visible = True

                k_adv = ease_out_cubic((t - 8.5) / 1.0)
                wof_front_x = lerp(485.0, 665.0, k_adv)

                k_fw = ease_out_cubic((t - 8.5) / 0.65)
                fw_target_x = wof_front_x + 26.0
                fw_x = lerp(-fw_w - 40.0, fw_target_x, k_fw) - fw_recoil
                fw_y = 118.0 + math.sin(t * 2.6) * 6.0
                fw_rot = 0.0

                win_x = lerp(ORIG_WIN_X, 1105.0, ease_out_cubic((t - 8.5) / 0.65))
                rooftop_rel_x = 175.0 + math.sin((t - 8.5) * 2.1) * 42.0
                rooftop_walk += dt * 9.0
                rooftop_x = win_x + rooftop_rel_x
                rooftop_y = win_y - 34.0
                rooftop_dir = -1

                if t >= 8.85 and t >= next_shot_t:
                    next_shot_t = t + 0.11
                    rooftop_recoil = 6.0
                    rooftop_flash = 0.055
                    bullets.append(Bullet(rooftop_x - 46.0, rooftop_y - 2.0, -1650.0, rng.uniform(-65.0, 140.0), 1.2, False, False))

                fw_close_x = fw_x + fw_w - 22.0
                fw_close_y = fw_y + 16.0

                if t < 10.7:
                    block_label = "Block 3/8 · ③ 肉山拽出真防火墙窗口挡子弹"
                    subtitle = "它拖出真防火墙挡子弹？！"
                elif t < 11.75:
                    # Mouse swoops straight onto Firewall's top-right X button!
                    block_label = "Block 3/8 · ③ 【反制】鼠标飞去点防火墙 × 关掉它！"
                    subtitle = "开盾？我直接点 × 关了！"
                    k_m = ease_out_cubic((t - 10.7) / 0.85)
                    cursor_visible = True
                    cursor_x = lerp(1560.0, fw_close_x, k_m)
                    cursor_y = lerp(620.0, fw_close_y, k_m)
                    fw_close_hover = k_m > 0.72
                    cursor_pressed = t >= 11.58
                    # Upper Hungry tentacle coils back to ambush the cursor!
                    if t >= 11.35:
                        k_amb = ease_in_cubic((t - 11.35) / 0.40)
                        slap_tentacle_pos = (lerp(wof_front_x + 95.0, fw_close_x - 16.0, k_amb), lerp(285.0, fw_close_y + 6.0, k_amb))
                elif t < 12.65:
                    # SLAP!! Hungry tentacle smacks the mouse cursor flying across the desktop!!
                    block_label = "Block 3/8 · ③ 饿鬼触手“啪”一把拍飞你的鼠标！"
                    subtitle = "想关盾？还拍我鼠标！！"
                    cursor_visible = True
                    slap_t = t - 11.75
                    if not ev.get("mouse_slap"):
                        ev["mouse_slap"] = True
                        cursor_x, cursor_y = fw_close_x, fw_close_y
                        cursor_vx, cursor_vy = 1050.0, -340.0
                        spawn_burst(fw_close_x, fw_close_y, 26, "spark")
                        spawn_burst(fw_close_x, fw_close_y, 12, "blood")
                        add_popup(fw_close_x + 25, fw_close_y - 44, "想得美!!", (255, 225, 70), size=36, in_client=False, life=0.85)
                        trigger_shake(0.22, 11.0)
                    cursor_vy += 860.0 * dt
                    cursor_x = clamp(cursor_x + cursor_vx * dt, 20.0, 1540.0)
                    cursor_y = clamp(cursor_y + cursor_vy * dt, 30.0, 420.0)
                    cursor_vx *= (1.0 - 1.8 * dt)
                    cursor_rot = slap_t * 680.0 if slap_t < 0.58 else lerp(slap_t * 680.0, 0.0, (slap_t - 0.58) / 0.32)
                    # Tentacle lingers smugly blocking the X button!
                    slap_tentacle_pos = (fw_close_x + 8.0, fw_close_y + 4.0)
                else:
                    # Cursor recovers & darts straight to Terraria's title bar for Plan B!
                    block_label = "Block 3/8 · ③ 关不掉盾？直接抓泰拉标题栏！"
                    subtitle = "关不掉盾？我另有办法！"
                    k_rec = ease_out_cubic((t - 12.65) / 0.85)
                    cursor_visible = True
                    cursor_x = lerp(cursor_x, win_x + 410.0, clamp(dt * 12.0))
                    cursor_y = lerp(cursor_y, win_y + 18.0, clamp(dt * 12.0))
                    cursor_pressed = t >= 13.38
                    slap_tentacle_pos = (fw_close_x + 4.0, fw_close_y + 8.0)

            # ==================================================================
            # BLOCK 4 (13.5 - 19.0s): ④ 拖窗绕后偷袭暴击 -> 180°怒瞪舌头甩回最右（撞飞防火墙）
            # ==================================================================
            elif t < 19.0:
                wof_visible = True
                in_player_visible = False
                rooftop_visible = True
                fw_visible = True

                if t < 14.8:
                    wof_front_x = lerp(665.0, 1095.0, ease_in_out_cubic((t - 13.5) / 1.30))
                else:
                    wof_front_x = 1095.0

                if not fw_knocked:
                    fw_x = wof_front_x + 26.0
                    fw_y = 118.0 + math.sin(t * 2.2) * 5.0
                    fw_rot = 0.0
                else:
                    fw_vy += 1020.0 * dt
                    fw_x += fw_vx * dt
                    fw_y += fw_vy * dt
                    fw_rot += 5.0 * dt
                    if fw_y > LOG_H + 500.0 or fw_x > LOG_W + 600.0:
                        fw_visible = False

                if t < 14.8:
                    block_label = "Block 4/8 · ④ 把整个窗口拖到肉山屁股后面！"
                    subtitle = "把窗口拖到背后偷袭！"
                    k = ease_in_out_cubic((t - 13.5) / 1.30)
                    win_x = lerp(1105.0, 18.0, k)
                    win_y = ORIG_WIN_Y - math.sin(k * math.pi) * 140.0
                    cursor_visible = True
                    cursor_pressed = True
                    cursor_x = win_x + 410.0
                    cursor_y = win_y + 18.0
                    rooftop_rel_x = lerp(175.0, 620.0, k)
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1 if k < 0.55 else 1
                elif t < 16.35:
                    block_label = "Block 4/8 · ④ 窗顶主角调头狂扫肉山后背暴击！"
                    subtitle = "把窗口拖到背后偷袭！"
                    win_x, win_y = 18.0, ORIG_WIN_Y
                    cursor_visible = True
                    cursor_x = lerp(428.0, 500.0, clamp((t - 14.8) / 0.4))
                    cursor_y = lerp(win_y + 18.0, win_y - 45.0, clamp((t - 14.8) / 0.4))
                    rooftop_rel_x = 620.0 + math.sin((t - 14.8) * 2.8) * 45.0
                    rooftop_walk += dt * 11.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = 1
                    if t >= next_shot_t:
                        next_shot_t = t + 0.10
                        rooftop_recoil = 6.5
                        rooftop_flash = 0.055
                        bullets.append(Bullet(rooftop_x + 46.0, rooftop_y - 2.0, 1680.0, rng.uniform(-75.0, 75.0), 1.0, False, False))
                elif t < 16.95:
                    block_label = "Block 4/8 · ④ 肉山双眼 180° 泛红倒转怒瞪！"
                    subtitle = "坏了！它发现我在后面了！"
                    win_x, win_y = 18.0, ORIG_WIN_Y
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = 1
                    eye_override_target = (win_x + win_w * 0.5, win_y + win_h * 0.45)
                    eye_rage = 1.0
                    if not ev.get("rage_glare"):
                        ev["rage_glare"] = True
                        trigger_shake(0.22, 10.0)
                elif t < 17.45:
                    block_label = "Block 4/8 · ④ 狂卷之舌套牢泰拉窗口！"
                    subtitle = "坏了！它把我甩回去了！"
                    win_x, win_y = 18.0, ORIG_WIN_Y
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = 1
                    eye_override_target = (win_x + win_w * 0.5, win_y + win_h * 0.45)
                    eye_rage = 1.0
                    k = ease_out_cubic((t - 16.95) / 0.45)
                    tongue_visible = True
                    tongue_tip = (lerp(wof_front_x - 35.0, win_x + win_w - 16.0, k), lerp(LOG_H * 0.5, win_y + win_h * 0.45, k))
                    if k >= 0.90 and not ev.get("tongue_latch"):
                        ev["tongue_latch"] = True
                        spawn_burst(win_x + win_w - 16.0, win_y + win_h * 0.45, 22, "blood")
                        trigger_shake(0.18, 9.0)
                elif t < 18.55:
                    block_label = "Block 4/8 · ④ 狠狠甩回最右边（顺路撞飞防火墙）！"
                    subtitle = "坏了！它把我甩回去了！"
                    k = ease_in_out_cubic((t - 17.45) / 1.05)
                    win_x = lerp(18.0, 1112.0, k)
                    win_y = ORIG_WIN_Y - math.sin(k * math.pi) * 165.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    if k < 0.40:
                        eye_override_target = (win_x + win_w * 0.5, win_y + win_h * 0.45)
                    eye_rage = 0.85
                    tongue_visible = k < 0.80
                    tongue_tip = (win_x + win_w * 0.35, win_y + win_h * 0.45)

                    if k >= 0.50 and not fw_knocked:
                        fw_knocked = True
                        fw_vx, fw_vy = 580.0, -590.0
                        spawn_burst(fw_x + fw_w * 0.5, fw_y + fw_h * 0.5, 36, "glass")
                        trigger_shake(0.26, 13.0)
                    if k >= 0.98 and not ev.get("whip_slam"):
                        ev["whip_slam"] = True
                        spawn_burst(LOG_W - 16.0, win_y + win_h * 0.5, 38, "glass")
                        trigger_shake(0.28, 14.0)
                else:
                    block_label = "Block 4/8 · ④ 窗口重砸贴死屏幕右边缘！"
                    subtitle = "坏了！它把我甩回去了！"
                    win_x, win_y = 1112.0, ORIG_WIN_Y
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    eye_rage = 0.7

            # ==================================================================
            # BLOCK 5 (19.0 - 25.0s): ⑤ 【新】肉山紫激光狂扫 -> 点「最小化 _」进任务栏装死 -> 舌头把游戏从任务栏“钓”出来！
            # ==================================================================
            elif t < 25.0:
                wof_visible = True
                wof_front_x = 920.0 if t >= 20.0 else lerp(1095.0, 920.0, ease_out_cubic((t - 19.0) / 0.8))
                in_player_visible = False
                if fw_visible and fw_knocked:
                    fw_vy += 1020.0 * dt
                    fw_x += fw_vx * dt
                    fw_y += fw_vy * dt
                    fw_rot += 5.0 * dt
                    if fw_y > LOG_H + 500.0:
                        fw_visible = False

                win_x, win_y, win_w, win_h = 1112.0, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H
                min_btn_x, min_btn_y = win_x + win_w - 79.0, win_y + 18.0

                if t < 20.65:
                    # WoF charges & blasts blazing purple Eye Lasers straight into the Terraria window!
                    block_label = "Block 5/8 · ⑤ 【新】肉山双眼蓄力爆射招牌紫激光！"
                    subtitle = "卧槽！它还会射紫激光？！"
                    rooftop_visible = True
                    rooftop_rel_x = 240.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    eye_rage = 0.9
                    if t < 19.45:
                        laser_charge = clamp((t - 19.0) / 0.45)
                    else:
                        laser_charge = 1.0
                        laser_active = True
                        laser_end_x = win_x + 42.0
                        if int(t * 14) != int((t - dt) * 14):
                            spawn_burst(win_x + 18.0, LOG_H * 0.24, 6, "purple")
                            spawn_burst(win_x + 18.0, LOG_H * 0.76, 6, "purple")
                            trigger_shake(0.10, 6.0)
                        if not ev.get("laser_hit"):
                            ev["laser_hit"] = True
                            player_hp = 355
                            add_popup(win_x + 80.0, win_y + 80.0, "-45", (245, 95, 255), size=38, in_client=False)
                    # Panic mouse swoops toward top-right Minimize `_` button!
                    if t >= 20.0:
                        k_m = ease_out_cubic((t - 20.0) / 0.65)
                        cursor_visible = True
                        cursor_x = lerp(1550.0, min_btn_x, k_m)
                        cursor_y = lerp(650.0, min_btn_y, k_m)
                        win_btn_highlight = "min" if k_m > 0.65 else ""
                        cursor_pressed = t >= 20.55
                elif t < 21.15:
                    # CLICK `_` -> Authentic Win11 Minimize shrink into bottom Taskbar Terraria icon!
                    block_label = "Block 5/8 · ⑤ 光速点「最小化 _」缩进任务栏装死！"
                    subtitle = "最小化装死躲激光！"
                    k = ease_in_cubic((t - 20.65) / 0.50)
                    win_w = lerp(ORIG_WIN_W, 56.0, k)
                    win_h = lerp(ORIG_WIN_H, 40.0, k)
                    win_x = lerp(1112.0, TASKBAR_TERRARIA_X - win_w * 0.5, k)
                    win_y = lerp(ORIG_WIN_Y, TASKBAR_TERRARIA_Y - win_h * 0.5, k)
                    win_alpha = 1.0 - k * 0.85
                    rooftop_visible = k < 0.35
                    rooftop_x = win_x + win_w * 0.3
                    rooftop_y = win_y - 34.0
                    cursor_visible = True
                    cursor_x, cursor_y = min_btn_x, min_btn_y
                    laser_active = True
                    laser_end_x = LOG_W + 40.0  # Lasers suddenly shoot straight through empty air!
                    if k > 0.85:
                        taskbar_terraria_flash = 1.0
                elif t < 22.35:
                    # Window is HIDDEN in Taskbar! Lasers blast empty wallpaper -> WoF stops & stares DOWN in confusion ("？")!
                    block_label = "Block 5/8 · ⑤ 激光全打空！肉山愣住低头盯任务栏……"
                    subtitle = "最小化装死躲激光！"
                    win_visible = False
                    rooftop_visible = False
                    if t < 21.55:
                        laser_active = True
                        laser_end_x = LOG_W + 40.0
                    else:
                        # Confused pause! Eyes swivel straight down to Taskbar Terraria icon + giant "?"
                        laser_active = False
                        wof_question_bubble = clamp((t - 21.55) / 0.20)
                        eye_override_target = (TASKBAR_TERRARIA_X, TASKBAR_TERRARIA_Y)
                        taskbar_terraria_flash = 0.5 + 0.5 * math.sin(t * 18.0)
                elif t < 23.35:
                    # Pink Tongue shoots straight DOWN into Win11 Taskbar & latches onto the Terraria taskbar icon!
                    block_label = "Block 5/8 · ⑤ 狂卷之舌扎进任务栏！准备硬钓！"
                    subtitle = "卧槽！它往任务栏伸舌头了！"
                    win_visible = False
                    rooftop_visible = False
                    eye_override_target = (TASKBAR_TERRARIA_X, TASKBAR_TERRARIA_Y)
                    eye_rage = 0.9
                    k = ease_out_cubic((t - 22.35) / 0.65)
                    tongue_visible = True
                    tongue_tip = (
                        lerp(wof_front_x - 32.0, TASKBAR_TERRARIA_X, k),
                        lerp(LOG_H * 0.50, TASKBAR_TERRARIA_Y - 4.0, k),
                    )
                    taskbar_terraria_flash = 1.0
                    if k >= 0.92 and not ev.get("taskbar_hook"):
                        ev["taskbar_hook"] = True
                        spawn_burst(TASKBAR_TERRARIA_X, TASKBAR_TERRARIA_Y - 12.0, 28, "shield")
                        spawn_burst(TASKBAR_TERRARIA_X, TASKBAR_TERRARIA_Y - 12.0, 18, "blood")
                        add_popup(TASKBAR_TERRARIA_X + 20.0, TASKBAR_TERRARIA_Y - 68.0, "抓到了!!", (255, 115, 165), size=36, in_client=False, life=0.85)
                        trigger_shake(0.22, 11.0)
                else:
                    # YANK the minimized Terraria window right BACK OUT of the Taskbar into full size!
                    block_label = "Block 5/8 · ⑤ 肉山把最小化的游戏生生从任务栏钓回桌面！"
                    subtitle = "卧槽！从任务栏把我钓出来了！"
                    k = ease_out_cubic((t - 23.35) / 1.15)
                    win_visible = True
                    win_w = lerp(64.0, ORIG_WIN_W, k)
                    win_h = lerp(44.0, ORIG_WIN_H, k)
                    win_x = lerp(TASKBAR_TERRARIA_X - 32.0, 1112.0, k)
                    win_y = lerp(TASKBAR_TERRARIA_Y - 22.0, ORIG_WIN_Y, k) - math.sin(k * math.pi) * 145.0
                    win_alpha = clamp(0.25 + k * 0.75)
                    tongue_visible = k < 0.92
                    tongue_tip = (win_x + win_w * 0.35, win_y + win_h * 0.45)
                    rooftop_visible = k > 0.55
                    rooftop_rel_x = 240.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    eye_rage = 0.85
                    if k >= 0.96 and not ev.get("fish_land"):
                        ev["fish_land"] = True
                        spawn_burst(win_x + win_w * 0.5, win_y + win_h, 24, "glass")
                        trigger_shake(0.20, 10.0)

            # ==================================================================
            # BLOCK 6 (25.0 - 29.5s): ⑥ 扣篮砸回窗内 + 【新】绝境点「最大化 □」全屏反推肉山！
            # ==================================================================
            elif t < 29.5:
                wof_visible = True
                win_x, win_y, win_w, win_h = 1112.0, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H
                max_btn_x, max_btn_y = win_x + win_w - 50.0, win_y + 18.0

                if t < 26.45:
                    # 6a: Tongue grabs rooftop player & SLAM DUNKS back through title bar!
                    block_label = "Block 6/8 · ⑥ 舌头把窗顶主角“扣篮”砸回游戏窗！"
                    subtitle = "一把扣回窗口里！"
                    wof_front_x = lerp(920.0, 1060.0, (t - 25.0) / 1.45)
                    dt_dunk = t - 25.0
                    start_p = (win_x + 240.0, win_y - 34.0)
                    apex_p = (win_x + win_w * 0.5, win_y - 165.0)
                    inside_p = (win_x + win_w * 0.5, win_y + 85.0)

                    if dt_dunk < 0.35:
                        k = ease_out_cubic(dt_dunk / 0.35)
                        in_player_visible = False
                        rooftop_visible = True
                        rooftop_gun_visible = False
                        rooftop_x, rooftop_y = start_p
                        tongue_visible = True
                        tongue_tip = (lerp(wof_front_x - 20.0, start_p[0], k), lerp(LOG_H * 0.5, start_p[1], k))
                    elif dt_dunk < 0.80:
                        k = ease_out_cubic((dt_dunk - 0.35) / 0.45)
                        in_player_visible = False
                        rooftop_visible = True
                        rooftop_gun_visible = False
                        rooftop_x = lerp(start_p[0], apex_p[0], k)
                        rooftop_y = lerp(start_p[1], apex_p[1], k)
                        tongue_visible = True
                        tongue_tip = (rooftop_x, rooftop_y)
                    elif dt_dunk < 1.08:
                        k = ease_in_cubic((dt_dunk - 0.80) / 0.28)
                        in_player_visible = False
                        rooftop_visible = True
                        rooftop_gun_visible = False
                        rooftop_x = lerp(apex_p[0], inside_p[0], k)
                        rooftop_y = lerp(apex_p[1], inside_p[1], k)
                        tongue_visible = True
                        tongue_tip = (rooftop_x, rooftop_y)
                    else:
                        rooftop_visible = False
                        tongue_visible = False
                        in_player_visible = True
                        if not ev.get("dunk_return"):
                            ev["dunk_return"] = True
                            in_player_x, in_player_y = 400.0, 95.0
                            in_player_vy = 620.0
                            player_hp = 320
                            spawn_burst(win_x + win_w * 0.5, win_y + 12.0, 34, "glass")
                            add_popup(400.0, 110.0, "-35", (255, 85, 65), size=34, in_client=True)
                            trigger_shake(0.24, 12.0)
                        in_player_vy += 1400.0 * dt
                        in_player_y = min(CLIENT_FLOOR_Y, in_player_y + in_player_vy * dt)
                        slap_k = clamp((dt_dunk - 1.08) / 0.36)
                        win_y = ORIG_WIN_Y + math.sin(slap_k * math.pi) * 24.0
                elif t < 27.15:
                    # WoF slams up against Terraria's left border -> mouse panics & clicks Maximize `□`!!
                    block_label = "Block 6/8 · ⑥ 肉山压境！鼠标猛点右上「最大化 □」！"
                    subtitle = "没路了？点最大化反推！"
                    in_player_visible = True
                    in_player_x, in_player_y = 400.0, CLIENT_FLOOR_Y
                    wof_front_x = lerp(1060.0, 1118.0, (t - 26.45) / 0.70)
                    k_m = ease_out_cubic((t - 26.45) / 0.60)
                    cursor_visible = True
                    cursor_x = lerp(1580.0, max_btn_x, k_m)
                    cursor_y = lerp(420.0, max_btn_y, k_m)
                    win_btn_highlight = "max" if k_m > 0.60 else ""
                    cursor_pressed = t >= 27.04
                elif t < 28.45:
                    # BOOM!! MAXIMIZE EXPLOSION SHOVES WALL OF FLESH BACKWARD!!
                    block_label = "Block 6/8 · ⑥ 【新】窗口暴涨全屏，硬生生把肉山顶退！！"
                    subtitle = "我直接全屏反推你！！"
                    in_player_visible = True
                    in_player_x, in_player_y = 400.0, CLIENT_FLOOR_Y
                    k = ease_out_cubic((t - 27.15) / 0.45)
                    win_is_maximized = True
                    win_x = lerp(1112.0, 560.0, k)
                    win_y = lerp(ORIG_WIN_Y, 44.0, k)
                    win_w = lerp(ORIG_WIN_W, 1352.0, k)
                    win_h = lerp(ORIG_WIN_H, 980.0, k)
                    win_max_shockwave = clamp(1.0 - (t - 27.15) / 0.55)
                    wof_front_x = lerp(1118.0, 540.0, k)
                    if not ev.get("max_boom"):
                        ev["max_boom"] = True
                        spawn_burst(560.0, 520.0, 42, "shield")
                        spawn_burst(560.0, 520.0, 28, "glass")
                        add_popup(660.0, 420.0, "全屏反推!!", (110, 235, 255), size=48, in_client=False, life=0.95)
                        trigger_shake(0.32, 16.0)
                else:
                    # WoF digs its heels in, eyes blaze crimson red, ALL tentacles brace against the left edge & PUSH BACK!
                    block_label = "Block 6/8 · ⑥ 肉山暴怒爆红眼，全员触手死顶全屏窗！"
                    subtitle = "坏了！它开始往回顶了！！"
                    in_player_visible = True
                    in_player_x, in_player_y = 400.0, CLIENT_FLOOR_Y
                    win_is_maximized = True
                    win_x, win_y, win_w, win_h = 560.0, 44.0, 1352.0, 980.0
                    win_title = "泰拉瑞亚：顶不住了！！"
                    wof_front_x = lerp(540.0, 610.0, (t - 28.45) / 1.05)
                    eye_rage = 1.0
                    if int(t * 16) != int((t - dt) * 16):
                        spawn_burst(win_x + 4.0, rng.uniform(140.0, 880.0), 5, "spark")
                        trigger_shake(0.10, 7.0)

            # ==================================================================
            # BLOCK 7 (29.5 - 35.0s): ⑦ 肉山强行把最大化窗口压扁至最小宽度碾死并冲出右屏！
            # ==================================================================
            elif t < 35.0:
                wof_visible = True
                rooftop_visible = False
                in_player_visible = not in_player_dead
                in_player_x, in_player_y = 400.0, CLIENT_FLOOR_Y
                eye_rage = 1.0
                anchor_right = 1912.0

                crush_t = t - 29.5
                if crush_t < 3.7:
                    block_label = "Block 7/8 · ⑦ 肉山暴力将全屏窗一路挤扁到系统最小宽度！"
                    subtitle = "全屏都顶不住要扁了！！"
                    # Rapid crushing acceleration: 610 -> 1712 across 3.7s (punchy, zero drag!)
                    k_c = crush_t / 3.7
                    wof_front_x = lerp(610.0, 1712.0, k_c ** 1.08)
                    desired_w = max(200.0, anchor_right - wof_front_x)
                    win_w = desired_w
                    win_x = anchor_right - win_w
                    # Snap height from maximized (980) back down to 580 as WoF breaks its Maximize lock!
                    k_h = ease_out_cubic(clamp(crush_t / 0.85))
                    win_y = lerp(44.0, ORIG_WIN_Y, k_h)
                    win_h = lerp(980.0, ORIG_WIN_H, k_h)

                    if win_w > 780.0:
                        win_title = "泰拉瑞亚：顶不住了！！"
                    elif win_w > 400.0:
                        win_title = "泰拉瑞亚：别挤了！！"
                        if not ev.get("crush_1"):
                            ev["crush_1"] = True
                            player_hp = 235
                            spawn_burst(win_x + 6.0, win_y + win_h * 0.5, 30, "glass")
                            add_popup(400.0, CLIENT_FLOOR_Y - 50, "-85", (255, 95, 55), size=38, in_client=True)
                            trigger_shake(0.22, 12.0)
                    else:
                        win_title = "要扁了！！"
                        if not ev.get("crush_2"):
                            ev["crush_2"] = True
                            player_hp = 95
                            spawn_burst(win_x + 6.0, win_y + win_h * 0.5, 38, "blood")
                            add_popup(400.0, CLIENT_FLOOR_Y - 55, "-140", (255, 60, 45), size=42, in_client=True)
                            trigger_shake(0.26, 16.0)
                else:
                    block_label = "Block 7/8 · ⑦ 挤至最小宽直接碾死！肉山冲出右屏退场"
                    subtitle = "全屏都顶不住要扁了！！"
                    wof_front_x = 1712.0 + (crush_t - 3.7) * 520.0
                    if not ev.get("crush_kill"):
                        ev["crush_kill"] = True
                        in_player_dead = True
                        player_hp = 0
                        tombstones.append((400.0, CLIENT_FLOOR_Y))
                        spawn_burst(anchor_right - 100.0, ORIG_WIN_Y + ORIG_WIN_H * 0.5, 90, "blood")
                        spawn_burst(anchor_right - 100.0, ORIG_WIN_Y + ORIG_WIN_H * 0.5, 32, "glass")
                        add_chat("玩家 被血肉墙在屏幕边缘活活挤死了！", (255, 55, 55))
                        trigger_shake(0.42, 22.0)

                    if wof_front_x < LOG_W + 260.0:
                        win_w = 200.0
                        win_x = anchor_right - win_w
                        win_title = "要扁了！！"
                    else:
                        k_rest = ease_out_cubic((t - 34.15) / 0.75)
                        win_w = lerp(200.0, ORIG_WIN_W, k_rest)
                        win_x = lerp(anchor_right - 200.0, ORIG_WIN_X, k_rest)
                        win_title = "Terraria: tModLoader" if k_rest > 0.35 else "要扁了！！"

                    if wof_front_x > LOG_W + 460.0:
                        wof_visible = False

            # ==================================================================
            # BLOCK 8 (35.0 - 42.0s): ⑧ 镜像反转：复活撞见真向导，向导反拎主角扔岩浆！
            # ==================================================================
            else:
                wof_visible = False
                rooftop_visible = False
                fw_visible = False
                win_x, win_y, win_w, win_h = ORIG_WIN_X, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H
                win_title = "Terraria: tModLoader"

                k_zoom = ease_out_cubic((t - 35.0) / 0.60)
                cam_zoom = lerp(1.0, 1.68, k_zoom)
                cam_cx = lerp(LOG_W * 0.5, ORIG_WIN_X + ORIG_WIN_W * 0.48, k_zoom)
                cam_cy = lerp(LOG_H * 0.5, ORIG_WIN_Y + ORIG_WIN_H * 0.56, k_zoom)

                rt = t - 35.0
                if rt < 0.60:
                    block_label = "Block 8/8 · ⑧ 主角床边极速复活"
                    subtitle = "刚复活就撞见向导……"
                    if not ev.get("player_respawn"):
                        ev["player_respawn"] = True
                        in_player_dead = False
                        player_hp = 400
                        in_player_x, in_player_y = BED_X - 18.0, CLIENT_FLOOR_Y
                        in_player_rot = 0.0
                        spawn_burst(in_player_x, in_player_y - 18.0, 26, "cloud", in_client=True)
                    in_player_visible = True
                    in_player_respawn_flash = clamp(1.0 - rt / 0.40)
                elif rt < 1.85:
                    block_label = "Block 8/8 · ⑧ 白光刷出真向导：刚刚谁扔的我？"
                    subtitle = "刚复活就撞见向导……"
                    in_player_visible = True
                    guide_state = "revenge_stare"
                    guide_x, guide_y = BED_X - 122.0, CLIENT_FLOOR_Y
                    guide_dir = 1
                    guide_respawn_flash = clamp(1.0 - (rt - 0.60) / 0.40)
                    if not ev.get("guide_respawn"):
                        ev["guide_respawn"] = True
                        spawn_burst(guide_x, guide_y - 20.0, 28, "cloud", in_client=True)
                        add_chat("向导 Andrew 到达了！", (80, 180, 255))
                    if rt >= 0.85:
                        guide_speech = "刚刚谁扔的我？"
                elif rt < 2.45:
                    block_label = "Block 8/8 · ⑧ 向导冷酷逼近，镜像复刻开局姿势！"
                    subtitle = "向导：这次轮到你了！"
                    in_player_visible = True
                    guide_state = "revenge_walk"
                    k = clamp((rt - 1.85) / 0.60)
                    guide_x = lerp(BED_X - 122.0, BED_X - 48.0, k)
                    guide_y = CLIENT_FLOOR_Y
                    guide_dir = 1
                    guide_walk = (rt - 1.85) * 11.0
                    guide_speech = "刚刚谁扔的我？"
                elif rt < 4.55:
                    block_label = "Block 8/8 · ⑧ 向导单手拎起主角扛到岩浆池边！"
                    subtitle = "向导：这次轮到你了！"
                    in_player_visible = True
                    in_player_hoisted = True
                    guide_state = "revenge_hoist"
                    ht = rt - 2.45
                    if not ev.get("revenge_grab"):
                        ev["revenge_grab"] = True
                        add_popup(in_player_x, in_player_y - 54, "？！", (255, 240, 120), size=36, in_client=True, life=0.40)
                    if ht < 1.65:
                        k = ease_in_out_cubic(ht / 1.65)
                        guide_x = lerp(BED_X - 48.0, LAVA_X2 + 34.0, k)
                        guide_walk = ht * 10.5
                    else:
                        guide_x = LAVA_X2 + 34.0
                        guide_walk = 0.0
                    guide_y = CLIENT_FLOOR_Y
                    guide_dir = -1
                    in_player_x = guide_x - 46.0
                    in_player_y = guide_y - 54.0
                    in_player_dir = 1
                    in_player_rot = math.sin(ht * 13.0) * 0.25
                    if ht >= 0.35:
                        player_speech = "别扔我!!"
                    if int(ht * 10) != int((ht - dt) * 10):
                        spawn_burst(in_player_x, in_player_y - 24, 2, "sweat", in_client=True)
                else:
                    block_label = "Block 8/8 · ⑧ 向导把主角甩进岩浆（完美闭环）！"
                    subtitle = "向导：这次轮到你了！"
                    guide_state = "revenge_done"
                    guide_x, guide_y = LAVA_X2 + 34.0, CLIENT_FLOOR_Y
                    guide_dir = -1
                    if not ev.get("revenge_throw"):
                        ev["revenge_throw"] = True
                        in_player_vx, in_player_vy = -255.0, -195.0
                        add_popup(in_player_x, in_player_y - 36, "啊啊啊——!!", (255, 95, 70), size=34, in_client=True, life=0.80)
                    if not in_player_dead:
                        in_player_visible = True
                        in_player_hoisted = True
                        in_player_vy += 720.0 * dt
                        in_player_x += in_player_vx * dt
                        in_player_y += in_player_vy * dt
                        in_player_rot -= 13.5 * dt
                        if in_player_y >= CLIENT_FLOOR_Y + 26.0:
                            in_player_dead = True
                            in_player_visible = False
                            player_hp = 0
                            tombstones.append((in_player_x, CLIENT_FLOOR_Y + 14.0))
                            spawn_burst(in_player_x, CLIENT_FLOOR_Y + 22.0, 58, "lava", in_client=True)
                            spawn_burst(in_player_x, CLIENT_FLOOR_Y + 12.0, 34, "blood", in_client=True)
                            add_chat("玩家 被向导扔进了岩浆！", (255, 65, 65))
                            trigger_shake(0.40, 17.0)
                    else:
                        in_player_visible = False

            # ==================================================================
            # Update Hungry Tentacles
            # ==================================================================
            if wof_visible:
                holding_fw = fw_visible and (not fw_knocked) and (8.5 <= t < 17.8)
                crushing_now = 28.4 <= t < 35.0
                for i in range(6):
                    base_y = LOG_H * hungry_y_frac[i]
                    if i == 0 and slap_tentacle_pos is not None:
                        tx, ty = slap_tentacle_pos
                    elif holding_fw and i in (2, 3):
                        tx = fw_x + 12.0
                        ty = fw_y + (72.0 if i == 2 else fw_h - 72.0)
                    elif crushing_now:
                        # Brace flat right against the left border of the window being pushed!
                        tx = wof_front_x + 16.0 + math.sin(t * 6.0 + hungry_phase[i]) * 12.0
                        ty = base_y + math.cos(t * 4.0 + hungry_phase[i]) * 18.0
                    else:
                        reach = 78.0 + math.sin(t * 3.4 + hungry_phase[i]) * 38.0
                        bob = math.cos(t * 2.6 + hungry_phase[i]) * 26.0
                        tx, ty = wof_front_x + reach, base_y + bob
                    k_h = min(1.0, dt * (22.0 if (i == 0 and slap_tentacle_pos is not None) else 13.0))
                    hungry_pos[i][0] += (tx - hungry_pos[i][0]) * k_h
                    hungry_pos[i][1] += (ty - hungry_pos[i][1]) * k_h

            # ==================================================================
            # Update Bullets
            # ==================================================================
            for i in range(len(bullets) - 1, -1, -1):
                b = bullets[i]
                b.x += b.vx * dt
                b.y += b.vy * dt
                b.life -= dt

                if b.in_client:
                    if not b.bounced and b.x <= 18.0:
                        b.bounced = True
                        b.x = 22.0
                        b.vx = abs(b.vx) * 0.78
                        b.vy = rng.uniform(-420.0, 420.0)
                        b.life = min(b.life, 0.30)
                        spawn_burst(18.0, b.y, 12, "spark", in_client=True)
                        spawn_burst(win_x + 4.0, win_y + TITLE_BAR_H + b.y, 6, "glass", in_client=False)
                        trigger_shake(0.06, 3.5)
                else:
                    shield_active = fw_visible and (not fw_knocked) and (8.6 <= t < 13.6)
                    if shield_active and not b.bounced and (fw_x - 8 <= b.x <= fw_x + fw_w + 14) and (fw_y - 8 <= b.y <= fw_y + fw_h + 8):
                        b.bounced = True
                        b.x = fw_x + fw_w + 14.0
                        b.vx = abs(b.vx) * 0.62
                        b.vy = rng.uniform(-520.0, 520.0) - 140.0
                        b.life = min(b.life, 0.32)
                        fw_intercepts += 1
                        fw_recoil = min(14.0, fw_recoil + 7.5)
                        fw_shield_flash = 0.14
                        fw_shield_pos = (b.x, b.y)
                        spawn_burst(b.x, b.y, 10, "shield", in_client=False)
                    elif wof_visible and not b.bounced and (wof_front_x - 265.0 <= b.x <= wof_front_x + 26.0):
                        crit = (14.7 <= t <= 16.5) or (rng.random() < 0.25)
                        dmg = rng.randint(78, 99) if crit else rng.randint(36, 54)
                        spawn_burst(b.x, b.y, 14 if crit else 8, "blood", in_client=False)
                        add_popup(
                            b.x + rng.uniform(-16, 16),
                            b.y - 16,
                            f"{dmg}!" if crit else f"{dmg}",
                            (255, 225, 55) if crit else (255, 110, 50),
                            size=38 if crit else 30,
                            in_client=False,
                            life=0.62,
                        )
                        bullets.pop(i)
                        continue

                if b.life <= 0.0 or b.x < -120 or b.x > LOG_W + 120 or b.y < -120 or b.y > LOG_H + 120:
                    bullets.pop(i)

            # Update Particles & Popups
            for i in range(len(particles) - 1, -1, -1):
                p = particles[i]
                p.vy += p.gravity * dt
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.life -= dt
                if p.life <= 0.0:
                    particles.pop(i)

            for i in range(len(popups) - 1, -1, -1):
                pop = popups[i]
                pop.vy += 170.0 * dt
                pop.x += pop.vx * dt
                pop.y += pop.vy * dt
                pop.life -= dt
                if pop.life <= 0.0:
                    popups.pop(i)

            if s_idx == substeps - 1:
                sx = rng.uniform(-shake_amp, shake_amp) if shake_time > 0.0 else 0.0
                sy = rng.uniform(-shake_amp, shake_amp) if shake_time > 0.0 else 0.0
                states.append(FrameState(
                    t=t,
                    frame_idx=f_idx,
                    cam_zoom=cam_zoom,
                    cam_cx=cam_cx,
                    cam_cy=cam_cy,
                    shake_x=sx,
                    shake_y=sy,
                    win_visible=win_visible,
                    win_x=win_x,
                    win_y=win_y,
                    win_w=win_w,
                    win_h=win_h,
                    win_alpha=win_alpha,
                    win_title=win_title,
                    win_btn_highlight=win_btn_highlight,
                    win_is_maximized=win_is_maximized,
                    win_max_shockwave=win_max_shockwave,
                    player_hp=player_hp,
                    player_max_hp=player_max_hp,
                    chat_lines=list(chat_lines),
                    taskbar_terraria_flash=taskbar_terraria_flash,
                    files_alive=(files_alive[0], files_alive[1]),
                    in_player_visible=in_player_visible,
                    in_player_x=in_player_x,
                    in_player_y=in_player_y,
                    in_player_dir=in_player_dir,
                    in_player_walk=in_player_walk,
                    in_player_holding_guide=in_player_holding_guide,
                    in_player_gun_aim=in_player_gun_aim,
                    in_player_gun_flash=in_gun_flash,
                    in_player_rot=in_player_rot,
                    in_player_hoisted=in_player_hoisted,
                    in_player_dead=in_player_dead,
                    in_player_respawn_flash=in_player_respawn_flash,
                    guide_state=guide_state,
                    guide_x=guide_x,
                    guide_y=guide_y,
                    guide_dir=guide_dir,
                    guide_rot=guide_rot,
                    guide_struggle_frame=int(t * 18.0) % 6,
                    guide_bubble_frame=int(t * 5.0) % 4,
                    guide_walk=guide_walk,
                    guide_respawn_flash=guide_respawn_flash,
                    guide_speech=guide_speech,
                    player_speech=player_speech,
                    tombstones=list(tombstones),
                    wof_visible=wof_visible,
                    wof_front_x=wof_front_x,
                    eye_override_target=eye_override_target,
                    eye_rage=eye_rage,
                    wof_question_bubble=wof_question_bubble,
                    laser_charge=laser_charge,
                    laser_active=laser_active,
                    laser_end_x=laser_end_x,
                    hungry_pos=[(p[0], p[1]) for p in hungry_pos],
                    tongue_visible=tongue_visible,
                    tongue_tip=tongue_tip,
                    rooftop_visible=rooftop_visible,
                    rooftop_x=rooftop_x,
                    rooftop_y=rooftop_y,
                    rooftop_dir=rooftop_dir,
                    rooftop_walk=rooftop_walk,
                    rooftop_gun_visible=rooftop_gun_visible,
                    rooftop_recoil=rooftop_recoil,
                    rooftop_flash=rooftop_flash,
                    fw_visible=fw_visible,
                    fw_x=fw_x,
                    fw_y=fw_y,
                    fw_w=fw_w,
                    fw_h=fw_h,
                    fw_rot=fw_rot,
                    fw_close_hover=fw_close_hover,
                    fw_intercepts=fw_intercepts,
                    fw_shield_flash=fw_shield_flash,
                    fw_shield_pos=fw_shield_pos,
                    cursor_visible=cursor_visible,
                    cursor_x=cursor_x,
                    cursor_y=cursor_y,
                    cursor_pressed=cursor_pressed,
                    cursor_rot=cursor_rot,
                    bullets=[(b.x, b.y, b.vx, b.vy, b.bounced, b.in_client) for b in bullets],
                    particles=[(p.x, p.y, (p.color[0], p.color[1], p.color[2], int(p.color[3] * clamp(p.life / p.max_life))), p.size, p.in_client) for p in particles],
                    popups=[(po.x, po.y, po.text, po.color, clamp(po.life / po.max_life), po.size, po.in_client) for po in popups],
                    block_label=block_label,
                    subtitle=subtitle,
                ))

    return states


# ==============================================================================
# Pixel-Art Sprite & Win11 Asset Builder
# ==============================================================================

_ASSETS: Dict[str, object] = {}


def load_font(size: int) -> ImageFont.FreeTypeFont:
    cache = _ASSETS.setdefault("fonts", {})
    if size in cache:
        return cache[size]
    candidates = [
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 1),
        ("/Library/Fonts/Arial Unicode.ttf", 0),
    ]
    for path, idx in candidates:
        if os.path.exists(path):
            f = ImageFont.truetype(path, size, index=idx)
            cache[size] = f
            return f
    f = ImageFont.load_default()
    cache[size] = f
    return f


def make_win11_wallpaper(w: int, h: int) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    r = 16.0 + 30.0 * (1.0 - ny) + 22.0 * nx
    g = 82.0 + 78.0 * (1.0 - ny) + 32.0 * (1.0 - abs(nx - 0.5) * 1.4)
    b = 185.0 + 62.0 * (1.0 - ny * 0.7)
    petals = [
        (0.46, 0.54, 0.28, 0.24, -0.35, (60.0, 165.0, 255.0), 0.55),
        (0.55, 0.45, 0.24, 0.20, 0.42, (110.0, 208.0, 255.0), 0.50),
        (0.40, 0.46, 0.22, 0.17, 0.65, (32.0, 118.0, 238.0), 0.48),
        (0.50, 0.58, 0.20, 0.15, -0.18, (145.0, 224.0, 255.0), 0.42),
        (0.47, 0.50, 0.11, 0.09, 0.10, (14.0, 58.0, 152.0), 0.55),
    ]
    for cx, cy, rx, ry, ang, col, alpha in petals:
        dx, dy = nx - cx, ny - cy
        ca, sa = math.cos(ang), math.sin(ang)
        ux = (dx * ca - dy * sa) / rx
        uy = (dx * sa + dy * ca) / ry
        mask = np.exp(-(ux * ux + uy * uy) * 1.85) * alpha * (0.75 + 0.25 * np.sin(ux * 3.0 + uy * 2.0))
        r = r * (1.0 - mask) + col[0] * mask
        g = g * (1.0 - mask) + col[1] * mask
        b = b * (1.0 - mask) + col[2] * mask
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
    return Image.fromarray(rgb).convert("RGBA")


def make_underworld_bg(w: int = 800, h: int = 544) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ny = yy / h
    r = 22.0 + 42.0 * (ny ** 1.4)
    g = 8.0 + 12.0 * (ny ** 1.8)
    b = 18.0 + 16.0 * (1.0 - ny)
    dist_lava = np.hypot((xx - 250.0) / 220.0, (yy - 430.0) / 140.0)
    glow = np.exp(-dist_lava * dist_lava * 1.35)
    r += glow * 95.0
    g += glow * 38.0
    b += glow * 6.0
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
    img = Image.fromarray(rgb).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")

    for tx, tw, th in [(45, 72, 230), (185, 58, 175), (340, 88, 255), (520, 68, 200), (690, 84, 240)]:
        top = h - 135 - th
        d.rectangle([tx, top, tx + tw, h - 100], fill=(38, 16, 26, 255), outline=(56, 24, 38, 255), width=2)
        for wy in range(top + 22, h - 150, 38):
            d.rectangle([tx + 14, wy, tx + 28, wy + 18], fill=(120, 36, 18, 255))
            d.rectangle([tx + tw - 28, wy, tx + tw - 14, wy + 18], fill=(120, 36, 18, 255))
    for lx in (92, 310, 500):
        d.rectangle([lx, 110, lx + 8, h - 135], fill=(165, 52, 16, 165))
        d.rectangle([lx + 2, 110, lx + 5, h - 135], fill=(235, 120, 26, 175))

    fy = int(CLIENT_FLOOR_Y)
    d.rectangle([0, fy, int(LAVA_X1), h], fill=(44, 34, 46, 255))
    d.rectangle([int(LAVA_X2), fy, w, h], fill=(44, 34, 46, 255))
    d.rectangle([int(LAVA_X1), fy + 68, int(LAVA_X2), h], fill=(38, 28, 40, 255))

    rng = random.Random(77)
    for by in range(fy, h, 16):
        offset = 8 if ((by - fy) // 16) % 2 else 0
        for bx in range(-8 + offset, w, 24):
            if LAVA_X1 - 2 <= bx <= LAVA_X2 - 20 and by < fy + 68:
                continue
            shade = rng.randint(-8, 12)
            col = (54 + shade, 42 + shade, 58 + shade, 255)
            d.rectangle([bx, by, bx + 22, by + 14], fill=col, outline=(26, 18, 30, 255))
            if rng.random() < 0.08:
                d.rectangle([bx + 5, by + 4, bx + 15, by + 9], fill=(235, 88, 24, 255))

    for bx in range(0, int(LAVA_X1), 16):
        d.rectangle([bx, fy, bx + 15, fy + 10], fill=(74, 58, 86, 255), outline=(28, 20, 34, 255))
    for bx in range(int(LAVA_X2), w, 16):
        d.rectangle([bx, fy, bx + 15, fy + 10], fill=(74, 58, 86, 255), outline=(28, 20, 34, 255))

    hx1, hy1, hx2, hy2 = 570, fy - 118, 742, fy
    d.rectangle([hx1 + 8, hy1 + 8, hx2 - 8, hy2], fill=(78, 50, 34, 235))
    for py in range(hy1 + 12, hy2, 14):
        d.line([(hx1 + 8, py), (hx2 - 8, py)], fill=(58, 36, 24, 235), width=2)
    d.rectangle([hx1, hy1, hx2, hy1 + 12], fill=(128, 84, 48, 255), outline=(42, 24, 14, 255), width=2)
    d.rectangle([hx2 - 12, hy1, hx2, hy2], fill=(128, 84, 48, 255), outline=(42, 24, 14, 255), width=2)
    d.rectangle([hx1, hy1, hx1 + 12, hy1 + 42], fill=(128, 84, 48, 255), outline=(42, 24, 14, 255), width=2)
    d.rectangle([hx1 + 36, hy1 + 34, hx1 + 42, hy1 + 52], fill=(138, 88, 42, 255))
    d.ellipse([hx1 + 31, hy1 + 20, hx1 + 47, hy1 + 38], fill=(255, 195, 65, 255))
    bx1, by1 = int(BED_X) - 24, fy - 24
    d.rectangle([bx1, by1 + 8, bx1 + 66, fy], fill=(124, 78, 42, 255), outline=(34, 20, 10, 255), width=2)
    d.rectangle([bx1 + 4, by1 + 2, bx1 + 46, by1 + 14], fill=(205, 42, 52, 255), outline=(72, 16, 22, 255), width=2)
    d.rectangle([bx1 + 46, by1, bx1 + 62, by1 + 12], fill=(242, 242, 248, 255), outline=(90, 90, 105, 255), width=2)
    return img


def pixel_grid_to_image(grid: List[str], palette: Dict[str, Tuple[int, int, int, int]], scale: int = 3) -> Image.Image:
    h, w = len(grid), len(grid[0])
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = im.load()
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in palette:
                px[x, y] = palette[ch]
    return im.resize((w * scale, h * scale), Image.NEAREST) if scale > 1 else im


def make_player_sprites() -> Dict[str, object]:
    pal = {
        "K": (20, 18, 26, 255), "H": (44, 34, 62, 255), "h": (74, 56, 108, 255),
        "S": (244, 182, 138, 255), "s": (206, 136, 98, 255), "W": (255, 255, 255, 255),
        "E": (32, 128, 225, 255), "A": (56, 96, 186, 255), "a": (96, 158, 242, 255),
        "d": (34, 56, 124, 255), "G": (242, 200, 62, 255), "P": (52, 66, 118, 255), "B": (40, 34, 48, 255),
    }
    base_top = [
        "....KKKKKK......", "...KHHhhHHK.....", "..KHHhhhhHHK....", "..KHSSSSSSHK....",
        "..KSSWESSWEK....", "..KSSSSsSSSK....", "...KSSSSSSK.....", "...KaaaaaaK.....",
        "..KAAaAAaAAK....", "..KAdAAAAdAK....", "..KAdAAAAdAK....", "...KGGaaGGK.....", "...KdPPPPdK.....",
    ]
    legs_frames = [
        ["...KPPKKPPK.....", "...KPPKKPPK.....", "...KBBKKBBK.....", "...KKKKKKK......"],
        ["..KPPK..KPPK....", ".KPPK....KPPK...", ".KBBK....KBBK...", ".KKKK....KKKK..."],
        ["...KPPKKPPK.....", "...KPK..KPK.....", "...KBK..KBK.....", "...KKK..KKK....."],
        ["..KPPK..KPPK....", "..KBBK...KPPK...", "..KKKK...KBBK...", ".........KKKK..."],
    ]
    walk = [pixel_grid_to_image(base_top + lf, pal, scale=4) for lf in legs_frames]
    hoist_grid = base_top[:7] + [
        ".KKKaaaaaaKKK...", "KSSAAaAAaAASSK..", "KKKAdAAAAdAKKK..", "...KGGaaGGK.....",
        "..KPPK..KPPK....", ".KBBK....KPPK...", ".KKKK....KBBK...", ".........KKKK...",
        "................", "................",
    ]
    hoist = pixel_grid_to_image(hoist_grid, pal, scale=4)
    gun_pal = {
        "K": (16, 18, 24, 255), "M": (56, 64, 78, 255), "L": (98, 112, 134, 255),
        "D": (36, 40, 50, 255), "Y": (250, 215, 65, 255), "R": (220, 62, 56, 255),
    }
    gun_grid = [
        "........KKK............", ".......KLMK............", "..KKKKKKKKKKKKKKKKKKK..",
        ".KLLLLLLLLLLLLMMMMMMMK.", "KMMLLMMLMYMMMMDDDDDDDMK", "KDDDDDDDDDDDDDMMMMMMMK.",
        ".KKKKKKMMKKKKKKKKKKKK..", ".....KDMK..KDMK........", ".....KKKK..KKKK........",
    ]
    minishark = pixel_grid_to_image(gun_grid, gun_pal, scale=4)
    return {"walk": walk, "hoist": hoist, "minishark": minishark}


def make_guide_sprites() -> Dict[str, object]:
    pal = {
        "K": (22, 16, 14, 255), "H": (146, 84, 28, 255), "h": (196, 128, 52, 255),
        "S": (244, 152, 108, 255), "W": (255, 255, 255, 255), "E": (28, 22, 18, 255),
        "T": (156, 152, 124, 255), "t": (184, 180, 150, 255), "d": (118, 114, 92, 255),
        "P": (82, 116, 168, 255), "B": (66, 56, 48, 255),
    }
    top = [
        "...KKKKKKK......", "..KHHhhHHHK.....", ".KHHhhhhHHHK....", "..KSSSSSSSK.....",
        "..KSWESSWEK.....", "..KSSSSSSSK.....", "...KSSSSSK......", "...KtttttK......",
        "..KTTtTTtTK.....", "..KdTTTTTdK.....", "..KdTTTTTdK.....", "...KddTTddK.....", "...KPPPPPPK.....",
    ]
    legs = [
        ["...KPPKKPPK.....", "...KPPKKPPK.....", "...KBBKKBBK.....", "...KKKKKKK......"],
        ["..KPPK..KPPK....", ".KPPK....KPPK...", ".KBBK....KBBK...", ".KKKK....KKKK..."],
        ["...KPPKKPPK.....", "...KPK..KPK.....", "...KBK..KBK.....", "...KKK..KKK....."],
        ["..KPPK..KPPK....", "..KBBK...KPPK...", "..KKKK...KBBK...", ".........KKKK..."],
    ]
    walk = [pixel_grid_to_image(top + lf, pal, scale=4) for lf in legs]

    struggle_frames = []
    if GUIDE_STRUGGLE_PATH.exists():
        sheet = Image.open(GUIDE_STRUGGLE_PATH).convert("RGBA")
        fw, fh = sheet.width, sheet.height // 6
        for i in range(6):
            fr = sheet.crop((0, i * fh, fw, (i + 1) * fh))
            struggle_frames.append(fr.resize((int(fw * 1.85), int(fh * 1.85)), Image.NEAREST))

    bubble_frames = []
    if GUIDE_BUBBLE_PATH.exists():
        sheet = Image.open(GUIDE_BUBBLE_PATH).convert("RGBA")
        bw, bh = sheet.width, sheet.height // 4
        for i in range(4):
            fr = sheet.crop((0, i * bh, bw, (i + 1) * bh))
            bubble_frames.append(fr.resize((int(bw * 1.05), int(bh * 1.05)), Image.NEAREST))

    tomb_pal = {"K": (24, 24, 28, 255), "G": (152, 158, 168, 255), "L": (198, 204, 214, 255), "D": (104, 108, 118, 255)}
    tomb_grid = [
        "...KKKKKK...", "..KLLLLLLK..", ".KLLGGGGDDK.", ".KLGKKKKGDK.", ".KLGGGGGDDK.",
        ".KLGKKKKGDK.", ".KLGGGGGDDK.", ".KLGGGGGDDK.", "KDDDDDDDDDDK", "KKKKKKKKKKKK",
    ]
    tomb = pixel_grid_to_image(tomb_grid, tomb_pal, scale=3)
    return {"walk": walk, "struggle": struggle_frames, "bubble": bubble_frames, "tomb": tomb}


def make_wof_sprites() -> Dict[str, object]:
    rng = random.Random(108)
    pw, ph = 88, 180
    wall = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    px = wall.load()
    for y in range(ph):
        left_edge = int(5 + math.sin(y * 0.17 + 1.2) * 3.5 + math.cos(y * 0.29) * 2.0)
        right_edge = int(81 + math.sin(y * 0.14) * 4.5 + math.cos(y * 0.31) * 2.5)
        for x in range(left_edge, right_edge):
            n = math.sin(x * 0.25 + y * 0.12) + math.cos(x * 0.11 - y * 0.19)
            if x <= left_edge + 2 or x >= right_edge - 3:
                col = (46, 8, 18, 255)
            elif x <= left_edge + 6:
                col = (88, 16, 32, 255)
            elif x >= right_edge - 8 and (y % 11 in (2, 3, 4)):
                col = (228, 184, 178, 255) if x < right_edge - 5 else (175, 112, 118, 255)
            elif n > 0.95:
                col = (198, 56, 76, 255)
            elif n > 0.25:
                col = (156, 34, 52, 255)
            elif n > -0.45:
                col = (118, 22, 38, 255)
            else:
                col = (84, 14, 26, 255)
            if rng.random() < 0.045 and left_edge + 4 < x < right_edge - 6:
                col = (60, 10, 22, 255)
            elif rng.random() < 0.025 and left_edge + 6 < x < right_edge - 8:
                col = (218, 86, 102, 255)
            px[x, y] = col
    wall_scaled = wall.resize((pw * 3, ph * 3), Image.NEAREST)

    mpal = {
        "K": (36, 6, 14, 255), "R": (162, 34, 54, 255), "L": (212, 68, 88, 255),
        "D": (98, 16, 30, 255), "V": (28, 4, 10, 255), "T": (244, 232, 204, 255), "t": (198, 178, 148, 255),
    }
    mouth_open = [
        "....KKKKKKKKKKK.....", "..KKLLLLLLLLLLKK....", ".KLLRRRRRRRRRRLLK...", ".KLRRKKKKKKKKKRLK...",
        "KLRRKKTTVVVTTKKRLK..", "KDRRKTtVVVVVtTKRLK..", "KDRRKVVVVVVVVVKRLK..", "KDRRKVVVVVVVVVKRLK..",
        "KDRRKtVVVVVVVtKRLK..", "KDRRKTTVVVVVTTKRLK..", "KLRRKKTTVVVTTKKRLK..", ".KLRRKKKKKKKKKRLK...",
        ".KLLRRRRRRRRRRLLK...", "..KKDDDDDDDDDDKK....", "....KKKKKKKKKKK.....",
    ]
    mouth_chomp = [
        "....................", "...KKKKKKKKKKKK.....", "..KLLLLLLLLLLLLK....", ".KLRRRRRRRRRRRRLK...",
        "KLRRKKKKKKKKKKKRLK..", "KDRRKTtTTtTTtTKRLK..", "KDRRKVVVVVVVVVKRLK..", "KDRRKtTTtTTtTTKRLK..",
        "KLRRKKKKKKKKKKKRLK..", ".KLRRRRRRRRRRRRLK...", "..KDDDDDDDDDDDDK....", "...KKKKKKKKKKKK.....",
        "....................", "....................", "....................",
    ]
    mouths = [pixel_grid_to_image(mouth_open, mpal, scale=9), pixel_grid_to_image(mouth_chomp, mpal, scale=9)]

    epal = {
        "K": (38, 6, 14, 255), "R": (164, 34, 54, 255), "L": (214, 72, 92, 255),
        "W": (244, 236, 214, 255), "w": (216, 198, 178, 255), "V": (210, 56, 72, 255),
        "I": (195, 22, 42, 255), "P": (20, 6, 12, 255),
    }
    eye_grid = [
        "....KKKKKKKK....", "..KKLLRRRRLLKK..", ".KLRRWWWWWWKRLK.", ".KRWWVWWWWWWKRK.",
        "KRWWWWWWWWIIWKRK", "KRWWVWWWWIPPWKRK", "KRWWWWWWWIPPWKRK", "KRWWwWWWWWPWWKRK",
        ".KRwWWVWWWWWKRK.", ".KLRRwwwwwwKRLK.", "..KKRRRRRRRRKK..", "....KKKKKKKK....",
    ]
    eye_normal = pixel_grid_to_image(eye_grid, epal, scale=8)
    epal_rage = dict(epal)
    epal_rage.update({"W": (255, 196, 184, 255), "w": (242, 132, 132, 255), "I": (255, 24, 36, 255)})
    eye_rage = pixel_grid_to_image(eye_grid, epal_rage, scale=8)

    hpal = {"K": (34, 6, 12, 255), "R": (172, 34, 54, 255), "L": (218, 72, 92, 255), "T": (248, 236, 212, 255), "V": (28, 4, 10, 255)}
    hungry_grid = [
        "..KKKKKKK...", ".KLLRRRRKK..", "KLRRRRRRTTK.", "KRRRRRVVVK..",
        "KRRRRRVVVK..", "KLRRRRRRTTK.", ".KLLRRRRKK..", "..KKKKKKK...",
    ]
    hungry = pixel_grid_to_image(hungry_grid, hpal, scale=6)
    return {"wall": wall_scaled, "mouths": mouths, "eye": eye_normal, "eye_rage": eye_rage, "hungry": hungry}


def make_firewall_window_image(w: int = 390, h: int = 470) -> Image.Image:
    img = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")
    f_title, f_sub, f_head, f_body = load_font(15), load_font(12), load_font(19), load_font(14)

    d.rectangle([0, 0, w, 32], fill=(243, 246, 250, 255))
    d.line([(0, 32), (w, 32)], fill=(216, 222, 230, 255), width=1)
    d.polygon([(15, 8), (22, 11), (21, 20), (15, 24), (9, 20), (8, 11)], fill=(0, 120, 215, 255))
    d.text((30, 8), "Windows Defender 防火墙", font=f_title, fill=(24, 28, 34, 255))
    d.line([(w - 84, 17), (w - 74, 17)], fill=(60, 65, 72, 255), width=2)
    d.rectangle([w - 58, 11, w - 48, 21], outline=(60, 65, 72, 255), width=2)
    d.line([(w - 28, 11), (w - 18, 21)], fill=(60, 65, 72, 255), width=2)
    d.line([(w - 18, 11), (w - 28, 21)], fill=(60, 65, 72, 255), width=2)

    d.rectangle([8, 40, w - 8, 63], fill=(250, 251, 253, 255), outline=(210, 216, 226, 255), width=1)
    d.text((14, 45), "控制面板 > 系统和安全 > Windows Defender 防火墙", font=f_sub, fill=(62, 72, 86, 255))

    d.rectangle([0, 70, 112, h], fill=(244, 248, 253, 255))
    d.line([(112, 70), (112, h)], fill=(220, 228, 238, 255), width=1)
    for idx, lk in enumerate(["控制面板主页", "允许应用通过", "更改通知设置", "启用或关闭", "还原默认值", "高级设置"]):
        d.text((10, 84 + idx * 32), lk, font=f_sub, fill=(0, 92, 186, 255))

    d.rectangle([120, 78, w - 10, 134], fill=(0, 103, 192, 255))
    d.text((132, 95), "Windows Defender 防火墙", font=f_head, fill=(255, 255, 255, 255))

    cx, cy = 250, 218
    pts = [(cx, cy - 58), (cx + 50, cy - 38), (cx + 42, cy + 18), (cx, cy + 58), (cx - 42, cy + 18), (cx - 50, cy - 38)]
    d.polygon(pts, fill=(0, 120, 215, 255))
    d.polygon([(cx, cy - 58), (cx + 50, cy - 38), (cx + 42, cy + 18), (cx, cy + 58)], fill=(16, 146, 68, 255))
    d.polygon(pts, outline=(0, 72, 142, 255), width=4)
    d.line([(cx - 18, cy + 2), (cx - 4, cy + 18), (cx + 24, cy - 14)], fill=(255, 255, 255, 255), width=6)

    for idx, (title, status) in enumerate([("专用网络", "已连接 · 已启用保护"), ("来宾或公用网络", "已连接 · 阻止传入连接")]):
        cy_card = 298 + idx * 76
        d.rectangle([122, cy_card, w - 12, cy_card + 64], fill=(238, 249, 241, 255), outline=(146, 210, 166, 255), width=2)
        d.ellipse([132, cy_card + 16, 162, cy_card + 46], fill=(16, 146, 68, 255))
        d.line([(139, cy_card + 31), (145, cy_card + 38), (156, cy_card + 24)], fill=(255, 255, 255, 255), width=3)
        d.text((172, cy_card + 11), title, font=f_body, fill=(18, 86, 40, 255))
        d.text((172, cy_card + 35), status, font=f_sub, fill=(46, 78, 56, 255))

    d.rectangle([0, 0, w - 1, h - 1], outline=(84, 108, 138, 255), width=2)
    return img


def init_worker():
    _ASSETS["wallpaper"] = make_win11_wallpaper(LOG_W, LOG_H)
    _ASSETS["underworld"] = make_underworld_bg(int(ORIG_WIN_W), int(ORIG_WIN_H - TITLE_BAR_H))
    _ASSETS["player"] = make_player_sprites()
    _ASSETS["guide"] = make_guide_sprites()
    _ASSETS["wof"] = make_wof_sprites()
    _ASSETS["firewall"] = make_firewall_window_image(390, 470)


# ==============================================================================
# Frame Renderer
# ==============================================================================

def paste_centered(dst: Image.Image, src: Image.Image, cx: float, cy: float, flip_x: bool = False, rot_deg: float = 0.0):
    im = src.transpose(Image.FLIP_LEFT_RIGHT) if flip_x else src
    if abs(rot_deg) > 0.5:
        im = im.rotate(-rot_deg, resample=Image.NEAREST, expand=True)
    x = int(round(cx - im.width * 0.5))
    y = int(round(cy - im.height * 0.5))
    if 0 <= x and 0 <= y and x + im.width <= dst.width and y + im.height <= dst.height:
        dst.alpha_composite(im, (x, y))
    else:
        dst.paste(im, (x, y), im)


def draw_chain_rope(d: ImageDraw.ImageDraw, x1: float, y1: float, x2: float, y2: float, thick: int, col_outer, col_inner):
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist < 4.0:
        return
    steps = max(2, int(dist / (thick * 0.85)))
    for i in range(steps + 1):
        k = i / steps
        px = x1 + (x2 - x1) * k
        py = y1 + (y2 - y1) * k
        r = thick * (0.55 if i % 2 == 0 else 0.45)
        d.ellipse([px - r, py - r, px + r, py + r], fill=col_outer, outline=(46, 10, 20, 255), width=2)
        d.ellipse([px - r * 0.45, py - r * 0.45, px + r * 0.45, py + r * 0.45], fill=col_inner)


def draw_speech_bubble(d: ImageDraw.ImageDraw, cx: float, cy: float, text: str, bg=(255, 255, 255, 245), fg=(24, 24, 28, 255), font_size=20):
    f = load_font(font_size)
    bbox = d.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 14, 8
    x1, y1 = cx - tw * 0.5 - pad_x, cy - th - pad_y * 2 - 8
    x2, y2 = cx + tw * 0.5 + pad_x, cy - 8
    d.rounded_rectangle([x1, y1, x2, y2], radius=10, fill=bg, outline=(28, 24, 32, 255), width=3)
    d.polygon([(cx - 8, y2 - 1), (cx + 8, y2 - 1), (cx, y2 + 10)], fill=bg, outline=(28, 24, 32, 255))
    d.line([(cx - 6, y2 - 1), (cx + 6, y2 - 1)], fill=bg, width=3)
    d.text((x1 + pad_x, y1 + pad_y - 2), text, font=f, fill=fg)


def draw_mouse_cursor(d: ImageDraw.ImageDraw, x: float, y: float, pressed: bool, rot_deg: float = 0.0):
    if pressed:
        d.ellipse([x - 20, y - 20, x + 20, y + 20], outline=(255, 235, 95, 230), width=4)
    base_pts = [(0, 0), (0, 38), (10, 29), (16, 42), (22, 39), (16, 26), (28, 26)]
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in base_pts]
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(14, 14, 18, 255), width=3)


def render_terraria_window(st: FrameState) -> Image.Image:
    ww = max(56, int(round(st.win_w)))
    wh = max(40, int(round(st.win_h)))
    win = Image.new("RGBA", (ww, wh), (242, 245, 250, 255))
    wd = ImageDraw.Draw(win, "RGBA")

    # Build 800x544 Underworld client viewport
    client = _ASSETS["underworld"].copy()
    cd = ImageDraw.Draw(client, "RGBA")

    fy = int(CLIENT_FLOOR_Y)
    cd.rectangle([int(LAVA_X1), fy + 16, int(LAVA_X2), fy + 70], fill=(238, 76, 12, 255))
    for lx in range(int(LAVA_X1), int(LAVA_X2), 14):
        wave_y = fy + 15 + math.sin(st.t * 4.5 + lx * 0.08) * 3.0
        cd.rectangle([lx, int(wave_y), lx + 14, int(wave_y) + 8], fill=(255, 198, 42, 255))
        if (lx // 14 + int(st.t * 4)) % 5 == 0:
            cd.ellipse([lx + 2, int(wave_y) - 6, lx + 10, int(wave_y) + 2], fill=(255, 238, 125, 255))

    g_assets = _ASSETS["guide"]
    p_assets = _ASSETS["player"]
    for tx, ty in st.tombstones:
        paste_centered(client, g_assets["tomb"], tx, ty - 14.0)

    if st.guide_state in ("stand", "revenge_stare", "revenge_walk", "revenge_hoist", "revenge_done"):
        g_idx = int(st.guide_walk) % 4 if st.guide_state in ("revenge_walk", "revenge_hoist") else 0
        paste_centered(client, g_assets["walk"][g_idx], st.guide_x, st.guide_y - 33.0, flip_x=(st.guide_dir < 0))
        if st.guide_state == "revenge_hoist":
            ax1, ay1 = st.guide_x + st.guide_dir * 8, st.guide_y - 38
            ax2, ay2 = st.in_player_x + 6, st.in_player_y + 2
            cd.line([(ax1, ay1), (ax2, ay2)], fill=(156, 152, 124, 255), width=10)
            cd.ellipse([ax2 - 6, ay2 - 6, ax2 + 6, ay2 + 6], fill=(244, 152, 108, 255), outline=(22, 16, 14, 255), width=2)
        if st.guide_respawn_flash > 0.05:
            r = 52.0 * st.guide_respawn_flash
            cd.ellipse([st.guide_x - r, st.guide_y - 33 - r, st.guide_x + r, st.guide_y - 33 + r], fill=(255, 255, 255, int(190 * st.guide_respawn_flash)))

    if st.in_player_visible:
        if st.in_player_hoisted:
            paste_centered(client, p_assets["hoist"], st.in_player_x, st.in_player_y - 26.0, flip_x=(st.in_player_dir < 0), rot_deg=math.degrees(st.in_player_rot))
        else:
            p_idx = int(st.in_player_walk) % 4 if st.in_player_walk > 0.1 else 0
            paste_centered(client, p_assets["walk"][p_idx], st.in_player_x, st.in_player_y - 33.0, flip_x=(st.in_player_dir < 0))
            if st.in_player_holding_guide:
                ax1, ay1 = st.in_player_x + st.in_player_dir * 8, st.in_player_y - 38
                ax2, ay2 = st.guide_x + 12, st.guide_y + 4
                cd.line([(ax1, ay1), (ax2, ay2)], fill=(56, 96, 186, 255), width=10)
                cd.ellipse([ax2 - 6, ay2 - 6, ax2 + 6, ay2 + 6], fill=(244, 182, 138, 255), outline=(20, 18, 26, 255), width=2)
            elif st.in_player_gun_aim != 0:
                gx = st.in_player_x + st.in_player_gun_aim * 30.0
                gy = st.in_player_y - 26.0
                paste_centered(client, p_assets["minishark"], gx, gy, flip_x=(st.in_player_gun_aim < 0))
                if st.in_player_gun_flash > 0.0:
                    mx = gx + st.in_player_gun_aim * 44.0
                    cd.ellipse([mx - 14, gy - 14, mx + 14, gy + 14], fill=(255, 175, 45, 235))
                    cd.ellipse([mx - 7, gy - 7, mx + 7, gy + 7], fill=(255, 250, 210, 255))
        if st.in_player_respawn_flash > 0.05:
            r = 52.0 * st.in_player_respawn_flash
            cd.ellipse([st.in_player_x - r, st.in_player_y - 33 - r, st.in_player_x + r, st.in_player_y - 33 + r], fill=(255, 255, 255, int(190 * st.in_player_respawn_flash)))

    if st.guide_state in ("held", "thrown") and g_assets["struggle"]:
        fr = g_assets["struggle"][st.guide_struggle_frame % len(g_assets["struggle"])]
        paste_centered(client, fr, st.guide_x, st.guide_y - 12.0, flip_x=(st.guide_dir > 0), rot_deg=math.degrees(st.guide_rot))
        if st.guide_state == "held" and g_assets["bubble"]:
            bfr = g_assets["bubble"][st.guide_bubble_frame % len(g_assets["bubble"])]
            paste_centered(client, bfr, st.guide_x - 42.0, st.guide_y - 78.0)

    if st.guide_speech:
        draw_speech_bubble(cd, st.guide_x, st.guide_y - 56.0, st.guide_speech, bg=(255, 252, 224, 250), fg=(32, 22, 16, 255), font_size=21)
    if st.player_speech:
        draw_speech_bubble(cd, st.in_player_x, st.in_player_y - 52.0, st.player_speech, bg=(255, 236, 215, 250), fg=(195, 28, 22, 255), font_size=19)

    for bx, by, bvx, bvy, bounced, in_c in st.bullets:
        if not in_c:
            continue
        spd = max(1.0, math.hypot(bvx, bvy))
        tx, ty = bx - (bvx / spd) * 28.0, by - (bvy / spd) * 28.0
        cd.line([(tx, ty), (bx, by)], fill=(255, 115, 25, 255), width=6)
        cd.line([(tx * 0.4 + bx * 0.6, ty * 0.4 + by * 0.6), (bx, by)], fill=(255, 248, 175, 255), width=3)

    for px, py, col, sz, in_c in st.particles:
        if not in_c:
            continue
        r = sz * 0.5
        cd.rectangle([px - r, py - r, px + r, py + r], fill=col)

    for px, py, txt, col, alpha, sz, in_c in st.popups:
        if not in_c:
            continue
        a = int(255 * alpha)
        cd.text((px - 22, py), txt, font=load_font(sz), fill=(col[0], col[1], col[2], a), stroke_width=2, stroke_fill=(15, 10, 14, a))

    # Fit client into current window size (scale smoothly when maximized > 800, crop when squeezed < 800!)
    inner_w = max(20, ww - 4)
    inner_h = max(12, wh - int(TITLE_BAR_H) - 2)
    if inner_w > client.width or inner_h > client.height:
        fitted = client.resize((inner_w, inner_h), Image.NEAREST)
    else:
        crop_x = max(0, (client.width - inner_w) // 2)
        fitted = client.crop((crop_x, 0, crop_x + inner_w, min(client.height, inner_h)))

    if inner_w >= 160 and inner_h >= 120:
        hd = ImageDraw.Draw(fitted, "RGBA")
        if inner_w >= 340:
            for slot in range(5):
                sx = 10 + slot * 34
                bg = (230, 198, 62, 220) if slot == 0 else (48, 62, 128, 195)
                hd.rounded_rectangle([sx, 8, sx + 30, 38], radius=4, fill=bg, outline=(180, 200, 245, 220), width=2)
            hd.rectangle([14, 19, 36, 27], fill=(42, 48, 60, 255))
            hd.rectangle([18, 16, 26, 20], fill=(78, 88, 106, 255))
        num_hearts = min(10, max(3, (inner_w - 20) // 22))
        filled_hearts = int(math.ceil(clamp(st.player_hp / max(1, st.player_max_hp)) * num_hearts))
        for i in range(num_hearts):
            hx = inner_w - 22 - i * 20
            col = (228, 36, 52, 255) if (num_hearts - 1 - i) < filled_hearts else (62, 28, 38, 190)
            hd.ellipse([hx, 12, hx + 9, 21], fill=col)
            hd.ellipse([hx + 7, 12, hx + 16, 21], fill=col)
            hd.polygon([(hx, 17), (hx + 16, 17), (hx + 8, 28)], fill=col)
        f_chat = load_font(16 if inner_w >= 400 else 12)
        for idx, (msg, col) in enumerate(st.chat_lines):
            cy = fitted.height - 26 - (len(st.chat_lines) - 1 - idx) * 22
            hd.text((10, cy), msg, font=f_chat, fill=col + (255,), stroke_width=2, stroke_fill=(12, 8, 14, 240))

    if wh > int(TITLE_BAR_H) + 4:
        win.paste(fitted, (2, int(TITLE_BAR_H)))

    # Win11 Titlebar with crisp Minimize `_` / Maximize `□` / Close `×` highlights!
    is_panic_title = any(ch in st.win_title for ch in ("挤", "扁", "顶"))
    tb_bg = (255, 232, 224, 255) if is_panic_title else (246, 248, 252, 255)
    tb_h = min(wh, int(TITLE_BAR_H))
    wd.rectangle([0, 0, ww, tb_h], fill=tb_bg)
    wd.line([(0, tb_h - 1), (ww, tb_h - 1)], fill=(208, 214, 224, 255), width=1)
    wd.rectangle([12, 18, 18, 27], fill=(122, 74, 42, 255))
    wd.ellipse([8, 8, 22, 20], fill=(42, 168, 64, 255), outline=(22, 96, 36, 255))
    if ww >= 120:
        f_tb = load_font(19 if is_panic_title else 16)
        wd.text((28, 7 if is_panic_title else 9), st.win_title, font=f_tb, fill=(218, 18, 24, 255) if is_panic_title else (24, 28, 34, 255))

    if ww >= 195:
        # Highlight buttons when clicked!
        if st.win_btn_highlight == "min":
            wd.rectangle([ww - 94, 2, ww - 66, tb_h - 2], fill=(0, 120, 215, 220))
        if st.win_btn_highlight == "max":
            wd.rectangle([ww - 64, 2, ww - 36, tb_h - 2], fill=(0, 168, 235, 230))
        min_col = (255, 255, 255, 255) if st.win_btn_highlight == "min" else (56, 60, 68, 255)
        max_col = (255, 255, 255, 255) if st.win_btn_highlight == "max" else (56, 60, 68, 255)
        wd.line([(ww - 84, 19), (ww - 74, 19)], fill=min_col, width=2)
        wd.rectangle([ww - 56, 13, ww - 45, 23], outline=max_col, width=2)
    if ww >= 90:
        wd.line([(ww - 26, 13), (ww - 16, 23)], fill=(56, 60, 68, 255), width=2)
        wd.line([(ww - 16, 13), (ww - 26, 23)], fill=(56, 60, 68, 255), width=2)

    border_col = (40, 190, 255, 255) if st.win_max_shockwave > 0.1 else (76, 92, 118, 255)
    wd.rectangle([0, 0, ww - 1, wh - 1], outline=border_col, width=3 if st.win_max_shockwave > 0.1 else 2)
    return win


def draw_win11_desktop_icons(d: ImageDraw.ImageDraw, files_alive: Tuple[bool, bool]):
    f = load_font(16)
    if files_alive[0]:
        x, y = 58, 135
        d.rectangle([x, y, x + 52, y + 66], fill=(248, 250, 254, 255), outline=(140, 158, 185, 255), width=2)
        d.polygon([(x + 36, y), (x + 52, y + 16), (x + 36, y + 16)], fill=(214, 224, 240, 255))
        for ly in range(y + 22, y + 58, 9):
            d.line([(x + 8, ly), (x + 42, ly)], fill=(150, 166, 192, 255), width=2)
        d.text((x - 18, y + 72), "高数作业.txt", font=f, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(10, 25, 58, 230))
    if files_alive[1]:
        x, y = 58, 275
        d.rounded_rectangle([x, y + 10, x + 58, y + 60], radius=5, fill=(246, 196, 62, 255), outline=(176, 128, 26, 255), width=2)
        d.rounded_rectangle([x, y + 2, x + 26, y + 16], radius=3, fill=(230, 174, 42, 255), outline=(176, 128, 26, 255), width=2)
        d.rectangle([x + 25, y + 14, x + 33, y + 56], fill=(224, 226, 232, 255))
        d.text((x - 18, y + 68), "素材备份.zip", font=f, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(10, 25, 58, 230))


def draw_win11_taskbar(d: ImageDraw.ImageDraw, fw_running: bool, terraria_flash: float):
    ty = int(LOG_H - TASKBAR_H)
    d.rectangle([0, ty, LOG_W, LOG_H], fill=(18, 26, 44, 232))
    d.line([(0, ty), (LOG_W, ty)], fill=(78, 118, 185, 160), width=1)
    cx = LOG_W // 2

    sx = cx - 140
    for dx in (0, 13):
        for dy in (0, 13):
            d.rectangle([sx + dx, ty + 11 + dy, sx + dx + 10, ty + 21 + dy], fill=(56, 178, 252, 255))
    d.rounded_rectangle([cx - 102, ty + 10, cx - 12, ty + 38], radius=14, fill=(42, 54, 80, 235), outline=(92, 114, 152, 200), width=1)
    d.rounded_rectangle([cx + 4, ty + 13, cx + 32, ty + 35], radius=4, fill=(244, 194, 58, 255))
    d.ellipse([cx + 46, ty + 11, cx + 72, ty + 37], fill=(28, 158, 235, 255))

    # Terraria taskbar icon (glows bright amber/cyan when minimized & targeted by Tongue!)
    if terraria_flash > 0.05:
        glow_a = int(190 * terraria_flash)
        d.rounded_rectangle([cx + 78, ty + 2, cx + 124, ty + 46], radius=8, fill=(255, 210, 65, glow_a), outline=(255, 250, 190, glow_a), width=3)
    d.rounded_rectangle([cx + 84, ty + 6, cx + 118, ty + 42], radius=5, fill=(58, 76, 112, 220))
    d.ellipse([cx + 91, ty + 12, cx + 111, ty + 29], fill=(52, 185, 76, 255))
    d.rectangle([cx + 98, ty + 26, cx + 104, ty + 36], fill=(138, 86, 46, 255))
    d.rectangle([cx + 94, ty + 42, cx + 108, ty + 45], fill=(96, 205, 255, 255))

    if fw_running:
        d.rounded_rectangle([cx + 126, ty + 6, cx + 160, ty + 42], radius=5, fill=(58, 76, 112, 220))
        d.polygon([(cx + 143, ty + 11), (cx + 154, ty + 15), (cx + 152, ty + 28), (cx + 143, ty + 36), (cx + 134, ty + 28), (cx + 132, ty + 15)], fill=(0, 132, 230, 255))

    d.text((LOG_W - 82, ty + 8), "16:21", font=load_font(15), fill=(235, 242, 252, 255))
    d.text((LOG_W - 96, ty + 26), "2026/12/30", font=load_font(12), fill=(195, 208, 228, 255))


def render_frame_pil(st: FrameState) -> Image.Image:
    canvas = _ASSETS["wallpaper"].copy()
    d = ImageDraw.Draw(canvas, "RGBA")

    draw_win11_desktop_icons(d, st.files_alive)

    win_flies_over_wof = (13.45 <= st.t < 14.85) or (17.45 <= st.t < 18.60) or (23.35 <= st.t < 24.95)

    def draw_terraria_win():
        if not st.win_visible:
            return
        win_im = render_terraria_window(st)
        if st.win_alpha < 0.99:
            alpha = win_im.getchannel("A").point(lambda p: int(p * st.win_alpha))
            win_im.putalpha(alpha)
        wx, wy = int(round(st.win_x)), int(round(st.win_y))
        if st.win_alpha > 0.4:
            d.rounded_rectangle([wx + 8, wy + 10, wx + win_im.width + 10, wy + win_im.height + 14], radius=8, fill=(8, 16, 36, int(115 * st.win_alpha)))
        canvas.paste(win_im, (wx, wy), win_im)
        # Maximize pushback cyan shockwave lines!
        if st.win_max_shockwave > 0.05:
            sw_a = int(235 * st.win_max_shockwave)
            pad = int((1.0 - st.win_max_shockwave) * 42)
            d.rectangle([wx - pad, wy - pad, wx + win_im.width + pad, wy + win_im.height + pad], outline=(110, 235, 255, sw_a), width=6)

    if not win_flies_over_wof:
        draw_terraria_win()

    # Real Win11 Windows Defender Firewall window
    if st.fw_visible:
        fw_im = _ASSETS["firewall"].copy()
        if st.fw_close_hover:
            fd = ImageDraw.Draw(fw_im, "RGBA")
            fd.rectangle([fw_im.width - 36, 1, fw_im.width - 1, 31], fill=(232, 17, 35, 255))
            fd.line([(fw_im.width - 25, 10), (fw_im.width - 13, 22)], fill=(255, 255, 255, 255), width=2)
            fd.line([(fw_im.width - 13, 10), (fw_im.width - 25, 22)], fill=(255, 255, 255, 255), width=2)
        if abs(st.fw_rot) > 0.05:
            rot_fw = fw_im.rotate(-math.degrees(st.fw_rot), resample=Image.BILINEAR, expand=True)
            paste_centered(canvas, rot_fw, st.fw_x + st.fw_w * 0.5, st.fw_y + st.fw_h * 0.5)
        else:
            fx, fy = int(round(st.fw_x)), int(round(st.fw_y))
            d.rounded_rectangle([fx + 8, fy + 10, fx + fw_im.width + 10, fy + fw_im.height + 14], radius=8, fill=(8, 18, 40, 125))
            canvas.paste(fw_im, (fx, fy), fw_im)

    # Taskbar drawn BEFORE WoF tongue when tongue fishes into taskbar so tongue visually plunges INTO taskbar!
    draw_win11_taskbar(d, fw_running=st.fw_visible, terraria_flash=st.taskbar_terraria_flash)

    # Wall of Flesh (~264px thick slab + Tongue + Hungry + Mouth + Eyes + Purple Eye Lasers!)
    if st.wof_visible:
        wof_assets = _ASSETS["wof"]

        if st.tongue_visible and not win_flies_over_wof:
            draw_chain_rope(d, st.wof_front_x - 32.0, LOG_H * 0.50, st.tongue_tip[0], st.tongue_tip[1], thick=26, col_outer=(238, 86, 134, 255), col_inner=(255, 166, 198, 255))
            tx, ty = st.tongue_tip
            d.ellipse([tx - 18, ty - 18, tx + 18, ty + 18], fill=(238, 72, 120, 255), outline=(105, 16, 44, 255), width=3)

        wall_im = wof_assets["wall"]
        front_left = int(round(st.wof_front_x - wall_im.width + 20))
        d.rectangle([front_left + 12, 0, int(round(st.wof_front_x)) + 16, LOG_H], fill=(22, 6, 14, 72))
        scroll_y = int((st.t * 48.0) % wall_im.height)
        for y in range(-scroll_y, LOG_H, wall_im.height):
            canvas.paste(wall_im, (front_left, y), wall_im)

        hungry_y_frac = [0.14, 0.28, 0.42, 0.58, 0.72, 0.86]
        h_im = wof_assets["hungry"]
        for i in range(6):
            ax, ay = st.wof_front_x - 36.0, LOG_H * hungry_y_frac[i]
            hx, hy = st.hungry_pos[i]
            draw_chain_rope(d, ax, ay, hx, hy, thick=15, col_outer=(165, 38, 56, 255), col_inner=(215, 92, 108, 255))
            ang = math.degrees(math.atan2(hy - ay, hx - ax))
            paste_centered(canvas, h_im, hx, hy, rot_deg=ang)

        paste_centered(canvas, wof_assets["mouths"][int(st.t * 5.0) % 2], st.wof_front_x - 52.0, LOG_H * 0.50)

        eye_im = wof_assets["eye_rage"] if st.eye_rage > 0.35 else wof_assets["eye"]
        eye_x = st.wof_front_x - 42.0
        if st.eye_override_target[0] >= 0.0:
            target_x, target_y = st.eye_override_target
        else:
            target_x = st.rooftop_x if st.rooftop_visible else st.win_x + 200.0
            target_y = st.rooftop_y if st.rooftop_visible else st.win_y + 200.0

        for ey in (LOG_H * 0.24, LOG_H * 0.76):
            ang = math.degrees(math.atan2(target_y - ey, target_x - eye_x))
            if st.eye_rage > 0.35:
                d.ellipse([eye_x - 74, ey - 74, eye_x + 74, ey + 74], fill=(255, 30, 42, 85))
            paste_centered(canvas, eye_im, eye_x, ey, rot_deg=ang)

            # Iconic Terraria Purple Eye Laser charge + firing beam!
            if st.laser_charge > 0.05:
                lx0 = eye_x + 42.0
                r_ch = 16.0 + st.laser_charge * 26.0 + math.sin(st.t * 36.0) * 5.0
                d.ellipse([lx0 - r_ch, ey - r_ch, lx0 + r_ch, ey + r_ch], fill=(220, 60, 255, 165), outline=(255, 220, 255, 240), width=4)
                if st.laser_active:
                    d.line([(lx0, ey), (st.laser_end_x, ey)], fill=(190, 32, 245, 180), width=32)
                    d.line([(lx0, ey), (st.laser_end_x, ey)], fill=(242, 110, 255, 240), width=16)
                    d.line([(lx0, ey), (st.laser_end_x, ey)], fill=(255, 245, 255, 255), width=7)
                    if st.laser_end_x < LOG_W:
                        d.ellipse([st.laser_end_x - 28, ey - 28, st.laser_end_x + 28, ey + 28], fill=(245, 130, 255, 220))
                        d.ellipse([st.laser_end_x - 14, ey - 14, st.laser_end_x + 14, ey + 14], fill=(255, 250, 255, 255))

        # Giant confused "?" bubble above WoF when Terraria minimizes into taskbar!
        if st.wof_question_bubble > 0.05:
            qx, qy = st.wof_front_x + 48.0, 145.0
            draw_speech_bubble(d, qx, qy, " ？？ ", bg=(255, 252, 220, 250), fg=(215, 24, 42, 255), font_size=40)

    if win_flies_over_wof:
        draw_terraria_win()
        if st.tongue_visible:
            draw_chain_rope(d, st.wof_front_x - 32.0, LOG_H * 0.50, st.tongue_tip[0], st.tongue_tip[1], thick=24, col_outer=(238, 86, 134, 255), col_inner=(255, 166, 198, 255))
            tx, ty = st.tongue_tip
            d.ellipse([tx - 16, ty - 16, tx + 16, ty + 16], fill=(238, 72, 120, 255), outline=(105, 16, 44, 255), width=3)

    # Firewall Shield Impact Ripple + Live Badge
    if st.fw_visible and st.fw_rot == 0.0:
        if st.fw_shield_flash > 0.0:
            r = 24.0 + (0.14 - st.fw_shield_flash) * 280.0
            a = int(235 * clamp(st.fw_shield_flash / 0.14))
            sx, sy = st.fw_shield_pos
            d.ellipse([sx - r, sy - r, sx + r, sy + r], outline=(80, 210, 255, a), width=5)
            d.ellipse([sx - 12, sy - 12, sx + 12, sy + 12], fill=(210, 248, 255, a))
        if st.fw_intercepts > 0:
            bx = int(clamp(st.fw_x + st.fw_w - 195, 16, LOG_W - 220))
            by = int(max(18, st.fw_y - 48))
            d.rounded_rectangle([bx, by, bx + 206, by + 42], radius=8, fill=(0, 103, 192, 242), outline=(145, 228, 255, 255), width=3)
            d.text((bx + 16, by + 8), f"已拦截 ×{st.fw_intercepts}", font=load_font(24), fill=(255, 255, 255, 255))

    # Rooftop Player
    if st.rooftop_visible:
        p_assets = _ASSETS["player"]
        p_idx = (1 + (int(st.rooftop_walk) % 3)) if st.rooftop_walk > 0.05 else 0
        p_im = p_assets["hoist"] if not st.rooftop_gun_visible else p_assets["walk"][p_idx]
        paste_centered(canvas, p_im, st.rooftop_x, st.rooftop_y, flip_x=(st.rooftop_dir < 0))
        if st.rooftop_gun_visible:
            gx = st.rooftop_x + st.rooftop_dir * (30.0 - st.rooftop_recoil)
            gy = st.rooftop_y + 4.0
            paste_centered(canvas, p_assets["minishark"], gx, gy, flip_x=(st.rooftop_dir < 0))
            if st.rooftop_flash > 0.0:
                mx = gx + st.rooftop_dir * 46.0
                d.ellipse([mx - 16, gy - 16, mx + 16, gy + 16], fill=(255, 170, 42, 240))
                d.ellipse([mx - 8, gy - 8, mx + 8, gy + 8], fill=(255, 250, 210, 255))

    # Desktop Bullets
    for bx, by, bvx, bvy, bounced, in_c in st.bullets:
        if in_c:
            continue
        spd = max(1.0, math.hypot(bvx, bvy))
        tail_len = 26.0 if bounced else 46.0
        tx, ty = bx - (bvx / spd) * tail_len, by - (bvy / spd) * tail_len
        outer = (75, 212, 255, 245) if bounced else (255, 118, 28, 250)
        inner = (225, 250, 255, 255) if bounced else (255, 248, 178, 255)
        d.line([(tx, ty), (bx, by)], fill=outer, width=8)
        d.line([(tx * 0.35 + bx * 0.65, ty * 0.35 + by * 0.65), (bx, by)], fill=inner, width=4)

    # Desktop Particles & Floating Popups
    for px, py, col, sz, in_c in st.particles:
        if not in_c:
            r = sz * 0.5
            d.rectangle([px - r, py - r, px + r, py + r], fill=col)

    for px, py, txt, col, alpha, sz, in_c in st.popups:
        if not in_c:
            a = int(255 * alpha)
            d.text((px - 18, py), txt, font=load_font(sz), fill=(col[0], col[1], col[2], a), stroke_width=3, stroke_fill=(14, 10, 14, a))

    # Real White Mouse Cursor (always on top!)
    if st.cursor_visible:
        draw_mouse_cursor(d, st.cursor_x, st.cursor_y, st.cursor_pressed, st.cursor_rot)

    # Camera Crop + Shake -> 1280x720
    crop_w = LOG_W / st.cam_zoom
    crop_h = LOG_H / st.cam_zoom
    x1 = clamp(st.cam_cx - crop_w * 0.5 + st.shake_x, 0.0, LOG_W - crop_w)
    y1 = clamp(st.cam_cy - crop_h * 0.5 + st.shake_y, 0.0, LOG_H - crop_h)
    view = canvas.crop((int(round(x1)), int(round(y1)), int(round(x1 + crop_w)), int(round(y1 + crop_h))))
    out = view.resize((OUT_W, OUT_H), Image.BILINEAR)

    od = ImageDraw.Draw(out, "RGBA")
    f_hud = load_font(17)
    pill_txt = f"v2 高密版 | {st.block_label}   |   {st.t:04.1f}s / {DURATION:.1f}s"
    pb = od.textbbox((0, 0), pill_txt, font=f_hud)
    pw_box = (pb[2] - pb[0]) + 28
    od.rounded_rectangle([14, 12, 14 + pw_box, 44], radius=16, fill=(10, 16, 30, 205), outline=(92, 172, 255, 200), width=2)
    od.text((28, 19), pill_txt, font=f_hud, fill=(240, 248, 255, 255))

    if st.subtitle:
        f_sub = load_font(34)
        sb = od.textbbox((0, 0), st.subtitle, font=f_sub)
        sx = (OUT_W - (sb[2] - sb[0])) // 2
        od.text((sx, OUT_H - 74), st.subtitle, font=f_sub, fill=(255, 250, 215, 255), stroke_width=4, stroke_fill=(14, 16, 22, 255))

    return out.convert("RGB")


def render_frame_bytes(st: FrameState) -> bytes:
    return render_frame_pil(st).tobytes()


def build_contact_sheet(states: List[FrameState]):
    """16-panel (4x4) keybeat review contact sheet covering EVERY SINGLE BEAT of the v2 storyline!"""
    init_worker()
    key_times = [
        0.9, 3.2, 4.9, 7.2,
        10.0, 11.9, 15.6, 16.7,
        19.9, 21.9, 23.0, 24.1,
        27.7, 32.1, 36.2, 39.2,
    ]
    cols, rows = 4, 4
    tw, th = 384, 216
    pad = 6
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (14, 18, 28))
    for idx, kt in enumerate(key_times):
        f_idx = min(len(states) - 1, max(0, int(round(kt * FPS))))
        frame = render_frame_pil(states[f_idx]).resize((tw, th), Image.LANCZOS)
        sheet.paste(frame, (pad + (idx % cols) * (tw + pad), pad + (idx // cols) * (th + pad)))
    sheet.save(OUT_SHEET, quality=92)
    print(f"[OK] Saved 16-panel v2 storyboard sheet -> {OUT_SHEET}")


def main():
    t0 = time.time()
    print(f"[1/4] Simulating EP05 v2 High-Density 42.0s timeline ({TOTAL_FRAMES} frames @ {FPS}fps)...")
    states = simulate_timeline()
    print(f"      Simulation done in {time.time() - t0:.2f}s.")

    print("[2/4] Rendering 16-panel keybeat contact sheet...")
    build_contact_sheet(states)

    print(f"[3/4] Rendering {TOTAL_FRAMES} frames (1280x720) in parallel & encoding MP4...")
    t_ren = time.time()
    ffmpeg_mp4 = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{OUT_W}x{OUT_H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(ffmpeg_mp4, stdin=subprocess.PIPE)
    workers = min(8, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers, initializer=init_worker) as ex:
        for raw in ex.map(render_frame_bytes, states, chunksize=10):
            proc.stdin.write(raw)
    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg MP4 encode failed with code {ret}")
    print(f"      MP4 rendered in {time.time() - t_ren:.2f}s -> {OUT_MP4} ({OUT_MP4.stat().st_size / 1e6:.2f} MB)")

    print("[4/4] Generating crisp palette-optimized GIF (640x360 @ 12fps)...")
    t_gif = time.time()
    palette_path = SCRIPT_DIR / "_tmp_palette_v2.png"
    vf_base = "fps=12,scale=640:360:flags=lanczos"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(OUT_MP4),
        "-vf", f"{vf_base},palettegen=max_colors=128:stats_mode=diff",
        str(palette_path),
    ], check=True)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(OUT_MP4),
        "-i", str(palette_path),
        "-lavfi", f"{vf_base} [x]; [x][1:v] paletteuse=dither=none:diff_mode=rectangle",
        str(OUT_GIF),
    ], check=True)
    if palette_path.exists():
        palette_path.unlink()
    print(f"      GIF generated in {time.time() - t_gif:.2f}s -> {OUT_GIF} ({OUT_GIF.stat().st_size / 1e6:.2f} MB)")
    print(f"[DONE] Total elapsed: {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
