// Boot and wiring. One requestAnimationFrame loop drives every view.

import { Store } from './store.js';
import { Bus } from './bus.js';
import { View2D } from './view2d.js';
import { View3D } from './view3d.js';
import { Traces } from './traces.js';
import { Numeric } from './numeric.js';
import { Health } from './health.js';
import { Capture } from './capture.js';
import { CalibrationWizard } from './calibration.js';
import { el } from './colour.js';

const store = new Store();
const bus = new Bus(store);

const view2d = new View2D(document.getElementById('foot2d'), store);
const view3d = new View3D(document.getElementById('foot3d'), store);
const traces = new Traces(document.getElementById('traces'), store);
const numeric = new Numeric(document.getElementById('numeric'), store);
const health = new Health(document.getElementById('health'), store, bus);
const capture = new Capture(
  {
    button: document.getElementById('capture-btn'),
    status: document.getElementById('capture-status'),
    list: document.getElementById('rec-list'),
  },
  store,
  bus,
);
const wizard = new CalibrationWizard(document.getElementById('cal-modal'), store, bus);

let mode = localStorage.getItem('insole.view') || '2d';

function setMode(next) {
  mode = next;
  localStorage.setItem('insole.view', next);
  document.querySelectorAll('#view-toggle button').forEach((b) => {
    b.classList.toggle('on', b.dataset.view === next);
  });
  document.getElementById('foot2d').hidden = next !== '2d';
  document.getElementById('foot3d').hidden = next !== '3d';
  document.getElementById('view3d-tools').hidden = next !== '3d';
  document.getElementById('view-hint').textContent = next === '3d'
    ? 'drag to orbit, scroll to zoom, right-drag to pan'
    : 'left foot on the left, toes up';
  if (next === '3d') {
    view3d.init();
    view3d.resize();
  }
}

document.querySelectorAll('#view-toggle button').forEach((b) => {
  b.onclick = () => setMode(b.dataset.view);
});
document.querySelectorAll('#unit-toggle button').forEach((b) => {
  b.onclick = () => {
    traces.setUnit(b.dataset.unit);
    document.querySelectorAll('#unit-toggle button').forEach((x) => x.classList.remove('on'));
    b.classList.add('on');
  };
});
document.getElementById('cal-open').onclick = () => wizard.show(wizard.foot);
document.getElementById('view-reset').onclick = () => view3d.resetView();
document.getElementById('view-top').onclick = () => view3d.topView();

document.getElementById('sim-pattern').onchange = (e) => {
  bus.send('sim_pattern', { pattern: e.target.value }).catch(() => {});
};

window.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
  if (e.key === ' ') { e.preventDefault(); capture.toggle(); }
  if (e.key === '2') setMode('2d');
  if (e.key === '3') setMode('3d');
  if (e.key === 'c') wizard.show(wizard.foot);
  if (e.key === 'Escape') wizard.hide();
});

store.on('link', ({ connected }) => {
  document.getElementById('link-dot').className = `link-dot ${connected ? 'ok' : ''}`;
  if (!connected) {
    document.getElementById('subtitle').textContent = 'bridge offline \u2014 reconnecting\u2026';
  }
});

store.on('meta', (msg) => {
  const sim = msg.source_mode === 'sim';
  document.getElementById('sim-tools').hidden = !sim;
  if (sim && msg.sim_pattern) {
    document.getElementById('sim-pattern').value = msg.sim_pattern;
  }
  document.getElementById('subtitle').textContent =
    `source: ${msg.source_mode}  \u00b7  protocol v${msg.protocol_version}  \u00b7  `
    + `${msg.channels.join(' ')}`;
  buildLegend();
});

function buildLegend() {
  const root = document.getElementById('legend');
  if (root.childElementCount) return;
  const meta = store.feet.left.meta;
  if (!meta) return;
  meta.forEach((m, i) => {
    const b = el('button');
    const sw = el('span', 'swatch');
    sw.style.background = m.colour;
    b.appendChild(sw);
    b.appendChild(document.createTextNode(m.label));
    b.title = `${m.anatomy} \u2014 ${m.wire} wire \u2014 GPIO${m.gpio}`;
    b.onclick = () => {
      traces.toggleChannel(i);
      b.classList.toggle('off', traces.hidden.has(i));
    };
    root.appendChild(b);
  });
}

let lastSlow = 0;
function frame(now) {
  requestAnimationFrame(frame);
  if (mode === '2d') view2d.render(); else view3d.render(now);
  traces.render();
  if (now - lastSlow > 90) {
    lastSlow = now;
    numeric.render();
    health.render();
    capture.render();
    wizard.render();
    if (wizard.open) wizard.drawPlot();
  }
}

setMode(mode);
bus.connect();
requestAnimationFrame(frame);

// Handy in the browser console for debugging a capture session.
window.insole = { store, bus, view2d, view3d, traces, wizard };
