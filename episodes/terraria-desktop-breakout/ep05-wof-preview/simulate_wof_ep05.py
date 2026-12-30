#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EP05 血肉墙 (Wall of Flesh) 42.5s 完整剧情真桌面模拟渲染器
严格按照 EP05_WOF_STORYBOARD_AND_SPEC.md + WofOverlayController.cs + GuideSacrificeSystem.cs 推演 6 个节奏块 / 9 步主线：
  Block 1 (00.0-04.5s): ① 揪向导胸前衣服扔岩浆 -> 屏幕最左侧撕裂冲出 1080p 通天血肉墙（顺手吞掉左桌面文件）
  Block 2 (04.5-11.0s): ② 窗内开枪撞左窗框弹回 -> ③ 主角砸穿标题栏站上窗口顶部 -> ④ 窗顶扫射肉山爆红字伤害
  Block 3 (11.0-16.5s): ⑤ 肉山饿鬼触手拽出真实 Win11《Windows Defender 防火墙》窗口挡子弹（已拦截 ×1..×38）
  Block 4 (16.5-24.0s): ⑥ 真实鼠标拖窗到肉山左侧绕后偷袭暴击 -> ⑦ 肉山双眼 180° 泛红倒转，狂卷之舌抡飞窗口回最右（撞飞防火墙）
  Block 5 (24.0-34.5s): ⑧ 舌头将主角“扣篮”砸回窗口 + 拍盖封顶 -> 三段横向挤压至最小宽度碾死主角并冲出右屏退场，窗口弹回原宽
  Block 6 (34.5-42.5s): ⑨ 镜像推镜：主角床边复活撞见白光刷新的向导（“刚刚谁扔的我？”）-> 向导反抓主角举高高扔进岩浆！

输出：
  - ep05_wof_simulation.gif       (800x450 @ 15fps 调色板优化高质量 GIF)
  - ep05_wof_simulation.mp4       (1280x720 @ 20fps 高清模拟视频)
  - ep05_wof_storyboard_sheet.jpg (12 格关键节点分镜总览图)
"""
from __future__ import annotations

import math
import os
import random
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Paths
SCRIPT_DIR = Path(__file__).resolve().parent
EP_ROOT = SCRIPT_DIR.parent
TEX_DIR = EP_ROOT / "src" / "TerrariaChaosLab" / "Assets" / "Textures"
GUIDE_STRUGGLE_PATH = TEX_DIR / "GuideCollarStruggle.png"
GUIDE_BUBBLE_PATH = TEX_DIR / "GuidePanicBubble.png"

OUT_MP4 = SCRIPT_DIR / "ep05_wof_simulation.mp4"
OUT_GIF = SCRIPT_DIR / "ep05_wof_simulation.gif"
OUT_SHEET = SCRIPT_DIR / "ep05_wof_storyboard_sheet.jpg"

# Logical 1080p coordinates (matches EP05_WOF_STORYBOARD_AND_SPEC.md)
LOG_W, LOG_H = 1920, 1080
OUT_W, OUT_H = 1280, 720
FPS = 20
DURATION = 42.5
TOTAL_FRAMES = int(round(DURATION * FPS))  # 850 frames

ORIG_WIN_X, ORIG_WIN_Y = 1040.0, 225.0
ORIG_WIN_W, ORIG_WIN_H = 800.0, 580.0
TITLE_BAR_H = 36.0
TASKBAR_H = 48.0

# Underworld world inside Terraria window (relative to inner client area 800x544)
# Lava pool on the left-middle, stone bridge in middle, respawn bed house on the right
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


# ==============================================================================
# Lightweight Simulation State Data Structures (serializable for multiprocessing)
# ==============================================================================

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
    in_client: bool = False  # True = coordinates inside Terraria client viewport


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
    # Camera (logical 1920x1080 space)
    cam_zoom: float
    cam_cx: float
    cam_cy: float
    shake_x: float
    shake_y: float

    # Terraria real Win11 window
    win_x: float
    win_y: float
    win_w: float
    win_h: float
    win_title: str
    player_hp: int
    player_max_hp: int
    chat_lines: List[Tuple[str, Tuple[int, int, int]]]

    # Desktop props (2 left-side files)
    files_alive: Tuple[bool, bool]

    # Inside-window actors (coordinates in 800x544 client space, centered on original 800 width)
    in_player_visible: bool
    in_player_x: float
    in_player_y: float
    in_player_dir: int
    in_player_walk: float
    in_player_holding_guide: bool
    in_player_arm_rot: float
    in_player_gun_aim: int  # 0 = none, -1 = left, 1 = right
    in_player_gun_flash: float
    in_player_rot: float
    in_player_hoisted: bool
    in_player_dead: bool
    in_player_respawn_flash: float

    guide_state: str  # "stand", "held", "thrown", "dead", "revenge_stare", "revenge_walk", "revenge_hoist", "revenge_done"
    guide_x: float
    guide_y: float
    guide_dir: int
    guide_rot: float
    guide_struggle_frame: int
    guide_bubble_frame: int
    guide_walk: float
    guide_respawn_flash: float
    guide_speech: str  # e.g. "刚刚谁扔的我？"
    player_speech: str  # e.g. "别扔我!!"
    tombstones: List[Tuple[float, float]]

    # Wall of Flesh overlay (1920x1080 space)
    wof_visible: bool
    wof_front_x: float
    eyes_look_backward: bool
    eye_rage: float
    hungry_pos: List[Tuple[float, float]]
    tongue_visible: bool
    tongue_tip: Tuple[float, float]

    # Rooftop player (1920x1080 space)
    rooftop_visible: bool
    rooftop_x: float
    rooftop_y: float
    rooftop_dir: int
    rooftop_walk: float
    rooftop_gun_visible: bool
    rooftop_recoil: float
    rooftop_flash: float

    # Real Win11 Windows Defender Firewall window (1920x1080 space)
    fw_visible: bool
    fw_x: float
    fw_y: float
    fw_w: float
    fw_h: float
    fw_rot: float
    fw_intercepts: int
    fw_shield_flash: float
    fw_shield_pos: Tuple[float, float]

    # Real white mouse cursor
    cursor_visible: bool
    cursor_x: float
    cursor_y: float
    cursor_pressed: bool

    # Active VFX snapshots (lightweight tuples for fast pickling)
    bullets: List[Tuple[float, float, float, float, bool, bool]]
    particles: List[Tuple[float, float, Tuple[int, int, int, int], float, bool]]
    popups: List[Tuple[float, float, str, Tuple[int, int, int], float, int, bool]]

    # Director HUD & Subtitles
    block_label: str
    subtitle: str


# ==============================================================================
# Deterministic 6-Block / 9-Step Timeline Simulator
# ==============================================================================

def simulate_timeline() -> List[FrameState]:
    rng = random.Random(20261229)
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

    # Dynamic stateful vars
    files_alive = [True, True]
    guide_x, guide_y = 435.0, CLIENT_FLOOR_Y
    guide_vx, guide_vy = 0.0, 0.0
    guide_rot = 0.0
    guide_sacrificed = False

    in_player_x, in_player_y = 485.0, CLIENT_FLOOR_Y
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

    shake_time = 0.0
    shake_amp = 0.0

    # Event flags (fire once)
    ev: Dict[str, bool] = {}

    def spawn_burst(x: float, y: float, n: int, kind: str, in_client: bool = False):
        for _ in range(n):
            ang = rng.uniform(0.0, math.tau)
            spd = rng.uniform(90.0, 420.0)
            vx = math.cos(ang) * spd
            vy = math.sin(ang) * spd - rng.uniform(60.0, 200.0)
            if kind == "lava":
                col = rng.choice([(255, 110, 20, 255), (255, 185, 40, 255), (255, 240, 120, 255)])
                sz = rng.uniform(5.0, 12.0)
                grav = 580.0
            elif kind == "blood":
                col = rng.choice([(210, 24, 42, 255), (165, 14, 28, 255), (245, 55, 65, 255)])
                sz = rng.uniform(5.0, 11.0)
                grav = 560.0
            elif kind == "glass":
                col = rng.choice([(225, 245, 255, 240), (160, 220, 255, 230), (255, 255, 255, 245)])
                sz = rng.uniform(4.0, 10.0)
                grav = 500.0
            elif kind == "spark":
                col = rng.choice([(255, 220, 80, 255), (255, 130, 30, 255), (255, 250, 200, 255)])
                sz = rng.uniform(3.5, 8.0)
                grav = 300.0
            elif kind == "shield":
                col = rng.choice([(80, 210, 255, 255), (185, 242, 255, 255), (30, 145, 255, 245)])
                sz = rng.uniform(4.0, 9.0)
                grav = 260.0
            elif kind == "paper":
                col = rng.choice([(248, 248, 250, 255), (245, 215, 90, 255), (220, 230, 242, 255)])
                sz = rng.uniform(7.0, 14.0)
                grav = 240.0
            elif kind == "cloud":
                col = (248, 252, 255, 235)
                sz = rng.uniform(7.0, 15.0)
                grav = -40.0
            else:  # sweat
                col = (110, 215, 255, 240)
                sz = rng.uniform(3.5, 6.0)
                grav = 360.0
            life = rng.uniform(0.32, 0.80)
            particles.append(Particle(x, y, vx, vy, col, sz, life, life, grav, in_client))

    def add_popup(x: float, y: float, text: str, color: Tuple[int, int, int], size: int = 30, in_client: bool = False, life: float = 0.85):
        popups.append(Popup(x, y, rng.uniform(-35.0, 35.0), -110.0, text, color, life, life, size, in_client))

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

            # Default per-tick computed state
            win_x, win_y, win_w, win_h = ORIG_WIN_X, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H
            win_title = "Terraria: tModLoader"

            cam_zoom = 1.0
            cam_cx, cam_cy = LOG_W * 0.5, LOG_H * 0.5

            in_player_visible = True
            in_player_dir = -1
            in_player_walk = 0.0
            in_player_holding_guide = False
            in_player_arm_rot = 0.0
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
            eyes_look_backward = False
            eye_rage = 0.0
            tongue_visible = False
            tongue_tip = (0.0, 0.0)

            rooftop_visible = False
            rooftop_x, rooftop_y = 0.0, 0.0
            rooftop_dir = -1
            rooftop_gun_visible = True

            fw_visible = False

            cursor_visible = False
            cursor_x, cursor_y = 1400.0, 500.0
            cursor_pressed = False

            block_label = ""
            subtitle = ""

            # ==================================================================
            # BLOCK 1 (0.0 - 4.5s): 揪起真向导扔进地狱岩浆 -> 左侧破壁冲出血肉墙
            # ==================================================================
            if t < 4.5:
                block_label = "Block 1/6 · ① 扔向导召唤左侧血肉墙"
                if t < 2.2:
                    subtitle = "把向导直接扔进岩浆"
                else:
                    subtitle = "它从屏幕左边出来了！"

                # 168% zoom on Terraria window (0.0-2.15s) so Guide grab & lava throw are HUGE & clear, then smooth pull back!
                if t < 2.15:
                    cam_zoom = 1.68
                    cam_cx = ORIG_WIN_X + ORIG_WIN_W * 0.46
                    cam_cy = ORIG_WIN_Y + ORIG_WIN_H * 0.56
                elif t < 2.95:
                    k = ease_in_out_cubic((t - 2.15) / 0.80)
                    cam_zoom = lerp(1.68, 1.0, k)
                    cam_cx = lerp(ORIG_WIN_X + ORIG_WIN_W * 0.46, LOG_W * 0.5, k)
                    cam_cy = lerp(ORIG_WIN_Y + ORIG_WIN_H * 0.56, LOG_H * 0.5, k)

                if t < 0.35:
                    guide_state = "stand"
                    guide_x, guide_y = 430.0, CLIENT_FLOOR_Y
                    guide_dir = 1
                    in_player_x, in_player_y = 480.0, CLIENT_FLOOR_Y
                    in_player_dir = -1
                elif t < 1.65:
                    # Hoisting real Guide high by chest shirt!
                    guide_state = "held"
                    in_player_holding_guide = True
                    in_player_x, in_player_y = 445.0, CLIENT_FLOOR_Y
                    in_player_dir = -1
                    ht = t - 0.35
                    guide_rot = math.sin(ht * 11.5) * 0.24 + math.sin(ht * 21.0) * 0.08
                    in_player_arm_rot = 0.28 + math.sin(ht * 12.0) * 0.05
                    guide_x = in_player_x - 54.0
                    guide_y = in_player_y - 58.0
                    guide_dir = 1
                    if not ev.get("grab_yell"):
                        ev["grab_yell"] = True
                        add_popup(guide_x + 48, guide_y - 56, "？！", (255, 240, 120), size=36, in_client=True, life=0.45)
                    if t >= 0.72 and not ev.get("grab_yell2"):
                        ev["grab_yell2"] = True
                        add_popup(guide_x + 42, guide_y - 68, "别扔我!!", (255, 232, 105), size=32, in_client=True, life=0.90)
                    if int(t * 10) != int((t - dt) * 10):
                        spawn_burst(guide_x + 4, guide_y - 26, 2, "sweat", in_client=True)
                elif not guide_sacrificed:
                    # Yeet Guide into the real lava pool!
                    guide_state = "thrown"
                    in_player_x, in_player_y = 445.0, CLIENT_FLOOR_Y
                    in_player_dir = -1
                    if not ev.get("guide_thrown"):
                        ev["guide_thrown"] = True
                        guide_vx, guide_vy = -265.0, -185.0
                        add_popup(guide_x, guide_y - 40, "啊啊啊啊——!!", (255, 110, 80), size=30, in_client=True, life=0.75)
                    guide_vy += 680.0 * dt
                    guide_x += guide_vx * dt
                    guide_y += guide_vy * dt
                    guide_rot -= 12.0 * dt
                    if guide_y >= CLIENT_FLOOR_Y + 26.0:
                        guide_sacrificed = True
                        guide_state = "dead"
                        spawn_burst(guide_x, CLIENT_FLOOR_Y + 22.0, 46, "lava", in_client=True)
                        spawn_burst(guide_x, CLIENT_FLOOR_Y + 12.0, 22, "blood", in_client=True)
                        add_chat("向导 Andrew 已被杀害！", (255, 65, 65))
                        add_chat("血肉墙苏醒了！", (195, 100, 255))
                        trigger_shake(0.36, 15.0)
                else:
                    guide_state = "dead"
                    in_player_x, in_player_y = 445.0, CLIENT_FLOOR_Y
                    in_player_dir = -1

                # Wall of Flesh erupts from far-left monitor edge at t >= 2.45s!
                if t >= 2.45:
                    wof_visible = True
                    k = ease_out_cubic((t - 2.45) / 1.55)
                    wof_front_x = lerp(-240.0, 365.0, k)
                    if t >= 2.45 and not ev.get("wof_erupt"):
                        ev["wof_erupt"] = True
                        trigger_shake(0.45, 16.0)
                        spawn_burst(24.0, 540.0, 32, "blood")
                    # Chomp left-side desktop files!
                    if wof_front_x > 110.0 and files_alive[0]:
                        files_alive[0] = False
                        spawn_burst(86.0, 175.0, 22, "paper")
                        spawn_burst(86.0, 175.0, 16, "blood")
                    if wof_front_x > 130.0 and files_alive[1]:
                        files_alive[1] = False
                        spawn_burst(86.0, 315.0, 22, "paper")
                        spawn_burst(86.0, 315.0, 16, "blood")

            # ==================================================================
            # BLOCK 2 (4.5 - 11.0s): ② 窗内开枪撞左框弹回 -> ③ 跳上窗顶 -> ④ 窗顶扫射肉山
            # ==================================================================
            elif t < 11.0:
                wof_visible = True
                if t < 6.8:
                    block_label = "Block 2/6 · ② 窗内开枪子弹撞左窗框弹回"
                    subtitle = "子弹撞窗框出不去！"
                    wof_front_x = lerp(365.0, 415.0, (t - 4.5) / 2.3)
                    in_player_visible = True
                    in_player_x, in_player_y = 445.0, CLIENT_FLOOR_Y
                    in_player_dir = -1
                    in_player_gun_aim = -1
                    if t >= next_shot_t:
                        next_shot_t = t + 0.13
                        in_gun_flash = 0.055
                        bullets.append(Bullet(in_player_x - 38.0, in_player_y - 16.0, -1180.0, rng.uniform(-70.0, 70.0), 0.75, False, True))
                elif t < 7.4:
                    block_label = "Block 2/6 · ③ 主角砸穿标题栏跳上窗顶"
                    subtitle = "直接站窗口上面打！"
                    wof_front_x = 415.0
                    in_player_visible = False
                    rooftop_visible = True
                    k = (t - 6.8) / 0.60
                    rooftop_rel_x = lerp(420.0, 260.0, ease_out_cubic(k))
                    jump_arc = -math.sin(k * math.pi) * 120.0 + (1.0 - k) * 65.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0 + jump_arc
                    rooftop_dir = -1
                    if not ev.get("rooftop_smash"):
                        ev["rooftop_smash"] = True
                        spawn_burst(win_x + 380.0, win_y + 6.0, 30, "glass")
                        trigger_shake(0.18, 8.0)
                else:
                    block_label = "Block 2/6 · ④ 踩真实标题栏朝左扫射肉山"
                    subtitle = "直接站窗口上面打！"
                    wof_front_x = lerp(415.0, 480.0, (t - 7.4) / 3.6)
                    in_player_visible = False
                    rooftop_visible = True
                    # Walk briskly along the white title bar while rapid firing!
                    wt = t - 7.4
                    rooftop_rel_x = 260.0 - math.sin(wt * 1.45) * 115.0
                    rooftop_walk += dt * 11.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    if t >= next_shot_t:
                        next_shot_t = t + 0.12
                        rooftop_recoil = 6.0
                        rooftop_flash = 0.055
                        bullets.append(Bullet(rooftop_x - 42.0, rooftop_y - 2.0, -1620.0, rng.uniform(-75.0, 75.0), 1.4, False, False))

            # ==================================================================
            # BLOCK 3 (11.0 - 16.5s): ⑤ 肉山拽出真实 Windows 防火墙挡子弹
            # ==================================================================
            elif t < 16.5:
                block_label = "Block 3/6 · ⑤ 肉山拽出真防火墙窗口挡子弹"
                subtitle = "它拖出真防火墙挡子弹？！"
                wof_visible = True
                in_player_visible = False
                rooftop_visible = True
                fw_visible = True

                # Advance WoF to x=665 so Firewall (390px) sits cleanly between WoF & right Terraria window (1105..1905)!
                k_adv = ease_out_cubic((t - 11.0) / 1.2)
                wof_front_x = lerp(480.0, 665.0, k_adv)

                # Yank real Firewall window out in front of WoF at y=118..588 so it SQUARELY BLOCKS the rooftop gun line (y≈195)!
                k_fw = ease_out_cubic((t - 11.0) / 0.72)
                fw_target_x = wof_front_x + 26.0
                fw_x = lerp(-fw_w - 40.0, fw_target_x, k_fw) - fw_recoil
                fw_y = 118.0 + math.sin(t * 2.6) * 7.0
                fw_rot = 0.0

                # Align Terraria window neatly on the right (1105..1905)
                win_x = lerp(ORIG_WIN_X, 1105.0, ease_out_cubic((t - 11.0) / 0.8))
                rooftop_rel_x = 175.0 + math.sin((t - 11.0) * 1.9) * 48.0
                rooftop_walk += dt * 9.0
                rooftop_x = win_x + rooftop_rel_x
                rooftop_y = win_y - 34.0
                rooftop_dir = -1

                # Keep firing straight into the REAL Firewall window!
                if t >= 11.35 and t >= next_shot_t:
                    next_shot_t = t + 0.115
                    rooftop_recoil = 6.0
                    rooftop_flash = 0.055
                    bullets.append(Bullet(rooftop_x - 46.0, rooftop_y - 2.0, -1620.0, rng.uniform(-70.0, 140.0), 1.2, False, False))

            # ==================================================================
            # BLOCK 4 (16.5 - 24.0s): ⑥ 鼠标把窗口拖到左边绕后 -> ⑦ 肉山发怒把窗口甩回右边
            # ==================================================================
            elif t < 24.0:
                wof_visible = True
                in_player_visible = False
                rooftop_visible = True
                fw_visible = True

                # As player drags Terraria window left behind WoF, WoF advances to x=1095 (leaving 840px wide open left desktop!)
                if t < 17.2:
                    wof_front_x = 665.0
                elif t < 18.7:
                    wof_front_x = lerp(665.0, 1095.0, ease_in_out_cubic((t - 17.2) / 1.50))
                else:
                    wof_front_x = 1095.0

                if not fw_knocked:
                    fw_x = wof_front_x + 26.0
                    fw_y = 118.0 + math.sin(t * 2.2) * 5.0
                    fw_rot = 0.0
                else:
                    fw_vy += 980.0 * dt
                    fw_x += fw_vx * dt
                    fw_y += fw_vy * dt
                    fw_rot += 4.6 * dt
                    if fw_y > LOG_H + 500.0 or fw_x > LOG_W + 600.0 or fw_x < -800.0:
                        fw_visible = False

                if t < 17.2:
                    # Mouse swoops to Terraria title bar
                    block_label = "Block 4/6 · ⑥ 鼠标按住标题栏拖窗绕后"
                    subtitle = "把窗口拖到背后偷袭！"
                    win_x = 1105.0
                    k = ease_out_cubic((t - 16.5) / 0.70)
                    cursor_visible = True
                    cursor_x = lerp(1640.0, win_x + 410.0, k)
                    cursor_y = lerp(650.0, win_y + 18.0, k)
                    cursor_pressed = t >= 17.08
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                elif t < 18.7:
                    # Dragging the entire Terraria window (with rooftop player!) LEFT behind Wall of Flesh!
                    block_label = "Block 4/6 · ⑥ 把整个窗口拖到肉山屁股后面！"
                    subtitle = "把窗口拖到背后偷袭！"
                    k = ease_in_out_cubic((t - 17.2) / 1.50)
                    win_x = lerp(1105.0, 18.0, k)
                    win_y = ORIG_WIN_Y - math.sin(k * math.pi) * 135.0
                    cursor_visible = True
                    cursor_pressed = True
                    cursor_x = win_x + 410.0
                    cursor_y = win_y + 18.0
                    rooftop_rel_x = lerp(175.0, 620.0, k)
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1 if k < 0.55 else 1
                elif t < 20.55:
                    # Behind WoF! Rooftop player unloads yellow CRIT shots into WoF's exposed fleshy back (x=855)!
                    block_label = "Block 4/6 · ⑥ 窗顶主角调头狂扫肉山后背暴击！"
                    subtitle = "把窗口拖到背后偷袭！"
                    win_x, win_y = 18.0, ORIG_WIN_Y
                    cursor_visible = True
                    cursor_pressed = False
                    cursor_x = lerp(428.0, 520.0, clamp((t - 18.7) / 0.5))
                    cursor_y = lerp(win_y + 18.0, win_y - 45.0, clamp((t - 18.7) / 0.5))
                    rooftop_rel_x = 620.0 + math.sin((t - 18.7) * 2.5) * 45.0
                    rooftop_walk += dt * 10.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = 1
                    if t >= next_shot_t:
                        next_shot_t = t + 0.11
                        rooftop_recoil = 6.5
                        rooftop_flash = 0.055
                        bullets.append(Bullet(rooftop_x + 42.0, rooftop_y - 2.0, 1650.0, rng.uniform(-75.0, 75.0), 1.0, False, False))
                elif t < 21.15:
                    # Dramatic 0.6s beat: Eyes SNAP 180° backward glowing FURIOUS RED!
                    block_label = "Block 4/6 · ⑦ 肉山双眼 180° 倒转怒瞪！"
                    subtitle = "坏了！它发现我在后面了！"
                    win_x, win_y = 18.0, ORIG_WIN_Y
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = 1
                    eyes_look_backward = True
                    eye_rage = 1.0
                    if not ev.get("rage_glare"):
                        ev["rage_glare"] = True
                        trigger_shake(0.22, 9.0)
                elif t < 21.75:
                    # Pink Tongue shoots left and latches onto Terraria window!
                    block_label = "Block 4/6 · ⑦ 狂卷之舌套牢整个泰拉窗口！"
                    subtitle = "坏了！它把我甩回去了！"
                    win_x, win_y = 18.0, ORIG_WIN_Y
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = 1
                    eyes_look_backward = True
                    eye_rage = 1.0
                    k = ease_out_cubic((t - 21.15) / 0.50)
                    tongue_visible = True
                    tongue_tip = (lerp(wof_front_x - 35.0, win_x + win_w - 16.0, k), lerp(LOG_H * 0.5, win_y + win_h * 0.45, k))
                    if k >= 0.92 and not ev.get("tongue_latch"):
                        ev["tongue_latch"] = True
                        spawn_burst(win_x + win_w - 16.0, win_y + win_h * 0.45, 22, "blood")
                        trigger_shake(0.18, 9.0)
                elif t < 23.05:
                    # WHIP the entire Terraria window flying right back to the right edge + KNOCK AWAY Firewall window!
                    block_label = "Block 4/6 · ⑦ 狠狠把窗口甩回最右边（撞飞防火墙）！"
                    subtitle = "坏了！它把我甩回去了！"
                    k = ease_in_out_cubic((t - 21.75) / 1.15)
                    win_x = lerp(18.0, 1112.0, k)
                    win_y = ORIG_WIN_Y - math.sin(k * math.pi) * 160.0
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    eyes_look_backward = k < 0.42
                    eye_rage = 0.85
                    tongue_visible = k < 0.82
                    tongue_tip = (win_x + win_w * 0.35, win_y + win_h * 0.45)

                    if k >= 0.50 and not fw_knocked:
                        fw_knocked = True
                        fw_vx, fw_vy = 560.0, -580.0
                        spawn_burst(fw_x + fw_w * 0.5, fw_y + fw_h * 0.5, 36, "glass")
                        trigger_shake(0.26, 13.0)
                    if k >= 0.98 and not ev.get("whip_slam"):
                        ev["whip_slam"] = True
                        spawn_burst(LOG_W - 16.0, win_y + win_h * 0.5, 38, "glass")
                        trigger_shake(0.30, 15.0)
                else:
                    block_label = "Block 4/6 · ⑦ 窗口重砸贴死屏幕右边缘！"
                    subtitle = "坏了！它把我甩回去了！"
                    win_x, win_y = 1112.0, ORIG_WIN_Y
                    rooftop_x = win_x + rooftop_rel_x
                    rooftop_y = win_y - 34.0
                    rooftop_dir = -1
                    eye_rage = 0.7

            # ==================================================================
            # BLOCK 5 (24.0 - 34.5s): ⑧ 扣篮砸回窗内 + 横向挤压至最小宽度碾死并退场
            # ==================================================================
            elif t < 34.5:
                wof_visible = True
                if fw_visible and fw_knocked:
                    fw_vy += 980.0 * dt
                    fw_x += fw_vx * dt
                    fw_y += fw_vy * dt
                    fw_rot += 4.6 * dt
                    if fw_y > LOG_H + 500.0:
                        fw_visible = False

                win_x, win_y, win_w, win_h = 1112.0, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H

                if t < 26.0:
                    # 8a: Tongue grabs rooftop player -> hoists -> SLAM DUNKS through title bar -> slaps lid!
                    block_label = "Block 5/6 · ⑧ 触手凌空抓人“扣篮”砸回游戏窗！"
                    subtitle = "一把扣回窗口里！"
                    wof_front_x = lerp(1095.0, 1112.0, (t - 24.0) / 2.0)
                    dt_dunk = t - 24.0
                    start_p = (win_x + rooftop_rel_x, win_y - 34.0)
                    apex_p = (win_x + win_w * 0.5, win_y - 165.0)
                    inside_p = (win_x + win_w * 0.5, win_y + 85.0)

                    if dt_dunk < 0.45:
                        k = ease_out_cubic(dt_dunk / 0.45)
                        in_player_visible = False
                        rooftop_visible = True
                        rooftop_gun_visible = False
                        rooftop_x, rooftop_y = start_p
                        tongue_visible = True
                        tongue_tip = (lerp(wof_front_x - 20.0, start_p[0], k), lerp(LOG_H * 0.5, start_p[1], k))
                    elif dt_dunk < 1.05:
                        k = ease_out_cubic((dt_dunk - 0.45) / 0.60)
                        in_player_visible = False
                        rooftop_visible = True
                        rooftop_gun_visible = False
                        rooftop_x = lerp(start_p[0], apex_p[0], k)
                        rooftop_y = lerp(start_p[1], apex_p[1], k)
                        tongue_visible = True
                        tongue_tip = (rooftop_x, rooftop_y)
                    elif dt_dunk < 1.38:
                        k = ease_in_cubic((dt_dunk - 1.05) / 0.33)
                        in_player_visible = False
                        rooftop_visible = True
                        rooftop_gun_visible = False
                        rooftop_x = lerp(apex_p[0], inside_p[0], k)
                        rooftop_y = lerp(apex_p[1], inside_p[1], k)
                        tongue_visible = True
                        tongue_tip = (rooftop_x, rooftop_y)
                    else:
                        # Player crashed back INSIDE Terraria window + lid slap!
                        rooftop_visible = False
                        tongue_visible = False
                        in_player_visible = True
                        if not ev.get("dunk_return"):
                            ev["dunk_return"] = True
                            in_player_x, in_player_y = 400.0, 95.0
                            in_player_vy = 520.0
                            player_hp = 365
                            spawn_burst(win_x + win_w * 0.5, win_y + 12.0, 34, "glass")
                            add_popup(400.0, 110.0, "-35", (255, 85, 65), size=34, in_client=True)
                            trigger_shake(0.24, 12.0)
                        in_player_vy += 1200.0 * dt
                        in_player_y = min(CLIENT_FLOOR_Y, in_player_y + in_player_vy * dt)
                        in_player_dir = -1
                        # Lid-slap elastic dip of the whole window!
                        slap_k = clamp((dt_dunk - 1.38) / 0.42)
                        win_y = ORIG_WIN_Y + math.sin(slap_k * math.pi) * 26.0
                else:
                    # 8b: Horizontal squeeze to Windows native minimum width (200px) -> CRUSH KILL -> sweep right off screen!
                    block_label = "Block 5/6 · ⑧ 横向挤压至最小宽度直接碾死主角！"
                    subtitle = "别挤了要压扁了！！"
                    rooftop_visible = False
                    in_player_visible = not in_player_dead
                    in_player_dir = -1

                    crush_t = t - 26.0
                    # March WoF right steadily from 1112 -> 1712 (min width) -> 2400 (off screen right)
                    if crush_t < 5.2:
                        wof_front_x = lerp(1112.0, 1712.0, crush_t / 5.2)
                    else:
                        wof_front_x = 1712.0 + (crush_t - 5.2) * 440.0

                    anchor_right = 1912.0
                    if crush_t < 5.2:
                        if wof_front_x >= 1112.0:
                            desired_w = max(200.0, anchor_right - wof_front_x)
                            win_w = desired_w
                            win_x = anchor_right - win_w
                            # Keep player visually pinned inside the shrinking viewport center
                            in_player_x = 400.0
                            in_player_y = CLIENT_FLOOR_Y

                            ratio = win_w / ORIG_WIN_W
                            if ratio <= 0.68:
                                win_title = "泰拉瑞亚：别挤了！！"
                                if not ev.get("crush_1"):
                                    ev["crush_1"] = True
                                    player_hp = 300
                                    spawn_burst(win_x + 6.0, win_y + win_h * 0.5, 28, "glass")
                                    add_popup(400.0, CLIENT_FLOOR_Y - 50, "-65", (255, 95, 55), size=36, in_client=True)
                                    trigger_shake(0.22, 11.0)
                            if ratio <= 0.44:
                                win_title = "要扁了！！"
                                if not ev.get("crush_2"):
                                    ev["crush_2"] = True
                                    player_hp = 180
                                    spawn_burst(win_x + 6.0, win_y + win_h * 0.5, 34, "blood")
                                    add_popup(400.0, CLIENT_FLOOR_Y - 55, "-120", (255, 60, 45), size=40, in_client=True)
                                    trigger_shake(0.26, 15.0)
                    else:
                        # Hit Windows native min width -> CRUSH KILL!
                        if not ev.get("crush_kill"):
                            ev["crush_kill"] = True
                            in_player_dead = True
                            player_hp = 0
                            tombstones.append((400.0, CLIENT_FLOOR_Y))
                            spawn_burst(anchor_right - 100.0, win_y + win_h * 0.5, 85, "blood")
                            spawn_burst(anchor_right - 100.0, win_y + win_h * 0.5, 30, "glass")
                            add_chat("玩家 被血肉墙在屏幕边缘活活挤死了！", (255, 55, 55))
                            trigger_shake(0.40, 22.0)

                        # While WoF passes over the squished window, keep it squished; once WoF exits right -> spring restore!
                        if wof_front_x < LOG_W + 320.0:
                            win_w = 200.0
                            win_x = anchor_right - win_w
                            win_title = "要扁了！！"
                        else:
                            k_rest = ease_out_cubic((t - 33.4) / 0.85)
                            win_w = lerp(200.0, ORIG_WIN_W, k_rest)
                            win_x = lerp(anchor_right - 200.0, ORIG_WIN_X, k_rest)
                            win_title = "Terraria: tModLoader" if k_rest > 0.35 else "要扁了！！"

                    if wof_front_x > LOG_W + 460.0:
                        wof_visible = False

            # ==================================================================
            # BLOCK 6 (34.5 - 42.5s): ⑨ 主角复活撞见向导，向导反抓主角扔岩浆！
            # ==================================================================
            else:
                wof_visible = False
                rooftop_visible = False
                fw_visible = False
                win_x, win_y, win_w, win_h = ORIG_WIN_X, ORIG_WIN_Y, ORIG_WIN_W, ORIG_WIN_H
                win_title = "Terraria: tModLoader"

                # 168% mirror camera push-in onto the Terraria window!
                k_zoom = ease_out_cubic((t - 34.5) / 0.70)
                cam_zoom = lerp(1.0, 1.68, k_zoom)
                cam_cx = lerp(LOG_W * 0.5, ORIG_WIN_X + ORIG_WIN_W * 0.48, k_zoom)
                cam_cy = lerp(LOG_H * 0.5, ORIG_WIN_Y + ORIG_WIN_H * 0.56, k_zoom)

                rt = t - 34.5
                if rt < 0.75:
                    block_label = "Block 6/6 · ⑨ 主角在床边极速复活"
                    subtitle = "刚复活就撞见向导……"
                    if not ev.get("player_respawn"):
                        ev["player_respawn"] = True
                        in_player_dead = False
                        player_hp = 400
                        in_player_x, in_player_y = BED_X - 18.0, CLIENT_FLOOR_Y
                        in_player_rot = 0.0
                        spawn_burst(in_player_x, in_player_y - 18.0, 26, "cloud", in_client=True)
                    in_player_visible = True
                    in_player_dir = -1
                    in_player_respawn_flash = clamp(1.0 - rt / 0.45)
                    guide_state = "dead"
                elif rt < 2.25:
                    # Guide respawns right in front of player in white puff -> silent stare -> "刚刚谁扔的我？"
                    block_label = "Block 6/6 · ⑨ 白光刷出真向导：刚刚谁扔的我？"
                    subtitle = "刚复活就撞见向导……"
                    in_player_visible = True
                    in_player_dir = -1
                    guide_state = "revenge_stare"
                    guide_x, guide_y = BED_X - 120.0, CLIENT_FLOOR_Y
                    guide_dir = 1
                    guide_respawn_flash = clamp(1.0 - (rt - 0.75) / 0.45)
                    if not ev.get("guide_respawn"):
                        ev["guide_respawn"] = True
                        spawn_burst(guide_x, guide_y - 20.0, 28, "cloud", in_client=True)
                        add_chat("向导 Andrew 到达了！", (80, 180, 255))
                    if rt >= 1.05:
                        guide_speech = "刚刚谁扔的我？"
                elif rt < 3.05:
                    # Guide marches calmly up to the frozen player!
                    block_label = "Block 6/6 · ⑨ 向导逼近，镜像复刻开局姿势！"
                    subtitle = "向导：这次轮到你了！"
                    in_player_visible = True
                    in_player_dir = -1
                    guide_state = "revenge_walk"
                    k = clamp((rt - 2.25) / 0.80)
                    guide_x = lerp(BED_X - 120.0, BED_X - 48.0, k)
                    guide_y = CLIENT_FLOOR_Y
                    guide_dir = 1
                    guide_walk = (rt - 2.25) * 10.0
                    guide_speech = "刚刚谁扔的我？"
                elif rt < 5.55:
                    # Guide HOISTS player high in the air & walks calmly right to the edge of the lava pool!
                    block_label = "Block 6/6 · ⑨ 向导单手拎起主角扛到岩浆池边！"
                    subtitle = "向导：这次轮到你了！"
                    in_player_visible = True
                    in_player_hoisted = True
                    guide_state = "revenge_hoist"
                    ht = rt - 3.05
                    if not ev.get("revenge_grab"):
                        ev["revenge_grab"] = True
                        add_popup(in_player_x, in_player_y - 54, "？！", (255, 240, 120), size=34, in_client=True, life=0.45)
                    if ht < 1.95:
                        k = ease_in_out_cubic(ht / 1.95)
                        guide_x = lerp(BED_X - 48.0, LAVA_X2 + 34.0, k)
                        guide_walk = ht * 9.5
                    else:
                        # Cold 0.55s pause right at the lava edge!
                        guide_x = LAVA_X2 + 34.0
                        guide_walk = 0.0
                    guide_y = CLIENT_FLOOR_Y
                    guide_dir = -1
                    in_player_x = guide_x - 46.0
                    in_player_y = guide_y - 54.0
                    in_player_dir = 1
                    in_player_rot = math.sin(ht * 12.0) * 0.24
                    if ht >= 0.45:
                        player_speech = "别扔我!!"
                    if int(ht * 10) != int((ht - dt) * 10):
                        spawn_burst(in_player_x, in_player_y - 24, 2, "sweat", in_client=True)
                else:
                    # Guide YEETS player straight into the real Underworld lava!
                    block_label = "Block 6/6 · ⑨ 向导冷酷将主角甩进岩浆（闭环）！"
                    subtitle = "向导：这次轮到你了！"
                    guide_state = "revenge_done"
                    guide_x, guide_y = LAVA_X2 + 34.0, CLIENT_FLOOR_Y
                    guide_dir = -1
                    if not ev.get("revenge_throw"):
                        ev["revenge_throw"] = True
                        in_player_vx, in_player_vy = -245.0, -195.0
                        add_popup(in_player_x, in_player_y - 36, "啊啊啊——!!", (255, 95, 70), size=32, in_client=True, life=0.80)
                    if not in_player_dead:
                        in_player_visible = True
                        in_player_hoisted = True
                        in_player_vy += 680.0 * dt
                        in_player_x += in_player_vx * dt
                        in_player_y += in_player_vy * dt
                        in_player_rot -= 13.0 * dt
                        if in_player_y >= CLIENT_FLOOR_Y + 26.0:
                            in_player_dead = True
                            in_player_visible = False
                            player_hp = 0
                            tombstones.append((in_player_x, CLIENT_FLOOR_Y + 14.0))
                            spawn_burst(in_player_x, CLIENT_FLOOR_Y + 22.0, 56, "lava", in_client=True)
                            spawn_burst(in_player_x, CLIENT_FLOOR_Y + 12.0, 32, "blood", in_client=True)
                            add_chat("玩家 被向导扔进了岩浆！", (255, 65, 65))
                            trigger_shake(0.38, 16.0)
                    else:
                        in_player_visible = False

            # ==================================================================
            # Update Hungry Tentacles (2 tentacles physically grip Firewall window!)
            # ==================================================================
            if wof_visible:
                holding_fw = fw_visible and (not fw_knocked) and (11.0 <= t < 22.0)
                crushing_now = 26.0 <= t < 34.5
                for i in range(6):
                    base_y = LOG_H * hungry_y_frac[i]
                    if holding_fw and i in (2, 3):
                        gx = fw_x + 12.0
                        gy = fw_y + (72.0 if i == 2 else fw_h - 72.0)
                        tx, ty = gx, gy
                    elif crushing_now:
                        # During horizontal window squeeze, keep Hungry heads clamped behind/near the wall edge so window text stays crystal clear!
                        reach = 22.0 + math.sin(t * 4.0 + hungry_phase[i]) * 18.0
                        bob = math.cos(t * 3.0 + hungry_phase[i]) * 20.0
                        tx, ty = wof_front_x + reach, base_y + bob
                    else:
                        reach = 78.0 + math.sin(t * 3.4 + hungry_phase[i]) * 38.0
                        bob = math.cos(t * 2.6 + hungry_phase[i]) * 26.0
                        tx, ty = wof_front_x + reach, base_y + bob
                    k_h = min(1.0, dt * 13.0)
                    hungry_pos[i][0] += (tx - hungry_pos[i][0]) * k_h
                    hungry_pos[i][1] += (ty - hungry_pos[i][1]) * k_h

            # ==================================================================
            # Update Bullets (left-border bounce, Firewall shield deflect, WoF hits)
            # ==================================================================
            for i in range(len(bullets) - 1, -1, -1):
                b = bullets[i]
                b.x += b.vx * dt
                b.y += b.vy * dt
                b.life -= dt

                if b.in_client:
                    # Block 2a: bounce off real Terraria LEFT window border!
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
                    # Block 3: bounce off REAL Windows Defender Firewall window!
                    shield_active = fw_visible and (not fw_knocked) and (11.2 <= t < 16.6)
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
                        # Hit Wall of Flesh!
                        crit = (18.6 <= t <= 20.6) or (rng.random() < 0.25)
                        dmg = rng.randint(78, 99) if crit else rng.randint(36, 54)
                        spawn_burst(b.x, b.y, 14 if crit else 8, "blood", in_client=False)
                        add_popup(
                            b.x + rng.uniform(-16, 16),
                            b.y - 16,
                            f"{dmg}!" if crit else f"{dmg}",
                            (255, 225, 55) if crit else (255, 110, 50),
                            size=38 if crit else 30,
                            in_client=False,
                            life=0.65,
                        )
                        bullets.pop(i)
                        continue

                if b.life <= 0.0 or b.x < -120 or b.x > LOG_W + 120 or b.y < -120 or b.y > LOG_H + 120:
                    bullets.pop(i)

            # ==================================================================
            # Update Particles & Floating Damage Popups
            # ==================================================================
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

            # Capture frame snapshot on final substep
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
                    win_x=win_x,
                    win_y=win_y,
                    win_w=win_w,
                    win_h=win_h,
                    win_title=win_title,
                    player_hp=player_hp,
                    player_max_hp=player_max_hp,
                    chat_lines=list(chat_lines),
                    files_alive=(files_alive[0], files_alive[1]),
                    in_player_visible=in_player_visible,
                    in_player_x=in_player_x,
                    in_player_y=in_player_y,
                    in_player_dir=in_player_dir,
                    in_player_walk=in_player_walk,
                    in_player_holding_guide=in_player_holding_guide,
                    in_player_arm_rot=in_player_arm_rot,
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
                    eyes_look_backward=eyes_look_backward,
                    eye_rage=eye_rage,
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
                    fw_intercepts=fw_intercepts,
                    fw_shield_flash=fw_shield_flash,
                    fw_shield_pos=fw_shield_pos,
                    cursor_visible=cursor_visible,
                    cursor_x=cursor_x,
                    cursor_y=cursor_y,
                    cursor_pressed=cursor_pressed,
                    bullets=[(b.x, b.y, b.vx, b.vy, b.bounced, b.in_client) for b in bullets],
                    particles=[(p.x, p.y, (p.color[0], p.color[1], p.color[2], int(p.color[3] * clamp(p.life / p.max_life))), p.size, p.in_client) for p in particles],
                    popups=[(po.x, po.y, po.text, po.color, clamp(po.life / po.max_life), po.size, po.in_client) for po in popups],
                    block_label=block_label,
                    subtitle=subtitle,
                ))

    return states


# ==============================================================================
# High-Craft Pixel-Art Sprite & Win11 Asset Builder (initialized per worker)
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
    """Crisp bright royal-blue Win11 Bloom desktop wallpaper (computed via numpy)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h

    # Base bright royal-blue Win11 gradient
    r = 16.0 + 30.0 * (1.0 - ny) + 22.0 * nx
    g = 82.0 + 78.0 * (1.0 - ny) + 32.0 * (1.0 - abs(nx - 0.5) * 1.4)
    b = 185.0 + 62.0 * (1.0 - ny * 0.7)

    # Signature Win11 Bloom layered translucent curved petals around center-left
    petals = [
        (0.46, 0.54, 0.28, 0.24, -0.35, (60.0, 165.0, 255.0), 0.55),
        (0.55, 0.45, 0.24, 0.20, 0.42, (110.0, 208.0, 255.0), 0.50),
        (0.40, 0.46, 0.22, 0.17, 0.65, (32.0, 118.0, 238.0), 0.48),
        (0.50, 0.58, 0.20, 0.15, -0.18, (145, 224, 255), 0.42),
        (0.47, 0.50, 0.11, 0.09, 0.10, (14, 58, 152), 0.55),
    ]
    for cx, cy, rx, ry, ang, col, alpha in petals:
        dx = nx - cx
        dy = ny - cy
        ca, sa = math.cos(ang), math.sin(ang)
        ux = (dx * ca - dy * sa) / rx
        uy = (dx * sa + dy * ca) / ry
        d2 = ux * ux + uy * uy
        mask = np.exp(-d2 * 1.85) * alpha * (0.75 + 0.25 * np.sin(ux * 3.0 + uy * 2.0))
        r = r * (1.0 - mask) + col[0] * mask
        g = g * (1.0 - mask) + col[1] * mask
        b = b * (1.0 - mask) + col[2] * mask

    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
    img = Image.fromarray(rgb).convert("RGBA")
    return img


def make_underworld_bg(w: int = 800, h: int = 544) -> Image.Image:
    """Authentic Terraria Underworld stage: dark crimson caverns, obsidian towers, lava pool, respawn bed house."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ny = yy / h
    r = 22.0 + 42.0 * (ny ** 1.4)
    g = 8.0 + 12.0 * (ny ** 1.8)
    b = 18.0 + 16.0 * (1.0 - ny)
    # Warm glow over lava pool
    dist_lava = np.hypot((xx - 250.0) / 220.0, (yy - 430.0) / 140.0)
    glow = np.exp(-dist_lava * dist_lava * 1.35)
    r += glow * 95.0
    g += glow * 38.0
    b += glow * 6.0
    rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
    img = Image.fromarray(rgb).convert("RGBA")
    d = ImageDraw.Draw(img)

    # Distant background hell-brick ruined towers
    for tx, tw, th in [(45, 72, 230), (185, 58, 175), (340, 88, 255), (520, 68, 200), (690, 84, 240)]:
        top = h - 135 - th
        d.rectangle([tx, top, tx + tw, h - 100], fill=(38, 16, 26, 255), outline=(56, 24, 38, 255), width=2)
        for wy in range(top + 22, h - 150, 38):
            d.rectangle([tx + 14, wy, tx + 28, wy + 18], fill=(120, 36, 18, 255))
            d.rectangle([tx + tw - 28, wy, tx + tw - 14, wy + 18], fill=(120, 36, 18, 255))

    # Distant dripping lava falls
    for lx in (92, 310, 500):
        d.rectangle([lx, 110, lx + 8, h - 135], fill=(165, 52, 16, 165))
        d.rectangle([lx + 2, 110, lx + 5, h - 135], fill=(235, 120, 26, 175))

    # Ash / Obsidian brick ground with carved lava pit (LAVA_X1..LAVA_X2)
    fy = int(CLIENT_FLOOR_Y)
    # Left ledge
    d.rectangle([0, fy, int(LAVA_X1), h], fill=(44, 34, 46, 255))
    # Right ground
    d.rectangle([int(LAVA_X2), fy, w, h], fill=(44, 34, 46, 255))
    # Pit bottom under lava
    d.rectangle([int(LAVA_X1), fy + 68, int(LAVA_X2), h], fill=(38, 28, 40, 255))

    # Pixel brick grid on obsidian floor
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
                # Glowing hellstone vein!
                d.rectangle([bx + 5, by + 4, bx + 15, by + 9], fill=(235, 88, 24, 255))

    # Top obsidian brick bridge trim
    for bx in range(0, int(LAVA_X1), 16):
        d.rectangle([bx, fy, bx + 15, fy + 10], fill=(74, 58, 86, 255), outline=(28, 20, 34, 255))
    for bx in range(int(LAVA_X2), w, 16):
        d.rectangle([bx, fy, bx + 15, fy + 10], fill=(74, 58, 86, 255), outline=(28, 20, 34, 255))

    # Cozy wooden open-door respawn house with Terraria Bed on the right! (x=570..740)
    hx1, hy1, hx2, hy2 = 570, fy - 118, 742, fy
    # Plank backwall
    d.rectangle([hx1 + 8, hy1 + 8, hx2 - 8, hy2], fill=(78, 50, 34, 235))
    for py in range(hy1 + 12, hy2, 14):
        d.line([(hx1 + 8, py), (hx2 - 8, py)], fill=(58, 36, 24, 235), width=2)
    # Wooden roof & right wall (left side has open door for 1s instant exit!)
    d.rectangle([hx1, hy1, hx2, hy1 + 12], fill=(128, 84, 48, 255), outline=(42, 24, 14, 255), width=2)
    d.rectangle([hx2 - 12, hy1, hx2, hy2], fill=(128, 84, 48, 255), outline=(42, 24, 14, 255), width=2)
    # Top frame above open left doorway
    d.rectangle([hx1, hy1, hx1 + 12, hy1 + 42], fill=(128, 84, 48, 255), outline=(42, 24, 14, 255), width=2)
    # Warm Torch inside house
    d.rectangle([hx1 + 36, hy1 + 34, hx1 + 42, hy1 + 52], fill=(138, 88, 42, 255))
    d.ellipse([hx1 + 31, hy1 + 20, hx1 + 47, hy1 + 38], fill=(255, 195, 65, 255))
    # Red Terraria Bed!
    bx1, by1 = int(BED_X) - 24, fy - 24
    d.rectangle([bx1, by1 + 8, bx1 + 66, fy], fill=(124, 78, 42, 255), outline=(34, 20, 10, 255), width=2)
    d.rectangle([bx1 + 4, by1 + 2, bx1 + 46, by1 + 14], fill=(205, 42, 52, 255), outline=(72, 16, 22, 255), width=2)
    d.rectangle([bx1 + 46, by1, bx1 + 62, by1 + 12], fill=(242, 242, 248, 255), outline=(90, 90, 105, 255), width=2)

    return img


def pixel_grid_to_image(grid: List[str], palette: Dict[str, Tuple[int, int, int, int]], scale: int = 3) -> Image.Image:
    h = len(grid)
    w = len(grid[0])
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = im.load()
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in palette:
                px[x, y] = palette[ch]
    if scale > 1:
        im = im.resize((w * scale, h * scale), Image.NEAREST)
    return im


def make_player_sprites() -> Dict[str, object]:
    """Crisp Terraria pixel-art player (cobalt/shadow armor, 4-frame walk, Minishark, hoisted pose)."""
    pal = {
        "K": (20, 18, 26, 255),       # black pixel outline
        "H": (44, 34, 62, 255),       # dark spiky hair
        "h": (74, 56, 108, 255),      # hair highlight
        "S": (244, 182, 138, 255),    # skin
        "s": (206, 136, 98, 255),     # skin shadow
        "W": (255, 255, 255, 255),    # eye white
        "E": (32, 128, 225, 255),     # eye pupil
        "A": (56, 96, 186, 255),      # cobalt armor mid
        "a": (96, 158, 242, 255),     # armor highlight
        "d": (34, 56, 124, 255),      # armor dark
        "G": (242, 200, 62, 255),     # gold trim belt
        "P": (52, 66, 118, 255),      # greaves
        "B": (40, 34, 48, 255),       # boots
    }
    base_top = [
        "....KKKKKK......",
        "...KHHhhHHK.....",
        "..KHHhhhhHHK....",
        "..KHSSSSSSHK....",
        "..KSSWESSWEK....",
        "..KSSSSsSSSK....",
        "...KSSSSSSK.....",
        "...KaaaaaaK.....",
        "..KAAaAAaAAK....",
        "..KAdAAAAdAK....",
        "..KAdAAAAdAK....",
        "...KGGaaGGK.....",
        "...KdPPPPdK.....",
    ]
    legs_frames = [
        [  # idle
            "...KPPKKPPK.....",
            "...KPPKKPPK.....",
            "...KBBKKBBK.....",
            "...KKKKKKK......",
        ],
        [  # walk 1
            "..KPPK..KPPK....",
            ".KPPK....KPPK...",
            ".KBBK....KBBK...",
            ".KKKK....KKKK...",
        ],
        [  # walk 2
            "...KPPKKPPK.....",
            "...KPK..KPK.....",
            "...KBK..KBK.....",
            "...KKK..KKK.....",
        ],
        [  # walk 3
            "..KPPK..KPPK....",
            "..KBBK...KPPK...",
            "..KKKK...KBBK...",
            ".........KKKK...",
        ],
    ]
    walk = [pixel_grid_to_image(base_top + lf, pal, scale=4) for lf in legs_frames]

    # Hoisted kicking player (when Guide grabs player in Block 6!)
    hoist_grid = base_top[:7] + [
        ".KKKaaaaaaKKK...",
        "KSSAAaAAaAASSK..",
        "KKKAdAAAAdAKKK..",
        "...KGGaaGGK.....",
        "..KPPK..KPPK....",
        ".KBBK....KPPK...",
        ".KKKK....KBBK...",
        ".........KKKK...",
        "................",
        "................",
    ]
    hoist = pixel_grid_to_image(hoist_grid, pal, scale=4)

    # Minishark (facing RIGHT)
    gun_pal = {
        "K": (16, 18, 24, 255),
        "M": (56, 64, 78, 255),
        "L": (98, 112, 134, 255),
        "D": (36, 40, 50, 255),
        "Y": (250, 215, 65, 255),
        "R": (220, 62, 56, 255),
    }
    gun_grid = [
        "........KKK............",
        ".......KLMK............",
        "..KKKKKKKKKKKKKKKKKKK..",
        ".KLLLLLLLLLLLLMMMMMMMK.",
        "KMMLLMMLMYMMMMDDDDDDDMK",
        "KDDDDDDDDDDDDDMMMMMMMK.",
        ".KKKKKKMMKKKKKKKKKKKK..",
        ".....KDMK..KDMK........",
        ".....KKKK..KKKK........",
    ]
    minishark = pixel_grid_to_image(gun_grid, gun_pal, scale=4)
    return {"walk": walk, "hoist": hoist, "minishark": minishark}


def make_guide_sprites() -> Dict[str, object]:
    """Standing/walking Guide matching exact colors of GuideCollarStruggle.png + loaded real struggle sheets."""
    pal = {
        "K": (22, 16, 14, 255),
        "H": (146, 84, 28, 255),      # chestnut hair
        "h": (196, 128, 52, 255),     # hair highlight
        "S": (244, 152, 108, 255),    # skin
        "W": (255, 255, 255, 255),
        "E": (28, 22, 18, 255),
        "T": (156, 152, 124, 255),    # olive-tan tunic
        "t": (184, 180, 150, 255),    # tunic highlight
        "d": (118, 114, 92, 255),     # tunic shadow
        "P": (82, 116, 168, 255),     # blue jeans
        "B": (66, 56, 48, 255),       # boots
    }
    top = [
        "...KKKKKKK......",
        "..KHHhhHHHK.....",
        ".KHHhhhhHHHK....",
        "..KSSSSSSSK.....",
        "..KSWESSWEK.....",
        "..KSSSSSSSK.....",
        "...KSSSSSK......",
        "...KtttttK......",
        "..KTTtTTtTK.....",
        "..KdTTTTTdK.....",
        "..KdTTTTTdK.....",
        "...KddTTddK.....",
        "...KPPPPPPK.....",
    ]
    legs = [
        ["...KPPKKPPK.....", "...KPPKKPPK.....", "...KBBKKBBK.....", "...KKKKKKK......"],
        ["..KPPK..KPPK....", ".KPPK....KPPK...", ".KBBK....KBBK...", ".KKKK....KKKK..."],
        ["...KPPKKPPK.....", "...KPK..KPK.....", "...KBK..KBK.....", "...KKK..KKK....."],
        ["..KPPK..KPPK....", "..KBBK...KPPK...", "..KKKK...KBBK...", ".........KKKK..."],
    ]
    walk = [pixel_grid_to_image(top + lf, pal, scale=4) for lf in legs]

    # Load REAL repo GuideCollarStruggle.png (6 frames of 48x56) & GuidePanicBubble.png (4 frames of 80x64)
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

    # Pixel Tombstone sprite
    tomb_pal = {
        "K": (24, 24, 28, 255),
        "G": (152, 158, 168, 255),
        "L": (198, 204, 214, 255),
        "D": (104, 108, 118, 255),
    }
    tomb_grid = [
        "...KKKKKK...",
        "..KLLLLLLK..",
        ".KLLGGGGDDK.",
        ".KLGKKKKGDK.",
        ".KLGGGGGDDK.",
        ".KLGKKKKGDK.",
        ".KLGGGGGDDK.",
        ".KLGGGGGDDK.",
        "KDDDDDDDDDDK",
        "KKKKKKKKKKKK",
    ]
    tomb = pixel_grid_to_image(tomb_grid, tomb_pal, scale=3)
    return {"walk": walk, "struggle": struggle_frames, "bubble": bubble_frames, "tomb": tomb}


def make_wof_sprites() -> Dict[str, object]:
    """Authentic Terraria pixel-art Wall of Flesh: ~250px thick organic flesh wall slab, giant mouth, eyes, Hungry heads."""
    # 1. Freestanding thick vertical Wall of Flesh slab (88x180 pixel art -> scaled 3x = 264x540)
    #    Has organic jagged dark-fleshy back edge on the left AND tooth/bone-nodule front edge on the right!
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
                # Darker bruised muscular back edge (clearly readable when player shoots WoF from behind!)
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

    # 2. Giant Wall of Flesh Mouth (2 frames: wide open + chomping)
    mpal = {
        "K": (36, 6, 14, 255),
        "R": (162, 34, 54, 255),
        "L": (212, 68, 88, 255),
        "D": (98, 16, 30, 255),
        "V": (28, 4, 10, 255),
        "T": (244, 232, 204, 255),
        "t": (198, 178, 148, 255),
    }
    mouth_open = [
        "....KKKKKKKKKKK.....",
        "..KKLLLLLLLLLLKK....",
        ".KLLRRRRRRRRRRLLK...",
        ".KLRRKKKKKKKKKRLK...",
        "KLRRKKTTVVVTTKKRLK..",
        "KDRRKTtVVVVVtTKRLK..",
        "KDRRKVVVVVVVVVKRLK..",
        "KDRRKVVVVVVVVVKRLK..",
        "KDRRKtVVVVVVVtKRLK..",
        "KDRRKTTVVVVVTTKRLK..",
        "KLRRKKTTVVVTTKKRLK..",
        ".KLRRKKKKKKKKKRLK...",
        ".KLLRRRRRRRRRRLLK...",
        "..KKDDDDDDDDDDKK....",
        "....KKKKKKKKKKK.....",
    ]
    mouth_chomp = [
        "....................",
        "...KKKKKKKKKKKK.....",
        "..KLLLLLLLLLLLLK....",
        ".KLRRRRRRRRRRRRLK...",
        "KLRRKKKKKKKKKKKRLK..",
        "KDRRKTtTTtTTtTKRLK..",
        "KDRRKVVVVVVVVVKRLK..",
        "KDRRKtTTtTTtTTKRLK..",
        "KLRRKKKKKKKKKKKRLK..",
        ".KLRRRRRRRRRRRRLK...",
        "..KDDDDDDDDDDDDK....",
        "...KKKKKKKKKKKK.....",
        "....................",
        "....................",
        "....................",
    ]
    mouths = [
        pixel_grid_to_image(mouth_open, mpal, scale=9),
        pixel_grid_to_image(mouth_chomp, mpal, scale=9),
    ]

    # 3. Giant Wall of Flesh Eye (base facing RIGHT, rotated dynamically to track player or snap 180° red!)
    epal = {
        "K": (38, 6, 14, 255),
        "R": (164, 34, 54, 255),
        "L": (214, 72, 92, 255),
        "W": (244, 236, 214, 255),
        "w": (216, 198, 178, 255),
        "V": (210, 56, 72, 255),
        "I": (195, 22, 42, 255),
        "P": (20, 6, 12, 255),
    }
    eye_grid = [
        "....KKKKKKKK....",
        "..KKLLRRRRLLKK..",
        ".KLRRWWWWWWKRLK.",
        ".KRWWVWWWWWWKRK.",
        "KRWWWWWWWWIIWKRK",
        "KRWWVWWWWIPPWKRK",
        "KRWWWWWWWIPPWKRK",
        "KRWWwWWWWWPWWKRK",
        ".KRwWWVWWWWWKRK.",
        ".KLRRwwwwwwKRLK.",
        "..KKRRRRRRRRKK..",
        "....KKKKKKKK....",
    ]
    eye_normal = pixel_grid_to_image(eye_grid, epal, scale=8)

    epal_rage = dict(epal)
    epal_rage["W"] = (255, 196, 184, 255)
    epal_rage["w"] = (242, 132, 132, 255)
    epal_rage["I"] = (255, 24, 36, 255)
    eye_rage = pixel_grid_to_image(eye_grid, epal_rage, scale=8)

    # 4. Chomping Hungry head (facing RIGHT)
    hpal = {
        "K": (34, 6, 12, 255),
        "R": (172, 34, 54, 255),
        "L": (218, 72, 92, 255),
        "T": (248, 236, 212, 255),
        "V": (28, 4, 10, 255),
    }
    hungry_grid = [
        "..KKKKKKK...",
        ".KLLRRRRKK..",
        "KLRRRRRRTTK.",
        "KRRRRRVVVK..",
        "KRRRRRVVVK..",
        "KLRRRRRRTTK.",
        ".KLLRRRRKK..",
        "..KKKKKKK...",
    ]
    hungry = pixel_grid_to_image(hungry_grid, hpal, scale=6)

    return {"wall": wall_scaled, "mouths": mouths, "eye": eye_normal, "eye_rage": eye_rage, "hungry": hungry}


def make_firewall_window_image(w: int = 390, h: int = 470) -> Image.Image:
    """Authentic Win11 'Windows Defender 防火墙' Control Panel window graphic."""
    img = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")
    f_title = load_font(15)
    f_sub = load_font(12)
    f_head = load_font(19)
    f_body = load_font(14)

    # Win11 white title bar
    d.rectangle([0, 0, w, 32], fill=(243, 246, 250, 255))
    d.line([(0, 32), (w, 32)], fill=(216, 222, 230, 255), width=1)
    d.polygon([(15, 8), (22, 11), (21, 20), (15, 24), (9, 20), (8, 11)], fill=(0, 120, 215, 255))
    d.text((30, 8), "Windows Defender 防火墙", font=f_title, fill=(24, 28, 34, 255))
    d.line([(w - 84, 17), (w - 74, 17)], fill=(60, 65, 72, 255), width=2)
    d.rectangle([w - 58, 11, w - 48, 21], outline=(60, 65, 72, 255), width=2)
    d.line([(w - 28, 11), (w - 18, 21)], fill=(60, 65, 72, 255), width=2)
    d.line([(w - 18, 11), (w - 28, 21)], fill=(60, 65, 72, 255), width=2)

    # Control Panel address bar
    d.rectangle([8, 40, w - 8, 63], fill=(250, 251, 253, 255), outline=(210, 216, 226, 255), width=1)
    d.text((14, 45), "控制面板 > 系统和安全 > Windows Defender 防火墙", font=f_sub, fill=(62, 72, 86, 255))

    # Left sidebar
    d.rectangle([0, 70, 112, h], fill=(244, 248, 253, 255))
    d.line([(112, 70), (112, h)], fill=(220, 228, 238, 255), width=1)
    links = ["控制面板主页", "允许应用通过", "更改通知设置", "启用或关闭", "还原默认值", "高级设置"]
    for idx, lk in enumerate(links):
        d.text((10, 84 + idx * 32), lk, font=f_sub, fill=(0, 92, 186, 255))

    # Main Control Panel Blue Header + Big Shield!
    d.rectangle([120, 78, w - 10, 134], fill=(0, 103, 192, 255))
    d.text((132, 95), "Windows Defender 防火墙", font=f_head, fill=(255, 255, 255, 255))

    # Giant recognizable Blue+Green Security Shield
    cx, cy = 250, 218
    pts = [(cx, cy - 58), (cx + 50, cy - 38), (cx + 42, cy + 18), (cx, cy + 58), (cx - 42, cy + 18), (cx - 50, cy - 38)]
    d.polygon(pts, fill=(0, 120, 215, 255))
    pts_r = [(cx, cy - 58), (cx + 50, cy - 38), (cx + 42, cy + 18), (cx, cy + 58)]
    d.polygon(pts_r, fill=(16, 146, 68, 255))
    d.polygon(pts, outline=(0, 72, 142, 255), width=4)
    d.line([(cx - 18, cy + 2), (cx - 4, cy + 18), (cx + 24, cy - 14)], fill=(255, 255, 255, 255), width=6)

    # Two green status cards ("专用网络" / "公用网络")
    for idx, (title, status) in enumerate([("专用网络", "已连接 · 已启用保护"), ("来宾或公用网络", "已连接 · 阻止传入连接")]):
        cy_card = 298 + idx * 76
        d.rectangle([122, cy_card, w - 12, cy_card + 64], fill=(238, 249, 241, 255), outline=(146, 210, 166, 255), width=2)
        d.ellipse([132, cy_card + 16, 162, cy_card + 46], fill=(16, 146, 68, 255))
        d.line([(139, cy_card + 31), (145, cy_card + 38), (156, cy_card + 24)], fill=(255, 255, 255, 255), width=3)
        d.text((172, cy_card + 11), title, font=f_body, fill=(18, 86, 40, 255))
        d.text((172, cy_card + 35), status, font=f_sub, fill=(46, 78, 56, 255))

    # Outer Win11 crisp window border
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
# Frame Renderer (Logical 1920x1080 -> Camera Crop -> 1280x720 RGB bytes)
# ==============================================================================

def paste_centered(dst: Image.Image, src: Image.Image, cx: float, cy: float, flip_x: bool = False, rot_deg: float = 0.0):
    im = src.transpose(Image.FLIP_LEFT_RIGHT) if flip_x else src
    if abs(rot_deg) > 0.5:
        im = im.rotate(-rot_deg, resample=Image.NEAREST, expand=True)
    x = int(round(cx - im.width * 0.5))
    y = int(round(cy - im.height * 0.5))
    dst.alpha_composite(im, (x, y)) if (0 <= x and 0 <= y and x + im.width <= dst.width and y + im.height <= dst.height) else dst.paste(im, (x, y), im)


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


def draw_mouse_cursor(d: ImageDraw.ImageDraw, x: float, y: float, pressed: bool):
    if pressed:
        d.ellipse([x - 18, y - 18, x + 18, y + 18], outline=(255, 235, 95, 220), width=4)
    # Classic crisp pure-white Windows arrow cursor with black border
    pts = [
        (x, y),
        (x, y + 36),
        (x + 9, y + 28),
        (x + 15, y + 40),
        (x + 21, y + 37),
        (x + 15, y + 25),
        (x + 26, y + 25),
    ]
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(14, 14, 18, 255), width=3)


def render_terraria_window(st: FrameState) -> Image.Image:
    """Renders the authentic Win11 Terraria window (titlebar + clipped Underworld stage)."""
    ww = max(120, int(round(st.win_w)))
    wh = max(120, int(round(st.win_h)))
    win = Image.new("RGBA", (ww, wh), (242, 245, 250, 255))
    wd = ImageDraw.Draw(win, "RGBA")

    # 1. Build full 800x544 Underworld client viewport then center-crop to current squeezed width!
    client_h = int(ORIG_WIN_H - TITLE_BAR_H)
    client = _ASSETS["underworld"].copy()
    cd = ImageDraw.Draw(client, "RGBA")

    # Animated bubbling glowing lava pool!
    fy = int(CLIENT_FLOOR_Y)
    cd.rectangle([int(LAVA_X1), fy + 16, int(LAVA_X2), fy + 70], fill=(238, 76, 12, 255))
    for lx in range(int(LAVA_X1), int(LAVA_X2), 14):
        wave_y = fy + 15 + math.sin(st.t * 4.5 + lx * 0.08) * 3.0
        cd.rectangle([lx, int(wave_y), lx + 14, int(wave_y) + 8], fill=(255, 198, 42, 255))
        if (lx // 14 + int(st.t * 4)) % 5 == 0:
            cd.ellipse([lx + 2, int(wave_y) - 6, lx + 10, int(wave_y) + 2], fill=(255, 238, 125, 255))

    # Tombstones inside Underworld
    tomb_im = _ASSETS["guide"]["tomb"]
    for tx, ty in st.tombstones:
        paste_centered(client, tomb_im, tx, ty - 14.0)

    # Guide inside window
    g_assets = _ASSETS["guide"]
    p_assets = _ASSETS["player"]
    if st.guide_state in ("stand", "revenge_stare", "revenge_walk", "revenge_hoist", "revenge_done"):
        g_idx = int(st.guide_walk) % 4 if st.guide_state in ("revenge_walk", "revenge_hoist") else 0
        g_im = g_assets["walk"][g_idx]
        paste_centered(client, g_im, st.guide_x, st.guide_y - 33.0, flip_x=(st.guide_dir < 0))
        if st.guide_state == "revenge_hoist":
            # Outstretched hoisting arm gripping player!
            arm_x1, arm_y1 = st.guide_x + st.guide_dir * 8, st.guide_y - 38
            arm_x2, arm_y2 = st.in_player_x + 6, st.in_player_y + 2
            cd.line([(arm_x1, arm_y1), (arm_x2, arm_y2)], fill=(156, 152, 124, 255), width=10)
            cd.ellipse([arm_x2 - 6, arm_y2 - 6, arm_x2 + 6, arm_y2 + 6], fill=(244, 152, 108, 255), outline=(22, 16, 14, 255), width=2)
        if st.guide_respawn_flash > 0.05:
            r = 52.0 * st.guide_respawn_flash
            cd.ellipse([st.guide_x - r, st.guide_y - 33 - r, st.guide_x + r, st.guide_y - 33 + r], fill=(255, 255, 255, int(190 * st.guide_respawn_flash)))

    # Player inside window
    if st.in_player_visible:
        if st.in_player_hoisted:
            p_im = p_assets["hoist"]
            paste_centered(client, p_im, st.in_player_x, st.in_player_y - 26.0, flip_x=(st.in_player_dir < 0), rot_deg=math.degrees(st.in_player_rot))
        else:
            p_idx = int(st.in_player_walk) % 4 if st.in_player_walk > 0.1 else 0
            p_im = p_assets["walk"][p_idx]
            paste_centered(client, p_im, st.in_player_x, st.in_player_y - 33.0, flip_x=(st.in_player_dir < 0))

            if st.in_player_holding_guide:
                # Raised outstretched arm grabbing real Guide's shirt collar!
                ax1, ay1 = st.in_player_x + st.in_player_dir * 8, st.in_player_y - 38
                ax2, ay2 = st.guide_x + 12, st.guide_y + 4
                cd.line([(ax1, ay1), (ax2, ay2)], fill=(56, 96, 186, 255), width=10)
                cd.ellipse([ax2 - 6, ay2 - 6, ax2 + 6, ay2 + 6], fill=(244, 182, 138, 255), outline=(20, 18, 26, 255), width=2)
            elif st.in_player_gun_aim != 0:
                gun_im = p_assets["minishark"]
                gx = st.in_player_x + st.in_player_gun_aim * 30.0
                gy = st.in_player_y - 26.0
                paste_centered(client, gun_im, gx, gy, flip_x=(st.in_player_gun_aim < 0))
                if st.in_player_gun_flash > 0.0:
                    mx = gx + st.in_player_gun_aim * 44.0
                    cd.ellipse([mx - 14, gy - 14, mx + 14, gy + 14], fill=(255, 175, 45, 235))
                    cd.ellipse([mx - 7, gy - 7, mx + 7, gy + 7], fill=(255, 250, 210, 255))

        if st.in_player_respawn_flash > 0.05:
            r = 52.0 * st.in_player_respawn_flash
            cd.ellipse([st.in_player_x - r, st.in_player_y - 33 - r, st.in_player_x + r, st.in_player_y - 33 + r], fill=(255, 255, 255, int(190 * st.in_player_respawn_flash)))

    # Real repo GuideCollarStruggle.png + GuidePanicBubble.png while held or thrown!
    if st.guide_state in ("held", "thrown") and g_assets["struggle"]:
        fr = g_assets["struggle"][st.guide_struggle_frame % len(g_assets["struggle"])]
        # Native sprite faces left; when player faces left (-1) Guide faces right -> flip_x=True
        paste_centered(client, fr, st.guide_x, st.guide_y - 12.0, flip_x=(st.guide_dir > 0), rot_deg=math.degrees(st.guide_rot))
        if st.guide_state == "held" and g_assets["bubble"]:
            bfr = g_assets["bubble"][st.guide_bubble_frame % len(g_assets["bubble"])]
            paste_centered(client, bfr, st.guide_x - 42.0, st.guide_y - 78.0)

    # Speech bubbles in Block 6
    if st.guide_speech:
        draw_speech_bubble(cd, st.guide_x, st.guide_y - 54.0, st.guide_speech, bg=(255, 252, 224, 250), fg=(32, 22, 16, 255), font_size=21)
    if st.player_speech:
        draw_speech_bubble(cd, st.in_player_x, st.in_player_y - 48.0, st.player_speech, bg=(255, 236, 215, 250), fg=(195, 28, 22, 255), font_size=19)

    # In-client Meteor Shot bullets
    for bx, by, bvx, bvy, bounced, in_c in st.bullets:
        if not in_c:
            continue
        spd = max(1.0, math.hypot(bvx, bvy))
        tx, ty = bx - (bvx / spd) * 28.0, by - (bvy / spd) * 28.0
        cd.line([(tx, ty), (bx, by)], fill=(255, 115, 25, 255), width=6)
        cd.line([(tx * 0.4 + bx * 0.6, ty * 0.4 + by * 0.6), (bx, by)], fill=(255, 248, 175, 255), width=3)

    # In-client particles
    for px, py, col, sz, in_c in st.particles:
        if not in_c:
            continue
        r = sz * 0.5
        cd.rectangle([px - r, py - r, px + r, py + r], fill=col)

    # In-client combat text popups
    for px, py, txt, col, alpha, sz, in_c in st.popups:
        if not in_c:
            continue
        f = load_font(sz)
        a = int(255 * alpha)
        cd.text((px - 22, py), txt, font=f, fill=(col[0], col[1], col[2], a), stroke_width=2, stroke_fill=(15, 10, 14, a))

    # Center-crop client horizontally to match squeezed window width (so player stays visibly squeezed!)
    crop_w = min(client.width, ww - 4)
    crop_x = max(0, (client.width - crop_w) // 2)
    cropped = client.crop((crop_x, 0, crop_x + crop_w, min(client.height, wh - int(TITLE_BAR_H) - 2)))

    # Minimal authentic Terraria HUD drawn onto cropped viewport (so hearts & chat stay visible even while squeezed!)
    hd = ImageDraw.Draw(cropped, "RGBA")
    # Hotbar slots (top-left, compact)
    if crop_w >= 340:
        for slot in range(5):
            sx = 10 + slot * 34
            bg = (230, 198, 62, 220) if slot == 0 else (48, 62, 128, 195)
            hd.rounded_rectangle([sx, 8, sx + 30, 38], radius=4, fill=bg, outline=(180, 200, 245, 220), width=2)
        # Tiny Minishark icon in slot 1
        hd.rectangle([14, 19, 36, 27], fill=(42, 48, 60, 255))
        hd.rectangle([18, 16, 26, 20], fill=(78, 88, 106, 255))

    # Red Hearts (top-right)
    num_hearts = min(10, max(3, (crop_w - 20) // 22))
    hp_frac = clamp(st.player_hp / max(1, st.player_max_hp))
    filled_hearts = int(math.ceil(hp_frac * num_hearts))
    for i in range(num_hearts):
        hx = crop_w - 22 - i * 20
        hy = 12
        col = (228, 36, 52, 255) if (num_hearts - 1 - i) < filled_hearts else (62, 28, 38, 190)
        hd.ellipse([hx, hy, hx + 9, hy + 9], fill=col)
        hd.ellipse([hx + 7, hy, hx + 16, hy + 9], fill=col)
        hd.polygon([(hx, hy + 5), (hx + 16, hy + 5), (hx + 8, hy + 16)], fill=col)

    # Terraria Bottom-Left Chat Log
    f_chat = load_font(15 if crop_w >= 400 else 12)
    for idx, (msg, col) in enumerate(st.chat_lines):
        cy = cropped.height - 26 - (len(st.chat_lines) - 1 - idx) * 21
        hd.text((10, cy), msg, font=f_chat, fill=col + (255,), stroke_width=2, stroke_fill=(12, 8, 14, 240))

    # Paste client inside Win11 window frame
    win.paste(cropped, (2, int(TITLE_BAR_H)))

    # 2. Crisp Win11 white titlebar (shows dynamic title mutations: "别挤了！！" -> "要扁了！！")
    is_panic_title = ("挤" in st.win_title or "扁" in st.win_title)
    tb_bg = (255, 232, 224, 255) if is_panic_title else (246, 248, 252, 255)
    wd.rectangle([0, 0, ww, int(TITLE_BAR_H)], fill=tb_bg)
    wd.line([(0, int(TITLE_BAR_H) - 1), (ww, int(TITLE_BAR_H) - 1)], fill=(208, 214, 224, 255), width=1)
    # Green Terraria tree icon
    wd.rectangle([12, 18, 18, 27], fill=(122, 74, 42, 255))
    wd.ellipse([8, 8, 22, 20], fill=(42, 168, 64, 255), outline=(22, 96, 36, 255))
    f_tb = load_font(19 if is_panic_title else 16)
    title_col = (218, 18, 24, 255) if is_panic_title else (24, 28, 34, 255)
    wd.text((28, 7 if is_panic_title else 9), st.win_title, font=f_tb, fill=title_col)

    if ww >= 195:
        wd.line([(ww - 84, 19), (ww - 74, 19)], fill=(56, 60, 68, 255), width=2)
        wd.rectangle([ww - 56, 13, ww - 45, 23], outline=(56, 60, 68, 255), width=2)
    wd.line([(ww - 26, 13), (ww - 16, 23)], fill=(56, 60, 68, 255), width=2)
    wd.line([(ww - 16, 13), (ww - 26, 23)], fill=(56, 60, 68, 255), width=2)

    # Outer Win11 window border
    wd.rectangle([0, 0, ww - 1, wh - 1], outline=(76, 92, 118, 255), width=2)
    return win


def draw_win11_desktop_icons(d: ImageDraw.ImageDraw, files_alive: Tuple[bool, bool]):
    f = load_font(16)
    # File 1: 高数作业.txt
    if files_alive[0]:
        x, y = 58, 135
        d.rectangle([x, y, x + 52, y + 66], fill=(248, 250, 254, 255), outline=(140, 158, 185, 255), width=2)
        d.polygon([(x + 36, y), (x + 52, y + 16), (x + 36, y + 16)], fill=(214, 224, 240, 255))
        for ly in range(y + 22, y + 58, 9):
            d.line([(x + 8, ly), (x + 42, ly)], fill=(150, 166, 192, 255), width=2)
        d.text((x - 18, y + 72), "高数作业.txt", font=f, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(10, 25, 58, 230))
    # File 2: 素材备份.zip
    if files_alive[1]:
        x, y = 58, 275
        d.rounded_rectangle([x, y + 10, x + 58, y + 60], radius=5, fill=(246, 196, 62, 255), outline=(176, 128, 26, 255), width=2)
        d.rounded_rectangle([x, y + 2, x + 26, y + 16], radius=3, fill=(230, 174, 42, 255), outline=(176, 128, 26, 255), width=2)
        d.rectangle([x + 25, y + 14, x + 33, y + 56], fill=(224, 226, 232, 255))
        d.text((x - 18, y + 68), "素材备份.zip", font=f, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(10, 25, 58, 230))


def draw_win11_taskbar(d: ImageDraw.ImageDraw, fw_running: bool):
    ty = int(LOG_H - TASKBAR_H)
    d.rectangle([0, ty, LOG_W, LOG_H], fill=(18, 26, 44, 232))
    d.line([(0, ty), (LOG_W, ty)], fill=(78, 118, 185, 160), width=1)

    cx = LOG_W // 2
    # Start logo (4 cyan-blue squares)
    sx = cx - 140
    for dx in (0, 13):
        for dy in (0, 13):
            d.rectangle([sx + dx, ty + 11 + dy, sx + dx + 10, ty + 21 + dy], fill=(56, 178, 252, 255))
    # Search pill
    d.rounded_rectangle([cx - 102, ty + 10, cx - 12, ty + 38], radius=14, fill=(42, 54, 80, 235), outline=(92, 114, 152, 200), width=1)
    # Explorer icon
    d.rounded_rectangle([cx + 4, ty + 13, cx + 32, ty + 35], radius=4, fill=(244, 194, 58, 255))
    # Edge circle
    d.ellipse([cx + 46, ty + 11, cx + 72, ty + 37], fill=(28, 158, 235, 255))
    # Terraria active icon with Win11 active underline
    d.rounded_rectangle([cx + 84, ty + 6, cx + 118, ty + 42], radius=5, fill=(58, 76, 112, 220))
    d.ellipse([cx + 91, ty + 12, cx + 111, ty + 29], fill=(52, 185, 76, 255))
    d.rectangle([cx + 98, ty + 26, cx + 104, ty + 36], fill=(138, 86, 46, 255))
    d.rectangle([cx + 94, ty + 42, cx + 108, ty + 45], fill=(96, 205, 255, 255))

    if fw_running:
        # Firewall icon pops up in taskbar when launched!
        d.rounded_rectangle([cx + 126, ty + 6, cx + 160, ty + 42], radius=5, fill=(58, 76, 112, 220))
        d.polygon([(cx + 143, ty + 11), (cx + 154, ty + 15), (cx + 152, ty + 28), (cx + 143, ty + 36), (cx + 134, ty + 28), (cx + 132, ty + 15)], fill=(0, 132, 230, 255))

    f_clk = load_font(15)
    d.text((LOG_W - 82, ty + 8), "13:41", font=f_clk, fill=(235, 242, 252, 255))
    d.text((LOG_W - 96, ty + 26), "2026/12/30", font=load_font(12), fill=(195, 208, 228, 255))


def render_frame_pil(st: FrameState) -> Image.Image:
    canvas = _ASSETS["wallpaper"].copy()
    d = ImageDraw.Draw(canvas, "RGBA")

    # 1. Left-side desktop icons
    draw_win11_desktop_icons(d, st.files_alive)

    # Helper to draw Terraria window (drawn ABOVE WoF during mouse-drag & tongue-whip flights so it flies cleanly over WoF!)
    win_flies_over_wof = (17.15 <= st.t < 18.75) or (21.75 <= st.t < 23.15)
    win_im = render_terraria_window(st)
    wx, wy = int(round(st.win_x)), int(round(st.win_y))

    def draw_terraria_win():
        d.rounded_rectangle([wx + 8, wy + 10, wx + win_im.width + 10, wy + win_im.height + 14], radius=8, fill=(8, 16, 36, 115))
        canvas.paste(win_im, (wx, wy), win_im)

    if not win_flies_over_wof:
        draw_terraria_win()

    # 3. Real Win11 Windows Defender Firewall window (behind Hungry tentacles so tentacles visibly GRIP its border!)
    if st.fw_visible:
        fw_im = _ASSETS["firewall"]
        if abs(st.fw_rot) > 0.05:
            rot_fw = fw_im.rotate(-math.degrees(st.fw_rot), resample=Image.BILINEAR, expand=True)
            paste_centered(canvas, rot_fw, st.fw_x + st.fw_w * 0.5, st.fw_y + st.fw_h * 0.5)
        else:
            fx, fy = int(round(st.fw_x)), int(round(st.fw_y))
            d.rounded_rectangle([fx + 8, fy + 10, fx + fw_im.width + 10, fy + fw_im.height + 14], radius=8, fill=(8, 18, 40, 125))
            canvas.paste(fw_im, (fx, fy), fw_im)

    # 4. Wall of Flesh (~260px thick full-height 1080p slab, Tongue, Mouth, Eyes, Hungry tentacles!)
    if st.wof_visible:
        wof_assets = _ASSETS["wof"]
        # 4a. Thick pink 【狂卷之舌】
        if st.tongue_visible:
            draw_chain_rope(
                d,
                st.wof_front_x - 32.0,
                LOG_H * 0.50,
                st.tongue_tip[0],
                st.tongue_tip[1],
                thick=26,
                col_outer=(238, 86, 134, 255),
                col_inner=(255, 166, 198, 255),
            )
            tx, ty = st.tongue_tip
            d.ellipse([tx - 18, ty - 18, tx + 18, ty + 18], fill=(238, 72, 120, 255), outline=(105, 16, 44, 255), width=3)

        # 4b. Freestanding ~264px thick full-height Wall of Flesh slab (leaves 840px+ open blue desktop behind it!)
        wall_im = wof_assets["wall"]
        front_left = int(round(st.wof_front_x - wall_im.width + 20))
        # Soft drop shadow cast onto desktop
        d.rectangle([front_left + 12, 0, int(round(st.wof_front_x)) + 16, LOG_H], fill=(22, 6, 14, 72))
        scroll_y = int((st.t * 48.0) % wall_im.height)
        for y in range(-scroll_y, LOG_H, wall_im.height):
            canvas.paste(wall_im, (front_left, y), wall_im)

        # 4c. 6 Writhing Hungry Tentacles (2 of which grip the Firewall window!)
        hungry_y_frac = [0.14, 0.28, 0.42, 0.58, 0.72, 0.86]
        h_im = wof_assets["hungry"]
        for i in range(6):
            ax = st.wof_front_x - 36.0
            ay = LOG_H * hungry_y_frac[i]
            hx, hy = st.hungry_pos[i]
            draw_chain_rope(d, ax, ay, hx, hy, thick=15, col_outer=(165, 38, 56, 255), col_inner=(215, 92, 108, 255))
            ang = math.degrees(math.atan2(hy - ay, hx - ax))
            paste_centered(canvas, h_im, hx, hy, rot_deg=ang)

        # 4d. Giant animated Mouth
        m_idx = int(st.t * 5.0) % 2
        paste_centered(canvas, wof_assets["mouths"][m_idx], st.wof_front_x - 52.0, LOG_H * 0.50)

        # 4e. Top & Bottom Giant Eyes (track rooftop player, snap 180° red when behind!)
        eye_im = wof_assets["eye_rage"] if st.eye_rage > 0.35 else wof_assets["eye"]
        eye_x = st.wof_front_x - 42.0
        target_x = (st.win_x + st.win_w * 0.5) if st.eyes_look_backward else (st.rooftop_x if st.rooftop_visible else st.win_x + 200.0)
        target_y = (st.win_y + st.win_h * 0.45) if st.eyes_look_backward else (st.rooftop_y if st.rooftop_visible else st.win_y + 200.0)
        for ey in (LOG_H * 0.24, LOG_H * 0.76):
            ang = math.degrees(math.atan2(target_y - ey, target_x - eye_x))
            if st.eye_rage > 0.35:
                d.ellipse([eye_x - 74, ey - 74, eye_x + 74, ey + 74], fill=(255, 30, 42, 85))
            paste_centered(canvas, eye_im, eye_x, ey, rot_deg=ang)

    if win_flies_over_wof:
        draw_terraria_win()
        # Keep Tongue tip visible latched onto window while whipping it right!
        if st.tongue_visible:
            draw_chain_rope(
                d,
                st.wof_front_x - 32.0,
                LOG_H * 0.50,
                st.tongue_tip[0],
                st.tongue_tip[1],
                thick=24,
                col_outer=(238, 86, 134, 255),
                col_inner=(255, 166, 198, 255),
            )
            tx, ty = st.tongue_tip
            d.ellipse([tx - 16, ty - 16, tx + 16, ty + 16], fill=(238, 72, 120, 255), outline=(105, 16, 44, 255), width=3)

    # 5. Firewall Shield Impact Ripple + Live Chinese Intercept Badge ("已拦截 ×N")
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

    # 6. Rooftop Player standing/walking/shooting on top of the real Win11 title bar!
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

    # 7. Desktop Meteor Shot Bullets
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

    # 8. Desktop Particles
    for px, py, col, sz, in_c in st.particles:
        if in_c:
            continue
        r = sz * 0.5
        d.rectangle([px - r, py - r, px + r, py + r], fill=col)

    # 9. Desktop Floating Terraria Damage Popups
    for px, py, txt, col, alpha, sz, in_c in st.popups:
        if in_c:
            continue
        a = int(255 * alpha)
        d.text((px - 18, py), txt, font=load_font(sz), fill=(col[0], col[1], col[2], a), stroke_width=3, stroke_fill=(14, 10, 14, a))

    # 10. Win11 Taskbar (bottom)
    draw_win11_taskbar(d, fw_running=st.fw_visible)

    # 11. Classic White Windows Mouse Cursor
    if st.cursor_visible:
        draw_mouse_cursor(d, st.cursor_x, st.cursor_y, st.cursor_pressed)

    # 12. Apply Camera Zoom (Block 1 & Block 6 135% push-in) + Screen Shake -> resize to 1280x720
    crop_w = LOG_W / st.cam_zoom
    crop_h = LOG_H / st.cam_zoom
    x1 = clamp(st.cam_cx - crop_w * 0.5 + st.shake_x, 0.0, LOG_W - crop_w)
    y1 = clamp(st.cam_cy - crop_h * 0.5 + st.shake_y, 0.0, LOG_H - crop_h)
    view = canvas.crop((int(round(x1)), int(round(y1)), int(round(x1 + crop_w)), int(round(y1 + crop_h))))
    out = view.resize((OUT_W, OUT_H), Image.BILINEAR)

    # 13. Crisp Screen-Space Director HUD + Storyboard Subtitles (always legible!)
    od = ImageDraw.Draw(out, "RGBA")
    # Top-left beat pill
    f_hud = load_font(17)
    pill_txt = f"{st.block_label}   |   {st.t:04.1f}s / {DURATION:.1f}s"
    pb = od.textbbox((0, 0), pill_txt, font=f_hud)
    pw_box = (pb[2] - pb[0]) + 28
    od.rounded_rectangle([14, 12, 14 + pw_box, 44], radius=16, fill=(10, 16, 30, 200), outline=(92, 172, 255, 195), width=2)
    od.text((28, 19), pill_txt, font=f_hud, fill=(240, 248, 255, 255))

    # Bottom-center high-impact Chinese subtitle (<=9 chars per spec)
    if st.subtitle:
        f_sub = load_font(34)
        sb = od.textbbox((0, 0), st.subtitle, font=f_sub)
        stw = sb[2] - sb[0]
        sx = (OUT_W - stw) // 2
        sy = OUT_H - 74
        od.text((sx, sy), st.subtitle, font=f_sub, fill=(255, 250, 215, 255), stroke_width=4, stroke_fill=(14, 16, 22, 255))

    return out.convert("RGB")


def render_frame_bytes(st: FrameState) -> bytes:
    return render_frame_pil(st).tobytes()


def build_contact_sheet(states: List[FrameState]):
    """12-panel keybeat review contact sheet covering all 6 blocks / 9 steps."""
    init_worker()
    key_times = [1.1, 2.0, 3.6, 5.6, 9.0, 14.2, 18.0, 19.6, 21.0, 25.0, 30.2, 36.0]
    cols, rows = 3, 4
    tw, th = 426, 240
    pad = 8
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (14, 18, 28))

    for idx, kt in enumerate(key_times):
        f_idx = min(len(states) - 1, max(0, int(round(kt * FPS))))
        frame = render_frame_pil(states[f_idx]).resize((tw, th), Image.LANCZOS)
        c = idx % cols
        r = idx // cols
        sheet.paste(frame, (pad + c * (tw + pad), pad + r * (th + pad)))

    sheet.save(OUT_SHEET, quality=92)
    print(f"[OK] Saved 12-panel storyboard sheet -> {OUT_SHEET}")


def main():
    t0 = time.time()
    print(f"[1/4] Simulating EP05 Wall of Flesh 42.5s timeline ({TOTAL_FRAMES} frames @ {FPS}fps)...")
    states = simulate_timeline()
    print(f"      Simulation done in {time.time() - t0:.2f}s.")

    print("[2/4] Rendering 12-panel keybeat contact sheet...")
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
    palette_path = SCRIPT_DIR / "_tmp_palette.png"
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
