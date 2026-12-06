/* UI-Pro icon set — hand-drawn 24px stroke icons (no external icon library) */
(function (R) {
  'use strict';
  const P = {
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    arrowUR: '<path d="M7 17 17 7M8 7h9v9"/>',
    arrowL: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    chevR: '<path d="m9 6 6 6-6 6"/>',
    chevL: '<path d="m15 6-6 6 6 6"/>',
    chevD: '<path d="m6 9 6 6 6-6"/>',
    check: '<path d="m4.5 12.5 5 5 10-11"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    calendar: '<rect x="3" y="4.5" width="18" height="16" rx="3"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4"/>',
    calCheck: '<rect x="3" y="4.5" width="18" height="16" rx="3"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4M9 15l2 2 4-4"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    video: '<rect x="2.5" y="6" width="13" height="12" rx="3"/><path d="m15.5 10.5 6-3.5v10l-6-3.5"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.2 3.6-7 8-7s8 2.8 8 7"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.3c2.1.7 3.5 2.6 3.5 5.7"/>',
    book: '<path d="M2.5 5.5C5 4 8.5 4 12 6c3.5-2 7-2 9.5-.5V19c-2.5-1.5-6-1.5-9.5.5-3.5-2-7-2-9.5-.5z"/><path d="M12 6v13.5"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/>',
    star: '<path fill="currentColor" stroke="none" d="m12 2.8 2.75 5.6 6.15.9-4.45 4.33 1.05 6.12L12 16.87l-5.5 2.88 1.05-6.12L3.1 9.3l6.15-.9z"/>',
    starO: '<path d="m12 2.8 2.75 5.6 6.15.9-4.45 4.33 1.05 6.12L12 16.87l-5.5 2.88 1.05-6.12L3.1 9.3l6.15-.9z"/>',
    mail: '<rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="m3 7.5 9 6 9-6"/>',
    lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="3"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
    award: '<circle cx="12" cy="9" r="6"/><path d="m8.6 13.9-1.4 7.6 4.8-2.8 4.8 2.8-1.4-7.6"/><path d="m10 9 1.4 1.4L14 7.8"/>',
    chart: '<path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 6-7"/>',
    bars: '<path d="M4 20V11M10 20V5M16 20v-6M22 20H2"/>',
    home: '<path d="M3 11 12 3.5 21 11"/><path d="M5 9.5V20h14V9.5M10 20v-6h4v6"/>',
    grid: '<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>',
    logout: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 16l4-4-4-4M14 12H3"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h10"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    sliders: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    trash: '<path d="M4 7h16M9 7V4.5h6V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3.6-3.6a4 4 0 0 0-5.7-5.7L12 6.3"/><path d="M14 10a4 4 0 0 0-5.7 0l-3.6 3.6a4 4 0 0 0 5.7 5.7l1.6-1.6"/>',
    sparkle: '<path fill="currentColor" stroke="none" d="M12 2c.6 4.8 2.6 7.4 8 8.5-5.4 1.1-7.4 3.7-8 8.5-.6-4.8-2.6-7.4-8-8.5 5.4-1.1 7.4-3.7 8-8.5z"/>',
    heart: '<path d="M12 20s-7.5-4.6-7.5-10A4.3 4.3 0 0 1 12 7.3 4.3 4.3 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10z"/>',
    pin: '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    phone: '<path d="M5 3.5h3.5l1.8 4.6-2.3 1.5a11 11 0 0 0 6.4 6.4l1.5-2.3 4.6 1.8V19a2 2 0 0 1-2 2A16.5 16.5 0 0 1 3 5.5a2 2 0 0 1 2-2z"/>',
    message: '<path d="M4 5.5h16a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5H10l-5 3.5v-3.5H4A1.5 1.5 0 0 1 2.5 16V7A1.5 1.5 0 0 1 4 5.5z"/>',
    play: '<circle cx="12" cy="12" r="9"/><path fill="currentColor" d="m10 8.5 5.5 3.5-5.5 3.5z"/>',
    wallet: '<rect x="2.5" y="5.5" width="19" height="14" rx="3"/><path d="M2.5 9.5h19M16.5 14.5h1.5"/>',
    file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2.2 2.2 0 0 0 4 0"/>',
    shield: '<path d="M12 3 4.5 6v6c0 4.5 3.2 7.8 7.5 9 4.3-1.2 7.5-4.5 7.5-9V6z"/><path d="m8.8 12 2.2 2.2 4.3-4.4"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
    pen: '<path d="M15 4.5 19.5 9 9 19.5H4.5V15z"/><path d="M13 6.5 17.5 11"/>',
    headphones: '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3" y="14" width="4.5" height="6.5" rx="2"/><rect x="16.5" y="14" width="4.5" height="6.5" rx="2"/>',
    cap: '<path d="M2 9.5 12 5l10 4.5-10 4.5z"/><path d="M6 11.5v4.5c3.5 2.6 8.5 2.6 12 0v-4.5M22 9.5v5"/>',
    leaf: '<path d="M5 19c0-9 6-14 15-14 0 9-5 15-14 15"/><path d="M5 19 13 11"/>',
    sprout: '<path d="M12 21v-9"/><path d="M12 12c-.5-4-3.5-6-7.5-6 0 4 3 6.5 7.5 6z"/><path d="M12 10c.5-3.5 3-5.5 7-5.5 0 3.7-2.8 5.8-7 5.5z"/>',
    moon: '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    flame: '<path d="M12 21a6 6 0 0 0 6-6c0-4.5-6-7-4.5-12-4 2-7.5 6-7.5 11a6 6 0 0 0 6 7z"/><path d="M12 21a2.6 2.6 0 0 1-2.6-2.6c0-2 2.6-3.4 2.6-5.4 0 2 2.6 3.4 2.6 5.4A2.6 2.6 0 0 1 12 21z"/>',
    compass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    inbox: '<path d="M3 13.5 5.5 5h13l2.5 8.5V19H3z"/><path d="M3 13.5h5l1.5 2.5h5l1.5-2.5h5"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.3-4.9L4 8M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16M20 20v-4h-4"/>',
    external: '<path d="M14 4h6v6M20 4l-9 9M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/>',
    clipboard: '<rect x="5" y="4.5" width="14" height="17" rx="2.5"/><path d="M9 4.5V3h6v1.5M9 11h6M9 15h4"/>',
    eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.5v.5"/>',
    alert: '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.5v.3"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    print: '<path d="M7 9V3.5h10V9"/><rect x="3" y="9" width="18" height="8" rx="2.5"/><path d="M7 14h10v6.5H7z"/>',
    download: '<path d="M12 4v11M7 10.5l5 5 5-5M4 20h16"/>',
    upload: '<path d="M12 20V9M7 13.5l5-5 5 5M4 4h16"/>',
    layers: '<path d="m12 3 9.5 5-9.5 5-9.5-5z"/><path d="m2.5 13 9.5 5 9.5-5"/>',
    music: '<path d="M9 18V5.5l11-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>',
    drum: '<ellipse cx="12" cy="7" rx="8" ry="3"/><path d="M4 7v9c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 9.5l16 6M20 9.5l-16 6"/>',
    lotus: '<path d="M12 19c-3.5 0-6.5-2.5-6.5-6 2.5 0 5 1.5 6.5 4 1.5-2.5 4-4 6.5-4 0 3.5-3 6-6.5 6z"/><path d="M12 17c-2-2-2.5-6 0-10.5 2.5 4.5 2 8.5 0 10.5zM3 19.5h18"/>',
    google: '<path fill="#EA4335" stroke="none" d="M12 4.75c1.77 0 3.36.61 4.6 1.8l3.43-3.43C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.69 1.28 6.61l3.99 3.1C6.22 6.86 8.87 4.75 12 4.75z"/><path fill="#4285F4" stroke="none" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58l3.86 3c2.26-2.09 3.56-5.17 3.56-8.82z"/><path fill="#FBBC05" stroke="none" d="M5.27 14.29A7.3 7.3 0 0 1 4.89 12c0-.8.14-1.57.38-2.29l-3.99-3.1A11.97 11.97 0 0 0 0 12c0 1.94.46 3.77 1.28 5.39z"/><path fill="#34A853" stroke="none" d="M12 24c3.24 0 5.97-1.07 7.95-2.9l-3.86-3c-1.08.73-2.46 1.15-4.09 1.15-3.13 0-5.78-2.11-6.73-4.96l-3.99 3.1C3.26 21.31 7.31 24 12 24z"/>',
    meet: '<path fill="#00832D" stroke="none" d="M13.6 12 15.9 14.6l3.1 2v-9.2l-3.1 2z"/><path fill="#0066DA" stroke="none" d="M3 15.6v2.6c0 .6.5 1.1 1.1 1.1h2.6l.6-2-.6-1.7-1.8-.6z"/><path fill="#E94235" stroke="none" d="M6.7 4.7 3 8.4l1.9.6 1.8-.6.5-1.7z"/><path fill="#2684FC" stroke="none" d="M6.7 8.4H3v7.2h3.7z"/><path fill="#00AC47" stroke="none" d="M18 6.1 15.9 7.4v9.2l2.1 1.3c.5.4 1 0 1-.6V6.8c0-.7-.5-1-1-.7zM13.6 12v3.6H6.7v3.7h5.8c.6 0 1.1-.5 1.1-1.1z"/><path fill="#FFBA00" stroke="none" d="M12.5 4.7H6.7v3.7h6.9V12l2.3-2.3V5.8c0-.6-.5-1.1-1.1-1.1z"/>',
  };
  R.icon = (name, size = 20, cls = '') =>
    `<svg class="i i-${name} ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[name] || P.sparkle}</svg>`;

  R.brandMark = (size = 36) => `<svg class="brand-mark" width="${size}" height="${size}" viewBox="0 0 40 40" aria-hidden="true">
    <circle cx="20" cy="20" r="20" fill="#046A38"/>
    <path d="M20 22V13" stroke="#F9EBD7" stroke-width="2.2" stroke-linecap="round"/>
    <path d="M20 16.2c-1-4.2-4.6-5.8-8.2-5.2.5 3.9 3.7 6.2 8.2 5.2z" fill="#F9EBD7"/>
    <path d="M20 14.4c1.2-3.7 4.5-5.2 7.8-4.6-.6 3.7-3.7 5.5-7.8 4.6z" fill="#E34222"/>
    <path d="M10.5 22h19" stroke="#F9EBD7" stroke-width="1.4" stroke-linecap="round" opacity=".55"/>
    <path d="M20 22c0 3.6-3.2 4.8-5.6 8M20 22c0 3.6 3.2 4.8 5.6 8M20 22v9" stroke="#F9EBD7" stroke-width="1.7" stroke-linecap="round" fill="none"/>
  </svg>`;

  R.orbitSvg = (cls = '') => `<svg class="orbit ${cls}" viewBox="0 0 1000 460" aria-hidden="true">
    <g class="spin"><ellipse cx="500" cy="230" rx="470" ry="190"/></g>
    <g class="spin rev"><ellipse cx="500" cy="230" rx="400" ry="215" transform="rotate(14 500 230)"/></g>
    <ellipse cx="500" cy="230" rx="300" ry="120" transform="rotate(-8 500 230)" opacity=".5"/>
  </svg>`;

  R.spark = (size = 28) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 0c.4 6.6 1.6 10.6 12 12-10.4 1.4-11.6 5.4-12 12-.4-6.6-1.6-10.6-12-12C10.4 10.6 11.6 6.6 12 0z"/></svg>`;
})(window.R);
