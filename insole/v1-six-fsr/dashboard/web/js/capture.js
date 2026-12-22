// Start / stop capture, elapsed time, sample counts, past recordings.

import { el, fmtDuration } from './colour.js';

export class Capture {
  constructor(opts, store, bus) {
    this.btn = opts.button;
    this.statusEl = opts.status;
    this.listEl = opts.list;
    this.store = store;
    this.bus = bus;
    this.busy = false;
    this.btn.onclick = () => this.toggle();
    this.store.on('recordings', (r) => this.renderList(r));
  }

  get active() {
    return !!this.store.state?.capture?.recording;
  }

  async toggle() {
    if (this.busy) return;
    this.busy = true;
    this.btn.disabled = true;
    try {
      if (this.active) {
        const res = await this.bus.send('stop_capture');
        if (!res.ok) this.flash(res.error || 'stop failed', true);
        else this.flash(`saved ${res.result.session_id}`);
      } else {
        const res = await this.bus.send('start_capture');
        if (!res.ok) this.flash(res.error || 'start failed', true);
      }
    } catch (err) {
      this.flash(String(err.message || err), true);
    } finally {
      this.busy = false;
      this.btn.disabled = false;
      this.render();
    }
  }

  flash(text, bad = false) {
    this.statusEl.textContent = text;
    this.statusEl.className = `capture-status ${bad ? 'bad' : 'good'}`;
    clearTimeout(this._t);
    this._t = setTimeout(() => this.render(true), 4000);
  }

  render(force = false) {
    const cap = this.store.state?.capture;
    const rec = !!cap?.recording;
    this.btn.classList.toggle('recording', rec);
    this.btn.textContent = rec ? 'Stop capture' : 'Start capture';
    if (this._t && !force) return;
    if (rec) {
      const n = (cap.samples.left || 0) + (cap.samples.right || 0);
      const drop = (cap.dropped.left || 0) + (cap.dropped.right || 0);
      this.statusEl.className = 'capture-status rec';
      this.statusEl.textContent =
        `${fmtDuration(cap.elapsed_s)}  |  ${n.toLocaleString()} samples  `
        + `(L ${cap.samples.left} / R ${cap.samples.right})`
        + (drop ? `  |  ${drop} dropped` : '')
        + `  |  ${cap.session_id}`;
    } else {
      this.statusEl.className = 'capture-status';
      this.statusEl.textContent = 'not recording';
    }
  }

  renderList(recs) {
    this.listEl.innerHTML = '';
    if (!recs || !recs.length) {
      this.listEl.appendChild(el('div', 'dim small', 'No recordings yet.'));
      return;
    }
    for (const r of recs) {
      const row = el('div', 'rec');
      const left = el('div');
      left.appendChild(el('div', 'rec-id mono', r.session_id));
      const n = r.samples ? (r.samples.left || 0) + (r.samples.right || 0) : 0;
      const bits = [];
      if (r.duration_s != null) bits.push(`${r.duration_s.toFixed(1)} s`);
      if (n) bits.push(`${n.toLocaleString()} samples`);
      if (r.source_mode) bits.push(r.source_mode);
      if (r.dropped && (r.dropped.left || r.dropped.right)) {
        bits.push(`${r.dropped.left + r.dropped.right} dropped`);
      }
      if (r.note) bits.push(r.note);
      left.appendChild(el('div', 'dim small', bits.join('  \u00b7  ')));
      row.appendChild(left);

      const links = el('div', 'rec-links');
      for (const f of ['left.csv', 'right.csv', 'session.json']) {
        const a = el('a', 'small', f.replace('.csv', '').replace('session.json', 'json'));
        a.href = `/api/recordings/${encodeURIComponent(r.session_id)}/${f}`;
        a.target = '_blank';
        links.appendChild(a);
      }
      row.appendChild(links);
      this.listEl.appendChild(row);
    }
  }
}
