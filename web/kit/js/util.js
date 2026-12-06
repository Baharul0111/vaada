/* UI-Pro — shared utilities (no build step, works from file:// and GitHub Pages) */
window.R = window.R || {};
(function (R) {
  'use strict';

  // ---------- HTML ----------
  const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  R.esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ESC[c]);
  R.$ = (sel, el = document) => el.querySelector(sel);
  R.$$ = (sel, el = document) => [...el.querySelectorAll(sel)];
  R.initials = (name) => String(name || '?').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  R.avatar = (person, size = '') => `<div class="avatar ${size} a-${R.esc(person.accent || 'emerald')}" aria-hidden="true"><span>${R.esc(R.initials(person.name))}</span></div>`;
  R.money = (n) => `$${Number(n || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
  R.plural = (n, w, p) => `${n} ${n === 1 ? w : (p || w + 's')}`;
  R.uid = () => Math.random().toString(36).slice(2, 10);

  // ---------- Time zones (Intl only) ----------
  R.browserTz = (() => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || 'America/New_York'; } catch { return 'America/New_York'; } })();
  R.TIMEZONES = [
    ['America/New_York', 'Eastern (New York)'], ['America/Chicago', 'Central (Chicago)'], ['America/Denver', 'Mountain (Denver)'],
    ['America/Phoenix', 'Arizona (Phoenix)'], ['America/Los_Angeles', 'Pacific (Los Angeles)'], ['America/Anchorage', 'Alaska'],
    ['Pacific/Honolulu', 'Hawaii'], ['America/Toronto', 'Toronto'], ['Europe/London', 'London'], ['Asia/Dubai', 'Dubai'],
    ['Asia/Kolkata', 'India (IST)'], ['Asia/Singapore', 'Singapore'], ['Australia/Sydney', 'Sydney'],
  ];
  if (R.browserTz === 'Asia/Calcutta') R.browserTz = 'Asia/Kolkata';
  if (!R.TIMEZONES.some(([z]) => z === R.browserTz)) R.TIMEZONES.unshift([R.browserTz, R.browserTz.replace(/_/g, ' ')]);

  const pf = new Map();
  function partsFmt(tz) {
    if (!pf.has(tz)) pf.set(tz, new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' }));
    return pf.get(tz);
  }
  R.localParts = (date, tz) => {
    const p = Object.fromEntries(partsFmt(tz).formatToParts(date).map((x) => [x.type, x.value]));
    return { y: +p.year, m: +p.month, d: +p.day, hh: +p.hour, mm: +p.minute, ss: +p.second };
  };
  R.tzOffset = (tz, date) => {
    const p = R.localParts(date, tz);
    return Math.round((Date.UTC(p.y, p.m - 1, p.d, p.hh, p.mm, p.ss) - Math.floor(date.getTime() / 1000) * 1000) / 60000);
  };
  R.zonedToUtc = (y, m, d, minutes, tz) => {
    const guess = Date.UTC(y, m - 1, d, 0, minutes);
    const o1 = R.tzOffset(tz, new Date(guess));
    let utc = guess - o1 * 60000;
    const o2 = R.tzOffset(tz, new Date(utc));
    if (o2 !== o1) utc = guess - o2 * 60000;
    return new Date(utc);
  };
  R.dayKey = (iso, tz) => { const p = R.localParts(new Date(iso), tz); return `${p.y}-${String(p.m).padStart(2, '0')}-${String(p.d).padStart(2, '0')}`; };
  R.fmt = (iso, tz, opts) => new Intl.DateTimeFormat('en-US', { timeZone: tz, ...opts }).format(new Date(iso));
  R.fTime = (iso, tz) => R.fmt(iso, tz, { hour: 'numeric', minute: '2-digit' });
  R.fDay = (iso, tz) => R.fmt(iso, tz, { weekday: 'short', month: 'short', day: 'numeric' });
  R.fDayLong = (iso, tz) => R.fmt(iso, tz, { weekday: 'long', month: 'long', day: 'numeric' });
  R.tzAbbr = (tz, iso = new Date().toISOString()) => {
    if (tz === 'Asia/Kolkata' || tz === 'Asia/Calcutta') return 'IST';
    try { return new Intl.DateTimeFormat('en-US', { timeZone: tz, timeZoneName: 'short' }).formatToParts(new Date(iso)).find((x) => x.type === 'timeZoneName').value; } catch { return tz; }
  };
  R.tzLabel = (tz) => (tz === 'Asia/Calcutta' ? 'India (IST)' : R.TIMEZONES.find(([z]) => z === tz)?.[1] || tz.replace(/_/g, ' ').replace(/^\w+\//, ''));
  R.minToLabel = (min) => { const h = Math.floor(min / 60) % 24, m = min % 60; const ap = h >= 12 ? 'pm' : 'am'; const h12 = h % 12 || 12; return m ? `${h12}:${String(m).padStart(2, '0')}${ap}` : `${h12}${ap}`; };
  R.relative = (iso) => {
    const diff = Date.parse(iso) - Date.now();
    const abs = Math.abs(diff), min = 60000, hr = 60 * min, day = 24 * hr;
    const rtf = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
    if (abs < hr) return rtf.format(Math.round(diff / min), 'minute');
    if (abs < day) return rtf.format(Math.round(diff / hr), 'hour');
    return rtf.format(Math.round(diff / day), 'day');
  };

  /** Bookable slots from weekly availability (in teacher tz), minus busy intervals. */
  R.generateSlots = ({ availability, tz, busy = [], days = 14, duration = 60, step = 30, leadMinutes = 120, now = new Date() }) => {
    const out = new Set();
    const earliest = now.getTime() + leadMinutes * 60000;
    const busyMs = busy.map((b) => [Date.parse(b.start), Date.parse(b.end)]);
    for (let i = 0; i <= days; i++) {
      const p = R.localParts(new Date(now.getTime() + i * 86400000), tz);
      const wd = new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay();
      for (const b of availability) {
        if (b.weekday !== wd) continue;
        for (let t = b.start; t + duration <= b.end; t += step) {
          const s = R.zonedToUtc(p.y, p.m, p.d, t, tz).getTime();
          const e = s + duration * 60000;
          if (s < earliest || busyMs.some(([bs, be]) => bs < e && be > s)) continue;
          out.add(new Date(s).toISOString());
        }
      }
    }
    return [...out].sort();
  };

  // ---------- Toasts ----------
  R.toast = (msg, icon = 'sparkle') => {
    let root = R.$('.toasts');
    if (!root) { root = document.createElement('div'); root.className = 'toasts'; root.setAttribute('role', 'status'); document.body.appendChild(root); }
    const t = document.createElement('div');
    t.className = 'toast';
    t.innerHTML = `${R.icon(icon, 18)}<span>${R.esc(msg)}</span>`;
    root.appendChild(t);
    setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 320); }, 3400);
  };

  // ---------- Modal ----------
  R.modal = (html, { wide = false, onMount } = {}) => {
    R.closeModal(true);
    const root = document.createElement('div');
    root.className = 'modal-root';
    root.innerHTML = `<div class="scrim" data-close></div><div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true">
      <button class="icon-btn close" data-close aria-label="Close">${R.icon('x', 20)}</button>${html}</div>`;
    document.body.appendChild(root);
    document.body.style.overflow = 'hidden';
    requestAnimationFrame(() => root.classList.add('open'));
    root.addEventListener('click', (e) => { if (e.target.closest('[data-close]')) R.closeModal(); });
    const esc = (e) => { if (e.key === 'Escape') R.closeModal(); };
    document.addEventListener('keydown', esc);
    root._esc = esc;
    const first = root.querySelector('input, select, textarea, button:not(.close)');
    setTimeout(() => first?.focus({ preventScroll: true }), 60);
    onMount?.(root.querySelector('.modal'));
    return root;
  };
  R.closeModal = (instant) => {
    const root = R.$('.modal-root');
    if (!root) return;
    document.removeEventListener('keydown', root._esc);
    document.body.style.overflow = '';
    if (instant) return root.remove();
    root.classList.remove('open');
    setTimeout(() => root.remove(), 320);
  };

  // ---------- Confetti ----------
  R.confetti = (n = 60) => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const colors = [getComputedStyle(document.body).getPropertyValue('--accent').trim() || '#F4511E', '#111111', '#F3F0EC', '#FFB089', '#555555'];
    const cx = innerWidth / 2, cy = innerHeight / 2;
    for (let i = 0; i < n; i++) {
      const c = document.createElement('i');
      c.className = 'confetti';
      const a = Math.random() * Math.PI * 2, d = 160 + Math.random() * 320;
      c.style.background = colors[i % colors.length];
      c.style.setProperty('--x0', `${cx}px`); c.style.setProperty('--y0', `${cy}px`);
      c.style.setProperty('--x1', `${cx + Math.cos(a) * d}px`); c.style.setProperty('--y1', `${cy + Math.sin(a) * d + 200}px`);
      c.style.setProperty('--r', `${Math.random() * 720 - 360}deg`);
      c.style.animationDelay = `${Math.random() * 120}ms`;
      document.body.appendChild(c);
      setTimeout(() => c.remove(), 1900);
    }
  };

  // ---------- Reveal on scroll + count-up ----------
  let io;
  R.reveal = (root = document) => {
    if (!('IntersectionObserver' in window)) { R.$$('[data-reveal]', root).forEach((el) => el.classList.add('in')); return; }
    io = io || new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue;
        e.target.classList.add('in');
        if (e.target.matches('[data-count]')) R.countUp(e.target);
        R.$$('[data-count]', e.target).forEach(R.countUp);
        R.$$('.progress > i[data-w]', e.target).forEach((b) => { b.style.width = b.dataset.w; });
        io.unobserve(e.target);
      }
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    R.$$('[data-reveal]', root).forEach((el) => io.observe(el));
  };
  R.countUp = (el) => {
    if (el._done) return; el._done = true;
    const target = parseFloat(el.dataset.count); const dec = (el.dataset.count.split('.')[1] || '').length;
    const pre = el.dataset.pre || '', suf = el.dataset.suf || '';
    const t0 = performance.now(), dur = 1300;
    const tick = (t) => {
      const k = Math.min(1, (t - t0) / dur); const v = target * (1 - Math.pow(1 - k, 3));
      el.textContent = pre + v.toFixed(dec) + suf;
      if (k < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  // ---------- Form helpers ----------
  R.formData = (form) => {
    const out = {};
    for (const el of form.elements) {
      if (!el.name) continue;
      if (el.type === 'checkbox') { (out[el.name] = out[el.name] || []); if (el.checked) out[el.name].push(el.value); }
      else if (el.type === 'radio') { if (el.checked) out[el.name] = el.value; }
      else out[el.name] = el.value.trim();
    }
    return out;
  };
})(window.R);
