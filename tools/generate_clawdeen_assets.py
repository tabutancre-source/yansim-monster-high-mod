#!/usr/bin/env python3
"""
v1.2.0 Template-Preserving Clawdeen Wolf (G1 + G3) Texture Generator for Yandere Simulator.

Uses official YandereSimulator_Data/StreamingAssets/*Template.png as the pixel-accurate base
and applies luminance-preserving HSV/RGB color grading:
  - face.png: Preserves Ayano's exact white sclera, eyelashes, nose shadow, mouth linework,
              and anime facial shading; shifts ONLY skin pixels to warm rich amber-brown
              and tints ONLY the greyscale iris pixels to bright golden-amber.
  - hair.png: Preserves HairTemplate.png strand highlights & shadows; rich espresso-chocolate
              brown (G1) or dark brown with subtle Gaussian-blurred lavender lowlights (G3).
  - outfits : Preserves original fabric fold shading & exact skin-tone match with face.png;
              clean royal purple + matte black + gold trim (G1) and soft lavender + deep
              purple + gold trim (G3) with ZERO crude PIL leopard circles or neon-pink bows.

Uses only Python stdlib + Pillow (PIL).
"""

import colorsys
import math
import os
from PIL import Image, ImageDraw, ImageFilter

STREAMING_DIR = "/home/admin/Documenti/Apps/YANMOD/YandereSimulator/YandereSimulator_Data/StreamingAssets"
UV_REFS_DIR = "/home/admin/Documenti/Apps/YANMOD/tools/uv_refs"
ASSETS_ROOT = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets"
SIZE = 1024

# Official Ayano template reference skin tone (sampled from FaceTemplate/UniformTemplate)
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
    Returns a smooth weight [0.0, 1.0] indicating how strongly a template pixel
    belongs to Ayano's warm peach skin (vs white sclera/highlights or dark linework).
    Preserves crisp black nose/mouth/ear linework and pure white highlights!
    """
    mx = max(r, g, b)
    mn = min(r, g, b)
    if mx < 85:
        return 0.0
    # Warm peach hue check: r >= g >= b
    if not (r >= g - 2 and g >= b - 2):
        return 0.0
    diff_rb = r - b
    diff_rg = r - g
    # Neutral white/grey (like sclera or white cheek specular dots) has low diff_rb
    if diff_rb < 10:
        return 0.0
    # Smooth ramp from neutral (diff_rb=10..22) to full skin
    sat_w = min(1.0, max(0.0, (diff_rb - 10.0) / 14.0))
    # Exclude overly saturated reds (like mouth interior)
    if diff_rb > 115 or diff_rg > 75:
        return 0.0
    # Smoothly fade out on very dark linework (nose/lip/ear creases) so linework stays crisp
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    lum_w = min(1.0, max(0.0, (lum - 95.0) / 55.0))
    return sat_w * lum_w


def is_ayano_skin(r, g, b):
    return skin_likeness(r, g, b) > 0.35


def is_white_fabric(r, g, b):
    """Detects white/grey blouse or underwear pixels (low saturation, high brightness)."""
    mx = max(r, g, b)
    mn = min(r, g, b)
    return mx > 165 and (mx - mn) < 22


def map_skin_pixel(r, g, b, target_base, target_shadow):
    """
    Luminance-preserving skin recolor: shifts Ayano's peach skin to Clawdeen's
    warm rich amber-brown while preserving every cheek, eyelid, nose, and neck shadow.
    """
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    ratio = lum / REF_SKIN_LUM
    # Preserve warm blush/AO shading present in the template
    warmth = max(0.0, min(1.0, ((r - g) - 30.0) / 42.0))
    base = blend_rgb(target_base, target_shadow, warmth * 0.55)
    # Gentle luminance curve so highlights stay luminous and shadows stay rich (never muddy)
    scale = max(0.45, min(1.16, ratio ** 1.05))
    return (
        clamp_byte(base[0] * scale),
        clamp_byte(base[1] * scale),
        clamp_byte(base[2] * scale),
    )


def map_fabric_pixel(r, g, b, target_rgb, contrast=1.05, floor=0.30, ref_lum=0.68):
    """Preserves fabric folds/pleats from template while recoloring to target_rgb."""
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    factor = max(floor, min(1.26, (lum / ref_lum) ** contrast))
    return (
        clamp_byte(target_rgb[0] * factor),
        clamp_byte(target_rgb[1] * factor),
        clamp_byte(target_rgb[2] * factor),
    )


def tint_iris_pixel(r, g, b, iris_mid, iris_bright, iris_dark):
    """
    Luminance-preserving recolor for FaceTemplate's greyscale anime iris.
    Preserves pure white specular highlights (>0.86) and deep black limbal ring/pupil (<0.14).
    """
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if lum >= 0.88:
        # Pure white anime specular highlight — keep 100% crisp white
        return (r, g, b)
    if lum <= 0.13:
        # Deep limbal ring / pupil — keep crisp dark
        return blend_rgb((16, 10, 8), iris_dark, lum / 0.13 * 0.25)
    if lum > 0.72:
        # Smooth transition into specular highlight
        t = (lum - 0.72) / (0.88 - 0.72)
        return blend_rgb(iris_bright, (255, 255, 255), t)
    # Mid iris range [0.13 .. 0.72] mapped smoothly from iris_dark -> iris_mid -> iris_bright
    t = (lum - 0.13) / (0.72 - 0.13)
    if t < 0.48:
        return blend_rgb(iris_dark, iris_mid, t / 0.48)
    return blend_rgb(iris_mid, iris_bright, (t - 0.48) / 0.52)


def get_palette(mode):
    if mode == "G1":
        return {
            # Warm rich amber-brown (luminous golden-caramel undertone, never muddy reddish brown)
            "skin_base": hex_rgb("#BA7846"),
            "skin_shadow": hex_rgb("#91542C"),
            # Bright golden-amber wolf eyes
            "iris_dark": hex_rgb("#5E3208"),
            "iris_mid": hex_rgb("#D88E18"),
            "iris_bright": hex_rgb("#FFD84D"),
            # Subtle purple eyeshadow & warm berry lip tint
            "eyeshadow": hex_rgb("#8C48B5"),
            "lip_tint": hex_rgb("#A63452"),
            "freckles": False,
            # Crisp deep royal purple + matte black + gold trim (NO neon pink, NO crude spots)
            "skirt_base": hex_rgb("#1B1322"),
            "skirt_trim": hex_rgb("#E8BE42"),
            "top_base": hex_rgb("#4B1D68"),
            "collar_base": hex_rgb("#1C1324"),
            "collar_stripe": hex_rgb("#E8BE42"),
            "tie_color": hex_rgb("#3B144A"),  # Dark plum bow (not neon pink!)
            "sock_base": hex_rgb("#22132B"),
            "sock_stripe": hex_rgb("#5A287A"),
            "sock_gold": hex_rgb("#E8BE42"),
            "shoe_base": hex_rgb("#18101E"),
            "panties": hex_rgb("#2A1536"),
            # Natural dark espresso-chocolate brown hair (zero clown stripes!)
            "hair_dark": hex_rgb("#2B160C"),
            "hair_base": hex_rgb("#4A2A18"),
            "hair_highlight": hex_rgb("#6E4228"),
            "hair_lowlight": None,
            "hair_tie": hex_rgb("#4B1D68"),
            # Rich warm brown wolf fur + soft inner ear
            "fur_top": hex_rgb("#6E3D22"),
            "fur_bot": hex_rgb("#3D1E10"),
            "ear_inner": hex_rgb("#CFA094"),
        }
    else:
        return {
            # Warm honey-amber brown for G3
            "skin_base": hex_rgb("#C98956"),
            "skin_shadow": hex_rgb("#9E6236"),
            # Bright golden-amber wolf eyes
            "iris_dark": hex_rgb("#66380A"),
            "iris_mid": hex_rgb("#E0981C"),
            "iris_bright": hex_rgb("#FFE05A"),
            # Soft lavender eyeshadow & warm rose-berry lip tint
            "eyeshadow": hex_rgb("#A86ED6"),
            "lip_tint": hex_rgb("#C45464"),
            "freckles": True,
            # Sleek modern G3: soft lavender + deep purple + gold trim
            "skirt_base": hex_rgb("#3B1F5C"),
            "skirt_trim": hex_rgb("#F0CA58"),
            "top_base": hex_rgb("#9A7BC2"),
            "collar_base": hex_rgb("#321A4F"),
            "collar_stripe": hex_rgb("#F0CA58"),
            "tie_color": hex_rgb("#D8AE42"),  # Warm gold bow
            "sock_base": hex_rgb("#3D2260"),
            "sock_stripe": hex_rgb("#9A7BC2"),
            "sock_gold": hex_rgb("#F0CA58"),
            "shoe_base": hex_rgb("#2C1745"),
            "panties": hex_rgb("#6D4B94"),
            # Rich dark brown with subtle soft-blended muted lavender lowlights
            "hair_dark": hex_rgb("#2E1910"),
            "hair_base": hex_rgb("#4E2E1E"),
            "hair_highlight": hex_rgb("#734730"),
            "hair_lowlight": hex_rgb("#8B6BA8"),
            "hair_tie": hex_rgb("#9A7BC2"),
            # Rich warm brown fur for G3
            "fur_top": hex_rgb("#8C5230"),
            "fur_bot": hex_rgb("#522B16"),
            "ear_inner": hex_rgb("#DEB0A4"),
        }


def generate_face(mode, pal):
    """
    Template-preserving 1024x1024 face texture directly from FaceTemplate.png:
      - Keeps 100% of original white sclera (top-right-left corner), black eyelashes strip,
        teeth, mouth interior, nose shadow, mouth linework, ear creases, and cheek highlights.
      - Smoothly shifts ONLY skin pixels to warm rich amber-brown.
      - Tints ONLY greyscale iris pixels inside the eyeball UV oval to bright golden-amber.
      - Adds only subtle Gaussian-blurred eyeshadow & soft lip tint (+ faint freckles for G3).
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "FaceTemplate.png")).convert("RGBA")
    src = tpl.load()

    # Start directly from the official FaceTemplate!
    out = tpl.copy()
    dst = out.load()

    # Eyeball iris ellipse bounds in FaceTemplate.png
    ecx, ecy = 914.0, 162.0
    erx, ery = 108.0, 144.0

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = src[x, y]

            # 1. Teeth (x<112, y<38) & Mouth interior (x<64, 34<=y<102): keep 100% original
            if (x < 112 and y < 38) or (x < 64 and 34 <= y < 102):
                dst[x, y] = (r, g, b, 255)
                continue

            # 2. Eyelashes / brow strip (x>=805, 310<=y<590): keep 100% original crisp dark lashes
            if x >= 805 and 310 <= y < 590:
                dst[x, y] = (r, g, b, 255)
                continue

            # 3. Top-right region: Sclera (left part ~710..835, 0..125) + Iris oval (centered 914,162)
            if x >= 786 and y < 312:
                dx = (x - ecx) / erx
                dy = (y - ecy) / ery
                if dx * dx + dy * dy <= 1.02:
                    # Inside the iris oval: luminance-preserving golden-amber tint
                    c = tint_iris_pixel(r, g, b, pal["iris_mid"], pal["iris_bright"], pal["iris_dark"])
                    dst[x, y] = c + (255,)
                else:
                    w = skin_likeness(r, g, b)
                    if w > 0.0:
                        mapped = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                        dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                    else:
                        # Outside iris oval (sclera corner & light background): keep 100% intact
                        dst[x, y] = (r, g, b, 255)
                continue

            # 4. Sclera corner overlapping x=700..786, y=0..130: protect non-skin white/grey sclera!
            if 700 <= x < 786 and y < 130:
                w = skin_likeness(r, g, b)
                if w > 0.0:
                    mapped = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"])
                    dst[x, y] = blend_rgb((r, g, b), mapped, w) + (255,)
                else:
                    dst[x, y] = (r, g, b, 255)
                continue

            # 5. Face skin UV island (x<805, y<630)
            if x < 805 and y < 630:
                if a < 10 or (r > 251 and g > 251 and b > 251):
                    # Unused white border corners -> fill with skin_base to avoid mipmap seams
                    # EXCEPT keep the two tiny anime cheek highlight dots near (290,335) & (508,335)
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
                        # Pure linework (nose shadow, mouth line, brows, ear lines) or cheek highlight dot
                        dst[x, y] = (r, g, b, 255)
                continue

            # 6. Unused bottom/side canvas -> fill with skin_base (prevents white mipmap bleeding)
            dst[x, y] = pal["skin_base"] + (255,)

    # Subtle, soft Gaussian-blurred makeup ONLY (never obscuring template eyes/nose/mouth linework!)
    makeup = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(makeup)

    # Soft eyeshadow gently above each eye socket (Left ~320,304, Right ~485,304)
    for side in (-1, 1):
        ex = 402 + side * 83
        ey = 282
        mdraw.ellipse([ex - 36, ey - 18, ex + 36, ey + 14], fill=pal["eyeshadow"] + (72,))

    # Soft cheek warmth
    for side in (-1, 1):
        cx = 402 + side * 108
        cy = 365
        mdraw.ellipse([cx - 34, cy - 18, cx + 34, cy + 18], fill=pal["lip_tint"] + (32,))

    makeup = makeup.filter(ImageFilter.GaussianBlur(radius=9.0))
    out.alpha_composite(makeup)

    # Very soft lip tint centered on FaceTemplate's exact mouth line (402, 442)
    lips = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(lips)
    mx, my = 402, 442
    ldraw.ellipse([mx - 32, my - 7, mx + 32, my + 9], fill=pal["lip_tint"] + (92,))
    lips = lips.filter(ImageFilter.GaussianBlur(radius=3.5))
    out.alpha_composite(lips)

    # Subtle G3 freckles across nose bridge & cheeks
    if pal["freckles"]:
        freck = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        fdraw = ImageDraw.Draw(freck)
        pts = [
            (342, 356), (355, 362), (366, 355), (349, 369),
            (390, 357), (402, 353), (414, 357),
            (438, 355), (449, 362), (462, 356), (455, 369),
        ]
        for fx, fy in pts:
            fdraw.ellipse([fx - 2, fy - 2, fx + 2, fy + 2], fill=pal["skin_shadow"] + (95,))
        freck = freck.filter(ImageFilter.GaussianBlur(radius=0.8))
        out.alpha_composite(freck)

    out.save(os.path.join(ASSETS_ROOT, mode, "face.png"))


def generate_uniform_variant(mode, pal, template_name, out_name, variant_kind):
    """
    Clean template-preserving 1024x1024 uniform texture (Seifuku, Sweater, Blazer).
    Preserves exact fabric folds/pleats and matches skin tone with face.png.
    ZERO crude PIL animal-print circles!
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
                c = map_fabric_pixel(r, g, b, pal["skirt_base"], contrast=1.0, floor=0.45, ref_lum=skirt_ref)
                # Crisp double gold hem trim lines
                if 212 <= y <= 218 or 224 <= y <= 228:
                    c = map_fabric_pixel(r, g, b, pal["skirt_trim"], contrast=0.55, floor=0.75, ref_lum=skirt_ref)
                # Clean dark waistband with subtle gold accent line at top of skirt
                elif y < 18:
                    c = map_fabric_pixel(r, g, b, pal["collar_base"], contrast=0.8, floor=0.35, ref_lum=skirt_ref)
                elif 18 <= y <= 21:
                    c = pal["skirt_trim"]
                dst[x, y] = c + (255,)

            # 2. Left-mid: Thighs / Hips / Legs (x=0..512, y=236..572)
            elif x < 512 and 236 <= y < 572:
                if is_white_fabric(r, g, b):
                    dst[x, y] = map_fabric_pixel(r, g, b, pal["panties"], contrast=0.9, floor=0.35) + (255,)
                else:
                    dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)

            # 3. Left lower-mid: Socks / Stockings (x=0..512, y=572..740)
            elif x < 512 and 572 <= y < 740:
                if 580 <= y <= 586:
                    c = pal["sock_gold"]
                elif 592 <= y <= 604:
                    c = pal["sock_stripe"]
                elif (y >= 616) and (((y - 616) // 22) % 2 == 1):
                    c = map_fabric_pixel(r, g, b, pal["sock_stripe"], contrast=0.85, floor=0.36)
                else:
                    c = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.9, floor=0.32)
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

            # 5. Right half: Top / Sweater / Blazer / Collar / Shoes
            else:
                if variant_kind == "seifuku":
                    # Neckerchief / bow (red region in UniformTemplate)
                    if r > g + 35 and r > b + 35:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=0.9, floor=0.48, ref_lum=0.24) + (255,)
                    # Shoes bottom-right-left (x=512..800, y=745..1024)
                    elif x < 800 and y >= 745:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.1, floor=0.20) + (255,)
                    # Sailor collar back flap (x=800..1024, y=805..1024) & collar strip (x=948..1024, y=0..355)
                    elif (x >= 800 and y >= 805) or (x >= 948 and y < 355):
                        if is_white_fabric(r, g, b):
                            dst[x, y] = pal["collar_stripe"] + (255,)
                        else:
                            dst[x, y] = map_fabric_pixel(r, g, b, pal["collar_base"], contrast=1.0, floor=0.28, ref_lum=0.25) + (255,)
                    # Main blouse & sleeve (clean royal purple G1 / soft lavender G3, preserving all fabric folds!)
                    else:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.05, floor=0.38, ref_lum=0.78) + (255,)

                elif variant_kind == "sweater":
                    if is_ayano_skin(r, g, b) and 795 <= y <= 915 and x < 875:
                        dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                    elif y >= 915:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=1.0, floor=0.35) + (255,)
                    else:
                        target = pal["top_base"] if mode == "G3" else pal["collar_base"]
                        dst[x, y] = map_fabric_pixel(r, g, b, target, contrast=1.08, floor=0.32) + (255,)

                else:  # blazer
                    if y >= 910:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=1.0, floor=0.35) + (255,)
                    elif is_white_fabric(r, g, b) and y >= 635 and x >= 880:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.0, floor=0.40) + (255,)
                    else:
                        target = pal["collar_base"] if mode == "G1" else pal["skirt_base"]
                        dst[x, y] = map_fabric_pixel(r, g, b, target, contrast=1.12, floor=0.28) + (255,)

    out.save(os.path.join(ASSETS_ROOT, mode, out_name))


def generate_gym(mode, pal):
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
                dst[x, y] = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.9, floor=0.35) + (255,)
            elif x >= 512 and 180 <= y < 500:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["skirt_base"], contrast=1.05, floor=0.28) + (255,)
            elif x >= 512 and 500 <= y < 785:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.05, floor=0.38) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.0, floor=0.25) + (255,)

    out.save(os.path.join(ASSETS_ROOT, mode, "gym.png"))


def generate_swimsuit(mode, pal):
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
                dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.08, floor=0.32) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["skirt_trim"], contrast=0.8, floor=0.45) + (255,)

    out.save(os.path.join(ASSETS_ROOT, mode, "swimsuit.png"))


def generate_nude_and_skin(mode, pal):
    tpl = Image.open(os.path.join(STREAMING_DIR, "NudeTemplate.png")).convert("RGBA")
    w, h = tpl.size
    src = tpl.load()
    out = Image.new("RGBA", (w, h))
    dst = out.load()

    for y in range(h):
        for x in range(w):
            r, g, b, _ = src[x, y]
            dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)

    out.save(os.path.join(ASSETS_ROOT, mode, "nude.png"))
    out.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_ROOT, mode, "skin.png"))


def generate_hair(mode, pal):
    """
    Clean anime hair texture directly graded from HairTemplate.png strand highlights & shadows:
      - G1: Rich, natural dark espresso-chocolate brown (#3D2314 - #5C341E), ZERO stripes.
      - G3: Rich dark brown with subtle, Gaussian-blurred muted lavender lowlights (no hard stripes).
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "HairTemplate.png")).convert("RGBA")
    src = tpl.load()

    # Build a clean vertical strand-luminance map for the full 1024x1024 canvas
    # (so non-default hairstyles that sample y<550 also get clean anime hair shading)
    base_lum = Image.new("L", (SIZE, SIZE), 128)
    bdraw = ImageDraw.Draw(base_lum)
    for x in range(SIZE):
        # Smooth fine anime hair strand luminance variation
        v = 128 + int(18 * math.sin(x * 0.17) + 10 * math.sin(x * 0.43) + 6 * math.cos(x * 0.91))
        bdraw.line([(x, 0), (x, SIZE)], fill=max(70, min(195, v)))
    # Add soft anime crown specular sheen band around y=180..270 and y=680..760
    sheen = Image.new("L", (SIZE, SIZE), 0)
    sdraw = ImageDraw.Draw(sheen)
    sdraw.rectangle([0, 170, SIZE, 255], fill=55)
    sheen = sheen.filter(ImageFilter.GaussianBlur(radius=28.0))
    base_lum = base_lum.filter(ImageFilter.GaussianBlur(radius=1.2))
    bl_px = base_lum.load()
    sh_px = sheen.load()

    # Optional subtle Gaussian-blurred lowlight mask for G3 (zero hard stripes!)
    lowlight_mask = None
    if pal["hair_lowlight"] is not None:
        lm = Image.new("L", (SIZE, SIZE), 0)
        lmd = ImageDraw.Draw(lm)
        # Gentle broad vertical sections for muted lavender lowlights
        for x0, x1 in ((120, 230), (540, 650), (860, 960)):
            lmd.rectangle([x0, 0, x1, SIZE], fill=90)
        lm = lm.filter(ImageFilter.GaussianBlur(radius=34.0))
        lowlight_mask = lm.load()

    out = Image.new("RGBA", (SIZE, SIZE))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            # HairTemplate.png actual hair strand UV regions:
            #   y >= 550 (bottom half) and (x >= 805 and y >= 312)
            # Exclude the little white "BD" sakura watermark at x=0..82, y=680..775
            in_template_hair = (y >= 550) or (x >= 805 and y >= 312)
            in_watermark = (x < 82 and 680 <= y < 775)
            in_hair_tie = (30 <= x <= 310 and y >= 950)

            if in_hair_tie:
                r, g, b, _ = src[x, y]
                c = map_fabric_pixel(r, g, b, pal["hair_tie"], contrast=0.9, floor=0.40, ref_lum=0.65)
                dst[x, y] = c + (255,)
                continue

            if in_template_hair and not in_watermark:
                r, g, b, _ = src[x, y]
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                # HairTemplate strands span lum ~ 0.12 (deep shadow) .. 0.52 (specular highlight)
                t = max(0.0, min(1.0, (lum - 0.12) / 0.36))
            else:
                lum_val = min(255, bl_px[x, y] + sh_px[x, y])
                t = max(0.0, min(1.0, (lum_val - 75.0) / 145.0))

            # Map t in [0, 1] smoothly through hair_dark -> hair_base -> hair_highlight
            if t < 0.5:
                col = blend_rgb(pal["hair_dark"], pal["hair_base"], t / 0.5)
            else:
                col = blend_rgb(pal["hair_base"], pal["hair_highlight"], (t - 0.5) / 0.5)

            if lowlight_mask is not None:
                lw = lowlight_mask[x, y] / 255.0  # max ~0.35, very soft & tasteful
                if lw > 0.01:
                    low_shaded = blend_rgb(pal["hair_dark"], pal["hair_lowlight"], 0.35 + 0.65 * t)
                    col = blend_rgb(col, low_shaded, lw)

            dst[x, y] = col + (255,)

    out.save(os.path.join(ASSETS_ROOT, mode, "hair.png"))


def generate_accessory_textures(mode, pal):
    # Rich brown wolf fur + soft inner ear concha texture (left half u<0.5 = outer fur, right half u>=0.5 = inner ear)
    img = Image.new("RGBA", (SIZE, SIZE), pal["fur_bot"] + (255,))
    draw = ImageDraw.Draw(img)

    # Smooth rich brown fur gradient (base darker, tip warmer)
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(pal["fur_top"], pal["fur_bot"], t)
        draw.line([(0, y), (SIZE // 2, y)], fill=c + (255,))

    # Fine subtle natural fur strands (no garish purple streaks)
    rng = 1337 if mode == "G1" else 4242
    for i in range(420):
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        x = rng % (SIZE // 2)
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        y = rng % SIZE
        length = 35 + (rng % 70)
        col = pal["fur_top"] if (i % 3 != 0) else pal["fur_bot"]
        draw.line([(x, y), (x + (i % 5) - 2, min(SIZE - 1, y + length))], fill=col + (155,), width=3)

    # Inner ear concha (right half: warm dusty rose-tan fading into fur border)
    inner_edge = blend_rgb(pal["fur_top"], pal["ear_inner"], 0.40)
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(pal["ear_inner"], inner_edge, t * 0.55)
        draw.line([(SIZE // 2, y), (SIZE, y)], fill=c + (255,))
    draw.ellipse(
        [SIZE // 2 + 80, 140, SIZE - 80, SIZE - 120],
        fill=blend_rgb(pal["ear_inner"], pal["fur_bot"], 0.28) + (140,),
    )
    img = img.filter(ImageFilter.GaussianBlur(radius=1.2))
    img.save(os.path.join(ASSETS_ROOT, mode, "ears_tex.png"))

    # Brushed gold metallic texture for glasses_g3 & ear hoops
    gimg = Image.new("RGBA", (SIZE, SIZE))
    gdraw = ImageDraw.Draw(gimg)
    gold_hi = hex_rgb("#FFF0A6")
    gold_mid = hex_rgb("#E8BC38")
    gold_lo = hex_rgb("#A87414")
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        if t < 0.35:
            c = blend_rgb(gold_hi, gold_mid, t / 0.35)
        else:
            c = blend_rgb(gold_mid, gold_lo, (t - 0.35) / 0.65)
        gdraw.line([(0, y), (SIZE, y)], fill=c + (255,))
    gimg.save(os.path.join(ASSETS_ROOT, mode, "glasses_tex.png"))


def save_uv_reference_summary():
    os.makedirs(UV_REFS_DIR, exist_ok=True)
    ref_path = os.path.join(UV_REFS_DIR, "yansim_uv_map.txt")
    with open(ref_path, "w", encoding="utf-8") as f:
        f.write(
            "Verified Official Yandere Simulator UV Layout (from StreamingAssets/*Template.png)\n"
            "==================================================================================\n"
            "FaceTemplate.png (1024x1024):\n"
            "  - Face Skin & Ears: x=0..805, y=0..630\n"
            "  - Teeth: x=0..112, y=0..38 | Mouth Interior: x=0..64, y=34..102\n"
            "  - Sclera (White of Eye): x=710..835, y=0..125\n"
            "  - Eye Sockets on Face: Left=(320,304), Right=(485,304)\n"
            "  - Lips on Face: Center=(402,442)\n"
            "  - Eyeball / Iris Oval: x=786..1024, y=0..312 (Center=914,162, rx=108, ry=144)\n"
            "  - Eyelashes / Brows Strip: x=786..1024, y=310..590\n\n"
            "UniformTemplate.png / SweaterTemplate.png / BlazerTemplate.png (1024x1024):\n"
            "  - Pleated Skirt: x=0..526, y=0..236\n"
            "  - Thighs / Hips / Legs: x=0..512, y=236..572\n"
            "  - Socks / Stockings: x=0..512, y=572..740\n"
            "  - Hands / Arms Skin: x=0..512, y=740..1024 (Sweater/Blazer shoes at x=0..292)\n"
            "  - Blouse / Sweater / Blazer Body: x=512..1024, y=0..745\n"
            "  - Seifuku Shoes: x=512..800, y=745..1024 | Sailor Collar Back: x=800..1024, y=805..1024\n\n"
            "HairTemplate.png (1024x1024):\n"
            "  - Hair Strands Atlas: y=550..1024 (and x=805..1024, y=312..550)\n\n"
            "NudeTemplate.png (512x1024):\n"
            "  - Full Body Skin (Front left, Back right, Hands/Feet bottom)\n"
        )


def main():
    save_uv_reference_summary()
    for mode in ("G1", "G3"):
        os.makedirs(os.path.join(ASSETS_ROOT, mode), exist_ok=True)
        pal = get_palette(mode)
        generate_face(mode, pal)
        generate_uniform_variant(mode, pal, "UniformTemplate.png", "uniform.png", "seifuku")
        generate_uniform_variant(mode, pal, "SweaterTemplate.png", "sweater.png", "sweater")
        generate_uniform_variant(mode, pal, "BlazerTemplate.png", "blazer.png", "blazer")
        generate_gym(mode, pal)
        generate_swimsuit(mode, pal)
        generate_nude_and_skin(mode, pal)
        generate_hair(mode, pal)
        generate_accessory_textures(mode, pal)
        print(f"[OK] Generated 11 v1.2.0 template-preserving textures for Clawdeen {mode}")


if __name__ == "__main__":
    main()
