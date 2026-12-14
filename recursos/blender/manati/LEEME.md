# Manatí antillano 3D (Trichechus manatus)

| Archivo | Uso |
|---|---|
| `sitio/modelos/manati/manati.glb` (en la plataforma) | Modelo para la web (three.js): piel, órganos, rig, animaciones y texturas en un solo archivo |
| `manati.blend` | Escena editable de Blender (texturas empaquetadas, estudio y cámara) |
| `manati.obj` + `manati.mtl` | Modelo completo (cerrado) para otros programas |
| `manati.stl` | Sólido cerrado para impresión 3D, en mm, escala 1:10 (315 mm de largo) |
| `manati_render.png`, `renders/` | Renders de estudio desde varios ángulos, abierto y nadando |
| `modelar_manati.py` | Código que regenera todo |
| `visor_web/index.html` | Visor de ejemplo listo para usar |

## Contenido del GLB

- **Animación `Nadar`**: ciclo de 3 s con la cola subiendo y bajando, cabeceo y aletas. Se repite en bucle (`LoopRepeat`).
- **Apertura**: la malla `Manati_Piel` tiene 3 *morph targets* (`Abrir_1`, `Abrir_2`, `Abrir_3`).
  Se encadenan para que cada mitad gire como un bloque rígido. El clip `Abrir` (2 s) también existe,
  pero es mejor controlarlo desde el código con `pesosApertura(t)` de `visor_web/index.html`.
- **Órganos** como objetos separados: `Cerebro`, `Traquea`, `Pulmon_izquierdo`, `Pulmon_derecho`,
  `Corazon`, `Higado`, `Estomago`, `Intestino_delgado`, `Intestino_grueso`, `Rinon_izquierdo`,
  `Rinon_derecho` y `Columna_vertebral`. Cada uno trae `userData.nombre` y `userData.descripcion`.
- **Partes de la piel** identificables por el nombre del material: `Piel`, `Corte_musculo`,
  `Cavidad_corporal`, `Costillas`, `Ojo` y `Unas`.
- **Medidas**: en metros, eje Y hacia arriba y la cabeza hacia +X.

## Integración mínima

```js
const gltf = await new GLTFLoader().loadAsync('manati.glb');
scene.add(gltf.scene);
const mixer = new THREE.AnimationMixer(gltf.scene);
mixer.clipAction(gltf.animations.find(a => a.name === 'Nadar')).play();
// apertura t (0 = cerrado, 1 = abierto): ver pesosApertura() en visor_web/index.html
```

En la plataforma, el manatí se ve en `#/especie/manati`. Para probar este visor suelto, inicia un servidor desde la carpeta del proyecto (no funciona con `file://`):

```powershell
python -m http.server 8765
```

Luego abre `http://localhost:8765/recursos/blender/manati/visor_web/`.

El informe en PDF está en `recursos/documentacion/manati/manati-informe.pdf`.
