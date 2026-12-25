(() => {
  const root = document.getElementById('visitors');
  const data = document.getElementById('visitor-data');
  let stats = data ? JSON.parse(data.textContent) : window.visitorDemo;
  if (!root || !stats?.regions?.length) return;

  function parseStats(source) {
    const isLegacy = Array.isArray(source.regions[0]);
    const parsedRegions = isLegacy
      ? source.regions.map(row => ({
          name: row[0],
          lon: row[1],
          lat: row[2],
          views: row.slice(3, 6),
          unknown_views: [0, 0, 0],
          cities: []
        }))
      : source.regions;
    const parsedPlaces = isLegacy || !source.places?.length
      ? parsedRegions.map(r => ({...r, country: r.name, kind: 'city'}))
      : source.places;
    return {views: source.views, regions: parsedRegions, places: parsedPlaces};
  }

  let {regions, places} = parseStats(stats);

  const map = root.querySelector('.visit-map');
  const tip = root.querySelector('.visit-tip');
  const select = root.querySelector('select');
  const detailText = root.querySelector('.visit-detail span');
  const legend = root.querySelector('.visit-legend');
  const periods = [...root.querySelectorAll('.visit-period button')];
  const modes = [...root.querySelectorAll('.visit-mode button')];
  const format = n => n.toLocaleString('en-US');

  let mode = stats.places?.length ? 'places' : 'countries';
  let period = 1;
  let selected = mode === 'places' ? 'Los Angeles' : 'United States';

  function regionByName(name) {
    return regions.find(r => r.name === name);
  }

  function activeItems() {
    const list = mode === 'places' ? places : regions;
    return list
      .filter(item => (item.views?.[period] || 0) > 0)
      .sort((a, b) => (b.views[period] || 0) - (a.views[period] || 0) || a.name.localeCompare(b.name));
  }

  function formatCountryDetail(item) {
    const pv = item.views[period];
    const base = `${format(pv)} page views`;
    if (item.city_state) return base;
    const activeCities = (item.cities || [])
      .map(c => ({name: c.name, pv: c.views ? (c.views[period] || 0) : (c.pv || 0)}))
      .filter(c => c.pv > 0)
      .sort((a, b) => b.pv - a.pv || a.name.localeCompare(b.name));
    const parts = activeCities.slice(0, 4).map(c => `${c.name} ${c.pv}`);
    const restCount = Math.max(0, activeCities.length - 4);
    const restViews = activeCities.slice(4).reduce((s, c) => s + c.pv, 0);
    if (restCount > 0) parts.push(`${restCount} other cities ${restViews}`);
    const unk = item.unknown_views?.[period] || 0;
    if (unk > 0) parts.push(`unrecorded ${unk}`);
    return parts.length ? `${base} — ${parts.join(', ')}` : base;
  }

  function formatPlaceDetail(item) {
    const pv = item.views[period];
    const reg = regionByName(item.country);
    const cTotal = reg ? reg.views[period] : pv;
    const base = `${format(pv)} page views`;
    if (item.kind === 'unrecorded') {
      return `${base} · no city recorded (${item.country}: ${format(cTotal)} total)`;
    }
    if (item.country === item.name) return base;
    return `${base} · ${item.country} (${format(cTotal)} total)`;
  }

  function choose(name, showTip) {
    const active = activeItems();
    const item = active.find(x => x.name === name);
    if (!item) return;
    selected = select.value = name;
    const marker = [...map.querySelectorAll('button')].find(b => b.value === name);
    for (const button of map.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button === marker));
    }
    detailText.textContent = mode === 'countries' ? formatCountryDetail(item) : formatPlaceDetail(item);
    tip.hidden = !showTip;
    if (showTip && marker) {
      const pv = item.views[period];
      const suffix = item.kind === 'unrecorded' ? '' : (item.country && item.country !== item.name ? `, ${item.country}` : '');
      tip.textContent = `${item.name}${suffix} · ${format(pv)} views`;
      const half = tip.offsetWidth / 2;
      tip.style.left = Math.max(half, Math.min(map.clientWidth - half, marker.offsetLeft)) + 'px';
      tip.style.top = marker.offsetTop - 15 + 'px';
    }
  }

  function render() {
    periods.forEach((b, i) => b.setAttribute('aria-pressed', String(i === period)));
    modes.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
    if (legend) legend.hidden = mode !== 'places';

    const activeRegions = regions.filter(r => (r.views?.[period] || 0) > 0);
    const active = activeItems();
    const pageViews = stats.views?.[period] ?? activeRegions.reduce((s, r) => s + r.views[period], 0);
    const cityCount = places.filter(p => p.kind !== 'unrecorded' && (p.views?.[period] || 0) > 0).length;

    root.querySelector('.visit-summary').textContent =
      `${periods[period].textContent} · ${format(pageViews)} page views · ${activeRegions.length} regions · ${cityCount} cities`;

    const dds = root.querySelectorAll('dd');
    if (dds[0]) dds[0].textContent = format(pageViews);
    if (dds[1]) dds[1].textContent = mode === 'places' ? `${activeRegions.length} / ${cityCount}` : format(activeRegions.length);
    const dt2 = root.querySelectorAll('dt')[1];
    if (dt2) dt2.textContent = mode === 'places' ? 'Regions / cities' : 'Countries & regions';

    map.querySelectorAll('button').forEach(b => b.remove());
    select.options.length = 0;
    tip.hidden = true;
    select.disabled = !active.length;
    if (!active.length) {
      detailText.textContent = 'No regional data';
      return;
    }

    const peak = Math.max(...active.map(item => item.views[period]));
    const peakLog = Math.log(peak);
    for (const item of active) {
      const pv = item.views[period];
      const label = item.country && item.country !== item.name && item.kind !== 'unrecorded'
        ? `${item.name}, ${item.country} (${format(pv)})`
        : `${item.name} (${format(pv)})`;
      select.add(new Option(label, item.name));

      const dot = document.createElement('button');
      dot.type = 'button';
      dot.value = item.name;
      if (item.kind === 'unrecorded') dot.className = 'is-unrecorded';
      dot.setAttribute('aria-label', `${item.name}, ${format(pv)} page views`);
      dot.style.left = (item.lon + 180) / 360 * 100 + '%';
      dot.style.top = (86 - item.lat) / 146 * 100 + '%';
      const ratio = peakLog > 0 ? Math.log(pv) / peakLog : 0;
      dot.style.setProperty('--size', (2.5 + 8.5 * Math.pow(ratio, 1.25)).toFixed(2) + 'px');
      dot.addEventListener('pointerenter', () => choose(item.name, true));
      dot.addEventListener('focus', () => choose(item.name, true));
      dot.addEventListener('click', () => choose(item.name, true));
      dot.addEventListener('blur', () => tip.hidden = true);
      map.append(dot);
    }

    const nextSelected = active.some(item => item.name === selected)
      ? selected
      : (active.some(item => item.name === 'Hong Kong') ? 'Hong Kong' : active[0].name);
    choose(nextSelected, false);
  }

  periods.forEach((b, i) => b.addEventListener('click', () => { period = i; render(); }));
  modes.forEach(b => b.addEventListener('click', () => { mode = b.dataset.mode; render(); }));
  select.addEventListener('change', () => choose(select.value, false));
  map.addEventListener('pointerleave', () => tip.hidden = true);

  const details = root.querySelector('details');
  let userToggle = false;
  details.querySelector('summary')?.addEventListener('pointerdown', () => { userToggle = true; });
  details.querySelector('summary')?.addEventListener('keydown', () => { userToggle = true; });
  details.addEventListener('toggle', () => {
    if (userToggle && details.open) root.scrollIntoView({block: 'nearest'});
    userToggle = false;
  });
  root.hidden = false;
  render();

  if (root.dataset.remoteUrl) {
    fetch(root.dataset.remoteUrl, {cache: 'no-cache'})
      .then(res => (res.ok ? res.json() : null))
      .then(remote => {
        if (!remote?.regions?.length || remote.periods?.[0] !== 7 || remote.periods?.[1] !== 30) return;
        stats = remote;
        ({regions, places} = parseStats(remote));
        render();
      })
      .catch(() => {});
  }
})();
