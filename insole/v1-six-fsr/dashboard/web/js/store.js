// Client-side data store: ring buffers for the traces, latest sample for the
// heatmaps and numeric readout, and the centre-of-pressure trail.

const N_CH = 6;
const TRACE_SECONDS = 14;      // buffer a bit more than the 10 s window shown
const TRACE_CAP = TRACE_SECONDS * 110;
const COP_SECONDS = 1.6;

// Below this mean pct the foot is treated as unloaded (swing phase) and the
// COP is not drawn. A COP computed from noise is meaningless and misleading.
const COP_MIN_TOTAL = 12;

class TraceBuffer {
  constructor(cap = TRACE_CAP) {
    this.cap = cap;
    this.t = new Float64Array(cap);
    this.mv = [];
    this.pct = [];
    for (let i = 0; i < N_CH; i++) {
      this.mv.push(new Float32Array(cap));
      this.pct.push(new Float32Array(cap));
    }
    this.n = 0;
    this.head = 0;
  }

  push(t, mv, pct) {
    const i = this.head;
    this.t[i] = t;
    for (let c = 0; c < N_CH; c++) {
      this.mv[c][i] = mv[c];
      this.pct[c][i] = pct[c];
    }
    this.head = (i + 1) % this.cap;
    if (this.n < this.cap) this.n++;
  }

  /** Call fn(index) oldest-first for samples with t >= tMin. */
  forEachSince(tMin, fn) {
    const start = (this.head - this.n + this.cap) % this.cap;
    for (let k = 0; k < this.n; k++) {
      const i = (start + k) % this.cap;
      if (this.t[i] >= tMin) fn(i);
    }
  }

  clear() {
    this.n = 0;
    this.head = 0;
  }
}

export class FootStore {
  constructor(foot) {
    this.foot = foot;
    this.trace = new TraceBuffer();
    this.latest = null;          // {seq, t_host, mv[], newton[], pct[]}
    this.cop = [];               // [{t, x, y, load}]
    this.positions = null;       // [[x,y] x6] foot-normalised
    this.meta = null;            // channel_meta from the server
    this.lastT = 0;
    this.peakPct = new Array(N_CH).fill(0);
  }

  setMeta(meta) {
    this.meta = meta;
    this.positions = meta.map((m) => [m.x, m.y]);
  }

  ingest(samples) {
    for (const s of samples) {
      const t = s.t_host;
      this.trace.push(t, s.mv, s.pct);
      this.latest = s;
      this.lastT = t;
      for (let c = 0; c < N_CH; c++) {
        if (s.pct[c] > this.peakPct[c]) this.peakPct[c] = s.pct[c];
      }
      this.pushCop(t, s.pct);
    }
    const cut = this.lastT - COP_SECONDS * 1000;
    while (this.cop.length && this.cop[0].t < cut) this.cop.shift();
  }

  pushCop(t, pct) {
    if (!this.positions) return;
    let sum = 0;
    let x = 0;
    let y = 0;
    for (let c = 0; c < N_CH; c++) {
      const w = pct[c];
      sum += w;
      x += w * this.positions[c][0];
      y += w * this.positions[c][1];
    }
    if (sum < COP_MIN_TOTAL) {
      // Unloaded: mark a break so the trail does not draw a false path
      // across the swing phase.
      if (this.cop.length && this.cop[this.cop.length - 1] !== null) {
        this.cop.push({ t, x: null, y: null, load: 0, gap: true });
      }
      return;
    }
    this.cop.push({ t, x: x / sum, y: y / sum, load: sum / N_CH, gap: false });
  }

  resetPeaks() {
    this.peakPct.fill(0);
  }

  clear() {
    this.trace.clear();
    this.cop = [];
    this.latest = null;
    this.resetPeaks();
  }
}

export class Store {
  constructor() {
    this.feet = { left: new FootStore('left'), right: new FootStore('right') };
    this.state = null;
    this.recordings = [];
    this.sourceMode = null;
    this.simPattern = null;
    this.connected = false;
    this.listeners = new Map();
  }

  on(event, fn) {
    if (!this.listeners.has(event)) this.listeners.set(event, new Set());
    this.listeners.get(event).add(fn);
    return () => this.listeners.get(event).delete(fn);
  }

  emit(event, payload) {
    const set = this.listeners.get(event);
    if (!set) return;
    for (const fn of set) {
      try { fn(payload); } catch (err) { console.error(event, err); }
    }
  }

  applyHello(msg) {
    this.sourceMode = msg.source_mode;
    this.simPattern = msg.sim_pattern;
    this.isSim = !!msg.sim;
    for (const foot of ['left', 'right']) {
      this.feet[foot].setMeta(msg.channel_meta[foot]);
    }
    if (msg.state) this.applyState(msg.state);
    if (msg.recordings) {
      this.recordings = msg.recordings;
      this.emit('recordings', this.recordings);
    }
    this.emit('meta', msg);
  }

  applyState(msg) {
    this.state = msg;
    this.emit('state', msg);
  }

  applyData(msg) {
    const fs = this.feet[msg.foot];
    if (!fs) return;
    fs.ingest(msg.samples);
    this.emit('data', msg);
  }
}

export const TRACE_WINDOW_MS = 10000;
