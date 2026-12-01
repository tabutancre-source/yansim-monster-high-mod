#!/usr/bin/env python3
"""
v2.0.0 Core 6 Monster High G1 Roster Texture, Icon & Manifest Generator.

Outputs self-contained character packs into:
  dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Characters/<id>/
for all 6 Core G1 protagonists:
  1. clawdeen   — Clawdeen Wolf
  2. draculaura — Draculaura
  3. frankie    — Frankie Stein (heterochromia: right=#34D399, left=#60A5FA)
  4. cleo       — Cleo de Nile
  5. lagoona    — Lagoona Blue
  6. ghoulia    — Ghoulia Yelps

Every 1024x1024 body/face/hair texture is luminance-graded directly over official
`YandereSimulator_Data/StreamingAssets/*Template.png` (never shipped in dist/),
preserving 100% of Ayano's crisp white sclera, black eyelashes, eyebrows, nose shadow,
mouth linework, and garment fold shading.

Uses only Python stdlib + Pillow (PIL).
"""

import json
import math
import os
from PIL import Image, ImageDraw, ImageFilter

STREAMING_DIR = "/home/admin/Documenti/Apps/YANMOD/YandereSimulator/YandereSimulator_Data/StreamingAssets"
CHARACTERS_ROOT = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Characters"
SIZE = 1024
ACC_SIZE = 512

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
    """
    Smooth weight [0.0, 1.0] detecting Ayano's peach skin in *Template.png while
    strictly excluding crisp dark linework (brows, nose, mouth, ear creases),
    pure white sclera/highlights, and saturated red mouth interior.
    """
    mx = max(r, g, b)
    if mx < 85:
        return 0.0
    if not (r >= g - 2 and g >= b - 2):
        return 0.0
    diff_rb = r - b
    diff_rg = r - g
    if diff_rb < 10:
        return 0.0
    sat_w = min(1.0, max(0.0, (diff_rb - 10.0) / 14.0))
    if diff_rb > 115 or diff_rg > 75:
        return 0.0
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    lum_w = min(1.0, max(0.0, (lum - 92.0) / 55.0))
    return sat_w * lum_w


def is_ayano_skin(r, g, b):
    return skin_likeness(r, g, b) > 0.35


def is_white_fabric(r, g, b):
    mx = max(r, g, b)
    mn = min(r, g, b)
    return mx > 165 and (mx - mn) < 22


def map_skin_pixel(r, g, b, target_base, target_shadow):
    """
    Hue-accurate, luminance-preserving monster skin recoloring (works for warm brown/olive
    AND cool pastel-pink, mint-green, seafoam-aqua, and zombie-grey without orange cast
    or blown-out white highlights).
    """
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    ratio = lum / REF_SKIN_LUM
    # Contour/blush zones in FaceTemplate have elevated (r - g)
    contour = max(0.0, min(1.0, ((r - g) - 30.0) / 42.0))
    base = blend_rgb(target_base, target_shadow, contour * 0.62)

    # Soft knee above 1.0 so pastel skins retain their signature tint even on bright highlights
    if ratio <= 1.0:
        scale = max(0.46, ratio ** 1.04)
        return (
            clamp_byte(base[0] * scale),
            clamp_byte(base[1] * scale),
            clamp_byte(base[2] * scale),
        )
    else:
        hi_t = min(0.32, (ratio - 1.0) * 0.85)
        return blend_rgb(base, (252, 252, 254), hi_t)


def map_fabric_pixel(r, g, b, target_rgb, contrast=1.05, floor=0.30, ref_lum=0.68):
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    factor = max(floor, min(1.24, (lum / ref_lum) ** contrast))
    return (
        clamp_byte(target_rgb[0] * factor),
        clamp_byte(target_rgb[1] * factor),
        clamp_byte(target_rgb[2] * factor),
    )


def tint_iris_pixel(r, g, b, iris_mid, iris_bright, iris_dark):
    """
    Surgical luminance-preserving recolor for FaceTemplate.png's greyscale anime iris.
    Leaves pure white specular highlights (>=0.88) and dark limbal ring/pupil (<=0.13) 100% crisp.
    """
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if lum >= 0.88:
        return (r, g, b)
    if lum <= 0.13:
        return blend_rgb((14, 12, 16), iris_dark, (lum / 0.13) * 0.25)
    if lum > 0.72:
        t = (lum - 0.72) / (0.88 - 0.72)
        return blend_rgb(iris_bright, (255, 255, 255), t)
    t = (lum - 0.13) / (0.72 - 0.13)
    if t < 0.48:
        return blend_rgb(iris_dark, iris_mid, t / 0.48)
    return blend_rgb(iris_mid, iris_bright, (t - 0.48) / 0.52)


ROSTER_SPECS = [
    {
        "id": "clawdeen",
        "displayName": "Clawdeen Wolf",
        "subtitle": "G1 Classic (2010)",
        "accent": "#8E44AD",
        "skinTintHex": "#BA7846",
        "garmentTintHex": "#5B247A",
        "eyeColorHex": "#E0961A",
        "leftEyeColorHex": "",
        "rightEyeColorHex": "",
        "skin_base": hex_rgb("#BA7846"),
        "skin_shadow": hex_rgb("#8F522B"),
        "iris_dark": hex_rgb("#592E06"),
        "iris_mid": hex_rgb("#D88E18"),
        "iris_bright": hex_rgb("#FFD84D"),
        "eyeshadow": hex_rgb("#8E44AD"),
        "eyeshadow_alpha": 78,
        "eyeliner_gold": False,
        "lip_tint": hex_rgb("#A63452"),
        "lip_alpha": 96,
        "mark": None,
        "freckles": False,
        # Uniform: Deep royal purple + matte black + gold trim
        "skirt_base": hex_rgb("#1B1322"),
        "skirt_trim": hex_rgb("#E8BE42"),
        "top_base": hex_rgb("#56217A"),
        "collar_base": hex_rgb("#1B1322"),
        "collar_stripe": hex_rgb("#E8BE42"),
        "tie_color": hex_rgb("#3B144A"),
        "sock_base": hex_rgb("#21132B"),
        "sock_stripe": hex_rgb("#682E8C"),
        "sock_accent": hex_rgb("#E8BE42"),
        "shoe_base": hex_rgb("#18101E"),
        "panties": hex_rgb("#2C163B"),
        # Hair: Rich espresso-brown
        "hair_dark": hex_rgb("#26130A"),
        "hair_base": hex_rgb("#4A2816"),
        "hair_highlight": hex_rgb("#6E4026"),
        "hair_streak": None,
        "hair_streak_sharp": False,
        "hair_tie": hex_rgb("#682E8C"),
        "attachment": {
            "name": "wolf_ears",
            "meshPath": "wolf_ears.obj",
            "texturePath": "ears_tex.png",
            "bone": "Head",
            "localPosition": [0.0, 0.118, 0.010],
            "localEuler": [0.0, 0.0, 0.0],
            "localScale": [0.96, 0.96, 0.96],
            "transparentSubmesh": "",
            "transparentColorHex": "",
        },
    },
    {
        "id": "draculaura",
        "displayName": "Draculaura",
        "subtitle": "G1 Classic (2010)",
        "accent": "#FF4FA3",
        "skinTintHex": "#F6D6E3",
        "garmentTintHex": "#FF4FA3",
        "eyeColorHex": "#F0529C",
        "leftEyeColorHex": "",
        "rightEyeColorHex": "",
        "skin_base": hex_rgb("#F6D6E3"),
        "skin_shadow": hex_rgb("#D69AB4"),
        "iris_dark": hex_rgb("#6B1846"),
        "iris_mid": hex_rgb("#E64994"),
        "iris_bright": hex_rgb("#FF9AD0"),
        "eyeshadow": hex_rgb("#E04892"),
        "eyeshadow_alpha": 68,
        "eyeliner_gold": False,
        "lip_tint": hex_rgb("#D9296A"),
        "lip_alpha": 108,
        "mark": "heart",
        "freckles": False,
        # Uniform: Crisp black + hot-pink + white lace-collar aesthetic
        "skirt_base": hex_rgb("#F7F3F7"),
        "skirt_trim": hex_rgb("#FF4FA3"),
        "top_base": hex_rgb("#EB3B90"),
        "collar_base": hex_rgb("#17141B"),
        "collar_stripe": hex_rgb("#FAF7FA"),
        "tie_color": hex_rgb("#F7F2F7"),
        "sock_base": hex_rgb("#1C1621"),
        "sock_stripe": hex_rgb("#FF4FA3"),
        "sock_accent": hex_rgb("#FAF7FA"),
        "shoe_base": hex_rgb("#241520"),
        "panties": hex_rgb("#E03E8C"),
        # Hair: Jet-black with soft hot-pink sections
        "hair_dark": hex_rgb("#100E14"),
        "hair_base": hex_rgb("#1E1A26"),
        "hair_highlight": hex_rgb("#352E42"),
        "hair_streak": hex_rgb("#FF4FA3"),
        "hair_streak_sharp": False,
        "hair_tie": hex_rgb("#FF4FA3"),
        "attachment": {
            "name": "draculaura_headband",
            "meshPath": "draculaura_headband.obj",
            "texturePath": "headband_tex.png",
            "bone": "Head",
            "localPosition": [0.0, 0.116, 0.008],
            "localEuler": [0.0, 0.0, 0.0],
            "localScale": [1.0, 1.0, 1.0],
            "transparentSubmesh": "",
            "transparentColorHex": "",
        },
    },
    {
        "id": "frankie",
        "displayName": "Frankie Stein",
        "subtitle": "G1 Classic (2010)",
        "accent": "#34D399",
        "skinTintHex": "#C5E8D7",
        "garmentTintHex": "#1D8A99",
        # Heterochromia! Right eye = emerald green, Left eye = icy electric blue
        "eyeColorHex": "#34D399",
        "rightEyeColorHex": "#34D399",
        "leftEyeColorHex": "#60A5FA",
        "skin_base": hex_rgb("#C5E8D7"),
        "skin_shadow": hex_rgb("#88BEA5"),
        "iris_dark": hex_rgb("#0F4C3A"),
        "iris_mid": hex_rgb("#24B888"),
        "iris_bright": hex_rgb("#7CF2C6"),
        "eyeshadow": hex_rgb("#2D9A8C"),
        "eyeshadow_alpha": 52,
        "eyeliner_gold": False,
        "lip_tint": hex_rgb("#BE2E4A"),
        "lip_alpha": 98,
        "mark": "stitch",
        "freckles": False,
        # Uniform: Classic turquoise/black/red-accented preppy plaid-inspired sailor trim + black/red tie
        "skirt_base": hex_rgb("#195E6E"),
        "skirt_trim": hex_rgb("#E11D48"),
        "top_base": hex_rgb("#EBF4F6"),
        "collar_base": hex_rgb("#192028"),
        "collar_stripe": hex_rgb("#2CC2D1"),
        "tie_color": hex_rgb("#181C22"),
        "sock_base": hex_rgb("#1B222A"),
        "sock_stripe": hex_rgb("#2299AA"),
        "sock_accent": hex_rgb("#E11D48"),
        "shoe_base": hex_rgb("#161A20"),
        "panties": hex_rgb("#1F7A8C"),
        # Hair: High-contrast black & platinum-white streaked hair
        "hair_dark": hex_rgb("#0F1115"),
        "hair_base": hex_rgb("#1E222B"),
        "hair_highlight": hex_rgb("#383F4D"),
        "hair_streak": hex_rgb("#F2F6FA"),
        "hair_streak_sharp": True,
        "hair_tie": hex_rgb("#1E8899"),
        "attachment": {
            "name": "frankie_bolts",
            "meshPath": "frankie_bolts.obj",
            "texturePath": "bolts_tex.png",
            "bone": "Neck",
            "localPosition": [0.0, 0.016, 0.008],
            "localEuler": [0.0, 0.0, 0.0],
            "localScale": [1.0, 1.0, 1.0],
            "transparentSubmesh": "",
            "transparentColorHex": "",
        },
    },
    {
        "id": "cleo",
        "displayName": "Cleo de Nile",
        "subtitle": "G1 Classic (2010)",
        "accent": "#D4AF37",
        "skinTintHex": "#D9A26E",
        "garmentTintHex": "#169B96",
        "eyeColorHex": "#20C4B7",
        "leftEyeColorHex": "",
        "rightEyeColorHex": "",
        "skin_base": hex_rgb("#D9A26E"),
        "skin_shadow": hex_rgb("#AE7543"),
        "iris_dark": hex_rgb("#0B4F4C"),
        "iris_mid": hex_rgb("#1CB5AA"),
        "iris_bright": hex_rgb("#74F5E8"),
        "eyeshadow": hex_rgb("#D4AF37"),
        "eyeshadow_alpha": 76,
        "eyeliner_gold": True,
        "lip_tint": hex_rgb("#A82A3E"),
        "lip_alpha": 100,
        "mark": "gem",
        "freckles": False,
        # Uniform: Rich turquoise + matte black + Egyptian gold trim
        "skirt_base": hex_rgb("#181615"),
        "skirt_trim": hex_rgb("#E5BE46"),
        "top_base": hex_rgb("#16928E"),
        "collar_base": hex_rgb("#1A1715"),
        "collar_stripe": hex_rgb("#E5BE46"),
        "tie_color": hex_rgb("#D4AF37"),
        "sock_base": hex_rgb("#2B231A"),
        "sock_stripe": hex_rgb("#C9A34E"),
        "sock_accent": hex_rgb("#20C4B7"),
        "shoe_base": hex_rgb("#241B12"),
        "panties": hex_rgb("#168582"),
        # Hair: Dark espresso-black with subtle golden-tinsel sheen
        "hair_dark": hex_rgb("#140E0B"),
        "hair_base": hex_rgb("#261A14"),
        "hair_highlight": hex_rgb("#453022"),
        "hair_streak": hex_rgb("#E8C252"),
        "hair_streak_sharp": False,
        "hair_tie": hex_rgb("#D4AF37"),
        "attachment": {
            "name": "cleo_diadem",
            "meshPath": "cleo_diadem.obj",
            "texturePath": "diadem_tex.png",
            "bone": "Head",
            "localPosition": [0.0, 0.132, 0.010],
            "localEuler": [0.0, 0.0, 0.0],
            "localScale": [1.0, 1.0, 1.0],
            "transparentSubmesh": "",
            "transparentColorHex": "",
        },
    },
    {
        "id": "lagoona",
        "displayName": "Lagoona Blue",
        "subtitle": "G1 Classic (2010)",
        "accent": "#38BDF8",
        "skinTintHex": "#BCEAF2",
        "garmentTintHex": "#26B7D4",
        "eyeColorHex": "#2DD4BF",
        "leftEyeColorHex": "",
        "rightEyeColorHex": "",
        "skin_base": hex_rgb("#BCEAF2"),
        "skin_shadow": hex_rgb("#82BAC7"),
        "iris_dark": hex_rgb("#0F544F"),
        "iris_mid": hex_rgb("#24C2B0"),
        "iris_bright": hex_rgb("#7FF7E4"),
        "eyeshadow": hex_rgb("#38BDF8"),
        "eyeshadow_alpha": 58,
        "eyeliner_gold": False,
        "lip_tint": hex_rgb("#E8667E"),
        "lip_alpha": 92,
        "mark": None,
        "freckles": True,
        # Uniform: Aquamarine + coral-pink + black sporty sailor trim
        "skirt_base": hex_rgb("#171E28"),
        "skirt_trim": hex_rgb("#F46482"),
        "top_base": hex_rgb("#2EC2DE"),
        "collar_base": hex_rgb("#171E28"),
        "collar_stripe": hex_rgb("#F46482"),
        "tie_color": hex_rgb("#F46482"),
        "sock_base": hex_rgb("#18222E"),
        "sock_stripe": hex_rgb("#2EC2DE"),
        "sock_accent": hex_rgb("#F46482"),
        "shoe_base": hex_rgb("#16202B"),
        "panties": hex_rgb("#25A8C4"),
        # Hair: Warm sunlit blonde with soft aquamarine streaks/tips
        "hair_dark": hex_rgb("#8F6722"),
        "hair_base": hex_rgb("#D6AC4E"),
        "hair_highlight": hex_rgb("#FCE292"),
        "hair_streak": hex_rgb("#49D8EC"),
        "hair_streak_sharp": False,
        "hair_tie": hex_rgb("#F46482"),
        "attachment": {
            "name": "lagoona_fins",
            "meshPath": "lagoona_fins.obj",
            "texturePath": "fins_tex.png",
            "bone": "Head",
            "localPosition": [0.0, 0.052, 0.006],
            "localEuler": [0.0, 0.0, 0.0],
            "localScale": [1.0, 1.0, 1.0],
            "transparentSubmesh": "fin_web",
            "transparentColorHex": "#7CE8F878",
        },
    },
    {
        "id": "ghoulia",
        "displayName": "Ghoulia Yelps",
        "subtitle": "G1 Classic (2010)",
        "accent": "#E11D48",
        "skinTintHex": "#CED5DC",
        "garmentTintHex": "#C81E3E",
        "eyeColorHex": "#60A5FA",
        "leftEyeColorHex": "",
        "rightEyeColorHex": "",
        "skin_base": hex_rgb("#CED5DC"),
        "skin_shadow": hex_rgb("#949FA9"),
        "iris_dark": hex_rgb("#1E3A6E"),
        "iris_mid": hex_rgb("#4F94E8"),
        "iris_bright": hex_rgb("#A8D8FF"),
        "eyeshadow": hex_rgb("#526075"),
        "eyeshadow_alpha": 70,
        "eyeliner_gold": False,
        "lip_tint": hex_rgb("#B81D3D"),
        "lip_alpha": 112,
        "mark": None,
        "freckles": False,
        # Uniform: Crimson red + charcoal black + cool grey trim
        "skirt_base": hex_rgb("#1A1D24"),
        "skirt_trim": hex_rgb("#CBD5E1"),
        "top_base": hex_rgb("#C81E3E"),
        "collar_base": hex_rgb("#181B22"),
        "collar_stripe": hex_rgb("#E2E8F0"),
        "tie_color": hex_rgb("#181B22"),
        "sock_base": hex_rgb("#1A1D24"),
        "sock_stripe": hex_rgb("#C81E3E"),
        "sock_accent": hex_rgb("#CBD5E1"),
        "shoe_base": hex_rgb("#16181E"),
        "panties": hex_rgb("#9E1932"),
        # Hair: Pastel powder-blue
        "hair_dark": hex_rgb("#356291"),
        "hair_base": hex_rgb("#6BA6DE"),
        "hair_highlight": hex_rgb("#AEE0FF"),
        "hair_streak": None,
        "hair_streak_sharp": False,
        "hair_tie": hex_rgb("#C81E3E"),
        "attachment": {
            "name": "ghoulia_glasses",
            "meshPath": "ghoulia_glasses.obj",
            "texturePath": "glasses_tex.png",
            "bone": "Head",
            "localPosition": [0.0, 0.045, 0.114],
            "localEuler": [0.0, 0.0, 0.0],
            "localScale": [1.0, 1.0, 1.0],
            "transparentSubmesh": "lens",
            "transparentColorHex": "#DCEEFF2E",
        },
    },
]


def draw_cheek_heart(img, cx, cy, color_rgb, radius=7.5):
    """Crisp 4x-supersampled tiny gothic cheek heart for Draculaura."""
    ss = 4
    box = 28
    patch = Image.new("RGBA", (box * ss, box * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)
    pts = []
    for i in range(48):
        t = 2.0 * math.pi * i / 48.0
        x = (box * 0.5 + radius * (math.sin(t) ** 3)) * ss
        y = (box * 0.5 - radius * (0.80 * math.cos(t) - 0.32 * math.cos(2 * t) - 0.13 * math.cos(3 * t) - 0.05 * math.cos(4 * t))) * ss
        pts.append((x, y))
    d.polygon(pts, fill=color_rgb + (215,))
    patch = patch.resize((box, box), Image.Resampling.LANCZOS)
    img.alpha_composite(patch, (int(cx - box // 2), int(cy - box // 2)))


def draw_cheek_stitch(img, cx, cy):
    """Subtle, crisp surgical cheek stitch mark for Frankie Stein."""
    ss = 4
    box = 44
    patch = Image.new("RGBA", (box * ss, box * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)
    col = (38, 52, 47, 195)
    # Slight diagonal scar line + 3 tiny perpendicular cross-stitches
    x0, y0 = (box * 0.22) * ss, (box * 0.36) * ss
    x1, y1 = (box * 0.78) * ss, (box * 0.62) * ss
    d.line([(x0, y0), (x1, y1)], fill=col, width=5)
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    for t in (0.24, 0.50, 0.76):
        px = x0 + dx * t
        py = y0 + dy * t
        tick = 11.0
        d.line([(px - nx * tick, py - ny * tick), (px + nx * tick, py + ny * tick)], fill=col, width=4)
    patch = patch.resize((box, box), Image.Resampling.LANCZOS)
    img.alpha_composite(patch, (int(cx - box // 2), int(cy - box // 2)))


def draw_cheek_gem(img, cx, cy):
    """Tiny royal turquoise diamond cheek gem with gold bezel & glint for Cleo de Nile."""
    ss = 4
    box = 24
    patch = Image.new("RGBA", (box * ss, box * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)
    mid = box * 0.5 * ss
    r_x, r_y = 4.5 * ss, 6.2 * ss
    # Subtle gold bezel
    d.polygon([(mid, mid - r_y - 4), (mid + r_x + 4, mid), (mid, mid + r_y + 4), (mid - r_x - 4, mid)], fill=(212, 175, 55, 225))
    # Turquoise gem body
    d.polygon([(mid, mid - r_y), (mid + r_x, mid), (mid, mid + r_y), (mid - r_x, mid)], fill=(32, 196, 183, 240))
    # Tiny specular glint
    d.ellipse([mid - 4, mid - r_y * 0.55 - 3, mid + 3, mid - r_y * 0.55 + 4], fill=(255, 255, 255, 220))
    patch = patch.resize((box, box), Image.Resampling.LANCZOS)
    img.alpha_composite(patch, (int(cx - box // 2), int(cy - box // 2)))


def generate_face_and_hair(spec, out_dir):
    face_tpl = Image.open(os.path.join(STREAMING_DIR, "FaceTemplate.png")).convert("RGBA")
    hair_tpl = Image.open(os.path.join(STREAMING_DIR, "HairTemplate.png")).convert("RGBA")
    f_src = face_tpl.load()
    h_src = hair_tpl.load()

    # 1. Build 1024x1024 hair texture first (so bottom half can also populate unused y>=635 of face.png)
    base_lum = Image.new("L", (SIZE, SIZE), 128)
    bdraw = ImageDraw.Draw(base_lum)
    for x in range(SIZE):
        v = 128 + int(18 * math.sin(x * 0.17) + 10 * math.sin(x * 0.43) + 6 * math.cos(x * 0.91))
        bdraw.line([(x, 0), (x, SIZE)], fill=max(70, min(195, v)))
    sheen = Image.new("L", (SIZE, SIZE), 0)
    sdraw = ImageDraw.Draw(sheen)
    sdraw.rectangle([0, 170, SIZE, 255], fill=52)
    sheen = sheen.filter(ImageFilter.GaussianBlur(radius=28.0))
    base_lum = base_lum.filter(ImageFilter.GaussianBlur(radius=1.2))
    bl_px = base_lum.load()
    sh_px = sheen.load()

    streak_px = None
    if spec["hair_streak"] is not None:
        sm = Image.new("L", (SIZE, SIZE), 0)
        smd = ImageDraw.Draw(sm)
        if spec["hair_streak_sharp"]:
            # Frankie Stein: crisp anime black & platinum-white vertical strand streaks!
            bands = ((68, 118), (195, 240), (340, 392), (505, 558), (675, 725), (835, 888), (945, 982))
            for x0, x1 in bands:
                smd.rectangle([x0, 0, x1, SIZE], fill=235)
            sm = sm.filter(ImageFilter.GaussianBlur(radius=4.5))
        elif spec["id"] == "lagoona":
            # Lagoona: warm sunlit golden-blonde crown with delicate aquamarine highlight ribbons
            for x0, x1 in ((135, 185), (545, 600), (865, 920)):
                smd.rectangle([x0, 0, x1, SIZE], fill=135)
            sm = sm.filter(ImageFilter.GaussianBlur(radius=18.0))
        elif spec["id"] == "cleo":
            # Cleo: fine golden-tinsel shimmer threads
            for x0, x1 in ((95, 115), (275, 292), (465, 485), (655, 672), (855, 875)):
                smd.rectangle([x0, 0, x1, SIZE], fill=135)
            sm = sm.filter(ImageFilter.GaussianBlur(radius=7.5))
        else:
            # Draculaura: soft hot-pink hair sections
            for x0, x1 in ((95, 215), (490, 615), (840, 945)):
                smd.rectangle([x0, 0, x1, SIZE], fill=175)
            sm = sm.filter(ImageFilter.GaussianBlur(radius=22.0))
        streak_px = sm.load()

    hair_img = Image.new("RGBA", (SIZE, SIZE))
    h_dst = hair_img.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r_ht, g_ht, b_ht, _ = h_src[x, y]
            in_tpl_hair = (y >= 550) or (x >= 805 and y >= 312)
            in_watermark = (x < 82 and 680 <= y < 775)
            in_hair_tie = (35 <= x <= 302 and y >= 952 and r_ht > 140 and g_ht > 140 and b_ht > 140)

            if in_hair_tie:
                c = map_fabric_pixel(r_ht, g_ht, b_ht, spec["hair_tie"], contrast=0.9, floor=0.40, ref_lum=0.65)
                h_dst[x, y] = c + (255,)
                continue

            if in_tpl_hair and not in_watermark:
                r, g, b, _ = h_src[x, y]
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                t = max(0.0, min(1.0, (lum - 0.12) / 0.36))
            else:
                lum_val = min(255, bl_px[x, y] + sh_px[x, y])
                t = max(0.0, min(1.0, (lum_val - 75.0) / 145.0))

            if t < 0.5:
                col = blend_rgb(spec["hair_dark"], spec["hair_base"], t / 0.5)
            else:
                col = blend_rgb(spec["hair_base"], spec["hair_highlight"], (t - 0.5) / 0.5)

            if streak_px is not None:
                sw = streak_px[x, y] / 255.0
                if sw > 0.01:
                    s_dark = blend_rgb((25, 25, 32), spec["hair_streak"], 0.48)
                    s_col = blend_rgb(s_dark, spec["hair_streak"], 0.28 + 0.72 * t)
                    col = blend_rgb(col, s_col, sw)

            h_dst[x, y] = col + (255,)

    hair_img.save(os.path.join(out_dir, "hair.png"))

    # 2. Build surgical template-preserving 1024x1024 face.png
    face_out = face_tpl.copy()
    f_dst = face_out.load()
    ecx, ecy = 914.0, 162.0
    erx, ery = 108.0, 144.0

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = f_src[x, y]

            # 1. Teeth (x<112, y<38) & Mouth interior (x<64, 34<=y<102): keep 100% untouched
            if (x < 112 and y < 38) or (x < 64 and 34 <= y < 102):
                f_dst[x, y] = (r, g, b, 255)
                continue

            # 2. Eyelashes / brow strip (x>=805, 310<=y<590): keep 100% untouched crisp black lashes
            if x >= 805 and 310 <= y < 590:
                f_dst[x, y] = (r, g, b, 255)
                continue

            # 3. Top-right region: Sclera + Iris oval (x>=786, y<312)
            if x >= 786 and y < 312:
                dx = (x - ecx) / erx
                dy = (y - ecy) / ery
                if dx * dx + dy * dy <= 1.02:
                    c = tint_iris_pixel(r, g, b, spec["iris_mid"], spec["iris_bright"], spec["iris_dark"])
                    f_dst[x, y] = c + (255,)
                else:
                    w = skin_likeness(r, g, b)
                    if w > 0.0:
                        mapped = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"])
                        f_dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                    else:
                        f_dst[x, y] = (r, g, b, 255)
                continue

            # 4. Sclera white corner (700<=x<786, y<130): preserve white/grey sclera 100% untouched
            if 700 <= x < 786 and y < 130:
                w = skin_likeness(r, g, b)
                if w > 0.0:
                    mapped = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"])
                    f_dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                else:
                    f_dst[x, y] = (r, g, b, 255)
                continue

            # 5. Face skin UV island (x<805, y<630)
            if x < 805 and y < 630:
                if a < 10 or (r > 251 and g > 251 and b > 251):
                    # Preserve the two anime cheek specular dots near (290,335) & (508,335)
                    if (270 <= x <= 310 and 320 <= y <= 355) or (490 <= x <= 530 and 320 <= y <= 355):
                        f_dst[x, y] = (r, g, b, 255)
                    else:
                        f_dst[x, y] = spec["skin_base"] + (255,)
                else:
                    w = skin_likeness(r, g, b)
                    if w > 0.0:
                        mapped = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"])
                        f_dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                    else:
                        f_dst[x, y] = (r, g, b, 255)
                continue

            # 6. Seam margin (y in 630..638) = skin_base; below y>=638 = shaded hair atlas
            if y < 638 and x < 805:
                f_dst[x, y] = spec["skin_base"] + (255,)
            else:
                f_dst[x, y] = h_dst[x, y]

    # Subtle soft Gaussian-blurred eyeshadow & lip tint (strictly outside eye sockets & sclera!)
    makeup = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(makeup)
    for side in (-1, 1):
        ex = 402 + side * 83
        ey = 281
        mdraw.ellipse([ex - 35, ey - 16, ex + 35, ey + 11], fill=spec["eyeshadow"] + (spec["eyeshadow_alpha"],))
        # Soft cheek blush
        cx = 402 + side * 108
        cy = 365
        mdraw.ellipse([cx - 32, cy - 16, cx + 32, cy + 16], fill=spec["lip_tint"] + (26,))

    makeup = makeup.filter(ImageFilter.GaussianBlur(radius=8.5))
    face_out.alpha_composite(makeup)

    # Cleo's subtle royal gold upper-lid shimmer accent
    if spec["eyeliner_gold"]:
        el = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        edraw = ImageDraw.Draw(el)
        for side in (-1, 1):
            ex = 402 + side * 83
            edraw.arc([ex - 30, 274, ex + 30, 306], start=195, end=345, fill=(232, 190, 66, 130), width=3)
        el = el.filter(ImageFilter.GaussianBlur(radius=1.4))
        face_out.alpha_composite(el)

    # Soft lip tint on FaceTemplate's exact mouth line (402, 442)
    lips = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(lips)
    ldraw.ellipse([402 - 31, 442 - 7, 402 + 31, 442 + 8], fill=spec["lip_tint"] + (spec["lip_alpha"],))
    lips = lips.filter(ImageFilter.GaussianBlur(radius=3.2))
    face_out.alpha_composite(lips)

    # Character-specific iconic G1 facial beauty marks
    if spec["mark"] == "heart":
        draw_cheek_heart(face_out, 518, 348, hex_rgb("#FF3B9A"), radius=7.0)
    elif spec["mark"] == "stitch":
        draw_cheek_stitch(face_out, 294, 366)
    elif spec["mark"] == "gem":
        draw_cheek_gem(face_out, 290, 346)

    if spec["freckles"]:
        freck = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        fdraw = ImageDraw.Draw(freck)
        pts = [
            (340, 355), (354, 362), (366, 355), (348, 370),
            (390, 356), (402, 352), (414, 356),
            (438, 355), (450, 362), (464, 355), (456, 370),
        ]
        for fx, fy in pts:
            fdraw.ellipse([fx - 2, fy - 2, fx + 2, fy + 2], fill=spec["skin_shadow"] + (115,))
        freck = freck.filter(ImageFilter.GaussianBlur(radius=0.7))
        face_out.alpha_composite(freck)

    face_out.save(os.path.join(out_dir, "face.png"))


def generate_uniform_variant(spec, out_dir, template_name, out_name, variant_kind):
    tpl = Image.open(os.path.join(STREAMING_DIR, template_name)).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    is_frankie_plaid = spec["id"] == "frankie"

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]

            # 1. Pleated Skirt (x=0..526, y=0..236)
            if x < 526 and y < 236:
                skirt_ref = 0.22 if variant_kind == "seifuku" else 0.72
                base_col = spec["skirt_base"]
                if is_frankie_plaid:
                    # Subtle preppy woven plaid check preserving skirt pleat shadows
                    if (x % 44 < 4) or (y % 38 < 3):
                        base_col = hex_rgb("#11151B")
                    elif (x % 44 == 22) or (y % 38 == 19):
                        base_col = hex_rgb("#E11D48")
                c = map_fabric_pixel(r, g, b, base_col, contrast=1.0, floor=0.44, ref_lum=skirt_ref)
                if 212 <= y <= 218 or 224 <= y <= 228:
                    c = map_fabric_pixel(r, g, b, spec["skirt_trim"], contrast=0.55, floor=0.76, ref_lum=skirt_ref)
                elif y < 18:
                    c = map_fabric_pixel(r, g, b, spec["collar_base"], contrast=0.8, floor=0.35, ref_lum=skirt_ref)
                elif 18 <= y <= 21:
                    c = spec["skirt_trim"]
                dst[x, y] = c + (255,)

            # 2. Thighs / Hips / Legs (x=0..512, y=236..572)
            elif x < 512 and 236 <= y < 572:
                if is_white_fabric(r, g, b):
                    dst[x, y] = map_fabric_pixel(r, g, b, spec["panties"], contrast=0.9, floor=0.35) + (255,)
                else:
                    dst[x, y] = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"]) + (255,)

            # 3. Socks / Stockings (x=0..512, y=572..740)
            elif x < 512 and 572 <= y < 740:
                if 580 <= y <= 586:
                    c = spec["sock_accent"]
                elif 592 <= y <= 604:
                    c = spec["sock_stripe"]
                elif (y >= 616) and (((y - 616) // 24) % 2 == 1):
                    c = map_fabric_pixel(r, g, b, spec["sock_stripe"], contrast=0.85, floor=0.38)
                else:
                    c = map_fabric_pixel(r, g, b, spec["sock_base"], contrast=0.9, floor=0.32)
                dst[x, y] = c + (255,)

            # 4. Hands / Arms / Neck Skin (or Shoes on Sweater/Blazer)
            elif x < 512 and y >= 740:
                if variant_kind in ("sweater", "blazer") and x < 292:
                    dst[x, y] = map_fabric_pixel(r, g, b, spec["shoe_base"], contrast=1.1, floor=0.22) + (255,)
                elif is_ayano_skin(r, g, b):
                    dst[x, y] = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"]) + (255,)
                else:
                    dst[x, y] = map_fabric_pixel(r, g, b, spec["sock_base"], contrast=0.9, floor=0.25) + (255,)

            # 5. Right half: Top / Sweater / Blazer / Collar / Shoes
            else:
                if variant_kind == "seifuku":
                    if r > g + 35 and r > b + 35:
                        tie_rgb = spec["tie_color"]
                        if is_frankie_plaid and ((x + y) % 26 < 5):
                            tie_rgb = hex_rgb("#E11D48")
                        dst[x, y] = map_fabric_pixel(r, g, b, tie_rgb, contrast=0.9, floor=0.46, ref_lum=0.24) + (255,)
                    elif x < 800 and y >= 745:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["shoe_base"], contrast=1.1, floor=0.20) + (255,)
                    elif (x >= 800 and y >= 805) or (x >= 948 and y < 355):
                        if is_white_fabric(r, g, b):
                            dst[x, y] = spec["collar_stripe"] + (255,)
                        else:
                            dst[x, y] = map_fabric_pixel(r, g, b, spec["collar_base"], contrast=1.0, floor=0.28, ref_lum=0.25) + (255,)
                    else:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["top_base"], contrast=1.05, floor=0.38, ref_lum=0.78) + (255,)

                elif variant_kind == "sweater":
                    if is_ayano_skin(r, g, b) and 795 <= y <= 915 and x < 875:
                        dst[x, y] = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"]) + (255,)
                    elif y >= 915:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["tie_color"], contrast=1.0, floor=0.35) + (255,)
                    else:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["top_base"], contrast=1.08, floor=0.32) + (255,)

                else:  # blazer
                    if y >= 910:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["tie_color"], contrast=1.0, floor=0.35) + (255,)
                    elif is_white_fabric(r, g, b) and y >= 635 and x >= 880:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["top_base"], contrast=1.0, floor=0.40) + (255,)
                    else:
                        dst[x, y] = map_fabric_pixel(r, g, b, spec["collar_base"], contrast=1.12, floor=0.28) + (255,)

    out.save(os.path.join(out_dir, out_name))


def generate_gym_swim_nude(spec, out_dir):
    # Gym
    tpl = Image.open(os.path.join(STREAMING_DIR, "GymUniformTemplate.png")).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()
    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]
            if x < 512 and y >= 245:
                dst[x, y] = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"]) + (255,)
            elif x < 512 and y < 245:
                dst[x, y] = map_fabric_pixel(r, g, b, spec["sock_base"], contrast=0.9, floor=0.35) + (255,)
            elif x >= 512 and 180 <= y < 500:
                dst[x, y] = map_fabric_pixel(r, g, b, spec["collar_base"], contrast=1.05, floor=0.28) + (255,)
            elif x >= 512 and 500 <= y < 785:
                dst[x, y] = map_fabric_pixel(r, g, b, spec["top_base"], contrast=1.05, floor=0.38) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, spec["shoe_base"], contrast=1.0, floor=0.25) + (255,)
    out.save(os.path.join(out_dir, "gym.png"))

    # Swimsuit
    tpl = Image.open(os.path.join(STREAMING_DIR, "SwimsuitTemplate.png")).convert("RGBA")
    src = tpl.load()
    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()
    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, _ = src[x, y]
            if x < 512:
                dst[x, y] = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"]) + (255,)
            elif y < 385:
                dst[x, y] = map_fabric_pixel(r, g, b, spec["top_base"], contrast=1.08, floor=0.32) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, spec["skirt_trim"], contrast=0.8, floor=0.45) + (255,)
    out.save(os.path.join(out_dir, "swimsuit.png"))

    # Nude + Skin
    tpl = Image.open(os.path.join(STREAMING_DIR, "NudeTemplate.png")).convert("RGBA")
    w, h = tpl.size
    src = tpl.load()
    out = Image.new("RGBA", (w, h))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _ = src[x, y]
            dst[x, y] = map_skin_pixel(r, g, b, spec["skin_base"], spec["skin_shadow"]) + (255,)
    out.save(os.path.join(out_dir, "nude.png"))
    out.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(os.path.join(out_dir, "skin.png"))


def generate_accessory_texture(spec, out_dir):
    cid = spec["id"]
    tex_name = spec["attachment"]["texturePath"]
    img = Image.new("RGBA", (ACC_SIZE, ACC_SIZE), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)

    if cid == "clawdeen":
        # u<0.50: warm espresso fur | 0.50..0.78: dusty-rose inner ear | 0.78..1.0: brushed gold hoops
        fur_hi, fur_lo = hex_rgb("#6E3D22"), hex_rgb("#361A0D")
        inner_hi, inner_lo = hex_rgb("#D6A296"), hex_rgb("#9E685C")
        gold_hi, gold_lo = hex_rgb("#FFF0A6"), hex_rgb("#B58018")
        for y in range(ACC_SIZE):
            t = y / float(ACC_SIZE - 1)
            d.line([(0, y), (255, y)], fill=blend_rgb(fur_hi, fur_lo, t) + (255,))
            d.line([(256, y), (399, y)], fill=blend_rgb(inner_hi, inner_lo, t * 0.7) + (255,))
            d.line([(400, y), (ACC_SIZE - 1, y)], fill=blend_rgb(gold_hi, gold_lo, t) + (255,))
        img = img.filter(ImageFilter.GaussianBlur(radius=1.0))

    elif cid == "draculaura":
        # u<0.50: hot-pink satin headband | u>=0.50: matte gothic obsidian bat wings
        p_hi, p_lo = hex_rgb("#FF75B8"), hex_rgb("#C92472")
        b_hi, b_lo = hex_rgb("#342A3D"), hex_rgb("#141019")
        for y in range(ACC_SIZE):
            t = y / float(ACC_SIZE - 1)
            d.line([(0, y), (255, y)], fill=blend_rgb(p_hi, p_lo, t) + (255,))
            d.line([(256, y), (ACC_SIZE - 1, y)], fill=blend_rgb(b_hi, b_lo, t) + (255,))

    elif cid == "frankie":
        # u<0.68: brushed metallic silver | u>=0.68: dark gunmetal grooves
        s_hi, s_mid, s_lo = hex_rgb("#F4F8FC"), hex_rgb("#B8C4D0"), hex_rgb("#7B8794")
        g_hi, g_lo = hex_rgb("#4A5462"), hex_rgb("#1E242D")
        for y in range(ACC_SIZE):
            t = y / float(ACC_SIZE - 1)
            sc = blend_rgb(s_hi, s_mid, t / 0.5) if t < 0.5 else blend_rgb(s_mid, s_lo, (t - 0.5) / 0.5)
            d.line([(0, y), (347, y)], fill=sc + (255,))
            d.line([(348, y), (ACC_SIZE - 1, y)], fill=blend_rgb(g_hi, g_lo, t) + (255,))

    elif cid == "cleo":
        # u<0.62: gleaming Egyptian gold | u>=0.62: royal turquoise cabochon gem
        g_hi, g_mid, g_lo = hex_rgb("#FFF3B0"), hex_rgb("#E2B63B"), hex_rgb("#9E7014")
        t_hi, t_lo = hex_rgb("#7CF7EA"), hex_rgb("#0F7A73")
        for y in range(ACC_SIZE):
            t = y / float(ACC_SIZE - 1)
            gc = blend_rgb(g_hi, g_mid, t / 0.45) if t < 0.45 else blend_rgb(g_mid, g_lo, (t - 0.45) / 0.55)
            d.line([(0, y), (317, y)], fill=gc + (255,))
            d.line([(318, y), (ACC_SIZE - 1, y)], fill=blend_rgb(t_hi, t_lo, t) + (255,))

    elif cid == "lagoona":
        # u<0.48: aquamarine fin cartilage | 0.48..0.80: coral hibiscus | 0.80..1.0: golden stamen
        f_hi, f_lo = hex_rgb("#A6F4FF"), hex_rgb("#34A8C2")
        c_hi, c_lo = hex_rgb("#FF94AC"), hex_rgb("#E03E68")
        y_hi, y_lo = hex_rgb("#FFF3A1"), hex_rgb("#E5AE2E")
        for y in range(ACC_SIZE):
            t = y / float(ACC_SIZE - 1)
            d.line([(0, y), (245, y)], fill=blend_rgb(f_hi, f_lo, t) + (255,))
            d.line([(246, y), (409, y)], fill=blend_rgb(c_hi, c_lo, t) + (255,))
            d.line([(410, y), (ACC_SIZE - 1, y)], fill=blend_rgb(y_hi, y_lo, t) + (255,))

    elif cid == "ghoulia":
        # u<0.72: crisp glossy white cat-eye frame | u>=0.72: metallic silver corner rivets
        w_hi, w_lo = hex_rgb("#FFFFFF"), hex_rgb("#DCE4EE")
        s_hi, s_lo = hex_rgb("#F1F5F9"), hex_rgb("#64748B")
        for y in range(ACC_SIZE):
            t = y / float(ACC_SIZE - 1)
            d.line([(0, y), (368, y)], fill=blend_rgb(w_hi, w_lo, t) + (255,))
            d.line([(369, y), (ACC_SIZE - 1, y)], fill=blend_rgb(s_hi, s_lo, t) + (255,))

    img.save(os.path.join(out_dir, tex_name))


def generate_radial_icon(spec, out_dir):
    """
    Generates a crisp 256x256 circular RGBA stylized anime bust portrait `icon.png`
    (4x supersampled at 512x512 -> LANCZOS 256x256) so every character on the GTA
    radial wheel is immediately recognizable by silhouette, eyes, hair, and 3D accessory!
    """
    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    accent = hex_rgb(spec["accent"])
    bg_dark = blend_rgb((16, 12, 24), accent, 0.22)
    bg_mid = blend_rgb((28, 20, 42), accent, 0.42)

    # 1. Smooth circular medallion background
    for r in range(244, 0, -2):
        t = r / 244.0
        col = blend_rgb(bg_mid, bg_dark, t ** 1.2)
        d.ellipse([256 - r, 256 - r, 256 + r, 256 + r], fill=col + (255,))

    # Subtle radial glow behind character head
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([116, 106, 396, 386], fill=accent + (95,))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=32.0))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)

    cid = spec["id"]
    skin = spec["skin_base"]
    skin_sh = spec["skin_shadow"]
    hair = spec["hair_base"]
    hair_hi = spec["hair_highlight"]
    hair_dk = spec["hair_dark"]

    # 2. Back hair volume silhouette
    d.ellipse([128, 108, 384, 430], fill=hair_dk + (255,))
    d.ellipse([136, 114, 376, 412], fill=hair + (255,))
    if spec["hair_streak"] is not None:
        st_col = spec["hair_streak"]
        if cid == "frankie":
            for sx in (154, 186, 318, 346):
                d.polygon([(sx, 126), (sx + 16, 126), (sx + 22, 415), (sx + 4, 415)], fill=st_col + (255,))
        elif cid == "draculaura":
            d.polygon([(145, 140), (172, 130), (165, 405), (138, 395)], fill=st_col + (255,))
            d.polygon([(340, 130), (367, 140), (374, 395), (347, 405)], fill=st_col + (255,))
        elif cid == "lagoona":
            d.pieslice([136, 260, 376, 440], 0, 180, fill=st_col + (220,))

    # 3. Character-specific behind-head/side accessories (Frankie bolts, Lagoona fins, Clawdeen ears, Draculaura wings)
    if cid == "clawdeen":
        for sgn in (-1, 1):
            bx = 256 + sgn * 72
            ear_poly = [(bx - sgn * 26, 142), (bx + sgn * 22, 152), (bx + sgn * 18, 54)]
            in_poly = [(bx - sgn * 14, 138), (bx + sgn * 12, 145), (bx + sgn * 12, 74)]
            d.polygon(ear_poly, fill=hex_rgb("#5C311B") + (255,), outline=hair_dk + (255,), width=4)
            d.polygon(in_poly, fill=hex_rgb("#CFA094") + (255,))
            # Gold hoops
            hx = bx + sgn * 19
            d.arc([hx - 10, 88, hx + 10, 108], 0, 360, fill=hex_rgb("#FFD84D") + (255,), width=5)
            d.arc([hx - 9, 108, hx + 9, 126], 0, 360, fill=hex_rgb("#FFD84D") + (255,), width=4)

    elif cid == "draculaura":
        # Pink headband + gothic black bat wings
        d.arc([152, 100, 360, 260], 200, 340, fill=hex_rgb("#FF4FA3") + (255,), width=14)
        for sgn in (-1, 1):
            rx = 256 + sgn * 68
            wing = [
                (rx, 118),
                (rx + sgn * 28, 72),
                (rx + sgn * 72, 62),
                (rx + sgn * 60, 96),
                (rx + sgn * 74, 114),
                (rx + sgn * 48, 128),
                (rx + sgn * 20, 132),
            ]
            d.polygon(wing, fill=(24, 20, 32, 255), outline=hex_rgb("#FF4FA3") + (220,), width=3)

    elif cid == "lagoona":
        for sgn in (-1, 1):
            fx = 256 + sgn * 96
            fin = [(fx, 240), (fx + sgn * 64, 196), (fx + sgn * 72, 238), (fx + sgn * 62, 274), (fx, 286)]
            d.polygon(fin, fill=hex_rgb("#7CE8F8") + (195,), outline=hex_rgb("#38BDF8") + (255,), width=4)
            for ry in (212, 242, 266):
                d.line([(fx, 262), (fx + sgn * 64, ry)], fill=hex_rgb("#B8F8FF") + (240,), width=3)

    # 4. Shoulders / Sailor uniform bust + Neck (+ Frankie neck bolts!)
    d.polygon([(144, 490), (176, 378), (336, 378), (368, 490)], fill=spec["top_base"] + (255,))
    d.polygon([(192, 378), (256, 444), (320, 378)], fill=spec["collar_base"] + (255,), outline=spec["collar_stripe"] + (255,), width=5)
    d.polygon([(234, 426), (256, 412), (278, 426), (256, 466)], fill=spec["tie_color"] + (255,))

    if cid == "frankie":
        for sgn in (-1, 1):
            nx = 256 + sgn * 42
            d.rectangle([nx - 22, 344, nx + 22, 360], fill=hex_rgb("#CBD5E1") + (255,), outline=(45, 55, 68, 255), width=3)
            tipx = nx + sgn * 24
            d.rectangle([tipx - 8, 336, tipx + 8, 368], fill=hex_rgb("#F1F5F9") + (255,), outline=(45, 55, 68, 255), width=3)

    # Neck + Chin/Head
    d.rectangle([228, 322, 284, 392], fill=skin_sh + (255,))
    d.polygon([(228, 355), (284, 355), (256, 396)], fill=skin + (255,))
    # Anime face contour
    face_pts = [
        (170, 210), (174, 276), (196, 326), (256, 356), (316, 326), (338, 276), (342, 210), (320, 150), (192, 150)
    ]
    d.polygon(face_pts, fill=skin + (255,), outline=skin_sh + (255,), width=4)

    # 5. Crisp Anime Eyes (with heterochromia for Frankie!)
    right_iris = hex_rgb(spec["rightEyeColorHex"]) if spec["rightEyeColorHex"] else spec["iris_mid"]
    left_iris = hex_rgb(spec["leftEyeColorHex"]) if spec["leftEyeColorHex"] else spec["iris_mid"]
    for sgn, iris_c in ((-1, right_iris), (1, left_iris)):
        ex = 256 + sgn * 42
        ey = 254
        # Eyeshadow
        d.ellipse([ex - 28, ey - 28, ex + 28, ey + 4], fill=spec["eyeshadow"] + (120,))
        # White sclera
        d.ellipse([ex - 25, ey - 19, ex + 25, ey + 19], fill=(252, 252, 255, 255))
        # Colored anime iris + dark pupil + bright crescent + twin white highlights
        d.ellipse([ex - 16, ey - 17, ex + 16, ey + 17], fill=iris_c + (255,), outline=(22, 18, 26, 255), width=3)
        d.pieslice([ex - 13, ey - 4, ex + 13, ey + 15], 10, 170, fill=blend_rgb(iris_c, (255, 255, 255), 0.45) + (255,))
        d.ellipse([ex - 7, ey - 8, ex + 7, ey + 8], fill=(20, 16, 24, 255))
        d.ellipse([ex + 4, ey - 13, ex + 13, ey - 4], fill=(255, 255, 255, 255))
        d.ellipse([ex - 11, ey + 3, ex - 6, ey + 8], fill=(255, 255, 255, 255))
        # Crisp black upper eyelash arch
        d.arc([ex - 28, ey - 22, ex + 28, ey + 16], 190, 350, fill=(18, 14, 22, 255), width=7)

    # Subtle nose & lips + facial marks
    d.polygon([(254, 286), (259, 294), (254, 297)], fill=skin_sh + (220,))
    d.ellipse([238, 314, 274, 326], fill=spec["lip_tint"] + (235,))
    d.line([(236, 320), (276, 320)], fill=blend_rgb(spec["lip_tint"], (30, 10, 20), 0.45) + (255,), width=3)

    if cid == "draculaura":
        draw_cheek_heart(img, 310, 288, hex_rgb("#FF3B9A"), radius=5.5)
        d = ImageDraw.Draw(img)
    elif cid == "frankie":
        d.line([(194, 292), (218, 304)], fill=(38, 52, 47, 225), width=4)
        for tx, ty in ((200, 295), (206, 298), (212, 301)):
            d.line([(tx - 3, ty + 5), (tx + 3, ty - 5)], fill=(38, 52, 47, 225), width=3)
    elif cid == "cleo":
        d.polygon([(204, 282), (210, 290), (204, 298), (198, 290)], fill=hex_rgb("#20C4B7") + (255,))
    elif cid == "lagoona":
        for fx, fy in ((212, 286), (222, 291), (248, 284), (264, 284), (290, 291), (300, 286)):
            d.ellipse([fx - 2, fy - 2, fx + 2, fy + 2], fill=skin_sh + (190,))

    # 6. Front hair bangs + foreground accessories (Cleo diadem, Lagoona flower, Ghoulia glasses)
    bang_pts = [
        (156, 224), (168, 134), (214, 114), (256, 108), (298, 114), (344, 134), (356, 224),
        (334, 186), (314, 214), (288, 178), (262, 216), (234, 180), (204, 214), (178, 186)
    ]
    d.polygon(bang_pts, fill=hair + (255,))
    # Anime hair crown sheen arc
    d.arc([182, 132, 330, 196], 200, 340, fill=hair_hi + (190,), width=8)
    if cid == "frankie":
        d.polygon([(208, 116), (224, 114), (232, 204), (214, 196)], fill=hex_rgb("#F2F6FA") + (255,))
        d.polygon([(292, 114), (308, 118), (302, 204), (286, 186)], fill=hex_rgb("#F2F6FA") + (255,))
    elif cid == "draculaura":
        d.polygon([(204, 116), (220, 114), (226, 202), (208, 198)], fill=hex_rgb("#FF4FA3") + (245,))

    if cid == "cleo":
        # Golden Egyptian diadem + cobra + turquoise gem across brow
        d.arc([168, 168, 344, 228], 195, 345, fill=hex_rgb("#F5C842") + (255,), width=10)
        d.ellipse([244, 152, 268, 188], fill=hex_rgb("#F5C842") + (255,), outline=hex_rgb("#9E7014") + (255,), width=3)
        d.polygon([(256, 174), (265, 186), (256, 198), (247, 186)], fill=hex_rgb("#20C4B7") + (255,))

    elif cid == "lagoona":
        # Coral 5-petal hibiscus flower on upper left hair
        hx, hy = 182, 152
        for k in range(5):
            ang = 2.0 * math.pi * k / 5.0
            px = hx + math.cos(ang) * 18
            py = hy + math.sin(ang) * 18
            d.ellipse([px - 14, py - 14, px + 14, py + 14], fill=hex_rgb("#FF6B8B") + (255,))
        d.ellipse([hx - 7, hy - 7, hx + 7, hy + 7], fill=hex_rgb("#FFE46B") + (255,))

    elif cid == "ghoulia":
        # Iconic white pointed cat-eye glasses composited cleanly over Ghoulia's icy-blue eyes!
        gl_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        gd_cat = ImageDraw.Draw(gl_layer)
        for sgn in (-1, 1):
            gx = 256 + sgn * 44
            gy = 254
            cat_outer = [
                (gx - sgn * 32, gy - 12),
                (gx + sgn * 22, gy - 18),
                (gx + sgn * 44, gy - 32),
                (gx + sgn * 34, gy + 12),
                (gx, gy + 22),
                (gx - sgn * 28, gy + 12),
            ]
            gd_cat.polygon(cat_outer, fill=(210, 238, 255, 48), outline=(255, 255, 255, 255), width=8)
        gd_cat.line([(240, 248), (272, 248)], fill=(255, 255, 255, 255), width=8)
        img.alpha_composite(gl_layer)

    # 7. Mask strictly to clean anti-aliased circle + glowing accent outer bezel
    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([12, 12, S - 12, S - 12], fill=255)
    clipped = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    clipped.paste(img, (0, 0), mask)

    rd = ImageDraw.Draw(clipped)
    rd.ellipse([14, 14, S - 14, S - 14], outline=accent + (245,), width=10)
    rd.ellipse([22, 22, S - 22, S - 22], outline=(255, 255, 255, 110), width=3)

    icon_256 = clipped.resize((256, 256), Image.Resampling.LANCZOS)
    icon_256.save(os.path.join(out_dir, "icon.png"))


def write_manifest(spec, out_dir):
    att = spec["attachment"]
    att_obj = {
        "name": att["name"],
        "meshPath": att["meshPath"],
        "texturePath": att["texturePath"],
        "bone": att["bone"],
        "localPosition": att["localPosition"],
        "localEuler": att["localEuler"],
        "localScale": att["localScale"],
    }
    if att["transparentSubmesh"]:
        att_obj["transparentSubmesh"] = att["transparentSubmesh"]
        att_obj["transparentColorHex"] = att["transparentColorHex"]

    manifest = {
        "id": spec["id"],
        "displayName": spec["displayName"],
        "subtitle": spec["subtitle"],
        "accentColorHex": spec["accent"],
        "defaultHairstyleId": 1,
        "iconPath": "icon.png",
        "skinTintHex": spec["skinTintHex"],
        "garmentTintHex": spec["garmentTintHex"],
        "eyeColorHex": spec["eyeColorHex"],
    }
    if spec["leftEyeColorHex"]:
        manifest["leftEyeColorHex"] = spec["leftEyeColorHex"]
    if spec["rightEyeColorHex"]:
        manifest["rightEyeColorHex"] = spec["rightEyeColorHex"]

    manifest["textures"] = {
        "face": "face.png",
        "uniform": "uniform.png",
        "sweater": "sweater.png",
        "blazer": "blazer.png",
        "gym": "gym.png",
        "swimsuit": "swimsuit.png",
        "nude": "nude.png",
        "skin": "skin.png",
        "hair": "hair.png",
    }
    manifest["attachments"] = [att_obj]

    with open(os.path.join(out_dir, "character.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")


def main():
    print("=== Generating Core 6 Monster High G1 Character Packs ===")
    for spec in ROSTER_SPECS:
        out_dir = os.path.join(CHARACTERS_ROOT, spec["id"])
        os.makedirs(out_dir, exist_ok=True)

        generate_face_and_hair(spec, out_dir)
        generate_uniform_variant(spec, out_dir, "UniformTemplate.png", "uniform.png", "seifuku")
        generate_uniform_variant(spec, out_dir, "SweaterTemplate.png", "sweater.png", "sweater")
        generate_uniform_variant(spec, out_dir, "BlazerTemplate.png", "blazer.png", "blazer")
        generate_gym_swim_nude(spec, out_dir)
        generate_accessory_texture(spec, out_dir)
        generate_radial_icon(spec, out_dir)
        write_manifest(spec, out_dir)

        print(f"[OK] {spec['id']:10s} ({spec['displayName']:14s}) -> character.json + icon.png + 9 body/face/hair PNGs + {spec['attachment']['texturePath']}")


if __name__ == "__main__":
    main()
