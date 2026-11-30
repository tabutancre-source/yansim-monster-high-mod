#!/usr/bin/env python3
"""
High-Detail Sculpted 3D Wavefront .obj Accessory Generator for Clawdeen Wolf (G1 + G3).

Generates clean, outward-wound, smooth vertex-normal (`vn`) Wavefront .obj meshes
in Unity Head-local coordinate space (+X left/right, +Y up, +Z forward, units in meters):
  - wolf_ears_g1.obj : Sculpted wolf ears with fur tufts, recessed concha, and dual chunky gold hoops
  - wolf_ears_g3.obj : Fuller wolf ears with fur tufts, recessed concha, and gold hoop + crescent charm
  - glasses_g3.obj   : Oversized octagonal gold frames, nose pads, sculpted bridge, ear-hook arms, lenses

Zero external dependencies beyond Python stdlib.
"""

import math
import os

MESHES_DIR = "/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/Assets/Meshes"


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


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
        self.tris = []  # list of (mat_name, a, b, c) with 1-based vertex indices

    def add_vert(self, x, y, z, u=0.5, v=0.5):
        self.verts.append((x, y, z))
        self.uvs.append((u, v))
        return len(self.verts)

    def add_tri(self, mat_name, a, b, c, outward_hint=None):
        """
        Adds a triangle (1-based indices). If outward_hint is provided, automatically
        flips winding so algebraic cross(b-a, c-a) aligns with outward_hint (Unity front-face).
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

    def add_torus(self, mat_name, center, axis, major_r, minor_r, seg_u=20, seg_v=10, arc_rad=2.0 * math.pi):
        ax, ay, az = v_norm(axis)
        hx, hy, hz = (0.0, 1.0, 0.0) if abs(ay) < 0.9 else (1.0, 0.0, 0.0)
        ux, uy, uz = v_norm(v_cross((hx, hy, hz), (ax, ay, az)))
        vx, vy, vz = v_cross((ax, ay, az), (ux, uy, uz))

        cx, cy, cz = center
        closed_u = abs(arc_rad - 2.0 * math.pi) < 1e-4
        steps_u = seg_u if closed_u else seg_u + 1

        grid = []
        ring_centers = []
        for i in range(steps_u):
            theta = arc_rad * i / seg_u
            ct, st = math.cos(theta), math.sin(theta)
            rcx = cx + major_r * (ct * ux + st * vx)
            rcy = cy + major_r * (ct * uy + st * vy)
            rcz = cz + major_r * (ct * uz + st * vz)
            ring_centers.append((rcx, rcy, rcz))

            # For crescent/open arc, taper thickness nicely toward tips
            if closed_u:
                r_min = minor_r
            else:
                t_arc = i / float(seg_u)
                r_min = minor_r * (0.25 + 0.75 * math.sin(t_arc * math.pi))

            ring = []
            for j in range(seg_v):
                phi = 2.0 * math.pi * j / seg_v
                cp, sp = math.cos(phi), math.sin(phi)
                px = rcx + r_min * (cp * (ct * ux + st * vx) + sp * ax)
                py = rcy + r_min * (cp * (ct * uy + st * vy) + sp * ay)
                pz = rcz + r_min * (cp * (ct * uz + st * vz) + sp * az)
                ring.append(self.add_vert(px, py, pz, i / float(seg_u), j / float(seg_v)))
            grid.append(ring)

        seg_limit = seg_u if closed_u else seg_u
        for i in range(seg_limit):
            ni = (i + 1) % seg_u if closed_u else (i + 1)
            rc = ring_centers[i]
            for j in range(seg_v):
                nj = (j + 1) % seg_v
                a, b, c, d = grid[i][j], grid[ni][j], grid[ni][nj], grid[i][nj]
                mid = self.verts[a - 1]
                hint = v_sub(mid, rc)
                self.add_quad(mat_name, a, b, c, d, outward_hint=hint)

        # Cap ends if open arc (e.g., crescent moon piercing)
        if not closed_u:
            for end_idx, flip in ((0, -1.0), (-1, 1.0)):
                rc = ring_centers[end_idx]
                cap_v = self.add_vert(rc[0], rc[1], rc[2], 0.5, 0.5)
                ring = grid[end_idx]
                for j in range(seg_v):
                    nj = (j + 1) % seg_v
                    tangent = v_sub(ring_centers[1], ring_centers[0]) if end_idx == 0 else v_sub(ring_centers[-1], ring_centers[-2])
                    hint = (tangent[0] * flip, tangent[1] * flip, tangent[2] * flip)
                    self.add_tri(mat_name, cap_v, ring[j], ring[nj], outward_hint=hint)

    def add_sphere(self, mat_name, center, radius, lat_segs=8, lon_segs=12):
        cx, cy, cz = center
        top = self.add_vert(cx, cy + radius, cz, 0.5, 1.0)
        bot = self.add_vert(cx, cy - radius, cz, 0.5, 0.0)
        rings = []
        for la in range(1, lat_segs):
            phi = math.pi * la / lat_segs
            y = cy + radius * math.cos(phi)
            r = radius * math.sin(phi)
            ring = []
            for lo in range(lon_segs):
                th = 2.0 * math.pi * lo / lon_segs
                x = cx + r * math.cos(th)
                z = cz + r * math.sin(th)
                ring.append(self.add_vert(x, y, z, lo / float(lon_segs), 1.0 - la / float(lat_segs)))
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

    def add_tube_path(self, mat_name, points, radius, sides=10, closed=False):
        rings = []
        n = len(points)
        for i in range(n):
            p = points[i]
            p_prev = points[i - 1] if i > 0 else (points[-1] if closed else points[i])
            p_next = points[(i + 1) % n] if (i < n - 1 or closed) else points[i]
            tx, ty, tz = v_norm(v_sub(p_next, p_prev))

            hx, hy, hz = (0.0, 0.0, 1.0) if abs(tz) < 0.9 else (0.0, 1.0, 0.0)
            ux, uy, uz = v_norm(v_cross((hx, hy, hz), (tx, ty, tz)))
            vx, vy, vz = v_cross((tx, ty, tz), (ux, uy, uz))

            r_here = radius[i] if isinstance(radius, (list, tuple)) else radius
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / sides
                ca, sa = math.cos(ang), math.sin(ang)
                px = p[0] + r_here * (ca * ux + sa * vx)
                py = p[1] + r_here * (ca * uy + sa * vy)
                pz = p[2] + r_here * (ca * uz + sa * vz)
                ring.append(self.add_vert(px, py, pz, s / float(sides), i / float(max(1, n - 1))))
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
            # Cap open tube ends
            for idx, flip in ((0, -1.0), (n - 1, 1.0)):
                p = points[idx]
                t = v_norm(v_sub(points[1], points[0]) if idx == 0 else v_sub(points[-1], points[-2]))
                hint = (t[0] * flip, t[1] * flip, t[2] * flip)
                cap = self.add_vert(p[0], p[1], p[2], 0.5, 0.5)
                for s in range(sides):
                    ns = (s + 1) % sides
                    self.add_tri(mat_name, cap, rings[idx][s], rings[idx][ns], outward_hint=hint)

    def write(self, path):
        # Compute smooth area-weighted vertex normals per vertex
        accum = [(0.0, 0.0, 0.0)] * len(self.verts)
        for _, a, b, c in self.tris:
            va = self.verts[a - 1]
            vb = self.verts[b - 1]
            vc = self.verts[c - 1]
            fn = v_cross(v_sub(vb, va), v_sub(vc, va))
            for idx in (a - 1, b - 1, c - 1):
                accum[idx] = v_add(accum[idx], fn)

        normals = [v_norm(n) for n in accum]

        # Group faces by material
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
        bbox = (
            (min(xs), max(xs)),
            (min(ys), max(ys)),
            (min(zs), max(zs)),
        )
        return len(self.verts), len(self.tris), bbox


def add_sculpted_wolf_ear(
    builder,
    side,
    height=0.068,
    width=0.036,
    depth=0.028,
    tilt_deg=22.0,
    yaw_deg=14.0,
    offset_x=0.052,
    offset_z=-0.002,
):
    """
    High-detail sculpted wolf ear with:
      - 10 vertical profile rings x 16 radial segments
      - Natural flared base + curved wolf-ear silhouette + pointed fur tip
      - Subtle fur tufts along the outer helix
      - Recessed anatomical front concha (`ear_inner`)
    """
    tilt = math.radians(tilt_deg * side)
    ct, st = math.cos(tilt), math.sin(tilt)
    yaw = math.radians(-yaw_deg * side)  # slight outward-forward cup
    cy, sy = math.cos(yaw), math.sin(yaw)

    def xform(lx, ly, lz):
        # Yaw around Y first (cup slightly forward-outward)
        yx = lx * cy + lz * sy
        yz = -lx * sy + lz * cy
        # Tilt around Z (flare outward)
        rx = yx * ct + ly * st
        ry = -yx * st + ly * ct
        return (rx + side * offset_x, ry, yz + offset_z)

    levels = 10
    segs = 16
    rings_outer = []
    ring_axes = []

    for lv in range(levels):
        t = lv / float(levels - 1)  # 0=base, 1=tip
        # Flared canine ear profile: widest at t~0.18, sleek taper to pointed tip
        scale_w = (0.92 + 0.16 * math.sin(t * math.pi * 0.85)) * ((1.0 - t ** 1.38) ** 0.92)
        scale_w = max(0.06, scale_w)
        scale_d = max(0.08, (1.0 - t ** 1.25))
        y = t * height
        # Subtle S-curve backward-then-forward tip
        z_curve = 0.007 * math.sin(t * math.pi) - 0.004 * (t ** 2)
        ring_axes.append(xform(0.0, y, z_curve))

        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            lx = ca * width * 0.5 * scale_w
            # Outer helix fur tuft bump on outer side (ca * side > 0.6)
            tuft = 0.0
            if ca * side > 0.55 and 0.20 <= t <= 0.78:
                tuft = 0.0028 * math.sin((t - 0.20) * math.pi * 4.5) ** 2
                lx += side * tuft

            lz_raw = sa * depth * 0.5 * scale_d
            # Concave front face (+Z when sa > 0) vs rounded convex back (-Z when sa < 0)
            if sa > 0:
                lz = lz_raw * 0.22 + z_curve
            else:
                lz = lz_raw * 1.15 + z_curve

            px, py, pz = xform(lx, y, lz)
            u = (s / float(segs)) * 0.48
            ring.append(builder.add_vert(px, py, pz, u, 1.0 - t))
        rings_outer.append(ring)

    # Connect outer ear shell
    for lv in range(levels - 1):
        axis_p = ring_axes[lv]
        for s in range(segs):
            ns = (s + 1) % segs
            a = rings_outer[lv][s]
            b = rings_outer[lv][ns]
            c = rings_outer[lv + 1][ns]
            d = rings_outer[lv + 1][s]
            hint = v_sub(builder.verts[a - 1], axis_p)
            builder.add_quad("ear_outer", a, b, c, d, outward_hint=hint)

    # Pointed sculpted tip cap
    tip_pos = xform(0.0, height + 0.005, 0.001)
    tip_idx = builder.add_vert(*tip_pos, 0.24, 0.02)
    top_ring = rings_outer[-1]
    top_axis = ring_axes[-1]
    for s in range(segs):
        ns = (s + 1) % segs
        a, b = top_ring[s], top_ring[ns]
        hint = v_add(v_sub(builder.verts[a - 1], top_axis), xform(0.0, 0.01, 0.0))
        builder.add_tri("ear_outer", a, b, tip_idx, outward_hint=hint)

    # Recessed front anatomical inner concha (`ear_inner`) facing +Z
    inner_levels = 7
    inner_cols = 7
    inner_grid = []
    front_dir = v_sub(xform(0.0, 0.03, 1.0), xform(0.0, 0.03, 0.0))
    for lv in range(inner_levels):
        t = 0.12 + 0.72 * (lv / float(inner_levels - 1))
        scale_w = max(0.05, (1.0 - t ** 1.35))
        y = t * height
        z_curve = 0.007 * math.sin(t * math.pi) - 0.004 * (t ** 2)
        row = []
        for c in range(inner_cols):
            u_frac = (c / float(inner_cols - 1)) * 2.0 - 1.0  # -1..+1
            lx = u_frac * width * 0.30 * scale_w
            # Recessed bowl: slightly deeper in center, flush near edges
            bowl = 0.0042 - 0.0022 * (1.0 - u_frac * u_frac)
            lz = bowl * (1.0 - 0.4 * t) + z_curve
            px, py, pz = xform(lx, y, lz)
            u_tex = 0.54 + (c / float(inner_cols - 1)) * 0.42
            v_tex = 1.0 - t
            row.append(builder.add_vert(px, py, pz, u_tex, v_tex))
        inner_grid.append(row)

    for lv in range(inner_levels - 1):
        for c in range(inner_cols - 1):
            a = inner_grid[lv][c]
            b = inner_grid[lv][c + 1]
            cc = inner_grid[lv + 1][c + 1]
            d = inner_grid[lv + 1][c]
            builder.add_quad("ear_inner", a, b, cc, d, outward_hint=front_dir)

    return xform


def generate_wolf_ears_g1():
    b = ObjBuilder("Clawdeen Wolf G1 Sculpted Wolf Ears + Dual Chunky Gold Hoops (Unity Head-local)")
    for side in (-1, 1):
        xform = add_sculpted_wolf_ear(
            b,
            side,
            height=0.068,
            width=0.035,
            depth=0.026,
            tilt_deg=21.0,
            yaw_deg=14.0,
            offset_x=0.052,
        )
        # Signature G1 dual chunky gold hoop rings piercing the outer helix
        hoops = [(0.28, 0.0072, 0.0021), (0.47, 0.0064, 0.0019)]
        if side > 0:
            # Iconic subtle G1 asymmetry: small third upper cuff ring on right ear
            hoops.append((0.63, 0.0048, 0.0016))

        for h_t, r_maj, r_min in hoops:
            edge_x = side * (0.0155 * (1.0 - h_t * 0.58))
            center = xform(edge_x, h_t * 0.068, 0.002)
            # Align torus hole along ear rim tangent so hoop wraps around outer edge
            p1 = xform(edge_x, h_t * 0.068, 0.002)
            p2 = xform(edge_x - side * 0.003, (h_t + 0.05) * 0.068, 0.002)
            axis = v_norm(v_sub(p2, p1))
            b.add_torus("gold_hoop", center, axis, r_maj, r_min, seg_u=18, seg_v=10)

    return b.write(os.path.join(MESHES_DIR, "wolf_ears_g1.obj"))


def generate_wolf_ears_g3():
    b = ObjBuilder("Clawdeen Wolf G3 Sculpted Wolf Ears + Gold Hoop & Crescent Piercings (Unity Head-local)")
    for side in (-1, 1):
        xform = add_sculpted_wolf_ear(
            b,
            side,
            height=0.072,
            width=0.038,
            depth=0.028,
            tilt_deg=24.0,
            yaw_deg=15.0,
            offset_x=0.054,
        )
        # Lower gold hoop piercing
        edge_x1 = side * 0.015
        c1 = xform(edge_x1, 0.022, 0.0025)
        axis1 = v_norm(v_sub(xform(edge_x1 - side * 0.003, 0.027, 0.0025), c1))
        b.add_torus("gold_hoop", c1, axis1, 0.0062, 0.0018, seg_u=18, seg_v=10)

        # Signature G3 golden crescent-moon charm on upper outer helix
        c2 = xform(side * 0.0125, 0.039, 0.005)
        b.add_torus("gold_hoop", c2, (0.0, 0.0, 1.0), 0.0052, 0.0017, seg_u=14, seg_v=8, arc_rad=1.45 * math.pi)

        # Small gold stud accent above hoop
        stud_c = xform(side * 0.010, 0.049, 0.005)
        b.add_sphere("gold_hoop", stud_c, 0.0022, lat_segs=6, lon_segs=10)

    return b.write(os.path.join(MESHES_DIR, "wolf_ears_g3.obj"))


def generate_glasses_g3():
    b = ObjBuilder("Clawdeen Wolf G3 Oversized Geometric Octagonal Gold Glasses (Unity Head-local)")
    rim_r_x = 0.0265
    rim_r_y = 0.0235
    eye_sep = 0.0325
    frame_rad = 0.0021

    for side in (-1, 1):
        cx = side * eye_sep
        rim_pts = []
        # 8-sided geometric cat-eye/octagonal rim (slightly lifted outer top corner)
        for i in range(8):
            ang = math.radians(22.5 + i * 45.0)
            px = cx + math.cos(ang) * rim_r_x
            py = math.sin(ang) * rim_r_y
            # Subtle cat-eye lift on upper outer corner
            if math.sin(ang) > 0.3 and math.cos(ang) * side > 0.3:
                py += 0.0024
                px += side * 0.0018
            # Gentle face wrap curve
            pz = -0.004 * ((px / 0.06) ** 2)
            rim_pts.append((px, py, pz))

        b.add_tube_path("gold_frame", rim_pts, radius=frame_rad, sides=10, closed=True)

        # Double-sided subtle translucent lavender lens fan (visible from front and back)
        c_front = b.add_vert(cx, 0.0, -0.0010, 0.5, 0.5)
        c_back = b.add_vert(cx, 0.0, -0.0016, 0.5, 0.5)
        ring_f = []
        ring_b = []
        for px, py, pz in rim_pts:
            lx = px * 0.93 + cx * 0.07
            ly = py * 0.93
            ring_f.append(b.add_vert(lx, ly, pz - 0.0005, 0.5, 0.5))
            ring_b.append(b.add_vert(lx, ly, pz - 0.0012, 0.5, 0.5))
        for i in range(8):
            ni = (i + 1) % 8
            b.add_tri("lens", c_front, ring_f[i], ring_f[ni], outward_hint=(0.0, 0.0, 1.0))
            b.add_tri("lens", c_back, ring_b[i], ring_b[ni], outward_hint=(0.0, 0.0, -1.0))

        # Sculpted temple hinge + curved ear-hook arm extending backward (-Z)
        outer_x = cx + side * rim_r_x * 0.96
        arm_pts = [
            (outer_x, 0.006, -0.003),
            (outer_x + side * 0.006, 0.006, -0.012),
            (outer_x + side * 0.009, 0.005, -0.042),
            (outer_x + side * 0.009, 0.004, -0.074),
            (outer_x + side * 0.008, -0.002, -0.088),
            (outer_x + side * 0.007, -0.012, -0.095),
        ]
        b.add_tube_path("gold_frame", arm_pts, radius=0.0017, sides=8, closed=False)

        # Delicate nose pad arm & pad
        pad_x = side * 0.0085
        b.add_sphere("gold_frame", (pad_x, -0.002, -0.005), 0.0024, lat_segs=6, lon_segs=8)

    # Sculpted arched nose bridge connecting left & right rims
    bridge_pts = [
        (-eye_sep + rim_r_x * 0.90, 0.005, -0.001),
        (-0.004, 0.009, 0.002),
        (0.0, 0.010, 0.003),
        (0.004, 0.009, 0.002),
        (eye_sep - rim_r_x * 0.90, 0.005, -0.001),
    ]
    b.add_tube_path("gold_frame", bridge_pts, radius=0.0018, sides=8, closed=False)

    return b.write(os.path.join(MESHES_DIR, "glasses_g3.obj"))


def main():
    os.makedirs(MESHES_DIR, exist_ok=True)
    for name, fn in (
        ("wolf_ears_g1.obj", generate_wolf_ears_g1),
        ("wolf_ears_g3.obj", generate_wolf_ears_g3),
        ("glasses_g3.obj", generate_glasses_g3),
    ):
        v_cnt, f_cnt, bbox = fn()
        dx = bbox[0][1] - bbox[0][0]
        dy = bbox[1][1] - bbox[1][0]
        dz = bbox[2][1] - bbox[2][0]
        print(
            f"[OK] {name:18s}: {v_cnt:5d} verts, {f_cnt:5d} tris | "
            f"bbox size=({dx:.4f}, {dy:.4f}, {dz:.4f})m | "
            f"X[{bbox[0][0]:.3f},{bbox[0][1]:.3f}] Y[{bbox[1][0]:.3f},{bbox[1][1]:.3f}] Z[{bbox[2][0]:.3f},{bbox[2][1]:.3f}]"
        )


if __name__ == "__main__":
    main()
