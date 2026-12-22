// 3D foot view. A lofted, anatomically-shaped foot mesh per side whose whole
// upper surface is tinted by an inverse-distance-weighted pressure field, with
// six raised sensor pucks ringed in their wire colour and a floating centre of
// pressure marker and trail. Orbit with the mouse.
//
// Deliberately generated in code: the user never has to supply a model file.

import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { footProfile, footHeight, idwWeights } from './footshape.js';
import { heatRGB } from './colour.js';

const NU = 84;        // samples along the foot
const NV = 26;        // samples across the foot
const LENGTH = 1.0;   // world units for a 260 mm foot
const HALF_W = 0.173; // 45 mm / 260 mm
const H_SCALE = 0.165;
const FOOT_OFFSET = 0.26;
const COP_MAX = 180;

function makeLabel(text) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 64;
  const ctx = c.getContext('2d');
  ctx.fillStyle = 'rgba(0,0,0,0)';
  ctx.fillRect(0, 0, 256, 64);
  ctx.font = '600 40px system-ui, -apple-system, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#c9d7ee';
  ctx.fillText(text, 128, 34);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
    map: tex, transparent: true, depthTest: false,
  }));
  sprite.scale.set(0.34, 0.085, 1);
  return sprite;
}

class Foot3D {
  constructor(foot, positions, meta) {
    this.foot = foot;
    this.positions = positions;
    this.meta = meta;
    this.group = new THREE.Group();
    this.group.position.x = foot === 'left' ? -FOOT_OFFSET : FOOT_OFFSET;
    this.profile = footProfile(foot, NU);
    this.buildMesh();
    this.buildPucks();
    this.buildCop();
    this.group.add(this.label = makeLabel(foot.toUpperCase()));
    this.label.position.set(0, 0.02, LENGTH * 0.62);
  }

  // ---- position helpers -------------------------------------------------

  worldOf(xNorm, yNorm, h) {
    return [xNorm * HALF_W, h * H_SCALE, -(yNorm - 0.5) * LENGTH];
  }

  vParam(xNorm, yNorm) {
    const i = Math.min(NU - 1, Math.max(0, Math.round(yNorm * (NU - 1))));
    const row = this.profile[i];
    const span = row.lateral - row.medial;
    if (Math.abs(span) < 1e-6) return 0.5;
    return Math.min(1, Math.max(0, (xNorm - row.medial) / span));
  }

  // ---- mesh -------------------------------------------------------------

  buildMesh() {
    const nTop = NU * NV;
    const pos = new Float32Array(nTop * 2 * 3);
    const col = new Float32Array(nTop * 2 * 3);
    const uvw = new Float32Array(nTop * 6); // cached IDW weights per top vertex
    const idx = [];

    for (let i = 0; i < NU; i++) {
      const row = this.profile[i];
      const u = i / (NU - 1);
      for (let j = 0; j < NV; j++) {
        const v = j / (NV - 1);
        const xNorm = row.medial + (row.lateral - row.medial) * v;
        const h = footHeight(u, v);
        const k = i * NV + j;
        const [wx, wy, wz] = this.worldOf(xNorm, row.y, h);
        pos[k * 3] = wx; pos[k * 3 + 1] = wy; pos[k * 3 + 2] = wz;
        const b = (nTop + k) * 3;
        pos[b] = wx; pos[b + 1] = 0; pos[b + 2] = wz;
        const w = idwWeights(xNorm, row.y, this.positions);
        for (let c = 0; c < 6; c++) uvw[k * 6 + c] = w[c];
      }
    }

    for (let i = 0; i < NU - 1; i++) {
      for (let j = 0; j < NV - 1; j++) {
        const a = i * NV + j;
        const b = a + 1;
        const c = (i + 1) * NV + j;
        const d = c + 1;
        idx.push(a, c, b, b, c, d);                                  // top
        idx.push(nTop + a, nTop + b, nTop + c, nTop + b, nTop + d, nTop + c); // bottom
      }
    }
    // Side walls: medial (j=0), lateral (j=NV-1), heel (i=0), toe (i=NU-1)
    for (let i = 0; i < NU - 1; i++) {
      const a = i * NV;
      const c = (i + 1) * NV;
      idx.push(a, nTop + a, c, c, nTop + a, nTop + c);
      const a2 = i * NV + NV - 1;
      const c2 = (i + 1) * NV + NV - 1;
      idx.push(a2, c2, nTop + a2, c2, nTop + c2, nTop + a2);
    }
    for (let j = 0; j < NV - 1; j++) {
      const a = j;
      const b = j + 1;
      idx.push(a, b, nTop + a, b, nTop + b, nTop + a);
      const a2 = (NU - 1) * NV + j;
      const b2 = a2 + 1;
      idx.push(a2, nTop + a2, b2, b2, nTop + a2, nTop + b2);
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    geo.setIndex(idx);
    geo.computeVertexNormals();

    this.geo = geo;
    this.nTop = nTop;
    this.weights = uvw;
    this.colAttr = geo.getAttribute('color');

    this.mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.62,
      metalness: 0.04,
      side: THREE.DoubleSide,
    }));
    this.mesh.castShadow = false;
    this.group.add(this.mesh);
    this.setPct(new Array(6).fill(0), 0.25);
  }

  setPct(pct, dim = 1) {
    const arr = this.colAttr.array;
    const n = this.nTop;
    for (let k = 0; k < n; k++) {
      let v = 0;
      const b = k * 6;
      for (let c = 0; c < 6; c++) v += this.weights[b + c] * pct[c];
      const [r, g, bl] = heatRGB(v);
      // Push hot values above 1.0 so tone mapping gives them a glow.
      const boost = (1 + 0.75 * Math.min(1, v / 100)) * dim;
      const k3 = k * 3;
      arr[k3] = (r / 255) * boost;
      arr[k3 + 1] = (g / 255) * boost;
      arr[k3 + 2] = (bl / 255) * boost;
      const u3 = (n + k) * 3;
      arr[u3] = (r / 255) * 0.18 * dim;
      arr[u3 + 1] = (g / 255) * 0.18 * dim;
      arr[u3 + 2] = (bl / 255) * 0.18 * dim;
    }
    this.colAttr.needsUpdate = true;
  }

  // ---- sensor pucks -----------------------------------------------------

  buildPucks() {
    this.pucks = [];
    const geo = new THREE.CylinderGeometry(0.030, 0.034, 0.016, 24, 1, false);
    for (let c = 0; c < 6; c++) {
      const [xn, yn] = this.positions[c];
      const v = this.vParam(xn, yn);
      const h = footHeight(yn, v);
      const sideMat = new THREE.MeshStandardMaterial({
        color: new THREE.Color(this.meta[c].colour),
        roughness: 0.4, metalness: 0.2,
        emissive: new THREE.Color(this.meta[c].colour), emissiveIntensity: 0.25,
      });
      const topMat = new THREE.MeshStandardMaterial({
        color: 0x202a38, roughness: 0.3,
        emissive: new THREE.Color(0x000000), emissiveIntensity: 1,
      });
      const botMat = new THREE.MeshStandardMaterial({ color: 0x101722 });
      const m = new THREE.Mesh(geo, [sideMat, topMat, botMat]);
      const [wx, wy, wz] = this.worldOf(xn, yn, h);
      m.position.set(wx, wy + 0.006, wz);
      m.userData = { topMat, sideMat, baseY: wy + 0.006 };
      this.group.add(m);
      this.pucks.push(m);
    }
  }

  setPucks(pct) {
    for (let c = 0; c < 6; c++) {
      const p = this.pucks[c];
      const t = Math.min(1, Math.max(0, pct[c] / 100));
      const [r, g, b] = heatRGB(pct[c]);
      p.userData.topMat.color.setRGB(r / 255, g / 255, b / 255);
      p.userData.topMat.emissive.setRGB(r / 255, g / 255, b / 255);
      p.userData.topMat.emissiveIntensity = 0.15 + 1.5 * t;
      p.userData.sideMat.emissiveIntensity = 0.12 + 0.5 * t;
      p.scale.y = 0.6 + 2.2 * t;
      p.position.y = p.userData.baseY + 0.008 * t;
    }
  }

  // ---- centre of pressure ----------------------------------------------

  buildCop() {
    this.copDot = new THREE.Mesh(
      new THREE.SphereGeometry(0.019, 20, 14),
      new THREE.MeshStandardMaterial({
        color: 0xffffff, emissive: 0xffffff, emissiveIntensity: 1.1, roughness: 0.2,
      }),
    );
    this.copDot.visible = false;
    this.group.add(this.copDot);

    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(COP_MAX * 3), 3));
    g.setDrawRange(0, 0);
    this.copLine = new THREE.Line(g, new THREE.LineBasicMaterial({
      color: 0xffffff, transparent: true, opacity: 0.8,
    }));
    this.group.add(this.copLine);

    // A vertical stalk makes the COP height readable when orbiting low.
    this.copStalk = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0022, 0.0022, 1, 6),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.35 }),
    );
    this.copStalk.visible = false;
    this.group.add(this.copStalk);
  }

  setCop(trail) {
    // Only the contiguous tail since the last swing-phase break is drawn.
    let start = 0;
    for (let i = trail.length - 1; i >= 0; i--) {
      if (trail[i].gap || trail[i].x === null) { start = i + 1; break; }
    }
    const pts = trail.slice(start).filter((p) => p.x !== null);
    const attr = this.copLine.geometry.getAttribute('position');
    const n = Math.min(pts.length, COP_MAX);
    for (let i = 0; i < n; i++) {
      const p = pts[pts.length - n + i];
      const v = this.vParam(p.x, p.y);
      const h = footHeight(p.y, v);
      const [wx, wy, wz] = this.worldOf(p.x, p.y, h);
      attr.array[i * 3] = wx;
      attr.array[i * 3 + 1] = wy + 0.030;
      attr.array[i * 3 + 2] = wz;
    }
    attr.needsUpdate = true;
    this.copLine.geometry.setDrawRange(0, n);
    this.copLine.visible = n > 1;

    if (n > 0) {
      const i = (n - 1) * 3;
      this.copDot.position.set(attr.array[i], attr.array[i + 1], attr.array[i + 2]);
      this.copDot.visible = true;
      this.copStalk.visible = true;
      this.copStalk.position.set(attr.array[i], attr.array[i + 1] / 2, attr.array[i + 2]);
      this.copStalk.scale.y = Math.max(0.001, attr.array[i + 1]);
    } else {
      this.copDot.visible = false;
      this.copStalk.visible = false;
      this.copLine.visible = false;
    }
  }
}

export class View3D {
  constructor(container, store) {
    this.container = container;
    this.store = store;
    this.ready = false;
    this.failed = false;
    this.feet = {};
    this.lastColourUpdate = 0;
  }

  init() {
    if (this.ready || this.failed) return;
    const { clientWidth: w, clientHeight: h } = this.container;
    try {
      this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    } catch (err) {
      // No WebGL (old driver, remote desktop, hardware acceleration off).
      // The 2D view is fully functional, so say so instead of dying.
      this.failed = true;
      this.container.innerHTML = '<div class="view-fallback">'
        + '<strong>3D view unavailable</strong>'
        + '<span>This browser could not create a WebGL context, so the foot mesh '
        + 'cannot be drawn. Use the 2D map &mdash; it shows the same data.</span>'
        + `<code>${String(err && err.message ? err.message : err)}</code></div>`;
      return;
    }
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(Math.max(2, w), Math.max(2, h));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b0f16);
    this.scene.fog = new THREE.Fog(0x0b0f16, 2.2, 5.2);

    this.camera = new THREE.PerspectiveCamera(42, Math.max(2, w) / Math.max(2, h), 0.05, 50);
    this.camera.position.set(0.02, 0.70, 0.90);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.target.set(0, 0.03, 0);
    this.controls.minDistance = 0.4;
    this.controls.maxDistance = 3.5;
    this.controls.maxPolarAngle = Math.PI * 0.49;

    this.scene.add(new THREE.HemisphereLight(0x9ec2ff, 0x10151e, 0.55));
    const key = new THREE.DirectionalLight(0xffffff, 1.5);
    key.position.set(1.0, 1.6, 1.1);
    this.scene.add(key);
    const fill = new THREE.DirectionalLight(0x6f8fff, 0.45);
    fill.position.set(-1.2, 0.7, -0.9);
    this.scene.add(fill);

    const grid = new THREE.GridHelper(4, 32, 0x24324a, 0x182131);
    grid.position.y = -0.002;
    this.scene.add(grid);

    window.addEventListener('resize', () => this.resize());
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(this.container);
    this.ready = true;
    this.ensureFeet();
  }

  ensureFeet() {
    for (const foot of ['left', 'right']) {
      const fs = this.store.feet[foot];
      if (!fs.positions || this.feet[foot]) continue;
      const f = new Foot3D(foot, fs.positions, fs.meta);
      this.feet[foot] = f;
      this.scene.add(f.group);
    }
  }

  resize() {
    if (!this.ready) return;
    const w = Math.max(2, this.container.clientWidth);
    const h = Math.max(2, this.container.clientHeight);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  resetView() {
    if (!this.ready) return;
    this.camera.position.set(0.02, 0.70, 0.90);
    this.controls.target.set(0, 0.03, 0);
    this.controls.update();
  }

  topView() {
    if (!this.ready) return;
    this.camera.position.set(0, 1.05, 0.001);
    this.controls.target.set(0, 0, 0);
    this.controls.update();
  }

  render(now) {
    if (!this.ready) return;
    this.ensureFeet();
    // Colour/geometry updates at 40 Hz; orbit still renders every frame.
    const doColour = now - this.lastColourUpdate > 25;
    if (doColour) this.lastColourUpdate = now;
    for (const foot of ['left', 'right']) {
      const f = this.feet[foot];
      if (!f) continue;
      const fs = this.store.feet[foot];
      const live = this.store.state?.feet?.[foot]?.connected;
      if (doColour) {
        const pct = fs.latest ? fs.latest.pct : new Array(6).fill(0);
        f.setPct(pct, live ? 1 : 0.35);
        f.setPucks(live ? pct : new Array(6).fill(0));
        f.setCop(live ? fs.cop : []);
      }
    }
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}
