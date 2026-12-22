// Shared foot geometry. Both the 2D heatmap and the 3D mesh are built from
// this, so a sensor sits in exactly the same anatomical place in both views.
//
// Foot-normalised coordinates (same convention as server/channels.py):
//   x : -1 .. +1 across the foot. NEGATIVE is MEDIAL (big-toe side) for a
//       RIGHT foot seen from above with the toes pointing away.
//   y :  0 .. 1 from the back of the heel to the tip of the toes.
// The left foot is the same outline mirrored in x.

// Control points for a right-foot silhouette, anticlockwise from the heel.
const RIGHT_OUTLINE = [
  [0.00, 0.000],
  [-0.30, 0.012],
  [-0.56, 0.075],
  [-0.68, 0.170],
  [-0.70, 0.260],
  [-0.62, 0.360],
  [-0.56, 0.450],
  [-0.55, 0.545],
  [-0.59, 0.640],
  [-0.66, 0.725],
  [-0.70, 0.800],
  [-0.67, 0.880],
  [-0.58, 0.945],
  [-0.44, 0.985],
  [-0.28, 0.998],
  [-0.10, 0.990],
  [0.08, 0.968],
  [0.26, 0.930],
  [0.42, 0.885],
  [0.55, 0.830],
  [0.64, 0.762],
  [0.68, 0.690],
  [0.66, 0.600],
  [0.63, 0.500],
  [0.62, 0.400],
  [0.60, 0.300],
  [0.54, 0.195],
  [0.42, 0.095],
  [0.24, 0.025],
];

function catmullRom(p0, p1, p2, p3, t) {
  const t2 = t * t;
  const t3 = t2 * t;
  return [
    0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
      (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
      (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
    0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
      (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
      (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3),
  ];
}

/** Dense, smooth, closed outline for one foot. */
export function footOutline(foot = 'right', perSegment = 10) {
  const src = RIGHT_OUTLINE;
  const n = src.length;
  const out = [];
  for (let i = 0; i < n; i++) {
    const p0 = src[(i - 1 + n) % n];
    const p1 = src[i];
    const p2 = src[(i + 1) % n];
    const p3 = src[(i + 2) % n];
    for (let s = 0; s < perSegment; s++) {
      const p = catmullRom(p0, p1, p2, p3, s / perSegment);
      out.push(foot === 'left' ? [-p[0], p[1]] : [p[0], p[1]]);
    }
  }
  return out;
}

/**
 * Medial/lateral boundary at nu evenly spaced y levels. Used to loft the 3D
 * surface and to place cross-sections. Returned x values are already mirrored
 * for the requested foot, and xIn is always the medial edge.
 */
export function footProfile(foot = 'right', nu = 72) {
  const outline = footOutline('right', 12);
  const rows = [];
  for (let i = 0; i < nu; i++) {
    const y = (i / (nu - 1)) * 0.998 + 0.001;
    let lo = Infinity;
    let hi = -Infinity;
    for (let k = 0; k < outline.length; k++) {
      const a = outline[k];
      const b = outline[(k + 1) % outline.length];
      if ((a[1] - y) * (b[1] - y) > 0) continue;
      if (a[1] === b[1]) continue;
      const t = (y - a[1]) / (b[1] - a[1]);
      const x = a[0] + t * (b[0] - a[0]);
      if (x < lo) lo = x;
      if (x > hi) hi = x;
    }
    if (!isFinite(lo)) { lo = 0; hi = 0; }
    // lo is the medial edge on a right foot (medial = -x).
    rows.push(foot === 'left'
      ? { y, medial: -lo, lateral: -hi }
      : { y, medial: lo, lateral: hi });
  }
  return rows;
}

/**
 * Foot thickness in normalised half-width units.
 * u = 0 heel .. 1 toe,  v = 0 medial .. 1 lateral.
 * Gives a thick heel, a raised medial arch and thin toes, which is what makes
 * the extruded mesh read as a foot rather than a slab.
 */
const THICK_U = [
  [0.00, 0.62], [0.06, 0.95], [0.16, 1.00], [0.28, 0.88],
  [0.42, 0.80], [0.58, 0.80], [0.72, 0.78], [0.84, 0.62],
  [0.93, 0.42], [1.00, 0.22],
];

function lerpTable(table, u) {
  if (u <= table[0][0]) return table[0][1];
  for (let i = 1; i < table.length; i++) {
    if (u <= table[i][0]) {
      const [u0, h0] = table[i - 1];
      const [u1, h1] = table[i];
      const t = (u - u0) / (u1 - u0);
      return h0 + (h1 - h0) * (t * t * (3 - 2 * t));
    }
  }
  return table[table.length - 1][1];
}

export function footHeight(u, v) {
  const base = lerpTable(THICK_U, u);
  // Rounded cross-section, never zero at the edges (it is a solid foot).
  const cross = 0.34 + 0.66 * Math.pow(Math.sin(Math.PI * Math.min(1, Math.max(0, v))), 0.7);
  // Medial longitudinal arch: lift the inner border through the midfoot.
  const archU = Math.exp(-Math.pow((u - 0.44) / 0.17, 2));
  const arch = 0.30 * archU * Math.pow(1 - v, 1.8);
  return base * cross + arch;
}

/** Inverse-distance-weighted pressure field, used by both views. */
export function idwWeights(x, y, positions, power = 2.4, eps = 0.012) {
  const w = new Array(positions.length);
  let sum = 0;
  for (let i = 0; i < positions.length; i++) {
    const dx = (x - positions[i][0]) * 0.62; // across-foot distance counts less
    const dy = y - positions[i][1];
    const d2 = dx * dx + dy * dy + eps;
    const wi = 1 / Math.pow(d2, power / 2);
    w[i] = wi;
    sum += wi;
  }
  for (let i = 0; i < w.length; i++) w[i] /= sum;
  return w;
}

export const FOOT_LENGTH_MM = 260;
export const FOOT_HALFWIDTH_MM = 45;
