(() => {
  const hero = document.querySelector('.hero');
  const chip = hero?.querySelector('.chip');
  if (!chip) return;
  // Each side uses all five non-corner tiles once per round, without repeating at the boundary.
  const sides = [...chip.querySelectorAll('.chip-side')].map(group => {
    const tiles = [...group.querySelectorAll('.chip-tile')];
    let pool = [];
    let current;
    return () => {
      if (!pool.length) pool = tiles.slice();
      const options = pool.filter(tile => tile !== current);
      const next = options[Math.floor(Math.random() * options.length)];
      pool.splice(pool.indexOf(next), 1);
      current?.classList.remove('is-lit');
      next.classList.add('is-lit');
      current = next;
    };
  });
  const motion = matchMedia('(prefers-reduced-motion: no-preference)');
  let timer;
  function syncLights() {
    clearInterval(timer);
    if (!motion.matches || document.hidden || sides.length !== 4) return;
    sides.forEach(light => light());
    const order = [0, 2, 1, 3];
    let step = 0;
    timer = setInterval(() => sides[order[step++ % 4]](), 1000);
  }
  motion.addEventListener('change', syncLights);
  document.addEventListener('visibilitychange', syncLights);
  syncLights();

  const spot = hero.querySelector('#chip-spot');
  const enabled = matchMedia('(any-hover: hover) and (prefers-reduced-motion: no-preference)');
  let frame = 0;

  function reset() {
    cancelAnimationFrame(frame);
    chip.classList.remove('is-near');
  }

  // Listen on the hero so the decorative SVG never blocks text or links.
  hero.addEventListener('pointermove', event => {
    if (!enabled.matches || event.pointerType === 'touch' || event.target.closest('a')) {
      reset();
      return;
    }
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const matrix = chip.getScreenCTM();
      if (!matrix) return;
      const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
      const distance = Math.max(Math.abs(point.x), Math.abs(point.y));
      if (distance > 106) return reset();
      spot.setAttribute('cx', point.x * .84);
      spot.setAttribute('cy', point.y * .84);
      chip.classList.add('is-near');
    });
  });
  hero.addEventListener('pointerleave', reset);
  hero.addEventListener('pointercancel', reset);
  enabled.addEventListener('change', reset);
  window.addEventListener('blur', reset);
})();
