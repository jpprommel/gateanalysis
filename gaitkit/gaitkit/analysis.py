"""Gait metrics from Pose2Sim output.

Inputs
  - a 3D marker file (.trc, Halpe-26 / Body_with_feet names, as written by Pose2Sim triangulation/filtering)
  - optionally an OpenSim joint-angle file (.mot) from Pose2Sim kinematics. When present, hip/knee/ankle
    angles come from it (pelvis-relative, 3D). Otherwise a planar sagittal estimate from the markers is used.

Conventions used in all outputs: hip flexion +, knee flexion +, ankle dorsiflexion +, foot progression
angle (FPA) toe-out +, distances in metres. "R"/"L" are the participant's right/left.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import find_peaks, butter, filtfilt

from gaitkit.reference import Reference

NEEDED = ['RHip', 'LHip', 'RKnee', 'LKnee', 'RAnkle', 'LAnkle', 'RHeel', 'LHeel', 'RBigToe', 'LBigToe']
JOINTS = ('hip', 'knee', 'ankle')

# Confidence of each metric from phone video (see PLAN.md section 6).
CONFIDENCE = {
    'hip_ext': 'higher', 'hip_flex_swing': 'higher', 'knee_load': 'higher', 'knee_swing': 'higher',
    'ankle_df': 'medium', 'ankle_pf': 'medium', 'fpa': 'medium', 'step_width': 'medium',
    'step_len': 'higher', 'stance': 'medium', 'stride_t': 'higher', 'cadence': 'higher',
    'pelvic_drop': 'low', 'mtp': 'low',
}


class InputError(ValueError):
    """Raised with a message meant for the user."""


# ------------------------------------------------------------------ reading
def read_trc(path):
    with open(path) as fh:
        lines = fh.read().splitlines()
    if len(lines) < 6:
        raise InputError(f'{path} does not look like a TRC file (too short).')
    hdr = dict(zip(lines[1].split('\t'), lines[2].split('\t')))
    try:
        fps = float(hdr['DataRate'])
    except (KeyError, ValueError):
        raise InputError(f'{path}: cannot read DataRate from the TRC header.')
    units = hdr.get('Units', 'm').strip().lower()
    names = [n.strip() for n in lines[3].split('\t')[2:] if n.strip()]
    start = None
    for i in range(4, len(lines)):
        tok = lines[i].split('\t')[0].strip()
        if tok and tok.lstrip('-').replace('.', '', 1).isdigit():
            start = i
            break
    if start is None:
        raise InputError(f'{path}: no data rows found.')
    rows = []
    for l in lines[start:]:
        if not l.strip():
            continue
        vals = l.split('\t')
        rows.append([_num(v) for v in vals[:2 + 3 * len(names)]])
    width = max(len(r) for r in rows)
    arr = np.full((len(rows), width), np.nan)
    for i, r in enumerate(rows):
        arr[i, :len(r)] = r
    frames = arr[:, 0].astype(int)
    times = arr[:, 1]
    markers = {}
    for i, n in enumerate(names):
        if 2 + 3 * i + 3 <= arr.shape[1]:
            markers[n] = arr[:, 2 + 3 * i: 5 + 3 * i].copy()
    scale = 0.001 if units.startswith('mm') else (0.01 if units.startswith('cm') else 1.0)
    for n in markers:
        markers[n] *= scale
    missing = [n for n in NEEDED if n not in markers]
    if missing:
        raise InputError(f'TRC is missing markers {missing}. Found: {sorted(markers)}. '
                         'Use pose_model = "Body_with_feet" (HALPE_26) in Pose2Sim.')
    return dict(markers=markers, fps=fps, frames=frames, times=times, units=units, path=str(path))


def _num(v):
    v = v.strip()
    if not v or v.lower() == 'nan':
        return np.nan
    try:
        return float(v)
    except ValueError:
        return np.nan


def read_mot(path):
    """Read an OpenSim .mot/.sto file. Returns dict column -> array, in degrees if the file says so."""
    with open(path) as fh:
        lines = fh.read().splitlines()
    in_deg = True
    end = None
    for i, l in enumerate(lines):
        if l.lower().startswith('indegrees'):
            in_deg = 'yes' in l.lower()
        if l.strip().lower() == 'endheader':
            end = i
            break
    if end is None:
        raise InputError(f'{path}: no "endheader" line, not an OpenSim motion file.')
    cols = lines[end + 1].split('\t')
    data = np.array([[_num(v) for v in l.split('\t')] for l in lines[end + 2:] if l.strip()])
    out = {c.strip(): data[:, i] for i, c in enumerate(cols)}
    if not in_deg:
        for c in out:
            if c != 'time' and not c.endswith(('_tx', '_ty', '_tz')):
                out[c] = np.degrees(out[c])
    return out


# ------------------------------------------------------------------ sanity checks (units, axes)
def check_and_fix_axes(trial):
    """Detect mm vs m and Z-up vs Y-up from the data itself. Returns list of notes. Raises InputError."""
    notes = []
    M = trial['markers']
    hip = np.nanmean(np.vstack([M['RHip'], M['LHip']]), axis=0)
    heel = np.nanmean(np.vstack([M['RHeel'], M['LHeel']]), axis=0)
    d = hip - heel
    if np.any(np.isnan(d)):
        raise InputError('Hip or heel markers are empty for the whole trial; tracking failed.')
    vert = int(np.argmax(np.abs(d)))
    if vert != 1:
        # rotate so the vertical axis becomes Y, keeping a right-handed frame
        perm = {0: (1, 0, 2), 2: (0, 2, 1)}[vert]
        for n in M:
            M[n] = M[n][:, perm]
            if vert == 2:
                M[n][:, 2] *= -1
            else:
                M[n][:, 0] *= -1
        notes.append(f'Vertical axis was {"XYZ"[vert]}; converted to Y-up.')
        d = d[list(perm)]
    if d[1] < 0:
        for n in M:
            M[n][:, 1] *= -1
            M[n][:, 2] *= -1
        notes.append('Vertical axis pointed down; flipped.')
        d[1] = -d[1]
    h = d[1]
    if 600 <= h <= 1300:
        for n in M:
            M[n] /= 1000.0
        notes.append('Coordinates looked like millimetres; converted to metres.')
        h /= 1000.0
    elif 60 <= h <= 130:
        for n in M:
            M[n] /= 100.0
        notes.append('Coordinates looked like centimetres; converted to metres.')
        h /= 100.0
    if not 0.6 <= h <= 1.3:
        raise InputError(f'Hips are {h:.2f} (file units) above the heels; expected 0.6 to 1.3 m. '
                         'Check calibration square size (mm) and that the TRC is Y-up.')
    trial['hip_height'] = float(h)
    return notes


# ------------------------------------------------------------------ cleaning
def clean(x, fps, cutoff=6.0, max_gap_s=0.25):
    """Fill gaps by linear interpolation and low-pass filter. Returns (filtered, long_gap_mask)."""
    x = x.copy()
    n = len(x)
    idx = np.arange(n)
    nanrow = np.isnan(x).any(1)
    if (~nanrow).sum() < 10:
        raise InputError('A required marker is missing in almost every frame.')
    long_gap = np.zeros(n, bool)
    if nanrow.any():
        # mark runs of NaN longer than max_gap_s
        edges = np.diff(np.r_[0, nanrow.astype(int), 0])
        for a, b in zip(np.where(edges == 1)[0], np.where(edges == -1)[0]):
            if (b - a) / fps > max_gap_s:
                long_gap[a:b] = True
    for c in range(x.shape[1]):
        ok = ~np.isnan(x[:, c])
        x[:, c] = np.interp(idx, idx[ok], x[ok, c])
    if n > 15 and cutoff < fps / 2:
        b, a = butter(2, cutoff / (fps / 2))
        x = filtfilt(b, a, x, axis=0)
    return x, long_gap


def _unit(v):
    return v / np.linalg.norm(v)


def forward_direction(M, fps, notes):
    """Horizontal walking direction (unit 2-vector in the X-Z plane).

    Treadmill: stance feet move backward with the belt, so forward = minus the mean horizontal heel
    velocity while the heel is low. Overground (pelvis travels > 2 m): forward = pelvis displacement.
    This is robust to trunk/pelvis rotation, unlike the hip-to-hip line (B11)."""
    pel = (M['RHip'] + M['LHip']) / 2
    disp = pel[-1, [0, 2]] - pel[0, [0, 2]]
    if np.linalg.norm(disp) > 2.0:
        notes.append('Overground walking detected (pelvis travelled > 2 m). Treadmill is recommended.')
        return _unit(disp), 'overground'
    vs = []
    for s in 'RL':
        h = M[s + 'Heel']
        low = h[:, 1] < np.percentile(h[:, 1], 30)
        v = np.gradient(h[:, [0, 2]], axis=0) * fps
        vs.append(v[low])
    v = np.vstack(vs)
    vm = v.mean(0)
    if np.linalg.norm(vm) < 0.1:
        notes.append('Could not detect the belt direction from the feet; using the hip line instead (less accurate foot angle).')
        rv = _unit((M['RHip'] - M['LHip'])[:, [0, 2]].mean(0))
        return np.array([rv[1], -rv[0]]), 'hip-line'
    fwd = _unit(-vm)
    # sanity: participant's right should be to the right of forward
    rv = (M['RHip'] - M['LHip'])[:, [0, 2]].mean(0)
    right = np.array([-fwd[1], fwd[0]])
    if rv @ right < 0:
        notes.append('Right/left hips appear swapped relative to walking direction. Check that R and L are not swapped in the tracking.')
    return fwd, 'treadmill-belt'


# ------------------------------------------------------------------ angles
def planar_angles(M, fwd):
    def f(p): return p[:, [0, 2]] @ fwd
    def u(p): return p[:, 1]
    out = {}
    for s in 'RL':
        hip, knee, ank, heel, toe = (M[s + k] for k in ('Hip', 'Knee', 'Ankle', 'Heel', 'BigToe'))
        t = np.c_[f(knee) - f(hip), u(knee) - u(hip)]
        sh = np.c_[f(ank) - f(knee), u(ank) - u(knee)]
        fv = np.c_[f(toe) - f(heel), u(toe) - u(heel)]
        hip_a = np.degrees(np.arctan2(t[:, 0], -t[:, 1]))          # thigh vs vertical (not pelvis-relative)
        cross = t[:, 0] * sh[:, 1] - t[:, 1] * sh[:, 0]
        dot = (t * sh).sum(1)
        knee_a = -np.degrees(np.arctan2(cross, dot))                 # + when shank rotates back = flexion
        # ankle: angle between shank (pointing up) and foot, minus 90 => dorsiflexion +
        up = -sh
        cosa = (up * fv).sum(1) / np.linalg.norm(up, axis=1) / np.linalg.norm(fv, axis=1)
        ank_a = 90 - np.degrees(np.arccos(np.clip(cosa, -1, 1)))
        out[s] = dict(hip=hip_a, knee=knee_a, ankle=ank_a)
    return out


def mot_angles(mot, times):
    t = mot['time']
    out = {}
    for s, suf in (('R', '_r'), ('L', '_l')):
        d = {}
        for j, col in (('hip', 'hip_flexion'), ('knee', 'knee_angle'), ('ankle', 'ankle_angle'), ('mtp', 'mtp_angle')):
            c = col + suf
            if c in mot:
                d[j] = np.interp(times, t, mot[c], left=np.nan, right=np.nan)
        if not all(j in d for j in JOINTS):
            raise InputError('The .mot file lacks hip_flexion/knee_angle/ankle_angle columns.')
        out[s] = d
    if 'pelvis_list' in mot:
        out['pelvis_list'] = np.interp(times, t, mot['pelvis_list'], left=np.nan, right=np.nan)
    return out


# ------------------------------------------------------------------ events
def detect_events(M, fwd, fps, leg_len):
    """Zeni et al. (2008) coordinate-based events, relative to the pelvis (works on a treadmill)."""
    pel = (M['RHip'] + M['LHip']) / 2
    def f(p): return p[:, [0, 2]] @ fwd
    pf = f(pel)
    prom = max(0.04, 0.10 * leg_len)
    dist = max(1, int(0.45 * fps))
    ev = {}
    for s in 'RL':
        hs, _ = find_peaks(f(M[s + 'Heel']) - pf, distance=dist, prominence=prom)
        to, _ = find_peaks(-(f(M[s + 'BigToe']) - pf), distance=dist, prominence=prom)
        ev[s] = dict(hs=hs, to=to)
    return ev


# ------------------------------------------------------------------ main entry
def analyse(trial, mot=None, reference: Reference | None = None, stride_window=(0.6, 2.2), min_strides=3):
    """Returns a results dict. trial comes from read_trc(). mot from read_mot() or None."""
    reference = reference or Reference.textbook()
    notes = check_and_fix_axes(trial)
    fps = trial['fps']
    M, gaps = {}, {}
    for k in NEEDED:
        M[k], gaps[k] = clean(trial['markers'][k], fps)
    long_gap = np.any(np.vstack(list(gaps.values())), axis=0)
    raw_nan = np.mean([np.isnan(trial['markers'][k]).any(1).mean() for k in NEEDED])
    fwd, fwd_method = forward_direction(M, fps, notes)
    right = np.array([-fwd[1], fwd[0]])
    def f(p): return p[:, [0, 2]] @ fwd
    def r(p): return p[:, [0, 2]] @ right
    def u(p): return p[:, 1]

    leg = {s: float(np.median(np.linalg.norm(M[s + 'Hip'] - M[s + 'Knee'], axis=1) +
                              np.linalg.norm(M[s + 'Knee'] - M[s + 'Ankle'], axis=1))) for s in 'RL'}
    leg_len = float(np.mean(list(leg.values())))
    planar = planar_angles(M, fwd)
    if mot is not None:
        ang = mot_angles(mot, trial['times'])
        source = 'OpenSim IK (.mot)'
        # fill any frames outside the mot time span with planar values
        for s in 'RL':
            for j in JOINTS:
                bad = np.isnan(ang[s][j])
                ang[s][j][bad] = planar[s][j][bad]
    else:
        ang = planar
        source = 'planar estimate from 3D markers (no .mot found)'
        notes.append('Joint angles are planar (side-view) estimates; hip is thigh-vs-vertical, not relative to the pelvis. '
                     'Run Pose2Sim kinematics to get OpenSim angles.')

    ev = detect_events(M, fwd, fps, leg_len)
    res = {}
    for s in 'RL':
        hs, to = ev[s]['hs'], ev[s]['to']
        cyc = {j: [] for j in JOINTS}
        if 'mtp' in ang[s]:
            cyc['mtp'] = []
        fpa_t = np.degrees(np.arctan2((1 if s == 'R' else -1) * (r(M[s + 'BigToe']) - r(M[s + 'Heel'])),
                                      f(M[s + 'BigToe']) - f(M[s + 'Heel'])))
        fpa_s, stance, bounds, rejected = [], [], [], 0
        for a, b in zip(hs[:-1], hs[1:]):
            T = (b - a) / fps
            if not stride_window[0] <= T <= stride_window[1] or long_gap[a:b].mean() > 0.10:
                rejected += 1
                continue
            x = np.linspace(a, b, 101)
            for j in cyc:
                cyc[j].append(np.interp(x, np.arange(len(ang[s][j])), ang[s][j]))
            fpa_s.append(float(np.mean(fpa_t[a + int(0.15 * (b - a)): a + int(0.45 * (b - a))])))
            tos = to[(to > a + 0.3 * (b - a)) & (to < b)]
            stance.append(100 * (tos[0] - a) / (b - a) if len(tos) else np.nan)
            bounds.append((int(a), int(b)))
        if len(bounds) < min_strides:
            raise InputError(f'Only {len(bounds)} usable strides on the {s} side (need {min_strides}). '
                             'Record at least 30 s of steady walking with the feet visible, or check tracking.')
        if len(bounds) < 10:
            notes.append(f'{s} side: only {len(bounds)} usable strides; results are less stable (aim for 10+).')
        if rejected:
            notes.append(f'{s} side: {rejected} strides skipped (odd duration or tracking gaps).')
        res[s] = dict(cyc={j: np.array(v) for j, v in cyc.items()}, fpa=np.array(fpa_s),
                      stance=np.array(stance), bounds=bounds, fpa_frame=fpa_t,
                      stride_t=float(np.mean([(b - a) / fps for a, b in bounds])))
    # step length and width at heel strike (treadmill: heel positions relative to each other)
    sl = {'R': [], 'L': []}
    sw = []
    for s, o in (('R', 'L'), ('L', 'R')):
        for i in ev[s]['hs']:
            sl[s].append(f(M[s + 'Heel'])[i] - f(M[o + 'Heel'])[i])
            sw.append(r(M['RHeel'])[i] - r(M['LHeel'])[i])
    # pelvic drop during own single-support (10-40% of stride)
    hy = {s: u(M[s + 'Hip']) for s in 'RL'}
    for s, o in (('R', 'L'), ('L', 'R')):
        vals = [np.mean(hy[s][a + int(.1 * (b - a)): a + int(.4 * (b - a))] - hy[o][a + int(.1 * (b - a)): a + int(.4 * (b - a))])
                for a, b in res[s]['bounds']]
        base = np.median(hy[s] - hy[o])            # remove static height offset between the two hip points
        res[s]['pelvic_drop'] = float(np.mean(vals) - base)
    # per-frame phase, angles and deviation from the reference (for the overlay)
    N = len(trial['frames'])
    for s, o in (('R', 'L'), ('L', 'R')):
        phase = np.full(N, np.nan)
        for a, b in res[s]['bounds']:
            phase[a:b] = 100 * (np.arange(a, b) - a) / (b - a)
        res[s]['phase'] = phase
        for j in JOINTS:
            res[s]['ang_' + j] = np.asarray(ang[s][j], float)
            res[s]['dev_' + j] = res[s]['ang_' + j] - reference.at(j, phase)
            # deviation from the other side's mean cycle at the same phase ("self" reference)
            self_ref = np.interp(np.nan_to_num(phase), np.linspace(0, 100, 101), res[o]['cyc'][j].mean(0))
            self_ref[np.isnan(phase)] = np.nan
            res[s]['devself_' + j] = res[s]['ang_' + j] - self_ref
    seg = {s: dict(thigh=float(np.median(np.linalg.norm(M[s + 'Knee'] - M[s + 'Hip'], axis=1))),
                   shank=float(np.median(np.linalg.norm(M[s + 'Ankle'] - M[s + 'Knee'], axis=1))),
                   foot=float(np.median(np.linalg.norm(M[s + 'BigToe'] - M[s + 'Heel'], axis=1))),
                   heel=float(np.median(np.linalg.norm(M[s + 'Heel'] - M[s + 'Ankle'], axis=1)))) for s in 'RL'}
    out = dict(fps=fps, n=N, frames=trial['frames'], times=trial['times'], res=res, segments=seg,
               angle_source=source, forward_method=fwd_method, notes=notes, leg_len=leg_len,
               step_len={k: float(np.mean(v)) for k, v in sl.items()},
               step_width=float(np.mean(sw)), step_width_sd=float(np.std(sw)),
               missing_fraction=float(raw_nan), long_gap_fraction=float(long_gap.mean()),
               hip_height=trial.get('hip_height'), reference_name=reference.name)
    out['metrics'] = metrics(out, reference)
    out['quality'] = quality(out)
    return out


def _win(c, lo, hi, fn):
    return float(np.mean([fn(x[lo:hi + 1]) for x in c]))


def metrics(out, reference):
    res = out['res']
    m = {}
    for s in 'RL':
        c = res[s]['cyc']
        d = dict(hip_ext=_win(c['hip'], 30, 65, np.min), hip_flex_swing=_win(c['hip'], 75, 100, np.max),
                 knee_load=_win(c['knee'], 0, 30, np.max), knee_swing=_win(c['knee'], 60, 100, np.max),
                 ankle_df=_win(c['ankle'], 10, 55, np.max), ankle_pf=_win(c['ankle'], 50, 75, np.min),
                 fpa=float(np.mean(res[s]['fpa'])), fpa_sd=float(np.std(res[s]['fpa'])),
                 stance=float(np.nanmean(res[s]['stance'])) if np.isfinite(res[s]['stance']).any() else float('nan'),
                 stride_t=res[s]['stride_t'], pelvic_drop=res[s]['pelvic_drop'], n_strides=len(c['hip']))
        if 'mtp' in c:
            d['mtp_ext'] = _win(c['mtp'], 50, 75, np.max)
        m[s] = d
    m['step_len'] = out['step_len']
    m['step_width'] = out['step_width']
    m['cadence'] = float(120.0 / np.mean([res[s]['stride_t'] for s in 'RL']))
    m['norm'] = reference.window_values()
    return m


def quality(out):
    n = min(out['metrics'][s]['n_strides'] for s in 'RL')
    issues = []
    if n < 10:
        issues.append(f'{n} strides')
    if out['missing_fraction'] > 0.10:
        issues.append(f'{100 * out["missing_fraction"]:.0f}% frames with missing markers')
    if out['angle_source'].startswith('planar'):
        issues.append('planar angles')
    if out['forward_method'] != 'treadmill-belt':
        issues.append(f'walking direction from {out["forward_method"]}')
    level = 'good' if not issues else ('fair' if len(issues) == 1 else 'poor')
    return dict(level=level, issues=issues, min_strides=n)
