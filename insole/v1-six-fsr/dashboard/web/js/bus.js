// WebSocket link to the bridge, with auto-reconnect and request/reply.

export class Bus {
  constructor(store) {
    this.store = store;
    this.ws = null;
    this.rid = 0;
    this.pending = new Map();
    this.retry = 0;
    this.shouldRun = true;
  }

  url() {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${location.host}/ws/ui`;
  }

  connect() {
    if (!this.shouldRun) return;
    const ws = new WebSocket(this.url());
    this.ws = ws;

    ws.onopen = () => {
      this.retry = 0;
      this.store.connected = true;
      this.store.emit('link', { connected: true });
    };

    ws.onclose = () => {
      this.store.connected = false;
      this.store.emit('link', { connected: false });
      for (const [, p] of this.pending) p.reject(new Error('socket closed'));
      this.pending.clear();
      if (!this.shouldRun) return;
      this.retry = Math.min(this.retry + 1, 10);
      setTimeout(() => this.connect(), Math.min(500 * this.retry, 4000));
    };

    ws.onerror = () => { /* onclose does the work */ };

    ws.onmessage = (ev) => {
      let msg;
      try { msg = JSON.parse(ev.data); } catch { return; }
      if (msg.rid && this.pending.has(msg.rid)) {
        const p = this.pending.get(msg.rid);
        this.pending.delete(msg.rid);
        p.resolve(msg);
        if (msg.type === 'ack') return;
      }
      switch (msg.type) {
        case 'hello_ui': this.store.applyHello(msg); break;
        case 'state': this.store.applyState(msg); break;
        case 'data': this.store.applyData(msg); break;
        case 'recordings':
          this.store.recordings = msg.recordings;
          this.store.emit('recordings', msg.recordings);
          break;
        default: break;
      }
    };
  }

  send(cmd, payload = {}, timeoutMs = 8000) {
    return new Promise((resolve, reject) => {
      if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
        reject(new Error('not connected to the bridge'));
        return;
      }
      const rid = `r${++this.rid}`;
      this.pending.set(rid, { resolve, reject });
      this.ws.send(JSON.stringify({ cmd, rid, ...payload }));
      setTimeout(() => {
        if (this.pending.has(rid)) {
          this.pending.delete(rid);
          reject(new Error(`${cmd} timed out`));
        }
      }, timeoutMs);
    });
  }

  close() {
    this.shouldRun = false;
    if (this.ws) this.ws.close();
  }
}
