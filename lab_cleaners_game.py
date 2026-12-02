"""Phone Memory — Scene 4: 4:00 PM Laboratory Cleaners.

A bright retro Super Mario x BSCS Computer Lab 2D arcade catcher-and-sweeper
built with pygame (1280x720, 60 FPS).
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame

from cleaner_sound_fx import SoundBank

# ---------------------------------------------------------------------------
# Display & Gameplay Constants
# ---------------------------------------------------------------------------
WIDTH = 1280
HEIGHT = 720
FPS = 60
FLOOR_Y = 635
TARGET_SQUAD_HEIGHT = 258

GAME_DURATION_SEC = 20.0        # 4:00 PM -> 4:15 PM (15 in-game mins)
URGENT_REMAINING_SEC = 6.0      # Final stretch warning (~4:10 PM -> 4:15 PM)
INITIAL_CLEANLINESS = 25.0
MAX_CLEANLINESS = 100.0

OVERDRIVE_DURATION_SEC = 5.0
SWEEP_DURATION_SEC = 0.28
SWEEP_COOLDOWN_SEC = 0.24
STUN_DURATION_SEC = 1.10

BASE_MOVE_SPEED = 560.0
OVERDRIVE_SPEED_MULT = 1.35
STUN_SPEED_MULT = 0.32

# ---------------------------------------------------------------------------
# Retro Super Mario x Golden 4:00 PM Lab Palette
# ---------------------------------------------------------------------------
SKY_BLUE = (135, 206, 235)       # #87CEEB
WALL_CREAM = (248, 241, 214)
WALL_WARM = (239, 224, 180)
SUN_GOLD = (255, 216, 102)
SUN_WHITE = (255, 248, 220)
DESK_WOOD = (204, 152, 92)
DESK_SHADOW = (156, 110, 62)
MONITOR_CASE = (228, 232, 236)
MONITOR_BEZEL = (62, 74, 96)
SCREEN_TEAL = (42, 168, 176)
WHITEBOARD_BG = (250, 253, 255)
WHITEBOARD_FRAME = (74, 92, 122)

TILE_A = (232, 237, 242)
TILE_B = (208, 221, 232)
TILE_GROUT = (176, 191, 206)
FLOOR_BASE = (186, 200, 214)

HUD_NAVY = (24, 34, 66)
HUD_BLUE = (42, 78, 156)
HUD_BORDER = (255, 212, 68)
HUD_DARK = (16, 20, 38)

EMERALD = (44, 208, 108)
EMERALD_DARK = (20, 134, 66)
GOLD = (255, 214, 58)
CYAN_GLOW = (94, 242, 255)
ALERT_RED = (242, 64, 68)
ALERT_ORANGE = (255, 146, 52)
WHITE = (255, 255, 255)
INK_BLACK = (24, 26, 36)


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------
@dataclass
class FallingItem:
    kind: str  # "paper", "dust", "cable", "pc_error", "flash_drive", "duster_star"
    x: float
    y: float
    vy: float
    vx: float
    radius: int
    rotation: float
    spin: float
    wobble_phase: float
    alive: bool = True

    @property
    def is_hazard(self) -> bool:
        return self.kind in ("cable", "pc_error")

    @property
    def is_powerup(self) -> bool:
        return self.kind in ("flash_drive", "duster_star")

    @property
    def rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    size: float
    life: float
    max_life: float
    shape: str = "star"  # "star", "circle", "spark"
    gravity: float = 240.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        if self.life <= 0.0:
            return False
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        return True


@dataclass
class FloatingText:
    text: str
    x: float
    y: float
    color: Tuple[int, int, int]
    life: float = 1.05
    max_life: float = 1.05
    scale: float = 1.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.y -= 52.0 * dt
        return self.life > 0.0


@dataclass
class FloorStain:
    x: float
    y: float
    kind: str  # "dust" or "scorch"
    radius: int
    life: float = 4.5
    max_life: float = 4.5

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0.0


# ---------------------------------------------------------------------------
# UI & Drawing Utilities
# ---------------------------------------------------------------------------
def load_font(size: int, bold: bool = True) -> pygame.font.Font:
    """Pick a crisp retro/arcade monospace or sans font available on the OS."""
    candidates = ["consolas", "couriernew", "lucidaconsole", "arial", "dejavusansmono"]
    for name in candidates:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size)


def draw_outlined_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: Tuple[int, int, int],
    pos: Tuple[int, int],
    outline_color: Tuple[int, int, int] = INK_BLACK,
    outline_px: int = 2,
    anchor: str = "topleft",
) -> pygame.Rect:
    main_surf = font.render(text, True, color)
    rect = main_surf.get_rect(**{anchor: pos})
    if outline_px > 0:
        outline_surf = font.render(text, True, outline_color)
        for ox in (-outline_px, 0, outline_px):
            for oy in (-outline_px, 0, outline_px):
                if ox != 0 or oy != 0:
                    surface.blit(outline_surf, rect.move(ox, oy))
    surface.blit(main_surf, rect)
    return rect


def draw_retro_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill_color: Tuple[int, int, int] = HUD_NAVY,
    border_color: Tuple[int, int, int] = HUD_BORDER,
    shadow_offset: int = 4,
    radius: int = 10,
) -> None:
    if shadow_offset > 0:
        shadow_rect = rect.move(shadow_offset, shadow_offset)
        pygame.draw.rect(surface, INK_BLACK, shadow_rect, border_radius=radius)
    pygame.draw.rect(surface, fill_color, rect, border_radius=radius)
    pygame.draw.rect(surface, border_color, rect, width=3, border_radius=radius)
    inner = rect.inflate(-6, -6)
    pygame.draw.rect(surface, (255, 255, 255), inner, width=1, border_radius=max(4, radius - 3))


def draw_star(
    surface: pygame.Surface,
    color: Tuple[int, int, int],
    cx: float,
    cy: float,
    outer_r: float,
    inner_r: float,
    angle: float = 0.0,
) -> None:
    pts = []
    for i in range(8):
        r = outer_r if i % 2 == 0 else inner_r
        a = angle + i * (math.pi / 4.0)
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    pygame.draw.polygon(surface, color, pts)


# ---------------------------------------------------------------------------
# Squad Sprite Loader & Procedural Fallback Generator
# ---------------------------------------------------------------------------
def _scale_to_height(surf: pygame.Surface, target_height: int) -> pygame.Surface:
    orig_w, orig_h = surf.get_size()
    if orig_h <= 0:
        return surf
    scale = target_height / float(orig_h)
    target_w = max(1, int(round(orig_w * scale)))
    return pygame.transform.smoothscale(surf, (target_w, target_height))


def _draw_chibi_cleaner(
    surface: pygame.Surface,
    cx: int,
    base_y: int,
    shirt_color: Tuple[int, int, int],
    hair_color: Tuple[int, int, int],
    skin_color: Tuple[int, int, int],
    pose: str,
    broom_side: int,
    has_dustpan: bool = False,
) -> None:
    """Draw one stylized BSCS student cleaner holding a walis tambo / dustpan."""
    leg_y = base_y - 34
    torso_top = leg_y - 54
    head_y = torso_top - 22

    # Shoes & legs
    shoe_col = (44, 48, 62)
    pant_col = (52, 68, 102)
    stride = 7 if pose == "sweep" else 0
    pygame.draw.rect(surface, pant_col, (cx - 14 - stride, leg_y, 11, 26), border_radius=4)
    pygame.draw.rect(surface, pant_col, (cx + 3 + stride, leg_y, 11, 26), border_radius=4)
    pygame.draw.ellipse(surface, shoe_col, (cx - 18 - stride, base_y - 12, 16, 11))
    pygame.draw.ellipse(surface, shoe_col, (cx + 2 + stride, base_y - 12, 16, 11))

    # Torso (BSCS cleaner tee + pocket badge)
    tilt = 6 if pose == "sweep" else 0
    torso_rect = pygame.Rect(cx - 20 + tilt, torso_top, 40, 56)
    pygame.draw.rect(surface, shirt_color, torso_rect, border_radius=9)
    pygame.draw.rect(surface, INK_BLACK, torso_rect, width=2, border_radius=9)
    # Pocket crest
    pygame.draw.rect(surface, WHITE, (cx + 4 + tilt, torso_top + 12, 10, 10), border_radius=2)

    # Head & hair
    hx = cx + tilt
    pygame.draw.circle(surface, hair_color, (hx, head_y - 2), 23)
    pygame.draw.circle(surface, skin_color, (hx, head_y + 2), 18)
    pygame.draw.circle(surface, INK_BLACK, (hx, head_y + 2), 18, width=2)
    # Bangs
    pygame.draw.arc(
        surface,
        hair_color,
        (hx - 18, head_y - 18, 36, 22),
        0.1,
        math.pi - 0.1,
        8,
    )
    # Eyes & smile
    pygame.draw.circle(surface, INK_BLACK, (hx - 6, head_y + 2), 2)
    pygame.draw.circle(surface, INK_BLACK, (hx + 6, head_y + 2), 2)
    pygame.draw.arc(surface, INK_BLACK, (hx - 6, head_y + 4, 12, 8), math.pi + 0.2, 2 * math.pi - 0.2, 2)

    # Raised Walis Tambo broom or Victory cheer
    if broom_side != 0:
        hand_x = hx + broom_side * 22
        hand_y = torso_top + 14 if pose != "victory" else torso_top - 4
        if pose == "idle":
            tip_x = hand_x + broom_side * 12
            tip_y = 14
            bot_x = hand_x - broom_side * 8
            bot_y = base_y - 10
        elif pose == "sweep":
            tip_x = hand_x + broom_side * 44
            tip_y = 18
            bot_x = hand_x - broom_side * 22
            bot_y = base_y - 24
        else:  # victory
            tip_x = hand_x + broom_side * 10
            tip_y = 6
            bot_x = hand_x - broom_side * 6
            bot_y = base_y - 34

        # Wooden broomstick
        pygame.draw.line(surface, (196, 140, 74), (bot_x, bot_y), (tip_x, tip_y), 6)
        pygame.draw.line(surface, INK_BLACK, (bot_x, bot_y), (tip_x, tip_y), 2)
        # Walis tambo fan head at top (raised)
        dx = tip_x - bot_x
        dy = tip_y - bot_y
        length = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / length, dy / length
        px, py = -uy, ux
        fan = [
            (tip_x - px * 5, tip_y - py * 5),
            (tip_x + px * 5, tip_y + py * 5),
            (tip_x + ux * 28 + px * 19, tip_y + uy * 28 + py * 19),
            (tip_x + ux * 31 - px * 19, tip_y + uy * 31 - py * 19),
        ]
        pygame.draw.polygon(surface, (236, 188, 92), fan)
        pygame.draw.polygon(surface, (162, 110, 42), fan, width=2)
        # Arm holding broom
        pygame.draw.line(surface, skin_color, (hx + broom_side * 14, torso_top + 14), (hand_x, hand_y), 8)

    if pose == "victory" and broom_side == 0:
        # Raised cheering arms
        pygame.draw.line(surface, skin_color, (hx - 18, torso_top + 10), (hx - 30, torso_top - 26), 8)
        pygame.draw.line(surface, skin_color, (hx + 18, torso_top + 10), (hx + 30, torso_top - 26), 8)
    elif has_dustpan:
        pan_x = hx - 26
        pan_y = leg_y + 6
        pygame.draw.line(surface, skin_color, (hx - 16, torso_top + 16), (pan_x + 4, pan_y - 16), 7)
        pygame.draw.line(surface, (70, 140, 210), (pan_x + 4, pan_y - 16), (pan_x, pan_y), 4)
        pygame.draw.polygon(
            surface,
            (66, 152, 232),
            [(pan_x - 14, pan_y), (pan_x + 14, pan_y), (pan_x + 18, pan_y + 13), (pan_x - 18, pan_y + 13)],
        )
        pygame.draw.polygon(
            surface,
            INK_BLACK,
            [(pan_x - 14, pan_y), (pan_x + 14, pan_y), (pan_x + 18, pan_y + 13), (pan_x - 18, pan_y + 13)],
            width=2,
        )


def build_fallback_squad_sprites(target_height: int = TARGET_SQUAD_HEIGHT) -> Dict[str, pygame.Surface]:
    """Generate crisp procedural 5-cleaner squad sprites if assets/ PNGs are absent."""
    w, h = 360, target_height
    squad_roster = [
        # (x_pos, shirt, hair, skin, broom_side, dustpan)
        (56, (238, 86, 86), (48, 34, 34), (244, 206, 178), -1, False),    # Crew 1
        (118, (64, 156, 238), (38, 30, 32), (236, 194, 162), -1, True),    # Patrica
        (180, (66, 198, 120), (42, 32, 36), (242, 202, 172), 0, False),    # Jeed (center)
        (242, (244, 186, 56), (52, 36, 30), (232, 188, 156), 1, True),     # Jovelyn
        (304, (166, 104, 232), (34, 28, 32), (244, 204, 176), 1, False),   # Crew 5
    ]

    sprites: Dict[str, pygame.Surface] = {}
    for pose in ("idle", "sweep", "victory"):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        base_y = h - 4

        # Draw back/flank cleaners first, then center cleaners, then center trash bin
        for idx in (0, 4, 1, 3, 2):
            cx, shirt, hair, skin, b_side, dustpan = squad_roster[idx]
            offset_y = -6 if (pose == "victory" and idx == 2) else 0
            _draw_chibi_cleaner(
                surf,
                cx,
                base_y + offset_y,
                shirt,
                hair,
                skin,
                pose=pose,
                broom_side=b_side,
                has_dustpan=(dustpan and pose != "victory"),
            )

        # Center Trash Bin held right in front of the center cleaner
        bin_rect = pygame.Rect(w // 2 - 34, base_y - 68, 68, 64)
        pygame.draw.polygon(
            surf,
            (46, 178, 108),
            [
                (bin_rect.left + 3, bin_rect.top + 8),
                (bin_rect.right - 3, bin_rect.top + 8),
                (bin_rect.right - 8, bin_rect.bottom),
                (bin_rect.left + 8, bin_rect.bottom),
            ],
        )
        pygame.draw.polygon(
            surf,
            INK_BLACK,
            [
                (bin_rect.left + 3, bin_rect.top + 8),
                (bin_rect.right - 3, bin_rect.top + 8),
                (bin_rect.right - 8, bin_rect.bottom),
                (bin_rect.left + 8, bin_rect.bottom),
            ],
            width=2,
        )
        # Bin rim & recycle/clean star emblem
        pygame.draw.rect(
            surf,
            (32, 140, 82),
            (bin_rect.left - 2, bin_rect.top, bin_rect.width + 4, 12),
            border_radius=4,
        )
        pygame.draw.rect(
            surf,
            INK_BLACK,
            (bin_rect.left - 2, bin_rect.top, bin_rect.width + 4, 12),
            width=2,
            border_radius=4,
        )
        draw_star(surf, GOLD, bin_rect.centerx, bin_rect.centery + 4, 12, 5)
        if pose == "victory":
            draw_star(surf, GOLD, 36, 30, 12, 5)
            draw_star(surf, CYAN_GLOW, w - 36, 30, 12, 5)

        sprites[pose] = surf
    return sprites


def load_squad_sprites(assets_dir: Path, target_height: int = TARGET_SQUAD_HEIGHT) -> Tuple[Dict[str, pygame.Surface], bool]:
    """Load real cutout PNG sprites from assets/, falling back per-pose if missing."""
    fallback = build_fallback_squad_sprites(target_height)
    mapping = {
        "idle": assets_dir / "cleaners_idle.png",
        "sweep": assets_dir / "cleaners_sweep.png",
        "victory": assets_dir / "cleaners_victory.png",
    }
    loaded: Dict[str, pygame.Surface] = {}
    used_real_assets = False
    for pose, path in mapping.items():
        if path.is_file():
            try:
                raw = pygame.image.load(str(path)).convert_alpha()
                loaded[pose] = _scale_to_height(raw, target_height)
                used_real_assets = True
                continue
            except pygame.error:
                pass
        loaded[pose] = fallback[pose]
    return loaded, used_real_assets


# ---------------------------------------------------------------------------
# Pre-baked 4:00 PM Computer Lab Backdrop (Real Photo + Procedural Fallback)
# ---------------------------------------------------------------------------
BG_CROP_WIDTH_FRACTION = 0.85


def _draw_retro_lab_floor_strip(surface: pygame.Surface) -> None:
    """Draw a clean retro tiled lab floor from FLOOR_Y to HEIGHT with emerald/cyan trim."""
    pygame.draw.rect(surface, FLOOR_BASE, (0, FLOOR_Y, WIDTH, HEIGHT - FLOOR_Y))
    tile_w = 80
    row_h = 28
    for row in range(4):
        y0 = FLOOR_Y + row * row_h
        for col in range(-1, WIDTH // tile_w + 2):
            x0 = col * tile_w + (row % 2) * (tile_w // 2)
            tcol = TILE_A if (row + col) % 2 == 0 else TILE_B
            pygame.draw.rect(surface, tcol, (x0, y0, tile_w, row_h))
            pygame.draw.rect(surface, TILE_GROUT, (x0, y0, tile_w, row_h), width=1)

    # Subtle bottom-edge depth shadow for grounded arcade contrast
    depth_shade = pygame.Surface((WIDTH, HEIGHT - FLOOR_Y), pygame.SRCALPHA)
    depth_shade.fill((20, 28, 42, 40), rect=pygame.Rect(0, 44, WIDTH, HEIGHT - FLOOR_Y - 44))
    surface.blit(depth_shade, (0, FLOOR_Y))

    # Glowing emerald/cyan top trim line along FLOOR_Y
    glow_band = pygame.Surface((WIDTH, 18), pygame.SRCALPHA)
    pygame.draw.rect(glow_band, (44, 208, 108, 65), (0, 2, WIDTH, 14))
    pygame.draw.rect(glow_band, (94, 242, 255, 110), (0, 5, WIDTH, 8))
    surface.blit(glow_band, (0, FLOOR_Y - 8))

    pygame.draw.line(surface, (16, 48, 54), (0, FLOOR_Y + 5), (WIDTH, FLOOR_Y + 5), 3)
    pygame.draw.line(surface, EMERALD, (0, FLOOR_Y + 2), (WIDTH, FLOOR_Y + 2), 4)
    pygame.draw.line(surface, CYAN_GLOW, (0, FLOOR_Y - 1), (WIDTH, FLOOR_Y - 1), 2)


def _compute_left_top_16_9_crop(w: int, h: int) -> Tuple[int, int, int, int]:
    """Compute (0, 0)-anchored 16:9 crop box removing the bottom-right person."""
    crop_w = max(16, min(w, int(w * BG_CROP_WIDTH_FRACTION)))
    if crop_w >= 160:
        crop_w = (crop_w // 16) * 16
        crop_h = (crop_w * 9) // 16
    else:
        crop_h = int(round(crop_w * 9.0 / 16.0))
    if crop_h > h:
        crop_h = h
        crop_w = min(w, int(round(crop_h * 16.0 / 9.0)))
    return (0, 0, crop_w, crop_h)


def _load_real_lab_photo(base_dir: Path) -> Optional[pygame.Surface]:
    """Load assets/bg_lab.png, or crop raw_photos/bg_scene4.jpg on the fly."""
    bg_png = base_dir / "assets" / "bg_lab.png"
    if bg_png.is_file():
        try:
            surf = pygame.image.load(str(bg_png)).convert()
            if surf.get_size() != (WIDTH, HEIGHT):
                surf = pygame.transform.smoothscale(surf, (WIDTH, HEIGHT))
            return surf
        except pygame.error:
            pass

    for rel in ("raw_photos/bg_scene4.jpg", "assets/bg_scene4.jpg"):
        src_jpg = base_dir / rel
        if not src_jpg.is_file():
            continue
        try:
            from PIL import Image, ImageOps

            with Image.open(src_jpg) as opened:
                rgb = ImageOps.exif_transpose(opened).convert("RGB")
                crop_box = _compute_left_top_16_9_crop(*rgb.size)
                resized = rgb.crop(crop_box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
                return pygame.image.fromstring(resized.tobytes(), (WIDTH, HEIGHT), "RGB").convert()
        except Exception:
            try:
                raw = pygame.image.load(str(src_jpg)).convert()
                crop_box = _compute_left_top_16_9_crop(*raw.get_size())
                sub = raw.subsurface(pygame.Rect(crop_box))
                return pygame.transform.smoothscale(sub, (WIDTH, HEIGHT))
            except pygame.error:
                pass
    return None


def _build_procedural_lab_backdrop() -> pygame.Surface:
    """Create the fallback procedural Super Mario x BSCS Computer Lab backdrop."""
    bg = pygame.Surface((WIDTH, HEIGHT))

    # Warm cream wall background
    bg.fill(WALL_CREAM)
    pygame.draw.rect(bg, WALL_WARM, (0, FLOOR_Y - 120, WIDTH, 120))
    pygame.draw.rect(bg, (194, 166, 120), (0, FLOOR_Y - 16, WIDTH, 16))

    # Large sunny lab windows (Left and Right) with #87CEEB afternoon sky
    window_rects = [
        pygame.Rect(48, 108, 250, 225),
        pygame.Rect(WIDTH - 298, 108, 250, 225),
    ]
    for wrect in window_rects:
        pygame.draw.rect(bg, SKY_BLUE, wrect, border_radius=8)
        # Fluffy retro Mario-style clouds outside window
        pygame.draw.circle(bg, WHITE, (wrect.x + 65, wrect.y + 72), 24)
        pygame.draw.circle(bg, WHITE, (wrect.x + 92, wrect.y + 62), 30)
        pygame.draw.circle(bg, WHITE, (wrect.x + 122, wrect.y + 74), 22)
        pygame.draw.circle(bg, WHITE, (wrect.x + 190, wrect.y + 110), 20)
        pygame.draw.circle(bg, WHITE, (wrect.x + 214, wrect.y + 104), 24)
        # Distant campus hills
        pygame.draw.ellipse(bg, (108, 206, 114), (wrect.x - 10, wrect.bottom - 52, 160, 86))
        pygame.draw.ellipse(bg, (84, 184, 98), (wrect.x + 100, wrect.bottom - 44, 160, 74))
        # Window panes & golden sill
        pygame.draw.rect(bg, WHITEBOARD_FRAME, wrect, width=8, border_radius=8)
        pygame.draw.line(bg, WHITEBOARD_FRAME, (wrect.centerx, wrect.top), (wrect.centerx, wrect.bottom), 6)
        pygame.draw.line(bg, WHITEBOARD_FRAME, (wrect.left, wrect.centery), (wrect.right, wrect.centery), 6)
        pygame.draw.rect(bg, DESK_WOOD, (wrect.left - 8, wrect.bottom - 2, wrect.width + 16, 14), border_radius=4)

    # Diagonal golden 4:00 PM sunlight beams across the lab
    sun_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for wrect in window_rects:
        beam = [
            (wrect.left + 12, wrect.top + 12),
            (wrect.right - 12, wrect.top + 12),
            (wrect.right + 160, FLOOR_Y),
            (wrect.left + 80, FLOOR_Y),
        ]
        pygame.draw.polygon(sun_layer, (255, 224, 118, 48), beam)
    bg.blit(sun_layer, (0, 0))

    # Stylized Lab Whiteboard in Center-Back
    wb = pygame.Rect(346, 106, 588, 210)
    pygame.draw.rect(bg, (206, 198, 174), wb.move(6, 6), border_radius=8)
    pygame.draw.rect(bg, WHITEBOARD_BG, wb, border_radius=8)
    pygame.draw.rect(bg, WHITEBOARD_FRAME, wb, width=8, border_radius=8)
    # Marker tray
    pygame.draw.rect(bg, (140, 152, 172), (wb.centerx - 90, wb.bottom - 4, 180, 10), border_radius=3)
    for mx, mcol in ((-55, ALERT_RED), (-20, HUD_BLUE), (18, EMERALD_DARK)):
        pygame.draw.rect(bg, mcol, (wb.centerx + mx, wb.bottom - 9, 26, 6), border_radius=2)

    wb_title_font = load_font(24, bold=True)
    wb_note_font = load_font(17, bold=True)
    bg.blit(wb_title_font.render("BSCS LAB 402 — AFTERNOON CLEANERS", True, HUD_BLUE), (wb.x + 28, wb.y + 22))
    pygame.draw.line(bg, (186, 210, 238), (wb.x + 26, wb.y + 54), (wb.right - 26, wb.y + 54), 3)
    bg.blit(wb_note_font.render("[*] SWEEP CABLES & GLITCHES", True, (64, 84, 112)), (wb.x + 32, wb.y + 74))
    bg.blit(wb_note_font.render("[*] CATCH PAPER & DUST IN BIN", True, (64, 84, 112)), (wb.x + 32, wb.y + 104))
    bg.blit(wb_note_font.render("[*] FINISH BEFORE 4:15 PM!", True, ALERT_RED), (wb.x + 32, wb.y + 134))
    # Retro Mario-block doodle on right side of whiteboard
    block = pygame.Rect(wb.right - 92, wb.y + 78, 56, 56)
    pygame.draw.rect(bg, GOLD, block, border_radius=6)
    pygame.draw.rect(bg, (184, 120, 24), block, width=4, border_radius=6)
    q_surf = load_font(34, bold=True).render("?", True, WHITE)
    bg.blit(q_surf, q_surf.get_rect(center=block.center))

    # Background row of BSCS computer lab desks & desktop monitors
    desk_y = FLOOR_Y - 122
    pygame.draw.rect(bg, DESK_SHADOW, (36, desk_y + 28, WIDTH - 72, 94))
    pygame.draw.rect(bg, DESK_WOOD, (28, desk_y + 16, WIDTH - 56, 22), border_radius=5)
    pygame.draw.rect(bg, DESK_SHADOW, (28, desk_y + 34, WIDTH - 56, 6))

    monitor_xs = [120, 310, 500, 690, 880, 1070]
    for idx, mx in enumerate(monitor_xs):
        # Stand
        pygame.draw.rect(bg, MONITOR_BEZEL, (mx - 10, desk_y + 2, 20, 16))
        pygame.draw.rect(bg, MONITOR_BEZEL, (mx - 28, desk_y + 12, 56, 6), border_radius=2)
        # Monitor frame
        mrect = pygame.Rect(mx - 62, desk_y - 84, 124, 88)
        pygame.draw.rect(bg, MONITOR_CASE, mrect, border_radius=8)
        pygame.draw.rect(bg, MONITOR_BEZEL, mrect, width=4, border_radius=8)
        srect = mrect.inflate(-18, -18)
        pygame.draw.rect(bg, SCREEN_TEAL if idx % 2 == 0 else (56, 134, 198), srect, border_radius=4)
        # Tiny keyboard on desk
        pygame.draw.rect(bg, (236, 238, 242), (mx - 42, desk_y + 20, 84, 10), border_radius=2)

    # Clean tiled lab floor at FLOOR_Y = 635
    _draw_retro_lab_floor_strip(bg)
    return bg


def build_lab_backdrop(base_dir: Path) -> pygame.Surface:
    """Build the 1280x720 lab backdrop from the real lab photo or procedural fallback."""
    photo = _load_real_lab_photo(base_dir)
    if photo is None:
        return _build_procedural_lab_backdrop()

    bg = pygame.Surface((WIDTH, HEIGHT))
    bg.blit(photo, (0, 0))

    # Subtle dark-warm contrast tint over the lab scene above FLOOR_Y
    contrast_tint = pygame.Surface((WIDTH, FLOOR_Y), pygame.SRCALPHA)
    contrast_tint.fill((18, 20, 26, 55))
    bg.blit(contrast_tint, (0, 0))

    # Retro tiled floor plane from FLOOR_Y to HEIGHT with glowing emerald/cyan trim
    _draw_retro_lab_floor_strip(bg)
    return bg


# ---------------------------------------------------------------------------
# Falling Mess & Power-Up Renderers
# ---------------------------------------------------------------------------
def draw_falling_item(surface: pygame.Surface, item: FallingItem, now: float) -> None:
    ix, iy = int(item.x), int(item.y)

    # Subtle tapered downward motion trail
    trail_rgb = (255, 224, 110) if item.is_powerup else (
        (255, 92, 92) if item.is_hazard else (225, 232, 245)
    )
    trail_w = item.radius * 2 + 8
    trail = pygame.Surface((trail_w, 52), pygame.SRCALPHA)
    pygame.draw.polygon(
        trail,
        (*trail_rgb, 42),
        [(trail_w // 2, 0), (trail_w - 6, 48), (6, 48)],
    )
    pygame.draw.polygon(
        trail,
        (*trail_rgb, 55),
        [(trail_w // 2, 14), (trail_w - 11, 50), (11, 50)],
    )
    surface.blit(trail, (ix - trail_w // 2, iy - item.radius - 32))

    if item.kind == "paper":
        # Stylized crumpled paper ball with creases & blue notebook lines
        r = item.radius
        pts = []
        for i in range(9):
            ang = item.rotation + i * (2 * math.pi / 9)
            rad = r * (0.86 + 0.16 * math.sin(i * 2.3))
            pts.append((ix + math.cos(ang) * rad, iy + math.sin(ang) * rad))
        pygame.draw.polygon(surface, (248, 248, 240), pts)
        pygame.draw.polygon(surface, (150, 160, 178), pts, width=2)
        pygame.draw.line(surface, (132, 176, 232), (ix - r // 2, iy - 3), (ix + r // 3, iy - 6), 2)
        pygame.draw.line(surface, (176, 184, 200), (ix - r // 3, iy + 5), (ix + r // 2, iy - 1), 2)

    elif item.kind == "dust":
        # Fluffy dusty gray-purple puff
        r = item.radius
        puffs = [
            (-r * 0.42, 2, r * 0.62),
            (r * 0.40, 3, r * 0.58),
            (0, -r * 0.35, r * 0.68),
            (0, r * 0.15, r * 0.65),
        ]
        for px, py, pr in puffs:
            pygame.draw.circle(surface, (162, 148, 178), (int(ix + px), int(iy + py)), int(pr))
        for px, py, pr in puffs:
            pygame.draw.circle(surface, (194, 182, 208), (int(ix + px - 2), int(iy + py - 2)), int(pr * 0.72))
        pygame.draw.circle(surface, (104, 92, 122), (ix, iy), int(r * 0.92), width=2)
        # Cute little swirl mark
        pygame.draw.arc(surface, (112, 98, 134), (ix - 8, iy - 7, 16, 14), 0.2, 5.2, 2)

    elif item.kind == "cable":
        # Knotted black/red HDMI & power cable with electric sparks
        r = item.radius
        pygame.draw.circle(surface, (42, 44, 52), (ix, iy), r, width=6)
        pygame.draw.ellipse(surface, (218, 48, 56), (ix - r + 3, iy - r // 2, r * 2 - 6, r), width=5)
        pygame.draw.arc(surface, (30, 32, 40), (ix - r + 5, iy - r + 2, r * 2 - 10, r * 2 - 4), 0.5, 4.4, 5)
        # Plug ends
        pygame.draw.rect(surface, (186, 196, 212), (ix + r - 6, iy - 6, 11, 10), border_radius=2)
        pygame.draw.rect(surface, (240, 70, 70), (ix - r - 6, iy + 2, 11, 9), border_radius=2)
        # Flickering electric sparks
        if int(now * 16) % 2 == 0:
            spark_pts = [(ix - r - 4, iy - 10), (ix - r + 4, iy - 16), (ix - r + 1, iy - 6)]
            pygame.draw.lines(surface, GOLD, False, spark_pts, 3)
        else:
            spark_pts = [(ix + r - 2, iy - 14), (ix + r + 8, iy - 18), (ix + r + 3, iy - 8)]
            pygame.draw.lines(surface, CYAN_GLOW, False, spark_pts, 3)

    elif item.kind == "pc_error":
        # Red ERROR_PC.EXE retro glitch mini-window
        jitter = 2 if int(now * 24) % 3 == 0 else -1
        win = pygame.Rect(ix - 27 + jitter, iy - 22, 54, 44)
        pygame.draw.rect(surface, (238, 224, 226), win, border_radius=4)
        pygame.draw.rect(surface, (206, 36, 48), (win.x, win.y, win.width, 13), border_radius=3)
        pygame.draw.rect(surface, INK_BLACK, win, width=2, border_radius=4)
        # Close X box
        pygame.draw.rect(surface, WHITE, (win.right - 11, win.y + 2, 9, 9))
        pygame.draw.line(surface, ALERT_RED, (win.right - 9, win.y + 4), (win.right - 4, win.y + 9), 2)
        pygame.draw.line(surface, ALERT_RED, (win.right - 4, win.y + 4), (win.right - 9, win.y + 9), 2)
        # Warning triangle + "ERR"
        tri = [(win.centerx, win.y + 17), (win.centerx - 10, win.bottom - 7), (win.centerx + 10, win.bottom - 7)]
        pygame.draw.polygon(surface, GOLD, tri)
        pygame.draw.polygon(surface, INK_BLACK, tri, width=2)
        pygame.draw.line(surface, INK_BLACK, (win.centerx, win.y + 23), (win.centerx, win.bottom - 12), 2)
        # Glitch scan strip
        pygame.draw.line(surface, CYAN_GLOW, (win.x - 4, win.centery + 5), (win.right + 4, win.centery + 5), 2)

    elif item.kind == "flash_drive":
        # Golden Flash Drive with glowing halo
        halo_r = int(item.radius + 10 + 4 * math.sin(now * 9.0))
        halo = pygame.Surface((halo_r * 2, halo_r * 2), pygame.SRCALPHA)
        pygame.draw.circle(halo, (255, 224, 72, 95), (halo_r, halo_r), halo_r)
        pygame.draw.circle(halo, (255, 250, 190, 160), (halo_r, halo_r), halo_r - 7, width=2)
        surface.blit(halo, (ix - halo_r, iy - halo_r))

        # USB Flash Drive body (tilted)
        drive = pygame.Rect(ix - 12, iy - 10, 24, 28)
        pygame.draw.rect(surface, GOLD, drive, border_radius=5)
        pygame.draw.rect(surface, (186, 122, 16), drive, width=2, border_radius=5)
        # Silver USB connector top
        conn = pygame.Rect(ix - 8, iy - 21, 16, 12)
        pygame.draw.rect(surface, (236, 242, 248), conn, border_radius=2)
        pygame.draw.rect(surface, INK_BLACK, conn, width=2, border_radius=2)
        draw_star(surface, WHITE, ix, iy + 4, 7, 3, angle=now * 4.0)

    elif item.kind == "duster_star":
        # Sparkling Golden Duster Star power-up
        halo_r = int(item.radius + 11 + 4 * math.sin(now * 10.0))
        halo = pygame.Surface((halo_r * 2, halo_r * 2), pygame.SRCALPHA)
        pygame.draw.circle(halo, (255, 224, 72, 95), (halo_r, halo_r), halo_r)
        surface.blit(halo, (ix - halo_r, iy - halo_r))

        pts = []
        for i in range(10):
            r = item.radius if i % 2 == 0 else item.radius * 0.48
            a = item.rotation + i * (math.pi / 5.0) - math.pi / 2.0
            pts.append((ix + math.cos(a) * r, iy + math.sin(a) * r))
        pygame.draw.polygon(surface, GOLD, pts)
        pygame.draw.polygon(surface, (194, 126, 18), pts, width=2)
        pygame.draw.circle(surface, WHITE, (ix - 4, iy - 4), 4)


# ---------------------------------------------------------------------------
# Player: 5-Cleaner Squad
# ---------------------------------------------------------------------------
class CleanerSquad:
    """Controls the 5-person cleaner squad, broom sweep wave, and action zones."""

    def __init__(self, sprites: Dict[str, pygame.Surface]) -> None:
        self.sprites = sprites
        self.x = WIDTH / 2.0
        self.y = float(FLOOR_Y)
        self.vx = 0.0
        self.facing = 1  # 1 = right, -1 = left

        self.sweep_timer = 0.0
        self.sweep_cooldown = 0.0
        self.overdrive_timer = 0.0
        self.stun_timer = 0.0
        self.bob_phase = 0.0

        idle_w = self.sprites["idle"].get_width()
        self.base_width = idle_w
        self.max_width = max(s.get_width() for s in self.sprites.values())
        self.height = self.sprites["idle"].get_height()

    def reset(self) -> None:
        self.x = WIDTH / 2.0
        self.vx = 0.0
        self.facing = 1
        self.sweep_timer = 0.0
        self.sweep_cooldown = 0.0
        self.overdrive_timer = 0.0
        self.stun_timer = 0.0
        self.bob_phase = 0.0

    @property
    def is_overdrive(self) -> bool:
        return self.overdrive_timer > 0.0

    @property
    def is_sweeping(self) -> bool:
        return self.sweep_timer > 0.0

    @property
    def is_stunned(self) -> bool:
        return self.stun_timer > 0.0

    def trigger_sweep(self) -> bool:
        if self.sweep_cooldown > 0.0 or self.is_stunned:
            return False
        self.sweep_timer = SWEEP_DURATION_SEC
        self.sweep_cooldown = SWEEP_COOLDOWN_SEC
        return True

    def activate_overdrive(self) -> None:
        self.overdrive_timer = OVERDRIVE_DURATION_SEC
        self.stun_timer = 0.0

    def apply_stun(self) -> None:
        if not self.is_overdrive:
            self.stun_timer = STUN_DURATION_SEC

    def update(self, dt: float, move_dir: int) -> None:
        if self.sweep_timer > 0.0:
            self.sweep_timer = max(0.0, self.sweep_timer - dt)
        if self.sweep_cooldown > 0.0:
            self.sweep_cooldown = max(0.0, self.sweep_cooldown - dt)
        if self.overdrive_timer > 0.0:
            self.overdrive_timer = max(0.0, self.overdrive_timer - dt)
        if self.stun_timer > 0.0:
            self.stun_timer = max(0.0, self.stun_timer - dt)

        speed = BASE_MOVE_SPEED
        if self.is_overdrive:
            speed *= OVERDRIVE_SPEED_MULT
        if self.is_stunned:
            speed *= STUN_SPEED_MULT

        if move_dir != 0:
            self.facing = move_dir
            target_vx = move_dir * speed
            self.vx += (target_vx - self.vx) * min(1.0, dt * 18.0)
            self.bob_phase += dt * (15.0 if self.is_overdrive else 11.0)
        else:
            self.vx *= max(0.0, 1.0 - dt * 16.0)
            if abs(self.vx) < 8.0:
                self.vx = 0.0

        self.x += self.vx * dt
        margin = max(95.0, self.max_width * 0.5 + 8.0)
        self.x = max(margin, min(WIDTH - margin, self.x))

    def catch_zone_rect(self) -> pygame.Rect:
        """Center Trash Bin & Dustpans zone for catching paper, dust, and power-ups."""
        zone_w = 190 if self.is_overdrive else 154
        zone_h = int(self.height * 0.58)
        return pygame.Rect(
            int(self.x - zone_w // 2),
            int(self.y - zone_h - 6),
            zone_w,
            zone_h,
        )

    def body_hazard_rect(self) -> pygame.Rect:
        """Squad body area vulnerable to falling hazards when not sweeping."""
        body_w = int(self.base_width * 0.68)
        body_h = int(self.height * 0.72)
        return pygame.Rect(
            int(self.x - body_w // 2),
            int(self.y - body_h),
            body_w,
            body_h,
        )

    def sweep_arc_rect(self) -> pygame.Rect:
        """Upper/Wide Magical Broom Sweep Arc above the squad's heads."""
        arc_w = int(self.base_width * (1.42 if self.is_overdrive else 1.15))
        arc_h = int(self.height * (1.18 if self.is_overdrive else 1.04))
        return pygame.Rect(
            int(self.x - arc_w // 2),
            int(self.y - arc_h - 14),
            arc_w,
            arc_h,
        )

    def draw(self, surface: pygame.Surface, now: float, state: str) -> None:
        # Ground shadow beneath squad
        shadow_w = int(self.base_width * 0.92)
        shadow_surf = pygame.Surface((shadow_w, 26), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (42, 56, 78, 82), (0, 0, shadow_w, 26))
        surface.blit(shadow_surf, (int(self.x - shadow_w // 2), int(self.y - 10)))

        # Choose squad pose
        if state == "VICTORY":
            sprite = self.sprites["victory"]
        elif self.is_sweeping:
            raw_sweep = self.sprites["sweep"]
            sprite = pygame.transform.flip(raw_sweep, self.facing < 0, False)
        else:
            sprite = self.sprites["idle"]

        bob_y = 0
        if state == "PLAYING" and abs(self.vx) > 30.0 and not self.is_sweeping:
            bob_y = int(-abs(math.sin(self.bob_phase)) * 4.0)

        draw_rect = sprite.get_rect(midbottom=(int(self.x), int(self.y + bob_y)))

        # Subtle feathered warm golden-cyan magical glow behind squad (clipped above floor)
        if state in ("PLAYING", "VICTORY") and not self.is_stunned:
            is_boosted = self.is_overdrive or state == "VICTORY"
            ref_w = max(self.base_width, draw_rect.width)
            aura_w = ref_w + (96 if is_boosted else 68)
            aura_h = draw_rect.height + (74 if is_boosted else 50)
            aura = pygame.Surface((aura_w, aura_h), pygame.SRCALPHA)
            base_gold = (
                int(68 + 22 * math.sin(now * 11.0))
                if self.is_overdrive
                else int(54 + 16 * math.sin(now * 5.0))
                if state == "VICTORY"
                else int(32 + 10 * math.sin(now * 6.0))
            )
            base_cyan = (
                int(58 + 20 * math.cos(now * 9.0))
                if is_boosted or self.is_sweeping
                else int(26 + 8 * math.cos(now * 5.0))
            )
            # Four soft concentric feathered ellipses (no hard outer ring)
            pygame.draw.ellipse(aura, (255, 218, 76, max(8, base_gold // 4)), (0, 0, aura_w, aura_h))
            pygame.draw.ellipse(
                aura,
                (255, 222, 88, max(12, base_gold // 2)),
                (16, 12, aura_w - 32, aura_h - 24),
            )
            pygame.draw.ellipse(
                aura,
                (255, 228, 118, max(16, int(base_gold * 0.72))),
                (32, 24, aura_w - 64, aura_h - 48),
            )
            pygame.draw.ellipse(
                aura,
                (94, 242, 255, base_cyan),
                (48, 36, aura_w - 96, aura_h - 72),
            )
            aura_x = draw_rect.centerx - aura_w // 2
            aura_y = draw_rect.centery - aura_h // 2
            max_aura_h = max(0, int(self.y) - aura_y)
            if max_aura_h > 0:
                area = pygame.Rect(0, 0, aura_w, min(aura_h, max_aura_h))
                surface.blit(aura, (aura_x, aura_y), area=area)

        # Subtle center catch-zone indicator glow around bin/dustpans during gameplay
        if state == "PLAYING":
            cz = self.catch_zone_rect()
            cz_surf = pygame.Surface((cz.width, 28), pygame.SRCALPHA)
            ring_col = (255, 220, 74, 155) if self.is_overdrive else (74, 240, 148, 125)
            pygame.draw.ellipse(cz_surf, ring_col, (0, 0, cz.width, 28), width=3)
            surface.blit(cz_surf, (cz.x, cz.bottom - 24))

        # Draw squad sprite (with brief red tint blink if stunned)
        if self.is_stunned and int(now * 20) % 2 == 0:
            tinted = sprite.copy()
            tinted.fill((255, 130, 130, 255), special_flags=pygame.BLEND_RGBA_MULT)
            surface.blit(tinted, draw_rect)
        else:
            surface.blit(sprite, draw_rect)

        # Glowing Golden-Cyan Broom Sweep Wave above heads
        if (self.is_sweeping or self.is_overdrive) and state == "PLAYING":
            arc_r = self.sweep_arc_rect()
            arc_surf = pygame.Surface((arc_r.width, arc_r.height), pygame.SRCALPHA)
            if self.is_sweeping:
                t_norm = self.sweep_timer / SWEEP_DURATION_SEC
                alpha_gold = int(210 * t_norm)
                alpha_cyan = int(235 * t_norm)
                thickness = 14
            else:
                alpha_gold = int(95 + 45 * math.sin(now * 11.0))
                alpha_cyan = int(115 + 45 * math.sin(now * 11.0))
                thickness = 9

            arc_box = pygame.Rect(10, 8, arc_r.width - 20, arc_r.height - 20)
            pygame.draw.arc(arc_surf, (255, 224, 72, alpha_gold), arc_box, 0.14, math.pi - 0.14, thickness + 8)
            pygame.draw.arc(arc_surf, (108, 246, 255, alpha_cyan), arc_box.inflate(-14, -14), 0.18, math.pi - 0.18, thickness)
            surface.blit(arc_surf, arc_r.topleft)

            # Orbiting wave sparkles on the crescent
            sparkle_count = 5 if self.is_sweeping else 3
            for idx in range(sparkle_count):
                frac = (idx + 0.5) / sparkle_count
                theta = 0.25 + frac * (math.pi - 0.5)
                if self.is_overdrive and not self.is_sweeping:
                    theta = 0.3 + ((frac + now * 0.7) % 1.0) * (math.pi - 0.6)
                sx = arc_r.centerx + math.cos(theta) * (arc_r.width * 0.45) * (-self.facing)
                sy = arc_r.centery - math.sin(theta) * (arc_r.height * 0.43)
                draw_star(surface, WHITE if idx % 2 == 0 else CYAN_GLOW, sx, sy, 9, 3.5, angle=now * 8.0 + idx)


# ---------------------------------------------------------------------------
# Main Game Controller
# ---------------------------------------------------------------------------
class LabCleanersGame:
    """Main 60 FPS game loop, HUD, spawning, collisions, and filming shortcuts."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        SoundBank.pre_init()
        pygame.init()
        pygame.display.set_caption("Phone Memory — Scene 4: 4:00 PM Laboratory Cleaners")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()

        self.sound = SoundBank(muted=False)
        self.backdrop = build_lab_backdrop(base_dir)
        self.world_canvas = pygame.Surface((WIDTH, HEIGHT))
        self.sprites, self.using_real_sprites = load_squad_sprites(base_dir / "assets", TARGET_SQUAD_HEIGHT)
        self.squad = CleanerSquad(self.sprites)

        # Fonts
        self.font_hud_label = load_font(15, bold=True)
        self.font_hud_big = load_font(26, bold=True)
        self.font_clock = load_font(34, bold=True)
        self.font_popup = load_font(21, bold=True)
        self.font_banner = load_font(34, bold=True)
        self.font_sub = load_font(22, bold=True)
        self.font_footer = load_font(14, bold=True)

        # Ambient afternoon dust motes drifting in sunbeams
        self.rng = random.Random()
        self.sun_motes = [
            [
                self.rng.uniform(50, WIDTH - 50),
                self.rng.uniform(110, FLOOR_Y - 40),
                self.rng.uniform(8, 22),
                self.rng.uniform(0, math.tau),
            ]
            for _ in range(28)
        ]

        self.items: List[FallingItem] = []
        self.particles: List[Particle] = []
        self.popups: List[FloatingText] = []
        self.stains: List[FloorStain] = []

        self.reset_game()

    def reset_game(self) -> None:
        self.state = "PLAYING"  # "PLAYING", "VICTORY", "GAMEOVER"
        self.cleanliness = INITIAL_CLEANLINESS
        self.elapsed = 0.0
        self.combo = 0
        self.combo_pop_timer = 0.0
        self.combo_decay_timer = 0.0
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.last_alarm_sec: Optional[int] = None
        self.auto_sweep_sfx_cd = 0.0

        self.spawn_timer = 0.35
        self.powerup_timer = 7.5
        self.items.clear()
        self.particles.clear()
        self.popups.clear()
        self.stains.clear()
        self.squad.reset()
        self.sound.play("shift_start", volume=0.75)
        self.sound.start_bgm(volume=0.36)

    # -- Spawning ------------------------------------------------------------
    def _spawn_random_item(self) -> None:
        progress = min(1.0, self.elapsed / GAME_DURATION_SEC)
        roll = self.rng.random()
        paper_chance = 0.34 - 0.06 * progress
        dust_chance = 0.30 - 0.04 * progress
        if roll < paper_chance:
            kind = "paper"
            radius = 20
            vy = self.rng.uniform(225, 290) + progress * 65
        elif roll < paper_chance + dust_chance:
            kind = "dust"
            radius = 22
            vy = self.rng.uniform(210, 270) + progress * 60
        elif roll < 0.66 + 0.06 * progress:
            kind = "cable"
            radius = 24
            vy = self.rng.uniform(250, 325) + progress * 75
        else:
            kind = "pc_error"
            radius = 25
            vy = self.rng.uniform(240, 310) + progress * 70

        x = self.rng.uniform(110, WIDTH - 110)
        vx = self.rng.uniform(-24, 24)
        self.items.append(
            FallingItem(
                kind=kind,
                x=x,
                y=-28.0,
                vy=vy,
                vx=vx,
                radius=radius,
                rotation=self.rng.uniform(0, math.tau),
                spin=self.rng.uniform(-2.6, 2.6),
                wobble_phase=self.rng.uniform(0, math.tau),
            )
        )

    def spawn_powerup(self, x: Optional[float] = None, y: float = -30.0) -> None:
        kind = self.rng.choice(["flash_drive", "duster_star"])
        px = x if x is not None else self.rng.uniform(140, WIDTH - 140)
        self.items.append(
            FallingItem(
                kind=kind,
                x=float(px),
                y=float(y),
                vy=195.0,
                vx=0.0,
                radius=23,
                rotation=0.0,
                spin=2.8,
                wobble_phase=0.0,
            )
        )

    # -- Effects & State Transitions ----------------------------------------
    def _emit_sparkles(
        self,
        x: float,
        y: float,
        count: int,
        colors: Tuple[Tuple[int, int, int], ...],
        speed: float = 210.0,
        shape: str = "star",
    ) -> None:
        for _ in range(count):
            ang = self.rng.uniform(0, math.tau)
            mag = self.rng.uniform(speed * 0.35, speed)
            life = self.rng.uniform(0.38, 0.78)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * mag,
                    vy=math.sin(ang) * mag - 65.0,
                    color=self.rng.choice(colors),
                    size=self.rng.uniform(5.0, 10.5),
                    life=life,
                    max_life=life,
                    shape=shape,
                )
            )

    def _add_popup(self, text: str, x: float, y: float, color: Tuple[int, int, int]) -> None:
        cx = max(185.0, min(WIDTH - 185.0, x))
        cy = max(128.0, min(FLOOR_Y - 36.0, y))
        self.popups.append(FloatingText(text=text, x=cx, y=cy, color=color))

    def _trigger_shake(self, duration: float, intensity: float) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def _adjust_cleanliness(self, delta: float) -> None:
        self.cleanliness = max(0.0, min(MAX_CLEANLINESS, self.cleanliness + delta))
        if self.cleanliness >= MAX_CLEANLINESS and self.state == "PLAYING":
            self._enter_victory()

    def _enter_victory(self) -> None:
        self.state = "VICTORY"
        self.cleanliness = MAX_CLEANLINESS
        self.squad.overdrive_timer = 0.0
        self.sound.stop_bgm()
        # Turn all remaining falling mess into celebratory golden sparkles
        for item in self.items:
            self._emit_sparkles(item.x, item.y, 8, (GOLD, WHITE, CYAN_GLOW))
        self.items.clear()
        self.stains.clear()
        self._emit_sparkles(self.squad.x, self.squad.y - 140, 42, (GOLD, WHITE, EMERALD, CYAN_GLOW), speed=320.0)
        self._emit_sparkles(WIDTH * 0.35, 185.0, 18, (GOLD, WHITE, CYAN_GLOW), speed=220.0)
        self._emit_sparkles(WIDTH * 0.65, 185.0, 18, (GOLD, WHITE, CYAN_GLOW), speed=220.0)
        self._trigger_shake(0.22, 6.0)
        self.sound.play("stage_clear", volume=0.95)

    def _enter_gameover(self) -> None:
        self.state = "GAMEOVER"
        self.elapsed = GAME_DURATION_SEC
        self.sound.stop_bgm()
        self.sound.play("gameover", volume=0.9)

    # -- Input & Update Loop -------------------------------------------------
    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_r:
                    self.reset_game()
                elif event.key == pygame.K_v:
                    self.sound.toggle_mute()
                elif event.key == pygame.K_SPACE and self.state == "PLAYING":
                    if self.squad.trigger_sweep():
                        self.sound.play("broom_whoosh", volume=0.72)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == "PLAYING" and self.squad.trigger_sweep():
                    self.sound.play("broom_whoosh", volume=0.72)
        return True

    def update(self, dt: float) -> None:
        # Sunbeam dust motes always float gently
        for mote in self.sun_motes:
            mote[1] += mote[2] * dt
            mote[0] += math.sin(mote[3] + self.elapsed * 1.4) * 10.0 * dt
            if mote[1] > FLOOR_Y - 12:
                mote[1] = 112.0
                mote[0] = self.rng.uniform(50, WIDTH - 50)

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0.0:
                self.shake_intensity = 0.0
        if self.combo_pop_timer > 0.0:
            self.combo_pop_timer = max(0.0, self.combo_pop_timer - dt)
        if self.combo_decay_timer > 0.0:
            self.combo_decay_timer = max(0.0, self.combo_decay_timer - dt)
            if self.combo_decay_timer == 0.0:
                self.combo = 0
        if self.auto_sweep_sfx_cd > 0.0:
            self.auto_sweep_sfx_cd = max(0.0, self.auto_sweep_sfx_cd - dt)

        self.particles = [p for p in self.particles if p.update(dt)]
        self.popups = [p for p in self.popups if p.update(dt)]
        self.stains = [s for s in self.stains if s.update(dt)]

        if self.state == "VICTORY":
            # Keep celebratory golden sparkles twinkling around squad & banner
            if self.rng.random() < 0.36:
                self._emit_sparkles(
                    self.rng.uniform(self.squad.x - 190, self.squad.x + 190),
                    self.rng.uniform(self.squad.y - 265, self.squad.y - 45),
                    1,
                    (GOLD, WHITE, CYAN_GLOW),
                    speed=85.0,
                )
            if self.rng.random() < 0.26:
                self._emit_sparkles(
                    self.rng.uniform(WIDTH * 0.16, WIDTH * 0.84),
                    self.rng.uniform(125.0, 250.0),
                    1,
                    (GOLD, WHITE, CYAN_GLOW, EMERALD),
                    speed=65.0,
                )
            return

        if self.state != "PLAYING":
            return

        # Clock progression (4:00 PM -> 4:15 PM over 20s)
        self.elapsed += dt
        remaining = max(0.0, GAME_DURATION_SEC - self.elapsed)
        if 0.0 < remaining <= 5.0:
            whole_sec = int(math.ceil(remaining))
            if whole_sec != self.last_alarm_sec:
                self.last_alarm_sec = whole_sec
                self.sound.play("alarm_tick", volume=0.72)

        if self.elapsed >= GAME_DURATION_SEC:
            self._enter_gameover()
            return

        # Player input movement
        keys = pygame.key.get_pressed()
        move_dir = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move_dir -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move_dir += 1
        self.squad.update(dt, move_dir)

        # Spawn falling mess & periodic golden power-ups
        progress = self.elapsed / GAME_DURATION_SEC
        self.spawn_timer -= dt
        if self.spawn_timer <= 0.0:
            self._spawn_random_item()
            base_interval = 0.68 - 0.24 * progress
            self.spawn_timer = max(0.36, base_interval + self.rng.uniform(-0.10, 0.10))

        self.powerup_timer -= dt
        if self.powerup_timer <= 0.0:
            self.spawn_powerup()
            self.sound.play("powerup_spawn", volume=0.72)
            self.powerup_timer = self.rng.uniform(9.0, 12.0)

        # Collision & Floor checks
        catch_rect = self.squad.catch_zone_rect()
        sweep_rect = self.squad.sweep_arc_rect()
        body_rect = self.squad.body_hazard_rect()
        sweep_active = self.squad.is_sweeping or self.squad.is_overdrive

        for item in self.items:
            if not item.alive:
                continue

            item.wobble_phase += dt * 3.5
            item.x += (item.vx + math.sin(item.wobble_phase) * 22.0) * dt
            item.x = max(56.0, min(WIDTH - 56.0, item.x))
            item.y += item.vy * dt
            item.rotation += item.spin * dt

            irect = item.rect

            # 1) Power-ups (catchable by center catch zone or squad body)
            if item.is_powerup:
                if catch_rect.colliderect(irect) or body_rect.colliderect(irect):
                    item.alive = False
                    self.squad.activate_overdrive()
                    self.combo += 1
                    self.combo_pop_timer = 0.25
                    self.combo_decay_timer = 1.6
                    self.sound.play("powerup", volume=0.92)
                    self._emit_sparkles(item.x, item.y, 24, (GOLD, WHITE, CYAN_GLOW), speed=260.0)
                    self._add_popup("MAGICAL BROOM OVERDRIVE!", item.x, item.y - 18, GOLD)
                    continue

            # 2) Hazards (Tangled Cables & Glitching PCs)
            elif item.is_hazard:
                if sweep_active and sweep_rect.colliderect(irect):
                    item.alive = False
                    self.combo += 1
                    self.combo_pop_timer = 0.22
                    self.combo_decay_timer = 1.6
                    if self.auto_sweep_sfx_cd <= 0.0:
                        self.sound.play("broom_swat", volume=0.85)
                        self.auto_sweep_sfx_cd = 0.10
                    self._emit_sparkles(item.x, item.y, 18, (GOLD, CYAN_GLOW, WHITE), speed=240.0)
                    self._trigger_shake(0.11, 4.5)
                    self._add_popup("+10% CLEAN!  UNTANGLED!", item.x, item.y, CYAN_GLOW)
                    self._adjust_cleanliness(10.0)
                    if self.state != "PLAYING":
                        break
                    continue

                if body_rect.colliderect(irect):
                    item.alive = False
                    self.combo = 0
                    self.squad.apply_stun()
                    self.sound.play("stun_zap", volume=0.88)
                    self._trigger_shake(0.20, 7.0)
                    self._emit_sparkles(item.x, item.y, 12, (ALERT_RED, ALERT_ORANGE), speed=160.0, shape="spark")
                    self._add_popup("-10% TANGLED!", item.x, item.y, ALERT_RED)
                    self._adjust_cleanliness(-10.0)
                    continue

            # 3) Common Collectibles (Crumpled Paper & Dust Bunnies)
            else:
                if catch_rect.colliderect(irect):
                    item.alive = False
                    self.combo += 1
                    self.combo_pop_timer = 0.20
                    self.combo_decay_timer = 1.6
                    self.sound.play("catch_trash", volume=0.82)
                    self._emit_sparkles(item.x, item.y, 12, (GOLD, EMERALD, WHITE), speed=175.0)
                    self._add_popup("+6% CLEAN!", item.x, item.y, EMERALD)
                    self._adjust_cleanliness(6.0)
                    if self.state != "PLAYING":
                        break
                    continue

            # 4) Floor impact
            if item.y + item.radius >= FLOOR_Y:
                item.alive = False
                if item.is_powerup:
                    self._emit_sparkles(item.x, FLOOR_Y - 8, 8, (GOLD, WHITE), speed=110.0)
                elif item.is_hazard:
                    self.combo = 0
                    self.combo_decay_timer = 0.0
                    self.stains.append(FloorStain(x=item.x, y=FLOOR_Y + 8, kind="scorch", radius=26))
                    self.sound.play("splat", volume=0.85)
                    self._trigger_shake(0.18, 6.5)
                    self._emit_sparkles(item.x, FLOOR_Y - 10, 12, (ALERT_RED, ALERT_ORANGE), speed=170.0, shape="spark")
                    self._add_popup("-10% FLOOR HIT!", item.x, FLOOR_Y - 36, ALERT_RED)
                    self._adjust_cleanliness(-10.0)
                else:
                    self.combo = 0
                    self.combo_decay_timer = 0.0
                    self.stains.append(FloorStain(x=item.x, y=FLOOR_Y + 8, kind="dust", radius=22))
                    self.sound.play("splat", volume=0.72)
                    self._emit_sparkles(item.x, FLOOR_Y - 8, 7, ((168, 154, 182), (120, 110, 134)), speed=120.0, shape="circle")
                    self._add_popup("-6% MESS!", item.x, FLOOR_Y - 32, ALERT_ORANGE)
                    self._adjust_cleanliness(-6.0)

        self.items = [it for it in self.items if it.alive]

    # -- Rendering -----------------------------------------------------------
    def _format_lab_clock(self) -> Tuple[str, bool]:
        progress = min(1.0, max(0.0, self.elapsed / GAME_DURATION_SEC))
        minute = min(15, int(progress * 15.0))
        remaining = max(0.0, GAME_DURATION_SEC - self.elapsed)
        is_urgent = self.state == "PLAYING" and remaining <= URGENT_REMAINING_SEC
        return f"4:{minute:02d} PM", is_urgent

    def _draw_hud(self, now: float) -> None:
        # Three top HUD cards with clean 12 px gaps (16 .. 516 | 528 .. 752 | 764 .. 1264)
        # Top-Left: LAB CLEANLINESS METER + Combo Counter
        left_panel = pygame.Rect(16, 12, 500, 78)
        draw_retro_panel(self.screen, left_panel, fill_color=HUD_NAVY, border_color=HUD_BORDER)
        pct = int(round(self.cleanliness))
        draw_outlined_text(
            self.screen,
            self.font_hud_label,
            f"LAB CLEANLINESS: {pct}%",
            WHITE,
            (left_panel.x + 14, left_panel.y + 10),
        )

        bar_bg = pygame.Rect(left_panel.x + 14, left_panel.y + 34, left_panel.width - 28, 26)
        pygame.draw.rect(self.screen, HUD_DARK, bar_bg, border_radius=7)
        fill_w = int((bar_bg.width - 4) * (self.cleanliness / MAX_CLEANLINESS))
        if fill_w > 0:
            fill_rect = pygame.Rect(bar_bg.x + 2, bar_bg.y + 2, fill_w, bar_bg.height - 4)
            bar_col = EMERALD if pct >= 50 else (112, 224, 92) if pct >= 25 else ALERT_ORANGE
            pygame.draw.rect(self.screen, bar_col, fill_rect, border_radius=5)
            # Highlight gloss
            pygame.draw.rect(
                self.screen,
                (172, 255, 198),
                (fill_rect.x + 4, fill_rect.y + 3, max(0, fill_rect.width - 8), 6),
                border_radius=3,
            )
            if fill_w > 18:
                draw_star(self.screen, GOLD, fill_rect.right - 6, fill_rect.centery, 8, 3.2, angle=now * 5.0)
        pygame.draw.rect(self.screen, WHITE, bar_bg, width=2, border_radius=7)

        if self.combo >= 2:
            combo_x = left_panel.x + 12
            combo_y = left_panel.bottom + 8 - (4 if self.combo_pop_timer > 0 else 0)
            combo_pill = pygame.Rect(combo_x, combo_y, 160, 30)
            draw_retro_panel(self.screen, combo_pill, fill_color=HUD_BLUE, border_color=GOLD, shadow_offset=3, radius=8)
            draw_outlined_text(
                self.screen,
                self.font_popup,
                f"COMBO x{self.combo}",
                GOLD,
                combo_pill.center,
                anchor="center",
            )

        # Top-Center: LAB CLOCK (+ CLEARED! badge when stage cleared)
        clock_str, is_urgent = self._format_lab_clock()
        pulse_on = is_urgent and (int(now * 6) % 2 == 0)
        clock_panel = pygame.Rect(528, 12, 224, 78)
        draw_retro_panel(
            self.screen,
            clock_panel,
            fill_color=(122, 22, 34) if pulse_on else HUD_NAVY,
            border_color=EMERALD if self.state == "VICTORY" else (ALERT_RED if is_urgent else HUD_BORDER),
        )
        draw_outlined_text(
            self.screen,
            self.font_hud_label,
            "LAB CLOCK",
            GOLD if not is_urgent else (255, 190, 190),
            (clock_panel.centerx, clock_panel.y + 17),
            anchor="center",
        )
        draw_outlined_text(
            self.screen,
            self.font_clock,
            clock_str,
            EMERALD if self.state == "VICTORY" else (ALERT_RED if pulse_on else WHITE),
            (clock_panel.centerx, clock_panel.y + 49),
            anchor="center",
        )
        if self.state == "VICTORY":
            cleared_badge = pygame.Rect(clock_panel.centerx - 56, clock_panel.bottom + 6, 112, 22)
            draw_retro_panel(
                self.screen,
                cleared_badge,
                fill_color=EMERALD_DARK,
                border_color=GOLD,
                shadow_offset=2,
                radius=7,
            )
            draw_outlined_text(
                self.screen,
                self.font_hud_label,
                "CLEARED!",
                GOLD,
                cleared_badge.center,
                outline_px=1,
                anchor="center",
            )

        # Top-Right: SQUAD STATUS + [MUTED] + Overdrive Badge
        right_panel = pygame.Rect(764, 12, 500, 78)
        draw_retro_panel(self.screen, right_panel, fill_color=HUD_NAVY, border_color=HUD_BORDER)
        draw_outlined_text(
            self.screen,
            self.font_hud_label,
            "SQUAD STATUS",
            GOLD,
            (right_panel.x + 14, right_panel.y + 10),
        )
        if self.sound.muted:
            draw_outlined_text(
                self.screen,
                self.font_hud_label,
                "[MUTED]",
                ALERT_RED,
                (right_panel.right - 14, right_panel.y + 10),
                anchor="topright",
            )
        else:
            if self.state == "VICTORY":
                status_txt = "SPOTLESS!"
                status_col = EMERALD
            elif self.squad.is_overdrive:
                status_txt = "OVERDRIVE!"
                status_col = CYAN_GLOW
            else:
                status_txt = "SFX ON"
                status_col = (168, 232, 255)
            draw_outlined_text(
                self.screen,
                self.font_hud_label,
                status_txt,
                status_col,
                (right_panel.right - 14, right_panel.y + 10),
                anchor="topright",
            )

        draw_outlined_text(
            self.screen,
            self.font_hud_label,
            "CLEANERS: PATRICA • JEED • JOVELYN & CREW",
            WHITE,
            (right_panel.centerx, right_panel.y + 48),
            anchor="center",
        )

        # Overdrive active timer pill right below top-right HUD
        if self.squad.is_overdrive and self.state == "PLAYING":
            od_rect = pygame.Rect(right_panel.right - 290, right_panel.bottom + 8, 290, 30)
            draw_retro_panel(self.screen, od_rect, fill_color=(142, 92, 10), border_color=GOLD, shadow_offset=3, radius=8)
            draw_outlined_text(
                self.screen,
                self.font_hud_label,
                f"BROOM OVERDRIVE! {self.squad.overdrive_timer:0.1f}s",
                WHITE,
                od_rect.center,
                anchor="center",
            )

    def _draw_overlays(self, now: float) -> None:
        if self.state == "VICTORY":
            banner = pygame.Rect(WIDTH // 2 - 430, 134, 860, 108)
            draw_retro_panel(self.screen, banner, fill_color=(20, 62, 120), border_color=GOLD, shadow_offset=6, radius=14)
            draw_outlined_text(
                self.screen,
                self.font_banner,
                "LAB SPOTLESS! — MEMORY FRAME #3 SAVED",
                GOLD,
                (banner.centerx, banner.y + 38),
                anchor="center",
            )
            draw_outlined_text(
                self.screen,
                self.font_sub,
                "Press [R] to Replay",
                WHITE,
                (banner.centerx, banner.y + 79),
                anchor="center",
            )

        elif self.state == "GAMEOVER":
            dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            dim.fill((18, 16, 36, 130))
            self.screen.blit(dim, (0, 0))

            card = pygame.Rect(WIDTH // 2 - 430, 134, 860, 118)
            draw_retro_panel(self.screen, card, fill_color=(110, 24, 38), border_color=GOLD, shadow_offset=7, radius=14)
            draw_outlined_text(
                self.screen,
                self.font_banner,
                "OVERTIME! STILL MESSY",
                WHITE,
                (card.centerx, card.y + 40),
                anchor="center",
            )
            draw_outlined_text(
                self.screen,
                self.font_sub,
                f"Final Cleanliness: {int(round(self.cleanliness))}%  •  Press [R] to Try Again",
                GOLD,
                (card.centerx, card.y + 84),
                anchor="center",
            )

    def _draw_particles(
        self,
        surface: pygame.Surface,
        now: float,
        offset: Tuple[int, int] = (0, 0),
    ) -> None:
        ox, oy = offset
        for p in self.particles:
            ratio = max(0.0, p.life / p.max_life)
            sz = max(1.5, p.size * ratio)
            px, py = p.x + ox, p.y + oy
            if p.shape == "star":
                draw_star(surface, p.color, px, py, sz, sz * 0.42, angle=now * 6.0)
            elif p.shape == "spark":
                pygame.draw.rect(surface, p.color, (int(px - sz / 2), int(py - sz / 2), int(sz), int(sz)))
            else:
                pygame.draw.circle(surface, p.color, (int(px), int(py)), int(sz))

    def draw(self) -> None:
        now = pygame.time.get_ticks() / 1000.0
        canvas = self.world_canvas
        canvas.blit(self.backdrop, (0, 0))

        # Afternoon sunbeam dust motes
        for mx, my, _, phase in self.sun_motes:
            alpha_r = 2 + int(abs(math.sin(now * 2.0 + phase)) * 2)
            pygame.draw.circle(canvas, SUN_WHITE, (int(mx), int(my)), alpha_r)

        # Temporary floor stains
        for stain in self.stains:
            fade = max(0.0, min(1.0, stain.life / stain.max_life))
            s_surf = pygame.Surface((stain.radius * 2 + 12, 24), pygame.SRCALPHA)
            col = (140, 128, 158, int(170 * fade)) if stain.kind == "dust" else (64, 52, 58, int(190 * fade))
            pygame.draw.ellipse(s_surf, col, (6, 4, stain.radius * 2, 16))
            canvas.blit(s_surf, (int(stain.x - stain.radius - 6), int(stain.y - 8)))

        # Squad
        self.squad.draw(canvas, now, self.state)

        # Falling items
        for item in self.items:
            draw_falling_item(canvas, item, now)

        # Particles drawn on world canvas during active gameplay/gameover
        if self.state != "VICTORY":
            self._draw_particles(canvas, now)

        # Floating popups
        for pop in self.popups:
            draw_outlined_text(
                canvas,
                self.font_popup,
                pop.text,
                pop.color,
                (int(pop.x), int(pop.y)),
                anchor="center",
            )

        # Apply screen shake on world canvas before crisp HUD/overlays
        shake_x = 0
        shake_y = 0
        if self.shake_timer > 0.0:
            shake_x = int(self.rng.uniform(-self.shake_intensity, self.shake_intensity))
            shake_y = int(self.rng.uniform(-self.shake_intensity, self.shake_intensity))

        self.screen.fill(INK_BLACK)
        self.screen.blit(canvas, (shake_x, shake_y))

        # Top HUD & Overlays
        self._draw_hud(now)
        self._draw_overlays(now)

        # Celebratory star/sparkle particles in front of the victory banner
        if self.state == "VICTORY":
            self._draw_particles(self.screen, now, offset=(shake_x, shake_y))

        # Minimal controls hint centered on the floor strip
        if self.state == "PLAYING":
            footer_text = "[A]/[D] MOVE   •   [SPACE] SWEEP"
            draw_outlined_text(
                self.screen,
                self.font_footer,
                footer_text,
                WHITE,
                (WIDTH // 2, HEIGHT - 16),
                anchor="center",
            )

        pygame.display.flip()

    def run(self) -> None:
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            running = self.handle_events()
            if not running:
                break
            self.update(dt)
            self.draw()
        pygame.quit()


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    game = LabCleanersGame(base_dir)
    game.run()


if __name__ == "__main__":
    main()
