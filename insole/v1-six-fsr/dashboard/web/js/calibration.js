// Calibration wizard: PROTOCOL.md section 6, two stages.
//   1. Tare   - capture the unloaded reading per channel.
//   2. Points - press one sensor against a bathroom scale, enter the kg shown,
//               capture (kg -> mV) pairs, fit F = a * mv^b, inspect r2 and the
//               fitted curve, and keep or redo that one channel.

import { el, fmt } from './colour.js';

const CHANNELS = ['hallux', 'met1', 'met23', 'met5', 'midfoot', 'heel'];

export class CalibrationWizard {
  constructor(root, store, bus) {
    this.root = root;
    this.store = store;
    this.bus = bus;
    this.foot = 'left';
    this.channel = 'hallux';
    this.open = false;
    this.points = {};
    this.lastFit = {};
    this.build();
  }

  build() {
    this.root.innerHTML = `
      <div class="modal-card">
        <div class="modal-head">
          <h2>Calibration</h2>
          <div class="seg" id="cal-foot">
            <button data-foot="left" class="on">Left foot</button>
            <button data-foot="right">Right foot</button>
          </div>
          <button class="btn ghost" id="cal-close">Close</button>
        </div>

        <div class="cal-body">
          <section class="cal-stage">
            <h3>1 &middot; Tare (zero)</h3>
            <p class="dim small">
              Take all weight off the insole and leave it flat and untouched.
              The reading here becomes each channel&rsquo;s zero and is
              subtracted from everything afterwards. Re-tare whenever you put
              the insole into a different shoe.
            </p>
            <div class="tare-grid" id="cal-tare"></div>
            <button class="btn" id="cal-tare-btn">Capture tare (1 s average)</button>
            <span class="small dim" id="cal-tare-msg"></span>
          </section>

          <section class="cal-stage">
            <h3>2 &middot; Known-load points</h3>
            <p class="dim small">
              Put a bathroom scale on the floor and press the chosen sensor
              against it with a finger or a rod through the load disc. Hold
              steady, read the kilograms off the scale, type it in and capture.
              Three or four points spread across the range you care about
              (roughly 5, 15, 30, 50 kg) give a usable fit. FSRs are
              nonlinear, so spread matters more than repetition.
            </p>
            <div class="cal-channels" id="cal-chans"></div>

            <div class="cal-work">
              <div class="cal-live">
                <div class="live-label">live <span id="cal-ch-name">hallux</span></div>
                <div class="live-mv"><span id="cal-live-mv">--</span><small>mV above tare</small></div>
                <div class="live-raw small dim" id="cal-live-raw">raw -- mV &middot; tare -- mV</div>
                <div class="cal-entry">
                  <label>known load
                    <input type="number" id="cal-kg" min="0" step="0.5" value="10" />
                    <span class="unit">kg</span>
                  </label>
                  <button class="btn" id="cal-capture">Capture point</button>
                </div>
                <div class="small" id="cal-msg"></div>
                <table class="pointlist"><thead><tr>
                  <th class="num">mV</th><th class="num">N</th><th class="num">kg</th><th></th>
                </tr></thead><tbody id="cal-points"></tbody></table>
                <div class="row-actions">
                  <button class="btn" id="cal-fit">Fit this channel</button>
                  <button class="btn ghost danger" id="cal-clear">Redo this channel</button>
                </div>
              </div>
              <div class="cal-plot">
                <canvas id="cal-canvas"></canvas>
                <div class="fit-readout mono" id="cal-fit-readout">no fit yet</div>
              </div>
            </div>
          </section>
        </div>
      </div>`;

    this.root.querySelector('#cal-close').onclick = () => this.hide();
    this.root.addEventListener('click', (e) => {
      if (e.target === this.root) this.hide();
    });
    this.root.querySelectorAll('#cal-foot button').forEach((b) => {
      b.onclick = () => {
        this.foot = b.dataset.foot;
        this.root.querySelectorAll('#cal-foot button').forEach((x) => x.classList.remove('on'));
        b.classList.add('on');
        this.loadPoints();
      };
    });
    this.root.querySelector('#cal-tare-btn').onclick = () => this.doTare();
    this.root.querySelector('#cal-capture').onclick = () => this.doCapture();
    this.root.querySelector('#cal-fit').onclick = () => this.doFit();
    this.root.querySelector('#cal-clear').onclick = () => this.doClear();

    const chans = this.root.querySelector('#cal-chans');
    this.chanButtons = {};
    CHANNELS.forEach((c) => {
      const b = el('button', 'chan-btn', c);
      b.onclick = () => { this.channel = c; this.syncChannel(); };
      chans.appendChild(b);
      this.chanButtons[c] = b;
    });

    const tare = this.root.querySelector('#cal-tare');
    this.tareEls = {};
    CHANNELS.forEach((c) => {
      const box = el('div', 'tare-box');
      box.appendChild(el('div', 'tare-name', c));
      const v = el('div', 'tare-val mono', '--');
      box.appendChild(v);
      tare.appendChild(box);
      this.tareEls[c] = v;
    });

    this.canvas = this.root.querySelector('#cal-canvas');
  }

  show(foot) {
    if (foot) {
      this.foot = foot;
      this.root.querySelectorAll('#cal-foot button').forEach((x) => {
        x.classList.toggle('on', x.dataset.foot === foot);
      });
    }
    this.open = true;
    this.root.classList.add('shown');
    this.loadPoints();
    this.syncChannel();
  }

  hide() {
    this.open = false;
    this.root.classList.remove('shown');
  }

  async loadPoints() {
    try {
      const res = await this.bus.send('cal_points', { foot: this.foot });
      this.points = res.points || {};
    } catch {
      this.points = {};
    }
    this.renderPoints();
  }

  syncChannel() {
    Object.entries(this.chanButtons).forEach(([c, b]) => {
      b.classList.toggle('on', c === this.channel);
    });
    this.root.querySelector('#cal-ch-name').textContent = this.channel;
    this.renderPoints();
  }

  msg(text, bad = false) {
    const m = this.root.querySelector('#cal-msg');
    m.textContent = text;
    m.className = `small ${bad ? 'bad' : 'good'}`;
  }

  async doTare() {
    const m = this.root.querySelector('#cal-tare-msg');
    try {
      const res = await this.bus.send('tare', { foot: this.foot, window_s: 1.0 });
      m.textContent = res.ok
        ? `tare captured: ${res.tare_mv.map((v) => Math.round(v)).join(', ')} mV`
        : `failed: ${res.error}`;
      m.className = `small ${res.ok ? 'good' : 'bad'}`;
    } catch (err) {
      m.textContent = String(err.message || err);
      m.className = 'small bad';
    }
  }

  async doCapture() {
    const kg = parseFloat(this.root.querySelector('#cal-kg').value);
    if (!(kg > 0)) { this.msg('Enter the load in kilograms first.', true); return; }
    try {
      const res = await this.bus.send('cal_point', {
        foot: this.foot, label: this.channel, kg, window_s: 0.6,
      });
      if (!res.ok) { this.msg(res.error, true); return; }
      this.msg(`captured ${res.point[0].toFixed(0)} mV at ${kg} kg `
        + `(${res.point[1].toFixed(1)} N), ${res.n_points} point(s)`);
      await this.loadPoints();
    } catch (err) {
      this.msg(String(err.message || err), true);
    }
  }

  async doFit() {
    try {
      const res = await this.bus.send('cal_fit', { foot: this.foot, label: this.channel });
      this.lastFit[`${this.foot}/${this.channel}`] = res;
      if (!res.ok) { this.msg(res.error || res.note || 'fit failed', true); }
      else {
        this.msg(`fitted: a=${res.a.toPrecision(4)} b=${res.b.toFixed(3)}`
          + (res.r2 == null ? '' : ` r\u00b2=${res.r2.toFixed(4)}`));
      }
      await this.loadPoints();
    } catch (err) {
      this.msg(String(err.message || err), true);
    }
  }

  async doClear() {
    try {
      await this.bus.send('cal_clear', { foot: this.foot, label: this.channel });
      delete this.lastFit[`${this.foot}/${this.channel}`];
      this.msg(`${this.channel} cleared - its readings are relative again`);
      await this.loadPoints();
    } catch (err) {
      this.msg(String(err.message || err), true);
    }
  }

  async removePoint(i) {
    await this.bus.send('cal_remove_point', {
      foot: this.foot, label: this.channel, idx: i,
    });
    await this.loadPoints();
  }

  renderPoints() {
    const tbody = this.root.querySelector('#cal-points');
    tbody.innerHTML = '';
    const pts = this.points[this.channel] || [];
    pts.forEach((p, i) => {
      const tr = el('tr');
      tr.appendChild(el('td', 'num mono', fmt(p[0], 0)));
      tr.appendChild(el('td', 'num mono', fmt(p[1], 1)));
      tr.appendChild(el('td', 'num mono', fmt(p[1] / 9.80665, 1)));
      const td = el('td');
      const b = el('button', 'xbtn', '\u00d7');
      b.title = 'remove this point';
      b.onclick = () => this.removePoint(i);
      td.appendChild(b);
      tr.appendChild(td);
      tbody.appendChild(tr);
    });
    this.updateChannelBadges();
    this.drawPlot();
  }

  updateChannelBadges() {
    const cal = this.store.state?.feet?.[this.foot]?.calibration || [];
    CHANNELS.forEach((c, i) => {
      const b = this.chanButtons[c];
      const info = cal[i];
      const n = (this.points[c] || []).length;
      b.textContent = `${c}${info?.calibrated ? ' \u2713' : ''}${n ? ` (${n})` : ''}`;
      b.classList.toggle('done', !!info?.calibrated);
    });
  }

  /** Live values + fit plot; called from the main animation loop. */
  render() {
    if (!this.open) return;
    const fs = this.store.feet[this.foot];
    const cal = this.store.state?.feet?.[this.foot]?.calibration || [];
    const idx = CHANNELS.indexOf(this.channel);
    const s = fs.latest;
    const tare = cal[idx]?.tare_mv ?? 0;
    if (s) {
      const adj = Math.max(0, s.mv[idx] - tare);
      this.root.querySelector('#cal-live-mv').textContent = adj.toFixed(0);
      this.root.querySelector('#cal-live-raw').textContent =
        `raw ${s.mv[idx]} mV \u00b7 tare ${Math.round(tare)} mV`;
    } else {
      this.root.querySelector('#cal-live-mv').textContent = '--';
      this.root.querySelector('#cal-live-raw').textContent = 'no data from this foot';
    }
    CHANNELS.forEach((c, i) => {
      const t = cal[i]?.tare_mv;
      this.tareEls[c].textContent = t == null ? '--' : `${Math.round(t)} mV`;
    });
  }

  drawPlot() {
    const cv = this.canvas;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = cv.getBoundingClientRect();
    const w = Math.max(80, Math.round(rect.width));
    const h = Math.max(80, Math.round(rect.height || 220));
    cv.width = w * dpr;
    cv.height = h * dpr;
    const ctx = cv.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const pts = this.points[this.channel] || [];
    const cal = this.store.state?.feet?.[this.foot]?.calibration || [];
    const info = cal[CHANNELS.indexOf(this.channel)] || {};
    const readout = this.root.querySelector('#cal-fit-readout');

    const padL = 44;
    const padB = 26;
    const padT = 10;
    const padR = 10;
    const pw = w - padL - padR;
    const ph = h - padT - padB;

    ctx.fillStyle = '#0e131b';
    ctx.fillRect(padL, padT, pw, ph);

    const maxMv = Math.max(100, ...pts.map((p) => p[0]), info.max_mv || 0) * 1.12;
    const maxN = Math.max(10, ...pts.map((p) => p[1]),
      info.a && info.b ? info.a * Math.pow(maxMv, info.b) : 0) * 1.12;

    const X = (mv) => padL + (mv / maxMv) * pw;
    const Y = (n) => padT + ph - (n / maxN) * ph;

    ctx.strokeStyle = '#1b2433';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let i = 0; i <= 4; i++) {
      const y = padT + (ph * i) / 4;
      ctx.moveTo(padL, y); ctx.lineTo(padL + pw, y);
      const x = padL + (pw * i) / 4;
      ctx.moveTo(x, padT); ctx.lineTo(x, padT + ph);
    }
    ctx.stroke();

    ctx.font = '10px ui-monospace, Menlo, monospace';
    ctx.fillStyle = '#6d7a8c';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for (let i = 0; i <= 4; i++) {
      ctx.fillText(((maxN * (4 - i)) / 4).toFixed(0), padL - 5, padT + (ph * i) / 4);
    }
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    for (let i = 0; i <= 4; i++) {
      ctx.fillText(((maxMv * i) / 4).toFixed(0), padL + (pw * i) / 4, padT + ph + 4);
    }
    ctx.fillText('mV above tare', padL + pw / 2, padT + ph + 14);
    ctx.save();
    ctx.translate(11, padT + ph / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText('newtons', 0, 0);
    ctx.restore();

    if (info.a != null && info.b != null) {
      ctx.beginPath();
      for (let i = 0; i <= 120; i++) {
        const mv = (maxMv * i) / 120;
        const n = info.a * Math.pow(Math.max(mv, 1e-6), info.b);
        const x = X(mv);
        const y = Y(n);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = '#4ea1ff';
      ctx.lineWidth = 2;
      ctx.stroke();
      const r2 = info.r2 == null ? null : Number(info.r2);
      readout.innerHTML = `F = ${Number(info.a).toPrecision(4)} &middot; mV<sup>${Number(info.b).toFixed(3)}</sup>`
        + `<br>r\u00b2 = ${r2 == null ? '--' : r2.toFixed(4)} from ${info.n_points} point(s)`
        + (info.note ? `<br><span class="warn">${info.note}</span>` : '');
      readout.className = `fit-readout mono ${r2 != null && r2 < 0.9 ? 'bad' : 'good'}`;
    } else {
      readout.textContent = pts.length
        ? `${pts.length} point(s) captured - press "Fit this channel"`
        : 'no fit yet - this channel reports % of range only';
      readout.className = 'fit-readout mono dim';
    }

    for (const p of pts) {
      ctx.beginPath();
      ctx.arc(X(p[0]), Y(p[1]), 4, 0, Math.PI * 2);
      ctx.fillStyle = '#ffd60a';
      ctx.fill();
      ctx.strokeStyle = '#0b0f16';
      ctx.lineWidth = 1.5;
      ctx.stroke();
      if (info.a != null) {
        const predicted = info.a * Math.pow(p[0], info.b);
        ctx.beginPath();
        ctx.moveTo(X(p[0]), Y(p[1]));
        ctx.lineTo(X(p[0]), Y(predicted));
        ctx.strokeStyle = 'rgba(255,214,10,0.5)';
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    }

    ctx.strokeStyle = '#263146';
    ctx.lineWidth = 1;
    ctx.strokeRect(padL + 0.5, padT + 0.5, pw - 1, ph - 1);
  }
}
