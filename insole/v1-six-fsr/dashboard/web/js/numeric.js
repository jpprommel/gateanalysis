// Per-channel numeric readout. Built once, then only text/values are updated,
// so it can run at display rate without thrashing the DOM.

import { el, fmt, heatCSS } from './colour.js';

export class Numeric {
  constructor(root, store) {
    this.root = root;
    this.store = store;
    this.rows = {};
    this.built = false;
  }

  build() {
    if (this.built || !this.store.feet.left.meta) return;
    this.root.innerHTML = '';
    for (const foot of ['left', 'right']) {
      const card = el('div', 'card');
      const head = el('div', 'card-head');
      head.appendChild(el('h3', null, `${foot === 'left' ? 'Left' : 'Right'} foot`));
      const sum = el('span', 'mono dim');
      head.appendChild(sum);
      card.appendChild(head);

      const table = el('table', 'readout');
      table.innerHTML = `<thead><tr>
        <th>ch</th><th>GPIO</th><th class="num">mV</th>
        <th class="num">newton</th><th class="num">%</th><th>load</th>
      </tr></thead>`;
      const tbody = el('tbody');
      const rows = [];
      this.store.feet[foot].meta.forEach((m) => {
        const tr = el('tr');
        const name = el('td');
        const sw = el('span', 'swatch');
        sw.style.background = m.colour;
        sw.title = `${m.wire} wire`;
        name.appendChild(sw);
        name.appendChild(el('span', 'chname', m.label));
        name.title = `${m.anatomy} - ${m.wire} wire - GPIO${m.gpio}`;
        tr.appendChild(name);
        tr.appendChild(el('td', 'mono dim', `${m.gpio}`));
        const mv = el('td', 'num mono');
        const n = el('td', 'num mono');
        const pc = el('td', 'num mono');
        const barCell = el('td', 'barcell');
        const bar = el('div', 'bar');
        const fill = el('div', 'bar-fill');
        bar.appendChild(fill);
        barCell.appendChild(bar);
        tr.appendChild(mv);
        tr.appendChild(n);
        tr.appendChild(pc);
        tr.appendChild(barCell);
        tbody.appendChild(tr);
        rows.push({ mv, n, pc, fill, tr });
      });
      table.appendChild(tbody);
      card.appendChild(table);
      this.root.appendChild(card);
      this.rows[foot] = { rows, sum };
    }
    this.built = true;
  }

  render() {
    this.build();
    if (!this.built) return;
    for (const foot of ['left', 'right']) {
      const fs = this.store.feet[foot];
      const target = this.rows[foot];
      const s = fs.latest;
      const calStatus = this.store.state?.feet?.[foot]?.calibration || [];
      let totalN = 0;
      let anyN = false;
      for (let c = 0; c < 6; c++) {
        const r = target.rows[c];
        if (!s) {
          r.mv.textContent = '--';
          r.n.textContent = '--';
          r.pc.textContent = '--';
          r.fill.style.width = '0%';
          continue;
        }
        r.mv.textContent = fmt(s.mv[c], 0);
        const nv = s.newton[c];
        if (nv === null || nv === undefined) {
          r.n.textContent = 'uncal';
          r.n.className = 'num mono uncal';
          r.n.title = 'This channel has no calibration, so no force value exists.';
        } else {
          r.n.textContent = fmt(nv, 1);
          r.n.className = 'num mono';
          r.n.title = calStatus[c]?.r2 != null
            ? `r2 = ${Number(calStatus[c].r2).toFixed(3)}`
            : '';
          totalN += nv;
          anyN = true;
        }
        r.pc.textContent = fmt(s.pct[c], 0);
        r.fill.style.width = `${Math.min(100, s.pct[c])}%`;
        r.fill.style.background = heatCSS(s.pct[c]);
      }
      const allCal = calStatus.length === 6 && calStatus.every((c) => c.calibrated);
      if (!s) {
        target.sum.textContent = 'no data';
      } else if (allCal) {
        target.sum.textContent = `${totalN.toFixed(0)} N total (${(totalN / 9.80665).toFixed(1)} kg)`;
      } else if (anyN) {
        target.sum.textContent = `${totalN.toFixed(0)} N from calibrated channels only`;
      } else {
        target.sum.textContent = 'relative units only - not calibrated';
      }
    }
  }
}
