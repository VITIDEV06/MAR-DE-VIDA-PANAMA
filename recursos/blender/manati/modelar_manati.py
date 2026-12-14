"""
modelar_manati.py
=================
Modelo 3D procedural de un manati antillano (Trichechus manatus) con organos
internos, rig de animacion (nado) y apertura sagital (morph target "Abrir"),
pensado para una pagina web educativa con three.js.

Uso (desde la carpeta del proyecto):
    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup \
        -P modelar_manati.py -- --render final

Opciones tras "--":
    --render none|preview|final   renders de comprobacion (por defecto: final)
    --bake N                      resolucion de las texturas horneadas (2048)

Genera: manati.blend, manati.glb, manati.obj (+ .mtl), manati.stl,
        manati_render.png, renders/*.png, texturas/*.png

Ejes (Blender): X = hacia la cabeza, Y = izquierda del animal, Z = arriba.
Unidades: metros (longitud total ~3.15 m, adulto).
"""

import bpy
import bmesh
import numpy as np
import math
import os
import sys
import json
import time
import struct
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

T0 = time.time()
OUT = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(OUT, "texturas")
REN_DIR = os.path.join(OUT, "renders")
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(REN_DIR, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def _arg(name, default):
    if name in argv:
        return argv[argv.index(name) + 1]
    return default
RENDER_MODE = _arg("--render", "final")
BAKE_RES = int(_arg("--bake", "2048"))


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


# =============================================================================
# 1. Utilidades SDF (campos de distancia con uniones suaves)
# =============================================================================

def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot_y(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def frame_from(axis_a, axis_t):
    """Matriz 3x3 (columnas = ejes locales x,y,z en mundo) a partir de eje
    principal a y eje de espesor t."""
    a = np.array(axis_a, float); a /= np.linalg.norm(a)
    t = np.array(axis_t, float); t -= a * (t @ a); t /= np.linalg.norm(t)
    w = np.cross(t, a)
    return np.stack([a, w, t], 1)


class Prim:
    """Primitiva SDF con caja envolvente."""
    def __init__(self, f, lo, hi):
        self.f, self.lo, self.hi = f, np.array(lo, float), np.array(hi, float)


def ellipsoid(c, r, R=None):
    c = np.array(c, float); r = np.array(r, float)
    def f(x, y, z):
        dx, dy, dz = x - c[0], y - c[1], z - c[2]
        if R is not None:
            lx = dx * R[0, 0] + dy * R[1, 0] + dz * R[2, 0]
            ly = dx * R[0, 1] + dy * R[1, 1] + dz * R[2, 1]
            lz = dx * R[0, 2] + dy * R[1, 2] + dz * R[2, 2]
        else:
            lx, ly, lz = dx, dy, dz
        k0 = np.sqrt((lx / r[0]) ** 2 + (ly / r[1]) ** 2 + (lz / r[2]) ** 2)
        k1 = np.sqrt((lx / r[0] ** 2) ** 2 + (ly / r[1] ** 2) ** 2 + (lz / r[2] ** 2) ** 2)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    m = r.max()
    return Prim(f, c - m, c + m)


def capsule(a, b, r1, r2=None):
    r2 = r1 if r2 is None else r2
    a = np.array(a, float); b = np.array(b, float); ba = b - a; L2 = ba @ ba
    def f(x, y, z):
        px, py, pz = x - a[0], y - a[1], z - a[2]
        h = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / L2, 0, 1)
        dx, dy, dz = px - ba[0] * h, py - ba[1] * h, pz - ba[2] * h
        return np.sqrt(dx * dx + dy * dy + dz * dz) - (r1 + (r2 - r1) * h)
    m = max(r1, r2)
    return Prim(f, np.minimum(a, b) - m, np.maximum(a, b) + m)


def plane(p0, n):
    p0 = np.array(p0, float); n = np.array(n, float); n /= np.linalg.norm(n)
    def f(x, y, z):
        return (x - p0[0]) * n[0] + (y - p0[1]) * n[1] + (z - p0[2]) * n[2]
    return f


class Field:
    """Rejilla regular de distancias."""
    def __init__(self, lo, hi, h):
        self.h = h
        self.lo = np.array(lo, float)
        self.ax = [np.arange(lo[i], hi[i] + h * 0.5, h) for i in range(3)]
        self.shape = tuple(len(a) for a in self.ax)
        self.D = np.full(self.shape, 1.0, np.float32)

    def grids(self, sl=None):
        if sl is None:
            sl = (slice(None),) * 3
        return (self.ax[0][sl[0]][:, None, None],
                self.ax[1][sl[1]][None, :, None],
                self.ax[2][sl[2]][None, None, :])

    def slices(self, lo, hi):
        out = []
        for i in range(3):
            a = int(max(0, math.floor((lo[i] - self.lo[i]) / self.h) - 1))
            b = int(min(self.shape[i], math.ceil((hi[i] - self.lo[i]) / self.h) + 2))
            out.append(slice(a, max(a, b)))
        return tuple(out)

    def set_full(self, f):
        x, y, z = self.grids()
        self.D[:] = np.broadcast_to(f(x, y, z), self.shape)

    def union(self, p, k=0.0):
        sl = self.slices(p.lo - k, p.hi + k)
        x, y, z = self.grids(sl)
        self.D[sl] = smin(self.D[sl], p.f(x, y, z), k)

    def subtract(self, p, k=0.0):
        sl = self.slices(p.lo - k, p.hi + k)
        x, y, z = self.grids(sl)
        self.D[sl] = smax(self.D[sl], -p.f(x, y, z), k)

    def intersect_region(self, f, lo, hi, k=0.0):
        sl = self.slices(np.array(lo), np.array(hi))
        x, y, z = self.grids(sl)
        self.D[sl] = smax(self.D[sl], f(x, y, z), k)


def surface_nets(field):
    """Extraccion de isosuperficie (Naive Surface Nets) totalmente vectorizada."""
    D = field.D
    nx, ny, nz = D.shape
    inside = D < 0
    offs = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    cnt = np.zeros((nx - 1, ny - 1, nz - 1), np.uint8)
    for o in offs:
        cnt += inside[o[0]:nx - 1 + o[0], o[1]:ny - 1 + o[1], o[2]:nz - 1 + o[2]]
    active = (cnt > 0) & (cnt < 8)
    ci, cj, ck = np.nonzero(active)
    n = ci.size
    vid = np.full(active.shape, -1, np.int64)
    vid[ci, cj, ck] = np.arange(n)
    edges = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
    acc = np.zeros((n, 3)); c = np.zeros(n)
    base = np.stack([ci, cj, ck], 1).astype(np.float64)
    for a, b in edges:
        va = D[ci + a[0], cj + a[1], ck + a[2]].astype(np.float64)
        vb = D[ci + b[0], cj + b[1], ck + b[2]].astype(np.float64)
        m = (va < 0) != (vb < 0)
        den = np.where(m, va - vb, 1.0)
        t = np.where(m, va / den, 0.0)
        p = base + np.array(a) + t[:, None] * (np.array(b) - np.array(a))
        acc[m] += p[m]; c[m] += 1
    verts = acc / np.maximum(c, 1)[:, None] * field.h + field.lo
    quads = []
    s0, s1 = inside[:-1, 1:-1, 1:-1], inside[1:, 1:-1, 1:-1]
    m = s0 != s1; i, j, k = np.nonzero(m); j += 1; k += 1
    q = np.stack([vid[i, j - 1, k - 1], vid[i, j, k - 1], vid[i, j, k], vid[i, j - 1, k]], 1)
    fl = s0[m]; q[fl] = q[fl][:, ::-1]; quads.append(q)
    s0, s1 = inside[1:-1, :-1, 1:-1], inside[1:-1, 1:, 1:-1]
    m = s0 != s1; i, j, k = np.nonzero(m); i += 1; k += 1
    q = np.stack([vid[i - 1, j, k - 1], vid[i - 1, j, k], vid[i, j, k], vid[i, j, k - 1]], 1)
    fl = s0[m]; q[fl] = q[fl][:, ::-1]; quads.append(q)
    s0, s1 = inside[1:-1, 1:-1, :-1], inside[1:-1, 1:-1, 1:]
    m = s0 != s1; i, j, k = np.nonzero(m); i += 1; j += 1
    q = np.stack([vid[i - 1, j - 1, k], vid[i, j - 1, k], vid[i, j, k], vid[i - 1, j, k]], 1)
    fl = s0[m]; q[fl] = q[fl][:, ::-1]; quads.append(q)
    quads = np.concatenate(quads)
    quads = quads[(quads >= 0).all(1)]
    return verts, quads


# =============================================================================
# 2. Anatomia externa: perfiles del tronco
# =============================================================================
# x, semiancho W, semialto superior Rt, semialto inferior Rb, centro zc
STATIONS = np.array([
    (1.24, 0.110, 0.110, 0.110, -0.010),
    (1.12, 0.185, 0.170, 0.170, -0.015),
    (1.00, 0.245, 0.225, 0.230, -0.010),
    (0.85, 0.310, 0.285, 0.295, 0.000),
    (0.60, 0.370, 0.330, 0.345, 0.000),
    (0.30, 0.405, 0.350, 0.370, 0.000),
    (0.00, 0.400, 0.345, 0.360, 0.010),
    (-0.30, 0.355, 0.310, 0.315, 0.025),
    (-0.60, 0.280, 0.245, 0.235, 0.040),
    (-0.85, 0.195, 0.170, 0.155, 0.055),
    (-1.00, 0.150, 0.120, 0.105, 0.060),
    (-1.10, 0.155, 0.080, 0.070, 0.062),
    (-1.20, 0.190, 0.050, 0.045, 0.062),
    (-1.30, 0.200, 0.032, 0.030, 0.062),
])
XT = np.arange(-1.30, 1.24 + 1e-9, 0.002)


def _smooth_col(col, sigma=0.035):
    order = np.argsort(STATIONS[:, 0])
    v = np.interp(XT, STATIONS[order, 0], STATIONS[order, col])
    s = sigma / 0.002; r = int(3 * s)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum()
    return np.convolve(np.pad(v, r, mode="edge"), k, mode="valid")


PROF = {n: _smooth_col(i) for i, n in [(1, "W"), (2, "Rt"), (3, "Rb"), (4, "zc")]}


def prof(name, x):
    return np.interp(x, XT, PROF[name])


def ellipse_sweep(x, y, z, W, Rt, Rb, zc, valid, yc=0.0):
    W = np.maximum(W, 1e-3); Rt = np.maximum(Rt, 1e-3); Rb = np.maximum(Rb, 1e-3)
    dz = z - zc
    R = np.where(dz > 0, Rt, Rb)
    q = np.sqrt(((y - yc) / W) ** 2 + (dz / R) ** 2)
    d = (q - 1.0) * np.minimum(W, R)
    return np.where(valid, d, 1.0)


def sdf_trunk(x, y, z):
    valid = (x >= XT[0]) & (x <= XT[-1])
    return ellipse_sweep(x, y, z, prof("W", x), prof("Rt", x), prof("Rb", x), prof("zc", x), valid)


# --- Cavidad corporal (celoma), canal vertebral y craneo --------------------
CAV_XM, CAV_HL = 0.165, 0.79


def cav_taper(x):
    return np.sqrt(np.clip(1.0 - np.abs((x - CAV_XM) / CAV_HL) ** 4, 0, 1))


def cav_profiles(x):
    t = cav_taper(x)
    return ((prof("W", x) - 0.055) * t, (prof("Rt", x) - 0.065) * t,
            (prof("Rb", x) - 0.050) * t, prof("zc", x), t)


def sdf_coelom(x, y, z):
    W, Rt, Rb, zc, t = cav_profiles(x)
    return ellipse_sweep(x, y, z, W, Rt, Rb, zc, t > 0.02)


SPINE_X = np.array([1.17, 1.10, 0.95, 0.60, 0.0, -0.60, -0.90, -1.05, -1.14])
SPINE_R = np.array([0.000, 0.034, 0.044, 0.045, 0.044, 0.038, 0.026, 0.014, 0.000])


def spine_r(x):
    return np.interp(x, SPINE_X[::-1], SPINE_R[::-1], left=0, right=0)


def spine_z(x):
    return prof("zc", x) + 0.60 * prof("Rt", x)


def sdf_channel(x, y, z):
    r = spine_r(x)
    d = np.sqrt(y * y + (z - spine_z(x)) ** 2) - r
    return np.where(r > 0.004, d, 1.0)


BRAIN_CAV = ((1.195, 0.0, 0.038), (0.088, 0.070, 0.064))


def sdf_cavity_all(x, y, z):
    d = smin(sdf_coelom(x, y, z), sdf_channel(x, y, z), 0.03)
    d = smin(d, ellipsoid(*BRAIN_CAV).f(x, y, z), 0.03)
    return d


# =============================================================================
# 3. Utilidades Blender
# =============================================================================

def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, 73


def new_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def mesh_from_arrays(name, verts, faces, col):
    me = bpy.data.meshes.new(name)
    nv, nf = len(verts), len(faces)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", np.asarray(verts, np.float32).ravel())
    fs = np.asarray(faces)
    me.loops.add(nf * 4)
    me.loops.foreach_set("vertex_index", fs.astype(np.int32).ravel())
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", (np.arange(nf) * 4).astype(np.int32))
    me.update(calc_edges=True)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    return ob


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    eo = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    name = old.name
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    me.name = name
    return ob


def remesh_smooth(ob, voxel, smooth_iter=3, smooth_fac=0.5):
    m = ob.modifiers.new("remesh", "REMESH")
    m.mode = "VOXEL"; m.voxel_size = voxel; m.adaptivity = 0.0
    if smooth_iter:
        s = ob.modifiers.new("smooth", "SMOOTH")
        s.factor = smooth_fac; s.iterations = smooth_iter
    apply_modifiers(ob)
    return ob


def sdf_object(name, field, col, voxel=None, smooth_iter=3, mat=None, tris=8000):
    v, q = surface_nets(field)
    ob = mesh_from_arrays(name, v, q, col)
    if voxel:
        remesh_smooth(ob, voxel, smooth_iter)
    elif smooth_iter:
        s = ob.modifiers.new("smooth", "SMOOTH"); s.factor = 0.5; s.iterations = smooth_iter
        apply_modifiers(ob)
    decimate_to(ob, tris)
    shade_smooth(ob)
    if mat:
        ob.data.materials.append(mat)
    return ob


def shade_smooth(ob, sharp_angle=None):
    me = ob.data
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if sharp_angle is not None:
        me.set_sharp_from_angle(angle=math.radians(sharp_angle))
    me.update()


def decimate_to(ob, target_tris):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if tris <= target_tris:
        return
    m = ob.modifiers.new("dec", "DECIMATE")
    m.decimate_type = "COLLAPSE"; m.ratio = target_tris / tris
    apply_modifiers(ob)


def get_co(me):
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(np.float64)


def set_co(me, co):
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def get_normals(me):
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertex_normals.foreach_get("vector", a)
    return a.reshape(-1, 3).astype(np.float64)


def tube_object(name, pts, radius, col, mat=None, radii=None, res=3, bevel_res=3, cap=True):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.resolution_u = res
    cu.use_fill_caps = cap
    sp = cu.splines.new("NURBS" if len(pts) > 3 else "POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
        if radii is not None:
            sp.points[i].radius = float(radii[i])
    if sp.type == "NURBS":
        sp.use_endpoint_u = True
        sp.order_u = 4
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    col.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    me.name = name
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    shade_smooth(ob)
    if mat:
        me.materials.clear(); me.materials.append(mat)
    return ob


def join(objs, name=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    if name:
        ob.name = name; ob.data.name = name
    return ob


def manifold_report(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    nm_e = sum(1 for e in bm.edges if not e.is_manifold)
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    nm_v = sum(1 for v in bm.verts if not v.is_manifold)
    # Auto-interseccion: pares de caras que se solapan sin compartir vertices
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm, epsilon=0.0)
    pairs = tree.overlap(tree)
    inter = 0
    for a, b in pairs:
        if a == b:
            continue
        va = {v.index for v in bm.faces[a].verts}
        if va.isdisjoint(v.index for v in bm.faces[b].verts):
            inter += 1
    # Volumen (signed) para confirmar orientacion
    vol = 0.0
    for f in bm.calc_loop_triangles():
        a, b, c = (l.vert.co for l in f)
        vol += a.dot(b.cross(c)) / 6.0
    res = dict(vertices=len(bm.verts), caras=len(bm.faces), aristas_no_manifold=nm_e,
               aristas_borde=bnd, vertices_no_manifold=nm_v,
               pares_autointerseccion=inter // 2, volumen_m3=round(vol, 4))
    bm.free()
    return res


# =============================================================================
# 4. Materiales
# =============================================================================

def principled(name, color, rough=0.5, coat=0.0, sss=0.0, metal=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.15
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.9, 0.35, 0.25)
        b.inputs["Subsurface Scale"].default_value = 0.01
    m.diffuse_color = (*color, 1.0)
    return m


def skin_procedural_material():
    """Piel gruesa y rugosa con manchas de algas (solo para hornear)."""
    m = bpy.data.materials.new("Piel_procedural")
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    bsdf = N.get("Principled BSDF")
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])

    def noise(scale, detail, rough, dist=0.0):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = dist
        L.new(tc.outputs["Object"], n.inputs["Vector"])
        return n

    def ramp(inp, stops):
        r = N.new("ShaderNodeValToRGB")
        L.new(inp, r.inputs[0])
        el = r.color_ramp.elements
        el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
        el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
        for p, c in stops[1:-1]:
            e = el.new(p); e.color = (*c, 1)
        return r

    def mix(a, b, fac, blend="MIX"):
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = blend
        if isinstance(fac, float):
            mx.inputs["Factor"].default_value = fac
        else:
            L.new(fac, mx.inputs["Factor"])
        for sock, v in ((mx.inputs[6], a), (mx.inputs[7], b)):
            if isinstance(v, tuple):
                sock.default_value = (*v, 1)
            else:
                L.new(v, sock)
        return mx.outputs[2]

    def maprange(inp, a, b, c=0.0, d=1.0):
        mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
        L.new(inp, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = a; mr.inputs["From Max"].default_value = b
        mr.inputs["To Min"].default_value = c; mr.inputs["To Max"].default_value = d
        return mr.outputs["Result"]

    n_big = noise(1.3, 4, 0.55, 0.3)
    n_mot = noise(7.0, 8, 0.6)
    n_fine = noise(38.0, 10, 0.65)
    base = ramp(n_mot.outputs["Fac"], [(0.30, (0.085, 0.092, 0.084)), (0.55, (0.135, 0.142, 0.126)),
                                       (0.78, (0.185, 0.188, 0.165))]).outputs[0]
    # parches de algas verdosas (dorso)
    alg_m = ramp(n_big.outputs["Fac"], [(0.45, (0, 0, 0)), (0.62, (1, 1, 1))]).outputs[0]
    dorsal = maprange(sep.outputs["Z"], 0.0, 0.25)
    alg_fac = N.new("ShaderNodeMath"); alg_fac.operation = "MULTIPLY"
    L.new(alg_m, alg_fac.inputs[0]); L.new(dorsal, alg_fac.inputs[1])
    algae = ramp(n_fine.outputs["Fac"], [(0.35, (0.080, 0.110, 0.055)), (0.65, (0.140, 0.170, 0.085))]).outputs[0]
    col = mix(base, algae, alg_fac.outputs[0])
    # vientre mas claro
    belly = maprange(sep.outputs["Z"], -0.05, -0.33, 0.0, 0.55)
    col = mix(col, (0.215, 0.205, 0.185), belly)
    # moteado fino oscuro
    vor = N.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 26.0
    L.new(tc.outputs["Object"], vor.inputs["Vector"])
    spots = maprange(vor.outputs["Distance"], 0.12, 0.02, 0.0, 0.35)
    col = mix(col, (0.055, 0.058, 0.052), spots)
    # vibrisas en el hocico
    vb = N.new("ShaderNodeTexVoronoi"); vb.inputs["Scale"].default_value = 95.0
    L.new(tc.outputs["Object"], vb.inputs["Vector"])
    dots = maprange(vb.outputs["Distance"], 0.16, 0.06)
    muzzle = maprange(sep.outputs["X"], 1.36, 1.44)
    dmul = N.new("ShaderNodeMath"); dmul.operation = "MULTIPLY"
    L.new(dots, dmul.inputs[0]); L.new(muzzle, dmul.inputs[1])
    col = mix(col, (0.03, 0.028, 0.025), dmul.outputs[0])
    L.new(col, bsdf.inputs["Base Color"])
    # rugosidad
    rr = maprange(n_mot.outputs["Fac"], 0.3, 0.7, 0.52, 0.78)
    L.new(rr, bsdf.inputs["Roughness"])
    # relieve: arrugas + poros + pliegues
    wave = N.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 26.0; wave.inputs["Distortion"].default_value = 7.0
    wave.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], wave.inputs["Vector"])
    b1 = N.new("ShaderNodeBump"); b1.inputs["Strength"].default_value = 0.35
    b1.inputs["Distance"].default_value = 0.004
    L.new(n_fine.outputs["Fac"], b1.inputs["Height"])
    pores = N.new("ShaderNodeTexVoronoi"); pores.inputs["Scale"].default_value = 160.0
    L.new(tc.outputs["Object"], pores.inputs["Vector"])
    b2 = N.new("ShaderNodeBump"); b2.inputs["Strength"].default_value = 0.18
    b2.inputs["Distance"].default_value = 0.002
    L.new(pores.outputs["Distance"], b2.inputs["Height"]); L.new(b1.outputs["Normal"], b2.inputs["Normal"])
    b3 = N.new("ShaderNodeBump"); b3.inputs["Strength"].default_value = 0.22
    b3.inputs["Distance"].default_value = 0.003
    L.new(wave.outputs["Fac"], b3.inputs["Height"]); L.new(b2.outputs["Normal"], b3.inputs["Normal"])
    L.new(b3.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def baked_skin_material(img_col, img_rough, img_nrm):
    m = bpy.data.materials.new("Piel")
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N.get("Principled BSDF")
    t1 = N.new("ShaderNodeTexImage"); t1.image = img_col
    t2 = N.new("ShaderNodeTexImage"); t2.image = img_rough; img_rough.colorspace_settings.name = "Non-Color"
    t3 = N.new("ShaderNodeTexImage"); t3.image = img_nrm; img_nrm.colorspace_settings.name = "Non-Color"
    nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    L.new(t1.outputs["Color"], b.inputs["Base Color"])
    L.new(t2.outputs["Color"], b.inputs["Roughness"])
    L.new(t3.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Subsurface Weight"].default_value = 0.04
    b.inputs["Subsurface Radius"].default_value = (0.8, 0.4, 0.3)
    b.inputs["Subsurface Scale"].default_value = 0.01
    b.inputs["Specular IOR Level"].default_value = 0.45
    m.diffuse_color = (0.13, 0.14, 0.12, 1)
    return m


# =============================================================================
# 5. Cuerpo externo
# =============================================================================
FLIP_R0 = np.array([0.80, 0.28, -0.17])
FLIP_T = np.array([0.66, 0.50, -0.50])


def flipper_frames(s):
    r0 = FLIP_R0 * [1, s, 1]; tip = FLIP_T * [1, s, 1]
    a = tip - r0; a /= np.linalg.norm(a)
    t = np.cross(a, [1, 0, 0]); t /= np.linalg.norm(t)
    if t[1] * s < 0:
        t = -t
    a2 = a + np.array([-0.28, 0, 0]); a2 /= np.linalg.norm(a2)
    return r0, a, a2, t


def build_body_field():
    F = Field((-1.68, -0.66, -0.68), (1.62, 0.66, 0.42), 0.01)
    F.set_full(sdf_trunk)
    # Cabeza: craneo, puente del hocico, almohadillas labiales y menton
    F.union(ellipsoid((1.22, 0, 0.0), (0.19, 0.165, 0.155)), 0.07)
    F.union(ellipsoid((1.36, 0, -0.03), (0.15, 0.140, 0.125)), 0.06)
    for s in (-1, 1):
        F.union(ellipsoid((1.45, s * 0.055, -0.075), (0.095, 0.095, 0.105)), 0.04)
    F.union(ellipsoid((1.36, 0, -0.165), (0.11, 0.085, 0.055)), 0.05)
    # Disco oral truncado (frente del hocico, mirando hacia abajo/adelante)
    F.intersect_region(plane((1.535, 0, -0.07), (0.94, 0, -0.34)), (1.28, -0.4, -0.6), (1.62, 0.4, 0.42), 0.03)
    # Aleta caudal: espatula ancha, plana y redondeada
    F.union(ellipsoid((-1.37, 0, 0.062), (0.25, 0.40, 0.040)), 0.07)
    # Aletas pectorales (brazo, antebrazo, mano)
    for s in (-1, 1):
        r0, a, a2, t = flipper_frames(s)
        R1 = frame_from(a, t); R2 = frame_from(a2, t)
        F.union(ellipsoid(r0 + a * 0.08, (0.13, 0.090, 0.075), R1), 0.06)
        F.union(ellipsoid(r0 + a * 0.23, (0.12, 0.095, 0.042), R1), 0.05)
        F.union(ellipsoid(r0 + a * 0.30 + a2 * 0.09, (0.125, 0.125, 0.027), R2), 0.05)
    return F


def sculpt_details(ob):
    """Detalles esculpidos por desplazamiento: ojos, fosas nasales, labios, arrugas."""
    me = ob.data
    co = get_co(me); no = get_normals(me)
    bm = bmesh.new(); bm.from_mesh(me)
    bvh = BVHTree.FromBMesh(bm)
    disp = np.zeros(len(co))
    anchors = {}

    def hit(origin, direction):
        loc, nrm, idx, dist = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
        return np.array(loc), np.array(nrm)

    # Ojos (pequenos, laterales)
    for s in (-1, 1):
        P, Nn = hit((1.30, s * 0.6, 0.035), (0, -s, 0))
        d = np.linalg.norm(co - P, axis=1)
        disp += -0.008 * np.exp(-(d / 0.012) ** 2) + 0.0032 * np.exp(-((d - 0.019) / 0.006) ** 2)
        anchors[f"ojo_{s}"] = (P, Nn)
    # Fosas nasales: hendiduras en semiluna sobre la punta del hocico
    for s in (-1, 1):
        P, Nn = hit((1.475, s * 0.040, 0.6), (0, 0, -1))
        u = np.array([0.85, -s * 0.5, 0.0]); u /= np.linalg.norm(u)   # eje corto
        v = np.cross(Nn, u); v /= np.linalg.norm(v)                   # eje largo
        dv = co - P
        du_, dv_ = dv @ u, dv @ v
        curve = 0.010 * (dv_ / 0.016) ** 2                            # semiluna
        g = np.exp(-((du_ + curve) / 0.0058) ** 2 - (dv_ / 0.018) ** 2)
        rim = np.exp(-((du_ + curve) / 0.012) ** 2 - (dv_ / 0.026) ** 2)
        disp += -0.016 * g + 0.0035 * (rim - g)
        anchors[f"nariz_{s}"] = (P, Nn)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    # Hendidura central del labio superior
    win = np.clip((x - 1.42) / 0.05, 0, 1) * np.exp(-((z + 0.07) / 0.07) ** 2)
    disp += -0.007 * np.exp(-(y / 0.008) ** 2) * win
    # Comisura / linea de la boca bajo las almohadillas labiales
    zm = -0.135 + 0.25 * (x - 1.40)
    mask = np.clip((x - 1.27) / 0.06, 0, 1) * np.exp(-(y / 0.11) ** 4)
    disp += -0.006 * np.exp(-((z - zm) / 0.007) ** 2) * mask
    # Arrugas y pliegues del cuello
    ang = np.arctan2(z - prof("zc", np.clip(x, -1.3, 1.24)), y)
    neck = np.exp(-((x - 1.02) / 0.09) ** 4)
    disp += 0.0020 * np.sin(2 * np.pi * (x - 0.9) / 0.040 + 0.8 * np.sin(5 * ang)) * neck \
        * (0.55 + 0.45 * np.sin(9 * ang + 37 * x))
    # Pliegues en la base de las aletas
    for s in (-1, 1):
        r0, a, a2, t = flipper_frames(s)
        d = np.linalg.norm(co - (r0 + a * 0.05), axis=1)
        disp += 0.0022 * np.sin(d / 0.012 * np.pi) * np.exp(-((d - 0.09) / 0.05) ** 2)
    # Irregularidad organica suave en todo el cuerpo
    disp += 0.0018 * np.sin(6.1 * x + 2.3 * y) * np.sin(7.3 * z + 1.7 * x) \
        + 0.0012 * np.sin(13.7 * x - 4.1 * z) * np.cos(11.3 * y)
    co += no * disp[:, None]
    set_co(me, co)
    bm.free()
    return anchors


def build_body(col):
    log("Cuerpo: campo SDF")
    F = build_body_field()
    log("Cuerpo: surface nets", F.shape)
    v, q = surface_nets(F)
    body = mesh_from_arrays("Manati_Solido", v, q, col)
    log("Cuerpo: remallado voxel", len(v), "vertices")
    remesh_smooth(body, 0.008, smooth_iter=4, smooth_fac=0.5)
    log("Cuerpo: esculpido de detalles")
    anchors = sculpt_details(body)
    decimate_to(body, 70000)
    shade_smooth(body)
    return body, anchors


# =============================================================================
# 6. Ojos, unas y costillas
# =============================================================================

def uv_sphere(name, col, center, radii, R=None, mat=None, seg=24, rings=14):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    S = Matrix.Diagonal((*radii, 1.0))
    Rm = Matrix.Identity(4)
    if R is not None:
        Rm = Matrix(((R[0, 0], R[0, 1], R[0, 2], 0), (R[1, 0], R[1, 1], R[1, 2], 0),
                     (R[2, 0], R[2, 1], R[2, 2], 0), (0, 0, 0, 1)))
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ Rm @ S, verts=bm.verts)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); col.objects.link(ob)
    shade_smooth(ob)
    if mat:
        me.materials.append(mat)
    return ob


def build_eyes_nails(body, anchors, col, m_eye, m_nail):
    parts = {1: [], -1: []}
    for s in (-1, 1):
        P, Nn = anchors[f"ojo_{s}"]
        c = P - Nn * 0.0055
        parts[s].append(uv_sphere(f"Ojo_{s}", col, c, (0.0125,) * 3, mat=m_eye))
    bm = bmesh.new(); bm.from_mesh(body.data)
    bvh = BVHTree.FromBMesh(bm)
    for s in (-1, 1):
        r0, a, a2, t = flipper_frames(s)
        w = np.cross(t, a2)
        for off in (-0.045, -0.012, 0.022):
            o = r0 + a * 0.30 + a2 * 0.155 + w * off + t * 0.3
            loc, nrm, i, d = bvh.ray_cast(Vector(o), Vector(-t))
            if loc is None:
                continue
            P, Nn = np.array(loc), np.array(nrm)
            R = frame_from(a2, Nn)
            parts[s].append(uv_sphere(f"Una_{s}", col, P - Nn * 0.0025, (0.011, 0.009, 0.0038), R,
                                      m_nail, 16, 10))
    bm.free()
    return parts


def rib_points(x0, s, rr):
    pts = []
    th_max, th_min = math.radians(76), math.radians(-62)
    for i in range(12):
        u = i / 11
        th = th_max + (th_min - th_max) * u
        x = x0 - 0.07 * u
        W, Rt, Rb, zc, t = [float(v) for v in cav_profiles(np.array(x))]
        R = Rt if math.sin(th) > 0 else Rb
        f = 1.0 - (rr + 0.010) / max(min(W, R), 0.05)
        pts.append((x, s * W * math.cos(th) * f, zc + R * math.sin(th) * f))
    return pts


def build_ribs(col, m_bone):
    parts = {1: [], -1: []}
    for s in (-1, 1):
        for i, x0 in enumerate(np.linspace(0.80, -0.34, 14)):
            rr = 0.0135
            pts = rib_points(x0, s, rr)
            radii = [1.0 - 0.35 * (k / 11) for k in range(12)]
            parts[s].append(tube_object(f"Costilla_{s}_{i}", pts, rr, col, m_bone, radii, res=4, bevel_res=2))
    return parts


# =============================================================================
# 7. Organos internos
# =============================================================================

def organ_lung(s):
    XA, XB = -0.45, 0.80
    xm, hl = (XA + XB) / 2, (XB - XA) / 2
    def f(x, y, z):
        W, Rt, Rb, zc, _ = cav_profiles(x)
        t = np.sqrt(np.clip(1 - np.abs((x - xm) / hl) ** 2.5, 0, 1))
        yc = s * 0.45 * W; zl = zc + 0.42 * Rt
        return ellipse_sweep(x, y, z, 0.27 * W * t, 0.26 * Rt * t, 0.26 * Rt * t, zl, t > 0.03, yc)
    return f


def build_organs(col, M):
    org = {}
    # --- Pulmones (largos y aplanados, dorsales, en toda la cavidad) ---
    for s, nm in ((1, "Pulmon_izquierdo"), (-1, "Pulmon_derecho")):
        F = Field((-0.48, -0.36 if s < 0 else -0.02, -0.02), (0.83, 0.02 if s < 0 else 0.36, 0.30), 0.006)
        F.set_full(organ_lung(s))
        # lobulaciones suaves
        for xi in np.linspace(-0.3, 0.6, 6):
            W, Rt, Rb, zc, _ = [float(v) for v in cav_profiles(np.array(xi))]
            F.union(ellipsoid((xi, s * 0.45 * W, zc + 0.42 * Rt), (0.09, 0.25 * W, 0.24 * Rt)), 0.03)
        org[nm] = sdf_object(nm, F, col, voxel=0.006, smooth_iter=3, mat=M["Pulmones"], tris=9000)
    # --- Corazon con aorta y tronco pulmonar ---
    F = Field((0.55, -0.13, -0.25), (0.86, 0.13, 0.03), 0.004)
    F.union(ellipsoid((0.70, 0.0, -0.12), (0.080, 0.075, 0.085), rot_y(25)), 0.0)
    F.union(ellipsoid((0.665, 0.012, -0.185), (0.045, 0.045, 0.040)), 0.04)
    F.union(ellipsoid((0.745, -0.050, -0.055), (0.045, 0.042, 0.040)), 0.025)
    F.union(ellipsoid((0.740, 0.050, -0.050), (0.040, 0.040, 0.038)), 0.025)
    F.subtract(capsule((0.775, 0.012, -0.10), (0.655, 0.03, -0.20), 0.006), 0.006)  # surco interventricular
    heart = sdf_object("Corazon", F, col, voxel=0.004, smooth_iter=2, mat=M["Corazon"], tris=9000)
    aorta = tube_object("Aorta", [(0.73, 0.0, -0.07), (0.745, 0.0, 0.0), (0.74, 0.0, 0.065), (0.70, 0.0, 0.11),
                                  (0.63, 0.0, 0.14), (0.52, 0.0, 0.155), (0.38, 0.0, 0.16)], 0.018, col, M["Arterias"])
    pulm = tube_object("Tronco_pulmonar", [(0.72, 0.03, -0.06), (0.735, 0.045, 0.0), (0.73, 0.09, 0.05),
                                           (0.71, 0.13, 0.08)], 0.014, col, M["Venas"])
    org["Corazon"] = join([heart, aorta, pulm], "Corazon")
    # --- Traquea y bronquios (anillos cartilaginosos) ---
    def ringed(pts, n=40):
        P = np.array(pts, float)
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); sl = np.concatenate([[0], np.cumsum(seg)])
        ss = np.linspace(0, sl[-1], n)
        Q = np.stack([np.interp(ss, sl, P[:, i]) for i in range(3)], 1)
        rad = 1.0 + 0.12 * (np.sin(2 * np.pi * ss / 0.014) > 0)
        return Q, rad
    Q, rad = ringed([(0.93, 0, -0.005), (0.86, 0, 0.02), (0.80, 0, 0.045)])
    parts = [tube_object("Traquea", Q, 0.019, col, M["Traquea"], rad, res=1, bevel_res=3)]
    for s in (-1, 1):
        Q, rad = ringed([(0.80, 0, 0.045), (0.75, s * 0.07, 0.075), (0.70, s * 0.12, 0.095)], 30)
        parts.append(tube_object("Bronquio", Q, 0.013, col, M["Traquea"], rad, res=1, bevel_res=3))
    org["Traquea"] = join(parts, "Traquea")
    # --- Higado (lobulado) ---
    F = Field((0.36, -0.30, -0.24), (0.66, 0.30, 0.0), 0.005)
    F.union(ellipsoid((0.53, 0.0, -0.10), (0.075, 0.16, 0.06), rot_y(-20)), 0.0)
    F.union(ellipsoid((0.50, 0.15, -0.115), (0.085, 0.09, 0.065), rot_y(-15)), 0.03)
    F.union(ellipsoid((0.50, -0.155, -0.11), (0.09, 0.095, 0.07), rot_y(-15)), 0.03)
    F.union(ellipsoid((0.45, -0.06, -0.06), (0.05, 0.05, 0.04)), 0.03)
    org["Higado"] = sdf_object("Higado", F, col, voxel=0.005, smooth_iter=2, mat=M["Higado"], tris=7000)
    # --- Estomago con glandula cardiaca ---
    F = Field((0.06, -0.04, -0.24), (0.54, 0.30, 0.08), 0.005)
    P = [(0.46, 0.05, -0.01), (0.41, 0.12, -0.04), (0.34, 0.17, -0.08), (0.26, 0.16, -0.12),
         (0.19, 0.10, -0.14), (0.14, 0.04, -0.15)]
    Rr = [0.040, 0.060, 0.070, 0.065, 0.050, 0.035]
    for i in range(len(P) - 1):
        F.union(capsule(P[i], P[i + 1], Rr[i], Rr[i + 1]), 0.03)
    F.union(ellipsoid((0.38, 0.19, 0.0), (0.035, 0.030, 0.030)), 0.02)
    org["Estomago"] = sdf_object("Estomago", F, col, voxel=0.005, smooth_iter=2, mat=M["Estomago"], tris=6000)
    # --- Intestinos (muy largos: digestion de plantas por fermentacion) ---
    def coil(center, ext, freqs, phases, n, margin):
        s = np.linspace(0, 2 * np.pi, n)
        Pp = np.stack([center[i] + ext[i] * np.sin(freqs[i] * s + phases[i]) for i in range(3)], 1)
        for _ in range(60):
            d = sdf_coelom(Pp[:, 0], Pp[:, 1], Pp[:, 2])
            bad = d > -margin
            if not bad.any():
                break
            zc = prof("zc", Pp[bad, 0])
            Pp[bad, 1] *= 0.96
            Pp[bad, 2] = zc + (Pp[bad, 2] - zc) * 0.96
        return Pp
    Pi = coil((0.03, 0.0, -0.15), (0.17, 0.21, 0.075), (5, 7, 11), (0.3, 1.1, 0.0), 700, 0.03)
    org["Intestino_delgado"] = tube_object("Intestino_delgado", Pi, 0.016, col, M["Intestino_delgado"],
                                           res=2, bevel_res=1)
    Pl = coil((-0.27, 0.0, -0.10), (0.17, 0.19, 0.085), (3, 4, 7), (0.9, 0.2, 0.5), 320, 0.045)
    hau = 1.0 + 0.18 * np.abs(np.sin(np.arange(len(Pl)) * 0.9))  # haustras (saculaciones)
    org["Intestino_grueso"] = tube_object("Intestino_grueso", Pl, 0.028, col, M["Intestino_grueso"], hau,
                                          res=2, bevel_res=2)
    # --- Rinones (lobulados) ---
    for s, nm in ((1, "Rinon_izquierdo"), (-1, "Rinon_derecho")):
        c = np.array((-0.33, s * 0.115, 0.032))
        F = Field(c - 0.12, c + 0.12, 0.004)
        F.union(ellipsoid(c, (0.080, 0.040, 0.028)), 0.0)
        for dx in np.linspace(-0.06, 0.06, 5):
            for dy in (-0.016, 0.016):
                F.union(ellipsoid(c + (dx, dy, 0.006), (0.024, 0.022, 0.024)), 0.012)
        org[nm] = sdf_object(nm, F, col, voxel=0.004, smooth_iter=2, mat=M["Rinones"], tris=5000)
    # --- Cerebro (liso: lisencefalico) ---
    F = Field((1.08, -0.09, -0.04), (1.30, 0.09, 0.11), 0.003)
    for s in (-1, 1):
        F.union(ellipsoid((1.212, s * 0.027, 0.042), (0.060, 0.033, 0.045)), 0.008)
    F.union(ellipsoid((1.160, 0.0, 0.032), (0.028, 0.036, 0.030)), 0.015)
    F.union(capsule((1.15, 0, 0.02), (1.10, 0, 0.055 + 0.0), 0.014), 0.012)
    F.subtract(capsule((1.30, 0, 0.09), (1.13, 0, 0.09), 0.004), 0.004)       # cisura interhemisferica
    org["Cerebro"] = sdf_object("Cerebro", F, col, voxel=0.003, smooth_iter=2, mat=M["Cerebro"], tris=5000)
    # --- Columna vertebral (vertebras individuales) ---
    F = Field((-1.16, -0.07, -0.08), (1.18, 0.07, 0.40), 0.004)
    xs = np.arange(1.10, -1.12, -0.048)
    for x in xs:
        r = float(spine_r(x)) * 0.62
        if r < 0.006:
            continue
        zs = float(spine_z(x))
        F.union(ellipsoid((x, 0, zs), (0.019, r, r)), 0.0)
        F.union(ellipsoid((x - 0.006, 0, zs + r * 0.95), (0.010, 0.007, r * 0.45)), 0.006)
        for s in (-1, 1):
            F.union(ellipsoid((x, s * r * 1.0, zs - r * 0.1), (0.010, r * 0.40, 0.006)), 0.006)
    org["Columna_vertebral"] = sdf_object("Columna_vertebral", F, col, voxel=0.0035, smooth_iter=1,
                                          mat=M["Hueso"], tris=16000)
    return org


ORGAN_INFO = {
    "Cerebro": ("Cerebro", "Pequeño y liso (lisencefálico) en relación con el tamaño del cuerpo. Procesa la enorme sensibilidad táctil de las vibrisas del hocico."),
    "Traquea": ("Tráquea y bronquios", "Conducto corto reforzado por anillos de cartílago que lleva el aire desde las fosas nasales hasta los pulmones."),
    "Pulmon_izquierdo": ("Pulmón izquierdo", "Muy largo y aplanado: recorre casi todo el dorso. Funciona como un chaleco de flotación; regulando el aire el manatí sube o baja."),
    "Pulmon_derecho": ("Pulmón derecho", "Igual de alargado que el izquierdo. El manatí sale a respirar cada 3-5 minutos y en reposo aguanta hasta 20 minutos."),
    "Corazon": ("Corazón", "Grande y de cuatro cámaras, con la aorta (rojo) y el tronco pulmonar (azul). Late despacio, acorde a su metabolismo lento."),
    "Higado": ("Hígado", "Órgano lobulado que procesa los nutrientes absorbidos y almacena energía."),
    "Estomago": ("Estómago", "Estómago simple con una glándula cardíaca accesoria que segrega jugos para digerir plantas acuáticas duras."),
    "Intestino_delgado": ("Intestino delgado", "Parte de un intestino que en total supera los 40 m de largo. Absorbe los nutrientes de las plantas."),
    "Intestino_grueso": ("Intestino grueso", "Con saculaciones (haustras) donde las bacterias fermentan la celulosa de las plantas, como en los caballos."),
    "Rinon_izquierdo": ("Riñón izquierdo", "Riñón lobulado que filtra la sangre y regula la sal y el agua: el manatí vive en agua dulce y salada."),
    "Rinon_derecho": ("Riñón derecho", "Riñón lobulado que filtra la sangre y regula el equilibrio de sal y agua."),
    "Columna_vertebral": ("Columna vertebral", "Solo 6 vértebras cervicales (casi todos los mamíferos tienen 7). Huesos densos y pesados (paquiostosis) que actúan como lastre."),
}


# =============================================================================
# 8. Corte sagital: dos mitades huecas
# =============================================================================

def build_halves(body, cavity, col, M):
    halves = {}
    for s in (1, -1):
        h = body.copy(); h.data = body.data.copy(); col.objects.link(h)
        h.name = "Mitad_izquierda" if s > 0 else "Mitad_derecha"
        me = bpy.data.meshes.new("caja")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation((0, s * 0.5, 0)) @
                            Matrix.Diagonal((4.0, 1.0, 2.0, 1.0)))
        bm.to_mesh(me); bm.free()
        box = bpy.data.objects.new("caja", me); col.objects.link(box)
        me.materials.append(M["Corte"])
        b1 = h.modifiers.new("corte", "BOOLEAN"); b1.operation = "INTERSECT"; b1.object = box
        b1.solver = "EXACT"; b1.material_mode = "TRANSFER"
        b2 = h.modifiers.new("cavidad", "BOOLEAN"); b2.operation = "DIFFERENCE"; b2.object = cavity
        b2.solver = "EXACT"; b2.material_mode = "TRANSFER"
        apply_modifiers(h)
        bpy.data.objects.remove(box); bpy.data.meshes.remove(me)
        shade_smooth(h, sharp_angle=50)
        halves[s] = h
    return halves


# =============================================================================
# 9. Rig y animaciones
# =============================================================================
SPINE_BONES = [
    ("abdomen", (-0.20, 0, 0.00), (0.35, 0, 0.00), "raiz"),
    ("torax", (0.35, 0, 0.00), (0.85, 0, 0.00), "abdomen"),
    ("cuello", (0.85, 0, 0.00), (1.12, 0, -0.01), "torax"),
    ("cabeza", (1.12, 0, -0.01), (1.52, 0, -0.06), "cuello"),
    ("lumbar", (-0.20, 0, 0.01), (-0.65, 0, 0.04), "abdomen"),
    ("cola1", (-0.65, 0, 0.04), (-1.02, 0, 0.06), "lumbar"),
    ("cola2", (-1.02, 0, 0.06), (-1.58, 0, 0.062), "cola1"),
]


def build_rig(col):
    arm = bpy.data.armatures.new("Manati_Rig")
    rig = bpy.data.objects.new("Manati_Rig", arm)
    col.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    root = eb.new("raiz"); root.head = (0, 0, -0.45); root.tail = (0, 0, -0.25); root.use_deform = False
    for n, h, t, p in SPINE_BONES:
        b = eb.new(n); b.head = h; b.tail = t; b.parent = eb[p]
        b.use_connect = (eb[p].tail - b.head).length < 1e-4
    flip = {}
    for s, side in ((1, "L"), (-1, "R")):
        r0, a, a2, t = flipper_frames(s)
        elbow = r0 + a * 0.24
        tip = elbow + a2 * 0.22
        b1 = eb.new(f"aleta_sup.{side}"); b1.head = Vector(r0); b1.tail = Vector(elbow); b1.parent = eb["torax"]
        b2 = eb.new(f"aleta_inf.{side}"); b2.head = Vector(elbow); b2.tail = Vector(tip); b2.parent = b1
        b2.use_connect = True
        flip[side] = (r0, elbow, tip)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return rig


def seg_dist(P, a, b):
    a = np.array(a, float); b = np.array(b, float); ba = b - a
    h = np.clip(((P - a) @ ba) / (ba @ ba), 0, 1)
    return np.linalg.norm(P - (a + h[:, None] * ba), axis=1)


def skin(ob, rig, with_flippers=True):
    co = get_co(ob.data)
    names, D = [], []
    for b in rig.data.bones:
        if not b.use_deform:
            continue
        if b.name.startswith("aleta") and not with_flippers:
            continue
        d = seg_dist(co, b.head_local, b.tail_local)
        if b.name.startswith("aleta"):
            d = d * 1.6 + 0.02
        names.append(b.name); D.append(d)
    D = np.stack(D, 1)
    W = 1.0 / (D + 0.03) ** 5
    idx = np.argsort(-W, 1)[:, 4:]
    np.put_along_axis(W, idx, 0, 1)
    W /= W.sum(1, keepdims=True)
    W[W < 0.015] = 0
    W /= W.sum(1, keepdims=True)
    for j, n in enumerate(names):
        vg = ob.vertex_groups.new(name=n)
        nz = np.nonzero(W[:, j])[0]
        for i in nz:
            vg.add([int(i)], float(W[i, j]), "REPLACE")
    m = ob.modifiers.new("Armature", "ARMATURE"); m.object = rig
    ob.parent = rig


def world_rot(pb, axis, angle):
    B = pb.bone.matrix_local.to_quaternion()
    return B.inverted() @ Quaternion(Vector(axis), angle) @ B


def push_nla(idblock, action, track_name, start=1):
    ad = idblock.animation_data
    tr = ad.nla_tracks.new()
    tr.name = track_name
    st = tr.strips.new(track_name, start, action)
    if hasattr(st, "action_slot") and st.action_slot is None and len(action.slots):
        st.action_slot = action.slots[0]
    st.extrapolation = "HOLD"
    ad.action = None
    return tr


def animate_swim(rig):
    """Ciclo de nado (72 cuadros = 3 s): golpes verticales de la cola en onda
    que viaja hacia atras, cabeceo suave y aletas que reman/estabilizan."""
    rig.animation_data_create()
    act = bpy.data.actions.new("Nadar")
    rig.animation_data.action = act
    pb = rig.pose.bones
    T = 72
    amp = {"torax": 2.0, "cuello": 2.5, "cabeza": 4.0, "abdomen": 2.0, "lumbar": 6.0, "cola1": 11.0, "cola2": 17.0}
    ph = {"cabeza": -0.9, "cuello": -0.6, "torax": -0.3, "abdomen": 0.0, "lumbar": 0.6, "cola1": 1.2, "cola2": 1.8}
    for f in range(1, T + 2, 2):
        w = 2 * math.pi * (f - 1) / T
        for n in amp:
            sgn = 1 if n in ("lumbar", "cola1", "cola2", "abdomen") else -1
            ang = math.radians(amp[n]) * math.sin(w - ph[n]) * sgn
            pb[n].rotation_quaternion = world_rot(pb[n], (0, 1, 0), ang)
            pb[n].keyframe_insert("rotation_quaternion", frame=f)
        # balanceo vertical de todo el cuerpo
        r = pb["raiz"]
        dz = 0.018 * math.sin(w + 0.8)
        r.location = r.bone.matrix_local.to_quaternion().inverted() @ Vector((0, 0, dz))
        r.rotation_quaternion = world_rot(r, (0, 1, 0), math.radians(1.5) * math.sin(w + 0.3))
        r.keyframe_insert("location", frame=f); r.keyframe_insert("rotation_quaternion", frame=f)
        for s, side in ((1, "L"), (-1, "R")):
            up = pb[f"aleta_sup.{side}"]; lo = pb[f"aleta_inf.{side}"]
            q1 = Quaternion((0, 1, 0), math.radians(14) * math.sin(w + 0.4 * s)) @ \
                Quaternion((1, 0, 0), s * math.radians(7) * math.sin(w + 1.2))
            B = up.bone.matrix_local.to_quaternion()
            up.rotation_quaternion = B.inverted() @ q1 @ B
            lo.rotation_quaternion = world_rot(lo, (0, 1, 0), math.radians(10) * math.sin(w - 0.8 + 0.4 * s))
            up.keyframe_insert("rotation_quaternion", frame=f)
            lo.keyframe_insert("rotation_quaternion", frame=f)
    return push_nla(rig, act, "Nadar")


OPEN_SHIFT, OPEN_ANGLE, OPEN_LIFT, OPEN_PIVOT_Z = 0.36, 62.0, 0.16, -0.42
OPEN_KEYS = ["Abrir_1", "Abrir_2", "Abrir_3"]   # 3 etapas: el giro no se deforma


def open_offset(co, s, frac=1.0):
    """Posicion de la mitad s (+1 izq., -1 der.) abierta una fraccion 'frac':
    giro hacia afuera sobre el eje longitudinal del vientre (como un libro que
    se abre) + traslacion lateral y elevacion."""
    a = math.radians(OPEN_ANGLE * frac) * s
    y, z = co[:, 1], co[:, 2] - OPEN_PIVOT_Z
    c, sn = math.cos(a), math.sin(a)
    new = co.copy()
    new[:, 1] = c * y + sn * z + s * OPEN_SHIFT * frac
    new[:, 2] = -sn * y + c * z + OPEN_PIVOT_Z + OPEN_LIFT * frac
    return new


def add_open_key(ob, s):
    ob.shape_key_add(name="Basis", from_mix=False)
    co = get_co(ob.data)
    for i, n in enumerate(OPEN_KEYS):
        k = ob.shape_key_add(name=n, from_mix=False)
        k.data.foreach_set("co", open_offset(co, s, (i + 1) / len(OPEN_KEYS)).astype(np.float32).ravel())


def open_weights(t):
    """Pesos de los morph targets para una apertura t en [0,1] (interpolacion por tramos)."""
    n = len(OPEN_KEYS); w = [0.0] * n
    x = max(0.0, min(1.0, t)) * n
    i = min(int(x), n - 1); u = x - i
    if i == 0:
        w[0] = u
    else:
        w[i - 1] = 1 - u; w[i] = u
    if t >= 1:
        w = [0.0] * n; w[-1] = 1.0
    return w


def animate_open(piel):
    key = piel.data.shape_keys
    key.animation_data_create()
    act = bpy.data.actions.new("Abrir")
    key.animation_data.action = act
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    for f in range(1, 50, 4):
        t = (f - 1) / 48
        for n, wv in zip(OPEN_KEYS, open_weights(t)):
            kb = key.key_blocks[n]; kb.value = wv; kb.keyframe_insert("value", frame=f)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    for n in OPEN_KEYS:
        key.key_blocks[n].value = 0.0
    return push_nla(key, act, "Abrir")


# =============================================================================
# 10. Horneado de texturas
# =============================================================================

def bake_skin(body):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    sc.render.bake.margin = 16
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    proc = skin_procedural_material()
    body.data.materials.clear(); body.data.materials.append(proc)
    nt = proc.node_tree
    imgs = {}
    for key, btype, nonc in (("color", "DIFFUSE", False), ("rugosidad", "ROUGHNESS", True), ("normal", "NORMAL", True)):
        img = bpy.data.images.new(f"manati_{key}", BAKE_RES, BAKE_RES, alpha=False)
        if nonc:
            img.colorspace_settings.name = "Non-Color"
        node = nt.nodes.new("ShaderNodeTexImage"); node.image = img
        for n in nt.nodes:
            n.select = False
        node.select = True; nt.nodes.active = node
        log("Horneando", key)
        if btype == "DIFFUSE":
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_clear=True)
        elif btype == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", use_clear=True)
        else:
            bpy.ops.object.bake(type=btype, use_clear=True)
        path = os.path.join(TEX_DIR, f"manati_{key}.png")
        img.filepath_raw = path; img.file_format = "PNG"; img.save()
        img.filepath = path
        nt.nodes.remove(node)
        imgs[key] = img
    mat = baked_skin_material(imgs["color"], imgs["rugosidad"], imgs["normal"])
    body.data.materials.clear(); body.data.materials.append(mat)
    return mat


# =============================================================================
# 11. Estudio fotografico y renders
# =============================================================================

def build_studio(col):
    sc = bpy.context.scene
    floor_z = -0.95
    prof_pts = [(6.0, 0.0)]
    for i in range(1, 13):
        a = (i / 12) * math.pi / 2
        prof_pts.append((6.0 + 4.0 * math.sin(a), 4.0 * (1 - math.cos(a))))
    prof_pts.append((10.0, 14.0))
    bm = bmesh.new()
    seg = 96
    rows = []
    for j in range(seg):
        ang = 2 * math.pi * j / seg
        rows.append([bm.verts.new((r * math.cos(ang), r * math.sin(ang), floor_z + h)) for r, h in prof_pts])
    for j in range(seg):
        a, b = rows[j], rows[(j + 1) % seg]
        for i in range(len(prof_pts) - 1):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    center = bm.verts.new((0, 0, floor_z))
    for j in range(seg):
        bm.faces.new((center, rows[j][0], rows[(j + 1) % seg][0]))
    me = bpy.data.meshes.new("Estudio_fondo"); bm.to_mesh(me); bm.free()
    for f in me.polygons:
        f.use_smooth = True
    ob = bpy.data.objects.new("Estudio_fondo", me); col.objects.link(ob)
    bg = principled("Fondo_estudio", (0.11, 0.17, 0.20), rough=0.9, spec=0.2)
    me.materials.append(bg)
    w = bpy.data.worlds.new("Mundo"); sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.06, 0.07, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    tgt = bpy.data.objects.new("Objetivo_luces", None); col.objects.link(tgt)
    tgt.location = (0.1, 0, -0.05)

    def area(name, loc, size, energy, color=(1, 1, 1), shape="RECTANGLE", sy=None):
        ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.color = color
        ld.shape = shape; ld.size = size; ld.size_y = sy or size
        lo = bpy.data.objects.new(name, ld); col.objects.link(lo); lo.location = loc
        c = lo.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
        return lo
    area("Luz_principal", (3.2, -3.4, 3.6), 2.6, 520, (1.0, 0.97, 0.92))
    area("Luz_relleno", (-2.8, -4.2, 1.2), 4.0, 150, (0.92, 0.96, 1.0))
    area("Luz_contra", (-3.2, 3.6, 3.2), 2.0, 600, (0.82, 0.90, 1.0))
    area("Luz_cenital", (0.0, 0.0, 4.5), 3.5, 130, (1, 1, 1), "RECTANGLE", 1.5)
    cam_d = bpy.data.cameras.new("Camara"); cam_d.lens = 50
    cam = bpy.data.objects.new("Camara", cam_d); col.objects.link(cam)
    ctgt = bpy.data.objects.new("Objetivo_camara", None); col.objects.link(ctgt)
    c = cam.constraints.new("TRACK_TO"); c.target = ctgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    sc.camera = cam
    return cam, ctgt


def render_views(cam, ctgt, rig, piel, mode):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = False
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.exposure = -0.35
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.image_settings.file_format = "PNG"
    key_ad = piel.data.shape_keys.animation_data
    tracks = list(rig.animation_data.nla_tracks) + list(key_ad.nla_tracks)
    kbs = piel.data.shape_keys.key_blocks

    def pose(open_v=0.0, swim_frame=None):
        for t in tracks:
            t.mute = True
        if swim_frame is not None:
            rig.animation_data.nla_tracks["Nadar"].mute = False
            sc.frame_set(swim_frame)
        else:
            for pb in rig.pose.bones:
                pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
            sc.frame_set(1)
        for n, wv in zip(OPEN_KEYS, open_weights(open_v)):
            kbs[n].value = wv

    views = [
        ("manati_render.png", (3.4, -4.4, 1.45), (0.05, 0, -0.08), 50, 0.0, None, True),
        ("renders/vista_lateral.png", (0.0, -6.4, 0.15), (0.0, 0, -0.08), 50, 0.0, None, False),
        ("renders/vista_frontal.png", (4.6, -1.6, 0.35), (0.3, 0, -0.10), 50, 0.0, None, False),
        ("renders/vista_superior.png", (0.0, -0.4, 6.6), (0.0, 0, 0.0), 50, 0.0, None, False),
        ("renders/vista_trasera.png", (-4.4, -3.2, 1.7), (0.0, 0, -0.05), 50, 0.0, None, False),
        ("renders/detalle_cabeza.png", (2.55, -1.35, 0.30), (1.32, 0, -0.04), 85, 0.0, None, False),
        ("renders/nadando.png", (3.4, -4.4, 1.45), (0.05, 0, -0.08), 50, 0.0, 19, False),
        ("renders/abierto_organos.png", (2.6, -4.6, 3.4), (0.05, 0, -0.12), 45, 1.0, None, False),
        ("renders/abierto_superior.png", (0.1, -1.2, 6.8), (0.05, 0, -0.1), 45, 1.0, None, False),
        ("renders/abierto_lateral.png", (0.3, -6.2, 2.2), (0.05, 0, -0.10), 45, 1.0, None, False),
    ]
    for fn, loc, tg, lens, op, swim, hero in views:
        if mode == "preview":
            sc.render.resolution_x, sc.render.resolution_y = 800, 450
            sc.cycles.samples = 16
        else:
            sc.render.resolution_x, sc.render.resolution_y = (1920, 1080) if hero else (1280, 720)
            sc.cycles.samples = 160 if hero else 64
        sc.render.resolution_percentage = 100
        cam.location = loc; ctgt.location = tg; cam.data.lens = lens
        pose(op, swim)
        sc.render.filepath = os.path.join(OUT, fn)
        log("Render", fn)
        bpy.ops.render.render(write_still=True)
    for t in tracks:
        t.mute = False
    for n in OPEN_KEYS:
        kbs[n].value = 0.0
    sc.frame_set(1)


# =============================================================================
# 12. Exportacion y verificacion
# =============================================================================

def write_stl(ob, path, scale=1.0):
    """STL binario (triangulos con normales) a partir de la malla del objeto."""
    me = ob.data
    me.calc_loop_triangles()
    co = get_co(me) * scale
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    T = co[tri.reshape(-1, 3)].astype(np.float32)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(T), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = n; rec["v"] = T
    with open(path, "wb") as f:
        f.write(b"Manati antillano - Trichechus manatus - escala 1:10 mm".ljust(80, b" "))
        f.write(struct.pack("<I", len(T)))
        f.write(rec.tobytes())


def verify_stl(path):
    """Relee el STL y comprueba que la malla sea cerrada (cada arista en 2 triangulos)."""
    with open(path, "rb") as f:
        f.read(80); n = struct.unpack("<I", f.read(4))[0]
        rec = np.frombuffer(f.read(), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n)
    V = rec["v"].reshape(-1, 3)
    uniq, inv = np.unique(np.round(V, 5), axis=0, return_inverse=True)
    F = inv.reshape(-1, 3)
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(E, axis=0, return_counts=True)
    ext = uniq.max(0) - uniq.min(0)
    return {"triangulos": int(n), "vertices": int(len(uniq)), "aristas_no_2_caras": int((cnt != 2).sum()),
            "tamano_mm": [round(float(x), 1) for x in ext], "bytes": os.path.getsize(path)}


def glb_summary(path):
    with open(path, "rb") as f:
        data = f.read()
    ln = struct.unpack_from("<I", data, 12)[0]
    js = json.loads(data[20:20 + ln])
    return {
        "tamano_MB": round(len(data) / 1e6, 2),
        "nodos": len(js.get("nodes", [])),
        "mallas": [m.get("name") for m in js.get("meshes", [])],
        "morph_targets": {m.get("name"): len(m["primitives"][0].get("targets", [])) for m in js.get("meshes", [])},
        "skins": len(js.get("skins", [])),
        "animaciones": [(a.get("name"), len(a.get("channels", []))) for a in js.get("animations", [])],
        "materiales": [m.get("name") for m in js.get("materials", [])],
        "texturas": len(js.get("images", [])),
    }


def main():
    clean_scene()
    root = bpy.context.scene.collection
    c_model = new_collection("Manati")
    c_org = new_collection("Organos", c_model)
    c_print = new_collection("Impresion_3D")
    c_tmp = new_collection("Temporal")
    c_studio = new_collection("Estudio")

    M = {
        "Corte": principled("Corte_musculo", (0.26, 0.040, 0.034), 0.50, coat=0.25),
        "Cavidad": principled("Cavidad_corporal", (0.44, 0.115, 0.095), 0.35, coat=0.5),
        "Ojo": principled("Ojo", (0.015, 0.012, 0.010), 0.05, coat=1.0),
        "Una": principled("Unas", (0.20, 0.18, 0.15), 0.40),
        "Hueso": principled("Hueso", (0.80, 0.74, 0.60), 0.55),
        "Costillas": principled("Costillas", (0.80, 0.74, 0.60), 0.55),
        "Pulmones": principled("Pulmones", (0.66, 0.24, 0.27), 0.50, coat=0.3, sss=0.1),
        "Corazon": principled("Corazon", (0.40, 0.035, 0.045), 0.35, coat=0.6),
        "Arterias": principled("Arterias", (0.62, 0.07, 0.07), 0.35, coat=0.5),
        "Venas": principled("Venas", (0.12, 0.18, 0.55), 0.35, coat=0.5),
        "Traquea": principled("Traquea", (0.80, 0.62, 0.52), 0.45),
        "Higado": principled("Higado", (0.30, 0.055, 0.045), 0.30, coat=0.7),
        "Estomago": principled("Estomago", (0.70, 0.36, 0.28), 0.45, coat=0.4),
        "Intestino_delgado": principled("Intestino_delgado", (0.80, 0.40, 0.33), 0.42, coat=0.45),
        "Intestino_grueso": principled("Intestino_grueso", (0.52, 0.26, 0.15), 0.42, coat=0.45),
        "Rinones": principled("Rinones", (0.42, 0.10, 0.08), 0.35, coat=0.5),
        "Cerebro": principled("Cerebro", (0.78, 0.52, 0.48), 0.5, coat=0.3),
    }

    body, anchors = build_body(c_print)
    log("Cuerpo listo:", len(body.data.vertices), "vertices")

    log("Cavidad corporal")
    Fc = Field((-1.20, -0.45, -0.45), (1.32, 0.45, 0.40), 0.008)
    Fc.set_full(sdf_cavity_all)
    cavity = sdf_object("Cavidad", Fc, c_tmp, voxel=0.008, smooth_iter=2, mat=M["Cavidad"], tris=16000)

    log("Horneado de textura de piel")
    skin_mat = bake_skin(body)

    log("Ojos, unas, costillas")
    acc = build_eyes_nails(body, anchors, c_tmp, M["Ojo"], M["Una"])
    ribs = build_ribs(c_tmp, M["Costillas"])

    log("Corte sagital en dos mitades")
    halves = build_halves(body, cavity, c_tmp, M)
    for s in (1, -1):
        halves[s] = join([halves[s]] + acc[s] + ribs[s], halves[s].name)
        add_open_key(halves[s], s)
    piel = join([halves[1], halves[-1]], "Manati_Piel")
    for c in list(piel.users_collection):
        c.objects.unlink(piel)
    c_model.objects.link(piel)
    for o in list(c_tmp.objects):
        bpy.data.objects.remove(o)

    log("Organos internos")
    org = build_organs(c_org, M)
    # comprobacion: todos los organos dentro de la cavidad
    fit = {}
    for n, o in org.items():
        co = get_co(o.data)
        fit[n] = round(float(sdf_cavity_all(co[:, 0], co[:, 1], co[:, 2]).max()), 4)
    log("Holgura organos (max SDF cavidad, <0 = dentro):", fit)
    for n, o in org.items():
        if n in ORGAN_INFO:
            o["nombre"], o["descripcion"] = ORGAN_INFO[n]

    log("Vertices:", {o.name: len(o.data.vertices) for o in [piel] + list(org.values())})
    log("Rig y pesos")
    rig = build_rig(c_model)
    skin(piel, rig, True)
    for o in org.values():
        skin(o, rig, False)
    animate_swim(rig)
    animate_open(piel)
    piel["nombre"] = "Piel"
    piel["descripcion"] = "Piel gruesa y rugosa (hasta 5 cm) que suele cubrirse de algas. Pelos dispersos y vibrisas sensoriales."

    # cuerpo solido (STL) oculto en renders/visor
    body.hide_render = True
    body.hide_set(True)

    cam, ctgt = build_studio(c_studio)

    # --- Guardar .blend
    bpy.context.scene.frame_set(1)
    bpy.ops.file.pack_all()
    blend = os.path.join(OUT, "manati.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    log("Guardado", blend)

    # --- Exportar GLB (piel + organos + rig + animaciones)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig, piel] + list(org.values()):
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    # el GLB va directo a la plataforma web Mar de Vida Panamá
    glb = os.path.normpath(os.path.join(OUT, "..", "..", "..", "sitio", "modelos", "manati", "manati.glb"))
    os.makedirs(os.path.dirname(glb), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=glb, export_format="GLB", use_selection=True, export_yup=True,
        export_apply=False, export_skins=True, export_all_influences=False,
        export_morph=True, export_morph_normal=True, export_animations=True,
        export_animation_mode="NLA_TRACKS", export_merge_animation="NLA_TRACK",
        export_image_format="JPEG", export_image_quality=88, export_extras=True,
        export_cameras=False, export_lights=False, export_materials="EXPORT")
    log("GLB:", glb_summary(glb))

    # --- Exportar OBJ (modelo completo cerrado, con materiales)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [piel] + list(org.values()):
        o.select_set(True)
    bpy.context.view_layer.objects.active = piel
    bpy.ops.wm.obj_export(filepath=os.path.join(OUT, "manati.obj"), export_selected_objects=True,
                          apply_modifiers=True, export_materials=True, path_mode="STRIP",
                          export_uv=True, export_normals=True, export_animation=False)
    # las texturas viven en texturas/: rutas relativas en el .mtl
    mtl = os.path.join(OUT, "manati.mtl")
    with open(mtl, encoding="utf-8") as f:
        txt = f.read()
    for k in ("color", "rugosidad", "normal"):
        txt = txt.replace(f" manati_{k}.png", f" texturas/manati_{k}.png")
    with open(mtl, "w", encoding="utf-8") as f:
        f.write(txt)

    # --- Exportar STL (solido cerrado, escala 1:10 en mm = 315 mm)
    body.hide_set(False)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True); bpy.context.view_layer.objects.active = body
    rep = manifold_report(body)
    log("STL comprobacion:", rep)
    stl_path = os.path.join(OUT, "manati.stl")
    write_stl(body, stl_path, scale=100.0)
    rep["stl_reimportado"] = verify_stl(stl_path)
    log("STL reimportado:", rep["stl_reimportado"])
    body.hide_set(True)
    with open(os.path.join(OUT, "renders", "verificacion.json"), "w", encoding="utf-8") as f:
        json.dump({"stl": rep, "glb": glb_summary(glb), "holgura_organos": fit}, f, indent=2, ensure_ascii=False)

    if RENDER_MODE != "none":
        render_views(cam, ctgt, rig, piel, RENDER_MODE)
    log("FIN")


if __name__ == "__main__":
    main()
