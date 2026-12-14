"""
capturas_proceso.py — Genera las capturas del proceso de modelado para la
documentacion (etapas de la malla, primitivas, rig, pesos, nado, apertura...).

Uso: blender -b --factory-startup -P documentacion/capturas_proceso.py
Reutiliza las funciones de ../modelar_manati.py y abre ../manati.blend.
"""
import bpy, bmesh, os, sys, math, importlib.util
import numpy as np
from mathutils import Vector, Matrix

DOC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DOC)
CAP = os.path.join(DOC, "capturas")
os.makedirs(CAP, exist_ok=True)

spec = importlib.util.spec_from_file_location("mm", os.path.join(ROOT, "modelar_manati.py"))
mm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mm)

RES = (1200, 700)


def setup_workbench(color="MATERIAL", xray=False, alpha=0.35, bg=(0.93, 0.95, 0.96)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.resolution_percentage = 100
    sc.display.render_aa = "8"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = color
    sh.single_color = (0.62, 0.64, 0.62)
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_specular_highlight = True
    sh.show_xray = xray
    sh.xray_alpha = alpha
    sh.show_shadows = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("W")
    sc.world.color = bg
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"


def camera(loc, target, lens=50):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("CamDoc")
    if cam is None:
        cam = bpy.data.objects.new("CamDoc", bpy.data.cameras.new("CamDoc"))
        sc.collection.objects.link(cam)
    cam.data.lens = lens
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam


def shot(name, loc, target, lens=50):
    camera(loc, target, lens)
    bpy.context.scene.render.filepath = os.path.join(CAP, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("captura", name, flush=True)


def only(objs):
    keep = set(o.name for o in objs)
    for o in bpy.context.scene.objects:
        if o.type in ("MESH", "CURVE", "ARMATURE", "EMPTY", "LIGHT"):
            o.hide_render = o.name not in keep


def flat_mat(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    return m


def with_wire(ob, col, thick=0.0012):
    w = ob.copy(); w.data = ob.data.copy(); col.objects.link(w)
    mod = w.modifiers.new("w", "WIREFRAME"); mod.thickness = thick; mod.use_replace = True
    w.data.materials.clear(); w.data.materials.append(flat_mat("alambre", (0.05, 0.08, 0.1)))
    return w


# --- Vistas comunes
V34 = ((3.4, -4.4, 1.45), (0.05, 0, -0.08), 50)
VLAT = ((0.0, -6.4, 0.15), (0.0, 0, -0.08), 50)
VHEAD = ((2.55, -1.35, 0.30), (1.32, 0, -0.04), 85)
VTOP = ((0.01, -0.3, 6.6), (0.0, 0, 0.0), 50)

# =============================================================================
# A. Etapas de construccion de la malla
# =============================================================================
mm.clean_scene()
col = bpy.context.scene.collection
setup_workbench("MATERIAL")
gray = flat_mat("gris", (0.62, 0.64, 0.62))

# A0. primitivas del campo SDF (se registran al construir el campo)
rec = []
_orig = mm.ellipsoid
def _rec(c, r, R=None):
    rec.append((np.array(c, float), np.array(r, float), R))
    return _orig(c, r, R)
mm.ellipsoid = _rec
F = mm.build_body_field()
mm.ellipsoid = _orig

v, q = mm.surface_nets(F)
raw = mm.mesh_from_arrays("SDF_crudo", v, q, col)
raw.data.materials.append(gray)

palette = [(0.95, 0.45, 0.30), (0.30, 0.65, 0.95), (0.95, 0.80, 0.25), (0.45, 0.85, 0.45), (0.80, 0.45, 0.90)]
prims = []
for i, (c, r, R) in enumerate(rec):
    o = mm.uv_sphere(f"prim{i}", col, c, r, R, flat_mat(f"p{i}", palette[i % len(palette)]), 32, 16)
    prims.append(o)
rings = []
ring_mat = flat_mat("anillos", (0.10, 0.45, 0.55))
for x in np.arange(-1.28, 1.24, 0.12):
    W, Rt, Rb, zc = [float(mm.prof(n, x)) for n in ("W", "Rt", "Rb", "zc")]
    pts = []
    for k in range(49):
        a = 2 * math.pi * k / 48
        R_ = Rt if math.sin(a) > 0 else Rb
        pts.append((x, W * math.cos(a), zc + R_ * math.sin(a)))
    rings.append(mm.tube_object(f"anillo{x:.2f}", pts, 0.006, col, ring_mat, res=1, bevel_res=1, cap=False))
only(prims + rings)
shot("01_primitivas_sdf", *V34)
only(rings + [raw])
setup_workbench("MATERIAL", xray=True, alpha=0.45)
shot("02_perfiles_tronco", *VLAT)
setup_workbench("MATERIAL")

# A1. SDF crudo (surface nets) con alambre
w_raw = with_wire(raw, col, 0.0015)
only([raw, w_raw]); shot("03_surface_nets_crudo", *VHEAD)

# A2. remallado voxel + suavizado
rem = raw.copy(); rem.data = raw.data.copy(); col.objects.link(rem)
mm.remesh_smooth(rem, 0.008, smooth_iter=4, smooth_fac=0.5)
w_rem = with_wire(rem, col)
only([rem, w_rem]); shot("04_remallado_voxel", *VHEAD)

# A3. esculpido procedural de detalles
sc_ = rem.copy(); sc_.data = rem.data.copy(); col.objects.link(sc_)
mm.sculpt_details(sc_)
mm.shade_smooth(sc_)
only([sc_]); shot("05_esculpido_detalles", *VHEAD)
rem_s = rem; mm.shade_smooth(rem_s)
only([rem_s]); shot("05b_sin_detalles", *VHEAD)

# A4. malla final decimada
fin = sc_.copy(); fin.data = sc_.data.copy(); col.objects.link(fin)
mm.decimate_to(fin, 70000); mm.shade_smooth(fin)
w_fin = with_wire(fin, col, 0.0011)
only([fin, w_fin]); shot("06_malla_final_alambre", *V34)
only([fin]); shot("07_malla_final_superior", *VTOP)

# =============================================================================
# B. Escena final (manati.blend)
# =============================================================================
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "manati.blend"))
sc = bpy.context.scene
col = sc.collection
rig = bpy.data.objects["Manati_Rig"]
piel = bpy.data.objects["Manati_Piel"]
organs = [o for o in bpy.data.collections["Organos"].objects]
tracks = list(rig.animation_data.nla_tracks) + list(piel.data.shape_keys.animation_data.nla_tracks)
kbs = piel.data.shape_keys.key_blocks


def rest(open_t=0.0, swim=None):
    for t in tracks:
        t.mute = True
    if swim is not None:
        rig.animation_data.nla_tracks["Nadar"].mute = False
        sc.frame_set(swim)
    else:
        for pb in rig.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
        sc.frame_set(1)
    for n, wv in zip(mm.OPEN_KEYS, mm.open_weights(open_t)):
        kbs[n].value = wv
    bpy.context.view_layer.update()


setup_workbench("TEXTURE")
rest()
only([piel]); shot("08_piel_texturizada", *V34)

# B1. organos solos
setup_workbench("MATERIAL", bg=(0.10, 0.16, 0.19))
only(organs)
shot("09_organos_lateral", (0.15, -3.6, 0.25), (0.15, 0, -0.02), 50)
shot("10_organos_34", (2.2, -2.4, 1.6), (0.15, 0, -0.02), 50)

# B2. corte: mitades sin organos
setup_workbench("MATERIAL")
rest(1.0)
only([piel]); shot("11_mitades_corte", (0.1, -1.2, 6.8), (0.05, 0, -0.1), 45)
rest(0.0)

# B3. esqueleto del rig (huesos como conos) sobre la piel en rayos X
bones_obj = []
bm_mat = flat_mat("hueso_rig", (1.0, 0.55, 0.1))
for b in rig.data.bones:
    h, t = b.head_local, b.tail_local
    L = (t - h).length
    me = bpy.data.meshes.new("b"); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=max(0.018, L * 0.12), radius2=0.004, depth=L)
    q = (t - h).normalized().to_track_quat("Z", "Y")
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation((h + t) / 2) @ q.to_matrix().to_4x4())
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("rig_" + b.name, me); col.objects.link(o)
    me.materials.append(bm_mat); bones_obj.append(o)
setup_workbench("MATERIAL", xray=True, alpha=0.30)
only([piel] + bones_obj)
shot("12_rig_huesos", *VLAT)
shot("12b_rig_huesos_34", *V34)

# B4. pesos de skin como colores de vertice
bone_cols = {"abdomen": (0.9, 0.3, 0.3), "torax": (0.95, 0.75, 0.2), "cuello": (0.3, 0.8, 0.4), "cabeza": (0.2, 0.6, 0.95),
             "lumbar": (0.75, 0.35, 0.9), "cola1": (0.2, 0.85, 0.85), "cola2": (0.95, 0.45, 0.75),
             "aleta_sup.L": (1, 1, 1), "aleta_inf.L": (0.4, 0.4, 0.4), "aleta_sup.R": (1, 1, 1), "aleta_inf.R": (0.4, 0.4, 0.4)}
me = piel.data
nv = len(me.vertices)
C = np.zeros((nv, 3))
for v_ in me.vertices:
    for g in v_.groups:
        n = piel.vertex_groups[g.group].name
        C[v_.index] += np.array(bone_cols.get(n, (0, 0, 0))) * g.weight
attr = me.color_attributes.new("pesos", "FLOAT_COLOR", "POINT")
attr.data.foreach_set("color", np.hstack([C, np.ones((nv, 1))]).astype(np.float32).ravel())
me.color_attributes.active_color = attr
setup_workbench("VERTEX")
only([piel]); shot("13_pesos_skin", *VLAT)

# B5. secuencia de nado
setup_workbench("TEXTURE")
for i, f in enumerate((1, 19, 37, 55)):
    rest(0.0, swim=f)
    only([piel]); shot(f"14_nado_f{f:02d}", (0.0, -6.0, 0.1), (0.0, 0, 0.0), 50)

# B6. secuencia de apertura
for i, t in enumerate((0.0, 0.33, 0.66, 1.0)):
    rest(t)
    only([piel] + organs)
    shot(f"15_apertura_{int(t * 100):03d}", (2.6, -4.6, 3.4), (0.05, 0, -0.12), 45)
print("FIN capturas", flush=True)
