#!/usr/bin/env python3
"""
v2.0.0 Sculpted 3D Wavefront .obj Accessory Generator for Monster High Core 6 G1 Roster.

All meshes are authored in Unity bone-local coordinates (+X right/left, +Y up, +Z forward, meters),
calibrated directly against Yandere Simulator's serialized `SailorUniform` (Submesh[2] head/neck)
and `BD_Ayano_Hair` geometry:
  1. clawdeen/wolf_ears.obj          (Head) — Sleek upright anime wolf ears + delicate gold hoops
  2. draculaura/draculaura_headband.obj (Head) — Crown-hugging headband + scalloped gothic bat wings
  3. frankie/frankie_bolts.obj       (Neck) — Twin metallic silver hex-head neck bolts + flange washers
  4. cleo/cleo_diadem.obj            (Head) — Golden Egyptian Uraeus cobra diadem + turquoise gem
  5. lagoona/lagoona_fins.obj        (Head) — Aquatic rayed side ear fins (translucent web) + coral hibiscus
  6. ghoulia/ghoulia_glasses.obj     (Head) — Iconic white pointed cat-eye glasses + crystal-clear lenses

Zero external dependencies beyond Python stdlib.
"""

import math
import os

CHARACTERS_ROOT = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Characters"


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
        self.tris = []  # (mat_name, a, b, c) 1-based

    def add_vert(self, x, y, z, u=0.5, v=0.5):
        self.verts.append((x, y, z))
        self.uvs.append((u, v))
        return len(self.verts)

    def add_tri(self, mat_name, a, b, c, outward_hint=None):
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

    def add_torus(self, mat_name, center, axis, major_r, minor_r, seg_u=18, seg_v=10, uv_box=(0.0, 0.0, 1.0, 1.0)):
        ax, ay, az = v_norm(axis)
        hx, hy, hz = (0.0, 1.0, 0.0) if abs(ay) < 0.9 else (1.0, 0.0, 0.0)
        ux, uy, uz = v_norm(v_cross((hx, hy, hz), (ax, ay, az)))
        vx, vy, vz = v_cross((ax, ay, az), (ux, uy, uz))

        cx, cy, cz = center
        u0, v0, uw, vh = uv_box
        grid = []
        ring_centers = []
        for i in range(seg_u):
            theta = 2.0 * math.pi * i / seg_u
            ct, st = math.cos(theta), math.sin(theta)
            rcx = cx + major_r * (ct * ux + st * vx)
            rcy = cy + major_r * (ct * uy + st * vy)
            rcz = cz + major_r * (ct * uz + st * vz)
            ring_centers.append((rcx, rcy, rcz))

            ring = []
            for j in range(seg_v):
                phi = 2.0 * math.pi * j / seg_v
                cp, sp = math.cos(phi), math.sin(phi)
                px = rcx + minor_r * (cp * (ct * ux + st * vx) + sp * ax)
                py = rcy + minor_r * (cp * (ct * uy + st * vy) + sp * ay)
                pz = rcz + minor_r * (cp * (ct * uz + st * vz) + sp * az)
                uu = u0 + uw * (i / float(seg_u))
                vv = v0 + vh * (j / float(seg_v))
                ring.append(self.add_vert(px, py, pz, uu, vv))
            grid.append(ring)

        for i in range(seg_u):
            ni = (i + 1) % seg_u
            rc = ring_centers[i]
            for j in range(seg_v):
                nj = (j + 1) % seg_v
                a, b, c, d = grid[i][j], grid[ni][j], grid[ni][nj], grid[i][nj]
                hint = v_sub(self.verts[a - 1], rc)
                self.add_quad(mat_name, a, b, c, d, outward_hint=hint)

    def add_ellipsoid(self, mat_name, center, radii, lat_segs=8, lon_segs=12, uv_box=(0.0, 0.0, 1.0, 1.0)):
        cx, cy, cz = center
        rx, ry, rz = radii
        u0, v0, uw, vh = uv_box
        top = self.add_vert(cx, cy + ry, cz, u0 + uw * 0.5, v0 + vh)
        bot = self.add_vert(cx, cy - ry, cz, u0 + uw * 0.5, v0)
        rings = []
        for la in range(1, lat_segs):
            phi = math.pi * la / lat_segs
            y = cy + ry * math.cos(phi)
            sp = math.sin(phi)
            ring = []
            for lo in range(lon_segs):
                th = 2.0 * math.pi * lo / lon_segs
                x = cx + rx * sp * math.cos(th)
                z = cz + rz * sp * math.sin(th)
                uu = u0 + uw * (lo / float(lon_segs))
                vv = v0 + vh * (1.0 - la / float(lat_segs))
                ring.append(self.add_vert(x, y, z, uu, vv))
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

    def add_tube_path(self, mat_name, points, radius, sides=10, closed=False, uv_box=(0.0, 0.0, 1.0, 1.0), scale_z=1.0):
        rings = []
        n = len(points)
        u0, v0, uw, vh = uv_box
        for i in range(n):
            p = points[i]
            p_prev = points[i - 1] if i > 0 else (points[-1] if closed else points[i])
            p_next = points[(i + 1) % n] if (i < n - 1 or closed) else points[i]
            tx, ty, tz = v_norm(v_sub(p_next, p_prev))

            hx, hy, hz = (0.0, 0.0, 1.0) if abs(tz) < 0.88 else (0.0, 1.0, 0.0)
            ux, uy, uz = v_norm(v_cross((hx, hy, hz), (tx, ty, tz)))
            vx, vy, vz = v_cross((tx, ty, tz), (ux, uy, uz))

            r_here = radius[i] if isinstance(radius, (list, tuple)) else radius
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                ca, sa = math.cos(ang), math.sin(ang)
                px = p[0] + r_here * (ca * ux + sa * vx * scale_z)
                py = p[1] + r_here * (ca * uy + sa * vy * scale_z)
                pz = p[2] + r_here * (ca * uz + sa * vz * scale_z)
                uu = u0 + uw * (s / float(sides))
                vv = v0 + vh * (i / float(max(1, n - 1)))
                ring.append(self.add_vert(px, py, pz, uu, vv))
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
                cap = self.add_vert(p[0], p[1], p[2], u0 + uw * 0.5, v0 + vh * 0.5)
                for s in range(sides):
                    ns = (s + 1) % sides
                    self.add_tri(mat_name, cap, rings[idx][s], rings[idx][ns], outward_hint=hint)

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


# ==============================================================================
# 1. CLAWDEEN WOLF — Sleek Upright Anime Wolf Ears + Subtle Gold Hoops
#    Target: Head, localPosition=[0.0, 0.118, 0.010], localScale=[0.96, 0.96, 0.96]
#    Rooted at mesh_y=0.038 (Head.Y=0.154, nestled 2.6cm inside scalp/hairline!)
#    Emerges at Head.Y=0.180 and tapers upright to mesh_y=0.138 (Head.Y=0.250).
# ==============================================================================
def generate_clawdeen_ears():
    b = ObjBuilder("Clawdeen Wolf G1 — Sleek Upright Anime Wolf Ears + Subtle Gold Hoops")

    # UV layout in ears_tex.png:
    #   u in [0.02..0.46] = rich espresso-warm wolf fur
    #   u in [0.52..0.76] = dusty-rose inner ear concha
    #   u in [0.80..0.98] = brushed metallic gold for hoops
    base_y = 0.038
    ear_h = 0.100
    max_w = 0.029
    max_d = 0.023
    tilt_deg = 11.5   # Sleek upright anime wolf silhouette (not wide donkey flare!)
    yaw_deg = 12.0    # Natural forward-facing cup
    offset_x = 0.041  # Narrower X spread so ears grow naturally from top-sides of crown

    for side in (-1, 1):
        tilt = math.radians(tilt_deg * side)
        ct, st = math.cos(tilt), math.sin(tilt)
        yaw = math.radians(-yaw_deg * side)
        cy, sy = math.cos(yaw), math.sin(yaw)

        def xform(lx, ly, lz):
            yx = lx * cy + lz * sy
            yz = -lx * sy + lz * cy
            rx = yx * ct + ly * st
            ry = -yx * st + ly * ct
            return (rx + side * offset_x, base_y + ry, yz)

        levels = 12
        segs = 18
        rings = []
        axes = []

        for lv in range(levels):
            t = lv / float(levels - 1)
            # Slender upright canine profile: rooted stem -> graceful mid -> sharp pointed tip
            profile_w = (0.78 + 0.26 * math.sin(t * math.pi * 0.72)) * ((1.0 - t ** 1.48) ** 0.95)
            profile_w = max(0.05, profile_w)
            profile_d = max(0.06, (1.0 - t ** 1.35) * 0.92)
            ly = t * ear_h
            # Gentle natural forward anime curve near the tip
            z_curve = 0.0045 * math.sin(t * math.pi * 0.9) + 0.0040 * (t ** 2.1)
            axes.append(xform(0.0, ly, z_curve))

            ring = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                ca, sa = math.cos(ang), math.sin(ang)
                lx = ca * max_w * 0.5 * profile_w
                # Delicate anime fur tuft along outer lower-mid rim
                if ca * side > 0.58 and 0.28 <= t <= 0.72:
                    lx += side * 0.0018 * (math.sin((t - 0.28) / 0.44 * math.pi * 2.0) ** 2)

                lz_raw = sa * max_d * 0.5 * profile_d
                # Recessed flat/cupped front (+Z) vs sleek rounded back (-Z)
                lz = (lz_raw * 0.18 if sa > 0 else lz_raw * 1.18) + z_curve
                px, py, pz = xform(lx, ly, lz)
                u = 0.04 + (s / float(segs)) * 0.40
                ring.append(b.add_vert(px, py, pz, u, 1.0 - t))
            rings.append(ring)

        for lv in range(levels - 1):
            ax_pt = axes[lv]
            for s in range(segs):
                ns = (s + 1) % segs
                b.add_quad(
                    "ear_outer",
                    rings[lv][s],
                    rings[lv][ns],
                    rings[lv + 1][ns],
                    rings[lv + 1][s],
                    outward_hint=v_sub(b.verts[rings[lv][s] - 1], ax_pt),
                )

        # Crisp pointed wolf-ear tip
        tip_pt = xform(0.0, ear_h + 0.0055, 0.0055)
        tip_idx = b.add_vert(*tip_pt, 0.24, 0.02)
        for s in range(segs):
            ns = (s + 1) % segs
            hint = v_add(v_sub(b.verts[rings[-1][s] - 1], axes[-1]), (0.0, 0.015, 0.0))
            b.add_tri("ear_outer", rings[-1][s], rings[-1][ns], tip_idx, outward_hint=hint)

        # Recessed anatomical inner ear concha (`ear_inner`, u in 0.54..0.74)
        in_lv, in_col = 8, 7
        in_grid = []
        front_dir = v_sub(xform(0.0, 0.05, 1.0), xform(0.0, 0.05, 0.0))
        for lv in range(in_lv):
            t = 0.24 + 0.64 * (lv / float(in_lv - 1))
            pw = max(0.04, (1.0 - t ** 1.45))
            ly = t * ear_h
            z_curve = 0.0045 * math.sin(t * math.pi * 0.9) + 0.0040 * (t ** 2.1)
            row = []
            for c in range(in_col):
                uf = (c / float(in_col - 1)) * 2.0 - 1.0
                lx = uf * max_w * 0.29 * pw
                lz = (0.0026 - 0.0014 * (1.0 - uf * uf)) * (1.0 - 0.35 * t) + z_curve
                px, py, pz = xform(lx, ly, lz)
                u_tex = 0.54 + (c / float(in_col - 1)) * 0.20
                row.append(b.add_vert(px, py, pz, u_tex, 1.0 - t))
            in_grid.append(row)

        for lv in range(in_lv - 1):
            for c in range(in_col - 1):
                b.add_quad(
                    "ear_inner",
                    in_grid[lv][c],
                    in_grid[lv][c + 1],
                    in_grid[lv + 1][c + 1],
                    in_grid[lv + 1][c],
                    outward_hint=front_dir,
                )

        # Subtle, refined G1 gold hoops on upper-mid outer helix (clearly above hairline!)
        hoops = [(0.52, 0.0048, 0.0013), (0.68, 0.0042, 0.0012)]
        for h_t, r_maj, r_min in hoops:
            pw = (0.78 + 0.26 * math.sin(h_t * math.pi * 0.72)) * ((1.0 - h_t ** 1.48) ** 0.95)
            edge_x = side * (max_w * 0.5 * pw + 0.0008)
            zc = 0.0045 * math.sin(h_t * math.pi * 0.9) + 0.0040 * (h_t ** 2.1)
            c_hoop = xform(edge_x, h_t * ear_h, zc + 0.001)
            t_next = xform(edge_x * 0.92, (h_t + 0.05) * ear_h, zc + 0.001)
            axis = v_norm(v_sub(t_next, c_hoop))
            b.add_torus("gold_hoop", c_hoop, axis, r_maj, r_min, seg_u=16, seg_v=8, uv_box=(0.82, 0.15, 0.14, 0.70))

    return b.write(os.path.join(CHARACTERS_ROOT, "clawdeen", "wolf_ears.obj"))


# ==============================================================================
# 2. DRACULAURA — Refined Gothic Bat-Wing Hair Headband
#    Target: Head, localPosition=[0.0, 0.120, 0.008], localScale=[1.0, 1.0, 1.0]
#    Hugs hair crown (Head.Y=0.194 at X=0 -> mesh_y=0.076) and temples snugly!
# ==============================================================================
def generate_draculaura_headband():
    b = ObjBuilder("Draculaura G1 — Gothic Scalloped Bat-Wing Hair Headband")

    # UV layout in headband_tex.png:
    #   u in [0.04..0.46] = hot-pink satin headband & heart centerpiece
    #   u in [0.54..0.96] = matte obsidian-black bat wings & ribs

    # 1. Curved satin headband arch hugging Ayano's hair crown & side temples
    arch_pts = []
    arch_radii = []
    steps = 28
    for i in range(steps + 1):
        # Angle from -96 deg (left temple) to +96 deg (right temple)
        tn = (i / float(steps)) * 2.0 - 1.0  # -1..+1
        ang = math.radians(96.0 * tn)
        sa, ca = math.sin(ang), math.cos(ang)
        dome = max(0.0, 1.0 - tn * tn)
        # Snug anatomical crown width (0.091m) so zero air gap appears at upper temples!
        x = 0.091 * sa
        y = -0.024 + 0.100 * (dome ** 0.82)
        z = 0.010 * ca - 0.008 * (sa ** 2)
        arch_pts.append((x, y, z))
        arch_radii.append(0.0034 + 0.0018 * dome)

    b.add_tube_path("band_pink", arch_pts, arch_radii, sides=10, closed=False, uv_box=(0.06, 0.10, 0.38, 0.80), scale_z=1.9)

    # 2. Cute sculpted gothic heart centerpiece at top-center of headband
    heart_pts = []
    for i in range(24):
        t = 2.0 * math.pi * i / 24.0
        hx = 0.00090 * (16.0 * (math.sin(t) ** 3))
        hy = 0.082 + 0.00080 * (13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        heart_pts.append((hx, hy, 0.013))
    b.add_tube_path("band_pink", heart_pts, 0.0019, sides=8, closed=True, uv_box=(0.10, 0.20, 0.30, 0.60))

    # 3. Twin sculpted scalloped gothic bat wings rising from upper-side crown
    for side in (-1, 1):
        root = (side * 0.040, 0.061, 0.007)
        top_tip = (side * 0.090, 0.110, -0.002)
        mid_tip = (side * 0.100, 0.085, -0.005)
        low_tip = (side * 0.085, 0.062, -0.004)
        inner_low = (side * 0.052, 0.052, 0.005)

        # Leading top bone + 3 bat-wing finger struts
        lead_curve = [
            root,
            (side * 0.056, 0.090, 0.003),
            (side * 0.076, 0.108, 0.000),
            top_tip,
        ]
        b.add_tube_path("bat_wing", lead_curve, [0.0026, 0.0023, 0.0019, 0.0013], sides=8, uv_box=(0.58, 0.15, 0.34, 0.70))

        elbow = (side * 0.062, 0.094, 0.002)
        for tip_pt in (mid_tip, low_tip):
            mid_s = ((elbow[0] + tip_pt[0]) * 0.5, (elbow[1] + tip_pt[1]) * 0.5 + 0.004, (elbow[2] + tip_pt[2]) * 0.5)
            b.add_tube_path("bat_wing", [elbow, mid_s, tip_pt], [0.0018, 0.0014, 0.0010], sides=7, uv_box=(0.58, 0.15, 0.34, 0.70))

        # Double-sided sculpted bat-wing membrane panels with scalloped trailing edge
        scallop_chains = [
            (elbow, top_tip, mid_tip),
            (elbow, mid_tip, low_tip),
            (root, elbow, low_tip),
            (root, low_tip, inner_low),
        ]
        for p0, p1, p2 in scallop_chains:
            # Subdivide p1->p2 into 6 segments with inward gothic scallop arc
            segs_s = 6
            for z_off, nz in ((0.0009, 1.0), (-0.0009, -1.0)):
                hub_v = b.add_vert(p0[0], p0[1], p0[2] + z_off, 0.74, 0.75)
                arc_vs = []
                for k in range(segs_s + 1):
                    tk = k / float(segs_s)
                    # Scallop inward pull toward p0
                    pull = 0.16 * math.sin(tk * math.pi)
                    ex = p1[0] * (1.0 - tk) + p2[0] * tk
                    ey = p1[1] * (1.0 - tk) + p2[1] * tk
                    ez = p1[2] * (1.0 - tk) + p2[2] * tk
                    px = ex * (1.0 - pull) + p0[0] * pull
                    py = ey * (1.0 - pull) + p0[1] * pull
                    pz = ez * (1.0 - pull) + p0[2] * pull + z_off
                    arc_vs.append(b.add_vert(px, py, pz, 0.58 + 0.34 * tk, 0.25))
                for k in range(segs_s):
                    b.add_tri("bat_wing", hub_v, arc_vs[k], arc_vs[k + 1], outward_hint=(0.0, 0.0, nz))

    return b.write(os.path.join(CHARACTERS_ROOT, "draculaura", "draculaura_headband.obj"))


# ==============================================================================
# 3. FRANKIE STEIN — Sculpted Metallic Silver Neck Bolts
#    Target: Neck, localPosition=[0.0, 0.016, 0.008], localScale=[1.0, 1.0, 1.0]
#    Protrudes cleanly from left & right of Neck (skin surface |X|~0.050m).
# ==============================================================================
def generate_frankie_bolts():
    b = ObjBuilder("Frankie Stein G1 — Twin Metallic Silver Hex-Head Neck Bolts")

    # UV layout in bolts_tex.png:
    #   u in [0.06..0.64] = bright brushed metallic silver
    #   u in [0.70..0.96] = dark gunmetal thread grooves & slot recess

    tilt_rad = math.radians(6.5)
    ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

    for side in (-1, 1):
        def bxform(dist_x, rad_y, rad_z):
            # dist_x >= 0 along bolt outward axis, tilted slightly upward
            lx = side * dist_x
            rx = lx * ct - rad_y * st if side > 0 else lx * ct + rad_y * st
            ry = abs(lx) * st + rad_y * ct
            return (rx, ry, rad_z)

        # 1. Cylindrical shaft + base collar washer + thread rings (embedded from 0.034m to 0.072m)
        profile = [
            (0.034, 0.0058, "silver_bolt"),  # anchored inside neck
            (0.049, 0.0058, "silver_bolt"),
            (0.050, 0.0096, "silver_bolt"),  # skin-flush washer flange
            (0.053, 0.0096, "silver_bolt"),
            (0.054, 0.0064, "silver_bolt"),  # main shaft
            (0.058, 0.0064, "silver_bolt"),
            (0.059, 0.0054, "bolt_dark"),    # thread groove 1
            (0.060, 0.0064, "silver_bolt"),
            (0.064, 0.0064, "silver_bolt"),
            (0.065, 0.0054, "bolt_dark"),    # thread groove 2
            (0.066, 0.0064, "silver_bolt"),
            (0.071, 0.0064, "silver_bolt"),
        ]
        segs = 18
        rings = []
        mats = []
        centers = []
        for dx, r_rad, mname in profile:
            centers.append(bxform(dx, 0.0, 0.0))
            mats.append(mname)
            ring = []
            u_base = 0.80 if mname == "bolt_dark" else 0.12
            u_span = 0.14 if mname == "bolt_dark" else 0.46
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                py = r_rad * math.cos(ang)
                pz = r_rad * math.sin(ang)
                pt = bxform(dx, py, pz)
                ring.append(b.add_vert(*pt, u_base + u_span * (s / float(segs)), dx * 10.0 % 1.0))
            rings.append(ring)

        for i in range(len(rings) - 1):
            c_pt = centers[i]
            mname = mats[i]
            for s in range(segs):
                ns = (s + 1) % segs
                b.add_quad(
                    mname,
                    rings[i][s],
                    rings[i][ns],
                    rings[i + 1][ns],
                    rings[i + 1][s],
                    outward_hint=v_sub(b.verts[rings[i][s] - 1], c_pt),
                )

        # 2. Crisp 6-sided Hexagonal Bolt Head (0.071m to 0.083m) with beveled outer rim
        hex_sides = 6
        hex_profile = [
            (0.071, 0.0066),
            (0.072, 0.0118),
            (0.081, 0.0118),
            (0.083, 0.0096),
        ]
        h_rings = []
        h_centers = []
        for dx, r_hex in hex_profile:
            h_centers.append(bxform(dx, 0.0, 0.0))
            hr = []
            for s in range(hex_sides):
                ang = math.radians(30.0 + 60.0 * s)
                pt = bxform(dx, r_hex * math.cos(ang), r_hex * math.sin(ang))
                hr.append(b.add_vert(*pt, 0.15 + 0.40 * (s / 6.0), 0.5))
            h_rings.append(hr)

        for i in range(len(h_rings) - 1):
            c_pt = h_centers[i]
            for s in range(hex_sides):
                ns = (s + 1) % hex_sides
                b.add_quad(
                    "silver_bolt",
                    h_rings[i][s],
                    h_rings[i][ns],
                    h_rings[i + 1][ns],
                    h_rings[i + 1][s],
                    outward_hint=v_sub(b.verts[h_rings[i][s] - 1], c_pt),
                )

        # Cap outer face of hex bolt head
        end_c = bxform(0.0835, 0.0, 0.0)
        cap_idx = b.add_vert(*end_c, 0.35, 0.5)
        out_dir = v_sub(bxform(1.0, 0.0, 0.0), bxform(0.0, 0.0, 0.0))
        for s in range(hex_sides):
            ns = (s + 1) % hex_sides
            b.add_tri("silver_bolt", cap_idx, h_rings[-1][s], h_rings[-1][ns], outward_hint=out_dir)

        # Subtle dark recessed screw-slot bar across outer cap face
        slot_pts = [bxform(0.0839, -0.0068, 0.0), bxform(0.0839, 0.0068, 0.0)]
        b.add_tube_path("bolt_dark", slot_pts, 0.0012, sides=6, closed=False, uv_box=(0.76, 0.2, 0.16, 0.6))

    return b.write(os.path.join(CHARACTERS_ROOT, "frankie", "frankie_bolts.obj"))


# ==============================================================================
# 4. CLEO DE NILE — Golden Egyptian Serpent Diadem / Uraeus Crown
#    Target: Head, localPosition=[0.0, 0.132, 0.010], localScale=[1.0, 1.0, 1.0]
#    Wraps cleanly across upper forehead/bangs (Head.Z_bangs=0.1237 -> mesh_z=0.117).
# ==============================================================================
def generate_cleo_diadem():
    b = ObjBuilder("Cleo de Nile G1 — Golden Egyptian Uraeus Serpent Diadem + Turquoise Gem")

    # UV layout in diadem_tex.png:
    #   u in [0.05..0.58] = royal brushed Egyptian gold
    #   u in [0.66..0.96] = luminous turquoise cabochon gemstone

    # 1. Royal double-rimmed golden forehead circlet matching anatomical brow/temple ellipse (rx=0.088, rz=0.119)
    for band_off_y, rad in ((0.0, 0.0028), (0.0062, 0.0020)):
        pts = []
        steps = 30
        for i in range(steps + 1):
            ang = math.radians(-88.0 + 176.0 * i / float(steps))
            sa, ca = math.sin(ang), math.cos(ang)
            x = 0.088 * sa
            y = band_off_y + 0.004 * (sa ** 2) - 0.003 * (ca ** 4)
            z = 0.119 * ca - 0.002
            pts.append((x, y, z))
        b.add_tube_path("gold_diadem", pts, rad, sides=9, closed=False, uv_box=(0.08, 0.12, 0.44, 0.76))

    # 2. Sculpted Egyptian Uraeus Rearing Cobra Crest at center-front
    for side in (-1, 1):
        hood_pts = [
            (side * 0.004, 0.004, 0.118),
            (side * 0.015, 0.016, 0.120),
            (side * 0.018, 0.029, 0.118),
            (side * 0.011, 0.039, 0.115),
            (side * 0.003, 0.043, 0.114),
        ]
        b.add_tube_path("gold_diadem", hood_pts, [0.0022, 0.0034, 0.0036, 0.0026, 0.0018], sides=8, uv_box=(0.10, 0.15, 0.42, 0.70))

    cobra_spine = [
        (0.0, -0.002, 0.118),
        (0.0, 0.012, 0.122),
        (0.0, 0.027, 0.121),
        (0.0, 0.041, 0.117),
        (0.0, 0.048, 0.122),
        (0.0, 0.046, 0.128),
    ]
    b.add_tube_path("gold_diadem", cobra_spine, [0.0030, 0.0036, 0.0034, 0.0028, 0.0032, 0.0020], sides=10, uv_box=(0.10, 0.15, 0.42, 0.70))

    b.add_torus("gold_diadem", (0.0, 0.026, 0.116), (0.0, 0.0, 1.0), 0.0125, 0.0018, seg_u=20, seg_v=8, uv_box=(0.10, 0.15, 0.42, 0.70))

    # 3. Center Royal Turquoise Cabochon Gem + twin side temple turquoise gems
    b.add_ellipsoid("gem_turquoise", (0.0, 0.004, 0.121), (0.0062, 0.0082, 0.0038), lat_segs=10, lon_segs=14, uv_box=(0.70, 0.20, 0.24, 0.60))
    for side in (-1, 1):
        a1 = math.radians(side * 28.0)
        b.add_ellipsoid("gem_turquoise", (0.089 * math.sin(a1), 0.003, 0.120 * math.cos(a1) - 0.002), (0.0038, 0.0048, 0.0028), lat_segs=8, lon_segs=12, uv_box=(0.70, 0.20, 0.24, 0.60))
        a2 = math.radians(side * 54.0)
        b.add_ellipsoid("gem_turquoise", (0.089 * math.sin(a2), 0.005, 0.120 * math.cos(a2) - 0.002), (0.0032, 0.0042, 0.0026), lat_segs=8, lon_segs=10, uv_box=(0.70, 0.20, 0.24, 0.60))

    return b.write(os.path.join(CHARACTERS_ROOT, "cleo", "cleo_diadem.obj"))


# ==============================================================================
# 5. LAGOONA BLUE — Translucent-Edged Side Ear Fins + Coral Hibiscus Flower
#    Target: Head, localPosition=[0.0, 0.052, 0.006], localScale=[1.0, 1.0, 1.0]
#    Extends cleanly past BD_Ayano_Hair side strands (|X|=0.120m -> fins reach |X|=0.155m)
#    with translucent `fin_web` membranes + upper-left coral hibiscus hair flower!
# ==============================================================================
def generate_lagoona_fins():
    b = ObjBuilder("Lagoona Blue G1 — Rayed Aquatic Side Ear Fins (Translucent Web) + Coral Hibiscus")

    # UV layout in fins_tex.png:
    #   u in [0.04..0.44] = seafoam-aquamarine fin cartilage rays
    #   u in [0.52..0.78] = coral-pink hibiscus petals
    #   u in [0.82..0.96] = sunlit yellow hibiscus stamen

    # 1. Left & Right sculpted aquatic ear fins
    for side in (-1, 1):
        root = (side * 0.082, -0.008, -0.002)
        ray_tips = [
            (side * 0.144, 0.058, -0.028),
            (side * 0.155, 0.030, -0.036),
            (side * 0.150, 0.002, -0.038),
            (side * 0.134, -0.022, -0.030),
        ]

        ray_curves = []
        for tip in ray_tips:
            mid1 = (
                root[0] * 0.62 + tip[0] * 0.38,
                root[1] * 0.62 + tip[1] * 0.38 + 0.005,
                root[2] * 0.62 + tip[2] * 0.38 + 0.004,
            )
            mid2 = (
                root[0] * 0.28 + tip[0] * 0.72,
                root[1] * 0.28 + tip[1] * 0.72 + 0.003,
                root[2] * 0.28 + tip[2] * 0.72 + 0.002,
            )
            curve = [root, mid1, mid2, tip]
            ray_curves.append(curve)
            b.add_tube_path("fin_aqua", curve, [0.0032, 0.0025, 0.0018, 0.0011], sides=8, uv_box=(0.06, 0.12, 0.34, 0.76))

        # Double-sided scalloped translucent webbed membranes (`fin_web`) between adjacent fin rays
        for r_idx in range(len(ray_tips) - 1):
            t1 = ray_tips[r_idx]
            t2 = ray_tips[r_idx + 1]
            segs_w = 6
            for z_shift, nz in ((0.0007, 1.0), (-0.0007, -1.0)):
                hub = b.add_vert(root[0], root[1], root[2] + z_shift, 0.10, 0.50)
                edge_vs = []
                for k in range(segs_w + 1):
                    tk = k / float(segs_w)
                    # Scallop inward curve between fin spine tips
                    scallop = 0.17 * math.sin(tk * math.pi)
                    ex = t1[0] * (1.0 - tk) + t2[0] * tk
                    ey = t1[1] * (1.0 - tk) + t2[1] * tk
                    ez = t1[2] * (1.0 - tk) + t2[2] * tk
                    px = ex * (1.0 - scallop) + root[0] * scallop
                    py = ey * (1.0 - scallop) + root[1] * scallop
                    pz = ez * (1.0 - scallop) + root[2] * scallop + z_shift
                    edge_vs.append(b.add_vert(px, py, pz, 0.15 + 0.25 * tk, 0.20 + 0.60 * tk))
                for k in range(segs_w):
                    b.add_tri("fin_web", hub, edge_vs[k], edge_vs[k + 1], outward_hint=(0.0, 0.0, nz))

    # 2. Sculpted 5-Petal Coral Hibiscus Hair Flower nestled directly against upper-side hair!
    fc = (-0.071, 0.088, 0.052)
    fnorm = v_norm((-0.68, 0.52, 0.52))
    u_ax = v_norm(v_cross((0.0, 1.0, 0.0), fnorm))
    v_ax = v_cross(fnorm, u_ax)

    def flower_pt(du, dv, dn):
        return (
            fc[0] + du * u_ax[0] + dv * v_ax[0] + dn * fnorm[0],
            fc[1] + du * u_ax[1] + dv * v_ax[1] + dn * fnorm[1],
            fc[2] + du * u_ax[2] + dv * v_ax[2] + dn * fnorm[2],
        )

    for p_i in range(5):
        base_ang = 2.0 * math.pi * p_i / 5.0 + 0.25
        # Sculpted cupped hibiscus petal (grid 4 radial x 5 angular, double-sided / thick)
        p_len = 0.024
        p_wid = 0.015
        for side_sign, n_hint_s in ((1.0, 1.0), (-1.0, -1.0)):
            thick = 0.0009 * side_sign
            grid = []
            for ri in range(5):
                tr = ri / 4.0
                # Rounded hibiscus petal: narrow base, broad ruffled outer lobe
                w_scale = math.sin(tr * math.pi * 0.86) ** 0.72
                cup = 0.0045 * (tr ** 1.4)
                row = []
                for ci in range(5):
                    tc = (ci / 4.0) * 2.0 - 1.0
                    ca, sa = math.cos(base_ang), math.sin(base_ang)
                    lx = tr * p_len
                    ly = tc * p_wid * 0.5 * w_scale
                    du = lx * ca - ly * sa
                    dv = lx * sa + ly * ca
                    dn = cup + thick * (1.0 - 0.5 * tr)
                    pt = flower_pt(du, dv, dn)
                    row.append(b.add_vert(*pt, 0.56 + 0.20 * tr, 0.20 + 0.60 * (ci / 4.0)))
                grid.append(row)
            hint_v = v_scale(fnorm, n_hint_s)
            for ri in range(4):
                for ci in range(4):
                    b.add_quad("hibiscus_coral", grid[ri][ci], grid[ri][ci + 1], grid[ri + 1][ci + 1], grid[ri + 1][ci], outward_hint=hint_v)

    # Golden hibiscus central stamen pistil
    stamen_pts = [flower_pt(0.0, 0.0, 0.0), flower_pt(0.001, 0.001, 0.009), flower_pt(0.002, 0.002, 0.017)]
    b.add_tube_path("hibiscus_stamen", stamen_pts, [0.0022, 0.0015, 0.0012], sides=8, uv_box=(0.84, 0.25, 0.10, 0.50))
    b.add_ellipsoid("hibiscus_stamen", flower_pt(0.002, 0.002, 0.018), (0.0024, 0.0024, 0.0024), lat_segs=6, lon_segs=8, uv_box=(0.84, 0.25, 0.10, 0.50))

    return b.write(os.path.join(CHARACTERS_ROOT, "lagoona", "lagoona_fins.obj"))


# ==============================================================================
# 6. GHOULIA YELPS — Iconic White Pointed Cat-Eye Glasses + Clear Lenses
#    Target: Head, localPosition=[0.0, 0.049, 0.118], localScale=[1.0, 1.0, 1.0]
#    Centered over Ayano's eye sockets (X=+-0.0375, Head.Y=0.049, Head.Z=0.111)
#    with translucent `lens` submesh so eyes remain 100% crisp and visible!
# ==============================================================================
def generate_ghoulia_glasses():
    b = ObjBuilder("Ghoulia Yelps G1 — Iconic White Pointed Cat-Eye Glasses + Translucent Lenses")

    # UV layout in glasses_tex.png:
    #   u in [0.08..0.68] = crisp glossy white horn-rim frame
    #   u in [0.74..0.94] = subtle silver pin rivets at cat-eye corners

    eye_sep = 0.0375
    rx = 0.0255
    ry = 0.0175

    for side in (-1, 1):
        cx = side * eye_sep
        rim_pts = []
        rim_radii = []
        n_rim = 24
        for i in range(n_rim):
            ang = 2.0 * math.pi * i / float(n_rim)
            ca, sa = math.cos(ang), math.sin(ang)
            px = cx + ca * rx
            py = sa * ry

            # Signature G1 Ghoulia dramatic upward/outward pointed cat-eye wingtip!
            outerness = max(0.0, ca * side)
            upperness = max(0.0, sa)
            cat_flare = (outerness ** 1.35) * (upperness ** 0.85)
            px += side * 0.0115 * cat_flare
            py += 0.0095 * cat_flare

            # Slightly thicker horn-rim along upper brow & cat-eye wingtip
            r_tube = 0.0023 + 0.0015 * max(0.0, sa) + 0.0012 * cat_flare
            pz = -0.0045 * ((abs(px) / 0.065) ** 2)
            rim_pts.append((px, py, pz))
            rim_radii.append(r_tube)

        b.add_tube_path("white_frame", rim_pts, rim_radii, sides=10, closed=True, uv_box=(0.12, 0.15, 0.50, 0.70))

        # Tiny retro silver rivet stud on each cat-eye wingtip
        wing_pt = (cx + side * (rx + 0.0065), ry * 0.68 + 0.0055, -0.0018)
        b.add_ellipsoid("silver_rivet", wing_pt, (0.0014, 0.0014, 0.0012), lat_segs=5, lon_segs=8, uv_box=(0.78, 0.30, 0.14, 0.40))

        # Double-sided crystal-clear `lens` submesh inset neatly inside rim
        c_front = b.add_vert(cx, 0.001, -0.0012, 0.5, 0.5)
        c_back = b.add_vert(cx, 0.001, -0.0018, 0.5, 0.5)
        rf = []
        rb = []
        for px, py, pz in rim_pts:
            lx = cx + (px - cx) * 0.90
            ly = py * 0.90
            rf.append(b.add_vert(lx, ly, pz - 0.0005, 0.5, 0.5))
            rb.append(b.add_vert(lx, ly, pz - 0.0012, 0.5, 0.5))
        for i in range(n_rim):
            ni = (i + 1) % n_rim
            b.add_tri("lens", c_front, rf[i], rf[ni], outward_hint=(0.0, 0.0, 1.0))
            b.add_tri("lens", c_back, rb[i], rb[ni], outward_hint=(0.0, 0.0, -1.0))

        # Sleek white temple arm curving back snugly along temples to ear (-Z)
        hinge_x = cx + side * (rx + 0.0065)
        hinge_y = 0.0080
        arm_pts = [
            (hinge_x, hinge_y, -0.005),
            (side * 0.074, hinge_y - 0.001, -0.022),
            (side * 0.079, hinge_y - 0.002, -0.056),
            (side * 0.081, hinge_y - 0.003, -0.092),
            (side * 0.080, hinge_y - 0.010, -0.108),
            (side * 0.078, hinge_y - 0.018, -0.115),
        ]
        b.add_tube_path("white_frame", arm_pts, [0.0024, 0.0022, 0.0020, 0.0019, 0.0018, 0.0016], sides=8, closed=False, uv_box=(0.12, 0.15, 0.50, 0.70))

    # Sculpted arched white saddle bridge over nose
    bridge_pts = [
        (-eye_sep + rx * 0.88, 0.0045, -0.0010),
        (-0.006, 0.0085, 0.0022),
        (0.0, 0.0095, 0.0030),
        (0.006, 0.0085, 0.0022),
        (eye_sep - rx * 0.88, 0.0045, -0.0010),
    ]
    b.add_tube_path("white_frame", bridge_pts, 0.0025, sides=9, closed=False, uv_box=(0.12, 0.15, 0.50, 0.70))

    return b.write(os.path.join(CHARACTERS_ROOT, "ghoulia", "ghoulia_glasses.obj"))


def main():
    jobs = [
        ("clawdeen", "wolf_ears.obj", "Head", generate_clawdeen_ears),
        ("draculaura", "draculaura_headband.obj", "Head", generate_draculaura_headband),
        ("frankie", "frankie_bolts.obj", "Neck", generate_frankie_bolts),
        ("cleo", "cleo_diadem.obj", "Head", generate_cleo_diadem),
        ("lagoona", "lagoona_fins.obj", "Head", generate_lagoona_fins),
        ("ghoulia", "ghoulia_glasses.obj", "Head", generate_ghoulia_glasses),
    ]
    print("=== Core 6 G1 3D Accessory Meshes ===")
    for cid, fname, bone, fn in jobs:
        v_cnt, t_cnt, bbox = fn()
        dx = bbox[0][1] - bbox[0][0]
        dy = bbox[1][1] - bbox[1][0]
        dz = bbox[2][1] - bbox[2][0]
        print(
            f"[OK] {cid:10s} | {fname:24s} | bone={bone:4s} | "
            f"{v_cnt:5d} verts, {t_cnt:5d} tris | "
            f"bbox=({dx:.3f}, {dy:.3f}, {dz:.3f})m"
        )


if __name__ == "__main__":
    main()
