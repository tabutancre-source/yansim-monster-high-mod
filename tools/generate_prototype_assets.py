#!/usr/bin/env python3
"""
Prototype Asset & 3D Mesh Generator for Monster High "Clawdeen Wolf" (G1 + G3) YanSim Mod.
Zero external dependencies beyond Python stdlib + Pillow (PIL).
Generates:
  - 1024x1024 RGBA PNG textures for G1 and G3 (face, uniform, skin, hair, ears_tex, glasses_tex)
  - Unity Head-local (+Y up, +Z forward, +/-X left/right) Wavefront .obj meshes:
      wolf_ears_g1.obj, wolf_ears_g3.obj, glasses_g3.obj
"""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

ASSETS_ROOT = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets"
SIZE = 1024


def ensure_dirs():
    for sub in ("G1", "G3", "Meshes"):
        os.makedirs(os.path.join(ASSETS_ROOT, sub), exist_ok=True)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def blend(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] * (1.0 - t) + c2[i] * t) for i in range(3))


def make_gradient_bg(top_rgb, bot_rgb, size=SIZE):
    img = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(img)
    for y in range(size):
        c = blend(top_rgb, bot_rgb, y / float(size - 1))
        draw.line([(0, y), (size, y)], fill=c + (255,))
    return img


def draw_leopard_spots(draw, bbox, spot_outer, spot_inner, count, seed=1):
    x0, y0, x1, y1 = bbox
    w, h = x1 - x0, y1 - y0
    rng = seed * 9973
    for i in range(count):
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        px = x0 + (rng % max(1, w))
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        py = y0 + (rng % max(1, h))
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        rx = 10 + (rng % 16)
        ry = 8 + ((rng >> 4) % 14)
        draw.ellipse([px - rx, py - ry, px + rx, py + ry], fill=spot_outer + (230,))
        draw.ellipse([px - rx // 2, py - ry // 2, px + rx // 2, py + ry // 2], fill=spot_inner + (235,))


def draw_crescent(draw, cx, cy, r, color, bg_color):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (255,))
    draw.ellipse([cx - r * 0.55, cy - r * 0.9, cx + r * 1.15, cy + r * 0.9], fill=bg_color + (255,))


def generate_face(mode):
    if mode == "G1":
        skin_base = hex_rgb("#7C4029")
        skin_shadow = hex_rgb("#5A291C")
        eye_gold = hex_rgb("#EFCA3A")
        eyeshadow = hex_rgb("#CD7BED")
        lip_color = hex_rgb("#C0456F")
        brow_color = hex_rgb("#2E150E")
        freckles = False
    else:
        skin_base = hex_rgb("#CB7C42")
        skin_shadow = hex_rgb("#A65E2E")
        eye_gold = hex_rgb("#F2B830")
        eyeshadow = hex_rgb("#B57EDC")
        lip_color = hex_rgb("#E18B8F")
        brow_color = hex_rgb("#4A2518")
        freckles = True

    img = make_gradient_bg(skin_base, skin_shadow)
    draw = ImageDraw.Draw(img)

    # Soft cheek shading
    for side in (-1, 1):
        cx = SIZE // 2 + side * 190
        cy = 560
        draw.ellipse([cx - 85, cy - 55, cx + 85, cy + 55], fill=blend(skin_base, lip_color, 0.28) + (140,))

    # Eyes (standard YanSim face UV mid-upper layout prototype)
    for side in (-1, 1):
        ex = SIZE // 2 + side * 165
        ey = 430
        # Bold eyeshadow
        draw.ellipse([ex - 88, ey - 62, ex + 88, ey + 48], fill=eyeshadow + (210,))
        # Sclera
        draw.ellipse([ex - 68, ey - 42, ex + 68, ey + 42], fill=(248, 245, 240, 255))
        # Fierce gold iris
        draw.ellipse([ex - 36, ey - 36, ex + 36, ey + 36], fill=eye_gold + (255,))
        # Vertical wolf-slit pupil
        draw.ellipse([ex - 11, ey - 26, ex + 11, ey + 26], fill=(24, 14, 10, 255))
        # Specular highlight
        draw.ellipse([ex - 20, ey - 20, ex - 6, ey - 6], fill=(255, 255, 255, 255))
        # Eyeliner & lashes
        draw.arc([ex - 72, ey - 46, ex + 72, ey + 46], start=190, end=350, fill=(20, 12, 16, 255), width=9)
        # Eyebrow
        draw.line(
            [(ex - 68 * side, ey - 76), (ex + 10 * side, ey - 90), (ex + 74 * side, ey - 68)],
            fill=brow_color + (255,),
            width=12,
        )

    if freckles:
        for side in (-1, 1):
            for dx, dy in [(-45, 0), (-15, 14), (18, 4), (42, 16), (0, -8)]:
                fx = SIZE // 2 + side * 175 + dx
                fy = 545 + dy
                draw.ellipse([fx - 4, fy - 4, fx + 4, fy + 4], fill=skin_shadow + (190,))

    # Lips + subtle fangs
    mx, my = SIZE // 2, 695
    draw.polygon(
        [(mx - 74, my), (mx - 28, my - 22), (mx, my - 12), (mx + 28, my - 22), (mx + 74, my),
         (mx + 35, my + 28), (mx - 35, my + 28)],
        fill=lip_color + (255,),
    )
    # Subtle fangs on upper lip line
    draw.polygon([(mx - 34, my - 2), (mx - 26, my - 2), (mx - 30, my + 12)], fill=(255, 252, 248, 255))
    draw.polygon([(mx + 26, my - 2), (mx + 34, my - 2), (mx + 30, my + 12)], fill=(255, 252, 248, 255))

    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    img.save(os.path.join(ASSETS_ROOT, mode, "face.png"))


def generate_skin(mode):
    if mode == "G1":
        top = hex_rgb("#8B4A2B")
        bot = hex_rgb("#6E322A")
    else:
        top = hex_rgb("#D28449")
        bot = hex_rgb("#B66832")

    img = make_gradient_bg(top, bot)
    draw = ImageDraw.Draw(img)
    # Subtle anatomical gradient bands so limbs/torso have depth
    for y in range(0, SIZE, 128):
        c = blend(top, bot, (y / float(SIZE)) * 0.7)
        draw.rectangle([0, y, SIZE, y + 6], fill=c + (90,))
    img.save(os.path.join(ASSETS_ROOT, mode, "skin.png"))


def generate_uniform(mode):
    if mode == "G1":
        # G1: Purple/gold/black animal-print top, dark faux-leather collar, studded gold belt, black skirt
        img = make_gradient_bg(hex_rgb("#26132E"), hex_rgb("#160B1C"))
        draw = ImageDraw.Draw(img)
        # Upper bodice purple jaguar print
        draw.rectangle([0, 0, SIZE, 460], fill=hex_rgb("#5A1F6E") + (255,))
        draw_leopard_spots(draw, (0, 0, SIZE, 460), hex_rgb("#1E0C24"), hex_rgb("#D69E2E"), 140, seed=11)
        # Faux-fur / leather collar trim
        draw.rectangle([0, 420, SIZE, 485], fill=hex_rgb("#2B1A24") + (255,))
        # Studded gold belt band
        draw.rectangle([0, 485, SIZE, 545], fill=hex_rgb("#1B1218") + (255,))
        for x in range(24, SIZE, 48):
            draw.ellipse([x - 10, 505, x + 10, 525], fill=hex_rgb("#F4C842") + (255,))
        # Black ruffled skirt with purple pleat lines
        draw.rectangle([0, 545, SIZE, 840], fill=hex_rgb("#19101E") + (255,))
        for x in range(0, SIZE, 32):
            draw.line([(x, 545), (x, 840)], fill=hex_rgb("#7A2E96") + (180,), width=4)
        # Striped / fishnet-inspired stockings region
        draw.rectangle([0, 840, SIZE, SIZE], fill=hex_rgb("#24132B") + (255,))
        for y in range(840, SIZE, 24):
            draw.line([(0, y), (SIZE, y)], fill=hex_rgb("#120916") + (220,), width=6)
    else:
        # G3: Vibrant hot-pink/black moon & animal print top, lavender jaguar skirt, sporty purple/gold socks
        img = make_gradient_bg(hex_rgb("#A48BBF"), hex_rgb("#765B9E"))
        draw = ImageDraw.Draw(img)
        # Hot-pink & black crescent/animal top
        top_bg = hex_rgb("#E83F8C")
        draw.rectangle([0, 0, SIZE, 470], fill=top_bg + (255,))
        draw_leopard_spots(draw, (0, 0, SIZE, 470), hex_rgb("#261028"), hex_rgb("#FF85BD"), 90, seed=33)
        for cx in range(80, SIZE, 160):
            for cy in range(90, 420, 150):
                draw_crescent(draw, cx, cy, 24, hex_rgb("#F4D06F"), top_bg)
        # Gold sporty waistband
        draw.rectangle([0, 470, SIZE, 525], fill=hex_rgb("#F4D06F") + (255,))
        draw.rectangle([0, 492, SIZE, 504], fill=hex_rgb("#4B286D") + (255,))
        # Lavender jaguar-print skirt
        draw.rectangle([0, 525, SIZE, 840], fill=hex_rgb("#A48BBF") + (255,))
        draw_leopard_spots(draw, (0, 525, SIZE, 840), hex_rgb("#4A2B6E"), hex_rgb("#D2B4F0"), 120, seed=77)
        # Sporty purple/gold socks
        draw.rectangle([0, 840, SIZE, SIZE], fill=hex_rgb("#5E3A87") + (255,))
        draw.rectangle([0, 860, SIZE, 882], fill=hex_rgb("#F4D06F") + (255,))
        draw.rectangle([0, 896, SIZE, 912], fill=hex_rgb("#F4D06F") + (255,))

    img.save(os.path.join(ASSETS_ROOT, mode, "uniform.png"))


def generate_hair(mode):
    if mode == "G1":
        base = hex_rgb("#4A2518")
        dark = hex_rgb("#2A120A")
        streak1 = hex_rgb("#9B3EB8")
        streak2 = hex_rgb("#B86E38")
    else:
        base = hex_rgb("#4C2B22")
        dark = hex_rgb("#2D1712")
        streak1 = hex_rgb("#C99AE8")
        streak2 = hex_rgb("#E8A4B4")

    img = make_gradient_bg(base, dark)
    draw = ImageDraw.Draw(img)
    # Wavy hair strands
    for x in range(0, SIZE, 10):
        c = dark if (x // 10) % 3 == 0 else base
        if (x // 10) % 11 == 0:
            c = streak1
        elif (x // 10) % 17 == 0:
            c = streak2
        pts = []
        for y in range(0, SIZE + 32, 32):
            wx = x + int(12.0 * math.sin(y * 0.025 + x * 0.04))
            pts.append((wx, y))
        draw.line(pts, fill=c + (235,), width=7)
    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    img.save(os.path.join(ASSETS_ROOT, mode, "hair.png"))


def generate_ears_tex(mode):
    if mode == "G1":
        fur_top = hex_rgb("#5A2C1B")
        fur_bot = hex_rgb("#35170E")
        inner = hex_rgb("#C97D82")
    else:
        fur_top = hex_rgb("#9B5A32")
        fur_bot = hex_rgb("#5E321B")
        inner = hex_rgb("#E59DA4")

    img = make_gradient_bg(fur_top, fur_bot)
    draw = ImageDraw.Draw(img)
    # Subtle fur strands
    for x in range(0, SIZE, 6):
        c = blend(fur_top, fur_bot, ((x * 13) % 100) / 100.0)
        draw.line([(x, 0), (x + 12, SIZE)], fill=c + (160,), width=3)
    # Inner ear soft gradient patch on right half UV if mapped
    draw.rectangle([SIZE // 2, 0, SIZE, SIZE], fill=inner + (120,))
    img.save(os.path.join(ASSETS_ROOT, mode, "ears_tex.png"))


def generate_glasses_tex(mode):
    top = hex_rgb("#FFE17D") if mode == "G3" else hex_rgb("#F4C842")
    bot = hex_rgb("#C9921E")
    img = make_gradient_bg(top, bot)
    img.save(os.path.join(ASSETS_ROOT, mode, "glasses_tex.png"))


# ---------------------------------------------------------------------------
# Parametric 3D Wavefront .obj Builders (Unity Head-local: +Y up, +Z forward)
# ---------------------------------------------------------------------------

class ObjBuilder:
    def __init__(self, header_comment):
        self.header = header_comment
        self.verts = []
        self.uvs = []
        self.groups = []  # list of (mat_name, [(v1,vt1), (v2,vt2), (v3,vt3)])

    def add_vert(self, x, y, z, u=0.5, v=0.5):
        self.verts.append((x, y, z))
        self.uvs.append((u, v))
        return len(self.verts)  # 1-based OBJ index

    def add_tri(self, mat_name, a, b, c):
        if not self.groups or self.groups[-1][0] != mat_name:
            self.groups.append((mat_name, []))
        self.groups[-1][1].append((a, b, c))

    def add_quad(self, mat_name, a, b, c, d):
        self.add_tri(mat_name, a, b, c)
        self.add_tri(mat_name, a, c, d)

    def add_torus(self, mat_name, center, axis, major_r, minor_r, seg_u=18, seg_v=10):
        # Build orthonormal basis around axis
        ax, ay, az = axis
        alen = math.sqrt(ax * ax + ay * ay + az * az) or 1.0
        ax, ay, az = ax / alen, ay / alen, az / alen
        # Pick helper vector not parallel to axis
        hx, hy, hz = (0.0, 1.0, 0.0) if abs(ay) < 0.9 else (1.0, 0.0, 0.0)
        # u_vec = normalize(cross(helper, axis))
        ux = hy * az - hz * ay
        uy = hz * ax - hx * az
        uz = hx * ay - hy * ax
        ulen = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
        ux, uy, uz = ux / ulen, uy / ulen, uz / ulen
        # v_vec = cross(axis, u_vec)
        vx = ay * uz - az * uy
        vy = az * ux - ax * uz
        vz = ax * uy - ay * ux

        cx, cy, cz = center
        grid = []
        for i in range(seg_u):
            theta = 2.0 * math.pi * i / seg_u
            ct, st = math.cos(theta), math.sin(theta)
            ring = []
            for j in range(seg_v):
                phi = 2.0 * math.pi * j / seg_v
                cp, sp = math.cos(phi), math.sin(phi)
                r = major_r + minor_r * cp
                px = cx + r * (ct * ux + st * vx) + (minor_r * sp) * ax
                py = cy + r * (ct * uy + st * vy) + (minor_r * sp) * ay
                pz = cz + r * (ct * uz + st * vz) + (minor_r * sp) * az
                idx = self.add_vert(px, py, pz, i / float(seg_u), j / float(seg_v))
                ring.append(idx)
            grid.append(ring)

        for i in range(seg_u):
            ni = (i + 1) % seg_u
            for j in range(seg_v):
                nj = (j + 1) % seg_v
                self.add_quad(mat_name, grid[i][j], grid[ni][j], grid[ni][nj], grid[i][nj])

    def add_tube_path(self, mat_name, points, radius, sides=8, closed=False):
        rings = []
        n = len(points)
        for i in range(n):
            p = points[i]
            p_prev = points[i - 1] if i > 0 else (points[-1] if closed else points[i])
            p_next = points[(i + 1) % n] if (i < n - 1 or closed) else points[i]
            tx = p_next[0] - p_prev[0]
            ty = p_next[1] - p_prev[1]
            tz = p_next[2] - p_prev[2]
            tlen = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
            tx, ty, tz = tx / tlen, ty / tlen, tz / tlen

            hx, hy, hz = (0.0, 0.0, 1.0) if abs(tz) < 0.9 else (0.0, 1.0, 0.0)
            ux = hy * tz - hz * ty
            uy = hz * tx - hx * tz
            uz = hx * ty - hy * tx
            ulen = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
            ux, uy, uz = ux / ulen, uy / ulen, uz / ulen
            vx = ty * uz - tz * uy
            vy = tz * ux - tx * uz
            vz = tx * uy - ty * ux

            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                ca, sa = math.cos(ang), math.sin(ang)
                px = p[0] + radius * (ca * ux + sa * vx)
                py = p[1] + radius * (ca * uy + sa * vy)
                pz = p[2] + radius * (ca * uz + sa * vz)
                ring.append(self.add_vert(px, py, pz, s / float(sides), i / float(max(1, n - 1))))
            rings.append(ring)

        seg_count = n if closed else n - 1
        for i in range(seg_count):
            ni = (i + 1) % n
            for s in range(sides):
                ns = (s + 1) % sides
                self.add_quad(mat_name, rings[i][s], rings[ni][s], rings[ni][ns], rings[i][ns])

    def write(self, path):
        lines = [f"# {self.header}", ""]
        for x, y, z in self.verts:
            lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")
        lines.append("")
        for u, v in self.uvs:
            lines.append(f"vt {u:.5f} {v:.5f}")
        lines.append("")
        for mat_name, tris in self.groups:
            lines.append(f"usemtl {mat_name}")
            for a, b, c in tris:
                lines.append(f"f {a}/{a} {b}/{b} {c}/{c}")
            lines.append("")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return len(self.verts), sum(len(t) for _, t in self.groups)


def add_sculpted_wolf_ear(builder, side, height=0.062, width=0.032, depth=0.024, tilt_deg=22.0, offset_x=0.052):
    """
    Build a sculpted pointed wolf ear on left (side=-1) or right (side=+1).
    Outer shell uses `ear_outer`, concave front pocket uses `ear_inner`.
    """
    tilt = math.radians(tilt_deg * side)
    ct, st = math.cos(tilt), math.sin(tilt)

    def xform(lx, ly, lz):
        # Rotate around Z by tilt, then translate to side offset
        rx = lx * ct + ly * st
        ry = -lx * st + ly * ct
        return (rx + side * offset_x, ry, lz)

    rings_outer = []
    rings_inner = []
    levels = 6
    segs = 10

    for lv in range(levels):
        t = lv / float(levels - 1)  # 0=base, 1=tip
        # Taper smoothly toward a wolf-ear point
        scale_w = (1.0 - t ** 1.35)
        scale_d = (1.0 - t ** 1.25)
        y = t * height
        # Slight forward curve near tip
        z_curve = 0.006 * math.sin(t * math.pi)

        ring_o = []
        ring_i = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            # Front is +Z (sin(ang) > 0), back is -Z
            lx = math.cos(ang) * width * 0.5 * scale_w
            lz_raw = math.sin(ang) * depth * 0.5 * scale_d
            # Flatten front slightly for outer shell
            lz = lz_raw * (0.45 if lz_raw > 0 else 1.0) + z_curve
            px, py, pz = xform(lx, y, lz)
            ring_o.append(builder.add_vert(px, py, pz, (s / float(segs)) * 0.48, t))

            # Concave inner ear patch (front face inset)
            if 0.12 <= t <= 0.85:
                in_lx = math.cos(ang) * width * 0.30 * scale_w
                in_lz = (0.004 + max(0.0, math.sin(ang)) * 0.004) * scale_d + z_curve
                ix, iy, iz = xform(in_lx, y, in_lz)
                ring_i.append(builder.add_vert(ix, iy, iz, 0.55 + (s / float(segs)) * 0.4, t))
        rings_outer.append(ring_o)
        if ring_i:
            rings_inner.append(ring_i)

    # Connect outer rings
    for lv in range(levels - 1):
        for s in range(segs):
            ns = (s + 1) % segs
            a = rings_outer[lv][s]
            b = rings_outer[lv][ns]
            c = rings_outer[lv + 1][ns]
            d = rings_outer[lv + 1][s]
            if side > 0:
                builder.add_quad("ear_outer", a, b, c, d)
            else:
                builder.add_quad("ear_outer", a, b, c, d)

    # Cap tip
    tip_pos = xform(0.0, height + 0.004, 0.002)
    tip_idx = builder.add_vert(*tip_pos, 0.25, 1.0)
    top_ring = rings_outer[-1]
    for s in range(segs):
        ns = (s + 1) % segs
        builder.add_tri("ear_outer", top_ring[s], top_ring[ns], tip_idx)

    # Connect inner ear front patch
    for lv in range(len(rings_inner) - 1):
        for s in range(segs // 2):
            ns = (s + 1) % segs
            builder.add_quad(
                "ear_inner",
                rings_inner[lv][s],
                rings_inner[lv][ns],
                rings_inner[lv + 1][ns],
                rings_inner[lv + 1][s],
            )

    return xform


def generate_wolf_ears_g1():
    b = ObjBuilder("Clawdeen Wolf G1 Pierced Wolf Ears with Dual Gold Hoops (Head-local Unity space)")
    for side in (-1, 1):
        xform = add_sculpted_wolf_ear(b, side, height=0.064, width=0.032, depth=0.024, tilt_deg=20.0, offset_x=0.052)
        # Dual chunky gold hoops on outer edge of each ear (signature G1 look)
        for h_t, r_maj in ((0.30, 0.0065), (0.48, 0.0058)):
            edge_x = side * 0.014 * (1.0 - h_t * 0.65)
            center = xform(edge_x, h_t * 0.064, 0.002)
            b.add_torus("gold_hoop", center, (0.0, 0.2, 1.0), r_maj, 0.0018, seg_u=14, seg_v=8)
    return b.write(os.path.join(ASSETS_ROOT, "Meshes", "wolf_ears_g1.obj"))


def generate_wolf_ears_g3():
    b = ObjBuilder("Clawdeen Wolf G3 Wolf Ears with Crescent Gold Piercings (Head-local Unity space)")
    for side in (-1, 1):
        xform = add_sculpted_wolf_ear(b, side, height=0.068, width=0.035, depth=0.026, tilt_deg=24.0, offset_x=0.054)
        # Gold ring + stud on outer edge (G3 modern reboot look)
        edge_x = side * 0.015 * 0.72
        center1 = xform(edge_x, 0.022, 0.003)
        b.add_torus("gold_hoop", center1, (0.0, 0.15, 1.0), 0.0055, 0.0016, seg_u=14, seg_v=8)
        center2 = xform(side * 0.011, 0.036, 0.004)
        b.add_torus("gold_hoop", center2, (0.2, 0.0, 1.0), 0.0040, 0.0015, seg_u=12, seg_v=6)
    return b.write(os.path.join(ASSETS_ROOT, "Meshes", "wolf_ears_g3.obj"))


def generate_glasses_g3():
    b = ObjBuilder("Clawdeen Wolf G3 Oversized Geometric Gold Glasses (Head-local Unity space)")
    # Left and right oversized geometric hexagonal/octagonal rims
    rim_r_x = 0.025
    rim_r_y = 0.022
    eye_sep = 0.031
    frame_rad = 0.0020

    for side in (-1, 1):
        cx = side * eye_sep
        rim_pts = []
        # 8-sided geometric frame
        for i in range(8):
            ang = math.radians(22.5 + i * 45.0)
            px = cx + math.cos(ang) * rim_r_x
            py = math.sin(ang) * rim_r_y
            pz = 0.0
            rim_pts.append((px, py, pz))
        b.add_tube_path("gold_frame", rim_pts, radius=frame_rad, sides=8, closed=True)

        # Subtle lens fan
        center_idx = b.add_vert(cx, 0.0, -0.0005, 0.5, 0.5)
        lens_ring = []
        for px, py, _ in rim_pts:
            lens_ring.append(b.add_vert(px * 0.94 + cx * 0.06, py * 0.94, -0.0005, 0.5, 0.5))
        for i in range(8):
            ni = (i + 1) % 8
            b.add_tri("lens", center_idx, lens_ring[i], lens_ring[ni])

        # Temple arm extending backward (-Z) toward ears
        outer_x = cx + side * rim_r_x * 0.92
        arm_pts = [
            (outer_x, 0.005, 0.0),
            (outer_x + side * 0.006, 0.005, -0.025),
            (outer_x + side * 0.008, 0.004, -0.068),
            (outer_x + side * 0.007, -0.008, -0.088),
        ]
        b.add_tube_path("gold_frame", arm_pts, radius=0.0017, sides=6, closed=False)

    # Nose bridge connecting left & right rims
    bridge_pts = [
        (-eye_sep + rim_r_x * 0.92, 0.004, 0.0),
        (0.0, 0.008, 0.003),
        (eye_sep - rim_r_x * 0.92, 0.004, 0.0),
    ]
    b.add_tube_path("gold_frame", bridge_pts, radius=0.0018, sides=6, closed=False)

    return b.write(os.path.join(ASSETS_ROOT, "Meshes", "glasses_g3.obj"))


def main():
    ensure_dirs()
    for mode in ("G1", "G3"):
        generate_face(mode)
        generate_skin(mode)
        generate_uniform(mode)
        generate_hair(mode)
        generate_ears_tex(mode)
        generate_glasses_tex(mode)
        print(f"[OK] Generated 6 prototype 1024x1024 PNG textures for {mode}")

    stats = {
        "wolf_ears_g1.obj": generate_wolf_ears_g1(),
        "wolf_ears_g3.obj": generate_wolf_ears_g3(),
        "glasses_g3.obj": generate_glasses_g3(),
    }
    for name, (v_cnt, f_cnt) in stats.items():
        print(f"[OK] Generated {name}: {v_cnt} vertices, {f_cnt} triangles")


if __name__ == "__main__":
    main()
