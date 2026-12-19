(() => {
  for (const line of document.querySelectorAll('.publist span[style*="DimGray"], .feature-paper span[style*="DimGray"]')) {
    for (const node of [...line.childNodes]) {
      if (node.nodeType !== Node.TEXT_NODE || !node.nodeValue.trim()) continue;
      const frag = document.createDocumentFragment();
      const parts = node.nodeValue.split(/(,)/);
      for (let i = 0; i < parts.length; i++) {
        const part = parts[i];
        if (part === ',') {
          if (frag.lastChild?.classList?.contains('author-nowrap')) frag.lastChild.append(',');
          else frag.append(',');
          continue;
        }
        const m = part.match(/^(\s*(?:and\s+)?)([\s\S]*?)(\s*)$/);
        const prefix = m[1], body = m[2], suffix = m[3];
        if (prefix) frag.append(prefix);
        const words = body.trim().split(/\s+/);
        if (body && words.length >= 2 && words.length <= 4 && !/authors/i.test(body)) {
          const span = document.createElement('span');
          span.className = 'author-nowrap';
          span.textContent = body;
          frag.append(span);
        } else if (body) {
          frag.append(body);
        }
        if (suffix) frag.append(suffix);
      }
      node.replaceWith(frag);
    }
  }
})();
(() => {
  const host = document.querySelector('.publist');
  if (!host) return;
  const search = document.getElementById('pq');
  const year = document.getElementById('py');
  const area = document.getElementById('pa');
  const venue = document.getElementById('pv');
  const areas = {
    'EDA': ['DAC', 'ICCAD', 'DATE', 'TCAD', 'TODAES', 'ASPDAC', 'ASP-DAC', 'ISEDA', 'ISLPED', 'ISPD', 'ISQED', 'LAD'],
    'Computer Architecture': ['MICRO', 'ISCA', 'HPCA', 'ASPLOS', 'FPGA', 'TRETS'],
    'AI': ['NeurIPS', 'ICLR', 'EMNLP']
  };
  const rows = [...host.querySelectorAll('ul > li')].filter(li =>
    li.querySelector('a.btn, span[style*="DarkBlue"]'));
  const data = rows.map(li => {
    const text = li.textContent;
    const label = (li.querySelector('a')?.textContent || '').trim();
    const name = label.replace(/['’].*|[- ]Early.*/i, '');
    const match = label.match(/['’](\d{2})/) || text.match(/\b(20\d{2})\b/);
    const date = /early/i.test(label) ? 'Early Access' :
      match ? (match[1].length === 2 ? '20' + match[1] : match[1]) : 'Other';
    const peer = Boolean(li.closest('.peer-reviewed'));
    const group = Object.keys(areas).find(key => areas[key].includes(name)) || 'Others';
    return {li, text: text.toLowerCase(), venue: name, year: date, area: peer ? group : '', peer};
  });
  const papers = data.filter(d => d.peer);
  const years = [...new Set(papers.map(d => d.year))].sort().reverse();
  for (const value of years) year.add(new Option(value, value));
  for (const key of [...Object.keys(areas), 'Others']) area.add(new Option(key, key));

  function updateVenues() {
    const previous = venue.value;
    const papersInArea = papers.filter(d => !area.value || d.area === area.value);
    const names = [...new Set(papersInArea.map(d => d.venue).filter(Boolean))];
    venue.options.length = 1;
    for (const name of names.sort((a, b) => a.localeCompare(b))) {
      venue.add(new Option(name === 'ASPDAC' ? 'ASP-DAC' : name, name));
    }
    venue.value = names.includes(previous) ? previous : '';
  }

  function apply() {
    const query = search.value.toLowerCase().trim();
    const active = Boolean(query || year.value || area.value || venue.value);
    let count = 0;
    for (const d of data) {
      const visible = d.text.includes(query) && (!year.value || year.value === d.year)
        && (!area.value || area.value === d.area) && (!venue.value || venue.value === d.venue);
      d.li.hidden = !visible;
      if (visible && d.peer) count++;
    }
    document.getElementById('pcount').textContent =
      `Showing ${count} of ${papers.length} peer-reviewed publications`;
    for (const ul of host.querySelectorAll('ul')) {
      const items = [...ul.children].filter(x => x.tagName === 'LI');
      for (const item of items) if (!rows.includes(item)) item.hidden = active;
      if (items.length) ul.hidden = items.every(x => x.hidden);
    }
    for (const heading of host.querySelectorAll('h1,h2,h3,p,hr')) {
      const next = heading.nextElementSibling;
      if (next?.tagName === 'UL') heading.hidden = next.hidden;
      else if (heading.tagName === 'HR') heading.hidden = active;
    }
  }

  area.addEventListener('change', () => {
    venue.value = '';
    updateVenues();
    apply();
  });
  for (const control of [search, year, venue]) control.addEventListener('input', apply);
  document.getElementById('pr').addEventListener('click', () => {
    search.value = year.value = area.value = venue.value = '';
    updateVenues();
    apply();
  });
  updateVenues();
  document.getElementById('pubfilters').hidden = false;
  apply();
})();
(()=>{document.querySelectorAll('.award-gallery').forEach(g=>{const slides=[...g.querySelectorAll('figure')], count=g.querySelector('.gallery-count'), toggle=g.querySelector('[data-toggle]');let i=0,playing=!matchMedia('(prefers-reduced-motion: reduce)').matches,timer;function show(n){i=(n+slides.length)%slides.length;slides.forEach((s,j)=>s.hidden=j!==i);count.textContent=(i+1)+' / '+slides.length}function stop(){clearInterval(timer)}function start(){stop();if(playing)timer=setInterval(()=>show(i+1),20000)}function sync(){toggle.textContent=playing?'Pause':'Play';toggle.setAttribute('aria-label',playing?'Pause slideshow':'Play slideshow')}g.querySelector('[data-prev]').onclick=()=>{show(i-1);start()};g.querySelector('[data-next]').onclick=()=>{show(i+1);start()};toggle.onclick=()=>{playing=!playing;sync();start()};g.addEventListener('mouseenter',stop);g.addEventListener('mouseleave',start);g.addEventListener('focusin',stop);g.addEventListener('focusout',e=>{if(!g.contains(e.relatedTarget))start()});show(0);sync();start()})})();
