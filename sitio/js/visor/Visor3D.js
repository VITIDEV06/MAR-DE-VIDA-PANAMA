/*
 * Visor3D: muestra un modelo GLB exportado de Blender con Three.js.
 *
 *  - Centra y escala cualquier modelo automáticamente (no hay que ajustar nada en Blender).
 *  - Reproduce las animaciones de Blender por nombre (reposo en bucle + acción con el botón).
 *  - Modo anatomía: abre el caparazón, permite señalar y separar los órganos.
 *  - Deja de dibujar cuando no está en pantalla, para no gastar batería.
 *
 * Eventos que emite (addEventListener):
 *   'estado'     detail: { estado: 'cargando'|'listo'|'error', progreso?, error? }
 *   'organo'     detail: { id }          al hacer clic en un órgano (id null = clic fuera)
 *   'accion'     detail: { activa }      cuando la animación del botón empieza o termina
 *   'autogiro'   detail: { activo }
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const TAMANO = 3; // tamaño al que se normaliza cada modelo, en unidades de escena
const facil = (t) => 1 - Math.pow(1 - t, 3);

export class Visor3D extends EventTarget {
  /**
   * @param {HTMLElement} contenedor
   * @param {{controles?: boolean, autoGiro?: boolean, zoom?: boolean, encuadre?: number}} opciones
   */
  constructor(contenedor, opciones = {}) {
    super();
    this.contenedor = contenedor;
    this.opciones = { controles: true, autoGiro: true, zoom: true, encuadre: 1, ...opciones };
    this.reloj = new THREE.Clock();
    this.cargador = new GLTFLoader();
    this.modelo = null;
    this.mixer = null;
    this.clips = new Map();
    this.accionReposo = null;
    this.accionActiva = null;
    this.interpolaciones = [];
    this.anatomia = null;
    this.peticion = 0;
    this.enPantalla = true;

    if (!Visor3D.webglDisponible()) {
      this.sinSoporte = true;
      queueMicrotask(() =>
        this.#emitir('estado', {
          estado: 'error',
          error: 'Tu navegador no puede mostrar gráficos 3D. Prueba con Chrome, Edge o Firefox actualizados.',
        })
      );
      return;
    }

    this.#crearEscena();
    this.#vigilarTamano();
    this.#vigilarVisibilidad();
    if (this.opciones.controles) this.#activarSeleccion();
    this.renderer.setAnimationLoop(() => this.#cuadro());
  }

  static webglDisponible() {
    try {
      const c = document.createElement('canvas');
      return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
    } catch {
      return false;
    }
  }

  /* ------------------------------------------------------------------ escena */

  #crearEscena() {
    const { clientWidth: an, clientHeight: al } = this.contenedor;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(an || 1, al || 1, false);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.domElement.className = 'visor-lienzo';
    this.contenedor.prepend(this.renderer.domElement);

    this.escena = new THREE.Scene();
    this.escena.environment = crearEntorno(this.renderer);

    this.camara = new THREE.PerspectiveCamera(35, (an || 1) / (al || 1), 0.01, 200);
    this.camara.position.set(3.6, 2.4, 5.2);

    const sol = new THREE.DirectionalLight(0xfff3e0, 2.2);
    sol.position.set(4, 7, 5);
    const contraluz = new THREE.DirectionalLight(0x6fd8ff, 1.4);
    contraluz.position.set(-5, 3, -4);
    this.escena.add(sol, contraluz, new THREE.HemisphereLight(0xbfe9ff, 0x0a2440, 0.6));

    // Sombra suave bajo el animal (una textura, más barata que sombras reales)
    this.sombra = new THREE.Mesh(
      new THREE.PlaneGeometry(1, 1),
      new THREE.MeshBasicMaterial({ map: texturaSombra(), transparent: true, depthWrite: false, opacity: 0.55 })
    );
    this.sombra.rotation.x = -Math.PI / 2;
    this.sombra.visible = false;
    this.escena.add(this.sombra);

    if (this.opciones.controles) {
      this.controles = new OrbitControls(this.camara, this.renderer.domElement);
      this.controles.enableDamping = true;
      this.controles.dampingFactor = 0.08;
      this.controles.enablePan = false;
      this.controles.enableZoom = this.opciones.zoom;
      this.controles.minPolarAngle = 0.15;
      this.controles.maxPolarAngle = Math.PI * 0.56;
      this.controles.autoRotateSpeed = 1.2;
      this.controles.autoRotate = this.opciones.autoGiro;
      this.controles.addEventListener('start', () => this.setAutoGiro(false));
    } else {
      this.giroLibre = this.opciones.autoGiro;
    }
  }

  #vigilarTamano() {
    this.observadorTamano = new ResizeObserver(() => {
      const { clientWidth: an, clientHeight: al } = this.contenedor;
      if (!an || !al) return;
      this.renderer.setSize(an, al, false);
      this.camara.aspect = an / al;
      this.camara.updateProjectionMatrix();
    });
    this.observadorTamano.observe(this.contenedor);
  }

  #vigilarVisibilidad() {
    this.observadorPantalla = new IntersectionObserver(([e]) => {
      this.enPantalla = e.isIntersecting;
    });
    this.observadorPantalla.observe(this.contenedor);
  }

  #cuadro() {
    const dt = Math.min(this.reloj.getDelta(), 0.1);
    if (!this.enPantalla || document.hidden || this.pausado) return;

    if (this.mixer) {
      this.mixer.update(dt);
      if (this.raiz) this.#fijarRaiz();
    }
    this.#avanzarInterpolaciones(dt);
    if (this.controles) this.controles.update();
    else if (this.giroLibre && this.modelo) this.modelo.rotation.y += dt * 0.35;
    if (this.anatomia) this.#animarResaltado();

    this.renderer.render(this.escena, this.camara);
  }

  /* ------------------------------------------------------------------ carga */

  /** Carga un GLB y lo reemplaza por el actual. Devuelve la lista de animaciones disponibles. */
  /**
   * @param {string} url
   * @param {{reposo?: string, velocidadReposo?: number, enSitio?: string}} opciones
   *   reposo: animación que se repite siempre · velocidadReposo: 1 = normal, 0.4 = más lenta
   *   enSitio: objeto o hueso que viaja en la animación; se le deja en su sitio (solo sube y baja)
   */
  async cargar(url, { reposo = null, velocidadReposo = 1, enSitio = null } = {}) {
    if (this.sinSoporte) return [];
    const id = ++this.peticion;
    this.#emitir('estado', { estado: 'cargando', progreso: 0 });

    let gltf;
    try {
      gltf = await this.cargador.loadAsync(url, (e) => {
        if (id === this.peticion && e.lengthComputable) {
          this.#emitir('estado', { estado: 'cargando', progreso: e.loaded / e.total });
        }
      });
    } catch (error) {
      if (id === this.peticion) {
        console.error('[Visor3D] No se pudo cargar', url, error);
        this.#emitir('estado', { estado: 'error', error: 'No se pudo cargar el modelo 3D.' });
      }
      return [];
    }
    if (id !== this.peticion) return []; // el usuario ya pidió otro modelo

    this.#quitarModelo();
    const modelo = gltf.scene;
    this.#normalizar(modelo);
    this.escena.add(modelo);
    this.modelo = modelo;

    this.clips = new Map(gltf.animations.map((c) => [c.name, c]));
    if (gltf.animations.length) {
      this.mixer = new THREE.AnimationMixer(modelo);
      this.mixer.addEventListener('finished', () => this.detenerAccion());
      const clipReposo = (reposo && this.clips.get(reposo)) || null;
      if (clipReposo) {
        this.accionReposo = this.mixer.clipAction(clipReposo);
        this.accionReposo.timeScale = velocidadReposo;
        this.accionReposo.play();
      }
    }

    // Hueso raíz que se mantiene en su sitio (solo se le deja subir y bajar)
    this.raiz = null;
    const hueso = enSitio && modelo.getObjectByName(enSitio);
    if (hueso) this.raiz = { hueso, base: hueso.getWorldPosition(new THREE.Vector3()) };

    this.encuadrar(false);
    this.#emitir('estado', { estado: 'listo' });
    return [...this.clips.keys()];
  }

  #normalizar(modelo) {
    modelo.updateMatrixWorld(true);
    const caja = new THREE.Box3().setFromObject(modelo);
    const tam = caja.getSize(new THREE.Vector3());
    const escala = TAMANO / Math.max(tam.x, tam.y, tam.z || 1);
    modelo.scale.multiplyScalar(escala);
    modelo.updateMatrixWorld(true);
    caja.setFromObject(modelo);
    const centro = caja.getCenter(new THREE.Vector3());
    modelo.position.x -= centro.x;
    modelo.position.z -= centro.z;
    modelo.position.y -= caja.min.y; // apoyado en el «suelo»
    modelo.updateMatrixWorld(true);

    caja.setFromObject(modelo);
    this.caja = caja;
    const s = caja.getSize(new THREE.Vector3());
    this.sombra.scale.set(s.x * 1.25, s.z * 1.25, 1);
    this.sombra.position.set(0, 0.002, 0);
    this.sombra.visible = true;

    modelo.traverse((o) => {
      if (o.isMesh) {
        o.frustumCulled = false; // las animaciones de huesos pueden salirse de la caja original
        if (o.material?.map) o.material.map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
      }
    });
  }

  /** Coloca la cámara para que el modelo quepa entero. */
  encuadrar(suave = true) {
    const caja = this.cajaVista || this.caja;
    if (!caja) return;
    const centro = caja.getCenter(new THREE.Vector3());
    const radio = caja.getBoundingSphere(new THREE.Sphere()).radius;
    const vfov = THREE.MathUtils.degToRad(this.camara.fov);
    const hfov = 2 * Math.atan(Math.tan(vfov / 2) * this.camara.aspect);
    const dist = (radio / Math.sin(Math.min(vfov, hfov) / 2)) * 0.9 * this.opciones.encuadre;
    const dir = (this.direccionVista || new THREE.Vector3(0.55, 0.42, 1)).clone().normalize();
    const destino = centro.clone().add(dir.multiplyScalar(dist));
    const objetivo = this.cajaVista ? centro.clone() : centro.clone().setY(centro.y * 0.8);

    if (this.controles) {
      this.controles.minDistance = radio * (this.cajaVista ? 0.5 : 0.9);
      this.controles.maxDistance = dist * 2.2;
    }
    if (!suave) {
      this.camara.position.copy(destino);
      this.#mirar(objetivo);
      return;
    }
    const desdePos = this.camara.position.clone();
    const desdeObj = this.controles ? this.controles.target.clone() : objetivo.clone();
    this.#interpolar(0.8, (t) => {
      this.camara.position.lerpVectors(desdePos, destino, t);
      this.#mirar(new THREE.Vector3().lerpVectors(desdeObj, objetivo, t));
    });
  }

  #mirar(punto) {
    if (this.controles) {
      this.controles.target.copy(punto);
      this.controles.update();
    } else {
      this.camara.lookAt(punto);
    }
  }

  #fijarRaiz() {
    const { hueso, base } = this.raiz;
    hueso.parent.updateWorldMatrix(true, false);
    hueso.updateWorldMatrix(false, false);
    const mundo = hueso.getWorldPosition(new THREE.Vector3());
    mundo.x = base.x;
    mundo.z = base.z;
    mundo.y = base.y + (mundo.y - base.y) * 0.5; // salto algo más bajo, para que quepa en el cuadro
    hueso.position.copy(hueso.parent.worldToLocal(mundo));
  }

  #quitarModelo() {
    this.interpolaciones = [];
    this.anatomia = null;
    this.direccionVista = null;
    this.cajaVista = null;
    this.cajaOrganos = null;
    if (this.mixer) {
      this.mixer.stopAllAction();
      this.mixer.uncacheRoot(this.modelo);
    }
    this.mixer = null;
    this.accionReposo = null;
    this.accionActiva = null;
    this.clipAccionCopia = null;
    this.raiz = null;
    if (!this.modelo) return;
    this.escena.remove(this.modelo);
    this.modelo.traverse((o) => {
      if (!o.isMesh) return;
      o.geometry.dispose();
      for (const m of [].concat(o.material)) {
        for (const v of Object.values(m)) if (v?.isTexture) v.dispose();
        m.dispose();
      }
    });
    this.modelo = null;
  }

  /* ------------------------------------------------------------------ animación */

  tieneClip(nombre) {
    return this.clips.has(nombre);
  }

  /** Reproduce una animación de Blender por su nombre, mezclándola suavemente con la de reposo. */
  reproducirAccion(nombre, { bucle = true } = {}) {
    let clip = this.clips.get(nombre);
    if (!clip || !this.mixer) return false;
    if (this.accionReposo && this.accionReposo.getClip() === clip) {
      // misma animación que el reposo: se usa una copia a velocidad normal
      clip = this.clipAccionCopia ??= clip.clone();
    }
    const accion = this.mixer.clipAction(clip);
    accion.reset();
    accion.setLoop(bucle ? THREE.LoopRepeat : THREE.LoopOnce, Infinity);
    accion.clampWhenFinished = !bucle;
    accion.play();
    if (this.accionReposo) this.accionReposo.crossFadeTo(accion, 0.35, false);
    else accion.fadeIn(0.35);
    this.accionActiva = accion;
    if (this.raiz && !this.anatomia) {
      // el animal salta: se aleja la cámara para dejar sitio por encima
      const alto = this.caja.max.y - this.caja.min.y;
      this.cajaVista = this.caja.clone()
        .expandByPoint(this.caja.max.clone().setY(this.caja.max.y + alto * 1.5))
        .expandByPoint(this.caja.min.clone().setY(this.caja.min.y - alto * 0.9));
      this.encuadrar(true);
    }
    this.#emitir('accion', { activa: true });
    return true;
  }

  detenerAccion() {
    if (!this.accionActiva) return;
    const accion = this.accionActiva;
    this.accionActiva = null;
    if (this.raiz && !this.anatomia && this.cajaVista) {
      this.cajaVista = null;
      this.encuadrar(true);
    }
    if (this.accionReposo) {
      this.accionReposo.reset().play();
      accion.crossFadeTo(this.accionReposo, 0.45, false);
    } else {
      accion.fadeOut(0.45);
    }
    this.#emitir('accion', { activa: false });
  }

  /* ------------------------------------------------------------------ vista */

  setAutoGiro(activo) {
    if (this.controles) this.controles.autoRotate = activo;
    else this.giroLibre = activo;
    this.#emitir('autogiro', { activo });
  }

  get autoGiro() {
    return this.controles ? this.controles.autoRotate : !!this.giroLibre;
  }

  restablecer() {
    if (this.anatomia) this.seleccionarOrgano(null);
    this.encuadrar(true);
  }

  pausar(valor) {
    this.pausado = valor;
  }

  /* ------------------------------------------------------------------ anatomía */

  /**
   * Prepara el modelo de órganos: cada órgano recibe su propio material para poder
   * resaltarlo, atenuar el resto y separarlo del cuerpo.
   * @param {{caparazon: string (id del órgano que hace de tapa), cuerpo: string[], organos: {id: string, nodos: string[]}[]}} config
   */
  configurarAnatomia(config) {
    if (!this.modelo) return;
    const buscar = (nombre) => this.modelo.getObjectByName(nombre);
    if (config.soltarEsqueleto) this.#soltarEsqueleto();

    const organos = new Map();
    for (const org of config.organos) {
      const nodos = org.nodos.map(buscar).filter(Boolean);
      if (!nodos.length) {
        console.warn('[Visor3D] No se encontró en el modelo el órgano', org.id, org.nodos);
        continue;
      }
      const mallas = [];
      for (const nodo of nodos) {
        nodo.traverse((o) => {
          if (!o.isMesh) return;
          o.material = [].concat(o.material).map((m) => m.clone());
          if (o.material.length === 1) o.material = o.material[0];
          o.userData.organo = org.id;
          mallas.push(o);
        });
      }
      const caja = new THREE.Box3();
      nodos.forEach((n) => caja.expandByObject(n));
      organos.set(org.id, {
        id: org.id,
        nodos: nodos.map((n) => ({ nodo: n, base: n.position.clone(), escala: n.scale.clone(), factor: 1 })),
        mallas,
        centro: caja.getCenter(new THREE.Vector3()),
        caja,
      });
    }

    const cuerpo = [];
    for (const nombre of config.cuerpo) {
      buscar(nombre)?.traverse((o) => {
        if (!o.isMesh) return;
        o.material = [].concat(o.material).map((m) => m.clone());
        if (o.material.length === 1) o.material = o.material[0];
        cuerpo.push(o);
      });
    }

    // Hacia dónde se abre la tapa: del centro del animal hacia el centro de la tapa
    const tapa = organos.get(config.caparazon);
    const direccionTapa = config.direccion
      ? new THREE.Vector3(...config.direccion).normalize()
      : tapa
      ? tapa.centro.clone().sub(this.caja.getCenter(new THREE.Vector3())).normalize()
      : new THREE.Vector3(0, 1, 0);

    // En anatomía la cámara mira desde el lado abierto y se acerca a la zona de los órganos
    this.direccionVista = config.vista
      ? new THREE.Vector3(...config.vista)
      : direccionTapa.clone().multiplyScalar(1.3).add(new THREE.Vector3(0.2, 0.35, 0.95));
    const cajaOrganos = new THREE.Box3();
    for (const [oid, org] of organos) if (oid !== config.caparazon) cajaOrganos.union(org.caja);
    if (!cajaOrganos.isEmpty()) {
      const c = cajaOrganos.getCenter(new THREE.Vector3());
      // animal pequeño y compacto (cangrejo): margen amplio · animal alargado (delfín): más cerca
      const t = cajaOrganos.getSize(new THREE.Vector3()).multiplyScalar(config.separacion === 'radial' ? 1.1 : 1.5);
      this.cajaVista = new THREE.Box3().setFromCenterAndSize(c, t);
    }
    if (config.apertura) {
      // el cuerpo se abre en dos mitades: se encuadra el animal entero con espacio arriba y abajo
      const t = this.caja.getSize(new THREE.Vector3());
      this.cajaVista = this.caja.clone().expandByVector(new THREE.Vector3(t.x * 0.02, t.y * 0.55, t.z * 0.05));
    }
    this.cajaOrganos = this.cajaVista;
    this.encuadrar(true);

    // Modelos que se abren con formas (morph targets), como el manatí: la piel no se aparta,
    // se abre en dos mitades y se atenúa junto con el cuerpo al elegir un órgano
    let apertura = null;
    if (config.apertura && tapa) {
      const mallas = [];
      buscar(config.apertura.malla)?.traverse((o) => o.morphTargetInfluences && mallas.push(o));
      if (mallas.length) {
        apertura = { mallas, formas: config.apertura.formas, t: 0 };
        cuerpo.push(...tapa.mallas);
      }
    }

    this.anatomia = {
      direccionTapa,
      apertura,
      reparto: new THREE.Vector3(...(config.reparto || [0.7, 2.4, 0.3])),
      separacion: config.separacion || 'anillo',
      organos,
      cuerpo,
      caparazon: config.caparazon,
      seleccionado: null,
      separado: false,
      abierto: false,
      tiempo: 0,
    };
  }

  /** Levanta y desvanece el caparazón para que se vean los órganos. */
  abrirCaparazon(abrir = true, { inmediato = false } = {}) {
    const a = this.anatomia;
    const org = a?.organos.get(a.caparazon);
    if (!org) return;
    a.abierto = abrir;
    if (a.apertura) return this.#abrirConFormas(abrir, inmediato);
    // la tapa se aleja hacia su propio lado (el caparazón hacia arriba, la mitad del delfín hacia un costado)
    const distancia = this.caja.getSize(new THREE.Vector3()).length() * 0.32;
    const movimiento = a.direccionTapa.clone().multiplyScalar(abrir ? distancia : 0);
    const tramos = org.nodos.map((n) => ({
      nodo: n.nodo,
      desde: n.nodo.position.clone(),
      hasta: n.base.clone().add(this.#vectorLocal(n.nodo, movimiento)),
    }));
    const opDesde = this.#opacidad(org.mallas);
    const opHasta = abrir ? 0 : 1;
    const paso = (t) => {
      for (const tr of tramos) tr.nodo.position.lerpVectors(tr.desde, tr.hasta, t);
      this.#ponerOpacidad(org.mallas, THREE.MathUtils.lerp(opDesde, opHasta, Math.min(1, t * 1.3)));
    };
    const fin = () => {
      org.mallas.forEach((m) => (m.visible = !abrir));
      if (!abrir) this.#ponerOpacidad(org.mallas, 1);
    };
    org.mallas.forEach((m) => (m.visible = true));
    if (inmediato) {
      paso(1);
      fin();
    } else {
      this.#interpolar(1.1, paso, fin);
    }
  }

  /** Abre o cierra el cuerpo encadenando sus formas (cada mitad gira como un bloque). */
  #abrirConFormas(abrir, inmediato) {
    const ap = this.anatomia.apertura;
    const desde = ap.t;
    const hasta = abrir ? 1 : 0;
    const aplicar = (t) => {
      ap.t = t;
      const n = ap.formas.length;
      const pesos = new Array(n).fill(0);
      if (t >= 1) pesos[n - 1] = 1;
      else {
        const x = t * n, i = Math.floor(x), u = x - i;
        if (i === 0) pesos[0] = u;
        else { pesos[i - 1] = 1 - u; pesos[i] = u; }
      }
      for (const m of ap.mallas) {
        ap.formas.forEach((nombre, i) => {
          const idx = m.morphTargetDictionary?.[nombre] ?? i;
          if (idx < m.morphTargetInfluences.length) m.morphTargetInfluences[idx] = pesos[i];
        });
      }
    };
    if (inmediato) return aplicar(hasta);
    const suave = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    this.#interpolar(1.6, (t) => aplicar(THREE.MathUtils.lerp(desde, hasta, suave(t))));
  }

  /** Cambia las mallas unidas al esqueleto por mallas normales en su pose de reposo,
   *  para poder mover cada órgano por separado. */
  #soltarEsqueleto() {
    const unidas = [];
    this.modelo.traverse((o) => o.isSkinnedMesh && unidas.push(o));
    for (const o of unidas) {
      const m = new THREE.Mesh(o.geometry, o.material);
      m.name = o.name;
      m.userData = o.userData;
      m.position.copy(o.position);
      m.quaternion.copy(o.quaternion);
      m.scale.copy(o.scale);
      m.frustumCulled = false;
      const padre = o.parent;
      padre.children.splice(padre.children.indexOf(o), 1, m);
      m.parent = padre;
      o.parent = null;
    }
    this.modelo.updateMatrixWorld(true);
  }

  /** Resalta un órgano y atenúa los demás. null = ver todos. */
  seleccionarOrgano(id) {
    const a = this.anatomia;
    if (!a) return;
    a.seleccionado = id && a.organos.has(id) ? id : null;

    // Si se elige el caparazón, se vuelve a mostrar; si no, se mantiene abierto
    if (a.seleccionado === a.caparazon && a.abierto) this.abrirCaparazon(false);
    else if (a.seleccionado && a.seleccionado !== a.caparazon && !a.abierto) this.abrirCaparazon(true);

    const objetivos = new Map();
    for (const [oid, org] of a.organos) {
      if (oid === a.caparazon) continue;
      objetivos.set(org, a.seleccionado && a.seleccionado !== oid ? 0.16 : 1);
    }
    const cuerpoOp = a.seleccionado && a.seleccionado !== a.caparazon ? 0.12 : 1;
    const desdes = new Map([...objetivos.keys()].map((o) => [o, this.#opacidad(o.mallas)]));
    const cuerpoDesde = this.#opacidad(a.cuerpo);
    this.#interpolar(0.4, (t) => {
      for (const [org, hasta] of objetivos) {
        this.#ponerOpacidad(org.mallas, THREE.MathUtils.lerp(desdes.get(org), hasta, t));
      }
      this.#ponerOpacidad(a.cuerpo, THREE.MathUtils.lerp(cuerpoDesde, cuerpoOp, t));
    });

    for (const org of a.organos.values()) {
      for (const m of org.mallas) {
        for (const mat of [].concat(m.material)) mat.emissive?.setRGB(0, 0, 0);
      }
    }

    // Enfoca la cámara hacia el órgano elegido (con los órganos separados ya se ven todos)
    if (this.controles && !a.separado) {
      const org = a.seleccionado ? a.organos.get(a.seleccionado) : null;
      const desde = this.controles.target.clone();
      const hasta = org ? this.#centroActual(org) : (this.cajaVista || this.caja).getCenter(new THREE.Vector3());
      this.#interpolar(0.6, (t) => this.controles.target.lerpVectors(desde, hasta, t));
    }
  }

  /** Separa todos los órganos del cuerpo (vista «explotada»). */
  separarOrganos(separar) {
    const a = this.anatomia;
    if (!a) return;
    a.separado = separar;
    if (separar && !a.abierto) this.abrirCaparazon(true);

    const lista = [...a.organos.values()].filter((o) => o.id !== a.caparazon);
    if (a.apertura) {
      // la piel abierta estorbaría: se desvanece mientras los órganos están separados
      const piel = a.organos.get(a.caparazon).mallas;
      const desde = this.#opacidad(piel);
      piel.forEach((m) => (m.visible = true));
      // al juntar vuelve a su opacidad normal: tenue si hay un órgano elegido
      const hasta = separar ? 0 : a.seleccionado && a.seleccionado !== a.caparazon ? 0.12 : 1;
      this.#interpolar(0.6, (t) => this.#ponerOpacidad(piel, THREE.MathUtils.lerp(desde, hasta, t)),
        () => piel.forEach((m) => (m.visible = !separar)));
    }
    if (a.separacion === 'radial') return this.#separarRadial(lista, separar);

    // Los órganos se colocan en un anillo flotando sobre el cangrejo, como en una lámina de anatomía
    const centro = this.caja.getCenter(new THREE.Vector3());
    const radio = Math.max(this.caja.max.x - this.caja.min.x, this.caja.max.z - this.caja.min.z) * 0.5;
    const altura = this.caja.max.y + (this.caja.max.y - this.caja.min.y) * 0.7;
    const AUMENTO = 1.8; // separados se ven más grandes, para apreciar los detalles
    const anillo = new THREE.Box3().copy(this.caja);
    lista.forEach((org, i) => {
      const ang = -Math.PI / 2 + (i / lista.length) * Math.PI * 2;
      const destino = new THREE.Vector3(
        centro.x + Math.cos(ang) * radio,
        altura + (i % 2) * 0.25,
        centro.z - Math.sin(ang) * radio
      );
      const medio = org.caja.getSize(new THREE.Vector3()).multiplyScalar(AUMENTO / 2);
      anillo.expandByPoint(destino.clone().add(medio)).expandByPoint(destino.clone().sub(medio));
      for (const n of org.nodos) {
        const padre = n.nodo.parent;
        const origen = padre.localToWorld(n.base.clone()); // dónde está el origen del objeto en la escena
        // se escala alrededor del centro del órgano y se lleva ese centro al punto del anillo
        const mundo = destino.clone().sub(org.centro.clone().sub(origen).multiplyScalar(AUMENTO));
        const hasta = separar ? padre.worldToLocal(mundo) : n.base.clone();
        const desde = n.nodo.position.clone();
        const escDesde = n.factor;
        const escHasta = separar ? AUMENTO : 1;
        this.#interpolar(1, (t) => {
          n.nodo.position.lerpVectors(desde, hasta, t);
          n.factor = THREE.MathUtils.lerp(escDesde, escHasta, t);
          n.nodo.scale.copy(n.escala).multiplyScalar(n.factor);
        });
      }
    });

    this.cajaVista = separar ? anillo : this.cajaOrganos;
    this.encuadrar(true);
  }

  /** Vista «explotada»: cada órgano se aleja del centro y sale por el lado abierto. */
  #separarRadial(lista, separar) {
    const a = this.anatomia;
    const centro = this.cajaOrganos
      ? this.cajaOrganos.getCenter(new THREE.Vector3())
      : this.caja.getCenter(new THREE.Vector3());
    const salida = this.caja.getSize(new THREE.Vector3()).length() * 0.12;
    // sin piel (manatí) se encuadran solo los órganos; con media piel (delfín), también el cuerpo
    const vista = a.apertura ? new THREE.Box3() : new THREE.Box3().copy(this.cajaOrganos || this.caja);
    for (const org of lista) {
      // se abre sobre todo en vertical y hacia el lado del corte, y poco a lo largo del cuerpo
      const desplazamiento = org.centro.clone().sub(centro).multiply(a.reparto)
        .add(a.direccionTapa.clone().multiplyScalar(salida));
      vista.union(org.caja.clone().translate(desplazamiento));
      for (const n of org.nodos) {
        const desde = n.nodo.position.clone();
        const hasta = separar ? n.base.clone().add(this.#vectorLocal(n.nodo, desplazamiento)) : n.base.clone();
        this.#interpolar(1, (t) => n.nodo.position.lerpVectors(desde, hasta, t));
      }
    }
    // la esfera que envuelve una lámina larga y plana deja mucho margen: se acerca un poco más
    if (a.apertura) vista.setFromCenterAndSize(vista.getCenter(new THREE.Vector3()), vista.getSize(new THREE.Vector3()).multiplyScalar(0.92));
    this.cajaVista = separar ? vista : this.cajaOrganos;
    this.encuadrar(true);
  }

  #centroActual(org) {
    const caja = new THREE.Box3();
    org.nodos.forEach((n) => caja.expandByObject(n.nodo));
    return caja.getCenter(new THREE.Vector3());
  }

  /** Convierte un desplazamiento en coordenadas de la escena al espacio local del padre del nodo. */
  #vectorLocal(nodo, vectorMundo) {
    const padre = nodo.parent;
    padre.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(padre.matrixWorld).invert();
    const origen = new THREE.Vector3().applyMatrix4(inv);
    return vectorMundo.clone().applyMatrix4(inv).sub(origen);
  }

  #opacidad(mallas) {
    const m = mallas[0];
    return m ? [].concat(m.material)[0].opacity : 1;
  }

  #ponerOpacidad(mallas, valor) {
    for (const malla of mallas) {
      for (const mat of [].concat(malla.material)) {
        mat.opacity = valor;
        const transparente = valor < 0.999;
        if (mat.transparent !== transparente) {
          mat.transparent = transparente;
          mat.depthWrite = !transparente;
          mat.needsUpdate = true;
        }
      }
    }
  }

  #animarResaltado() {
    const a = this.anatomia;
    const org = a.seleccionado && a.organos.get(a.seleccionado);
    if (!org) return;
    a.tiempo += 0.05;
    const brillo = 0.35 + Math.sin(a.tiempo * 2) * 0.2; // pulso suave del color propio del órgano
    for (const m of org.mallas) {
      for (const mat of [].concat(m.material)) mat.emissive?.copy(mat.color).multiplyScalar(brillo);
    }
  }

  #activarSeleccion() {
    const lienzo = this.renderer.domElement;
    const rayo = new THREE.Raycaster();
    const puntero = new THREE.Vector2();
    let inicio = null;

    const organoBajo = (e) => {
      if (!this.anatomia) return null;
      const r = lienzo.getBoundingClientRect();
      puntero.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      rayo.setFromCamera(puntero, this.camara);
      const mallas = [];
      const a = this.anatomia;
      for (const org of a.organos.values()) {
        if (a.apertura && a.abierto && org.id === a.caparazon) continue; // la piel abierta no tapa los clics
        for (const m of org.mallas) if (m.visible && [].concat(m.material)[0].opacity > 0.1) mallas.push(m);
      }
      const golpe = rayo.intersectObjects(mallas, false)[0];
      return golpe ? golpe.object.userData.organo : null;
    };

    lienzo.addEventListener('pointerdown', (e) => (inicio = { x: e.clientX, y: e.clientY }));
    lienzo.addEventListener('pointerup', (e) => {
      if (!inicio || !this.anatomia) return;
      const movido = Math.hypot(e.clientX - inicio.x, e.clientY - inicio.y) > 6;
      inicio = null;
      if (!movido) this.#emitir('organo', { id: organoBajo(e) });
    });
    lienzo.addEventListener('pointermove', (e) => {
      if (!this.anatomia || e.buttons) return;
      const id = organoBajo(e);
      lienzo.style.cursor = id ? 'pointer' : '';
      if (id !== this.organoSobre) {
        this.organoSobre = id;
        this.#emitir('organo-sobre', { id, x: e.clientX, y: e.clientY });
      }
    });
    lienzo.addEventListener('pointerleave', () => {
      this.organoSobre = null;
      this.#emitir('organo-sobre', { id: null });
    });
  }

  /* ------------------------------------------------------------------ utilidades */

  #interpolar(duracion, paso, fin) {
    this.interpolaciones.push({ t: 0, duracion, paso, fin });
  }

  #avanzarInterpolaciones(dt) {
    if (!this.interpolaciones.length) return;
    this.interpolaciones = this.interpolaciones.filter((i) => {
      i.t = Math.min(1, i.t + dt / i.duracion);
      i.paso(facil(i.t));
      if (i.t >= 1) {
        i.fin?.();
        return false;
      }
      return true;
    });
  }

  #emitir(tipo, detail) {
    this.dispatchEvent(new CustomEvent(tipo, { detail }));
  }

  destruir() {
    this.renderer?.setAnimationLoop(null);
    this.#quitarModelo();
    this.observadorTamano?.disconnect();
    this.observadorPantalla?.disconnect();
    this.controles?.dispose();
    this.renderer?.dispose();
    this.renderer?.domElement.remove();
  }
}

/* Ambiente de luz suave (estudio submarino) para que los materiales PBR se vean bien. */
function crearEntorno(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const sala = new THREE.Scene();
  const geo = new THREE.SphereGeometry(10, 32, 16);
  const colores = [];
  const arriba = new THREE.Color(0xcfefff);
  const abajo = new THREE.Color(0x06223f);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const t = (pos.getY(i) / 10 + 1) / 2;
    const c = abajo.clone().lerp(arriba, Math.pow(t, 1.4));
    colores.push(c.r, c.g, c.b);
  }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colores, 3));
  sala.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ side: THREE.BackSide, vertexColors: true })));
  const panel = (x, y, z, w, h, intensidad, color = 0xffffff) => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(intensidad), side: THREE.DoubleSide })
    );
    m.position.set(x, y, z);
    m.lookAt(0, 0, 0);
    sala.add(m);
  };
  panel(0, 8, 2, 8, 4, 3);
  panel(-7, 3, 4, 3, 5, 1.6, 0x9be7ff);
  panel(7, 2, -3, 3, 4, 1.2, 0xffe2c0);
  const textura = pmrem.fromScene(sala, 0.04).texture;
  pmrem.dispose();
  return textura;
}

function texturaSombra() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, 'rgba(0,8,20,0.85)');
  grad.addColorStop(0.55, 'rgba(0,8,20,0.35)');
  grad.addColorStop(1, 'rgba(0,8,20,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
