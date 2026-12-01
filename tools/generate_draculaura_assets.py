#!/usr/bin/env python3
"""
Pixel-Aligned Draculaura (G1 + G3) Texture Generator for Yandere Simulator.

Reads official UV layout templates from YandereSimulator_Data/StreamingAssets/
to extract exact UV island coordinates and fold/pleat shading, then synthesizes
100% custom Draculaura G1 (Classic 2010) & G3 (Modern Reboot) 1024x1024 RGBA PNGs into:
  dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets/Draculaura_G1/
  dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets/Draculaura_G3/

Clawdeen Wolf's Assets/G1/ and Assets/G3/ are left completely untouched.
Uses only Python stdlib + Pillow (PIL).
"""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

STREAMING_DIR = "/home/admin/Documenti/Apps/YANMOD/YandereSimulator/YandereSimulator_Data/StreamingAssets"
ASSETS_ROOT = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets"
SIZE = 1024

# Official Ayano template reference skin tone
REF_SKIN = (242.0, 206.0, 181.0)
REF_SKIN_LUM = 0.299 * REF_SKIN[0] + 0.587 * REF_SKIN[1] + 0.114 * REF_SKIN[2]


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def clamp_byte(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def blend_rgb(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] * (1.0 - t) + c2[0] * t),
        int(c1[1] * (1.0 - t) + c2[1] * t),
        int(c1[2] * (1.0 - t) + c2[2] * t),
    )


def is_ayano_skin(r, g, b):
    """Detects Ayano's warm peach skin pixels on official YanSim templates."""
    if r < 145 or g < 95 or b < 75:
        return False
    if not (r >= g and g >= b):
        return False
    diff_rb = r - b
    diff_rg = r - g
    return 14 <= diff_rb <= 105 and 6 <= diff_rg <= 65


def is_white_fabric(r, g, b):
    """Detects white/grey blouse or underwear pixels (low saturation, high brightness)."""
    mx = max(r, g, b)
    mn = min(r, g, b)
    return mx > 165 and (mx - mn) < 22


def map_skin_pixel(r, g, b, target_base, target_shadow):
    """Remaps an Ayano skin pixel to Draculaura's pale pastel-pink vampire skin while preserving AO."""
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    ratio = lum / REF_SKIN_LUM
    warmth = max(0.0, min(1.0, ((r - g) - 32.0) / 45.0))
    base = blend_rgb(target_base, target_shadow, warmth * 0.60)
    scale = max(0.55, min(1.08, ratio ** 0.85))
    return (
        clamp_byte(base[0] * scale),
        clamp_byte(base[1] * scale),
        clamp_byte(base[2] * scale),
    )


def map_fabric_pixel(r, g, b, target_rgb, contrast=1.05, floor=0.30, ref_lum=0.68):
    """Preserves original template fabric folds/pleats while recoloring to target_rgb."""
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    factor = max(floor, min(1.25, (lum / ref_lum) ** contrast))
    return (
        clamp_byte(target_rgb[0] * factor),
        clamp_byte(target_rgb[1] * factor),
        clamp_byte(target_rgb[2] * factor),
    )


def get_palette(gen):
    if gen == "G1":
        return {
            "dir_name": "Draculaura_G1",
            "skin_base": hex_rgb("#F7D4E1"),
            "skin_shadow": hex_rgb("#DEA8BC"),
            "eye_outer": hex_rgb("#9B2888"),
            "eye_mid": hex_rgb("#F252A6"),
            "eye_glow": hex_rgb("#FFB6DC"),
            "eyeshadow": hex_rgb("#F564AD"),
            "eyeshadow_deep": hex_rgb("#781A52"),
            "lip_color": hex_rgb("#C4194E"),
            "lip_gloss": hex_rgb("#FF7EA6"),
            "heart_color": hex_rgb("#FF1E84"),
            "brow_color": hex_rgb("#1A0D16"),
            # G1 Classic 2010: Hot-pink Victorian vest, white lace jabot, black fishnet, crisp white skirt
            "skirt_base": hex_rgb("#F4F0F6"),
            "skirt_trim": hex_rgb("#1B111C"),
            "skirt_ribbon": hex_rgb("#F02A82"),
            "top_base": hex_rgb("#E8267A"),
            "collar_base": hex_rgb("#FAF6FA"),
            "collar_stripe": hex_rgb("#1E121F"),
            "tie_color": hex_rgb("#FAF6FA"),
            "sock_base": hex_rgb("#221424"),
            "sock_accent": hex_rgb("#F02A82"),
            "shoe_base": hex_rgb("#1A0E1C"),
            "shoe_accent": hex_rgb("#F5368C"),
            "hair_base": hex_rgb("#150F18"),
            "hair_dark": hex_rgb("#09060C"),
            "hair_streak1": hex_rgb("#FF2688"),
            "hair_streak2": hex_rgb("#FF6EB2"),
            "panties": hex_rgb("#261224"),
            "acc_black": hex_rgb("#18101A"),
            "acc_pink": hex_rgb("#F62B86"),
        }
    else:
        return {
            "dir_name": "Draculaura_G3",
            "skin_base": hex_rgb("#F9DAE6"),
            "skin_shadow": hex_rgb("#E2B0C4"),
            "eye_outer": hex_rgb("#A638A8"),
            "eye_mid": hex_rgb("#F86EB8"),
            "eye_glow": hex_rgb("#FFC4E4"),
            "eyeshadow": hex_rgb("#F77EC0"),
            "eyeshadow_deep": hex_rgb("#8C2B74"),
            "lip_color": hex_rgb("#B8245C"),
            "lip_gloss": hex_rgb("#FF92BC"),
            "heart_color": hex_rgb("#FF2C8E"),
            "brow_color": hex_rgb("#1D101B"),
            # G3 Modern Reboot: Black & hot-pink gothic capelet/blouse, ruffled pink/black skirt, sheer heart tights
            "skirt_base": hex_rgb("#F24898"),
            "skirt_trim": hex_rgb("#180F1A"),
            "skirt_ribbon": hex_rgb("#FFB0D6"),
            "top_base": hex_rgb("#1B111E"),
            "collar_base": hex_rgb("#F43E92"),
            "collar_stripe": hex_rgb("#180F1A"),
            "tie_color": hex_rgb("#F85CA6"),
            "sock_base": hex_rgb("#2A1B2C"),
            "sock_accent": hex_rgb("#F85CA6"),
            "shoe_base": hex_rgb("#1D111F"),
            "shoe_accent": hex_rgb("#FF52A4"),
            "hair_base": hex_rgb("#151018"),
            "hair_dark": hex_rgb("#0A060D"),
            "hair_streak1": hex_rgb("#FF8EC4"),
            "hair_streak2": hex_rgb("#FFB8DC"),
            "panties": hex_rgb("#F24898"),
            "acc_black": hex_rgb("#160E18"),
            "acc_pink": hex_rgb("#FF459A"),
        }


def draw_heart(draw, cx, cy, size, fill_rgba, outline_rgba=None):
    """Draws a crisp symmetrical heart centered at (cx, cy)."""
    pts = []
    steps = 28
    for i in range(steps):
        t = 2.0 * math.pi * i / steps
        hx = 16.0 * (math.sin(t) ** 3)
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * size / 16.0, cy + hy * size / 16.0))
    draw.polygon(pts, fill=fill_rgba)
    if outline_rgba is not None:
        draw.line(pts + [pts[0]], fill=outline_rgba, width=2)


def draw_mini_bat(draw, cx, cy, w, h, fill_rgba):
    """Draws a crisp gothic mini bat silhouette centered at (cx, cy)."""
    pts = [
        (cx, cy - h * 0.35),
        (cx + w * 0.14, cy - h * 0.55),
        (cx + w * 0.22, cy - h * 0.20),
        (cx + w * 0.55, cy - h * 0.45),
        (cx + w * 0.95, cy - h * 0.10),
        (cx + w * 0.72, cy + h * 0.35),
        (cx + w * 0.45, cy + h * 0.18),
        (cx + w * 0.22, cy + h * 0.42),
        (cx, cy + h * 0.22),
        (cx - w * 0.22, cy + h * 0.42),
        (cx - w * 0.45, cy + h * 0.18),
        (cx - w * 0.72, cy + h * 0.35),
        (cx - w * 0.95, cy - h * 0.10),
        (cx - w * 0.55, cy - h * 0.45),
        (cx - w * 0.22, cy - h * 0.20),
        (cx - w * 0.14, cy - h * 0.55),
    ]
    draw.polygon(pts, fill=fill_rgba)


def draw_fishnet(draw, bbox, color_rgba, spacing=14, width=2):
    """Draws a clean diagonal fishnet lattice inside bbox."""
    x0, y0, x1, y1 = bbox
    h = y1 - y0
    for sx in range(x0 - h, x1 + h, spacing):
        draw.line([(sx, y0), (sx + h, y1)], fill=color_rgba, width=width)
        draw.line([(sx + h, y0), (sx, y1)], fill=color_rgba, width=width)


def generate_face(gen, pal):
    """
    Pixel-aligned 1024x1024 Draculaura face texture using FaceTemplate.png UV islands:
      - Face skin & ears: x=0..805, y=0..630
      - Teeth: x=0..108, y=0..34 | Mouth interior: x=0..58, y=34..98
      - Eyeball / Iris UV: x=786..1024, y=0..312 (Center=914,162, rx=104, ry=140)
      - Eyelashes / Brows: x=805..1024, y=312..585
      - Eye sockets: Left=(320,304), Right=(485,304) | Lips: (402,442)
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "FaceTemplate.png")).convert("RGBA")
    src = tpl.load()

    out = Image.new("RGBA", (SIZE, SIZE), pal["skin_base"] + (255,))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = src[x, y]
            if x < 108 and y < 34:
                dst[x, y] = (r, g, b, 255)
            elif x < 58 and 34 <= y < 98:
                dst[x, y] = (r, g, b, 255)
            elif x >= 786 and y < 312:
                dst[x, y] = (248, 242, 246, 255)
            elif x >= 805 and 312 <= y < 585:
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                bc = pal["brow_color"]
                dst[x, y] = (
                    clamp_byte(bc[0] * (0.35 + lum * 0.85)),
                    clamp_byte(bc[1] * (0.35 + lum * 0.85)),
                    clamp_byte(bc[2] * (0.35 + lum * 0.85)),
                    255,
                )
            elif x < 805 and y < 630:
                if a < 10 or (r > 250 and g > 250 and b > 250):
                    dst[x, y] = pal["skin_base"] + (255,)
                elif is_ayano_skin(r, g, b):
                    dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                else:
                    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                    bc = pal["brow_color"]
                    c = blend_rgb(bc, pal["skin_base"], min(1.0, lum * 1.15))
                    dst[x, y] = c + (255,)
            else:
                dst[x, y] = pal["skin_base"] + (255,)

    # Rosy-pink / orchid-violet vampire iris in exact eyeball UV oval (914, 162, rx=104, ry=140)
    iris_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(iris_layer)
    ecx, ecy = 914, 162
    erx, ery = 104, 140

    # Deep plum-black outer limbal ring
    idraw.ellipse([ecx - erx, ecy - ery, ecx + erx, ecy + ery], fill=(32, 10, 28, 255))

    inner_iris = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    i_draw = ImageDraw.Draw(inner_iris)
    i_draw.ellipse([ecx - erx + 12, ecy - ery + 14, ecx + erx - 12, ecy + ery - 14], fill=pal["eye_outer"] + (255,))
    i_draw.ellipse([ecx - erx + 22, ecy - ery + 26, ecx + erx - 22, ecy + ery - 20], fill=pal["eye_mid"] + (255,))
    # Lower rosy-pink luminous crescent
    i_draw.ellipse([ecx - 68, ecy + 22, ecx + 68, ecy + 116], fill=pal["eye_glow"] + (235,))
    # Upper eyelid shadow gradient
    i_draw.rectangle([ecx - erx, ecy - ery, ecx + erx, ecy - 18], fill=(78, 16, 66, 118))
    # Delicate radial iris filaments
    for deg in range(0, 360, 12):
        rad = math.radians(deg)
        x1 = ecx + int(math.cos(rad) * 32)
        y1 = ecy + int(math.sin(rad) * 42)
        x2 = ecx + int(math.cos(rad) * (erx - 12))
        y2 = ecy + int(math.sin(rad) * (ery - 14))
        i_draw.line([(x1, y1), (x2, y2)], fill=(120, 20, 88, 90), width=2)
    # Deep dark pupil
    i_draw.ellipse([ecx - 34, ecy - 48, ecx + 34, ecy + 48], fill=(22, 8, 20, 255))

    iris_mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(iris_mask).ellipse(
        [ecx - erx + 12, ecy - ery + 14, ecx + erx - 12, ecy + ery - 14], fill=255
    )
    iris_layer.paste(inner_iris, (0, 0), iris_mask)

    # Crisp anime specular highlights + subtle heart glint
    idraw.ellipse([ecx + 30, ecy - 98, ecx + 94, ecy - 34], fill=(255, 255, 255, 248))
    draw_heart(idraw, ecx - 68, ecy + 44, 14, (255, 245, 252, 235))
    idraw.ellipse([ecx - 44, ecy + 10, ecx - 32, ecy + 22], fill=(255, 255, 255, 225))
    out.alpha_composite(iris_layer)

    # Soft eyeshadow & rosy blush on exact face UV coordinates
    makeup = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(makeup)
    for side in (-1, 1):
        ex = 402 + side * 82
        ey = 304
        mdraw.ellipse([ex - 42, ey - 38, ex + 42, ey + 16], fill=pal["eyeshadow"] + (125,))
        mdraw.ellipse([ex - 28 + side * 8, ey - 30, ex + 28 + side * 8, ey + 6], fill=pal["eyeshadow_deep"] + (90,))
        cx = 402 + side * 112
        cy = 368
        mdraw.ellipse([cx - 38, cy - 22, cx + 38, cy + 22], fill=(255, 118, 178, 65))
    makeup = makeup.filter(ImageFilter.GaussianBlur(radius=6.0))
    out.alpha_composite(makeup)

    # Crisp makeup details: bold winged eyeliner, brows, crimson/berry lips, vampire fangs, iconic cheek heart
    detail = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(detail)

    for side in (-1, 1):
        ex = 402 + side * 82
        ey = 304
        # Arched dark brows
        ddraw.line(
            [
                (ex - 26 * side, ey - 38),
                (ex + 4 * side, ey - 45),
                (ex + 32 * side, ey - 34),
            ],
            fill=pal["brow_color"] + (235,),
            width=4,
        )
        # Bold winged eyeliner along upper lid + dramatic outer cat-eye flick
        ddraw.arc([ex - 32, ey - 28, ex + 32, ey + 26], start=195, end=345, fill=(16, 8, 16, 240), width=5)
        wing_x = ex + side * 28
        ddraw.polygon(
            [
                (wing_x, ey - 10),
                (wing_x + side * 16, ey - 20),
                (wing_x + side * 4, ey - 3),
            ],
            fill=(16, 8, 16, 240),
        )

    # Iconic hot-pink heart birthmark on Draculaura's cheek
    draw_heart(
        ddraw,
        cx=492,
        cy=362,
        size=13,
        fill_rgba=pal["heart_color"] + (245,),
        outline_rgba=(135, 14, 68, 220),
    )

    # Glossy crimson/berry lips at (402, 442) with tiny white vampire fangs
    mx, my = 402, 442
    ddraw.polygon(
        [
            (mx - 42, my),
            (mx - 16, my - 11),
            (mx, my - 5),
            (mx + 16, my - 11),
            (mx + 42, my),
            (mx + 22, my + 13),
            (mx - 22, my + 13),
        ],
        fill=pal["lip_color"] + (225,),
    )
    ddraw.ellipse([mx - 15, my + 3, mx + 15, my + 9], fill=pal["lip_gloss"] + (180,))
    ddraw.line([(mx - 38, my), (mx + 38, my)], fill=(72, 10, 32, 220), width=2)
    # Tiny white vampire fangs peeking over lower lip
    ddraw.polygon([(mx - 17, my), (mx - 11, my), (mx - 14, my + 8)], fill=(255, 255, 255, 248))
    ddraw.polygon([(mx + 11, my), (mx + 17, my), (mx + 14, my + 8)], fill=(255, 255, 255, 248))

    detail = detail.filter(ImageFilter.GaussianBlur(radius=0.4))
    out.alpha_composite(detail)

    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "face.png"))


def generate_uniform_variant(gen, pal, template_name, out_name, variant_kind):
    """
    Pixel-aligned 1024x1024 uniform texture (Seifuku, Sweater, Blazer)
    built over the exact UV islands of the official YanSim templates.
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, template_name)).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]

            # 1. Left-top: Pleated Skirt (x=0..526, y=0..236)
            if x < 526 and y < 236:
                skirt_ref = 0.22 if variant_kind == "seifuku" else 0.72
                c = map_fabric_pixel(r, g, b, pal["skirt_base"], contrast=0.95, floor=0.52, ref_lum=skirt_ref)
                # Hem trim stripes (black lace + pink ribbon band)
                if 210 <= y <= 217:
                    c = map_fabric_pixel(r, g, b, pal["skirt_ribbon"], contrast=0.7, floor=0.65, ref_lum=skirt_ref)
                elif 218 <= y <= 235:
                    c = map_fabric_pixel(r, g, b, pal["skirt_trim"], contrast=0.8, floor=0.35, ref_lum=skirt_ref)
                dst[x, y] = c + (255,)

            # 2. Left-mid: Thighs / Hips / Legs (x=0..512, y=236..572)
            elif x < 512 and 236 <= y < 572:
                if is_white_fabric(r, g, b):
                    dst[x, y] = map_fabric_pixel(r, g, b, pal["panties"], contrast=0.9, floor=0.38) + (255,)
                else:
                    skin_c = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                    if gen == "G3":
                        # G3 sheer black tights over pale pink skin
                        skin_c = blend_rgb(skin_c, (24, 16, 26), 0.44)
                    dst[x, y] = skin_c + (255,)

            # 3. Left lower-mid: Socks / Stockings (x=0..512, y=572..740)
            elif x < 512 and 572 <= y < 740:
                if 576 <= y <= 588:
                    # Lace/pink top cuff on stockings
                    c = pal["sock_accent"]
                elif gen == "G1":
                    # G1 fishnet stockings: pale pink skin base with dark tint (fishnet drawn in overlay)
                    c = blend_rgb(pal["skin_base"], pal["sock_base"], 0.28)
                else:
                    # G3 sheer black tights lower leg
                    c = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.85, floor=0.36)
                dst[x, y] = c + (255,)

            # 4. Left bottom: Hands / Arms / Neck Skin (or Shoes on Sweater/Blazer)
            elif x < 512 and y >= 740:
                if variant_kind in ("sweater", "blazer") and x < 292:
                    c = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.1, floor=0.22)
                    dst[x, y] = c + (255,)
                elif is_ayano_skin(r, g, b):
                    dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                else:
                    c = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.9, floor=0.25)
                    dst[x, y] = c + (255,)

            # 5. Right half: Top / Vest / Capelet / Collar / Shoes
            else:
                if variant_kind == "seifuku":
                    # Neckerchief / jabot area
                    if r > g + 35 and r > b + 35:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=0.80, floor=0.62, ref_lum=0.24) + (255,)
                    # Shoes bottom-right-left (x=512..800, y=745..1024)
                    elif x < 800 and y >= 745:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.1, floor=0.20) + (255,)
                    # Sailor collar back flap (x=800..1024, y=805..1024) & collar strip (x=948..1024, y=0..355)
                    elif (x >= 800 and y >= 805) or (x >= 948 and y < 355):
                        if is_white_fabric(r, g, b):
                            dst[x, y] = pal["collar_stripe"] + (255,)
                        else:
                            dst[x, y] = map_fabric_pixel(r, g, b, pal["collar_base"], contrast=0.95, floor=0.45) + (255,)
                    # Sleeves band on UniformTemplate (upper-right & side edges of blouse UV) vs main bodice
                    else:
                        if gen == "G1" and x >= 835 and 355 <= y < 675:
                            # G1 black fishnet sleeve area
                            c = blend_rgb(pal["skin_base"], (26, 16, 26), 0.42)
                            dst[x, y] = c + (255,)
                        else:
                            dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.0, floor=0.38) + (255,)

                elif variant_kind == "sweater":
                    if is_ayano_skin(r, g, b) and 795 <= y <= 915 and x < 875:
                        dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                    elif y >= 915:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=0.9, floor=0.48) + (255,)
                    else:
                        target = pal["top_base"] if gen == "G1" else pal["collar_base"]
                        dst[x, y] = map_fabric_pixel(r, g, b, target, contrast=1.05, floor=0.34) + (255,)

                else:  # blazer
                    if y >= 910:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=0.9, floor=0.48) + (255,)
                    elif is_white_fabric(r, g, b) and y >= 635 and x >= 880:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["collar_base"], contrast=0.9, floor=0.55) + (255,)
                    else:
                        target = hex_rgb("#1B101D") if gen == "G1" else pal["top_base"]
                        dst[x, y] = map_fabric_pixel(r, g, b, target, contrast=1.1, floor=0.28) + (255,)

    # Signature Draculaura garment details overlay
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    if gen == "G1":
        # G1: Crisp black Victorian vest lacing/buttons & white lace jabot trim
        if variant_kind == "seifuku":
            # Black fishnet lattice on sleeve UV region
            draw_fishnet(odraw, (835, 355, 1020, 675), (16, 8, 18, 195), spacing=13, width=2)
            # Victorian vest vertical black seam & tiny pearl-pink buttons down bodice center
            for bx in (650, 770):
                odraw.line([(bx, 130), (bx, 680)], fill=(26, 12, 24, 175), width=4)
            for by in range(180, 620, 56):
                odraw.ellipse([702, by - 7, 718, by + 7], fill=(24, 12, 22, 225))
                odraw.ellipse([705, by - 4, 715, by + 4], fill=(255, 190, 220, 230))
            # White ruffled lace jabot lines on neckerchief UV
            for jy in range(18, 108, 14):
                odraw.line([(610, jy), (875, jy)], fill=(210, 196, 214, 150), width=2)
            # Black/pink lace-up boot detail on shoes UV
            for sy in range(770, 995, 22):
                odraw.line([(545, sy), (645, sy + 12)], fill=pal["shoe_accent"] + (210,), width=3)
                odraw.line([(645, sy), (545, sy + 12)], fill=pal["shoe_accent"] + (210,), width=3)
        # Black scalloped lace along white skirt hem + pink heart waistband
        odraw.rectangle([0, 0, 526, 22], fill=(24, 12, 24, 225))
        for hx in range(26, 512, 48):
            draw_heart(odraw, hx, 11, 7, pal["skirt_ribbon"] + (240,))
        for lx in range(8, 526, 18):
            odraw.ellipse([lx - 9, 206, lx + 9, 222], fill=(22, 12, 22, 210))
        # Fishnet stockings on socks UV
        draw_fishnet(odraw, (0, 588, 512, 740), (16, 8, 18, 185), spacing=14, width=2)
    else:
        # G3: Black & hot-pink gothic capelet/blouse with tiny bat & heart motifs
        row = 0
        for py in range(145, 715, 62):
            off = 32 if (row % 2 == 1) else 0
            for px in range(540 + off, 930, 68):
                if (row + px // 68) % 2 == 0:
                    draw_heart(odraw, px, py, 9, hex_rgb("#FF459A") + (215,))
                else:
                    draw_mini_bat(odraw, px, py, 16, 10, hex_rgb("#FF8AC4") + (205,))
            row += 1
        # Ruffled pink/black pleated skirt with subtle black hearts & lace hem
        odraw.rectangle([0, 0, 526, 22], fill=(22, 12, 24, 235))
        for hx in range(24, 512, 52):
            draw_heart(odraw, hx, 108, 10, (24, 12, 26, 185))
            draw_mini_bat(odraw, hx + 26, 164, 15, 9, (24, 12, 26, 180))
        for lx in range(8, 526, 16):
            odraw.ellipse([lx - 8, 212, lx + 8, 228], fill=(18, 10, 20, 225))
        # Sheer black heart-patterned tights on legs & socks UV
        for ty in range(280, 555, 58):
            for tx in range(24, 496, 56):
                draw_heart(odraw, tx + (28 if (ty // 58) % 2 else 0), ty, 7, (16, 8, 18, 195))
        for sy in range(606, 725, 42):
            for sx in range(24, 496, 48):
                draw_heart(odraw, sx + (24 if (sy // 42) % 2 else 0), sy, 6, hex_rgb("#FF58AA") + (185,))
        # Pink heart-buckle shoe accent on Seifuku shoes
        if variant_kind == "seifuku":
            for bx in (595, 720):
                draw_heart(odraw, bx, 860, 14, pal["shoe_accent"] + (230,))

    out.alpha_composite(overlay)
    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], out_name))


def generate_gym(gen, pal):
    tpl = Image.open(os.path.join(STREAMING_DIR, "GymUniformTemplate.png")).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]
            if x < 512 and y >= 245:
                dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
            elif x < 512 and y < 245:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["sock_accent"], contrast=0.9, floor=0.40) + (255,)
            elif x >= 512 and 180 <= y < 500:
                dst[x, y] = map_fabric_pixel(r, g, b, hex_rgb("#1B101E"), contrast=1.1, floor=0.28) + (255,)
            elif x >= 512 and 500 <= y < 785:
                shirt_col = hex_rgb("#F02E84") if gen == "G1" else hex_rgb("#FF66B2")
                dst[x, y] = map_fabric_pixel(r, g, b, shirt_col, contrast=1.0, floor=0.40) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.0, floor=0.25) + (255,)

    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for py in range(545, 755, 64):
        for px in range(555, 985, 76):
            if gen == "G1":
                draw_heart(odraw, px, py, 11, (22, 10, 22, 195))
            else:
                draw_mini_bat(odraw, px, py, 18, 11, (22, 10, 22, 195))
    out.alpha_composite(overlay)
    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "gym.png"))


def generate_swimsuit(gen, pal):
    tpl = Image.open(os.path.join(STREAMING_DIR, "SwimsuitTemplate.png")).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]
            if x < 512:
                dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
            elif y < 385:
                suit_col = hex_rgb("#1A0F1D") if gen == "G1" else hex_rgb("#F23C8E")
                dst[x, y] = map_fabric_pixel(r, g, b, suit_col, contrast=1.05, floor=0.32) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["acc_pink"], contrast=0.85, floor=0.45) + (255,)

    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for py in range(36, 360, 60):
        for px in range(548, 995, 68):
            col = hex_rgb("#FF3692") if gen == "G1" else hex_rgb("#1A0F1E")
            draw_heart(odraw, px, py, 10, col + (210,))
    out.alpha_composite(overlay)
    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "swimsuit.png"))


def generate_nude_and_skin(gen, pal):
    tpl = Image.open(os.path.join(STREAMING_DIR, "NudeTemplate.png")).convert("RGBA")
    w, h = tpl.size
    src = tpl.load()
    out = Image.new("RGBA", (w, h))
    dst = out.load()

    for y in range(h):
        for x in range(w):
            r, g, b, _ = src[x, y]
            dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)

    full = out.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    full.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "nude.png"))
    full.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "skin.png"))


def generate_hair(gen, pal):
    """
    Pixel-aligned 1024x1024 Draculaura hair texture aligned to HairTemplate.png strand shading:
      - G1: Jet-black hair with bold hot-pink streaks
      - G3: Split-dye / high-contrast black and pastel-pink streaks
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "HairTemplate.png")).convert("RGBA")
    src = tpl.load()

    out = Image.new("RGBA", (SIZE, SIZE), pal["hair_base"] + (255,))
    draw = ImageDraw.Draw(out)

    for x in range(0, SIZE, 8):
        if gen == "G1":
            # Jet-black base with bold rhythmic hot-pink streaks
            col = pal["hair_dark"] if (x // 8) % 3 == 0 else pal["hair_base"]
            if (x // 8) % 7 == 0:
                col = pal["hair_streak1"]
            elif (x // 8) % 13 == 0:
                col = pal["hair_streak2"]
        else:
            # G3 split-dye: left half pastel-pink with black lowlights, right half jet-black with pastel-pink streaks
            if x < SIZE // 2:
                col = pal["hair_streak1"] if (x // 8) % 3 != 0 else pal["hair_streak2"]
                if (x // 8) % 9 == 0:
                    col = pal["hair_base"]
            else:
                col = pal["hair_dark"] if (x // 8) % 3 == 0 else pal["hair_base"]
                if (x // 8) % 8 == 0:
                    col = pal["hair_streak1"]

        pts = []
        for y in range(0, SIZE + 32, 32):
            wx = x + int(7.0 * math.sin(y * 0.022 + x * 0.030))
            pts.append((wx, y))
        draw.line(pts, fill=col + (245,), width=7)

    out = out.filter(ImageFilter.GaussianBlur(radius=0.6))

    # Modulate HairTemplate strand atlas (y=550..1024 and x=805..1024, y=312..550)
    dst = out.load()
    for y in range(312, SIZE):
        for x in range(SIZE):
            if y < 550 and x < 805:
                continue
            r, g, b, _ = src[x, y]
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            mult = max(0.50, min(1.55, 0.48 + lum * 2.30))
            br, bg, bb, _ = dst[x, y]

            if y >= 550:
                if gen == "G1":
                    wave = math.sin(x * 0.055 + y * 0.012)
                    if wave > 0.72:
                        br, bg, bb = blend_rgb((br, bg, bb), pal["hair_streak1"], 0.85)
                    elif wave < -0.82:
                        br, bg, bb = blend_rgb((br, bg, bb), pal["hair_streak2"], 0.65)
                else:
                    # High-contrast G3 split-dye streaks across horizontal HairTemplate strips
                    if (x % 256) < 118:
                        br, bg, bb = blend_rgb((br, bg, bb), pal["hair_streak1"], 0.78)
                    elif math.sin(x * 0.06 + y * 0.015) > 0.78:
                        br, bg, bb = blend_rgb((br, bg, bb), pal["hair_streak2"], 0.72)

            dst[x, y] = (
                clamp_byte(br * mult),
                clamp_byte(bg * mult),
                clamp_byte(bb * mult),
                255,
            )

    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "hair.png"))


def generate_accessory_textures(gen, pal):
    """
    Generates 1024x1024 accessory_tex.png and glasses_tex.png for Draculaura:
      - accessory_tex.png:
          Left half  (u < 0.5): Gothic black velvet & delicate lace texture (headband, bat wings, beret-hat)
          Right half (u >= 0.5): Vibrant hot-pink satin ribbon & lace accent
          Bottom-right (u > 0.75, v > 0.75): Metallic silver-pink bat emblem sheen
      - glasses_tex.png:
          Glossy hot-pink / magenta enamel gradient for G3 heart sunglasses frames
    """
    img = Image.new("RGBA", (SIZE, SIZE), pal["acc_black"] + (255,))
    draw = ImageDraw.Draw(img)

    # Left half: Gothic black velvet with subtle lace scallop pattern
    blk_hi = hex_rgb("#2E1D34")
    blk_lo = pal["acc_black"]
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(blk_hi, blk_lo, t)
        draw.line([(0, y), (SIZE // 2, y)], fill=c + (255,))
    draw_fishnet(draw, (0, 0, SIZE // 2, SIZE), (58, 32, 66, 95), spacing=24, width=2)

    # Right half: Hot-pink satin ribbon with soft sheen
    pink_hi = hex_rgb("#FF88C2")
    pink_mid = pal["acc_pink"]
    pink_lo = hex_rgb("#A61456")
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(pink_hi, pink_mid, t / 0.4) if t < 0.4 else blend_rgb(pink_mid, pink_lo, (t - 0.4) / 0.6)
        draw.line([(SIZE // 2, y), (SIZE, y)], fill=c + (255,))
    # Subtle heart motif on ribbon half
    for py in range(64, SIZE - 256, 96):
        for px in range(SIZE // 2 + 48, SIZE - 32, 96):
            draw_heart(draw, px, py, 14, (255, 210, 232, 90))

    # Bottom-right metallic silver-pink emblem patch (u > 0.75, v > 0.75)
    for y in range(int(SIZE * 0.75), SIZE):
        t = (y - SIZE * 0.75) / float(SIZE * 0.25)
        c = blend_rgb(hex_rgb("#F8E6F2"), hex_rgb("#B898B0"), t)
        draw.line([(int(SIZE * 0.75), y), (SIZE, y)], fill=c + (255,))

    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    img.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "accessory_tex.png"))

    # Glossy hot-pink enamel texture for heart_glasses_g3.obj
    gimg = Image.new("RGBA", (SIZE, SIZE))
    gdraw = ImageDraw.Draw(gimg)
    g_hi = hex_rgb("#FFA6D4")
    g_mid = hex_rgb("#F82B86")
    g_lo = hex_rgb("#9E1050")
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(g_hi, g_mid, t / 0.35) if t < 0.35 else blend_rgb(g_mid, g_lo, (t - 0.35) / 0.65)
        gdraw.line([(0, y), (SIZE, y)], fill=c + (255,))
    gimg.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "glasses_tex.png"))


def main():
    for gen in ("G1", "G3"):
        pal = get_palette(gen)
        out_dir = os.path.join(ASSETS_ROOT, pal["dir_name"])
        os.makedirs(out_dir, exist_ok=True)
        generate_face(gen, pal)
        generate_uniform_variant(gen, pal, "UniformTemplate.png", "uniform.png", "seifuku")
        generate_uniform_variant(gen, pal, "SweaterTemplate.png", "sweater.png", "sweater")
        generate_uniform_variant(gen, pal, "BlazerTemplate.png", "blazer.png", "blazer")
        generate_gym(gen, pal)
        generate_swimsuit(gen, pal)
        generate_nude_and_skin(gen, pal)
        generate_hair(gen, pal)
        generate_accessory_textures(gen, pal)
        print(
            f"[OK] Generated 11 pixel-aligned 1024x1024 textures for {pal['dir_name']} "
            "(face, uniform, sweater, blazer, gym, swimsuit, nude, skin, hair, accessory_tex, glasses_tex)"
        )


if __name__ == "__main__":
    main()
