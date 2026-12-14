"""
Exporta los modelos del cangrejo de Blender a GLB para la web.

Uso (desde la carpeta del proyecto):
    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --python herramientas/exportar_cangrejo.py
    (opcional, solo algunos pasos)  ... --python herramientas/exportar_cangrejo.py -- normal organos foto

Genera:
    sitio/modelos/cangrejo/cangrejo.glb          modelo normal con animaciones Idle_Cangrejo y Baile_CrabRave
    sitio/modelos/cangrejo/cangrejo-organos.glb  cangrejo diseccionado con caparazon, organos y sus animaciones

Solo se exporta el animal (sin playa, palmeras, mesa ni instrumentos), porque el
escenario lo pone la página web.
"""
import os
import bpy

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FUENTES = os.path.join(RAIZ, "recursos", "blender", "cangrejo")
SALIDA = os.path.join(RAIZ, "sitio", "modelos", "cangrejo")
TEXTURA_MAX = 2048  # px; la textura original se reduce para que la página cargue rápido

# Organos que se exportan en el modelo anatómico (los *_respaldo son copias de seguridad y no se exportan)
ORGANOS = [
    "Caparazon_Dorsal", "Corazon", "Branquias.L", "Branquias.R", "Estomago", "Hepatopancreas",
    "Intestino", "Gonadas", "Ganglio_Cerebroideo", "Ganglio_Toracico_Abdominal", "Nervios", "Piso_Cavidad",
]


def reducir_texturas():
    for img in bpy.data.images:
        if img.size[0] > TEXTURA_MAX or img.size[1] > TEXTURA_MAX:
            escala = TEXTURA_MAX / max(img.size)
            img.scale(int(img.size[0] * escala), int(img.size[1] * escala))


def simplificar_materiales():
    """Los materiales de los órganos usan rampas de color procedurales que glTF no entiende.
    Se reemplazan por el color promedio de la rampa para que el color llegue a la web."""
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.bl_idname != "ShaderNodeBsdfPrincipled":
                continue
            entrada = n.inputs["Base Color"]
            if not entrada.is_linked or entrada.links[0].from_node.bl_idname != "ShaderNodeValToRGB":
                continue
            rampa = entrada.links[0].from_node.color_ramp.elements
            color = [sum(e.color[i] for e in rampa) / len(rampa) for i in range(4)]
            m.node_tree.links.remove(entrada.links[0])
            entrada.default_value = color


def seleccionar(nombres):
    bpy.ops.object.select_all(action="DESELECT")
    for n in nombres:
        ob = bpy.data.objects[n]
        ob.hide_set(False)
        ob.hide_viewport = False
        ob.hide_render = False
        ob.select_set(True)


def exportar(ruta, **extra):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=ruta,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        **{"export_animations": True, "export_skins": True, **extra},
        export_lights=False,
        export_cameras=False,
        export_image_format="JPEG",
        export_jpeg_quality=85,
    )
    print("EXPORTADO", ruta, os.path.getsize(ruta) // 1024, "KB")


def modelo_normal():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(FUENTES, "cangrejo-baile.blend"))
    # Trae la animación de reposo desde el otro archivo
    with bpy.data.libraries.load(os.path.join(FUENTES, "cangrejo-reposo.blend"), link=False) as (src, dst):
        dst.actions = [a for a in src.actions if a == "Idle_Cangrejo"]
    for a in bpy.data.actions:
        a.use_fake_user = True
    rig = bpy.data.objects["Rig_Cangrejo"]
    rig.animation_data.action = bpy.data.actions["Idle_Cangrejo"]
    bpy.context.scene.frame_set(1)
    reducir_texturas()
    seleccionar(["Rig_Cangrejo", "Object_4"])
    exportar(
        os.path.join(SALIDA, "cangrejo.glb"),
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
    )


def modelo_organos():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(FUENTES, "cangrejo-organos.blend"))
    bpy.context.scene.frame_set(1)  # fotograma 1: caparazón puesto y órganos en su sitio
    reducir_texturas()
    simplificar_materiales()
    seleccionar(["Rig_Cangrejo", "Cangrejo_Diseccionado", "Organos_Raiz"] + ORGANOS)
    # Sin animaciones de Blender: la web abre el caparazón y separa cada órgano por su cuenta,
    # para que todo quede encuadrado alrededor del cangrejo (en Blender se van a la bandeja).
    exportar(
        os.path.join(SALIDA, "cangrejo-organos.glb"),
        export_animations=False,
        export_skins=True,
    )


def foto_tarjeta():
    """Renderiza la foto del cangrejo (fondo transparente) que se usa en la galería."""
    import math
    from mathutils import Vector
    bpy.ops.wm.open_mainfile(filepath=os.path.join(FUENTES, "cangrejo-baile.blend"))
    escena = bpy.context.scene
    escena.frame_set(8)  # pose con las pinzas levantadas
    cangrejo = bpy.data.objects["Object_4"]
    for ob in escena.objects:
        if ob.type in {"MESH", "CURVE"} and ob != cangrejo:
            ob.hide_render = True
    # encuadre a partir de la caja del cangrejo
    deps = bpy.context.evaluated_depsgraph_get()
    ev = cangrejo.evaluated_get(deps)
    pts = [ev.matrix_world @ v.co for v in ev.to_mesh().vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centro, radio = (mn + mx) / 2, (mx - mn).length / 2
    cam_data = bpy.data.cameras.new("CamTarjeta")
    cam_data.lens = 50
    cam = bpy.data.objects.new("CamTarjeta", cam_data)
    escena.collection.objects.link(cam)
    direccion = Vector((0.55, -1.0, 0.55)).normalized()
    cam.location = centro + direccion * radio * 2.6
    cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
    escena.camera = cam
    luz = bpy.data.objects.new("LuzTarjeta", bpy.data.lights.new("LuzTarjeta", "SUN"))
    luz.data.energy = 3.5
    luz.rotation_euler = (math.radians(50), 0, math.radians(30))
    escena.collection.objects.link(luz)
    escena.render.engine = "BLENDER_EEVEE"
    escena.render.film_transparent = True
    escena.render.resolution_x, escena.render.resolution_y = 1200, 900
    escena.render.resolution_percentage = 100
    if hasattr(escena.render.image_settings, "media_type"):  # Blender 5: el archivo tenía salida de video
        escena.render.image_settings.media_type = "IMAGE"
    escena.render.image_settings.file_format = "PNG"
    escena.render.image_settings.color_mode = "RGBA"
    destino = os.path.join(RAIZ, "sitio", "img", "especies", "cangrejo.png")
    escena.render.filepath = destino
    bpy.ops.render.render(write_still=True)
    print("FOTO", destino)


if __name__ == "__main__":
    import sys
    pasos = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["normal", "organos", "foto"]
    if "normal" in pasos:
        modelo_normal()
    if "organos" in pasos:
        modelo_organos()
    if "foto" in pasos:
        foto_tarjeta()
