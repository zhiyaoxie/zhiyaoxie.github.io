(() => {
  const hero = document.querySelector('.hero');
  const chip = hero?.querySelector('.chip');
  if (!chip) return;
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
