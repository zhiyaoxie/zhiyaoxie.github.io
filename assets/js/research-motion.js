// Each diagram owns its timing via data-motion="effect delay-ms duration-ms".
(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  if (!window.IntersectionObserver || !Element.prototype.animate) return;

  function travel(x, y) {
    return {opacity: [0, 1, 1, 0], transform: ['translate(0,0)', `translate(${x}px,${y}px)`]};
  }

  function frames(node, effect) {
    switch (effect) {
      case 'draw': {
        const length = node.getTotalLength();
        return {strokeDasharray: [String(length), String(length)], strokeDashoffset: [length, 0]};
      }
      case 'pulse': return {transform: ['scale(1)', 'scale(1.4)', 'scale(1)'], fill: [node.getAttribute('fill'), '#58bcb2', node.getAttribute('fill')]};
      case 'grow': return {transform: ['scaleY(.1)', 'scaleY(1)']};
      case 'light': return {fill: [node.getAttribute('fill'), '#c4abff', node.getAttribute('fill')]};
      case 'teal': return {fill: ['#e8f6f4', '#99ded2', '#e8f6f4']};
      case 'cut': return {strokeDashoffset: [45, 0], opacity: [.15, 1]};
      case 'bridge': return {strokeWidth: [2, 4, 2], stroke: ['#7852c8', '#388986', '#7852c8']};
      case 'down': return travel(0, 17);
      case 'request': return travel(85, 0);
      case 'return': return travel(-74, 0);
    }
  }

  document.querySelectorAll('object.research-illustration').forEach((image, index) => {
    const card = image.closest('.card');
    let animations = [];
    let pending = false;

    function stop() {
      pending = false;
      animations.forEach(animation => animation.cancel());
      animations = [];
    }

    function play(delay = 0) {
      if (reduced.matches) return;
      const svg = image.contentDocument?.documentElement;
      if (svg?.localName !== 'svg') {
        pending = true;
        return;
      }
      stop();
      for (const node of svg.querySelectorAll('[data-motion]')) {
        const [effect, start, duration] = node.dataset.motion.split(' ');
        node.style.transformBox = 'fill-box';
        node.style.transformOrigin = effect === 'grow' ? 'center bottom' : 'center';
        animations.push(node.animate(frames(node, effect), {
          duration: Number(duration), delay: delay + Number(start),
          easing: 'ease-in-out', fill: effect === 'grow' ? 'backwards' : 'none'
        }));
      }
    }

    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        observer.disconnect();
        play((index % 3) * 420);
      }
    }, {threshold: .55});
    observer.observe(image);
    image.addEventListener('load', () => { if (pending) play(); });
    card.addEventListener('pointerenter', event => {
      if (event.pointerType === 'mouse') play();
    });
    card.addEventListener('focusin', () => play());
    card.addEventListener('click', event => { if (!event.target.closest('a')) play(); });
    reduced.addEventListener('change', stop);
  });
})();
