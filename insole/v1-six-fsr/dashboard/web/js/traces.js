// Scrolling time-series traces, one stacked panel per foot sharing a single
// time axis so left and right can be compared directly. This is where gait
// events are actually visible, so it gets a real axis and real units.

import { fitCanvas } from './colour.js';
import { TRACE_WINDOW_MS } from './store.js';

const UNITS = {
  pct: { label: '% of range', max: 100, pick: 'pct' },
  mv: { label: 'mV', max: 3300, pick: 'mv' },
};

export class Traces {
  constructor(canvas, store) {
    this.canvas = canvas;
    this.store = store;
    this.unit = 'pct';
    this.hidden = new Set();
    this.windowMs = TRACE_WINDOW_MS;
  }

  setUnit(u) {
    if (UNITS[u]) this.unit = u;
  }

  toggleChannel(i) {
    if (this.hidden.has(i)) this.hidden.delete(i); else this.hidden.add(i);
  }

  render() {
    const { w, h, ctx } = fitCanvas(this.canvas);
    ctx.clearRect(0, 0, w, h);

    const padL = 44;
    const padR = 10;
    const padT = 6;
    const gap = 26;
    const panelH = (h - padT - gap - 20) / 2;
    const plotW = w - padL - padR;

    const tNow = Math.max(
      this.store.feet.left.lastT,
      this.store.feet.right.lastT,
      Date.now(),
    );
    const tMin = tNow - this.windowMs;

    ['left', 'right'].forEach((foot, k) => {
      const y0 = padT + k * (panelH + gap);
      this.drawPanel(ctx, foot, padL, y0, plotW, panelH, tMin, tNow);
    });

    // Shared time axis
    ctx.font = '10px ui-monospace, Menlo, monospace';
    ctx.fillStyle = '#7b8798';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    for (let s = 0; s <= 10; s += 2) {
      const x = padL + plotW * (1 - s / 10);
      ctx.fillText(s === 0 ? 'now' : `-${s}s`, x, padT + 2 * panelH + gap + 2);
    }
  }

  drawPanel(ctx, foot, x0, y0, w, h, tMin, tNow) {
    const fs = this.store.feet[foot];
    const unit = UNITS[this.unit];
    const live = this.store.state?.feet?.[foot]?.connected;

    ctx.fillStyle = '#0e131b';
    ctx.fillRect(x0, y0, w, h);

    // grid
    ctx.strokeStyle = '#1b2433';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let s = 0; s <= 10; s++) {
      const x = Math.round(x0 + w * (1 - s / 10)) + 0.5;
      ctx.moveTo(x, y0);
      ctx.lineTo(x, y0 + h);
    }
    for (let g = 0; g <= 4; g++) {
      const y = Math.round(y0 + (h * g) / 4) + 0.5;
      ctx.moveTo(x0, y);
      ctx.lineTo(x0 + w, y);
    }
    ctx.stroke();

    // y labels
    ctx.font = '10px ui-monospace, Menlo, monospace';
    ctx.fillStyle = '#6d7a8c';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for (let g = 0; g <= 4; g++) {
      const val = unit.max * (1 - g / 4);
      ctx.fillText(String(Math.round(val)), x0 - 6, y0 + (h * g) / 4);
    }

    // foot label
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.font = '600 11px system-ui, sans-serif';
    ctx.fillStyle = live ? '#9db7e0' : '#5c6675';
    ctx.fillText(`${foot.toUpperCase()}  (${unit.label})`, x0 + 6, y0 + 4);

    if (!fs.meta) return;
    const buf = fs.trace;
    if (!buf.n) return;

    const sx = w / (tNow - tMin);
    const sy = h / unit.max;
    const src = unit.pick === 'pct' ? buf.pct : buf.mv;

    ctx.save();
    ctx.beginPath();
    ctx.rect(x0, y0, w, h);
    ctx.clip();
    ctx.lineWidth = 1.5;
    ctx.lineJoin = 'round';

    for (let c = 0; c < 6; c++) {
      if (this.hidden.has(c)) continue;
      ctx.beginPath();
      let started = false;
      let lastX = -1e9;
      const arr = src[c];
      const start = (buf.head - buf.n + buf.cap) % buf.cap;
      for (let k = 0; k < buf.n; k++) {
        const i = (start + k) % buf.cap;
        const t = buf.t[i];
        if (t < tMin) continue;
        const px = x0 + (t - tMin) * sx;
        if (px - lastX < 0.45 && k !== buf.n - 1) continue;
        lastX = px;
        const py = y0 + h - Math.min(unit.max, Math.max(0, arr[i])) * sy;
        if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
      }
      ctx.strokeStyle = fs.meta[c].colour;
      ctx.globalAlpha = live ? 0.95 : 0.4;
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.restore();

    ctx.strokeStyle = '#263146';
    ctx.strokeRect(x0 + 0.5, y0 + 0.5, w - 1, h - 1);
  }
}
