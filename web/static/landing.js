// Portada: ondas sonoras y texto que se escribe solo; tarjetas de ejemplo y entradas al hacer scroll.
(function () {
  'use strict';
  const reducido = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Ondas sonoras en la esquina inferior izquierda de la portada: varias
  // senoides con envolvente, que se desplazan y cambian de amplitud como una voz.
  function ondasSonoras() {
    const canvas = document.getElementById('ondas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let W = 0, H = 0;
    function ajustar() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = canvas.clientWidth; H = canvas.clientHeight;
      canvas.width = W * dpr; canvas.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    const capas = [
      { f: 1.6, v: 0.9, a: 1.0, o: 0.95, g: 2.2 },
      { f: 2.3, v: -1.3, a: 0.7, o: 0.55, g: 1.6 },
      { f: 3.1, v: 1.7, a: 0.5, o: 0.4, g: 1.3 },
      { f: 1.1, v: -0.6, a: 0.8, o: 0.3, g: 1.2 },
      { f: 4.2, v: 2.4, a: 0.35, o: 0.25, g: 1 },
    ];
    function dibujar(t) {
      ctx.clearRect(0, 0, W, H);
      const base = H * 0.58, largo = W * 0.92;
      // La "voz" sube y baja de intensidad con el tiempo.
      const habla = 0.55 + 0.45 * Math.abs(Math.sin(t * 0.9) * Math.sin(t * 0.37 + 1));
      capas.forEach((c) => {
        ctx.beginPath();
        for (let x = 0; x <= largo; x += 3) {
          const u = x / largo;
          const env = Math.exp(-Math.pow((u - 0.42) / 0.26, 2)); // centrada a la izquierda
          const y = base + Math.sin(u * Math.PI * 2 * c.f * 2 + t * c.v * 2) * env * H * 0.36 * c.a * habla;
          if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = `rgba(244,236,220,${c.o})`;
        ctx.lineWidth = c.g; ctx.lineJoin = 'round'; ctx.stroke();
      });
    }
    let visible = true;
    if ('IntersectionObserver' in window) new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);
    function cuadro(ms) { if (visible) dibujar(ms / 1000); requestAnimationFrame(cuadro); }
    window.addEventListener('resize', () => { ajustar(); dibujar(1); });
    ajustar();
    if (reducido) dibujar(1); else requestAnimationFrame(cuadro);
  }

  // Texto que se escribe solo, con el cursor parpadeando al final.
  function maquinaDeEscribir() {
    const caja = document.getElementById('tipeo');
    if (!caja) return;
    const frase = caja.parentElement.getAttribute('aria-label') || '';
    if (reducido) { caja.textContent = frase; return; }
    let i = 0;
    (function siguiente() {
      caja.textContent = frase.slice(0, i);
      if (i++ < frase.length) setTimeout(siguiente, frase[i - 2] === ',' ? 260 : 70);
    })();
  }

  // Barras de las tarjetas de ejemplo.
  function barras(id, n, animar) {
    const caja = document.getElementById(id);
    if (!caja) return;
    const lista = [];
    for (let i = 0; i < n; i++) { const b = document.createElement('span'); caja.appendChild(b); lista.push(b); }
    let fase = 0;
    function pintar() {
      fase += 0.09;
      lista.forEach((b, i) => {
        const v = 0.18 + 0.82 * Math.abs(Math.sin(i * 0.55 + fase) * Math.cos(i * 0.21 - fase * 0.6));
        b.style.height = Math.round(v * 100) + '%';
      });
    }
    pintar();
    if (animar && !reducido) setInterval(pintar, 110);
    return lista;
  }

  function ondaEjemplo() {
    const lista = barras('mock-wave', 90, false);
    if (!lista) return;
    // Resalta el tramo que "se está reproduciendo" (turno de Luis).
    lista.forEach((b, i) => { if (i >= 40 && i < 46) b.classList.add('activo'); });
  }

  // Entradas suaves al aparecer en pantalla.
  function entradas() {
    const elementos = document.querySelectorAll('[data-reveal], [data-stagger]');
    document.querySelectorAll('[data-stagger]').forEach((g) => {
      Array.from(g.children).forEach((hijo, i) => { hijo.style.transitionDelay = (i * 0.07) + 's'; });
    });
    if (reducido || !('IntersectionObserver' in window)) { elementos.forEach((el) => el.classList.add('visible')); return; }
    const obs = new IntersectionObserver((lista) => {
      lista.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('visible'); obs.unobserve(e.target); } });
    }, { rootMargin: '0px 0px -8% 0px' });
    elementos.forEach((el) => obs.observe(el));
  }

  // Resalta en el menú la sección visible.
  function menuActivo() {
    const enlaces = Array.from(document.querySelectorAll('.nav-links a'));
    if (!('IntersectionObserver' in window)) return;
    const obs = new IntersectionObserver((lista) => {
      lista.forEach((e) => {
        if (e.isIntersecting) enlaces.forEach((a) => a.classList.toggle('active', a.getAttribute('href') === '#' + e.target.id));
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    enlaces.map((a) => document.querySelector(a.getAttribute('href'))).filter(Boolean).forEach((s) => obs.observe(s));
  }

  ondasSonoras(); setTimeout(maquinaDeEscribir, 400); barras('live-bars', 30, true); ondaEjemplo(); entradas(); menuActivo();
})();
