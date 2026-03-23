from __future__ import annotations

import argparse
import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT / "assets"
BACKGROUND_DIR = ASSETS_DIR / "backgrounds"
BOOKLET_DIR = ASSETS_DIR / "booklet"
OUTPUT_DIR = ASSETS_DIR / "generated"
PROMPTS_DIR = ROOT / "prompts"

OUTPUT_SIZE = (1080, 1920)
OUTPUT_RATIO = OUTPUT_SIZE[0] / OUTPUT_SIZE[1]
BOOKLET_CANVAS = (1000, 1800)
BOOKLET_HOLE = (500, 300)

FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


@dataclass(frozen=True)
class VariantSpec:
    filename: str
    background: str
    focus_x: float
    focus_y: float
    crop_scale: float
    anchor_x: float
    anchor_y: float
    book_height: float
    angle: float
    shear_x: float
    shear_y: float
    support_style: str
    support_orientation: str
    support_tone: str
    light_style: str
    description: str


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def ensure_dirs() -> None:
    for directory in (BOOKLET_DIR, OUTPUT_DIR, PROMPTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def fit_text(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int], max_size: int) -> ImageFont.FreeTypeFont:
    for size in range(max_size, 10, -2):
        chosen = font(FONT_BOLD, size)
        bbox = draw.multiline_textbbox((0, 0), text, font=chosen, spacing=size * 0.18, align="center")
        if bbox[2] - bbox[0] <= box[0] and bbox[3] - bbox[1] <= box[1]:
            return chosen
    return font(FONT_BOLD, 18)


def draw_flower(draw: ImageDraw.ImageDraw, center: tuple[int, int], radius: int, rotation: float = 0.0) -> None:
    cx, cy = center
    petal_color = (255, 248, 250, 255)
    center_color = (236, 111, 113, 255)
    outline_color = (181, 111, 211, 255)
    for petal in range(5):
        angle = rotation + math.tau * petal / 5.0
        px = cx + math.cos(angle) * radius * 0.72
        py = cy + math.sin(angle) * radius * 0.72
        draw.ellipse(
            (
                px - radius * 0.62,
                py - radius * 0.46,
                px + radius * 0.62,
                py + radius * 0.46,
            ),
            fill=petal_color,
            outline=outline_color,
            width=max(1, radius // 9),
        )
    draw.ellipse((cx - radius * 0.28, cy - radius * 0.28, cx + radius * 0.28, cy + radius * 0.28), fill=center_color)


def draw_sparkle(draw: ImageDraw.ImageDraw, center: tuple[int, int], radius: int, color: tuple[int, int, int, int]) -> None:
    cx, cy = center
    draw.line((cx - radius, cy, cx + radius, cy), fill=color, width=max(1, radius // 3))
    draw.line((cx, cy - radius, cx, cy + radius), fill=color, width=max(1, radius // 3))
    draw.line((cx - radius * 0.6, cy - radius * 0.6, cx + radius * 0.6, cy + radius * 0.6), fill=color, width=1)
    draw.line((cx - radius * 0.6, cy + radius * 0.6, cx + radius * 0.6, cy - radius * 0.6), fill=color, width=1)


def draw_swallow(draw: ImageDraw.ImageDraw, center: tuple[int, int], scale: float, color: tuple[int, int, int, int]) -> None:
    cx, cy = center
    wing = [
        (cx - 120 * scale, cy),
        (cx - 28 * scale, cy - 22 * scale),
        (cx + 5 * scale, cy - 10 * scale),
        (cx - 48 * scale, cy + 5 * scale),
    ]
    wing2 = [
        (cx + 120 * scale, cy),
        (cx + 28 * scale, cy - 22 * scale),
        (cx - 5 * scale, cy - 10 * scale),
        (cx + 48 * scale, cy + 5 * scale),
    ]
    tail = [
        (cx - 24 * scale, cy + 10 * scale),
        (cx, cy + 62 * scale),
        (cx + 24 * scale, cy + 10 * scale),
        (cx, cy + 20 * scale),
    ]
    body = [
        (cx - 46 * scale, cy - 4 * scale),
        (cx, cy - 32 * scale),
        (cx + 46 * scale, cy - 4 * scale),
        (cx, cy + 14 * scale),
    ]
    draw.polygon(wing, fill=color)
    draw.polygon(wing2, fill=color)
    draw.polygon(body, fill=color)
    draw.polygon(tail, fill=color)


def draw_logo(draw: ImageDraw.ImageDraw, origin: tuple[int, int], scale: float, color: tuple[int, int, int, int]) -> None:
    ox, oy = origin
    box = (ox, oy, ox + 115 * scale, oy + 115 * scale)
    width = max(2, int(scale * 7))
    draw.rounded_rectangle(box, radius=18 * scale, outline=color, width=width)
    draw.arc((ox + 18 * scale, oy + 18 * scale, ox + 94 * scale, oy + 94 * scale), start=205, end=35, fill=color, width=width)
    draw.line((ox + 72 * scale, oy + 44 * scale, ox + 98 * scale, oy + 54 * scale), fill=color, width=width)
    draw.line((ox + 62 * scale, oy + 84 * scale, ox + 96 * scale, oy + 62 * scale), fill=color, width=width)
    draw.ellipse((ox + 42 * scale, oy + 46 * scale, ox + 56 * scale, oy + 60 * scale), fill=color)


def create_booklet_reference() -> Path:
    ensure_dirs()
    output_path = BOOKLET_DIR / "booklet_reference.png"
    if output_path.exists():
        return output_path

    img = Image.new("RGBA", BOOKLET_CANVAS, (0, 0, 0, 0))
    mask = Image.new("L", BOOKLET_CANVAS, 0)
    mask_draw = ImageDraw.Draw(mask)
    body_left, body_right = 165, 835
    body_top, body_bottom = 280, 1680

    mask_draw.rounded_rectangle((body_left, body_top, body_right, body_bottom), radius=80, fill=255)
    mask_draw.ellipse((body_left, 50, body_right, 650), fill=255)
    mask_draw.rectangle((body_left, body_top, body_right, 350), fill=255)
    mask_draw.ellipse((BOOKLET_HOLE[0] - 120, BOOKLET_HOLE[1] - 120, BOOKLET_HOLE[0] + 120, BOOKLET_HOLE[1] + 120), fill=0)

    orange = Image.new("RGBA", BOOKLET_CANVAS, (244, 105, 47, 255))
    img = Image.composite(orange, img, mask)

    clipped = Image.new("RGBA", BOOKLET_CANVAS, (0, 0, 0, 0))
    draw = ImageDraw.Draw(clipped)

    top_band = [(120, 40), (880, 40), (860, 500), (500, 420), (140, 520)]
    draw.polygon(top_band, fill=(244, 170, 220, 255))
    draw.polygon([(105, 1450), (260, 1610), (310, 1785), (105, 1785)], fill=(104, 73, 205, 255))
    draw.polygon([(895, 1450), (740, 1610), (690, 1785), (895, 1785)], fill=(104, 73, 205, 255))
    draw.polygon([(130, 1510), (250, 1580), (290, 1715), (130, 1715)], fill=(255, 223, 199, 255))
    draw.polygon([(870, 1510), (750, 1580), (710, 1715), (870, 1715)], fill=(255, 223, 199, 255))
    draw.polygon([(140, 1525), (240, 1565), (275, 1690), (145, 1675)], fill=(246, 167, 199, 255))
    draw.polygon([(860, 1525), (760, 1565), (725, 1690), (855, 1675)], fill=(246, 167, 199, 255))

    for coords in ((210, 168), (340, 138), (650, 136), (790, 168), (255, 320), (738, 312)):
        draw_flower(draw, coords, 40, rotation=0.5)
    for coords in ((175, 245), (815, 255), (598, 236), (402, 238)):
        draw_flower(draw, coords, 26, rotation=0.1)

    for points in (
        [(135, 215), (205, 190), (260, 202), (315, 170)],
        [(865, 215), (795, 190), (740, 202), (685, 170)],
        [(145, 350), (220, 320), (280, 336), (335, 300)],
        [(855, 350), (780, 320), (720, 336), (665, 300)],
    ):
        draw.line(points, fill=(111, 80, 205, 255), width=8, joint="curve")
        for px, py in points[1:-1]:
            draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=(111, 80, 205, 255))

    draw_logo(draw, (260, 740), 0.82, (35, 32, 31, 255))
    brand_font = font(FONT_BOLD, 72)
    draw.text((408, 772), "DODO\nPIZZA", font=brand_font, fill=(35, 32, 31, 255), spacing=2, align="left")
    micro_font = font(FONT_REGULAR, 25)
    draw.text((410, 924), "КАЗАХСТАН", font=micro_font, fill=(35, 32, 31, 180))

    message = "НАУРЫЗ\nМЕЙРАМЫ\nҚҰТТЫ\nБОЛСЫН!"
    message_font = fit_text(draw, message, (510, 520), 110)
    text_box = draw.multiline_textbbox((0, 0), message, font=message_font, spacing=int(message_font.size * 0.18), align="center")
    tw = text_box[2] - text_box[0]
    th = text_box[3] - text_box[1]
    text_x = 500 - tw / 2
    text_y = 1020
    draw.multiline_text(
        (text_x, text_y),
        message,
        font=message_font,
        fill=(255, 255, 255, 255),
        spacing=int(message_font.size * 0.18),
        align="center",
    )
    for sparkle_pos in ((205, 1110), (785, 1120), (220, 1270), (770, 1295)):
        draw_sparkle(draw, sparkle_pos, 18, (255, 204, 243, 255))

    draw_swallow(draw, (660, 1490), 1.05, (46, 43, 46, 220))

    clipped = Image.composite(clipped, Image.new("RGBA", BOOKLET_CANVAS, (0, 0, 0, 0)), mask)
    img = Image.alpha_composite(img, clipped)

    edge = Image.new("RGBA", BOOKLET_CANVAS, (0, 0, 0, 0))
    edge_draw = ImageDraw.Draw(edge)
    edge_draw.rounded_rectangle((body_left, body_top, body_right, body_bottom), radius=80, outline=(255, 255, 255, 34), width=8)
    edge_draw.arc((body_left, 50, body_right, 650), start=180, end=360, fill=(255, 255, 255, 34), width=8)
    edge_draw.ellipse((BOOKLET_HOLE[0] - 124, BOOKLET_HOLE[1] - 124, BOOKLET_HOLE[0] + 124, BOOKLET_HOLE[1] + 124), outline=(255, 255, 255, 56), width=10)
    img = Image.alpha_composite(img, edge)

    grain = Image.effect_noise(BOOKLET_CANVAS, 7).convert("L")
    grain = ImageOps.colorize(grain, black=(235, 235, 235), white=(255, 255, 255)).convert("RGBA")
    grain.putalpha(mask.point(lambda value: 18 if value else 0))
    img = Image.alpha_composite(img, grain)

    img.save(output_path)
    return output_path


def crop_background(source: Image.Image, focus_x: float, focus_y: float, crop_scale: float) -> Image.Image:
    width, height = source.size
    max_crop_width = min(width, height * OUTPUT_RATIO)
    max_crop_height = max_crop_width / OUTPUT_RATIO
    crop_width = int(max_crop_width * crop_scale)
    crop_height = int(max_crop_height * crop_scale)
    crop_width = max(crop_width, int(width * 0.35))
    crop_height = max(crop_height, int(crop_width / OUTPUT_RATIO))
    crop_width = min(crop_width, width)
    crop_height = min(crop_height, height)

    focus_px = int(width * focus_x)
    focus_py = int(height * focus_y)
    left = max(0, min(width - crop_width, focus_px - crop_width // 2))
    top = max(0, min(height - crop_height, focus_py - crop_height // 2))
    cropped = source.crop((left, top, left + crop_width, top + crop_height))
    return cropped.resize(OUTPUT_SIZE, Image.Resampling.LANCZOS)


def grade_background(image: Image.Image, style: str) -> tuple[Image.Image, tuple[int, int]]:
    graded = image.convert("RGB")
    shadow_offset = (10, 18)
    gradient_lr = Image.linear_gradient("L").transpose(Image.Transpose.ROTATE_90).resize(OUTPUT_SIZE)
    gradient_tb = Image.linear_gradient("L").resize(OUTPUT_SIZE)
    if style == "hard_sun_left":
        graded = ImageEnhance.Contrast(graded).enhance(1.12)
        graded = ImageEnhance.Color(graded).enhance(1.08)
        overlay = Image.new("RGBA", OUTPUT_SIZE, (255, 235, 198, 0))
        mask = ImageOps.invert(gradient_lr).point(lambda value: int(value * 0.14))
        overlay.putalpha(mask)
        graded = Image.alpha_composite(graded.convert("RGBA"), overlay).convert("RGB")
        shadow_offset = (22, 26)
    elif style == "hard_sun_right":
        graded = ImageEnhance.Contrast(graded).enhance(1.1)
        graded = ImageEnhance.Color(graded).enhance(1.05)
        overlay = Image.new("RGBA", OUTPUT_SIZE, (255, 240, 205, 0))
        mask = gradient_lr.point(lambda value: int(value * 0.14))
        overlay.putalpha(mask)
        graded = Image.alpha_composite(graded.convert("RGBA"), overlay).convert("RGB")
        shadow_offset = (18, 22)
    elif style == "soft_cloudy":
        graded = ImageEnhance.Contrast(graded).enhance(0.98)
        graded = ImageEnhance.Color(graded).enhance(0.96)
        graded = graded.filter(ImageFilter.GaussianBlur(radius=0.3))
        shadow_offset = (8, 10)
    elif style == "warm_evening":
        graded = ImageEnhance.Color(graded).enhance(1.04)
        overlay = Image.new("RGBA", OUTPUT_SIZE, (255, 187, 122, 0))
        mask = ImageChops.multiply(ImageOps.invert(gradient_lr), gradient_tb).point(lambda value: int(value * 0.09))
        overlay.putalpha(mask)
        graded = Image.alpha_composite(graded.convert("RGBA"), overlay).convert("RGB")
        graded = ImageEnhance.Contrast(graded).enhance(1.05)
        shadow_offset = (14, 22)
    elif style == "cool_shade":
        overlay = Image.new("RGBA", OUTPUT_SIZE, (126, 158, 198, 0))
        mask = Image.new("L", OUTPUT_SIZE, 0)
        ImageDraw.Draw(mask).rectangle((0, 0, OUTPUT_SIZE[0], OUTPUT_SIZE[1]), fill=35)
        overlay.putalpha(mask)
        graded = Image.alpha_composite(graded.convert("RGBA"), overlay).convert("RGB")
        graded = ImageEnhance.Contrast(graded).enhance(1.04)
        shadow_offset = (10, 18)

    return graded, shadow_offset


def vignette(image: Image.Image) -> Image.Image:
    width, height = image.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((-width * 0.1, -height * 0.05, width * 1.1, height * 1.05), fill=190)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=120))
    overlay = Image.new("RGBA", image.size, (8, 8, 8, 0))
    overlay.putalpha(ImageOps.invert(mask).point(lambda value: int(value * 0.42)))
    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def build_affine_frame(booklet: Image.Image, spec: VariantSpec) -> tuple[Image.Image, Image.Image]:
    target_height = OUTPUT_SIZE[1] * max(spec.book_height * 1.1, spec.book_height + 0.02)
    scale = target_height / booklet.height
    skew_x = spec.shear_x
    skew_y = spec.shear_y
    angle = math.radians(spec.angle)

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    matrix = [
        [scale * (cos_a - sin_a * skew_y), scale * (cos_a * skew_x - sin_a), 0.0],
        [scale * (sin_a + cos_a * skew_y), scale * (sin_a * skew_x + cos_a), 0.0],
        [0.0, 0.0, 1.0],
    ]

    hole_source = BOOKLET_HOLE
    anchor = (OUTPUT_SIZE[0] * spec.anchor_x, OUTPUT_SIZE[1] * spec.anchor_y)
    translated_x = anchor[0] - (matrix[0][0] * hole_source[0] + matrix[0][1] * hole_source[1])
    translated_y = anchor[1] - (matrix[1][0] * hole_source[0] + matrix[1][1] * hole_source[1])
    matrix[0][2] = translated_x
    matrix[1][2] = translated_y

    det = matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
    inverse = [
        matrix[1][1] / det,
        -matrix[0][1] / det,
        (matrix[0][1] * matrix[1][2] - matrix[1][1] * matrix[0][2]) / det,
        -matrix[1][0] / det,
        matrix[0][0] / det,
        (matrix[1][0] * matrix[0][2] - matrix[0][0] * matrix[1][2]) / det,
    ]

    transformed = booklet.transform(
        OUTPUT_SIZE,
        Image.Transform.AFFINE,
        inverse,
        resample=Image.Resampling.BICUBIC,
        fillcolor=(0, 0, 0, 0),
    )
    return transformed, transformed.getchannel("A")


def tone_color(name: str) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
    palette = {
        "matte_black": ((40, 40, 43, 255), (86, 86, 92, 255)),
        "graphite": ((71, 73, 78, 255), (125, 127, 131, 255)),
        "brown": ((81, 60, 44, 255), (131, 100, 75, 255)),
        "bronze": ((78, 67, 50, 255), (142, 121, 88, 255)),
        "rust": ((104, 86, 74, 255), (159, 131, 111, 255)),
    }
    return palette[name]


def normalize_box(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = box
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def draw_support_layer(spec: VariantSpec, hole_center: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    behind = Image.new("RGBA", OUTPUT_SIZE, (0, 0, 0, 0))
    front = Image.new("RGBA", OUTPUT_SIZE, (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(behind)
    fdraw = ImageDraw.Draw(front)
    base, highlight = tone_color(spec.support_tone)
    cx, cy = hole_center
    direction = 1 if spec.support_orientation == "right" else -1

    if spec.support_style == "lever_plate":
        plate = (cx - 62, cy - 118, cx + 62, cy + 204)
        bdraw.rounded_rectangle(plate, radius=34, fill=(base[0], base[1], base[2], 205))
        for px, py in ((cx - 30, cy - 82), (cx + 30, cy - 82), (cx - 30, cy + 160), (cx + 30, cy + 160)):
            bdraw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=(190, 190, 195, 255))
        arm = [
            (cx - direction * 4, cy - 20),
            (cx + direction * 156, cy - 38),
            (cx + direction * 198, cy - 24),
            (cx + direction * 112, cy + 6),
            (cx - direction * 4, cy + 20),
        ]
        fdraw.rounded_rectangle((cx - 18, cy - 26, cx + 18, cy + 26), radius=14, fill=base)
        fdraw.polygon(arm, fill=base)
        fdraw.line((cx + direction * 18, cy - 12, cx + direction * 146, cy - 24), fill=highlight, width=4)
    elif spec.support_style == "rod":
        bdraw.rounded_rectangle((cx - 46, cy - 86, cx + 46, cy + 112), radius=28, fill=(base[0], base[1], base[2], 148))
        fdraw.rounded_rectangle(normalize_box((cx - 14, cy - 20, cx + direction * 156, cy + 20)), radius=20, fill=base)
        fdraw.rounded_rectangle(normalize_box((cx - 10, cy - 14, cx + direction * 116, cy - 6)), radius=4, fill=highlight)
    elif spec.support_style == "hook":
        bdraw.rounded_rectangle((cx - 38, cy - 108, cx + 38, cy + 86), radius=22, fill=(base[0], base[1], base[2], 160))
        fdraw.rounded_rectangle((cx - 12, cy - 18, cx + 12, cy + 70), radius=12, fill=base)
        hook_box = normalize_box((cx - 8, cy - 8, cx + direction * 136, cy + 138))
        fdraw.arc(hook_box, start=180 if direction > 0 else 0, end=310 if direction > 0 else 130, fill=base, width=18)
        highlight_box = normalize_box((cx + direction * 68 - 40, cy + 52, cx + direction * 68 + 40, cy + 136))
        fdraw.arc(highlight_box, start=20, end=230, fill=highlight, width=4)
    elif spec.support_style == "knob":
        bdraw.rounded_rectangle((cx - 42, cy - 96, cx + 42, cy + 96), radius=26, fill=(base[0], base[1], base[2], 170))
        fdraw.ellipse((cx - 48, cy - 48, cx + 48, cy + 48), fill=base)
        fdraw.ellipse((cx - 28, cy - 28, cx + 18, cy + 18), fill=highlight)
    elif spec.support_style == "scroll":
        bdraw.rounded_rectangle((cx - 26, cy - 108, cx + 26, cy + 108), radius=18, fill=(base[0], base[1], base[2], 150))
        fdraw.rounded_rectangle((cx - 10, cy - 18, cx + 10, cy + 96), radius=10, fill=base)
        left_arc = (cx - 102, cy - 70, cx - 6, cy + 26)
        right_arc = (cx + 6, cy - 70, cx + 102, cy + 26)
        fdraw.arc(left_arc, start=15, end=290, fill=base, width=14)
        fdraw.arc(right_arc, start=250, end=165, fill=base, width=14)
        fdraw.arc((cx - 72, cy + 14, cx + 4, cy + 92), start=210, end=20, fill=highlight, width=4)
        fdraw.arc((cx - 4, cy + 14, cx + 72, cy + 92), start=160, end=330, fill=highlight, width=4)
    elif spec.support_style == "latch":
        bdraw.rounded_rectangle((cx - 82, cy - 108, cx + 82, cy + 108), radius=22, fill=(base[0], base[1], base[2], 175))
        fdraw.rounded_rectangle(normalize_box((cx - 16, cy - 22, cx + direction * 126, cy + 22)), radius=14, fill=base)
        fdraw.rounded_rectangle(normalize_box((cx + direction * 108 - 22, cy - 28, cx + direction * 108 + 22, cy + 28)), radius=14, fill=base)
        fdraw.line((cx - direction * 12, cy - 10, cx + direction * 106, cy - 10), fill=highlight, width=4)

    return behind, front


def cast_shadow(alpha: Image.Image, offset: tuple[int, int], opacity: int) -> Image.Image:
    shadow_alpha = alpha.point(lambda value: int(value * opacity / 255))
    shadow = Image.new("RGBA", OUTPUT_SIZE, (0, 0, 0, 0))
    shadow.putalpha(shadow_alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=18))
    return ImageChops.offset(shadow, offset[0], offset[1])


def add_phone_finish(image: Image.Image, grain_strength: int, clarity: float) -> Image.Image:
    result = ImageEnhance.Sharpness(image).enhance(clarity)
    noise = Image.effect_noise(image.size, grain_strength).convert("L")
    noise = ImageOps.colorize(noise, black=(12, 12, 12), white=(248, 248, 248)).convert("RGBA")
    noise.putalpha(26)
    result = Image.alpha_composite(result.convert("RGBA"), noise)
    result = vignette(result)
    return result.convert("RGB")


def build_variants() -> list[VariantSpec]:
    groups = [
        {
            "background": "bg_baroque_handle.jpg",
            "description": "tight phone close-up on an old wooden gate with weathered dark hardware",
            "focuses": [(0.46, 0.44), (0.52, 0.44), (0.39, 0.54), (0.48, 0.58), (0.57, 0.50)],
            "scales": [0.82, 0.86, 0.78, 0.84, 0.92],
            "anchors": [(0.49, 0.44), (0.52, 0.48), (0.45, 0.56), (0.51, 0.62), (0.58, 0.49)],
            "heights": [0.24, 0.22, 0.26, 0.24, 0.2],
            "angles": [-10, -3, 7, -6, 11],
            "shears": [(-0.08, 0.02), (-0.03, 0.01), (0.06, 0.03), (-0.05, -0.02), (0.03, 0.01)],
            "supports": [("lever_plate", "right", "graphite"), ("rod", "right", "graphite"), ("hook", "right", "rust"), ("lever_plate", "right", "rust"), ("knob", "right", "graphite")],
            "lights": ["soft_cloudy", "hard_sun_left", "cool_shade", "warm_evening", "hard_sun_right"],
        },
        {
            "background": "bg_alsogod.jpg",
            "description": "phone photo of a wrought iron cemetery gate with matte black metal and soft outdoor depth",
            "focuses": [(0.40, 0.46), (0.48, 0.42), (0.56, 0.56), (0.44, 0.62), (0.54, 0.48)],
            "scales": [0.88, 0.76, 0.84, 0.9, 0.8],
            "anchors": [(0.47, 0.40), (0.54, 0.35), (0.63, 0.60), (0.36, 0.56), (0.56, 0.50)],
            "heights": [0.2, 0.17, 0.18, 0.21, 0.19],
            "angles": [-8, 6, -4, 10, -12],
            "shears": [(-0.06, -0.01), (0.04, 0.0), (-0.03, 0.02), (0.06, -0.02), (-0.05, 0.01)],
            "supports": [("scroll", "right", "matte_black"), ("hook", "right", "matte_black"), ("rod", "left", "matte_black"), ("lever_plate", "right", "graphite"), ("scroll", "left", "matte_black")],
            "lights": ["soft_cloudy", "cool_shade", "hard_sun_right", "hard_sun_left", "warm_evening"],
        },
        {
            "background": "bg_dulmen_door.jpg",
            "description": "close phone shot of a painted historic door with a heavy black lock plate",
            "focuses": [(0.56, 0.46), (0.64, 0.40), (0.50, 0.52), (0.60, 0.58), (0.44, 0.46)],
            "scales": [0.74, 0.86, 0.8, 0.88, 0.78],
            "anchors": [(0.66, 0.33), (0.72, 0.30), (0.52, 0.50), (0.66, 0.58), (0.42, 0.44)],
            "heights": [0.16, 0.15, 0.18, 0.17, 0.15],
            "angles": [9, -7, 5, -11, 12],
            "shears": [(0.08, 0.02), (-0.06, 0.0), (0.04, -0.01), (-0.08, 0.03), (0.05, 0.01)],
            "supports": [("latch", "right", "graphite"), ("rod", "right", "graphite"), ("lever_plate", "left", "matte_black"), ("latch", "right", "matte_black"), ("knob", "left", "graphite")],
            "lights": ["hard_sun_right", "soft_cloudy", "warm_evening", "cool_shade", "hard_sun_left"],
        },
        {
            "background": "bg_rusty_plaka_01.jpg",
            "description": "vertical phone photo of a narrow rusty gate in a sunlit alley",
            "focuses": [(0.52, 0.52), (0.48, 0.42), (0.58, 0.64), (0.46, 0.66), (0.52, 0.34)],
            "scales": [0.98, 0.86, 0.82, 0.78, 0.74],
            "anchors": [(0.58, 0.44), (0.42, 0.42), (0.60, 0.60), (0.43, 0.66), (0.50, 0.30)],
            "heights": [0.14, 0.16, 0.18, 0.17, 0.13],
            "angles": [-7, 6, -12, 9, -3],
            "shears": [(-0.04, -0.01), (0.05, 0.01), (-0.05, 0.02), (0.04, -0.02), (-0.02, 0.0)],
            "supports": [("hook", "left", "rust"), ("rod", "right", "rust"), ("scroll", "right", "bronze"), ("lever_plate", "left", "brown"), ("latch", "left", "rust")],
            "lights": ["hard_sun_left", "warm_evening", "cool_shade", "soft_cloudy", "hard_sun_right"],
        },
        {
            "background": "bg_rusty_plaka_02.jpg",
            "description": "phone capture of a weathered metal gate with graffiti and rough stone edges",
            "focuses": [(0.50, 0.58), (0.44, 0.44), (0.56, 0.34), (0.50, 0.72), (0.62, 0.52)],
            "scales": [0.96, 0.86, 0.84, 0.76, 0.8],
            "anchors": [(0.46, 0.62), (0.38, 0.38), (0.60, 0.30), (0.52, 0.70), (0.66, 0.52)],
            "heights": [0.16, 0.15, 0.14, 0.17, 0.15],
            "angles": [11, -6, 8, -12, 5],
            "shears": [(0.06, 0.01), (-0.05, 0.02), (0.04, -0.02), (-0.07, 0.01), (0.03, 0.0)],
            "supports": [("rod", "right", "rust"), ("hook", "left", "brown"), ("lever_plate", "right", "brown"), ("scroll", "left", "rust"), ("latch", "right", "brown")],
            "lights": ["warm_evening", "hard_sun_left", "soft_cloudy", "cool_shade", "hard_sun_right"],
        },
        {
            "background": "bg_brown_plaka.jpg",
            "description": "front-facing phone photo of a brown metal residential door with decorative bars",
            "focuses": [(0.50, 0.48), (0.46, 0.52), (0.56, 0.40), (0.50, 0.64), (0.48, 0.34)],
            "scales": [1.0, 0.88, 0.78, 0.82, 0.76],
            "anchors": [(0.50, 0.56), (0.42, 0.58), (0.58, 0.42), (0.48, 0.70), (0.43, 0.34)],
            "heights": [0.15, 0.17, 0.16, 0.18, 0.14],
            "angles": [3, -9, 11, -6, 8],
            "shears": [(0.02, 0.0), (-0.05, 0.01), (0.05, -0.02), (-0.04, 0.02), (0.03, 0.0)],
            "supports": [("knob", "right", "graphite"), ("lever_plate", "right", "brown"), ("rod", "left", "graphite"), ("scroll", "right", "brown"), ("hook", "left", "bronze")],
            "lights": ["soft_cloudy", "hard_sun_left", "hard_sun_right", "warm_evening", "cool_shade"],
        },
        {
            "background": "bg_brown_plaka.jpg",
            "description": "closer handheld phone frame on the same brown door, centered around the handle area",
            "focuses": [(0.44, 0.56), (0.56, 0.56), (0.38, 0.46), (0.62, 0.46), (0.50, 0.42)],
            "scales": [0.64, 0.64, 0.58, 0.58, 0.6],
            "anchors": [(0.40, 0.56), (0.62, 0.56), (0.34, 0.44), (0.68, 0.44), (0.50, 0.42)],
            "heights": [0.19, 0.19, 0.2, 0.18, 0.17],
            "angles": [-12, 8, -7, 11, 4],
            "shears": [(-0.08, 0.02), (0.07, -0.01), (-0.06, 0.01), (0.06, 0.01), (0.02, 0.0)],
            "supports": [("lever_plate", "right", "graphite"), ("lever_plate", "left", "graphite"), ("rod", "right", "brown"), ("hook", "left", "bronze"), ("knob", "right", "graphite")],
            "lights": ["hard_sun_left", "hard_sun_right", "soft_cloudy", "warm_evening", "cool_shade"],
        },
        {
            "background": "bg_brick_gate_01.jpg",
            "description": "phone photo of a brick wall with an ornate iron gate in bright daylight",
            "focuses": [(0.38, 0.46), (0.44, 0.52), (0.46, 0.42), (0.34, 0.58), (0.52, 0.36)],
            "scales": [0.9, 0.82, 0.72, 0.84, 0.78],
            "anchors": [(0.34, 0.56), (0.40, 0.62), (0.42, 0.50), (0.30, 0.70), (0.46, 0.48)],
            "heights": [0.17, 0.18, 0.16, 0.19, 0.16],
            "angles": [7, -11, 4, -9, 12],
            "shears": [(0.04, 0.0), (-0.06, 0.02), (0.03, -0.01), (-0.04, 0.01), (0.06, 0.02)],
            "supports": [("scroll", "right", "matte_black"), ("hook", "left", "matte_black"), ("scroll", "right", "matte_black"), ("hook", "left", "matte_black"), ("scroll", "right", "graphite")],
            "lights": ["hard_sun_left", "warm_evening", "soft_cloudy", "hard_sun_right", "cool_shade"],
        },
        {
            "background": "bg_brick_gate_02.jpg",
            "description": "slightly closer phone shot on a brick arch gate with strong perspective and deep shadows",
            "focuses": [(0.40, 0.50), (0.46, 0.44), (0.50, 0.58), (0.34, 0.42), (0.56, 0.36)],
            "scales": [0.72, 0.68, 0.74, 0.66, 0.62],
            "anchors": [(0.40, 0.56), (0.48, 0.48), (0.52, 0.64), (0.34, 0.48), (0.56, 0.44)],
            "heights": [0.18, 0.17, 0.19, 0.16, 0.16],
            "angles": [-5, 9, -12, 11, -8],
            "shears": [(-0.03, 0.0), (0.08, 0.01), (-0.07, 0.02), (0.06, -0.02), (-0.05, 0.01)],
            "supports": [("hook", "right", "matte_black"), ("scroll", "right", "matte_black"), ("hook", "left", "graphite"), ("hook", "left", "matte_black"), ("scroll", "right", "graphite")],
            "lights": ["hard_sun_right", "soft_cloudy", "warm_evening", "cool_shade", "hard_sun_left"],
        },
        {
            "background": "bg_rusty_plaka_01.jpg",
            "description": "close phone photo of the lower rusty panel of an old metal gate with textured stucco around it",
            "focuses": [(0.50, 0.72), (0.46, 0.68), (0.58, 0.60), (0.40, 0.76), (0.54, 0.52)],
            "scales": [0.56, 0.62, 0.58, 0.52, 0.64],
            "anchors": [(0.50, 0.60), (0.38, 0.58), (0.62, 0.46), (0.34, 0.70), (0.56, 0.42)],
            "heights": [0.19, 0.18, 0.17, 0.2, 0.18],
            "angles": [10, -6, 12, -9, 5],
            "shears": [(0.05, -0.01), (-0.04, 0.01), (0.06, 0.02), (-0.05, 0.02), (0.03, 0.0)],
            "supports": [("hook", "left", "rust"), ("lever_plate", "right", "brown"), ("rod", "right", "rust"), ("scroll", "left", "bronze"), ("latch", "right", "brown")],
            "lights": ["soft_cloudy", "cool_shade", "warm_evening", "hard_sun_left", "hard_sun_right"],
        },
    ]

    variants: list[VariantSpec] = []
    counter = 1
    for group in groups:
        for idx in range(5):
            shear_x, shear_y = group["shears"][idx]
            support_style, support_orientation, support_tone = group["supports"][idx]
            variants.append(
                VariantSpec(
                    filename=f"variant_{counter:02d}.jpg",
                    background=group["background"],
                    focus_x=group["focuses"][idx][0],
                    focus_y=group["focuses"][idx][1],
                    crop_scale=group["scales"][idx],
                    anchor_x=group["anchors"][idx][0],
                    anchor_y=group["anchors"][idx][1],
                    book_height=group["heights"][idx],
                    angle=group["angles"][idx],
                    shear_x=shear_x,
                    shear_y=shear_y,
                    support_style=support_style,
                    support_orientation=support_orientation,
                    support_tone=support_tone,
                    light_style=group["lights"][idx],
                    description=group["description"],
                )
            )
            counter += 1
    return variants


def prompt_for(spec: VariantSpec) -> str:
    scene_hint = {
        "bg_baroque_handle.jpg": "крупный план старой деревянной калитки с потертой металлической ручкой",
        "bg_alsogod.jpg": "кованая уличная калитка с черным матовым металлом",
        "bg_dulmen_door.jpg": "крупный план исторической окрашенной двери с массивным черным замком",
        "bg_rusty_plaka_01.jpg": "старая ржавая металлическая калитка в узком проходе",
        "bg_rusty_plaka_02.jpg": "состаренные металлические ворота с граффити и грубой фактурой стен",
        "bg_brown_plaka.jpg": "коричневая металлическая дверь жилого дома с декоративной решеткой",
        "bg_brick_gate_01.jpg": "кирпичная стена с кованой калиткой при дневном свете",
        "bg_brick_gate_02.jpg": "кирпичная арка с кованой калиткой и выраженной перспективой",
    }.get(spec.background, "реалистичная дверь или калитка в городской среде")
    return (
        f"Вертикальное фото 9:16, реалистичный кадр на телефон, {scene_hint}. "
        "Сохранить буклет Dodo Pizza без изменений по графике и тексту, аккуратно повесить его на ручку/крючок/элемент двери примерно на высоте 1 метр, "
        "натуральная тень, настоящий материал бумаги, без CGI, без иллюстративности, без дублирования сцены."
    )


def create_contact_sheet(paths: list[Path]) -> None:
    thumbs: list[Image.Image] = []
    for path in paths:
        image = Image.open(path).convert("RGB")
        image.thumbnail((216, 384))
        thumbs.append(image)

    cols = 5
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 216, rows * 384), (18, 18, 18))
    for index, thumb in enumerate(thumbs):
        x = (index % cols) * 216
        y = (index // cols) * 384
        sheet.paste(thumb, (x, y))
    sheet.save(OUTPUT_DIR / "contact_sheet.jpg", quality=88)


def generate(count: int) -> None:
    ensure_dirs()
    booklet_path = create_booklet_reference()
    booklet = Image.open(booklet_path).convert("RGBA")
    variants = build_variants()[:count]
    background_cache: dict[str, Image.Image] = {}
    generated_paths: list[Path] = []

    manifest_path = PROMPTS_DIR / "doorhanger_variants.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "filename",
                "background",
                "description",
                "focus_x",
                "focus_y",
                "crop_scale",
                "anchor_x",
                "anchor_y",
                "book_height",
                "angle",
                "shear_x",
                "shear_y",
                "support_style",
                "support_orientation",
                "support_tone",
                "light_style",
                "prompt_ru",
            ]
        )

        for spec in variants:
            if spec.background not in background_cache:
                image = Image.open(BACKGROUND_DIR / spec.background)
                image = ImageOps.exif_transpose(image).convert("RGB")
                background_cache[spec.background] = image
            background = background_cache[spec.background]
            frame = crop_background(background, spec.focus_x, spec.focus_y, spec.crop_scale)
            frame, shadow_offset = grade_background(frame, spec.light_style)

            booklet_layer, alpha = build_affine_frame(booklet, spec)
            shadow = cast_shadow(alpha, shadow_offset, opacity=150)
            behind, front = draw_support_layer(spec, (int(OUTPUT_SIZE[0] * spec.anchor_x), int(OUTPUT_SIZE[1] * spec.anchor_y)))

            composed = Image.alpha_composite(frame.convert("RGBA"), behind)
            composed = Image.alpha_composite(composed, shadow)
            composed = Image.alpha_composite(composed, booklet_layer)
            composed = Image.alpha_composite(composed, front)
            composed = add_phone_finish(composed.convert("RGB"), grain_strength=10, clarity=1.08)

            output_path = OUTPUT_DIR / spec.filename
            composed.save(output_path, quality=90, optimize=True, progressive=True)
            generated_paths.append(output_path)
            writer.writerow(
                [
                    spec.filename,
                    spec.background,
                    spec.description,
                    spec.focus_x,
                    spec.focus_y,
                    spec.crop_scale,
                    spec.anchor_x,
                    spec.anchor_y,
                    spec.book_height,
                    spec.angle,
                    spec.shear_x,
                    spec.shear_y,
                    spec.support_style,
                    spec.support_orientation,
                    spec.support_tone,
                    spec.light_style,
                    prompt_for(spec),
                ]
            )

    create_contact_sheet(generated_paths)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 9:16 door-hanger photo variants.")
    parser.add_argument("--count", type=int, default=50, help="How many variants to generate.")
    args = parser.parse_args()
    generate(max(1, min(50, args.count)))


if __name__ == "__main__":
    main()
