// Connection / health panel: is the board there, is it keeping up, is it
// losing packets, and which channels can honestly be shown in newtons.

import { el, fmt } from './colour.js';

export class Health {
  constructor(root, store, bus) {
    this.root = root;
    this.store = store;
    this.bus = bus;
    this.cards = {};
  }

  build() {
    if (Object.keys(this.cards).length) return;
    this.root.innerHTML = '';
    for (const foot of ['left', 'right']) {
      const card = el('div', 'card health');
      const head = el('div', 'card-head');
      const dot = el('span', 'dot');
      const title = el('h3');
      title.appendChild(dot);
      title.appendChild(document.createTextNode(` ${foot === 'left' ? 'Left' : 'Right'} foot`));
      head.appendChild(title);
      const src = el('span', 'tag', '--');
      head.appendChild(src);
      card.appendChild(head);

      const grid = el('div', 'kv');
      const fields = {};
      const addField = (key, label, hint) => {
        const k = el('div', 'k', label);
        if (hint) k.title = hint;
        const v = el('div', 'v mono', '--');
        grid.appendChild(k);
        grid.appendChild(v);
        fields[key] = v;
      };
      addField('hz', 'rate', 'Samples per second actually received by the bridge');
      addField('dropped', 'dropped', 'Gaps in the seq counter since this board connected');
      addField('samples', 'samples', 'Total samples received since connect');
      addField('fw', 'firmware');
      addField('mac', 'mac');
      addField('pins', 'pin map', 'Does the board report the PROTOCOL.md channel order and GPIO map?');
      card.appendChild(grid);

      const calTitle = el('div', 'sub', 'calibration');
      card.appendChild(calTitle);
      const chips = el('div', 'chips');
      card.appendChild(chips);

      const actions = el('div', 'row-actions');
      const bTare = el('button', 'btn small', 'Host tare');
      bTare.title = 'Capture the current unloaded reading as this foot\u2019s zero (stored on the laptop)';
      bTare.onclick = () => this.cmd('tare', { foot }, bTare);
      const bAuto = el('button', 'btn small ghost', 'Reset range');
      bAuto.title = 'Reset the auto-scaling used for the 0-100% heatmap on this foot';
      bAuto.onclick = () => this.cmd('reset_autorange', { foot }, bAuto);
      const bBoard = el('button', 'btn small ghost', 'Board tare (NVS)');
      bBoard.title = 'Send {"type":"tare"} to the ESP32 (PROTOCOL.md 5.3). '
        + 'Re-run Host tare afterwards.';
      bBoard.onclick = () => this.cmd('board_tare', { foot }, bBoard);
      actions.appendChild(bTare);
      actions.appendChild(bAuto);
      actions.appendChild(bBoard);
      card.appendChild(actions);

      this.root.appendChild(card);
      this.cards[foot] = { card, dot, src, fields, chips, chipEls: null };
    }
  }

  async cmd(cmd, payload, btn) {
    const old = btn.textContent;
    btn.disabled = true;
    try {
      const res = await this.bus.send(cmd, payload);
      btn.textContent = res.ok ? 'done' : 'failed';
      if (!res.ok && res.error) console.warn(cmd, res.error);
    } catch (err) {
      btn.textContent = 'failed';
      console.warn(err);
    }
    setTimeout(() => { btn.textContent = old; btn.disabled = false; }, 900);
  }

  render() {
    this.build();
    const st = this.store.state;
    if (!st) return;
    for (const foot of ['left', 'right']) {
      const f = st.feet[foot];
      const c = this.cards[foot];
      c.dot.className = `dot ${f.connected ? 'ok' : 'off'}`;
      c.src.textContent = f.source || 'waiting';
      c.src.className = `tag ${f.connected ? 'ok' : ''}`;

      const expected = f.sample_rate_hz || 100;
      const hzOk = f.connected && f.achieved_hz > expected * 0.9;
      c.fields.hz.textContent = f.connected
        ? `${fmt(f.achieved_hz, 1)} Hz / ${expected}`
        : '--';
      c.fields.hz.className = `v mono ${f.connected ? (hzOk ? 'good' : 'warn') : ''}`;
      c.fields.dropped.textContent = f.connected
        ? `${f.dropped}${f.total_samples ? ` (${((f.dropped / (f.total_samples + f.dropped)) * 100).toFixed(2)}%)` : ''}`
        : '--';
      c.fields.dropped.className = `v mono ${f.dropped > 0 ? 'warn' : 'good'}`;
      c.fields.samples.textContent = f.connected ? String(f.total_samples) : '--';
      c.fields.fw.textContent = f.fw_version || '--';
      c.fields.mac.textContent = f.mac || '--';
      c.fields.pins.textContent = f.pin_check_ok ? 'contract OK' : 'MISMATCH';
      c.fields.pins.className = `v mono ${f.pin_check_ok ? 'good' : 'bad'}`;

      if (!c.chipEls) {
        c.chips.innerHTML = '';
        c.chipEls = f.calibration.map((ch) => {
          const chip = el('span', 'chip', ch.label);
          c.chips.appendChild(chip);
          return chip;
        });
      }
      f.calibration.forEach((ch, i) => {
        const chip = c.chipEls[i];
        if (!chip) return;
        if (ch.calibrated) {
          chip.className = 'chip cal';
          chip.textContent = `${ch.label} r\u00b2 ${ch.r2 == null ? '--' : Number(ch.r2).toFixed(2)}`;
          chip.title = `F = ${Number(ch.a).toPrecision(3)} * mv^${Number(ch.b).toFixed(3)}, `
            + `tare ${ch.tare_mv} mV, ${ch.n_points} points`;
        } else {
          chip.className = 'chip uncal';
          chip.textContent = `${ch.label} uncal`;
          chip.title = 'No force calibration: shown as % of range only.';
        }
      });
    }
  }
}
