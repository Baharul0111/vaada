/* UI-Pro kit — artwork, decoration, charts and layout builders.
   Everything is drawn in SVG/CSS (no image files) and recolours with --accent. */
(function (R) {
  'use strict';
  const e = R.esc, I = R.icon;

  // ---------- Artwork (drawn in SVG, recolours with the page accent) ----------
  let n = 0;
  const uid = () => `a${++n}`;
    const star4 = (x, y, s, fill) => `<path transform="translate(${x} ${y}) scale(${s})" fill="${fill}" d="M0-12C.6-3.6 3.6-.6 12 0 3.6.6.6 3.6 0 12-.6 3.6-3.6.6-12 0-3.6-.6-.6-3.6 0-12z"/>`;

  /** Hero: glossy black sphere with a glyph/word, wrapped in flowing accent ribbons. Recolours with --accent. */
  R.heroArt = (letter = 'A', cls = '') => {
    const k = uid();
    return `<svg viewBox="0 0 640 640" aria-hidden="true">
      <defs>
        <radialGradient id="${k}s" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="#6a6a6a"/><stop offset=".42" stop-color="#1d1d1d"/><stop offset="1" stop-color="#030303"/></radialGradient>
        <radialGradient id="${k}r" cx=".78" cy=".82" r=".55"><stop offset="0" style="stop-color:var(--accent)" stop-opacity=".95"/><stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></radialGradient>
        <linearGradient id="${k}b" x1="0" x2="1"><stop offset="0" style="stop-color:var(--accent)" stop-opacity="0"/><stop offset=".45" style="stop-color:var(--accent)"/><stop offset=".62" stop-color="#FFD9C7"/><stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></linearGradient>
        <linearGradient id="${k}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".5" style="stop-color:var(--accent)"/><stop offset="1" style="stop-color:var(--accent-2)"/></linearGradient>
        <filter id="${k}f" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>
        <filter id="${k}f2" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.5"/></filter>
      </defs>
      <g class="spin-slow"><circle cx="320" cy="320" r="292" fill="none" stroke="#111" stroke-opacity=".12"/><circle cx="320" cy="28" r="4" fill="#111"/></g>
      <path class="flow" d="M10 440 C 170 300, 390 560, 640 330" fill="none" stroke="url(#${k}b)" stroke-width="46" filter="url(#${k}f)" opacity=".75"/>
      <path class="flow" d="M30 210 C 200 120, 470 380, 630 250" fill="none" stroke="url(#${k}b)" stroke-width="22" filter="url(#${k}f)" opacity=".55" style="animation-duration:8s"/>
      <g class="bob">
        <ellipse cx="330" cy="560" rx="150" ry="18" fill="#000" opacity=".18" filter="url(#${k}f)"/>
        <circle cx="320" cy="320" r="178" fill="url(#${k}s)"/>
        <circle cx="320" cy="320" r="178" fill="url(#${k}r)"/>
        <ellipse cx="262" cy="232" rx="70" ry="38" transform="rotate(-28 262 232)" fill="#fff" opacity=".22" filter="url(#${k}f)"/>
        <text x="320" y="330" text-anchor="middle" dominant-baseline="central" class="${cls}" font-size="210" fill="url(#${k}g)">${letter}</text>
      </g>
      <path class="flow" d="M40 300 C 220 210, 400 470, 620 440" fill="none" stroke="url(#${k}b)" stroke-width="12" stroke-linecap="round" style="animation-duration:5s"/>
      <path d="M60 330 C 240 250, 400 490, 610 470" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="2" filter="url(#${k}f2)"/>
      <circle cx="540" cy="520" r="26" style="fill:var(--accent)" class="bob"/>
      ${star4(560, 110, 1.4, '#111')}${star4(88, 560, 1, 'var(--accent)')}${star4(112, 120, .7, '#111')}
    </svg>`;
  };

  /** Glossy black torus with accent glow — used for process, auth and next-class cards. */
  R.knot = ({ cls = 'knot-svg' } = {}) => {
    const k = uid();
    return `<svg class="${cls}" viewBox="0 0 600 420" aria-hidden="true">
      <defs>
        <linearGradient id="${k}t" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4a4a4a"/><stop offset=".35" stop-color="#0c0c0c"/><stop offset=".7" stop-color="#262626"/><stop offset="1" stop-color="#050505"/></linearGradient>
        <linearGradient id="${k}b" x1="0" x2="1"><stop offset="0" style="stop-color:var(--accent)" stop-opacity="0"/><stop offset=".5" style="stop-color:var(--accent)"/><stop offset=".65" stop-color="#FFD9C7"/><stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></linearGradient>
        <filter id="${k}f" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="8"/></filter>
        <filter id="${k}f2" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2"/></filter>
      </defs>
      <ellipse class="flow" cx="300" cy="215" rx="270" ry="92" transform="rotate(-12 300 215)" fill="none" stroke="url(#${k}b)" stroke-width="26" filter="url(#${k}f)" opacity=".8"/>
      <g class="bob">
        <ellipse cx="300" cy="210" rx="170" ry="104" transform="rotate(-18 300 210)" fill="none" stroke="url(#${k}t)" stroke-width="62"/>
        <ellipse cx="300" cy="210" rx="196" ry="128" transform="rotate(-18 300 210)" fill="none" style="stroke:var(--accent)" stroke-width="7" stroke-dasharray="260 700" stroke-dashoffset="-380" filter="url(#${k}f2)" opacity=".95"/>
        <ellipse cx="300" cy="210" rx="146" ry="80" transform="rotate(-18 300 210)" fill="none" style="stroke:var(--accent)" stroke-width="5" stroke-dasharray="160 700" stroke-dashoffset="-40" filter="url(#${k}f2)" opacity=".8"/>
        <ellipse cx="300" cy="210" rx="180" ry="114" transform="rotate(-18 300 210)" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-dasharray="120 900" stroke-dashoffset="-560" opacity=".55" filter="url(#${k}f2)"/>
      </g>
      <path class="flow" d="M20 300 C 160 380, 420 120, 590 170" fill="none" stroke="url(#${k}b)" stroke-width="8" stroke-linecap="round"/>
      ${star4(46, 130, 1.1, 'currentColor')}${star4(560, 330, .8, 'var(--accent)')}
    </svg>`;
  };

  /** Scene: architecture planes, accent sun, optional walking figures (people: 0, 1 or 2). */
  R.sceneArt = ({ people: count = 2 } = {}) => {
    const k = uid();
    const people = `<circle cx="402" cy="236" r="10.5"/><path d="M391 250q11-6 22 0l6 56-4 34h-8l-4-30-3 30h-8l-5-34z"/>
      <path d="M414 276l20 14" stroke="#141414" stroke-width="5" stroke-linecap="round"/>
      <circle cx="444" cy="282" r="8"/><path d="M436 293q8-4 16 0l4 34-4 13h-5l-2-14-2 14h-5l-4-13z"/>`;
    return `<svg viewBox="0 0 640 420" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <linearGradient id="${k}bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E4E1DC"/><stop offset="1" stop-color="#C9C5BF"/></linearGradient>
        <linearGradient id="${k}w" x1="0" x2="1"><stop offset="0" stop-color="#8E8A85"/><stop offset="1" stop-color="#55524E"/></linearGradient>
        <linearGradient id="${k}fl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#EDEAE6"/><stop offset="1" stop-color="#B9B5AF"/></linearGradient>
        <radialGradient id="${k}sun" cx=".45" cy=".4" r=".7"><stop offset="0" stop-color="#FFB089"/><stop offset=".55" style="stop-color:var(--accent)"/><stop offset="1" style="stop-color:var(--accent-2)"/></radialGradient>
      </defs>
      <rect width="640" height="420" fill="url(#${k}bg)"/>
      <circle cx="430" cy="200" r="138" fill="url(#${k}sun)"/>
      <polygon points="0,0 230,0 175,420 0,420" fill="url(#${k}w)"/>
      <polygon points="0,90 230,0 205,170 0,250" fill="#3E3B38" opacity=".55"/>
      <polygon points="120,420 300,300 640,318 640,420" fill="url(#${k}fl)"/>
      <polygon points="175,420 300,300 330,300 230,420" fill="#fff" opacity=".35"/>
      ${count ? `<g fill="#141414">${count === 1 ? people.split('<circle cx="444"')[0].replace(/<path d="M414 276[^>]*>/, '') : people}</g>
      <g fill="#141414" opacity=".18" transform="translate(0 680) scale(1 -1)">${count === 1 ? people.split('<circle cx="444"')[0].replace(/<path d="M414 276[^>]*>/, '') : people}</g>` : ''}
    </svg>`;
  };

  /** Card art: a big glossy word/glyph with a soft ribbon. color defaults to the accent. */
  R.wordArt = ({ text = 'Aa', color = 'var(--accent)', cls = '', size } = {}) => {
    const k = uid(); const c = color;
    return `<svg viewBox="0 0 360 190" preserveAspectRatio="xMidYMax meet" aria-hidden="true">
      <defs>
        <linearGradient id="${k}g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a2a2a"/><stop offset=".55" style="stop-color:${c}"/><stop offset="1" stop-color="#111"/></linearGradient>
        <linearGradient id="${k}r" x1="0" x2="1"><stop offset="0" style="stop-color:${c}" stop-opacity="0"/><stop offset=".5" style="stop-color:${c}"/><stop offset="1" style="stop-color:${c}" stop-opacity="0"/></linearGradient>
        <filter id="${k}f" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="7"/></filter>
      </defs>
      <path d="M-10 150 C 90 90, 230 210, 370 110" fill="none" stroke="url(#${k}r)" stroke-width="26" filter="url(#${k}f)" opacity=".7"/>
      <ellipse cx="180" cy="182" rx="120" ry="10" fill="#000" opacity=".18" filter="url(#${k}f)"/>
      <text x="180" y="132" text-anchor="middle" class="${cls}" font-family="var(--font-display)" font-weight="800" font-size="${size || (text.length > 4 ? 84 : 110)}" fill="url(#${k}g)">${R.esc(text)}</text>
      <path d="M10 168 C 110 120, 240 220, 350 140" fill="none" style="stroke:${c}" stroke-width="3" stroke-linecap="round" opacity=".9"/>
    </svg>`;
  };

  /** Dark studio card art (people, projects, products): accent sun, horizon, outlined initials. */
  R.cardArt = ({ title = 'Item', color = 'var(--accent)', seed = title } = {}) => {
    const k = uid(); const c = color; const t = { name: title };
    const h = [...String(seed)].reduce((s, ch) => s + ch.charCodeAt(0), 0);
    const sx = 200 + (h % 5) * 30, sy = 110 + (h % 3) * 20;
    return `<svg viewBox="0 0 400 330" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <radialGradient id="${k}bg" cx=".5" cy=".35" r=".9"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#0b0b0b"/></radialGradient>
        <radialGradient id="${k}s" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".35" style="stop-color:${c}"/><stop offset="1" style="stop-color:${c}" stop-opacity=".85"/></radialGradient>
        <linearGradient id="${k}i" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity=".25"/></linearGradient>
        <linearGradient id="${k}fade" x1="0" y1="0" x2="0" y2="1"><stop offset=".45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".85"/></linearGradient>
      </defs>
      <rect width="400" height="330" fill="url(#${k}bg)"/>
      <circle cx="${sx}" cy="${sy}" r="92" fill="url(#${k}s)"/>
      <polygon points="0,330 0,250 400,170 400,330" fill="#1a1a1a" opacity=".85"/>
      <line x1="0" y1="250" x2="400" y2="170" stroke="#fff" stroke-opacity=".12"/>
      <text x="384" y="215" text-anchor="end" font-family="var(--font-display)" font-weight="900" font-stretch="125%" font-size="140" letter-spacing="-6" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="1.5">${R.esc(R.initials(t.name))}</text>
      <rect width="400" height="330" fill="url(#${k}fade)"/>
    </svg>`;
  };

  R.glowStar = () => {
    const k = uid();
    return `<svg class="glow" viewBox="0 0 260 260" aria-hidden="true"><defs><radialGradient id="${k}" cx=".5" cy=".5" r=".5"><stop offset="0" style="stop-color:var(--accent)" stop-opacity=".7"/><stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></radialGradient>
      <linearGradient id="${k}l" x1="0" x2="1"><stop offset="0" style="stop-color:var(--accent)" stop-opacity="0"/><stop offset=".5" stop-color="#FFE0D3"/><stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></linearGradient></defs>
      <circle cx="130" cy="130" r="120" fill="url(#${k})"/><rect x="0" y="128.5" width="260" height="3" fill="url(#${k}l)"/>${star4(130, 130, 2.2, '#FFE9DF')}</svg>`;
  };

  R.brandMark = (size = 36, letter = (window.SITE?.name || 'R')[0]) => `<svg width="${size}" height="${size}" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="11" style="fill:var(--ink)"/><text x="19" y="28" text-anchor="middle" font-family="var(--font-display)" font-weight="900" font-size="22" style="fill:var(--bg)">${e(letter)}</text><circle cx="31" cy="30" r="3.2" style="fill:var(--accent)"/></svg>`;

  // ---------- v4 decoration helpers ----------
  R.sparkle = (size = 24) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 0c.4 6.6 1.6 10.6 12 12-10.4 1.4-11.6 5.4-12 12-.4-6.6-1.6-10.6-12-12C10.4 10.6 11.6 6.6 12 0z"/></svg>`;
  R.twinkle = (style, size = 22, ink = false) => `<span class="twinkle ${ink ? 'ink' : ''}" style="${style}" aria-hidden="true">${R.sparkle(size)}</span>`;
  R.dots = (style) => `<span class="dots" style="${style}" aria-hidden="true"></span>`;
  R.ghost = (text, style) => `<span class="ghost-num" style="${style}" aria-hidden="true">${text}</span>`;
  R.curveBg = (v = 'a') => {
    const paths = {
      a: '<path d="M-20 420 C 300 120, 700 560, 1460 160"/><path class="o" d="M-20 470 C 320 200, 760 600, 1460 230"/>',
      b: '<path d="M-20 120 C 420 420, 900 -40, 1460 360"/><path class="o" d="M-20 170 C 460 470, 940 10, 1460 410"/>',
      c: '<path d="M1460 80 C 1000 380, 500 80, -20 520"/>',
    };
    return `<svg class="curve-bg" viewBox="0 0 1440 600" preserveAspectRatio="none" aria-hidden="true"><g vector-effect="non-scaling-stroke">${paths[v].replace(/<path /g, '<path vector-effect="non-scaling-stroke" ')}</g></svg>`;
  };
  let sb = 0;
  R.spinBadge = (text = 'Book a free class • 30 minutes • ', href = '#/teachers') => {
    const id = `sb${++sb}`;
    return `<a class="spin-badge" href="${href}" aria-label="${R.esc(text)}"><svg class="ring-text" viewBox="0 0 132 132"><defs><path id="${id}" d="M66 66 m-50 0 a50 50 0 1 1 100 0 a50 50 0 1 1 -100 0"/></defs><text><textPath href="#${id}">${R.esc(text.repeat(2).slice(0, 52))}</textPath></text></svg><span class="core">${R.icon('arrowUR', 22)}</span></a>`;
  };
  R.band = (words) => {
    const cls = ['f', '', 'o', ''];
    const one = words.map((w, i) => `<span class="w ${cls[i % 4]}">${R.esc(w)}</span><span class="s">${R.sparkle(26)}</span>`).join('');
    return `<div class="band" aria-hidden="true"><div class="track">${one}${one}</div></div>`;
  };
  R.miniSpark = (vals) => {
    const max = Math.max(...vals), min = Math.min(...vals);
    const d = vals.map((v, i) => `${i ? 'L' : 'M'}${(i * 90) / (vals.length - 1)},${24 - ((v - min) / (max - min || 1)) * 20}`).join(' ');
    return `<svg class="sp" viewBox="0 0 90 26" aria-hidden="true"><path d="${d}"/></svg>`;
  };

  /** Area line chart (single series, accent). values: numbers, labels: x labels. */
  let ch = 0;
  R.areaChart = (values, labels, { max, suffix = '', w = 520, h = 210 } = {}) => {
    if (!values.length) return '';
    const id = `ch${++ch}`;
    const L = 30, Rr = 18, T = 22, B = 28;
    const top = max || Math.ceil(Math.max(...values) * 1.2) || 1;
    const x = (i) => L + (values.length === 1 ? (w - L - Rr) / 2 : (i * (w - L - Rr)) / (values.length - 1));
    const y = (v) => T + (1 - v / top) * (h - T - B);
    const line = values.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
    const area = `${line} L${x(values.length - 1)},${h - B} L${x(0)},${h - B} Z`;
    const ticks = [0, .25, .5, .75, 1].map((f) => (top >= 10 ? Math.round(top * f) : Math.round(top * f * 10) / 10));
    const last = values.length - 1;
    return `<svg class="chart-area" viewBox="0 0 ${w} ${h}" role="img" aria-label="Trend chart">
      <defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--accent)" stop-opacity=".28"/><stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></linearGradient></defs>
      <g class="grid">${ticks.map((t) => `<line x1="${L}" x2="${w - Rr}" y1="${y(t)}" y2="${y(t)}"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${t}</text>`).join('')}</g>
      ${labels.map((l, i) => `<text x="${x(i)}" y="${h - 8}" text-anchor="middle">${R.esc(l)}</text>`).join('')}
      <path class="ar" d="${area}" fill="url(#${id})"/><path class="ln" d="${line}"/>
      ${values.map((v, i) => `<circle class="${i === last ? 'last' : ''}" cx="${x(i)}" cy="${y(v)}" r="${i === last ? 6 : 4}"><title>${R.esc(labels[i])}: ${v}${suffix}</title></circle>`).join('')}
      <g transform="translate(${Math.min(x(last), w - 40)} ${y(values[last]) - 16})"><rect x="-24" y="-16" width="48" height="22" rx="11" fill="#111"/><text x="0" y="-1" text-anchor="middle" style="fill:#fff;font-weight:800">${values[last]}${suffix}</text></g>
    </svg>`;
  };

  R.donut = (pct, label = '') => {
    const c = 2 * Math.PI * 54;
    return `<div class="donut"><svg viewBox="0 0 132 132" aria-hidden="true"><circle class="bgc" cx="66" cy="66" r="54"/><circle class="fg" cx="66" cy="66" r="54" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${(c * (1 - pct / 100)).toFixed(1)}" style="--c:${c.toFixed(1)}"/></svg><div class="center"><b>${pct}%</b>${label ? `<div class="tiny muted">${label}</div>` : ''}</div></div>`;
  };

  R.hbars = (rows) => rows.map(([l, v, max]) => `<div class="hbar"><span>${R.esc(l)}</span><span class="tr"><i style="--w:${Math.round((v / max) * 100)}%"></i></span><b>${v}</b></div>`).join('');

  /** 24-hour ribbon: India teacher hours vs the viewer's local time. */
  R.tzRibbon = (tz) => {
    const p = R.localParts(new Date(), 'Asia/Kolkata');
    const nowH = p.hh;
    const prime = (H) => (H >= 5 && H < 8) || (H >= 19 && H < 23);
    const compact = (iso, z) => R.fTime(iso, z).replace(':00', '').replace(' AM', 'a').replace(' PM', 'p');
    const cells = Array.from({ length: 24 }, (_, H) => {
      const iso = R.zonedToUtc(p.y, p.m, p.d, H * 60, 'Asia/Kolkata').toISOString();
      return { H, india: compact(iso, 'Asia/Kolkata'), you: compact(iso, tz) };
    });
    const row = (name, key) => `<div class="rowz"><span class="nm">${name}</span>${cells.map((c) => `<span class="hr24 ${prime(c.H) ? 'on' : ''} ${c.H === nowH ? 'now' : ''}" title="${c.india} India = ${c.you} your time">${c[key]}</span>`).join('')}</div>`;
    return `${row('India', 'india')}${row('Your time', 'you')}
      <div class="legend"><span><i></i>Teacher hours — mornings & evenings in India</span><span><i style="background:transparent;outline:1.5px solid #fff"></i>Now in India</span><span>Shown for ${R.esc(R.tzLabel(tz))}</span></div>`;
  };


  // ---------- Layout builders (driven by window.SITE in js/site.js) ----------
  R.navHtml = (path) => {
    const S = window.SITE;
    const active = (h) => (h === '#/' ? path === '/' : path.startsWith(h.slice(1)));
    return `<header class="nav" id="nav"><div class="container bar">
      <a href="#/" class="wordmark">${R.brandMark(36)}<span>${e(S.name)}</span></a>
      <nav class="nav-links" aria-label="Main">${S.nav.map(([h, l]) => `<a href="${h}" class="${active(h) ? 'active' : ''}">${e(l)}</a>`).join('')}</nav>
      <div class="nav-cta"><a class="btn sm hide-m" href="${S.cta.href}">${e(S.cta.label)} ${I('arrow', 16)}</a></div>
      <button class="icon-btn burger" data-action="drawer" aria-label="Menu">${I('menu', 22)}</button>
    </div></header>
    <div class="drawer" id="drawer"><div class="panel">
      <div class="row between"><span class="wordmark">${R.brandMark(34)} ${e(S.name)}</span><button class="icon-btn" data-action="drawer" aria-label="Close">${I('x', 24)}</button></div>
      <nav class="mt-6">${S.nav.map(([h, l]) => `<a class="dl" href="${h}">${e(l)}</a>`).join('')}</nav>
      <div class="row wrap" style="margin-top:auto"><a class="btn accent" href="${S.cta.href}">${e(S.cta.label)}</a></div>
    </div></div>`;
  };

  R.ctaBanner = (title, sub, href, label) => `<div class="cta" data-reveal>${R.glowStar()}
      <div style="position:relative"><div class="h3">${title}</div><p class="small" style="opacity:.7;margin:6px 0 0">${sub}</p></div>
      <a class="btn accent" href="${href}" style="position:relative">${label} ${I('arrow', 16)}</a></div>`;

  R.footerHtml = () => {
    const S = window.SITE;
    return `<footer class="footer"><div class="container">
      ${R.ctaBanner(S.footerCta.title, S.footerCta.sub, S.cta.href, S.cta.label)}
      <div class="top">
        <a href="#/" class="wordmark">${R.brandMark(36)}<span>${e(S.name)}</span></a>
        <div class="footer-links">${S.nav.map(([h, l]) => `<a href="${h}">${e(l)}</a>`).join('')}</div>
        <div class="social">${['mail', 'message', 'play', 'heart'].map((ic) => `<a href="#/contact" aria-label="${ic}">${I(ic, 17)}</a>`).join('')}</div>
      </div>
      <div class="row between wrap mt-2 small muted"><span>© ${new Date().getFullYear()} ${e(S.name)}</span><span>${S.footerTagline}</span></div>
    </div></footer>`;
  };

  /** Section heading: eyebrow with accent dash + big title with an <em> accent phrase. */
  R.head = (eyebrow, title, right = '') => `<div class="head" data-reveal><div><div class="eyebrow">${eyebrow}</div><h2 class="h2">${title}</h2></div>${right}</div>`;

  /** Staggered service/feature card. */
  R.serviceCard = ({ icon = 'sparkle', title, sub, href = '#/', art, d = 0 }) => `<a href="${href}" class="lang" style="--d:${d}" data-reveal>
      <div class="body"><span class="ic">${I(icon, 16)}</span><div class="t">${title}</div><div class="s">${sub}</div></div>
      <span class="circle-btn go">${I('arrowUR', 16)}</span><div class="art">${art || R.wordArt({ text: title.replace(/<[^>]+>/g, '').slice(0, 2) })}</div></a>`;

  /** Dark image-style card (team, projects, products). */
  R.showCard = ({ title, sub, href = '#/', meta = '', right = '', color, d = 0 }) => `<a href="${href}" class="tcard" data-reveal style="--d:${d}">
      <div class="portrait">${R.cardArt({ title, color })}<div class="cap"><div><b>${e(title)}</b><span>${e(sub)}</span></div><span class="circle-btn lite">${I('arrowUR', 16)}</span></div></div>
      ${meta || right ? `<div class="info"><div class="price">${meta}</div>${right}</div>` : ''}</a>`;
})(window.R);
