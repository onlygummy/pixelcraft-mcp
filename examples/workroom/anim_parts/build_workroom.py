"""Composite the 3D isometric workroom master base and render 8 seamless looping animation frames."""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image

WORKROOM = Path(__file__).resolve().parents[1]
PROPS_DIR = WORKROOM / "props"
ANIM_PARTS = WORKROOM / "anim_parts"
FRAMES_DIR = WORKROOM / "frames"

# Prop placements (top-left on 128x128 canvas) in strict back-to-front Z-order
PLACEMENTS = [
    ("bookshelf.png", (56, 36)),
    ("desk_setup.png", (21, 47)),
    ("plant.png", (86, 62)),
    ("chair.png", (50, 66)),
    ("cat.png", (62, 85)),
]


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def blend_pixel(px, x: int, y: int, rgb: tuple[int, int, int], alpha: int) -> None:
    if not (0 <= x < 128 and 0 <= y < 128) or alpha <= 0:
        return
    r0, g0, b0, a0 = px[x, y]
    t = alpha / 255.0
    r = round(r0 * (1 - t) + rgb[0] * t)
    g = round(g0 * (1 - t) + rgb[1] * t)
    b = round(b0 * (1 - t) + rgb[2] * t)
    px[x, y] = (r, g, b, max(a0, alpha) if a0 == 0 else a0)


def paint_iso_shadow_ellipse(
    img: Image.Image, cx: float, cy: float, rx: float, ry: float, max_alpha: int, color: str = "#0e101c"
) -> None:
    """Paint a soft 2:1 isometric contact shadow ellipse onto img."""
    rgb = hex_rgb(color)
    px = img.load()
    for y in range(max(0, int(cy - ry - 1)), min(128, int(cy + ry + 2))):
        for x in range(max(0, int(cx - rx - 1)), min(128, int(cx + rx + 2))):
            d2 = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d2 <= 1.0:
                a = round(max_alpha * (1.0 - d2 * 0.65))
                blend_pixel(px, x, y, rgb, a)


def paint_iso_shadow_strip(
    img: Image.Image, x0: int, y0: int, x1: int, y1: int, thickness: int, alpha: int, color: str = "#0e101c"
) -> None:
    """Paint a soft 2:1 isometric contact shadow band along a segment."""
    rgb = hex_rgb(color)
    px = img.load()
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    seen: set[tuple[int, int]] = set()
    for i in range(steps + 1):
        t = i / steps
        bx = round(x0 + (x1 - x0) * t)
        by = round(y0 + (y1 - y0) * t)
        for dy in range(thickness):
            for dx in (-1, 0, 1):
                pt = (bx + dx, by + dy)
                if pt not in seen:
                    seen.add(pt)
                    falloff = 1.0 if (dx == 0 and dy == 0) else 0.55
                    blend_pixel(px, pt[0], pt[1], rgb, round(alpha * falloff))


def build_master_base() -> Image.Image:
    room = Image.open(WORKROOM / "room_base.png").convert("RGBA")
    base = room.copy()

    # 1. Bookshelf contact shadow along front-left & front-right floor edge + back-right wall AO
    paint_iso_shadow_strip(base, 68, 69, 88, 79, thickness=2, alpha=110)
    paint_iso_shadow_strip(base, 58, 74, 68, 69, thickness=2, alpha=105)
    paint_iso_shadow_strip(base, 68, 70, 68, 84, thickness=1, alpha=60)
    bs = Image.open(PROPS_DIR / "bookshelf.png").convert("RGBA")
    base.alpha_composite(bs, dest=(56, 36))

    # 2. Desk contact shadow (pedestal base, under-desk overhang, right leg + PC tower base)
    paint_iso_shadow_strip(base, 24, 86, 36, 92, thickness=2, alpha=125)
    paint_iso_shadow_strip(base, 36, 92, 46, 87, thickness=2, alpha=110)
    paint_iso_shadow_ellipse(base, 48, 82, rx=13, ry=6.5, max_alpha=85)
    paint_iso_shadow_ellipse(base, 66, 73, rx=6, ry=3.5, max_alpha=115)
    desk = Image.open(PROPS_DIR / "desk_setup.png").convert("RGBA")
    base.alpha_composite(desk, dest=(21, 47))

    # 3. Plant contact shadow on floor planks
    paint_iso_shadow_ellipse(base, 98, 87, rx=6.5, ry=3.5, max_alpha=120)
    plant = Image.open(PROPS_DIR / "plant.png").convert("RGBA")
    base.alpha_composite(plant, dest=(86, 62))

    # 4. Chair caster shadow on rug/floor
    paint_iso_shadow_ellipse(base, 63, 95, rx=7.5, ry=4.0, max_alpha=115)
    chair = Image.open(PROPS_DIR / "chair.png").convert("RGBA")
    base.alpha_composite(chair, dest=(50, 66))

    # 5. Cat soft contact shadow on rug
    paint_iso_shadow_ellipse(base, 71, 100, rx=7.5, ry=3.0, max_alpha=110)
    cat = Image.open(PROPS_DIR / "cat.png").convert("RGBA")
    base.alpha_composite(cat, dest=(62, 85))

    return base


def collect_monitor_pixels() -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Return world coordinates of left and right monitor interior screens."""
    desk = Image.open(PROPS_DIR / "desk_setup.png").convert("RGBA")
    dpx = desk.load()
    left_pts: list[tuple[int, int]] = []
    right_pts: list[tuple[int, int]] = []
    screen_hexes = {(0x10, 0x3A, 0x4A), (0x1F, 0x61, 0x78)}
    for y in range(desk.height):
        for x in range(desk.width):
            r, g, b, a = dpx[x, y]
            if a > 0 and (r, g, b) in screen_hexes:
                wx, wy = x + 21, y + 47
                if x <= 24:
                    left_pts.append((wx, wy))
                elif x >= 30:
                    right_pts.append((wx, wy))
    return left_pts, right_pts


LEFT_SCREEN, RIGHT_SCREEN = collect_monitor_pixels()

# Code palette for monitors
C_BG = hex_rgb("#103a4a")
C_DIM = hex_rgb("#185063")
C_CYAN = hex_rgb("#2ce8f5")
C_BRIGHT = hex_rgb("#73f7ff")
C_AMBER = hex_rgb("#ffb84d")
C_PINK = hex_rgb("#ff6b8b")


def animate_monitors(img: Image.Image, t: int) -> None:
    px = img.load()
    # Left monitor: scrolling syntax-highlighted code lines along 2:1 iso slope
    # Isometric row key: (2*y + x) // 2 stays constant along dx=+2, dy=-1!
    scroll = t // 2  # 0,0,1,1,2,2,3,3 -> wraps every 4 rows seamlessly over 8 frames
    # 4-row repeating code pattern
    for wx, wy in LEFT_SCREEN:
        iso_row = ((2 * wy + wx) // 2 + scroll) % 5
        col_x = wx - 38  # 0..7 across left monitor
        # Indented code structure
        if iso_row == 0:
            # Keyword (pink) + identifier (cyan)
            if col_x in (1, 2):
                c = C_PINK
            elif col_x in (4, 5, 6):
                c = C_CYAN
            else:
                c = C_BG
        elif iso_row == 1:
            # Indented string/literal (amber) + bright cursor
            if col_x in (2, 3):
                c = C_AMBER
            elif col_x in (5, 6):
                c = C_BRIGHT if (t % 2 == 0 and col_x == 6) else C_CYAN
            else:
                c = C_BG
        elif iso_row == 2:
            # Long cyan expression
            if 1 <= col_x <= 6:
                c = C_BRIGHT if col_x == 4 else C_CYAN
            else:
                c = C_BG
        elif iso_row == 3:
            # Short block end / tag
            if col_x in (2, 3, 4):
                c = C_AMBER if col_x == 2 else C_DIM
            else:
                c = C_BG
        else:
            c = C_BG
        px[wx, wy] = (*c, 255)

    # Right monitor: typing/live telemetry terminal along 2:1 iso slope
    type_prog = (t % 4) * 2 + 2  # 2, 4, 6, 8
    active_line = (t // 4) % 2  # alternates between two active rows cleanly over 8 frames
    for wx, wy in RIGHT_SCREEN:
        iso_row = ((2 * wy + wx) // 2) % 4
        col_x = wx - 51  # 0..7 across right monitor
        if iso_row == 0:
            c = C_PINK if col_x in (1, 2) else (C_CYAN if col_x in (4, 5) else C_BG)
        elif iso_row == 1:
            if active_line == 0:
                if col_x < min(type_prog, 7) and col_x >= 1:
                    c = C_BRIGHT if col_x == min(type_prog, 7) - 1 else C_CYAN
                else:
                    c = C_BG
            else:
                c = C_CYAN if 1 <= col_x <= 6 else C_BG
        elif iso_row == 2:
            if active_line == 1:
                if col_x < min(type_prog, 7) and col_x >= 1:
                    c = C_BRIGHT if col_x == min(type_prog, 7) - 1 else C_AMBER
                else:
                    c = C_BG
            else:
                c = C_AMBER if col_x in (2, 3, 4) else C_BG
        else:
            # Bottom status bar with subtle pulsing cyan dot
            if col_x == 1:
                c = C_BRIGHT if (t % 2 == 0) else C_CYAN
            elif col_x in (3, 4, 5):
                c = C_DIM
            else:
                c = C_BG
        px[wx, wy] = (*c, 255)

    # Subtle monitor cyan light bounce on keyboard/desk front & wall behind monitors
    bounce_alphas = [8, 12, 16, 12, 10, 14, 18, 12]
    ba = bounce_alphas[t]
    for wx in range(38, 57):
        for wy in range(62, 69):
            dist = abs(wx - 47) / 10.0 + abs(wy - 65) / 5.0
            if dist < 1.2:
                blend_pixel(px, wx, wy, C_CYAN, round(ba * (1.2 - dist)))
    # Soft cool cyan bounce on window sill/wall right behind top of monitors
    for wx in range(38, 55):
        for wy in range(49, 54):
            blend_pixel(px, wx, wy, C_CYAN, round(ba * 0.45))


def animate_lamp_glow(img: Image.Image, t: int) -> None:
    """Gentle warm breathing glow pool on desk surface and nearby wall."""
    px = img.load()
    # Smooth 8-frame sinusoidal intensity factor
    pulse = [0.45, 0.60, 0.80, 0.95, 1.00, 0.92, 0.72, 0.52][t]

    warm_bright = hex_rgb("#fff3b0")
    warm_gold = hex_rgb("#ffd166")
    warm_amber = hex_rgb("#e08e45")

    # Lamp head & bulb core modulation (world 31..34, 58..61)
    if pulse >= 0.9:
        px[32, 61] = (*warm_bright, 255)
        px[33, 61] = (*warm_bright, 255)
        px[33, 58] = (*warm_bright, 255)
    elif pulse <= 0.55:
        px[32, 61] = (*warm_gold, 255)
        px[33, 61] = (*warm_gold, 255)

    # Warm glow pool on desk surface centered around (33, 73)
    for wy in range(68, 79):
        for wx in range(24, 42):
            dx = (wx - 33.0) / 8.5
            dy = (wy - 73.0) / 4.5
            d2 = dx * dx + dy * dy
            if d2 <= 1.0 and px[wx, wy][3] > 0:
                # Only tint desk wood pixels (skip dark outlines)
                r, g, b, _ = px[wx, wy]
                if r + g + b > 85:
                    strength = (1.0 - d2) * pulse
                    col = warm_gold if d2 < 0.35 else warm_amber
                    blend_pixel(px, wx, wy, col, round(38 * strength))

    # Subtle warm ambient spill onto nearby left wall / sill (world 24..32, 61..70)
    for wy in range(61, 71):
        for wx in range(24, 33):
            dx = (wx - 29.0) / 5.5
            dy = (wy - 65.0) / 5.0
            d2 = dx * dx + dy * dy
            if d2 <= 1.0:
                r, g, b, _ = px[wx, wy]
                if r + g + b > 60:
                    blend_pixel(px, wx, wy, warm_amber, round(22 * (1.0 - d2) * pulse))


def animate_mug_steam(img: Image.Image, t: int) -> None:
    """Delicate 1px rising & dissipating steam wisps above coffee mug at world (63..64, 59)."""
    px = img.load()
    # Two staggered wisps so the 8-frame loop wraps seamlessly
    steam_light = hex_rgb("#eef4ff")
    steam_mid = hex_rgb("#d9e6ff")
    steam_fade = hex_rgb("#a8c4f0")

    for wisp_offset, base_x in ((0, 63), (4, 64)):
        age = (t + wisp_offset) % 8  # 0..7
        # Rises from y=58 up to y=52
        wy = 58 - round(age * 0.85)
        # Gentle 1px S-wave drift
        dx = (0, 0, 1, 1, 0, -1, -1, 0)[age]
        wx = base_x + dx
        if age <= 1:
            col, alpha = steam_light, 175
        elif age <= 3:
            col, alpha = steam_mid, 145
        elif age <= 5:
            col, alpha = steam_mid, 95
        elif age == 6:
            col, alpha = steam_fade, 55
        else:
            col, alpha = steam_fade, 25
        # Only draw over background/wall/monitor-bezel edge if not obscuring mug rim
        if wy <= 58:
            blend_pixel(px, wx, wy, col, alpha)
            # Soft trailing pixel 1px below on early-mid rise for wispy continuity
            if 2 <= age <= 5:
                blend_pixel(px, base_x, wy + 1, steam_fade, alpha // 2)


def animate_window(img: Image.Image, t: int) -> None:
    """Twinkling stars, subtle city lights, and soft moonlight sill shimmer."""
    px = img.load()
    star_dim = hex_rgb("#2e4d7a")
    star_mid = hex_rgb("#68a8d8")
    star_bright = hex_rgb("#bfe6ff")

    # Star twinkle schedules (8 frames each)
    stars = [
        ((43, 40), (0, 1, 2, 1, 0, 0, -1, 0)),
        ((47, 40), (-1, 0, 0, 1, 2, 1, 0, 0)),
        ((34, 45), (0, 0, -1, 0, 1, 2, 1, 0)),
        ((30, 46), (1, 2, 1, 0, 0, -1, 0, 0)),
        ((41, 46), (0, -1, 0, 0, 0, 1, 2, 1)),
        ((29, 48), (0, 0, 1, 2, 1, 0, -1, 0)),
    ]
    for (wx, wy), seq in stars:
        state = seq[t]
        if state == -1:
            px[wx, wy] = (*star_dim, 255)
        elif state == 0:
            px[wx, wy] = (*star_mid, 255)
        elif state == 1:
            px[wx, wy] = (*star_bright, 255)
        else:
            px[wx, wy] = (230, 246, 255, 255)

    # City building windows: gentle warm flicker/toggle
    win_off = hex_rgb("#1e2b4d")
    win_dim = hex_rgb("#c49a45")
    win_lit = hex_rgb("#ffd97d")
    win_bright = hex_rgb("#fff3b0")

    city_events = [
        ((48, 47), (1, 1, 0, -1, -1, -1, 0, 1)),   # turns off briefly mid-loop
        ((34, 55), (0, 1, 2, 2, 1, 0, 0, 0)),     # warms brighter
        ((40, 52), (1, 0, 0, 1, 1, 2, 1, 1)),     # gentle flicker
        ((29, 57), (1, 1, 1, 0, 1, 1, 0, 1)),     # subtle warm shimmer
    ]
    for (wx, wy), seq in city_events:
        state = seq[t]
        if state == -1:
            px[wx, wy] = (*win_off, 255)
        elif state == 0:
            px[wx, wy] = (*win_dim, 255)
        elif state == 1:
            px[wx, wy] = (*win_lit, 255)
        else:
            px[wx, wy] = (*win_bright, 255)

    # Soft moonlight shimmer along visible sill pixels (from (24,64) up to (36,58))
    sill_pts = [
        (25, 64), (27, 63), (29, 62), (31, 61), (33, 60), (35, 59), (37, 58)
    ]
    # Moving 2-pixel soft glint along the sill
    glint_idx = t % len(sill_pts)
    for i, (wx, wy) in enumerate(sill_pts):
        dist = min((i - glint_idx) % len(sill_pts), (glint_idx - i) % len(sill_pts))
        if dist == 0:
            blend_pixel(px, wx, wy, (200, 236, 255), 115)
        elif dist == 1:
            blend_pixel(px, wx, wy, (175, 222, 250), 55)


def animate_pc_leds(img: Image.Image, t: int) -> None:
    """Alternating blink pulses on PC tower front panel at world (70, 65..67)."""
    px = img.load()
    # Power LED at (70, 65) pulses smoothly cyan
    power_cycle = [
        hex_rgb("#2ce8f5"),
        hex_rgb("#73f7ff"),
        hex_rgb("#ffffff"),
        hex_rgb("#73f7ff"),
        hex_rgb("#2ce8f5"),
        hex_rgb("#1c8fa3"),
        hex_rgb("#145e6e"),
        hex_rgb("#1c8fa3"),
    ]
    px[70, 65] = (*power_cycle[t], 255)
    # Subtle 1px glow spill to (71, 65) on peak frames
    if t in (1, 2, 3):
        blend_pixel(px, 71, 65, hex_rgb("#73f7ff"), 70 if t == 2 else 40)

    # Secondary activity LED at (70, 67) blinks amber/coral alternating with power peak
    if t in (4, 5):
        px[70, 67] = (*hex_rgb("#ffb84d"), 255)
    elif t in (6, 7):
        px[70, 67] = (*hex_rgb("#ff6b8b"), 255)
    else:
        px[70, 67] = (*hex_rgb("#242940"), 255)


def animate_plants(img: Image.Image, t: int) -> None:
    """Subtle 1px gentle breeze/sway on potted plant tips and bookshelf vine."""
    px = img.load()
    # 1. Potted plant top frond (world base = 86, 62):
    # Top frond tip local x=8..14, y=1..4 -> world x=94..100, y=63..66
    # On frames 2,3,4,5: gently lean the top 3 rows 1px to the right cleanly
    if t in (2, 3, 4, 5):
        # Capture world region (94..101, 63..66) and shift rows 63..65 right by 1px
        # while keeping row 66 anchored so outline remains unbroken
        saved = {}
        for wy in range(63, 66):
            for wx in range(94, 102):
                saved[(wx, wy)] = px[wx, wy]
        # Clear only pixels belonging to the top frond (x=94..100, y=63..65)
        for wy in range(63, 66):
            for wx in range(94, 101):
                if saved[(wx, wy)][3] > 0:
                    # Restore room right-wall color behind shifted pixels (#303352)
                    px[wx, wy] = (*hex_rgb("#303352"), 255)
        # Re-place shifted +1px right
        for wy in range(63, 66):
            for wx in range(94, 101):
                c = saved[(wx, wy)]
                if c[3] > 0:
                    px[wx + 1, wy] = c

    # Side leaf tip on plant right frond (world x=104..107, y=66..68), staggered frames 3..6
    if t in (3, 4, 5, 6):
        # Shift outermost tip pixel (106,67) / (107,67) subtly down-right 1px?
        # Even cleaner: nudge highlight & outline at (104..107, 66..68) 1px right
        tip_coords = [(103, 66), (104, 66), (105, 66), (106, 66),
                      (103, 67), (104, 67), (105, 67), (106, 67), (107, 67)]
        saved_tip = {pt: px[pt[0], pt[1]] for pt in tip_coords}
        # Only shift the rightmost leaf edge (104..106, 66..67)
        for wx, wy in [(104, 66), (105, 66), (106, 66), (105, 67), (106, 67), (107, 67)]:
            px[wx, wy] = (*hex_rgb("#303352"), 255)
        for wx, wy in [(104, 66), (105, 66), (106, 66), (105, 67), (106, 67)]:
            c = saved_tip[(wx, wy)]
            if c[3] > 0:
                px[wx + 1, wy] = c
        # Keep connection clean at (104, 67)
        px[104, 67] = (*hex_rgb("#40916c"), 255)
        px[104, 66] = (*hex_rgb("#181a29"), 255)

    # 2. Bookshelf top mini-plant (world base = 56, 36; local x=10..15, y=5..8 -> world 66..71, 41..44)
    # Gently sway the top 2 rows of the tiny plant 1px right on frames 1,2,3,4
    if t in (1, 2, 3, 4):
        # Local (11..13, 5..6) -> world (67..69, 41..42)
        bg_wood = hex_rgb("#9e6949")
        saved_mini = {(wx, wy): px[wx, wy] for wy in (41, 42) for wx in range(67, 71)}
        for wy in (41, 42):
            for wx in range(67, 70):
                px[wx, wy] = (*bg_wood, 255)
        for wy in (41, 42):
            for wx in range(67, 70):
                if saved_mini[(wx, wy)] != (*bg_wood, 255):
                    px[wx + 1, wy] = saved_mini[(wx, wy)]


def animate_cat(img: Image.Image, t: int) -> None:
    """Gentle breathing, rare happy blink, and smooth 8-frame tail curl/wag loop."""
    px = img.load()
    outline = hex_rgb("#211724")
    fur_dark = hex_rgb("#a85b28")
    fur_mid = hex_rgb("#e08a42")
    fur_light = hex_rgb("#f5b873")
    fur_bright = hex_rgb("#ffd0a6")

    # Cat world origin: (62, 85)
    ox, oy = 62, 85

    # 1. Gentle breathing on back/shoulder (frames 2,3,4,5 inhale 1px)
    if t in (2, 3, 4, 5):
        # Raise back outline at local x=10..13 from y=10 up to y=9 (next to head right edge at x=12)
        # Local (13, 9) -> (13, 9) becomes outline, (13, 10) becomes warm fur
        px[ox + 13, oy + 9] = (*outline, 255)
        px[ox + 13, oy + 10] = (*fur_mid, 255)
        # Subtle chest highlight lift at (11..13, 11)
        px[ox + 12, oy + 11] = (*fur_light, 255)

    # 2. Gentle slow blink on frame 5 (and half-blink on frame 4? single-frame blink at t=5 reads super clean!)
    if t == 5:
        px[ox + 5, oy + 8] = (*fur_dark, 255)
        px[ox + 9, oy + 8] = (*fur_dark, 255)

    # 3. Smooth 8-frame tail wag/curl loop on right side of cat (local x=14..19, y=7..14)
    # First, if t != 0, we replace the default tail pixels at local (14..18, 9..13) cleanly
    # Rest tail (t=0) is already in master_base.png:
    #   y=9:  x=14..16 = ###
    #   y=10: x=14..16 = ooo, x=17 = #
    #   y=11: x=15..17 = ooo, x=18 = #
    #   y=12: x=17 = o, x=18 = #
    #   y=13: x=15..17 = ooo, x=18 = #
    # Wait: let's sample the exact rug/floor pixels behind the tail from room_base + rug so clearing is 100% lossless!
    if t != 0:
        # Restore local (14..19, 7..13) from room_base first for pixels outside cat body (x>=14, y<=11; x>=18, y>=12)
        room = Image.open(WORKROOM / "room_base.png").convert("RGBA")
        rpx = room.load()
        # Clear default tail tip area (local x=14..18, y=9..11, and (18,12))
        clear_pts = [
            (14, 9), (15, 9), (16, 9),
            (14, 10), (15, 10), (16, 10), (17, 10),
            (15, 11), (16, 11), (17, 11), (18, 11),
            (18, 12),
        ]
        for lx, ly in clear_pts:
            px[ox + lx, oy + ly] = rpx[ox + lx, oy + ly]

        # Re-seal cat body boundary at (14..17, 11..12) depending on pose
        # Define 8-frame tail curve poses (relative to cat origin ox, oy):
        # Each pose defines fur pixels and outline pixels
        tail_poses = {
            1: {  # lifting up-right
                "fur": [(15, 11), (16, 11), (17, 11), (15, 10), (16, 10), (16, 9), (17, 9)],
                "hi": [(16, 9)],
                "out": [(14, 10), (15, 9), (16, 8), (17, 8), (18, 9), (18, 10), (18, 11), (18, 12)],
            },
            2: {  # curling higher
                "fur": [(15, 11), (16, 11), (16, 10), (17, 10), (15, 9), (16, 9), (15, 8), (16, 8)],
                "hi": [(15, 8), (16, 8)],
                "out": [(14, 10), (14, 9), (14, 8), (15, 7), (16, 7), (17, 8), (17, 9), (18, 10), (18, 11), (18, 12)],
            },
            3: {  # peak curl inward
                "fur": [(15, 11), (16, 11), (16, 10), (15, 9), (16, 9), (14, 8), (15, 8)],
                "hi": [(14, 8), (15, 8)],
                "out": [(14, 10), (14, 9), (13, 8), (14, 7), (15, 7), (16, 8), (17, 9), (17, 10), (18, 11), (18, 12)],
            },
            4: {  # swaying right at peak
                "fur": [(15, 11), (16, 11), (16, 10), (17, 10), (16, 9), (17, 9), (16, 8), (17, 8)],
                "hi": [(16, 8), (17, 8)],
                "out": [(14, 10), (15, 9), (15, 8), (16, 7), (17, 7), (18, 8), (18, 9), (18, 10), (18, 11), (18, 12)],
            },
            5: {  # uncurling outward right
                "fur": [(15, 11), (16, 11), (17, 11), (16, 10), (17, 10), (17, 9), (18, 9)],
                "hi": [(17, 9), (18, 9)],
                "out": [(14, 10), (15, 10), (16, 9), (17, 8), (18, 8), (19, 9), (19, 10), (18, 11), (18, 12)],
            },
            6: {  # dipping lower right
                "fur": [(15, 11), (16, 11), (17, 11), (16, 10), (17, 10), (18, 10)],
                "hi": [(17, 10), (18, 10)],
                "out": [(14, 10), (15, 10), (16, 9), (17, 9), (18, 9), (19, 10), (19, 11), (18, 12)],
            },
            7: {  # gliding back to rest
                "fur": [(15, 11), (16, 11), (17, 11), (15, 10), (16, 10), (17, 10)],
                "hi": [(16, 10)],
                "out": [(14, 10), (14, 9), (15, 9), (16, 9), (17, 9), (18, 10), (18, 11), (18, 12)],
            },
        }
        pose = tail_poses[t]
        for lx, ly in pose["out"]:
            px[ox + lx, oy + ly] = (*outline, 255)
        for lx, ly in pose["fur"]:
            px[ox + lx, oy + ly] = (*fur_mid, 255)
        for lx, ly in pose["hi"]:
            px[ox + lx, oy + ly] = (*fur_light, 255)
        # Keep cat back-hip join clean
        px[ox + 14, oy + 11] = (*fur_light, 255)


def main() -> None:
    ANIM_PARTS.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    master = build_master_base()
    master.save(ANIM_PARTS / "master_base.png")

    for t in range(8):
        frame = master.copy()
        animate_window(frame, t)
        animate_monitors(frame, t)
        animate_lamp_glow(frame, t)
        animate_mug_steam(frame, t)
        animate_pc_leds(frame, t)
        animate_plants(frame, t)
        animate_cat(frame, t)
        frame.save(FRAMES_DIR / f"frame_{t:02d}.png")

    print("Generated master_base.png and frame_00.png .. frame_07.png")


if __name__ == "__main__":
    main()
