/*
 * Mar de Vida Panamá — lógica de la página.
 *  - Rutas: «#/» (inicio), «#/especie/<id>» (explorador 3D) y «#/especie/<id>/anatomia». Cualquier otro «#ancla» baja a esa sección del inicio.
 *  - Galería generada desde js/datos/especies.js
 *  - Explorador: modo Modelo 3D / Anatomía, botón de sonido y botón de animación.
 *  - Videojuego: prototipo en js/juego/prototipo.js
 */
import { ESPECIES, PROXIMAMENTE } from './datos/especies.js';
import { Visor3D } from './visor/Visor3D.js';
import './juego/prototipo.js'; // prototipo del videojuego «Inmersión» (sección #videojuego)

const $ = (sel) => document.querySelector(sel);

const vistas = {
  inicio: $('#vista-inicio'),
  explorador: $('#vista-explorador'),
};

/* ================================================================ menú móvil */
const menuBoton = $('.menu-boton');
menuBoton.addEventListener('click', () => {
  const abierto = menuBoton.getAttribute('aria-expanded') === 'true';
  menuBoton.setAttribute('aria-expanded', String(!abierto));
  document.body.classList.toggle('menu-abierto', !abierto);
});
$('#menu').addEventListener('click', (e) => {
  if (e.target.closest('a')) {
    menuBoton.setAttribute('aria-expanded', 'false');
    document.body.classList.remove('menu-abierto');
  }
});
window.addEventListener('scroll', () => document.body.classList.toggle('con-scroll', scrollY > 10), { passive: true });
$('#anio').textContent = new Date().getFullYear();

/* ================================================================ galería */
function pintarGaleria() {
  const tarjetas = ESPECIES.map(
    (e, i) => `
    <li>
      <a class="tarjeta" href="#/especie/${e.id}" style="--retraso:${i * 80}ms">
        <span class="tarjeta-imagen">
          <img src="${e.foto}" alt="${e.nombre}" loading="lazy" width="800" height="600">
          <span class="chip">3D interactivo</span>
        </span>
        <span class="tarjeta-cuerpo">
          <span>
            <span class="tarjeta-nombre">${e.nombre}</span>
            <span class="tarjeta-lema">${e.lema}</span>
          </span>
          <span class="tarjeta-flecha" aria-hidden="true">→</span>
        </span>
        <span class="tarjeta-extras">
          ${e.modelos.organos ? '<span>Anatomía</span>' : ''}
          ${e.sonido ? '<span>Sonido</span>' : ''}
          ${e.animaciones?.accion ? '<span>Animación</span>' : ''}
        </span>
      </a>
    </li>`
  );
  const pronto = PROXIMAMENTE.map(
    ({ nombre, foto }) => `
    <li>
      <div class="tarjeta tarjeta-pronto" aria-disabled="true">
        <span class="tarjeta-imagen">
          ${foto ? `<img src="${foto}" alt="${nombre}" loading="lazy" width="800" height="600">` : '<span class="pronto-icono" aria-hidden="true"></span>'}
          <span class="chip chip-tenue">Próximamente</span>
        </span>
        <span class="tarjeta-cuerpo"><span><span class="tarjeta-nombre">${nombre}</span><span class="tarjeta-lema">Modelo en preparación</span></span></span>
      </div>
    </li>`
  );
  $('#galeria').innerHTML = tarjetas.concat(pronto).join('');
  $('#creditos-modelos').innerHTML = ESPECIES.map((e) => `<span><b>${e.nombre}:</b> ${e.creditos}</span>`).join('');
}

/* ================================================================ portada (desfile de animales) */
// Orden en que aparecen en la portada; los que no estén aquí salen después, en el orden del catálogo
const ORDEN_PORTADA = ['cangrejo', 'manati', 'delfin', 'ballena', 'tortuga'];
const SEGUNDOS_POR_ANIMAL = 8;

let visorPortada = null;
const portada = { lista: [], indice: -1, temporizador: null, cambiando: false, pendiente: null };

function iniciarPortada() {
  portada.lista = [...ESPECIES].sort((a, b) => posPortada(a) - posPortada(b));
  if (!portada.lista.length || !Visor3D.webglDisponible()) return;
  visorPortada = new Visor3D($('#portada-visor'), { controles: false, autoGiro: true, encuadre: 0.92 });

  $('#portada-puntos').innerHTML = portada.lista
    .map((e, i) => `<button type="button" role="tab" aria-selected="false" aria-label="${e.nombre}" data-i="${i}"></button>`)
    .join('');
  $('#portada-puntos').addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-i]');
    if (b) mostrarEnPortada(Number(b.dataset.i));
  });
  // si la pestaña está oculta o la portada no se ve, el desfile espera
  document.addEventListener('visibilitychange', () => !document.hidden && programarSiguiente());
  mostrarEnPortada(0);
}

const posPortada = (e) => {
  const i = ORDEN_PORTADA.indexOf(e.id);
  return i === -1 ? ORDEN_PORTADA.length : i;
};

async function mostrarEnPortada(i) {
  if (portada.cambiando) return void (portada.pendiente = i); // se atiende al terminar el cambio en curso
  if (i === portada.indice) return;
  portada.cambiando = true;
  clearTimeout(portada.temporizador);
  const e = portada.lista[i];
  const lienzo = $('#portada-visor');
  const ficha = $('#portada-especie');

  // se descarga mientras el animal anterior sigue en pantalla, y luego se hace el cambio
  const descarga = fetch(e.modelos.normal).then((r) => r.blob()).catch(() => null);
  if (portada.indice !== -1) {
    lienzo.classList.add('cambiando');
    ficha.classList.add('cambiando');
  }
  await Promise.all([descarga, esperar(portada.indice === -1 ? 0 : 650)]);

  const anim = e.animaciones || {};
  await visorPortada.cargar(e.modelos.normal, { reposo: anim.reposo });
  // el cangrejo baila; los demás nadan a su ritmo normal (el salto del delfín no cabe en la portada)
  if (anim.accion && anim.accion !== anim.reposo && !anim.enSitio) visorPortada.reproducirAccion(anim.accion);

  portada.indice = i;
  ficha.href = `#/especie/${e.id}`;
  ficha.querySelector('.portada-nombre').textContent = e.nombre;
  ficha.querySelector('.portada-cientifico').textContent = e.cientifico;
  document.querySelectorAll('#portada-puntos button').forEach((b, j) => b.setAttribute('aria-selected', String(j === i)));
  lienzo.classList.add('cargado');
  lienzo.classList.remove('cambiando');
  ficha.classList.remove('cambiando');
  $('#portada-ficha').classList.add('visible');
  portada.cambiando = false;
  if (portada.pendiente !== null) {
    const siguiente = portada.pendiente;
    portada.pendiente = null;
    return mostrarEnPortada(siguiente);
  }
  programarSiguiente();
}

function programarSiguiente() {
  clearTimeout(portada.temporizador);
  if (portada.indice === -1) return;
  portada.temporizador = setTimeout(() => {
    const visible = !document.hidden && visorPortada?.enPantalla && !visorPortada.pausado;
    if (!visible) return programarSiguiente(); // vuelve a intentar más tarde, sin cargar nada
    mostrarEnPortada((portada.indice + 1) % portada.lista.length);
  }, SEGUNDOS_POR_ANIMAL * 1000);
}

const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

/* ================================================================ explorador */
const estado = {
  especie: null,
  modo: 'normal',
  organo: null,
  separado: false,
};
let visor = null;
const audio = new Audio();
audio.preload = 'none';

function crearVisor() {
  if (visor) return visor;
  visor = new Visor3D($('#visor'), { controles: true, autoGiro: true });
  visor.addEventListener('estado', (e) => pintarEstadoVisor(e.detail));
  visor.addEventListener('accion', (e) => pintarBotonAnimacion(e.detail.activa));
  visor.addEventListener('autogiro', (e) => $('#btn-giro').setAttribute('aria-pressed', String(e.detail.activo)));
  visor.addEventListener('organo', (e) => elegirOrgano(e.detail.id === estado.organo ? null : e.detail.id));
  visor.addEventListener('organo-sobre', (e) => mostrarEtiqueta(e.detail));
  return visor;
}

function pintarEstadoVisor({ estado: est, progreso, error }) {
  const caja = $('#visor-estado');
  $('#escenario').dataset.estado = est;
  if (est === 'cargando') {
    const pct = Math.round((progreso || 0) * 100);
    caja.innerHTML = `<div class="cargando"><span class="anillo"></span><span>Cargando modelo… ${pct ? pct + ' %' : ''}</span></div>`;
  } else if (est === 'error') {
    caja.innerHTML = `<div class="error-visor"><strong>Algo salió mal</strong><span>${error}</span>
      <button type="button" class="boton boton-fantasma boton-chico" data-reintentar>Reintentar</button></div>`;
  } else {
    caja.innerHTML = '';
  }
}
$('#visor-estado').addEventListener('click', (e) => {
  if (e.target.closest('[data-reintentar]')) cambiarModo(estado.modo, true);
});

async function abrirEspecie(id, modo = 'normal') {
  const especie = ESPECIES.find((e) => e.id === id);
  if (!especie) return mostrarVista('inicio');
  mostrarVista('explorador');
  crearVisor();
  document.title = `${especie.nombre} en 3D — Mar de Vida Panamá`;
  $('#migas-nombre').textContent = especie.nombre;

  if (estado.especie !== especie) {
    estado.especie = especie;
    pararSonido();
    prepararSonido(especie);
    $('#modo-organos').hidden = !especie.modelos.organos;
    await cambiarModo(modo, true);
  } else if (modo !== estado.modo) {
    await cambiarModo(modo);
  }
}

async function cambiarModo(modo, forzar = false) {
  const e = estado.especie;
  if (!e || (modo === estado.modo && !forzar)) return;
  if (modo === 'organos' && !e.modelos.organos) modo = 'normal';
  estado.modo = modo;
  estado.organo = null;
  estado.separado = false;

  document.querySelectorAll('.modo').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.modo === modo)));
  $('#escenario').dataset.modo = modo;
  pintarPanel();
  pintarBotonAnimacion(false);
  $('#pista').textContent =
    modo === 'organos'
      ? 'Toca un órgano para ver qué hace · Arrastra para girar'
      : 'Arrastra para girar · Rueda o pellizco para acercar';

  if (modo === 'normal') {
    await visor.cargar(e.modelos.normal, {
      reposo: e.animaciones?.reposo,
      velocidadReposo: e.animaciones?.velocidadReposo,
      enSitio: e.animaciones?.enSitio,
    });
    visor.setAutoGiro(true);
  } else {
    await visor.cargar(e.modelos.organos);
    if (visor.modelo) {
      visor.configurarAnatomia(e.anatomia);
      visor.setAutoGiro(false);
      setTimeout(() => visor.abrirCaparazon(true), 350);
    }
  }
  $('#btn-animacion').disabled = !(modo === 'normal' && e.animaciones?.accion && visor.tieneClip(e.animaciones.accion));
}

document.querySelector('.modos').addEventListener('click', (ev) => {
  const b = ev.target.closest('.modo');
  if (b) cambiarModo(b.dataset.modo);
});
document.querySelector('.modos').addEventListener('keydown', (ev) => {
  if (!['ArrowLeft', 'ArrowRight'].includes(ev.key)) return;
  const botones = [...document.querySelectorAll('.modo:not([hidden])')];
  const i = botones.findIndex((b) => b.getAttribute('aria-selected') === 'true');
  const sig = botones[(i + (ev.key === 'ArrowRight' ? 1 : -1) + botones.length) % botones.length];
  sig.focus();
  cambiarModo(sig.dataset.modo);
});

/* ---------- panel lateral ---------- */
function pintarPanel() {
  const e = estado.especie;
  const panel = $('#panel');
  if (estado.modo === 'normal') {
    panel.innerHTML = `
      <p class="antetitulo">Ficha de la especie</p>
      <h1 class="panel-titulo">${e.nombre}</h1>
      <p class="panel-cientifico">${e.cientifico}</p>
      <p>${e.descripcion}</p>
      <dl class="datos">
        ${e.datos.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}
      </dl>
      <p class="curiosidad"><strong>¿Sabías que…?</strong> ${e.curiosidad}</p>
      ${e.modelos.organos ? `<button type="button" class="boton boton-primario" data-ir-anatomia>Ver por dentro <span aria-hidden="true">→</span></button>` : ''}
      <p class="panel-credito">${e.creditos}</p>`;
    return;
  }

  const organos = e.anatomia.organos;
  const sel = organos.find((o) => o.id === estado.organo);
  panel.innerHTML = `
    <p class="antetitulo">Anatomía</p>
    <h1 class="panel-titulo">${e.nombre} por dentro</h1>
    <p class="panel-ayuda" ${sel ? 'hidden' : ''}>Toca un órgano en el modelo o en la lista para saber qué hace.</p>
    <div class="organo-ficha" ${sel ? '' : 'hidden'}>
      ${
        sel
          ? `<p class="organo-sistema" style="--color:${sel.color}">${sel.sistema}</p>
             <h2>${sel.nombre}</h2><p>${sel.texto}</p>`
          : ''
      }
    </div>
    ${agruparPorSistema(organos)
      .map(
        ([sistema, lista]) => `
      <h3 class="organos-grupo">${sistema}</h3>
      <ul class="organos" role="list">
        ${lista
          .map(
            (o) => `<li><button type="button" class="organo" data-organo="${o.id}" aria-pressed="${o.id === estado.organo}"
              style="--color:${o.color}"><span class="punto"></span>${o.nombre}</button></li>`
          )
          .join('')}
      </ul>`
      )
      .join('')}
    ${e.anatomia.nota ? `<p class="panel-credito">${e.anatomia.nota}</p>` : ''}
    <div class="panel-acciones">
      <button type="button" class="boton boton-fantasma" data-separar aria-pressed="${estado.separado}">
        ${estado.separado ? 'Juntar órganos' : 'Separar órganos'}
      </button>
      <button type="button" class="boton boton-fantasma" data-todos ${estado.organo ? '' : 'disabled'}>Ver todos</button>
    </div>`;
}

/** [[sistema, [órganos…]], …] en el orden en que aparecen en los datos. */
function agruparPorSistema(organos) {
  const grupos = new Map();
  for (const o of organos) {
    if (!grupos.has(o.sistema)) grupos.set(o.sistema, []);
    grupos.get(o.sistema).push(o);
  }
  return [...grupos];
}

$('#panel').addEventListener('click', (ev) => {
  if (ev.target.closest('[data-ir-anatomia]')) return cambiarModo('organos');
  const org = ev.target.closest('[data-organo]');
  if (org) return elegirOrgano(org.dataset.organo === estado.organo ? null : org.dataset.organo);
  if (ev.target.closest('[data-separar]')) {
    estado.separado = !estado.separado;
    visor.separarOrganos(estado.separado);
    return pintarPanel();
  }
  if (ev.target.closest('[data-todos]')) return elegirOrgano(null);
});

function elegirOrgano(id) {
  if (estado.modo !== 'organos') return;
  estado.organo = id;
  visor.seleccionarOrgano(id);
  pintarPanel();
  if (id) $('#panel').scrollTo({ top: 0, behavior: 'smooth' });
  // en pantallas pequeñas, al elegir de la lista se sube al visor para ver el órgano resaltado
  if (id && matchMedia('(max-width: 1000px)').matches) {
    $('#escenario').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

function mostrarEtiqueta({ id, x, y }) {
  const et = $('#etiqueta-flotante');
  const org = id && estado.especie?.anatomia.organos.find((o) => o.id === id);
  if (!org) {
    et.hidden = true;
    return;
  }
  const r = $('#visor').getBoundingClientRect();
  et.textContent = org.nombre;
  et.style.setProperty('--color', org.color);
  et.style.left = `${x - r.left}px`;
  et.style.top = `${y - r.top}px`;
  et.hidden = false;
}

/* ---------- sonido ---------- */
async function prepararSonido(especie) {
  const btn = $('#btn-sonido');
  btn.disabled = true;
  $('#sonido-estado').textContent = 'Buscando…';
  let existe = false;
  if (especie.sonido) {
    try {
      const r = await fetch(especie.sonido, { method: 'HEAD', cache: 'no-store' });
      existe = r.ok && !(r.headers.get('content-type') || '').includes('text/html');
    } catch {
      existe = false;
    }
  }
  if (estado.especie !== especie) return;
  btn.disabled = !existe;
  btn.title = existe ? '' : 'El sonido de esta especie aún no está disponible';
  $('#sonido-estado').textContent = existe ? 'Escuchar' : 'Próximamente';
  if (existe) audio.src = especie.sonido;
}

function pararSonido() {
  audio.pause();
  audio.currentTime = 0;
}

$('#btn-sonido').addEventListener('click', async () => {
  if (!audio.paused) return pararSonido();
  try {
    audio.currentTime = 0;
    await audio.play();
  } catch (err) {
    console.error('No se pudo reproducir el sonido', err);
  }
});
const pintarSonido = (sonando) => {
  $('#btn-sonido').setAttribute('aria-pressed', String(sonando));
  if (!$('#btn-sonido').disabled) $('#sonido-estado').textContent = sonando ? 'Sonando…' : 'Escuchar';
};
audio.addEventListener('play', () => pintarSonido(true));
audio.addEventListener('pause', () => pintarSonido(false));
audio.addEventListener('ended', () => pintarSonido(false));

/* ---------- animación ---------- */
function pintarBotonAnimacion(activa) {
  const e = estado.especie;
  $('#btn-animacion').setAttribute('aria-pressed', String(activa));
  $('#animacion-estado').textContent = activa ? 'Detener' : e?.animaciones?.accionNombre || 'Mover';
}

$('#btn-animacion').addEventListener('click', () => {
  const e = estado.especie;
  if (visor.accionActiva) visor.detenerAccion();
  else visor.reproducirAccion(e.animaciones.accion);
});

/* ---------- herramientas del escenario ---------- */
$('#btn-giro').addEventListener('click', () => visor.setAutoGiro(!visor.autoGiro));
$('#btn-restablecer').addEventListener('click', () => {
  if (estado.modo === 'organos') {
    estado.organo = null;
    if (estado.separado) {
      estado.separado = false;
      visor.separarOrganos(false);
    }
    pintarPanel();
  }
  visor.restablecer();
});
$('#btn-pantalla').addEventListener('click', () => {
  const esc = $('#escenario');
  if (document.fullscreenElement) document.exitFullscreen();
  else esc.requestFullscreen?.().catch(() => {});
});

/* ================================================================ rutas */
function mostrarVista(nombre) {
  for (const [k, el] of Object.entries(vistas)) el.hidden = k !== nombre;
  document.body.dataset.vista = nombre;
  visorPortada?.pausar(nombre !== 'inicio');
  visor?.pausar(nombre !== 'explorador');
  if (nombre !== 'explorador') {
    pararSonido();
    document.title = 'Mar de Vida Panamá — Descubre la vida bajo el mar';
  }
}

function enrutar() {
  const hash = decodeURIComponent(location.hash);
  // #/especie/<id> abre el modelo · #/especie/<id>/anatomia abre directo la vista por dentro
  const m = hash.match(/^#\/especie\/([\w-]+)(\/anatomia)?/);
  if (m) {
    abrirEspecie(m[1], m[2] ? 'organos' : 'normal');
    scrollTo({ top: 0 });
    return;
  }
  const venia = document.body.dataset.vista;
  mostrarVista('inicio');
  const destino = hash.length > 1 && !hash.startsWith('#/') ? document.getElementById(hash.slice(1)) : null;
  if (destino) destino.scrollIntoView({ behavior: venia === 'explorador' ? 'instant' : 'smooth' });
  else if (venia === 'explorador' || hash === '#/') scrollTo({ top: 0, behavior: 'instant' });
}

window.addEventListener('hashchange', enrutar);
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && document.body.dataset.vista === 'explorador' && estado.organo) elegirOrgano(null);
});

pintarGaleria();
iniciarPortada();
enrutar();
