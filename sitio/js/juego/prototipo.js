/*
 * Inmersión — prototipo del videojuego de buceo de Mar de Vida Panamá.
 *
 * Versión inicial en 2D (canvas): el buzo sigue al ratón, al dedo o a las flechas y debe encontrar
 * a los animales del catálogo antes de quedarse sin oxígeno. Cada animal encontrado se puede abrir
 * en el visor 3D. La versión completa (mundo 3D, zonas de Panamá, misiones) está en desarrollo.
 */
import { ESPECIES } from '../datos/especies.js';

const SEGUNDOS_OXIGENO = 70;
const RADIO_ENCUENTRO = 58; // px: qué tan cerca debe pasar el buzo para descubrir al animal

const $ = (sel) => document.querySelector(sel);
const pantalla = $('#juego-pantalla');
const lienzo = $('#juego-lienzo');

if (pantalla && lienzo) iniciar();

function iniciar() {
  const ctx = lienzo.getContext('2d');
  const portada = $('#juego-portada');
  const aviso = $('#juego-aviso');
  const cuenta = $('#juego-cuenta');
  const barraOxigeno = $('#juego-oxigeno');

  let an = 0, al = 0, dpr = 1;
  let jugando = false, visible = false, ultimo = 0, tiempo = 0;
  let oxigeno = 1;
  const teclas = new Set();
  const buzo = { x: 0, y: 0, vx: 0, vy: 0, dir: 1, destino: null };
  const burbujas = [];
  const particulas = Array.from({ length: 60 }, () => ({ x: Math.random(), y: Math.random(), r: Math.random() * 1.6 + 0.4, v: Math.random() * 0.3 + 0.1 }));

  // Cada animal del catálogo aparece como una «burbuja de foto» escondida en el mapa
  const animales = ESPECIES.map((e) => {
    const img = new Image();
    img.src = e.foto;
    return { id: e.id, nombre: e.nombre, img, x: 0, y: 0, base: { x: 0, y: 0 }, fase: Math.random() * 6, hallado: false };
  });

  function medir() {
    const r = pantalla.getBoundingClientRect();
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    an = r.width; al = r.height;
    lienzo.width = Math.round(an * dpr);
    lienzo.height = Math.round(al * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!jugando) dibujar();
  }

  function repartir() {
    // posiciones repartidas por la pantalla, lejos del punto de salida del buzo (izquierda)
    const zonas = [[0.42, 0.3], [0.72, 0.22], [0.88, 0.62], [0.55, 0.72], [0.25, 0.68], [0.7, 0.45]]
      .sort(() => Math.random() - 0.5);
    animales.forEach((a, i) => {
      const [zx, zy] = zonas[i % zonas.length];
      a.base = { x: zx + (Math.random() - 0.5) * 0.08, y: zy + (Math.random() - 0.5) * 0.08 };
      a.hallado = false;
    });
  }

  function empezar() {
    repartir();
    oxigeno = 1;
    tiempo = 0;
    buzo.x = an * 0.1; buzo.y = al * 0.45; buzo.vx = buzo.vy = 0; buzo.destino = null;
    burbujas.length = 0;
    actualizarHud();
    ocultarAviso();
    portada.hidden = true;
    jugando = true;
    ultimo = performance.now();
    requestAnimationFrame(bucle);
  }

  function terminar(titulo, texto, boton) {
    jugando = false;
    portada.querySelector('.juego-etiqueta').textContent = titulo;
    portada.querySelector('.juego-titulo').textContent = texto;
    portada.querySelector('.juego-ayuda').innerHTML =
      'Este es un primer prototipo. El juego completo, con mundo 3D y misiones, <b>continuará…</b>';
    $('#juego-empezar').innerHTML = `${boton} <span aria-hidden="true">→</span>`;
    portada.hidden = false;
  }

  function actualizarHud() {
    const n = animales.filter((a) => a.hallado).length;
    cuenta.textContent = `${n} / ${animales.length}`;
    barraOxigeno.style.width = `${Math.max(0, oxigeno) * 100}%`;
  }

  let temporizadorAviso = null;
  function mostrarAviso(html) {
    aviso.innerHTML = html;
    aviso.hidden = false;
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(ocultarAviso, 3200);
  }
  function ocultarAviso() { aviso.hidden = true; }

  /* ------------------------------------------------------------ bucle */
  function bucle(ahora) {
    if (!jugando) return;
    const dt = Math.min((ahora - ultimo) / 1000, 0.05);
    ultimo = ahora;
    if (visible && !document.hidden) {
      actualizar(dt);
      dibujar();
    }
    requestAnimationFrame(bucle);
  }

  function actualizar(dt) {
    tiempo += dt;

    // movimiento: flechas/WASD o seguir al puntero
    let ax = 0, ay = 0;
    if (teclas.has('ArrowLeft') || teclas.has('a')) ax -= 1;
    if (teclas.has('ArrowRight') || teclas.has('d')) ax += 1;
    if (teclas.has('ArrowUp') || teclas.has('w')) ay -= 1;
    if (teclas.has('ArrowDown') || teclas.has('s')) ay += 1;
    if (ax || ay) {
      buzo.destino = null;
      const l = Math.hypot(ax, ay);
      buzo.vx += (ax / l) * 900 * dt;
      buzo.vy += (ay / l) * 900 * dt;
    } else if (buzo.destino) {
      const dx = buzo.destino.x - buzo.x, dy = buzo.destino.y - buzo.y;
      const d = Math.hypot(dx, dy);
      if (d > 4) { buzo.vx += (dx / d) * Math.min(d * 6, 900) * dt; buzo.vy += (dy / d) * Math.min(d * 6, 900) * dt; }
    }
    const roce = Math.pow(0.08, dt); // el agua frena
    buzo.vx *= roce; buzo.vy *= roce;
    buzo.x = Math.min(Math.max(buzo.x + buzo.vx * dt, 30), an - 30);
    buzo.y = Math.min(Math.max(buzo.y + buzo.vy * dt, 40), al - 40);
    if (Math.abs(buzo.vx) > 8) buzo.dir = Math.sign(buzo.vx);

    // burbujas del regulador
    if (Math.random() < dt * 4) burbujas.push({ x: buzo.x + buzo.dir * 16, y: buzo.y - 10, r: 2 + Math.random() * 3, v: 40 + Math.random() * 30 });
    for (const b of burbujas) { b.y -= b.v * dt; b.x += Math.sin((b.y + b.r) * 0.08) * 0.4; }
    while (burbujas.length && burbujas[0].y < -10) burbujas.shift();

    // animales: flotan suavemente; se descubren al acercarse
    for (const a of animales) {
      a.x = a.base.x * an + Math.sin(tiempo * 0.6 + a.fase) * 14;
      a.y = a.base.y * al + Math.cos(tiempo * 0.8 + a.fase) * 10;
      if (!a.hallado && Math.hypot(a.x - buzo.x, a.y - buzo.y) < RADIO_ENCUENTRO) {
        a.hallado = true;
        mostrarAviso(`Encontraste: ${a.nombre} <a href="#/especie/${a.id}">Verlo en 3D →</a>`);
        actualizarHud();
        if (animales.every((x) => x.hallado)) {
          setTimeout(() => terminar('Bitácora completa', '¡Encontraste a todos!', 'Bucear otra vez'), 900);
        }
      }
    }

    oxigeno -= dt / SEGUNDOS_OXIGENO;
    if (Math.floor(tiempo * 5) !== Math.floor((tiempo - dt) * 5)) actualizarHud();
    if (oxigeno <= 0) terminar('Sin oxígeno', 'Hay que subir a respirar', 'Intentar de nuevo');
  }

  /* ------------------------------------------------------------ dibujo */
  function dibujar() {
    if (!an || !al) return;
    // agua
    const g = ctx.createLinearGradient(0, 0, 0, al);
    g.addColorStop(0, '#0b5a8c');
    g.addColorStop(0.45, '#073a66');
    g.addColorStop(1, '#021529');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, an, al);

    // rayos de sol
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 4; i++) {
      const x = an * (0.2 + i * 0.22) + Math.sin(tiempo * 0.3 + i) * 20;
      const rg = ctx.createLinearGradient(0, 0, 0, al * 0.8);
      rg.addColorStop(0, 'rgba(170,235,255,0.16)');
      rg.addColorStop(1, 'rgba(170,235,255,0)');
      ctx.fillStyle = rg;
      ctx.beginPath();
      ctx.moveTo(x - 20, 0); ctx.lineTo(x + 30, 0); ctx.lineTo(x + 120, al * 0.8); ctx.lineTo(x + 30, al * 0.8);
      ctx.fill();
    }
    ctx.restore();

    // partículas en suspensión
    ctx.fillStyle = 'rgba(200,240,255,0.35)';
    for (const p of particulas) {
      const y = ((p.y - tiempo * p.v * 0.05) % 1 + 1) % 1;
      ctx.beginPath(); ctx.arc(p.x * an, y * al, p.r, 0, Math.PI * 2); ctx.fill();
    }

    fondoMarino();

    // animales
    for (const a of animales) {
      if (!jugando) { a.x = a.base.x * an; a.y = a.base.y * al; } // escena quieta detrás de la portada
      burbujaAnimal(a);
    }

    // burbujas del buzo
    ctx.strokeStyle = 'rgba(220,250,255,0.7)';
    ctx.lineWidth = 1.2;
    for (const b of burbujas) { ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.stroke(); }

    if (jugando || buzo.x) dibujarBuzo();
  }

  function fondoMarino() {
    const base = al * 0.9;
    ctx.fillStyle = '#062a3f';
    ctx.beginPath();
    ctx.moveTo(0, al);
    for (let x = 0; x <= an; x += 20) ctx.lineTo(x, base + Math.sin(x * 0.02) * 10 + Math.sin(x * 0.007) * 14);
    ctx.lineTo(an, al);
    ctx.fill();
    // corales y algas sencillos
    const colores = ['#e8735a', '#f2b24b', '#d65a9a', '#2fd4f4', '#14c8c0'];
    for (let i = 0; i < 14; i++) {
      const x = (i + 0.5) * (an / 14) + Math.sin(i * 7.3) * 12;
      const y = base + Math.sin(x * 0.02) * 10 + 6;
      const h = 22 + ((i * 37) % 30);
      ctx.strokeStyle = colores[i % colores.length];
      ctx.lineWidth = 4;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.quadraticCurveTo(x + Math.sin(tiempo + i) * 8, y - h * 0.6, x + Math.sin(tiempo * 0.8 + i) * 10, y - h);
      ctx.stroke();
    }
  }

  function burbujaAnimal(a) {
    const r = Math.min(an, al) * 0.075;
    ctx.save();
    ctx.translate(a.x, a.y);
    // halo
    const halo = ctx.createRadialGradient(0, 0, r * 0.6, 0, 0, r * 1.6);
    halo.addColorStop(0, a.hallado ? 'rgba(47,212,244,0.45)' : 'rgba(47,212,244,0.12)');
    halo.addColorStop(1, 'rgba(47,212,244,0)');
    ctx.fillStyle = halo;
    ctx.beginPath(); ctx.arc(0, 0, r * 1.6, 0, Math.PI * 2); ctx.fill();
    // foto recortada en círculo (borrosa y oscura hasta que se descubre)
    ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.closePath();
    ctx.save();
    ctx.clip();
    if (a.img.complete && a.img.naturalWidth) {
      if (!a.hallado) ctx.filter = 'blur(6px) brightness(0.35) saturate(0.3)';
      const lado = Math.min(a.img.naturalWidth, a.img.naturalHeight);
      ctx.drawImage(a.img, (a.img.naturalWidth - lado) / 2, (a.img.naturalHeight - lado) / 2, lado, lado, -r, -r, r * 2, r * 2);
      ctx.filter = 'none';
    } else {
      ctx.fillStyle = '#0a2440'; ctx.fillRect(-r, -r, r * 2, r * 2);
    }
    ctx.restore();
    ctx.lineWidth = 2;
    ctx.strokeStyle = a.hallado ? '#8be9ff' : 'rgba(139,233,255,0.35)';
    ctx.stroke();
    // signo de interrogación o nombre
    ctx.textAlign = 'center';
    if (!a.hallado) {
      ctx.fillStyle = 'rgba(255,255,255,0.75)';
      ctx.font = `800 ${Math.round(r * 0.8)}px "Plus Jakarta Sans", sans-serif`;
      ctx.textBaseline = 'middle';
      ctx.fillText('?', 0, 2);
    } else {
      ctx.fillStyle = '#ffffff';
      ctx.font = '700 12px "Plus Jakarta Sans", sans-serif';
      ctx.textBaseline = 'top';
      ctx.fillText(a.nombre, 0, r + 8);
    }
    ctx.restore();
  }

  function dibujarBuzo() {
    const { x, y, dir } = buzo;
    const patada = Math.sin(tiempo * 9) * 0.35;
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(dir, 1);
    ctx.rotate(Math.max(-0.4, Math.min(0.4, buzo.vy / 600)));
    // aletas
    ctx.fillStyle = '#f2b24b';
    for (const s of [-1, 1]) {
      ctx.save();
      ctx.translate(-30, s * 4);
      ctx.rotate(s * patada);
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-18, -7); ctx.lineTo(-18, 7); ctx.closePath(); ctx.fill();
      ctx.restore();
    }
    // piernas y cuerpo (traje de neopreno)
    ctx.strokeStyle = '#0d1b2a';
    ctx.lineWidth = 7; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(-6, 0); ctx.lineTo(-30, -4 + patada * 6); ctx.moveTo(-6, 2); ctx.lineTo(-30, 4 - patada * 6); ctx.stroke();
    ctx.fillStyle = '#12263d';
    ctx.beginPath(); ctx.ellipse(4, 0, 18, 9, 0, 0, Math.PI * 2); ctx.fill();
    // tanque de aire
    ctx.fillStyle = '#e8c547';
    ctx.beginPath(); ctx.roundRect(-8, -14, 22, 8, 4); ctx.fill();
    // brazo
    ctx.strokeStyle = '#12263d'; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(10, 2); ctx.lineTo(26, 8 + Math.sin(tiempo * 4) * 2); ctx.stroke();
    // cabeza y máscara
    ctx.fillStyle = '#12263d';
    ctx.beginPath(); ctx.arc(25, -3, 8, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#2fd4f4';
    ctx.beginPath(); ctx.roundRect(26, -7, 8, 6, 2); ctx.fill();
    ctx.restore();
  }

  /* ------------------------------------------------------------ controles */
  const puntoEn = (e) => {
    const r = lienzo.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };
  lienzo.addEventListener('pointermove', (e) => { if (jugando && (e.pointerType === 'mouse' || e.buttons)) buzo.destino = puntoEn(e); });
  lienzo.addEventListener('pointerdown', (e) => { if (jugando) buzo.destino = puntoEn(e); });
  window.addEventListener('keydown', (e) => {
    if (!jugando || !visible) return;
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'a', 'd', 'w', 's'].includes(k)) {
      teclas.add(k);
      e.preventDefault(); // que las flechas no muevan la página mientras se juega
    }
  });
  window.addEventListener('keyup', (e) => teclas.delete(e.key.length === 1 ? e.key.toLowerCase() : e.key));
  $('#juego-empezar').addEventListener('click', empezar);

  new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(pantalla);
  new ResizeObserver(medir).observe(pantalla);
  repartir();
  medir();
  // dibuja la escena de fondo detrás de la portada cuando cargan las fotos
  animales.forEach((a) => (a.img.onload = () => !jugando && dibujar()));
}
