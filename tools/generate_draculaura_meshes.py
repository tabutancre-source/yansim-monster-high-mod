#!/usr/bin/env python3
"""
High-Detail Sculpted 3D Wavefront .obj Accessory Generator for Draculaura (G1 + G3).

Generates clean, outward-wound (Unity left-handed front-face), smooth vertex-normal (`vn`)
Wavefront .obj meshes in Unity Head-local coordinate space (+X left/right, +Y up, +Z forward, meters):
  - draculaura_headband_g1.obj : Sculpted gothic lace headband + twin bat-wing hair bows (black + hot-pink)
  - draculaura_hat_g3.obj      : Iconic G3 mini gothic witch/vampire beret-hat with pink ribbon & bat emblem
  - heart_glasses_g3.obj       : Iconic pink heart-shaped sunglasses with double-sided translucent pink lenses

Zero external dependencies beyond Python stdlib.
"""

import math
import os

MESHES_DIR = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets/Meshes"


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_norm(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-12:
        return (0.0, 1.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


class ObjBuilder:
    def __init__(self, header_comment):
        self.header = header_comment
        self.verts = []
        self.uvs = []
        self.tris = []  # (mat_name, a, b, c) with 1-based vertex indices

    def add_vert(self, x, y, z, u=0.5, v=0.5):
        self.verts.append((x, y, z))
        self.uvs.append((u, v))
        return len(self.verts)

    def add_tri(self, mat_name, a, b, c, outward_hint=None):
        """
        Adds a triangle (1-based indices). If outward_hint is provided, flips winding
        so algebraic cross(b-a, c-a) aligns with outward_hint (Unity left-handed front-face).
        """
        if outward_hint is not None:
            va = self.verts[a - 1]
            vb = self.verts[b - 1]
            vc = self.verts[c - 1]
            n = v_cross(v_sub(vb, va), v_sub(vc, va))
            if v_dot(n, outward_hint) < 0.0:
                b, c = c, b
        self.tris.append((mat_name, a, b, c))

    def add_quad(self, mat_name, a, b, c, d, outward_hint=None):
        self.add_tri(mat_name, a, b, c, outward_hint)
        self.add_tri(mat_name, a, c, d, outward_hint)

    def add_sphere(self, mat_name, center, radius, lat_segs=8, lon_segs=12, u_range=(0.05, 0.45), v_range=(0.05, 0.95), scale=(1.0, 1.0, 1.0)):
        cx, cy, cz = center
        sx, sy, sz = scale
        u0, u1 = u_range
        v0, v1 = v_range
        top = self.add_vert(cx, cy + radius * sy, cz, (u0 + u1) * 0.5, v1)
        bot = self.add_vert(cx, cy - radius * sy, cz, (u0 + u1) * 0.5, v0)
        rings = []
        for la in range(1, lat_segs):
            phi = math.pi * la / lat_segs
            y = cy + radius * sy * math.cos(phi)
            r = radius * math.sin(phi)
            v_tex = v1 - (la / float(lat_segs)) * (v1 - v0)
            ring = []
            for lo in range(lon_segs):
                th = 2.0 * math.pi * lo / lon_segs
                x = cx + r * sx * math.cos(th)
                z = cz + r * sz * math.sin(th)
                u_tex = u0 + (lo / float(lon_segs)) * (u1 - u0)
                ring.append(self.add_vert(x, y, z, u_tex, v_tex))
            rings.append(ring)

        for lo in range(lon_segs):
            nlo = (lo + 1) % lon_segs
            a, b = rings[0][lo], rings[0][nlo]
            self.add_tri(mat_name, top, a, b, outward_hint=v_sub(self.verts[a - 1], center))
            a2, b2 = rings[-1][lo], rings[-1][nlo]
            self.add_tri(mat_name, bot, b2, a2, outward_hint=v_sub(self.verts[a2 - 1], center))

        for la in range(len(rings) - 1):
            for lo in range(lon_segs):
                nlo = (lo + 1) % lon_segs
                a, b, c, d = rings[la][lo], rings[la][nlo], rings[la + 1][nlo], rings[la + 1][lo]
                self.add_quad(mat_name, a, b, c, d, outward_hint=v_sub(self.verts[a - 1], center))

    def add_tube_path(self, mat_name, points, radius, sides=10, closed=False, u_range=(0.05, 0.45), v_range=(0.05, 0.95)):
        rings = []
        n = len(points)
        u0, u1 = u_range
        v0, v1 = v_range
        for i in range(n):
            p = points[i]
            p_prev = points[i - 1] if i > 0 else (points[-1] if closed else points[i])
            p_next = points[(i + 1) % n] if (i < n - 1 or closed) else points[i]
            tx, ty, tz = v_norm(v_sub(p_next, p_prev))

            hx, hy, hz = (0.0, 0.0, 1.0) if abs(tz) < 0.9 else (0.0, 1.0, 0.0)
            ux, uy, uz = v_norm(v_cross((hx, hy, hz), (tx, ty, tz)))
            vx, vy, vz = v_cross((tx, ty, tz), (ux, uy, uz))

            r_here = radius[i] if isinstance(radius, (list, tuple)) else radius
            v_tex = v0 + (i / float(max(1, n - 1))) * (v1 - v0)
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                ca, sa = math.cos(ang), math.sin(ang)
                px = p[0] + r_here * (ca * ux + sa * vx)
                py = p[1] + r_here * (ca * uy + sa * vy)
                pz = p[2] + r_here * (ca * uz + sa * vz)
                u_tex = u0 + (s / float(sides)) * (u1 - u0)
                ring.append(self.add_vert(px, py, pz, u_tex, v_tex))
            rings.append(ring)

        seg_count = n if closed else n - 1
        for i in range(seg_count):
            ni = (i + 1) % n
            p_mid = points[i]
            for s in range(sides):
                ns = (s + 1) % sides
                a, b, c, d = rings[i][s], rings[ni][s], rings[ni][ns], rings[i][ns]
                self.add_quad(mat_name, a, b, c, d, outward_hint=v_sub(self.verts[a - 1], p_mid))

        if not closed:
            for idx, flip in ((0, -1.0), (n - 1, 1.0)):
                p = points[idx]
                t = v_norm(v_sub(points[1], points[0]) if idx == 0 else v_sub(points[-1], points[-2]))
                hint = (t[0] * flip, t[1] * flip, t[2] * flip)
                cap = self.add_vert(p[0], p[1], p[2], (u0 + u1) * 0.5, (v0 + v1) * 0.5)
                for s in range(sides):
                    ns = (s + 1) % sides
                    self.add_tri(mat_name, cap, rings[idx][s], rings[idx][ns], outward_hint=hint)

    def add_extruded_polygon(self, mat_name, poly_2d, half_thick, xform, u_range=(0.05, 0.45), v_range=(0.05, 0.95)):
        """
        Creates a clean watertight 3D beveled slab from a 2D polygon [(x, y), ...]
        extruded along local Z in [-half_thick, +half_thick] and transformed via xform(lx, ly, lz).
        """
        n = len(poly_2d)
        u0, u1 = u_range
        v0, v1 = v_range
        cx = sum(p[0] for p in poly_2d) / n
        cy = sum(p[1] for p in poly_2d) / n
        min_x = min(p[0] for p in poly_2d)
        max_x = max(p[0] for p in poly_2d)
        min_y = min(p[1] for p in poly_2d)
        max_y = max(p[1] for p in poly_2d)
        dx = max(1e-5, max_x - min_x)
        dy = max(1e-5, max_y - min_y)

        front_dir = v_norm(v_sub(xform(cx, cy, 1.0), xform(cx, cy, 0.0)))
        back_dir = v_scale(front_dir, -1.0)
        center_world = xform(cx, cy, 0.0)

        f_center = self.add_vert(*xform(cx, cy, half_thick * 1.15), (u0 + u1) * 0.5, (v0 + v1) * 0.5)
        b_center = self.add_vert(*xform(cx, cy, -half_thick * 1.15), (u0 + u1) * 0.5, (v0 + v1) * 0.5)

        f_ring = []
        b_ring = []
        for px, py in poly_2d:
            ut = u0 + ((px - min_x) / dx) * (u1 - u0)
            vt = v0 + ((py - min_y) / dy) * (v1 - v0)
            f_ring.append(self.add_vert(*xform(px, py, half_thick), ut, vt))
            b_ring.append(self.add_vert(*xform(px, py, -half_thick), ut, vt))

        for i in range(n):
            ni = (i + 1) % n
            self.add_tri(mat_name, f_center, f_ring[i], f_ring[ni], outward_hint=front_dir)
            self.add_tri(mat_name, b_center, b_ring[i], b_ring[ni], outward_hint=back_dir)
            edge_mid = v_scale(v_add(self.verts[f_ring[i] - 1], self.verts[f_ring[ni] - 1]), 0.5)
            side_hint = v_sub(edge_mid, center_world)
            self.add_quad(mat_name, f_ring[i], f_ring[ni], b_ring[ni], b_ring[i], outward_hint=side_hint)

    def write(self, path):
        accum = [(0.0, 0.0, 0.0)] * len(self.verts)
        for _, a, b, c in self.tris:
            va = self.verts[a - 1]
            vb = self.verts[b - 1]
            vc = self.verts[c - 1]
            fn = v_cross(v_sub(vb, va), v_sub(vc, va))
            for idx in (a - 1, b - 1, c - 1):
                accum[idx] = v_add(accum[idx], fn)

        normals = [v_norm(n) for n in accum]

        by_mat = {}
        mat_order = []
        for mat_name, a, b, c in self.tris:
            if mat_name not in by_mat:
                by_mat[mat_name] = []
                mat_order.append(mat_name)
            by_mat[mat_name].append((a, b, c))

        lines = [f"# {self.header}", ""]
        for x, y, z in self.verts:
            lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")
        lines.append("")
        for u, v in self.uvs:
            lines.append(f"vt {u:.5f} {v:.5f}")
        lines.append("")
        for nx, ny, nz in normals:
            lines.append(f"vn {nx:.5f} {ny:.5f} {nz:.5f}")
        lines.append("")

        for mat_name in mat_order:
            lines.append(f"usemtl {mat_name}")
            for a, b, c in by_mat[mat_name]:
                lines.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")
            lines.append("")

        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        bbox = ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))
        return len(self.verts), len(self.tris), bbox


def generate_draculaura_headband_g1():
    """
    Sculpted gothic lace headband with twin bat-wing hair bows (black + hot-pink accents)
    in Head-local space (HeadbandPosition default: 0.000, 0.108, 0.004).
    """
    b = ObjBuilder("Draculaura G1 Gothic Lace Headband + Twin Bat-Wing Hair Bows (Unity Head-local)")

    # 1. Main curved headband arch hugging the upper crown
    arch_segs = 28
    arch_r_x = 0.082
    arch_r_y = 0.072
    arch_pts = []
    lace_pts = []
    pink_piping_pts = []
    for i in range(arch_segs + 1):
        # Sweep from -78 deg to +78 deg around top crown
        ang = math.radians(-78.0 + 156.0 * i / arch_segs)
        px = math.sin(ang) * arch_r_x
        py = (math.cos(ang) - 0.72) * arch_r_y
        pz = 0.004 * math.cos(ang)
        arch_pts.append((px, py, pz))

        # Scalloped lace crest rising slightly above headband
        scallop = 0.0045 + 0.0022 * abs(math.sin(i * math.pi * 0.5))
        lace_pts.append((px * 1.03, py + scallop * math.cos(ang), pz + 0.003))
        pink_piping_pts.append((px * 1.01, py + 0.0022 * math.cos(ang), pz + 0.0045))

    b.add_tube_path("headband_black", arch_pts, radius=0.0052, sides=10, closed=False, u_range=(0.05, 0.45))
    b.add_tube_path("headband_black", lace_pts, radius=0.0028, sides=8, closed=False, u_range=(0.05, 0.45))
    b.add_tube_path("pink_ribbon", pink_piping_pts, radius=0.0018, sides=8, closed=False, u_range=(0.55, 0.95))

    # 2. Twin gothic bat-wing hair bows on left (-1) and right (+1) upper sides of headband
    # Bat wing 2D silhouette (extends along +X from bow knot)
    wing_2d = [
        (0.000, 0.005),
        (0.011, 0.014),
        (0.024, 0.019),
        (0.036, 0.015),
        (0.031, 0.004),
        (0.025, 0.007),
        (0.021, -0.004),
        (0.014, 0.001),
        (0.010, -0.008),
        (0.000, -0.005),
    ]
    inner_pink_2d = [
        (0.004, 0.003),
        (0.014, 0.010),
        (0.024, 0.011),
        (0.021, 0.003),
        (0.014, 0.000),
        (0.004, -0.003),
    ]

    for side in (-1, 1):
        # Anchor point on upper-side of headband arch
        ang = math.radians(side * 42.0)
        bx = math.sin(ang) * (arch_r_x + 0.005)
        by = (math.cos(ang) - 0.72) * arch_r_y + 0.010
        bz = 0.011

        tilt = math.radians(-side * 24.0)
        ct, st = math.cos(tilt), math.sin(tilt)
        yaw = math.radians(-side * 16.0)
        cy, sy = math.cos(yaw), math.sin(yaw)

        def bow_xform(lx, ly, lz, _bx=bx, _by=by, _bz=bz, _ct=ct, _st=st, _cy=cy, _sy=sy):
            # Rotate around Z (tilt) then Y (slight wrap around head)
            rx = lx * _ct - ly * _st
            ry = lx * _st + ly * _ct
            wx = rx * _cy + lz * _sy
            wz = -rx * _sy + lz * _cy
            return (_bx + wx, _by + ry, _bz + wz)

        # Left and right bat-wing loops of each bow
        for w_dir in (-1, 1):
            poly = [(p[0] * w_dir, p[1]) for p in wing_2d]
            if w_dir < 0:
                poly.reverse()
            b.add_extruded_polygon("bat_wing", poly, half_thick=0.0024, xform=bow_xform, u_range=(0.05, 0.45))

            pink_poly = [(p[0] * w_dir, p[1]) for p in inner_pink_2d]
            if w_dir < 0:
                pink_poly.reverse()
            b.add_extruded_polygon(
                "pink_ribbon",
                pink_poly,
                half_thick=0.0029,
                xform=bow_xform,
                u_range=(0.55, 0.95),
            )

        # Hot-pink sculpted bow center knot
        b.add_sphere(
            "pink_ribbon",
            bow_xform(0.0, 0.001, 0.001),
            radius=0.0068,
            lat_segs=8,
            lon_segs=12,
            u_range=(0.55, 0.95),
            scale=(1.05, 1.15, 0.85),
        )

        # Twin flowing hot-pink ribbon tails hanging down from each bow knot
        for t_dir in (-1, 1):
            tail_pts = [
                bow_xform(t_dir * 0.002, -0.004, 0.000),
                bow_xform(t_dir * 0.007, -0.015, 0.002),
                bow_xform(t_dir * 0.011, -0.026, -0.001),
            ]
            b.add_tube_path("pink_ribbon", tail_pts, radius=[0.0024, 0.0020, 0.0013], sides=8, closed=False, u_range=(0.55, 0.95))

    return b.write(os.path.join(MESHES_DIR, "draculaura_headband_g1.obj"))


def generate_draculaura_hat_g3():
    """
    Iconic G3 mini gothic witch/vampire beret-hat (black velvet with pink satin ribbon & bat emblem)
    in Head-local space (HatPosition default: 0.018, 0.128, -0.004; HatRotation: -6, 0, -14).
    """
    b = ObjBuilder("Draculaura G3 Mini Gothic Witch/Vampire Beret-Hat + Pink Ribbon & Bat Emblem (Unity Head-local)")

    # 1. Sculpted gothic beret/witch hat shell (brim + puffy crown + bent witch peak)
    # Profile parameterized from outer brim underside -> brim edge -> brim top -> crown bulge -> curved peak
    # Each entry: (radius, y, z_offset, x_offset)
    profile = [
        (0.036, -0.002, 0.000, 0.000),  # inner underside rim
        (0.068, -0.005, 0.000, 0.000),  # outer brim underside
        (0.072, -0.001, 0.000, 0.000),  # outer brim edge
        (0.066, 0.003, 0.000, 0.000),   # outer brim top
        (0.044, 0.007, 0.000, 0.000),   # crown base (hatband sits here)
        (0.048, 0.019, -0.001, 0.001),  # beret crown soft bulge
        (0.044, 0.031, -0.004, 0.003),  # upper beret curve
        (0.030, 0.043, -0.008, 0.006),  # tapering gothic witch cone
        (0.016, 0.054, -0.014, 0.010),  # bent tip mid
        (0.006, 0.062, -0.020, 0.014),  # bent tip near-end
    ]

    segs = 28
    rings = []
    ring_centers = []
    for lv, (rad, py, pz_off, px_off) in enumerate(profile):
        ring_centers.append((px_off, py, pz_off))
        ring = []
        v_tex = 0.05 + (lv / float(len(profile) - 1)) * 0.90
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            # Subtle gothic scallop wave on outer brim (levels 1..3)
            wave_y = 0.0032 * math.cos(3.0 * ang) if lv in (1, 2, 3) else 0.0
            px = px_off + math.cos(ang) * rad
            pz = pz_off + math.sin(ang) * rad
            u_tex = 0.05 + (s / float(segs)) * 0.40
            ring.append(b.add_vert(px, py + wave_y, pz, u_tex, v_tex))
        rings.append(ring)

    # Connect profile rings with clean outward winding
    for lv in range(len(profile) - 1):
        c_mid = ring_centers[lv]
        for s in range(segs):
            ns = (s + 1) % segs
            a, bb, c, d = rings[lv][s], rings[lv][ns], rings[lv + 1][ns], rings[lv + 1][s]
            # Underside brim (lv == 0) faces downward (-Y); rest faces outward from axis
            if lv == 0:
                hint = (0.0, -1.0, 0.0)
            elif lv == 2:
                hint = (0.0, 1.0, 0.0)
            else:
                hint = v_sub(b.verts[a - 1], c_mid)
            b.add_quad("hat_black", a, bb, c, d, outward_hint=hint)

    # Cap the bent gothic peak
    tip_pos = (0.017, 0.065, -0.024)
    tip_v = b.add_vert(*tip_pos, 0.25, 0.96)
    for s in range(segs):
        ns = (s + 1) % segs
        b.add_tri("hat_black", rings[-1][s], rings[-1][ns], tip_v, outward_hint=(0.2, 0.8, -0.4))

    # Cap inner underside opening so no hollow gap is visible from below
    bot_c = b.add_vert(0.0, -0.002, 0.0, 0.25, 0.05)
    for s in range(segs):
        ns = (s + 1) % segs
        b.add_tri("hat_black", bot_c, rings[0][s], rings[0][ns], outward_hint=(0.0, -1.0, 0.0))

    # 2. Hot-pink satin hatband wrapping around crown base
    band_pts = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        band_pts.append((math.cos(ang) * 0.0468, 0.0115, math.sin(ang) * 0.0468))
    b.add_tube_path("pink_ribbon", band_pts, radius=0.0038, sides=10, closed=True, u_range=(0.55, 0.95))

    # Pink satin accent bow on the side of the hatband
    for side in (-1, 1):
        loop_pts = [
            (0.047, 0.012, 0.000),
            (0.055, 0.017, side * 0.009),
            (0.057, 0.012, side * 0.015),
            (0.054, 0.007, side * 0.008),
            (0.047, 0.012, 0.000),
        ]
        b.add_tube_path("pink_ribbon", loop_pts, radius=0.0026, sides=8, closed=False, u_range=(0.55, 0.95))

    # 3. Sculpted 3D gothic bat emblem on the front (+Z) of the pink hatband
    bat_2d = [
        (0.000, 0.0045),
        (0.0025, 0.0075),
        (0.0042, 0.0030),
        (0.0110, 0.0068),
        (0.0180, 0.0018),
        (0.0135, -0.0048),
        (0.0082, -0.0022),
        (0.0040, -0.0055),
        (0.000, -0.0028),
        (-0.0040, -0.0055),
        (-0.0082, -0.0022),
        (-0.0135, -0.0048),
        (-0.0180, 0.0018),
        (-0.0110, 0.0068),
        (-0.0042, 0.0030),
        (-0.0025, 0.0075),
    ]

    def emblem_xform(lx, ly, lz):
        # Wrap slightly around front of hatband (z ~ +0.0505)
        curve_z = -0.0035 * ((lx / 0.018) ** 2)
        return (lx, 0.0135 + ly, 0.0505 + curve_z + lz)

    # Map emblem UVs to bottom-right silver-pink metallic patch in accessory_tex.png (u in [0.76,0.98], v in [0.02,0.22])
    b.add_extruded_polygon("bat_emblem", bat_2d, half_thick=0.0018, xform=emblem_xform, u_range=(0.76, 0.98), v_range=(0.02, 0.22))

    return b.write(os.path.join(MESHES_DIR, "draculaura_hat_g3.obj"))


def generate_heart_glasses_g3():
    """
    Iconic Draculaura G3 pink heart-shaped sunglasses with sculpted frames,
    bridge, nose pads, ear-hook arms, and double-sided translucent pink `lens_pink` submesh.
    Matches Clawdeen's G3 glasses scale & placement on Head.
    """
    b = ObjBuilder("Draculaura G3 Pink Heart-Shaped Sunglasses + Double-Sided Translucent Pink Lenses (Unity Head-local)")

    eye_sep = 0.0325
    heart_scale_x = 0.0255
    heart_scale_y = 0.0240
    frame_rad = 0.0022
    heart_segs = 24

    for side in (-1, 1):
        cx = side * eye_sep
        rim_pts = []
        for i in range(heart_segs):
            t = 2.0 * math.pi * i / heart_segs
            # Classic parametric heart curve normalized to [-1, +1]
            hx = (16.0 * (math.sin(t) ** 3)) / 16.0
            hy = (13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t)) / 15.0
            px = cx + hx * heart_scale_x
            py = hy * heart_scale_y + 0.0015
            # Gentle face wrap curve
            pz = -0.004 * ((px / 0.06) ** 2)
            rim_pts.append((px, py, pz))

        # Sculpted glossy pink heart frame
        b.add_tube_path("pink_frame", rim_pts, radius=frame_rad, sides=10, closed=True, u_range=(0.1, 0.9), v_range=(0.05, 0.95))

        # Double-sided translucent pink lens fan (visible from front +Z and back -Z)
        c_front = b.add_vert(cx, 0.0005, -0.0010, 0.5, 0.5)
        c_back = b.add_vert(cx, 0.0005, -0.0016, 0.5, 0.5)
        ring_f = []
        ring_b = []
        for px, py, pz in rim_pts:
            lx = px * 0.92 + cx * 0.08
            ly = py * 0.92
            ring_f.append(b.add_vert(lx, ly, pz - 0.0005, 0.5, 0.5))
            ring_b.append(b.add_vert(lx, ly, pz - 0.0012, 0.5, 0.5))

        for i in range(heart_segs):
            ni = (i + 1) % heart_segs
            b.add_tri("lens_pink", c_front, ring_f[i], ring_f[ni], outward_hint=(0.0, 0.0, 1.0))
            b.add_tri("lens_pink", c_back, ring_b[i], ring_b[ni], outward_hint=(0.0, 0.0, -1.0))

        # Sculpted temple hinge + curved ear-hook arm extending backward (-Z)
        outer_x = cx + side * heart_scale_x * 0.94
        arm_pts = [
            (outer_x, 0.007, -0.003),
            (outer_x + side * 0.006, 0.007, -0.012),
            (outer_x + side * 0.009, 0.006, -0.042),
            (outer_x + side * 0.009, 0.004, -0.074),
            (outer_x + side * 0.008, -0.002, -0.088),
            (outer_x + side * 0.007, -0.012, -0.095),
        ]
        b.add_tube_path("pink_frame", arm_pts, radius=0.0018, sides=8, closed=False, u_range=(0.1, 0.9))

        # Delicate nose pad
        b.add_sphere("pink_frame", (side * 0.0085, -0.001, -0.005), 0.0023, lat_segs=6, lon_segs=8, u_range=(0.1, 0.9))

    # Sculpted arched nose bridge connecting left & right heart rims
    bridge_pts = [
        (-eye_sep + heart_scale_x * 0.88, 0.005, -0.001),
        (-0.004, 0.009, 0.002),
        (0.0, 0.010, 0.003),
        (0.004, 0.009, 0.002),
        (eye_sep - heart_scale_x * 0.88, 0.005, -0.001),
    ]
    b.add_tube_path("pink_frame", bridge_pts, radius=0.0019, sides=8, closed=False, u_range=(0.1, 0.9))

    return b.write(os.path.join(MESHES_DIR, "heart_glasses_g3.obj"))


def main():
    os.makedirs(MESHES_DIR, exist_ok=True)
    for name, fn in (
        ("draculaura_headband_g1.obj", generate_draculaura_headband_g1),
        ("draculaura_hat_g3.obj", generate_draculaura_hat_g3),
        ("heart_glasses_g3.obj", generate_heart_glasses_g3),
    ):
        v_cnt, f_cnt, bbox = fn()
        dx = bbox[0][1] - bbox[0][0]
        dy = bbox[1][1] - bbox[1][0]
        dz = bbox[2][1] - bbox[2][0]
        print(
            f"[OK] {name:28s}: {v_cnt:5d} verts, {f_cnt:5d} tris | "
            f"bbox size=({dx:.4f}, {dy:.4f}, {dz:.4f})m | "
            f"X[{bbox[0][0]:.3f},{bbox[0][1]:.3f}] Y[{bbox[1][0]:.3f},{bbox[1][1]:.3f}] Z[{bbox[2][0]:.3f},{bbox[2][1]:.3f}]"
        )


if __name__ == "__main__":
    main()
