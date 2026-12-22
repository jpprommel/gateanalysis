// Pressure colour ramp and small shared helpers.

// Blue -> cyan -> green -> yellow -> orange -> red. The classic plantar
// pressure ramp; keeping it conventional means the pictures are comparable
// with published pressure-plate figures.
const STOPS = [
  [0.00, [16, 26, 48]],
  [0.12, [26, 86, 166]],
  [0.30, [20, 160, 180]],
  [0.48, [46, 190, 100]],
  [0.66, [210, 210, 40]],
  [0.82, [245, 140, 25]],
  [1.00, [240, 45, 45]],
];

export function heatRGB(pct) {
  const t = Math.min(1, Math.max(0, pct / 100));
  for (let i = 1; i < STOPS.length; i++) {
    if (t <= STOPS[i][0]) {
      const [t0, c0] = STOPS[i - 1];
      const [t1, c1] = STOPS[i];
      const k = (t - t0) / (t1 - t0);
      return [
        Math.round(c0[0] + (c1[0] - c0[0]) * k),
        Math.round(c0[1] + (c1[1] - c0[1]) * k),
        Math.round(c0[2] + (c1[2] - c0[2]) * k),
      ];
    }
  }
  return STOPS[STOPS.length - 1][1];
}

export function heatCSS(pct, alpha = 1) {
  const [r, g, b] = heatRGB(pct);
  return alpha >= 1 ? `rgb(${r},${g},${b})` : `rgba(${r},${g},${b},${alpha})`;
}

export function fmt(v, digits = 0) {
  if (v === null || v === undefined || Number.isNaN(v)) return '--';
  return Number(v).toFixed(digits);
}

export function fmtDuration(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

/** Device-pixel-ratio aware canvas sizing. Returns {w,h} in CSS pixels. */
export function fitCanvas(canvas) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(1, Math.round(rect.width));
  const h = Math.max(1, Math.round(rect.height));
  if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
    canvas.width = w * dpr;
    canvas.height = h * dpr;
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { w, h, ctx, dpr };
}

export function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
