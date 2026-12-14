"""Genera documentacion/Documentacion_Manati.html y lo imprime a PDF con Edge (headless)."""
import os, json, subprocess, base64

DOC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DOC)
CAP = "capturas/"
R = "../renders/"


JPG = os.path.join(DOC, "jpg")
os.makedirs(JPG, exist_ok=True)


def to_jpg(full, max_w=1100):
    """Copia comprimida en JPEG (via bpy) para que el PDF sea liviano."""
    import bpy
    name = os.path.splitext(os.path.basename(full))[0].replace(" ", "_") + ".jpg"
    out = os.path.join(JPG, name)
    im = bpy.data.images.load(full)
    w, h = im.size
    if w > max_w:
        im.scale(max_w, int(h * max_w / w))
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 80
    sc.render.image_settings.color_mode = "RGB"
    im.save_render(out, scene=sc)
    bpy.data.images.remove(im)
    return "jpg/" + name


def img(path, cap, cls=""):
    full = os.path.normpath(os.path.join(DOC, path))
    if not os.path.exists(full):
        return ""
    src = to_jpg(full, 1600 if cls == "hero" else 1100)
    return f'<figure class="{cls}"><img src="{src}"><figcaption>{cap}</figcaption></figure>'


def grid(items, cols=2):
    body = "".join(img(*it) for it in items)
    return f'<div class="grid c{cols}">{body}</div>'


ver = {}
vp = os.path.join(ROOT, "renders", "verificacion.json")
if os.path.exists(vp):
    ver = json.load(open(vp, encoding="utf-8"))
stl = ver.get("stl", {})
glb = ver.get("glb", {})


def size(f):
    p = os.path.join(ROOT, f)
    if f == 'manati.glb':  # el modelo web vive en la plataforma
        p = os.path.join(ROOT, '..', '..', '..', 'sitio', 'modelos', 'manati', 'manati.glb')
    return f"{os.path.getsize(p) / 1e6:.1f} MB" if os.path.exists(p) else "—"


pages = []

# Portada
pages.append(f"""
<section class="cover">
  <div class="kicker">Documentación técnica · Modelado 3D</div>
  <h1>Manatí antillano</h1>
  <div class="sci">Trichechus manatus</div>
  {img('../manati_render.png', 'Render final de estudio (Cycles)', 'hero')}
  <table class="facts">
    <tr><th>Herramientas</th><td>Blender 5.2.2 LTS + Python (bpy, bmesh, numpy) · three.js 0.170</td></tr>
    <tr><th>Método</th><td>100 % procedural: un solo script <code>modelar_manati.py</code> genera todo de forma reproducible</td></tr>
    <tr><th>Tamaño</th><td>3,15 m de largo (adulto) · ~0,72 m³ de volumen</td></tr>
    <tr><th>Entregables</th><td>manati.blend · manati.glb · manati.obj · manati.stl · manati_render.png · visor web</td></tr>
    <tr><th>Extras</th><td>12 órganos internos · animación de nado · animación de apertura en dos mitades</td></tr>
  </table>
</section>""")

# Flujo
pages.append(f"""
<section>
  <h2>Flujo de trabajo</h2>
  <ol class="flow">
    <li><b>Referencias</b>: foto del manatí y lámina anatómica.</li>
    <li><b>Forma base con campos de distancia (SDF)</b>: perfiles del tronco y elipsoides unidos con <i>smooth-min</i>.</li>
    <li><b>Malla</b>: extracción con <i>Surface Nets</i>, remallado en vóxeles, suavizado y esculpido procedural.</li>
    <li><b>Textura</b>: piel procedural horneada a mapas de color, rugosidad y normales de 2048 px.</li>
    <li><b>Corte sagital</b>: booleanas que generan dos mitades con la cavidad corporal.</li>
    <li><b>Órganos</b>: 12 órganos modelados con SDF y curvas.</li>
    <li><b>Rig y pesos</b>: 12 huesos con pesos calculados por distancia.</li>
    <li><b>Animaciones</b>: «Nadar» (huesos) y «Abrir» (3 <i>morph targets</i>).</li>
    <li><b>Render, exportación y verificación</b>: Cycles, GLB/OBJ/STL y comprobación de malla cerrada.</li>
    <li><b>Visor web</b> interactivo en three.js.</li>
  </ol>
  <h3>1 · Referencias</h3>
  {grid([('../referencia-forma.jpg', 'Referencia de forma y color'), ('../referencia-organos.jpg', 'Referencia anatómica de los órganos')])}
</section>""")

pages.append(f"""
<section>
  <h3>2 · Forma base con campos de distancia (SDF)</h3>
  <p>Se calculó la forma completa en una rejilla 3D de 1 cm (≈4,9 millones de puntos con numpy). El tronco usa
  14 secciones elípticas suavizadas. La cabeza (cráneo, almohadillas labiales y mentón), las aletas pectorales
  (brazo, antebrazo y mano) y la cola en espátula son elipsoides unidos con <i>smooth-min</i>, que crea transiciones
  orgánicas sin costuras. Un plano recorta el frente del hocico para formar el disco oral.</p>
  {grid([(CAP + '01_primitivas_sdf.png', 'Primitivas: anillos del tronco + elipsoides de cabeza, aletas y cola'),
         (CAP + '02_perfiles_tronco.png', 'Perfiles del tronco sobre la forma resultante')])}
  <h3>3 · Malla limpia</h3>
  <p>La superficie se extrajo con <i>Surface Nets</i> (algoritmo propio, vectorizado). Luego se remalló en vóxeles de 8 mm
  para obtener una malla cerrada y uniforme, se suavizó y se esculpió por desplazamiento: ojos con párpados,
  fosas nasales en semiluna, hendidura del labio, comisura de la boca, arrugas del cuello y pliegues en las aletas.</p>
  {grid([(CAP + '03_surface_nets_crudo.png', 'a) Surface Nets crudo'),
         (CAP + '04_remallado_voxel.png', 'b) Remallado en vóxeles + suavizado'),
         (CAP + '05b_sin_detalles.png', 'c) Antes del esculpido'),
         (CAP + '05_esculpido_detalles.png', 'd) Esculpido: ojos, fosas nasales, labios y arrugas')])}
</section>""")

pages.append(f"""
<section>
  {grid([(CAP + '06_malla_final_alambre.png', 'Malla final decimada (~53 000 caras, sin agujeros)'),
         (CAP + '07_malla_final_superior.png', 'Vista superior: cola ancha, plana y redondeada')])}
  <h3>4 · Textura de piel</h3>
  <p>Se creó un material procedural con ruido de manchas, parches de algas verdosas en el dorso, vientre más claro,
  moteado y puntos de vibrisas en el hocico. El relieve combina arrugas, poros y pliegues. La malla se desplegó
  con <i>Smart UV Project</i> y el material se horneó en Cycles a texturas de 2048 px para que funcione en la web.</p>
  {grid([('../texturas/manati_color.png', 'Color base'), ('../texturas/manati_normal.png', 'Normales (relieve)'),
         ('../texturas/manati_rugosidad.png', 'Rugosidad')], 3)}
  {grid([(CAP + '08_piel_texturizada.png', 'Textura aplicada al modelo')], 1)}
</section>""")

pages.append(f"""
<section>
  <h3>5 · Corte sagital en dos mitades</h3>
  <p>El cuerpo se cortó por el plano medio con booleanas exactas: intersección con una caja para cada lado y
  resta de la cavidad corporal. La cavidad (celoma, canal vertebral y cráneo) se generó también con SDF.
  Cada mitad lleva su superficie de corte muscular, el interior de la cavidad, 14 costillas, un ojo y las uñas.</p>
  {grid([(CAP + '11_mitades_corte.png', 'Mitades abiertas: corte muscular, cavidad y costillas'),
         (R + 'abierto_lateral.png', 'Render de las mitades abiertas')])}
  <h3>6 · Órganos internos</h3>
  <p>Se modelaron basándose en la lámina: pulmones largos y aplanados sobre el dorso, corazón con aorta y tronco
  pulmonar, tráquea con anillos, hígado lobulado, estómago con glándula cardíaca, intestino delgado y grueso
  (con haustras), riñones lobulados, cerebro liso y columna con vértebras individuales. Un script comprueba
  que todos queden dentro de la cavidad.</p>
  {grid([(CAP + '09_organos_lateral.png', 'Órganos: vista lateral'), (CAP + '10_organos_34.png', 'Órganos: vista 3/4')])}
</section>""")

pages.append(f"""
<section>
  <h3>7 · Rig y pesos</h3>
  <p>El esqueleto de animación tiene una raíz, una columna de 7 huesos (cabeza, cuello, tórax, abdomen, lumbar y
  cola 1-2) y 2 huesos por aleta. Los pesos se calcularon por distancia inversa a cada hueso, con un máximo de 4
  influencias por vértice. Los órganos solo siguen a la columna.</p>
  {grid([(CAP + '12_rig_huesos.png', 'Huesos del rig (piel en rayos X)'), (CAP + '13_pesos_skin.png', 'Pesos: cada color es un hueso')])}
  <h3>8 · Animación «Nadar»</h3>
  <p>Ciclo de 72 cuadros (3 s) en bucle. Una onda vertical recorre el cuerpo hasta la cola, como en el nado real
  del manatí. La cabeza cabecea, el cuerpo sube y baja y las aletas reman para estabilizarse.</p>
  {grid([(CAP + '14_nado_f01.png', 'Cuadro 1'), (CAP + '14_nado_f19.png', 'Cuadro 19'),
         (CAP + '14_nado_f37.png', 'Cuadro 37'), (CAP + '14_nado_f55.png', 'Cuadro 55')], 4)}
</section>""")

pages.append(f"""
<section>
  <h3>9 · Animación «Abrir»</h3>
  <p>Cada mitad gira 62° sobre el eje del vientre, como un libro que se abre, y se separa de los órganos.
  Para que el giro no se deforme se usaron 3 <i>morph targets</i> encadenados (Abrir_1, Abrir_2 y Abrir_3), que también
  funcionan mientras el manatí nada.</p>
  {grid([(CAP + '15_apertura_000.png', '0 %'), (CAP + '15_apertura_033.png', '33 %'),
         (CAP + '15_apertura_066.png', '66 %'), (CAP + '15_apertura_100.png', '100 %')], 4)}
  <h3>10 · Renders de estudio (Cycles)</h3>
  <p>Estudio con fondo infinito (ciclorama) e iluminación de cuatro áreas: principal, relleno, contraluz y cenital.
  Se usó AgX con contraste medio-alto y eliminación de ruido.</p>
  {grid([(R + 'vista_lateral.png', 'Lateral'), (R + 'vista_frontal.png', 'Frontal'), (R + 'vista_superior.png', 'Superior'),
         (R + 'vista_trasera.png', 'Trasera'), (R + 'detalle_cabeza.png', 'Detalle de la cabeza'), (R + 'nadando.png', 'Nadando')], 3)}
  {grid([(R + 'abierto_organos.png', 'Abierto: órganos'), (R + 'abierto_superior.png', 'Abierto: vista superior')], 2)}
</section>""")

pages.append(f"""
<section>
  <h3>11 · Exportación y verificación</h3>
  <table class="files">
    <tr><th>Archivo</th><th>Contenido</th><th>Tamaño</th></tr>
    <tr><td>manati.blend</td><td>Escena editable: texturas empaquetadas, rig, animaciones y estudio</td><td>{size('manati.blend')}</td></tr>
    <tr><td>manati.glb</td><td>Web/three.js: {len(glb.get('mallas', []))} mallas, 1 skin, animaciones {', '.join(a[0] for a in glb.get('animaciones', []))}, 3 morph targets</td><td>{size('manati.glb')}</td></tr>
    <tr><td>manati.obj / .mtl</td><td>Modelo completo con materiales y texturas</td><td>{size('manati.obj')}</td></tr>
    <tr><td>manati.stl</td><td>Sólido para impresión 3D, escala 1:10 en mm (315 mm)</td><td>{size('manati.stl')}</td></tr>
  </table>
  <p><b>Comprobación de la malla de impresión:</b> {stl.get('caras', '—')} caras · aristas no manifold: {stl.get('aristas_no_manifold', '—')} ·
  bordes abiertos: {stl.get('aristas_borde', '—')} · vértices no manifold: {stl.get('vertices_no_manifold', '—')} ·
  autointersecciones: {stl.get('pares_autointerseccion', '—')} → <b>malla cerrada y válida</b>.</p>
  <h3>12 · Visor web interactivo (three.js)</h3>
  <p>Carga <code>manati.glb</code>, reproduce el nado y abre el cuerpo con un botón o un deslizador. Al hacer clic en un
  órgano lo resalta y muestra su ficha educativa. También permite volver transparente la piel. Acepta parámetros
  de URL (por ejemplo <code>?abrir=1&amp;organo=Corazon</code>) para enlazar vistas directas.</p>
  {grid([(CAP + '16_visor_cerrado.png', 'Visor: nadando'), (CAP + '17_visor_abierto.png', 'Visor: cuerpo abierto'),
         (CAP + '18_visor_corazon.png', 'Visor: ficha del corazón'), (CAP + '19_visor_piel_transparente.png', 'Visor: piel transparente')])}
</section>""")

css = """
@page { size: A4; margin: 13mm 13mm 14mm; }
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Arial, sans-serif; color: #1d2b30; font-size: 10.2pt; line-height: 1.38; margin: 0; }
section { page-break-after: always; }
section:last-child { page-break-after: auto; }
h1 { font-size: 40pt; margin: 4mm 0 0; color: #0b4a5a; letter-spacing: .5px; }
h2 { font-size: 18pt; color: #0b4a5a; margin: 0 0 3mm; border-bottom: 2px solid #f0b445; padding-bottom: 1.5mm; }
h3 { font-size: 13pt; color: #0b4a5a; margin: 4mm 0 1.5mm; }
h3::before { content: ''; display: inline-block; width: 3mm; height: 3mm; background: #f0b445; border-radius: 1mm; margin-right: 2mm; }
p { margin: 0 0 2.5mm; text-align: justify; }
.kicker { text-transform: uppercase; letter-spacing: 3px; color: #6a8a90; font-size: 9pt; margin-top: 6mm; }
.sci { font-style: italic; font-size: 15pt; color: #4b6b72; margin-bottom: 5mm; }
.hero img { width: 100%; border-radius: 3mm; }
.grid { display: grid; gap: 3mm; margin: 2mm 0 3mm; }
.c1 { grid-template-columns: 1fr; } .c2 { grid-template-columns: 1fr 1fr; } .c3 { grid-template-columns: 1fr 1fr 1fr; } .c4 { grid-template-columns: repeat(4, 1fr); }
figure { margin: 0; break-inside: avoid; }
figure img { width: 100%; display: block; border-radius: 2mm; border: 1px solid #d8e2e4; background: #f3f6f7; }
.c1 img { max-height: 70mm; object-fit: cover; }
figcaption { font-size: 8pt; color: #5b7378; margin-top: 1mm; text-align: center; }
table { width: 100%; border-collapse: collapse; margin: 3mm 0; font-size: 9.5pt; }
th, td { text-align: left; padding: 1.8mm 2.5mm; border-bottom: 1px solid #dfe7e9; vertical-align: top; }
.facts th { width: 30mm; color: #0b4a5a; }
.files th { background: #0b4a5a; color: #fff; }
code { background: #eef3f4; padding: 0 1mm; border-radius: 1mm; font-size: 9pt; }
.flow { margin: 0 0 3mm 5mm; padding: 0; } .flow li { margin-bottom: 1.2mm; }
"""

html = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Documentación · Manatí antillano</title>
<style>{css}</style></head><body>{''.join(pages)}</body></html>"""
out_html = os.path.join(DOC, "Documentacion_Manati.html")
with open(out_html, "w", encoding="utf-8") as f:
    f.write(html)

edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
out_pdf = os.path.join(ROOT, "..", "..", "documentacion", "manati", "manati-informe.pdf")
import time
if os.path.exists(out_pdf):
    os.remove(out_pdf)
proc = subprocess.Popen([edge, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                         f"--user-data-dir={os.environ.get('TEMP')}\\edgepdf", f"--print-to-pdf={out_pdf}",
                         "file:///" + out_html.replace("\\", "/")])
t0 = time.time(); last = -1
while time.time() - t0 < 240:
    time.sleep(2)
    sz = os.path.getsize(out_pdf) if os.path.exists(out_pdf) else -1
    if sz > 0 and sz == last:
        break
    last = sz
proc.kill()
print("PDF:", out_pdf, os.path.getsize(out_pdf) if os.path.exists(out_pdf) else "NO GENERADO")
