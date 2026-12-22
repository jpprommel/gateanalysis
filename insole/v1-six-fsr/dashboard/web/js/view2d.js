// 2D top-down pressure map for both feet, with centre-of-pressure trail.
// This is the readable view: for actual analysis it beats the 3D one.

import { footOutline, idwWeights } from './footshape.js';
import { heatCSS, heatRGB, fitCanvas } from './colour.js';

const GRID_W = 64;
const GRID_H = 168;

function pointInPoly(x, y, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = poly[i][0];
    const yi = poly[i][1];
    const xj = poly[j][0];
    const yj = poly[j][1];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

class FootField {
  constructor(foot, positions) {
    this.foot = foot;
    this.outline = footOutline(foot, 10);
    this.mask = new Uint8Array(GRID_W * GRID_H);
    this.weights = new Float32Array(GRID_W * GRID_H * 6);
    this.canvas = document.createElement('canvas');
    this.canvas.width = GRID_W;
    this.canvas.height = GRID_H;
    this.ctx = this.canvas.getContext('2d');
    this.img = this.ctx.createImageData(GRID_W, GRID_H);
    this.build(positions);
  }

  build(positions) {
    for (let gy = 0; gy < GRID_H; gy++) {
      // Image rows run top-down; foot y runs heel(0) -> toe(1) so flip.
      const y = 1 - (gy + 0.5) / GRID_H;
      for (let gx = 0; gx < GRID_W; gx++) {
        const x = ((gx + 0.5) / GRID_W) * 2 - 1;
        const idx = gy * GRID_W + gx;
        if (!pointInPoly(x, y, this.outline)) {
          this.mask[idx] = 0;
          continue;
        }
        this.mask[idx] = 1;
        const w = idwWeights(x, y, positions);
        for (let c = 0; c < 6; c++) this.weights[idx * 6 + c] = w[c];
      }
    }
  }

  update(pct) {
    const d = this.img.data;
    for (let i = 0; i < GRID_W * GRID_H; i++) {
      const o = i * 4;
      if (!this.mask[i]) { d[o + 3] = 0; continue; }
      let v = 0;
      const b = i * 6;
      for (let c = 0; c < 6; c++) v += this.weights[b + c] * pct[c];
      const [r, g, bl] = heatRGB(v);
      d[o] = r; d[o + 1] = g; d[o + 2] = bl;
      d[o + 3] = 255;
    }
    this.ctx.putImageData(this.img, 0, 0);
    return this.canvas;
  }
}

export class View2D {
  constructor(canvas, store) {
    this.canvas = canvas;
    this.store = store;
    this.fields = {};
    this.showLabels = true;
  }

  ensureFields() {
    for (const foot of ['left', 'right']) {
      const fs = this.store.feet[foot];
      if (!fs.positions) continue;
      if (!this.fields[foot]) this.fields[foot] = new FootField(foot, fs.positions);
    }
  }

  render() {
    const { w, h, ctx } = fitCanvas(this.canvas);
    ctx.clearRect(0, 0, w, h);
    this.ensureFields();

    const pad = 14;
    const legendH = 34;
    const halfW = (w - pad * 3) / 2;
    const footH = h - pad * 2 - legendH;
    const footW = Math.min(halfW, footH * 0.46);

    // Left foot on the left, as if looking down at your own feet.
    const rects = {
      left: { x: pad + (halfW - footW) / 2, y: pad, w: footW, h: footH },
      right: { x: pad * 2 + halfW + (halfW - footW) / 2, y: pad, w: footW, h: footH },
    };

    for (const foot of ['left', 'right']) {
      this.drawFoot(ctx, foot, rects[foot]);
    }
    this.drawLegend(ctx, pad, h - legendH + 6, w - pad * 2, 12);
  }

  toPx(rect, x, y) {
    return [rect.x + ((x + 1) / 2) * rect.w, rect.y + (1 - y) * rect.h];
  }

  drawFoot(ctx, foot, rect) {
    const fs = this.store.feet[foot];
    const field = this.fields[foot];
    const live = this.store.state?.feet?.[foot]?.connected;
    const pct = fs.latest ? fs.latest.pct : new Array(6).fill(0);

    const outline = footOutline(foot, 10);
    ctx.save();
    ctx.beginPath();
    outline.forEach(([x, y], i) => {
      const [px, py] = this.toPx(rect, x, y);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.closePath();

    ctx.fillStyle = '#131a24';
    ctx.fill();
    ctx.clip();
    if (field) {
      const img = field.update(pct);
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';
      ctx.globalAlpha = live ? 1 : 0.35;
      ctx.drawImage(img, rect.x, rect.y, rect.w, rect.h);
      ctx.globalAlpha = 1;
    }
    ctx.restore();

    ctx.save();
    ctx.beginPath();
    outline.forEach(([x, y], i) => {
      const [px, py] = this.toPx(rect, x, y);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.closePath();
    ctx.strokeStyle = live ? 'rgba(220,232,255,0.55)' : 'rgba(150,160,180,0.25)';
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.restore();

    // Sensor rings
    if (fs.positions) {
      for (let c = 0; c < 6; c++) {
        const [px, py] = this.toPx(rect, fs.positions[c][0], fs.positions[c][1]);
        const m = fs.meta[c];
        const r = 6 + (pct[c] / 100) * 7;
        ctx.beginPath();
        ctx.arc(px, py, r, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(0,0,0,0.65)';
        ctx.lineWidth = 3;
        ctx.stroke();
        ctx.strokeStyle = m.colour;
        ctx.lineWidth = 1.6;
        ctx.stroke();
        if (this.showLabels) {
          ctx.font = '10px ui-monospace, SFMono-Regular, Menlo, monospace';
          ctx.fillStyle = 'rgba(0,0,0,0.75)';
          const label = m.label;
          const tx = px + (foot === 'left' ? -r - 4 : r + 4);
          ctx.textAlign = foot === 'left' ? 'right' : 'left';
          ctx.textBaseline = 'middle';
          ctx.lineWidth = 3;
          ctx.strokeStyle = 'rgba(0,0,0,0.8)';
          ctx.strokeText(label, tx, py);
          ctx.fillStyle = m.colour;
          ctx.fillText(label, tx, py);
        }
      }
    }

    this.drawCop(ctx, fs, rect);

    // Caption
    ctx.font = '600 12px system-ui, -apple-system, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    ctx.fillStyle = live ? '#cfe0ff' : '#6b7684';
    const mean = pct.reduce((a, b) => a + b, 0) / 6;
    ctx.fillText(
      `${foot.toUpperCase()}  ${live ? `${mean.toFixed(0)}% mean load` : 'no data'}`,
      rect.x + rect.w / 2,
      rect.y + rect.h + 2,
    );
  }

  drawCop(ctx, fs, rect) {
    const trail = fs.cop;
    if (!trail.length) return;
    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    let started = false;
    ctx.beginPath();
    for (let i = 0; i < trail.length; i++) {
      const p = trail[i];
      if (p.gap || p.x === null) { started = false; continue; }
      const [px, py] = this.toPx(rect, p.x, p.y);
      if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
    }
    ctx.strokeStyle = 'rgba(255,255,255,0.85)';
    ctx.lineWidth = 2.4;
    ctx.shadowColor = 'rgba(0,0,0,0.9)';
    ctx.shadowBlur = 4;
    ctx.stroke();
    ctx.shadowBlur = 0;

    const last = [...trail].reverse().find((p) => !p.gap && p.x !== null);
    if (last) {
      const [px, py] = this.toPx(rect, last.x, last.y);
      ctx.beginPath();
      ctx.arc(px, py, 6.5, 0, Math.PI * 2);
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = '#0b0f16';
      ctx.lineWidth = 2;
      ctx.fill();
      ctx.stroke();
    }
    ctx.restore();
  }

  drawLegend(ctx, x, y, w, h) {
    const g = ctx.createLinearGradient(x, 0, x + w, 0);
    for (let i = 0; i <= 10; i++) g.addColorStop(i / 10, heatCSS(i * 10));
    ctx.fillStyle = g;
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = 'rgba(255,255,255,0.18)';
    ctx.lineWidth = 1;
    ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    ctx.font = '10px ui-monospace, Menlo, monospace';
    ctx.fillStyle = '#8b97a8';
    ctx.textBaseline = 'top';
    ctx.textAlign = 'left';
    ctx.fillText('0 %', x, y + h + 3);
    ctx.textAlign = 'center';
    ctx.fillText('relative load (pct of this channel\u2019s working range)', x + w / 2, y + h + 3);
    ctx.textAlign = 'right';
    ctx.fillText('100 %', x + w, y + h + 3);
  }
}
