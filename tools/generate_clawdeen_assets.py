#!/usr/bin/env python3
"""
Pixel-Aligned Clawdeen Wolf (G1 + G3) Texture Generator for Yandere Simulator.

Reads official UV layout templates from YandereSimulator_Data/StreamingAssets/
to extract exact UV island coordinates and ambient occlusion / fold shading,
then synthesizes 100% custom Clawdeen Wolf G1 & G3 PNG textures into:
  dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets/{G1,G3}/

Also writes UV region reference maps into tools/uv_refs/ (never shipped in dist/).
Uses only Python stdlib + Pillow (PIL).
"""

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
    """Remaps an Ayano skin pixel to Clawdeen's exact G1/G3 skin while preserving AO/blush."""
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    ratio = lum / REF_SKIN_LUM
    # Detect warm blush/shadow warmth in original template
    warmth = max(0.0, min(1.0, ((r - g) - 32.0) / 45.0))
    base = blend_rgb(target_base, target_shadow, warmth * 0.65)
    # Apply smooth luminance scaling so cheek/neck/knee AO stays crisp
    scale = max(0.42, min(1.22, ratio ** 1.18))
    return (
        clamp_byte(base[0] * scale),
        clamp_byte(base[1] * scale),
        clamp_byte(base[2] * scale),
    )


def map_fabric_pixel(r, g, b, target_rgb, contrast=1.1, floor=0.32, ref_lum=0.68):
    """Preserves fabric folds/pleats from template while recoloring to target_rgb."""
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    factor = max(floor, min(1.30, (lum / ref_lum) ** contrast))
    return (
        clamp_byte(target_rgb[0] * factor),
        clamp_byte(target_rgb[1] * factor),
        clamp_byte(target_rgb[2] * factor),
    )


def get_palette(mode):
    if mode == "G1":
        return {
            "skin_base": hex_rgb("#8B4A2B"),
            "skin_shadow": hex_rgb("#642C1F"),
            "eye_gold": hex_rgb("#F2CB38"),
            "eye_amber": hex_rgb("#C98316"),
            "eyeshadow": hex_rgb("#CD7BED"),
            "eyeshadow_deep": hex_rgb("#6E218F"),
            "lip_color": hex_rgb("#B83260"),
            "lip_gloss": hex_rgb("#E8759A"),
            "brow_color": hex_rgb("#26100A"),
            "freckles": False,
            "skirt_base": hex_rgb("#1C1024"),
            "skirt_accent": hex_rgb("#8B35B0"),
            "skirt_trim": hex_rgb("#F0C438"),
            "top_base": hex_rgb("#5A1F73"),
            "top_spot_outer": hex_rgb("#1E0A26"),
            "top_spot_inner": hex_rgb("#E0A82E"),
            "collar_base": hex_rgb("#1E1220"),
            "collar_stripe": hex_rgb("#F0C438"),
            "tie_color": hex_rgb("#B8265E"),
            "sock_base": hex_rgb("#22122A"),
            "sock_stripe": hex_rgb("#9B3EB8"),
            "shoe_base": hex_rgb("#1A0E22"),
            "shoe_accent": hex_rgb("#F0C438"),
            "hair_base": hex_rgb("#4A2518"),
            "hair_dark": hex_rgb("#26100A"),
            "hair_streak1": hex_rgb("#9E3EC0"),
            "hair_streak2": hex_rgb("#C87A3A"),
            "fur_top": hex_rgb("#5A2C1B"),
            "fur_bot": hex_rgb("#32150C"),
            "ear_inner": hex_rgb("#C97D82"),
            "panties": hex_rgb("#281330"),
        }
    else:
        return {
            "skin_base": hex_rgb("#CB7C42"),
            "skin_shadow": hex_rgb("#9E5528"),
            "eye_gold": hex_rgb("#F5BE32"),
            "eye_amber": hex_rgb("#CC7A18"),
            "eyeshadow": hex_rgb("#C48AE8"),
            "eyeshadow_deep": hex_rgb("#8B4EB8"),
            "lip_color": hex_rgb("#DF7D84"),
            "lip_gloss": hex_rgb("#F8B6BC"),
            "brow_color": hex_rgb("#4A2518"),
            "freckles": True,
            "skirt_base": hex_rgb("#A48BBF"),
            "skirt_accent": hex_rgb("#4A2B6E"),
            "skirt_trim": hex_rgb("#F4D06F"),
            "top_base": hex_rgb("#E83F8C"),
            "top_spot_outer": hex_rgb("#2B1130"),
            "top_spot_inner": hex_rgb("#FF88C2"),
            "collar_base": hex_rgb("#542C7A"),
            "collar_stripe": hex_rgb("#F4D06F"),
            "tie_color": hex_rgb("#F4D06F"),
            "sock_base": hex_rgb("#5E3A87"),
            "sock_stripe": hex_rgb("#F4D06F"),
            "shoe_base": hex_rgb("#4E2B72"),
            "shoe_accent": hex_rgb("#F4D06F"),
            "hair_base": hex_rgb("#4E2C22"),
            "hair_dark": hex_rgb("#2C1611"),
            "hair_streak1": hex_rgb("#CDA0EE"),
            "hair_streak2": hex_rgb("#ECA6B8"),
            "fur_top": hex_rgb("#9E5C34"),
            "fur_bot": hex_rgb("#5E321B"),
            "ear_inner": hex_rgb("#E8A2A8"),
            "panties": hex_rgb("#8C68B0"),
        }


def draw_jaguar_pattern(layer, bbox, outer_rgb, inner_rgb, count, seed=1, alpha=215):
    """Draws crisp jaguar/leopard rosette spots on an RGBA overlay layer."""
    draw = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = bbox
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    rng = seed * 7919
    for _ in range(count):
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        px = x0 + (rng % w)
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        py = y0 + (rng % h)
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        rx = 7 + (rng % 11)
        ry = 6 + ((rng >> 4) % 9)
        draw.ellipse([px - rx, py - ry, px + rx, py + ry], fill=outer_rgb + (alpha,))
        draw.ellipse([px - rx // 2, py - ry // 2, px + rx // 2, py + ry // 2], fill=inner_rgb + (min(255, alpha + 15),))


def draw_crescent_pattern(layer, bbox, moon_rgb, step_x=96, step_y=84, radius=14):
    """Draws golden crescent moons on an RGBA overlay layer (G3 signature print)."""
    draw = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = bbox
    row = 0
    for cy in range(y0 + radius + 12, y1 - radius - 12, step_y):
        offset = (step_x // 2) if (row % 2 == 1) else 0
        for cx in range(x0 + radius + 12 + offset, x1 - radius - 12, step_x):
            # Draw crescent by drawing full circle then cutting out shifted circle with alpha=0
            mask = Image.new("L", (radius * 4, radius * 4), 0)
            md = ImageDraw.Draw(mask)
            c = radius * 2
            md.ellipse([c - radius, c - radius, c + radius, c + radius], fill=230)
            md.ellipse([c - int(radius * 0.45), c - int(radius * 0.85), c + int(radius * 1.15), c + int(radius * 0.85)], fill=0)
            patch = Image.new("RGBA", (radius * 4, radius * 4), moon_rgb + (255,))
            patch.putalpha(mask)
            layer.alpha_composite(patch, (cx - c, cy - c))
        row += 1


def generate_face(mode, pal):
    """
    Pixel-aligned 1024x1024 face texture using exact FaceTemplate.png UV islands:
      - Face skin & ears: x=0..805, y=0..630
      - Teeth: x=0..108, y=0..34 | Mouth interior: x=0..58, y=34..98
      - Giant Iris/Eyeball UV: x=786..1024, y=0..312 (center ~912, 165)
      - Eyelashes / Brows UV: x=805..1024, y=312..585
      - Eye sockets on face skin: (~315, 298) and (~475, 298)
      - Lips on face skin: center (395, 434)
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "FaceTemplate.png")).convert("RGBA")
    src = tpl.load()

    # Base filled with Clawdeen skin color (eliminates white mipmap bleeding)
    out = Image.new("RGBA", (SIZE, SIZE), pal["skin_base"] + (255,))
    dst = out.load()

    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = src[x, y]
            # Top-left teeth (white gradient) and mouth interior (dark red)
            if x < 108 and y < 34:
                dst[x, y] = (r, g, b, 255)
            elif x < 58 and 34 <= y < 98:
                dst[x, y] = (r, g, b, 255)
            # Right-side eyeball region handled below
            elif x >= 786 and y < 312:
                dst[x, y] = (242, 238, 234, 255)
            # Eyelashes / brow strip (right middle)
            elif x >= 805 and 312 <= y < 585:
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                bc = pal["brow_color"]
                dst[x, y] = (
                    clamp_byte(bc[0] * (0.4 + lum * 0.9)),
                    clamp_byte(bc[1] * (0.4 + lum * 0.9)),
                    clamp_byte(bc[2] * (0.4 + lum * 0.9)),
                    255,
                )
            # Face skin UV island
            elif x < 805 and y < 630:
                if a < 10 or (r > 250 and g > 250 and b > 250):
                    dst[x, y] = pal["skin_base"] + (255,)
                elif is_ayano_skin(r, g, b):
                    dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                else:
                    # Preserve dark linework (brows, nose dot, lip crease, ear lines) tinted warm
                    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                    bc = pal["brow_color"]
                    c = blend_rgb(bc, pal["skin_base"], min(1.0, lum * 1.15))
                    dst[x, y] = c + (255,)
            else:
                dst[x, y] = pal["skin_base"] + (255,)

    # Paint Clawdeen's fierce golden wolf iris in the exact eyeball UV oval (center 914, 162, rx=104, ry=140)
    iris_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(iris_layer)
    ecx, ecy = 914, 162
    erx, ery = 104, 140
    # Dark outer limbal ring
    idraw.ellipse([ecx - erx, ecy - ery, ecx + erx, ecy + ery], fill=(24, 14, 10, 255))

    # Inner iris artwork clipped cleanly inside the limbal ring oval
    inner_iris = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    i_draw = ImageDraw.Draw(inner_iris)
    i_draw.ellipse([ecx - erx + 12, ecy - ery + 14, ecx + erx - 12, ecy + ery - 14], fill=pal["eye_amber"] + (255,))
    i_draw.ellipse([ecx - erx + 22, ecy - ery + 28, ecx + erx - 22, ecy + ery - 22], fill=pal["eye_gold"] + (255,))
    # Lower glowing crescent highlight
    i_draw.ellipse([ecx - 68, ecy + 20, ecx + 68, ecy + 114], fill=(255, 238, 128, 225))
    # Upper eyelid shadow gradient inside iris (cleanly clipped!)
    i_draw.rectangle([ecx - erx, ecy - ery, ecx + erx, ecy - 18], fill=(112, 58, 18, 115))
    # Radial iris spokes for fierce wolf texture
    for deg in range(0, 360, 12):
        rad = math.radians(deg)
        x1 = ecx + int(math.cos(rad) * 28)
        y1 = ecy + int(math.sin(rad) * 38)
        x2 = ecx + int(math.cos(rad) * (erx - 12))
        y2 = ecy + int(math.sin(rad) * (ery - 14))
        i_draw.line([(x1, y1), (x2, y2)], fill=(140, 78, 18, 95), width=2)
    # Fierce vertical wolf-slit pupil
    i_draw.ellipse([ecx - 22, ecy - 64, ecx + 22, ecy + 64], fill=(18, 10, 8, 255))

    iris_mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(iris_mask).ellipse(
        [ecx - erx + 12, ecy - ery + 14, ecx + erx - 12, ecy + ery - 14], fill=255
    )
    iris_layer.paste(inner_iris, (0, 0), iris_mask)

    # Crisp anime specular highlights (matching FaceTemplate positions)
    idraw.ellipse([ecx + 32, ecy - 98, ecx + 96, ecy - 34], fill=(255, 255, 255, 245))
    idraw.ellipse([ecx - 88, ecy + 24, ecx - 56, ecy + 56], fill=(255, 255, 255, 235))
    idraw.ellipse([ecx - 48, ecy + 12, ecx - 36, ecy + 24], fill=(255, 255, 255, 220))
    out.alpha_composite(iris_layer)

    # Paint makeup overlay on exact face UV coordinates:
    # Left eye socket ~ (320, 304), Right eye socket ~ (485, 304), Lips ~ (402, 442)
    makeup = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(makeup)

    for side in (-1, 1):
        ex = 402 + side * 82
        ey = 304
        # Soft purple eyeshadow above & outer wing of each eye socket
        mdraw.ellipse([ex - 42, ey - 40, ex + 42, ey + 18], fill=pal["eyeshadow"] + (135,))
        mdraw.ellipse([ex - 30 + side * 8, ey - 32, ex + 30 + side * 8, ey + 8], fill=pal["eyeshadow_deep"] + (95,))
        # Cheek contour / glam blush
        cx = 402 + side * 116
        cy = 368
        mdraw.ellipse([cx - 38, cy - 22, cx + 38, cy + 22], fill=pal["lip_color"] + (55,))

    makeup = makeup.filter(ImageFilter.GaussianBlur(radius=6.0))
    out.alpha_composite(makeup)

    # Crisp makeup details (eyeliner wings, brows, freckles, lips & subtle wolf fangs)
    detail = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(detail)

    for side in (-1, 1):
        ex = 402 + side * 82
        ey = 304
        # Fierce arched eyebrow right along FaceTemplate's brow position
        ddraw.line(
            [
                (ex - 26 * side, ey - 38),
                (ex + 4 * side, ey - 46),
                (ex + 32 * side, ey - 34),
            ],
            fill=pal["brow_color"] + (230,),
            width=5,
        )
        # Winged eyeliner accent on upper lid
        ddraw.arc([ex - 30, ey - 28, ex + 30, ey + 26], start=200, end=340, fill=(22, 10, 18, 220), width=4)

    # G3 signature nose & cheek freckles
    if pal["freckles"]:
        freckle_pts = [
            (340, 354), (354, 362), (366, 356), (348, 370),
            (388, 356), (402, 352), (416, 356),
            (438, 356), (450, 362), (464, 354), (456, 370),
        ]
        for fx, fy in freckle_pts:
            ddraw.ellipse([fx - 3, fy - 3, fx + 3, fy + 3], fill=pal["skin_shadow"] + (165,))

    # Full glam lips at exact FaceTemplate mouth line (402, 442)
    mx, my = 402, 442
    ddraw.polygon(
        [
            (mx - 42, my),
            (mx - 16, my - 10),
            (mx, my - 5),
            (mx + 16, my - 10),
            (mx + 42, my),
            (mx + 22, my + 12),
            (mx - 22, my + 12),
        ],
        fill=pal["lip_color"] + (215,),
    )
    # Glossy lower lip highlight
    ddraw.ellipse([mx - 14, my + 3, mx + 14, my + 9], fill=pal["lip_gloss"] + (160,))
    # Dark lip parting line
    ddraw.line([(mx - 38, my), (mx + 38, my)], fill=(65, 18, 32, 210), width=2)
    # Two subtle cute wolf fangs peeking over lower lip
    ddraw.polygon([(mx - 18, my), (mx - 12, my), (mx - 15, my + 7)], fill=(255, 252, 248, 235))
    ddraw.polygon([(mx + 12, my), (mx + 18, my), (mx + 15, my + 7)], fill=(255, 252, 248, 235))

    detail = detail.filter(ImageFilter.GaussianBlur(radius=0.5))
    out.alpha_composite(detail)

    out.save(os.path.join(ASSETS_ROOT, mode, "face.png"))


def generate_uniform_variant(mode, pal, template_name, out_name, variant_kind):
    """
    Pixel-aligned 1024x1024 uniform texture (Seifuku, Sweater, Blazer)
    built directly over the exact UV islands of the official template.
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
                # Hem trim stripes near bottom of skirt UV
                if 212 <= y <= 220 or 226 <= y <= 231:
                    c = map_fabric_pixel(r, g, b, pal["skirt_trim"], contrast=0.6, floor=0.72, ref_lum=skirt_ref)
                dst[x, y] = c + (255,)

            # 2. Left-mid: Thighs / Hips / Legs (x=0..512, y=236..572)
            elif x < 512 and 236 <= y < 572:
                if is_white_fabric(r, g, b):
                    dst[x, y] = map_fabric_pixel(r, g, b, pal["panties"], contrast=0.9, floor=0.35) + (255,)
                else:
                    dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)

            # 3. Left lower-mid: Socks / Stockings (x=0..512, y=572..740)
            elif x < 512 and 572 <= y < 740:
                if 582 <= y <= 594 or 604 <= y <= 612:
                    c = pal["sock_stripe"]
                else:
                    c = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.9, floor=0.32)
                dst[x, y] = c + (255,)

            # 4. Left bottom: Hands / Arms / Neck Skin (or Shoes on Sweater/Blazer!)
            elif x < 512 and y >= 740:
                if variant_kind in ("sweater", "blazer") and x < 292:
                    # Shoes on SweaterTemplate/BlazerTemplate are bottom-left (x=0..292)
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
                    # Neckerchief red area at top (x=600..880, y=0..115) & lower-right knot (x=800..1024, y=675..805)
                    if (r > g + 35 and r > b + 35):
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=0.85, floor=0.55, ref_lum=0.24) + (255,)
                    # Shoes bottom-right-left (x=512..800, y=745..1024)
                    elif x < 800 and y >= 745:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.1, floor=0.20) + (255,)
                    # Sailor collar back flap (x=800..1024, y=805..1024) & collar strip (x=948..1024, y=0..355)
                    elif (x >= 800 and y >= 805) or (x >= 948 and y < 355):
                        if is_white_fabric(r, g, b):
                            dst[x, y] = pal["collar_stripe"] + (255,)
                        else:
                            dst[x, y] = map_fabric_pixel(r, g, b, pal["collar_base"], contrast=1.0, floor=0.28) + (255,)
                    # Main blouse & sleeve
                    else:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.05, floor=0.35) + (255,)

                elif variant_kind == "sweater":
                    if is_ayano_skin(r, g, b) and 795 <= y <= 915 and x < 875:
                        dst[x, y] = map_skin_pixel(r, g, b, pal["skin_base"], pal["skin_shadow"]) + (255,)
                    elif y >= 915:
                        # Ribbon / trim at bottom right
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=1.0, floor=0.35) + (255,)
                    else:
                        # Sweater knit body
                        target = pal["top_base"] if mode == "G3" else pal["collar_base"]
                        dst[x, y] = map_fabric_pixel(r, g, b, target, contrast=1.1, floor=0.30) + (255,)

                else:  # blazer
                    if y >= 910:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["tie_color"], contrast=1.0, floor=0.35) + (255,)
                    elif is_white_fabric(r, g, b) and y >= 635 and x >= 880:
                        dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.0, floor=0.40) + (255,)
                    else:
                        target = pal["collar_base"] if mode == "G1" else pal["skirt_base"]
                        dst[x, y] = map_fabric_pixel(r, g, b, target, contrast=1.15, floor=0.28) + (255,)

    # Add signature Clawdeen prints on exact garment UV islands (masked cleanly to fabric)
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    if mode == "G1":
        # G1: Purple/gold jaguar print on upper bodice & studded gold belt along skirt top
        draw_jaguar_pattern(overlay, (525, 115, 910, 725), pal["top_spot_outer"], pal["top_spot_inner"], 115, seed=17, alpha=175)
        # Studded gold belt on skirt waistband
        odraw.rectangle([0, 0, 526, 26], fill=(24, 14, 26, 225))
        for sx in range(18, 520, 32):
            odraw.ellipse([sx - 7, 6, sx + 7, 20], fill=pal["skirt_trim"] + (245,))
        # Subtle purple fishnet / stripes on stockings
        for sy in range(620, 740, 18):
            odraw.line([(0, sy), (512, sy)], fill=(18, 8, 22, 140), width=4)
    else:
        # G3: Hot-pink top with leopard spots + golden crescent moons, lavender jaguar skirt
        draw_jaguar_pattern(overlay, (525, 115, 910, 725), pal["top_spot_outer"], pal["top_spot_inner"], 70, seed=41, alpha=150)
        draw_crescent_pattern(overlay, (525, 115, 910, 725), pal["skirt_trim"], step_x=104, step_y=92, radius=15)
        draw_jaguar_pattern(overlay, (8, 12, 518, 206), pal["skirt_accent"], hex_rgb("#D9BFF5"), 65, seed=73, alpha=165)

    out.alpha_composite(overlay)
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
                # Top-left ribbed trim
                dst[x, y] = map_fabric_pixel(r, g, b, pal["sock_base"], contrast=0.9, floor=0.35) + (255,)
            elif x >= 512 and 180 <= y < 500:
                # Gym shorts
                dst[x, y] = map_fabric_pixel(r, g, b, pal["skirt_base"], contrast=1.1, floor=0.28) + (255,)
            elif x >= 512 and 500 <= y < 785:
                # Gym shirt
                dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.05, floor=0.35) + (255,)
            else:
                # Gym shoes & misc
                dst[x, y] = map_fabric_pixel(r, g, b, pal["shoe_base"], contrast=1.0, floor=0.25) + (255,)

    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    if mode == "G1":
        draw_jaguar_pattern(overlay, (530, 520, 1000, 760), pal["top_spot_outer"], pal["top_spot_inner"], 55, seed=19, alpha=145)
    else:
        draw_crescent_pattern(overlay, (530, 520, 1000, 760), pal["skirt_trim"], step_x=96, step_y=84, radius=13)
    out.alpha_composite(overlay)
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
                dst[x, y] = map_fabric_pixel(r, g, b, pal["top_base"], contrast=1.1, floor=0.30) + (255,)
            else:
                dst[x, y] = map_fabric_pixel(r, g, b, pal["skirt_trim"], contrast=0.8, floor=0.45) + (255,)

    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    if mode == "G1":
        draw_jaguar_pattern(overlay, (520, 10, 1015, 370), pal["top_spot_outer"], pal["top_spot_inner"], 65, seed=29, alpha=170)
    else:
        draw_crescent_pattern(overlay, (520, 10, 1015, 370), pal["skirt_trim"], step_x=92, step_y=82, radius=13)
    out.alpha_composite(overlay)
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
    # Also save 1024x1024 skin.png (upscaled cleanly for any full-square skin slot)
    out.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_ROOT, mode, "skin.png"))


def generate_hair(mode, pal):
    """
    Pixel-aligned 1024x1024 hair texture using HairTemplate.png strand luminance
    in the bottom half (y=550..1024) + seamless wavy Clawdeen streaks across full canvas
    so both Ayano's default ponytail AND full-UV hairstyles look rich and streaked!
    """
    tpl = Image.open(os.path.join(STREAMING_DIR, "HairTemplate.png")).convert("RGBA")
    src = tpl.load()

    # Build wavy full-canvas base first
    out = Image.new("RGBA", (SIZE, SIZE), pal["hair_base"] + (255,))
    draw = ImageDraw.Draw(out)
    for x in range(0, SIZE, 8):
        col = pal["hair_dark"] if (x // 8) % 3 == 0 else pal["hair_base"]
        if (x // 8) % 11 == 0:
            col = pal["hair_streak1"]
        elif (x // 8) % 17 == 0:
            col = pal["hair_streak2"]
        pts = []
        for y in range(0, SIZE + 32, 32):
            wx = x + int(10.0 * math.sin(y * 0.025 + x * 0.035))
            pts.append((wx, y))
        draw.line(pts, fill=col + (240,), width=6)
    out = out.filter(ImageFilter.GaussianBlur(radius=0.7))

    # Modulate bottom half (y=550..1024) & hair-side block (x=805..1024, y=312..550)
    # with HairTemplate's exact strand specular/shadow highlights!
    dst = out.load()
    for y in range(312, SIZE):
        for x in range(SIZE):
            if y < 550 and x < 805:
                continue
            r, g, b, _ = src[x, y]
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            # HairTemplate is dark charcoal (~0.15..0.45); map to 0.55..1.45 highlight multiplier
            mult = max(0.45, min(1.55, 0.45 + lum * 2.35))
            br, bg, bb, _ = dst[x, y]
            # Add signature streak bands across the horizontal hair strips in HairTemplate
            if y >= 550:
                wave = math.sin(x * 0.045 + y * 0.015)
                if wave > 0.86:
                    br, bg, bb = blend_rgb((br, bg, bb), pal["hair_streak1"], 0.65)
                elif wave < -0.88:
                    br, bg, bb = blend_rgb((br, bg, bb), pal["hair_streak2"], 0.55)
            dst[x, y] = (
                clamp_byte(br * mult),
                clamp_byte(bg * mult),
                clamp_byte(bb * mult),
                255,
            )

    out.save(os.path.join(ASSETS_ROOT, mode, "hair.png"))


def generate_accessory_textures(mode, pal):
    # High-detail wolf fur + inner ear concha texture (left half u<0.5 = outer fur, right half u>=0.5 = inner ear)
    img = Image.new("RGBA", (SIZE, SIZE), pal["fur_bot"] + (255,))
    draw = ImageDraw.Draw(img)

    # Outer fur gradient (bottom darker, tip lighter) + fine vertical fur tufts
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(pal["fur_top"], pal["fur_bot"], t)
        draw.line([(0, y), (SIZE // 2, y)], fill=c + (255,))

    rng = 1337 if mode == "G1" else 4242
    for i in range(420):
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        x = rng % (SIZE // 2)
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        y = rng % SIZE
        length = 35 + (rng % 70)
        col = pal["fur_top"] if (i % 3 != 0) else pal["fur_bot"]
        if i % 15 == 0:
            col = pal["hair_streak1"]
        draw.line([(x, y), (x + (i % 7) - 3, min(SIZE - 1, y + length))], fill=col + (175,), width=3)

    # Inner ear concha (right half: soft warm pink-tan fading into fur border)
    inner_edge = blend_rgb(pal["fur_top"], pal["ear_inner"], 0.35)
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        c = blend_rgb(pal["ear_inner"], inner_edge, t * 0.6)
        draw.line([(SIZE // 2, y), (SIZE, y)], fill=c + (255,))
    # Soft dark recess shading at center of inner ear
    draw.ellipse([SIZE // 2 + 80, 140, SIZE - 80, SIZE - 120], fill=blend_rgb(pal["ear_inner"], pal["fur_bot"], 0.25) + (140,))
    img = img.filter(ImageFilter.GaussianBlur(radius=1.0))
    img.save(os.path.join(ASSETS_ROOT, mode, "ears_tex.png"))

    # Brushed gold metallic texture for glasses_g3 & ear hoops
    gimg = Image.new("RGBA", (SIZE, SIZE))
    gdraw = ImageDraw.Draw(gimg)
    gold_hi = hex_rgb("#FFF0A6")
    gold_mid = hex_rgb("#F2C438")
    gold_lo = hex_rgb("#B57C14")
    for y in range(SIZE):
        t = y / float(SIZE - 1)
        if t < 0.35:
            c = blend_rgb(gold_hi, gold_mid, t / 0.35)
        else:
            c = blend_rgb(gold_mid, gold_lo, (t - 0.35) / 0.65)
        gdraw.line([(0, y), (SIZE, y)], fill=c + (255,))
    gimg.save(os.path.join(ASSETS_ROOT, mode, "glasses_tex.png"))


def save_uv_reference_summary():
    """Saves lightweight UV island bounding-box reference JSON into tools/uv_refs/."""
    os.makedirs(UV_REFS_DIR, exist_ok=True)
    ref_path = os.path.join(UV_REFS_DIR, "yansim_uv_map.txt")
    with open(ref_path, "w", encoding="utf-8") as f:
        f.write(
            "Verified Official Yandere Simulator UV Layout (from StreamingAssets/*Template.png)\n"
            "==================================================================================\n"
            "FaceTemplate.png (1024x1024):\n"
            "  - Face Skin & Ears: x=0..805, y=0..630\n"
            "  - Teeth: x=0..108, y=0..34 | Mouth Interior: x=0..58, y=34..98\n"
            "  - Eye Sockets on Face: Left=(320,304), Right=(485,304)\n"
            "  - Lips on Face: Center=(402,442)\n"
            "  - Eyeball / Iris Oval: x=786..1024, y=0..312 (Center=914,162, rx=104, ry=140)\n"
            "  - Eyelashes / Brows Strip: x=805..1024, y=312..585\n\n"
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
        print(f"[OK] Generated 11 pixel-aligned textures for {mode} (face, uniform, sweater, blazer, gym, swimsuit, nude, skin, hair, ears_tex, glasses_tex)")


if __name__ == "__main__":
    main()
