#!/usr/bin/env python3
"""
v1.2.0 Template-Preserving Draculaura (G1 + G3) Texture Generator for Yandere Simulator.

Uses official YandereSimulator_Data/StreamingAssets/*Template.png as the pixel-accurate base
and applies luminance-preserving RGB color grading:
  - face.png: Preserves Ayano's exact white sclera, eyelashes, nose shadow, mouth linework,
              and anime facial shading; shifts ONLY skin pixels to soft pastel pale pink,
              tints ONLY greyscale iris pixels to rosy pink-violet, adds subtle Gaussian-blurred
              dusty-rose eyeshadow, soft crimson lip tint, and ONE tiny clean hot-pink cheek heart.
  - hair.png: Preserves HairTemplate.png strand highlights & shadows; deep jet-black base
              with clean, soft-blended hot-pink (G1) or pastel-pink (G3) sections.
  - outfits : Crisp gothic black + hot pink + white collar/trim (G1) and gothic black +
              blush pink + subtle clean accents (G3), preserving all original fabric folds.

Uses only Python stdlib + Pillow (PIL).
"""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

STREAMING_DIR = "/home/admin/Documenti/Apps/YANMOD/YandereSimulator/YandereSimulator_Data/StreamingAssets"
ASSETS_ROOT = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets"
SIZE = 1024

REF_SKIN = (242.0, 206.0, 181.0)
REF_SKIN_LUM = 0.299 * REF_SKIN[0] + 0.587 * REF_SKIN[1] + 0.114 * REF_SKIN[2]


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def clamp_byte(v):
    return 0 if v < 0 else (255 if v > 255 else int(round(v)))


def blend_rgb(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (
        clamp_byte(c1[0] * (1.0 - t) + c2[0] * t),
        clamp_byte(c1[1] * (1.0 - t) + c2[1] * t),
        clamp_byte(c1[2] * (1.0 - t) + c2[2] * t),
    )


def skin_likeness(r, g, b):
    """Smooth weight [0.0, 1.0] for Ayano's peach skin (preserves sclera, highlights, dark linework)."""
    mx = max(r, g, b)
    if mx < 85:
        return 0.0
    if not (r >= g - 2 and g >= b - 2):
        return 0.0
    diff_rb = r - b
    diff_rg = r - g
    if diff_rb < 10 or diff_rb > 115 or diff_rg > 75:
        return 0.0
    sat_w = min(1.0, max(0.0, (diff_rb - 10.0) / 14.0))
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    lum_w = min(1.0, max(0.0, (lum - 95.0) / 55.0))
    return sat_w * lum_w


def is_ayano_skin(r, g, b):
    return skin_likeness(r, g, b) > 0.35


def is_white_fabric(r, g, b):
    mx = max(r, g, b)
    mn = min(r, g, b)
    return mx > 165 and (mx - mn) < 22


def map_skin_pixel(r, g, b, target_base, target_shadow):
    """Luminance-preserving skin recolor to Draculaura's soft pastel pale pink."""
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    ratio = lum / REF_SKIN_LUM
    warmth = max(0.0, min(1.0, ((r - g) - 30.0) / 42.0))
    base = blend_rgb(target_base, target_shadow, warmth * 0.55)
    scale = max(0.55, min(1.08, ratio ** 0.85))
    return (
        clamp_byte(base[0] * scale),
        clamp_byte(base[1] * scale),
        clamp_byte(base[2] * scale),
    )


def map_fabric_pixel(r, g, b, target_rgb, contrast=1.05, floor=0.30, ref_lum=0.68):
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    factor = max(floor, min(1.25, (lum / ref_lum) ** contrast))
    return (
        clamp_byte(target_rgb[0] * factor),
        clamp_byte(target_rgb[1] * factor),
        clamp_byte(target_rgb[2] * factor),
    )


def tint_iris_pixel(r, g, b, iris_mid, iris_bright, iris_dark):
    """Luminance-preserving recolor for FaceTemplate's greyscale anime iris -> rosy pink-violet."""
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if lum >= 0.88:
        return (r, g, b)
    if lum <= 0.13:
        return blend_rgb((20, 10, 18), iris_dark, lum / 0.13 * 0.25)
    if lum > 0.72:
        t = (lum - 0.72) / (0.88 - 0.72)
        return blend_rgb(iris_bright, (255, 255, 255), t)
    t = (lum - 0.13) / (0.72 - 0.13)
    if t < 0.48:
        return blend_rgb(iris_dark, iris_mid, t / 0.48)
    return blend_rgb(iris_mid, iris_bright, (t - 0.48) / 0.52)


def draw_heart(draw, cx, cy, size, fill_rgba):
    """Draws a tiny crisp symmetrical heart centered at (cx, cy)."""
    pts = []
    steps = 28
    for i in range(steps):
        t = 2.0 * math.pi * i / steps
        hx = 16.0 * (math.sin(t) ** 3)
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * size / 16.0, cy + hy * size / 16.0))
    draw.polygon(pts, fill=fill_rgba)


def get_palette(gen):
    if gen == "G1":
        return {
            "dir_name": "Draculaura_G1",
            "skin_base": hex_rgb("#F8D8E4"),
            "skin_shadow": hex_rgb("#DFAEC2"),
            # Rosy pink-violet anime eyes
            "iris_dark": hex_rgb("#641856"),
            "iris_mid": hex_rgb("#D84A98"),
            "iris_bright": hex_rgb("#FF9CD2"),
            "eyeshadow": hex_rgb("#C96490"),
            "lip_tint": hex_rgb("#C22454"),
            "heart_color": hex_rgb("#FF2484"),
            # G1: Crisp black + hot pink + white collar/trim
            "skirt_base": hex_rgb("#1A111D"),
            "skirt_ribbon": hex_rgb("#E82C7E"),
            "skirt_trim": hex_rgb("#F5F0F5"),
            "top_base": hex_rgb("#DE2B78"),
            "collar_base": hex_rgb("#F5F0F5"),
            "collar_stripe": hex_rgb("#1B111E"),
            "tie_color": hex_rgb("#F5F0F5"),
            "sock_base": hex_rgb("#221526"),
            "sock_accent": hex_rgb("#E82C7E"),
            "shoe_base": hex_rgb("#180F1B"),
            "panties": hex_rgb("#261224"),
            # Deep jet-black base + soft-blended hot-pink sections
            "hair_dark": hex_rgb("#0E0912"),
            "hair_base": hex_rgb("#1C1321"),
            "hair_highlight": hex_rgb("#382840"),
            "hair_pink_dark": hex_rgb("#8C144C"),
            "hair_pink_mid": hex_rgb("#E82E82"),
            "hair_pink_hi": hex_rgb("#FF7AB8"),
            "hair_tie": hex_rgb("#E82E82"),
            "acc_black": hex_rgb("#1B121F"),
            "acc_pink": hex_rgb("#F22E84"),
        }
    else:
        return {
            "dir_name": "Draculaura_G3",
            "skin_base": hex_rgb("#FADEE8"),
            "skin_shadow": hex_rgb("#E2B4C6"),
            # Soft rosy orchid-pink anime eyes
            "iris_dark": hex_rgb("#6E2268"),
            "iris_mid": hex_rgb("#E05EA8"),
            "iris_bright": hex_rgb("#FFB0DE"),
            "eyeshadow": hex_rgb("#D676A4"),
            "lip_tint": hex_rgb("#BA2C5E"),
            "heart_color": hex_rgb("#FF3692"),
            # G3: Gothic black + blush pink + subtle crisp accents
            "skirt_base": hex_rgb("#E66CA4"),
            "skirt_ribbon": hex_rgb("#1A101D"),
            "skirt_trim": hex_rgb("#1A101D"),
            "top_base": hex_rgb("#1D1322"),
            "collar_base": hex_rgb("#F08AB8"),
            "collar_stripe": hex_rgb("#1A101D"),
            "tie_color": hex_rgb("#E868A4"),
            "sock_base": hex_rgb("#2A1B2E"),
            "sock_accent": hex_rgb("#F08AB8"),
            "shoe_base": hex_rgb("#1B101E"),
            "panties": hex_rgb("#E66CA4"),
            # Deep jet-black base + soft-blended pastel-pink sections
            "hair_dark": hex_rgb("#0F0A13"),
            "hair_base": hex_rgb("#1D1422"),
            "hair_highlight": hex_rgb("#3A2A42"),
            "hair_pink_dark": hex_rgb("#9E4A74"),
            "hair_pink_mid": hex_rgb("#F49AC2"),
            "hair_pink_hi": hex_rgb("#FFC8E2"),
            "hair_tie": hex_rgb("#F08AB8"),
            "acc_black": hex_rgb("#18101C"),
            "acc_pink": hex_rgb("#F85CA4"),
        }


def generate_face(gen, pal):
    """
    Template-preserving 1024x1024 Draculaura face texture from FaceTemplate.png:
      - Keeps white sclera, black eyelashes, nose shadow, mouth linework, ear creases, and highlights intact.
      - Shifts ONLY skin pixels to soft pastel pale pink.
      - Tints ONLY greyscale iris pixels to rosy pink-violet.
      - Adds subtle Gaussian-blurred dusty-rose eyeshadow, soft crimson lip tint, and ONE tiny cheek heart.
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "FaceTemplate.png")).convert("RGBA")
    src = tpl.load()

    out = tpl.copy()
    dst = out.load()

    ecx, ecy = 914.0, 162.0
    erx, ery = 108.0, 144.0

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = src[x, y]

            if (x < 112 and y < 38) or (x < 64 and 34 <= y < 102):
                dst[x, y] = (r, g, b, 255)
                continue

            if x >= 805 and 310 <= y < 590:
                dst[x, y] = (r, g, b, 255)
                continue

            if x >= 786 and y < 312:
                dx = (x - ecx) / erx
                dy = (y - ecy) / ery
                if dx * dx + dy * dy <= 1.02:
                    c = tint_iris_pixel(r, g, b, pal["iris_mid"], pal["iris_bright"], pal["iris_dark"])
                    dst[x, y] = c + (255,)
                else:
                    w = skin_likeness(r, g, b)
                    if w > 0.0:
                        mapped = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                        dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                    else:
                        dst[x, y] = (r, g, b, 255)
                continue

            if 700 <= x < 786 and y < 130:
                w = skin_likeness(r, g, b)
                if w > 0.0:
                    mapped = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                    dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                else:
                    dst[x, y] = (r, g, b, 255)
                continue

            if x < 805 and y < 630:
                if a < 10 or (r > 251 and g > 251 and b > 251):
                    if (270 <= x <= 310 and 320 <= y <= 355) or (490 <= x <= 530 and 320 <= y <= 355):
                        dst[x, y] = (r, g, b, 255)
                    else:
                        dst[x, y] = pal["skin_base"] + (255,)
                else:
                    w = skin_likeness(r, g, b)
                    if w > 0.0:
                        mapped = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                        dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                    else:
                        dst[x, y] = (r, g, b, 255)
                continue

            dst[x, y] = pal["skin_base"] + (255,)

    # Subtle dusty-rose eyeshadow & soft blush
    makeup = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(makeup)
    for side in (-1, 1):
        ex = 402 + side * 83
        ey = 282
        mdraw.ellipse([ex - 36, ey - 18, ex + 36, ey + 14], fill=pal["eyeshadow"] + (68,))
        cx = 402 + side * 108
        cy = 365
        mdraw.ellipse([cx - 34, cy - 18, cx + 34, cy + 18], fill=(255, 130, 185, 36))
    makeup = makeup.filter(ImageFilter.GaussianBlur(radius=9.0))
    out.alpha_composite(makeup)

    # Soft crimson lip tint over FaceTemplate's exact mouth line (402, 442)
    lips = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(lips)
    mx, my = 402, 442
    ldraw.ellipse([mx - 30, my - 7, mx + 30, my + 9], fill=pal["lip_tint"] + (98,))
    lips = lips.filter(ImageFilter.GaussianBlur(radius=3.2))
    out.alpha_composite(lips)

    # ONE tiny clean hot-pink heart on Draculaura's cheek
    heart_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(heart_layer)
    draw_heart(hdraw, cx=496, cy=362, size=9.5, fill_rgba=pal["heart_color"] + (235,))
    heart_layer = heart_layer.filter(ImageFilter.GaussianBlur(radius=0.35))
    out.alpha_composite(heart_layer)

    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "face.png"))


def generate_uniform_variant(gen, pal, template_name, out_name, variant_kind):
    """
    Clean template-preserving 1024x1024 uniform texture (Seifuku, Sweater, Blazer)
    preserving original fabric folds & exact skin tone match with face.png.
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, template_name)).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]

            # 1. Pleated Skirt (x=0..526, y=0..236)
            if x < 526 and y < 236:
                skirt_ref = 0.22 if variant_kind == "seifuku" else 0.72
                c = map_fabric_pixel(r, g, b, pal["skirt_base"], contrast=0.95, floor=0.48, ref_lum=skirt_ref)
                if 210 <= y <= 216:
                    c = map_fabric_pixel(r, g, b, pal["skirt_ribbon"], contrast=0.65, floor=0.65, ref_lum=skirt_ref)
                elif 220 <= y <= 228:
                    c = map_fabric_pixel(r, g, b, pal["skirt_trim"], contrast=0.75, floor=0.40, ref_lum=skirt_ref)
                elif y < 18:
                    c = map_fabric_pixel(r, g, b, hex_rgb("#180F1B"), contrast=0.8, floor=0.35, ref_lum=skirt_ref)
                dst[x, y] = c + (255,)

            # 2. Thighs / Hips / Legs (x=0..512, y=236..572)
            elif x < 512 and 236 <= y < 572:
                if is_white_fabric(r, g, b):
                    dst[x, y] = map_fabric_pixel(r, g, b, pal["panties"], contrast=0.9, floor=0.38) + (255,)
                else:
                    skin_c = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                    if gen == "G3":
                        skin_c = blend_rgb(skin_c, (24, 16, 26), 0.36)
                    dst[x, y] = skin_c + (255,)

            # 3. Socks / Stockings (x=0..512, y=572..740)
            elif x < 512 and 572 <= y < 740:
                if 578 <= y <= 588:
                    c = pal["sock_accent"]
                else:
                    c = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.88, floor=0.34)
                dst[x, y] = c + (255,)

            # 4. Hands / Arms / Neck Skin (or Shoes on Sweater/Blazer)
            elif x < 512 and y >= 740:
                if variant_kind in ("sweater", "blazer") and x < 292:
                    c = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.1, floor=0.22)
                    dst[x, y] = c + (255,)
                elif is_ayano_skin(r, g, b):
                    dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                else:
                    c = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.9, floor=0.25)
                    dst[x, y] = c + (255,)

            # 5. Right half: Top / Collar / Bow / Shoes
            else:
                if variant_kind == "seifuku":
                    if r > g + 35 and r > b + 35:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=0.80, floor=0.60, ref_lum=0.24) + (255,)
                    elif x < 800 and y >= 745:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.1, floor=0.20) + (255,)
                    elif (x >= 800 and y >= 805) or (x >= 948 and y < 355):
                        if is_white_fabric(r, g, b):
                            dst[x, y] = pal["collar_stripe"] + (255,)
                        else:
                            dst[x, y] = map_fabric_pixel(r, g, b, pal["collar_base"], contrast=0.92, floor=0.48, ref_lum=0.25) + (255,)
                    else:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.02, floor=0.38, ref_lum=0.78) + (255,)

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
                shirt_col = hex_rgb("#DE2B78") if gen == "G1" else hex_rgb("#F08AB8")
                dst[x, y] = map_fabric_pixel(r, g, b, shirt_col, contrast=1.0, floor=0.40) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.0, floor=0.25) + (255,)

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
                suit_col = hex_rgb("#1A0F1D") if gen == "G1" else hex_rgb("#E66CA4")
                dst[x, y] = map_fabric_pixel(r, g, b, suit_col, contrast=1.05, floor=0.32) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["acc_pink"], contrast=0.85, floor=0.45) + (255,)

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
    Clean template-preserving Draculaura hair texture from HairTemplate.png:
      - Deep jet-black base with clean, soft-blended hot-pink (G1) or pastel-pink (G3)
        vertical sections following the template's strand flow (Gaussian-blurred, zero harsh stripes).
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "HairTemplate.png")).convert("RGBA")
    src = tpl.load()

    # Smooth full-canvas vertical strand luminance for non-default hairstyles
    base_lum = Image.new("L", (SIZE, SIZE), 128)
    bdraw = ImageDraw.Draw(base_lum)
    for x in range(SIZE):
        v = 128 + int(18 * math.sin(x * 0.17) + 10 * math.sin(x * 0.43) + 6 * math.cos(x * 0.91))
        bdraw.line([(x, 0), (x, SIZE)], fill=max(70, min(195, v)))
    sheen = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(sheen).rectangle([0, 170, SIZE, 255], fill=55)
    sheen = sheen.filter(ImageFilter.GaussianBlur(radius=28.0))
    base_lum = base_lum.filter(ImageFilter.GaussianBlur(radius=1.2))
    bl_px = base_lum.load()
    sh_px = sheen.load()

    # Soft-blended pink section mask following vertical strand flow
    pm = Image.new("L", (SIZE, SIZE), 0)
    pmd = ImageDraw.Draw(pm)
    if gen == "G1":
        # Classic jet-black with clean, tasteful hot-pink sections
        for x0, x1 in ((90, 175), (430, 515), (760, 840)):
            pmd.rectangle([x0, 0, x1, SIZE], fill=215)
        pm = pm.filter(ImageFilter.GaussianBlur(radius=22.0))
    else:
        # G3 modern split-dye: smooth pastel-pink left half, jet-black right half
        pmd.rectangle([0, 0, 480, SIZE], fill=235)
        pm = pm.filter(ImageFilter.GaussianBlur(radius=26.0))
    pm_px = pm.load()

    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            in_template_hair = (y >= 550) or (x >= 805 and y >= 312)
            in_watermark = (x < 82 and 680 <= y < 775)
            in_hair_tie = (30 <= x <= 310 and y >= 950)

            if in_hair_tie:
                r, g, b, _ = src[x, y]
                c = map_fabric_pixel(r, g, b, pal["hair_tie"], contrast=0.9, floor=0.42, ref_lum=0.65)
                dst[x, y] = c + (255,)
                continue

            if in_template_hair and not in_watermark:
                r, g, b, _ = src[x, y]
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                t = max(0.0, min(1.0, (lum - 0.12) / 0.36))
            else:
                lum_val = min(255, bl_px[x, y] + sh_px[x, y])
                t = max(0.0, min(1.0, (lum_val - 75.0) / 145.0))

            if t < 0.5:
                blk = blend_rgb(pal["hair_dark"], pal["hair_base"], t / 0.5)
                pnk = blend_rgb(pal["hair_pink_dark"], pal["hair_pink_mid"], t / 0.5)
            else:
                blk = blend_rgb(pal["hair_base"], pal["hair_highlight"], (t - 0.5) / 0.5)
                pnk = blend_rgb(pal["hair_pink_mid"], pal["hair_pink_hi"], (t - 0.5) / 0.5)

            pw = pm_px[x, y] / 255.0
            dst[x, y] = blend_rgb(blk, pnk, pw) + (255,)

    out.save(os.path.join(ASSETS_ROOT, pal["dir_name"], "hair.png"))


def generate_accessory_textures(gen, pal):
    """Generates clean 1024x1024 accessory_tex.png and glasses_tex.png for Draculaura."""
    img = Image.new("RGBA", (SIZE, SIZE), pal["acc_black"] + (255,))
    draw = ImageDraw.Draw(img)

    # Left half: Rich gothic black velvet
    blk_hi = hex_rgb("#301E36")
    blk_lo = pal["acc_black"]
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(blk_hi, blk_lo, t)
        draw.line([(0, y), (SIZE // 2, y)], fill=c + (255,))

    # Right half: Hot-pink satin ribbon with smooth sheen
    pink_hi = hex_rgb("#FF8EC6")
    pink_mid = pal["acc_pink"]
    pink_lo = hex_rgb("#A61858")
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(pink_hi, pink_mid, t / 0.4) if t < 0.4 else blend_rgb(pink_mid, pink_lo, (t - 0.4) / 0.6)
        draw.line([(SIZE // 2, y), (SIZE, y)], fill=c + (255,))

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
        print(f"[OK] Generated 11 v1.2.0 template-preserving textures for {pal['dir_name']}")


if __name__ == "__main__":
    main()
