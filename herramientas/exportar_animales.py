"""
Exporta la ballena, el delfín y la tortuga de Blender a GLB para la web.
(El cangrejo tiene su propio script, exportar_cangrejo.py; el manatí se genera con
recursos/blender/manati/modelar_manati.py, que ya deja su GLB en sitio/modelos/manati.)

Uso (desde la carpeta del proyecto):
    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --python herramientas/exportar_animales.py
    (opcional, solo algunos)  ... --python herramientas/exportar_animales.py -- ballena delfin anatomia tortuga

Genera:
    sitio/modelos/ballena/ballena.glb           ballena con la animación de nado «Take 001»
    sitio/modelos/delfin/delfin.glb             delfín con «Nado» (reposo) y «Nado_y_salto» (botón)
    sitio/modelos/delfin/delfin-organos.glb     delfín cortado: tapa izquierda, cuerpo derecho y órganos
    sitio/modelos/tortuga/tortuga.glb           tortuga con la animación de nado «Take 001»
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(__file__))
from exportar_cangrejo import RAIZ, exportar, reducir_texturas, seleccionar, simplificar_materiales  # noqa: E402

BLENDER = os.path.join(RAIZ, "recursos", "blender")
MODELOS = os.path.join(RAIZ, "sitio", "modelos")

# Colecciones del archivo de anatomía del delfín que se exportan (las etiquetas de texto y cámaras no)
COLECCIONES_ANATOMIA = [
    "00_Tapa_izquierda", "01_Cuerpo_cortado", "02_Nervioso_y_sentidos", "03_Ecolocalizacion",
    "04_Respiratorio", "05_Circulatorio", "06_Digestivo", "07_Musculos", "08_Esqueleto",
    "09_Urinario", "10_Reproductor_hembra",
]


def ballena():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLENDER, "ballena", "ballena.blend"))
    bpy.context.scene.frame_set(0)
    reducir_texturas()
    seleccionar(["Armature", "_Whale_v2"])
    exportar(
        os.path.join(MODELOS, "ballena", "ballena.glb"),
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
    )


def delfin():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLENDER, "delfin", "delfin.blend"))
    # El salto está en otro archivo con el mismo esqueleto: se trae su acción
    with bpy.data.libraries.load(os.path.join(BLENDER, "delfin", "delfin_salto.blend"), link=False) as (src, dst):
        dst.actions = [a for a in src.actions if a == "Nado_y_salto"]
    for a in bpy.data.actions:
        a.use_fake_user = True
    bpy.context.scene.frame_set(1)
    reducir_texturas()
    simplificar_materiales()
    seleccionar(["Esqueleto_delfin", "Delfin"])
    exportar(
        os.path.join(MODELOS, "delfin", "delfin.glb"),
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
    )


def delfin_anatomia():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLENDER, "delfin", "delfin_anatomia.blend"))
    bpy.context.scene.frame_set(1)  # fotograma 1: cuerpo cerrado
    reducir_texturas()
    simplificar_materiales()
    nombres = [o.name for c in COLECCIONES_ANATOMIA for o in bpy.data.collections[c].objects if o.type == "MESH"]
    seleccionar(nombres)
    # Sin animaciones: la web abre la tapa y separa los órganos por su cuenta
    exportar(os.path.join(MODELOS, "delfin", "delfin-organos.glb"), export_animations=False)


def tortuga():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLENDER, "tortuga", "tortuga.blend"))
    bpy.context.scene.frame_set(0)
    reducir_texturas()
    # solo la tortuga: el suelo de arena y las luces los pone la página
    seleccionar(["Armature", "pasted__tortugaRetopo1"])
    exportar(
        os.path.join(MODELOS, "tortuga", "tortuga.glb"),
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
    )


if __name__ == "__main__":
    pasos = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["ballena", "delfin", "anatomia", "tortuga"]
    if "ballena" in pasos:
        ballena()
    if "delfin" in pasos:
        delfin()
    if "anatomia" in pasos:
        delfin_anatomia()
    if "tortuga" in pasos:
        tortuga()
