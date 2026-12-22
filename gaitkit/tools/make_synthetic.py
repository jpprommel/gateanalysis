"""Build a fake Pose2Sim session with KNOWN gait problems, to test gaitkit without real footage or model weights.

  python tools/make_synthetic.py OUT_DIR [--faults R|L|none] [--stride 1.1] [--duration 30] [--fps 60]
         [--rear-offset 37] [--side-offset 0] [--first-frame 12] [--people 1] [--empty-every 0]
         [--mm] [--zup] [--gap 0] [--no-mot] [--no-video]

Writes the same layout Pose2Sim produces:
  videos/cam01_side.mp4, videos/cam02_rear.mp4      grey stick figure (lets you check the overlay lines up)
  pose/<cam>_json/<cam>_{video frame:06d}.json        raw numbering, optional extra people / empty frames
  pose-sync/<cam>_json/<cam>_{video frame - offset}.json   identical bytes, renamed like Pose2Sim synchronization
  pose-associated/<cam>_json/...                      only the participant (people[0]) like personAssociation
  pose-3d/synthetic_<F0>-<F1>_filt_butterworth.trc   Frame# = synced frame number, Y-up metres (unless --mm/--zup)
  kinematics/synthetic_<F0>-<F1>.mot                  OpenSim-style angles in degrees
  gaitkit.toml
Planted faults on the faulted side: hip +6 deg (less extension), ankle +8 deg (weaker push-off), toe-out 16 vs 7 deg,
narrow step width (2 cm). With --faults none both sides are identical and the step width is 10 cm.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gaitkit.reference import Reference, PH101  # noqa: E402

H26 = ['Nose', 'LEye', 'REye', 'LEar', 'REar', 'LShoulder', 'RShoulder', 'LElbow', 'RElbow', 'LWrist', 'RWrist', 'LHip', 'RHip',
       'LKnee', 'RKnee', 'LAnkle', 'RAnkle', 'Head', 'Neck', 'Hip', 'LBigToe', 'RBigToe', 'LSmallToe', 'RSmallToe', 'LHeel', 'RHeel']
TRC_NAMES = ['Hip', 'RHip', 'RKnee', 'RAnkle', 'RBigToe', 'RSmallToe', 'RHeel', 'LHip', 'LKnee', 'LAnkle', 'LBigToe', 'LSmallToe',
             'LHeel', 'Neck', 'Head', 'Nose', 'RShoulder', 'RElbow', 'RWrist', 'LShoulder', 'LElbow', 'LWrist']
L1, L2, LF, PH = 0.42, 0.42, 0.20, 0.95


def _bump(ph, centre, half):
    """Smooth 0..1 weight, 1 at centre, 0 beyond centre +- 2*half (cyclic in 0..100)."""
    d = min(abs(ph - centre), 100 - abs(ph - centre))
    return float(np.exp(-0.5 * (d / half) ** 2))


def simulate(F, fps, stride, faults):
    ref = Reference.textbook()
    P = {s: dict(hip=0.0, ankle=0.0, fpa=7.0, z=(0.05 if s == 'R' else -0.05)) for s in 'RL'}
    if faults in ('R', 'L'):
        o = 'L' if faults == 'R' else 'R'
        P[faults].update(hip=6.0, ankle=8.0, fpa=16.0, z=0.0)
        P[o].update(z=(-0.02 if o == 'L' else 0.02))
    n = len(F)
    pts = {k: np.zeros((n, 3)) for k in H26}
    ang = {s: {j: np.zeros(n) for j in ('hip', 'knee', 'ankle')} for s in 'RL'}
    for i, f in enumerate(F):
        t = f / fps
        for s, off, sgn in (('R', 0.0, 1), ('L', 0.5, -1)):
            ph = ((t / stride) + off) % 1.0 * 100
            # faults act only in the phase they describe: less hip extension in late stance (30-60%),
            # less push-off (50-75%). A constant offset would also add flexion/dorsiflexion elsewhere.
            hip = float(np.interp(ph, PH101, ref.mean['hip'])) + P[s]['hip'] * _bump(ph, 45, 15)
            kn = float(np.interp(ph, PH101, ref.mean['knee']))
            df = float(np.interp(ph, PH101, ref.mean['ankle'])) + P[s]['ankle'] * _bump(ph, 63, 12)
            ang[s]['hip'][i], ang[s]['knee'][i], ang[s]['ankle'][i] = hip, kn, df
            th = np.radians(hip)
            knee = np.array([0, PH]) + L1 * np.array([np.sin(th), -np.cos(th)])
            ts = np.radians(hip - kn)
            ds = np.array([np.sin(ts), -np.cos(ts)])
            ank = knee + L2 * ds
            a = np.radians(90 + df)
            fd = np.array([ds[0] * np.cos(a) - ds[1] * np.sin(a), ds[0] * np.sin(a) + ds[1] * np.cos(a)])
            heel, toe = ank - 0.25 * LF * fd, ank + 0.75 * LF * fd
            zh, zf = sgn * 0.09, P[s]['z']
            fp = np.tan(np.radians(P[s]['fpa']))
            pts[s + 'Hip'][i] = [0, PH, zh]
            pts[s + 'Knee'][i] = [knee[0], knee[1], (zh + zf) / 2]
            pts[s + 'Ankle'][i] = [ank[0], ank[1], zf]
            pts[s + 'Heel'][i] = [heel[0], heel[1], zf - sgn * 0.25 * LF * fp * 0]
            pts[s + 'BigToe'][i] = [toe[0], toe[1], zf + sgn * (toe[0] - heel[0]) * fp]
            pts[s + 'SmallToe'][i] = [toe[0] - 0.02, toe[1], zf + sgn * ((toe[0] - heel[0]) * fp + 0.04)]
            pts[s + 'Shoulder'][i] = [0.02, 1.45, sgn * 0.18]
            pts[s + 'Elbow'][i] = [0.02 - 0.1 * np.sin(np.radians(hip)), 1.17, sgn * 0.2]
            pts[s + 'Wrist'][i] = [0.04 - 0.2 * np.sin(np.radians(hip)), 0.92, sgn * 0.2]
            pts[s + 'Eye'][i] = [0.08, 1.70, sgn * 0.03]
            pts[s + 'Ear'][i] = [0.0, 1.68, sgn * 0.07]
        pts['Hip'][i] = [0, PH, 0]
        pts['Neck'][i] = [0.02, 1.48, 0]
        pts['Head'][i] = [0.03, 1.75, 0]
        pts['Nose'][i] = [0.10, 1.66, 0]
    return pts, ang


def proj(pts, cam, W, H):
    sc, base = 600.0, H - 110
    if cam == 'side':      # camera on the right side, forward = image left-to-right
        x = W / 2 + pts[:, 0] * sc
    else:                  # camera behind, participant's right = image right
        x = W / 2 + pts[:, 2] * sc
    y = base - pts[:, 1] * sc
    return np.c_[x, y]


EDGES = [('Neck', 'Hip'), ('LShoulder', 'RShoulder'), ('LHip', 'RHip'), ('Neck', 'Head')] + \
        [(s + a, s + b) for s in 'RL' for a, b in (('Hip', 'Knee'), ('Knee', 'Ankle'), ('Ankle', 'Heel'), ('Heel', 'BigToe'),
                                                    ('Ankle', 'BigToe'), ('Shoulder', 'Elbow'), ('Elbow', 'Wrist'))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--faults', default='R', choices=['R', 'L', 'none'])
    ap.add_argument('--stride', type=float, default=1.1)
    ap.add_argument('--duration', type=float, default=30)
    ap.add_argument('--fps', type=int, default=60)
    ap.add_argument('--side-offset', type=int, default=0)
    ap.add_argument('--rear-offset', type=int, default=37)
    ap.add_argument('--first-frame', type=int, default=12, help='first TRC Frame# (Pose2Sim frame_range trimming)')
    ap.add_argument('--people', type=int, default=1, help='people per raw JSON frame (extras are bystanders)')
    ap.add_argument('--empty-every', type=int, default=0, help='every Nth raw JSON frame has no people')
    ap.add_argument('--mm', action='store_true')
    ap.add_argument('--zup', action='store_true')
    ap.add_argument('--gap', type=int, default=0, help='NaN gap length (frames) in RHeel/RBigToe in the TRC')
    ap.add_argument('--noise', type=float, default=0.003)
    ap.add_argument('--no-mot', action='store_true')
    ap.add_argument('--no-video', action='store_true')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    fps, N, F0 = a.fps, int(a.duration * a.fps), a.first_frame
    offs = {'cam01_side': a.side_offset, 'cam02_rear': a.rear_offset}
    lo = min(0, -max(offs.values())) - 5
    Fall = np.arange(lo, F0 + N + 30)
    pts, ang = simulate(Fall, fps, a.stride, a.faults)
    for k in pts:
        pts[k] = pts[k] + rng.normal(0, a.noise, pts[k].shape)
    rows = (Fall >= F0) & (Fall < F0 + N)
    # ---------------- TRC
    trc = {k: pts[k][rows].copy() for k in TRC_NAMES}
    if a.gap:
        s0 = N // 3
        for k in ('RHeel', 'RBigToe'):
            trc[k][s0:s0 + a.gap] = np.nan
    units = 'm'
    if a.zup:
        for k in trc:   # Y-up (x fwd, y up, z right) -> Z-up (x fwd, y left, z up)
            x, y, z = trc[k].T
            trc[k] = np.c_[x, -z, y]
    if a.mm:
        for k in trc:
            trc[k] = trc[k] * 1000
        units = 'mm' if not a.zup else 'm'   # Z-up + mm case: header says m on purpose (tests the data-based check)
    stem = f'synthetic_{F0}-{F0 + N - 1}'
    (out / 'pose-3d').mkdir(exist_ok=True)
    with open(out / 'pose-3d' / f'{stem}_filt_butterworth.trc', 'w') as f:
        f.write(f'PathFileType\t4\t(X/Y/Z)\t{stem}.trc\n')
        f.write('DataRate\tCameraRate\tNumFrames\tNumMarkers\tUnits\tOrigDataRate\tOrigDataStartFrame\tOrigNumFrames\n')
        f.write(f'{fps}\t{fps}\t{N}\t{len(TRC_NAMES)}\t{units}\t{fps}\t{F0}\t{N}\n')
        f.write('Frame#\tTime\t' + '\t\t\t'.join(TRC_NAMES) + '\t\t\t\n')
        f.write('\t\t' + '\t'.join(f'X{i + 1}\tY{i + 1}\tZ{i + 1}' for i in range(len(TRC_NAMES))) + '\t\n')
        for i, Fr in enumerate(Fall[rows]):
            f.write(f'{Fr}\t{Fr / fps:.6f}\t' + '\t'.join('nan' if np.isnan(v) else f'{v:.6f}' for k in TRC_NAMES for v in trc[k][i]) + '\n')
    # ---------------- MOT
    if not a.no_mot:
        (out / 'kinematics').mkdir(exist_ok=True)
        cols = ['time', 'pelvis_tilt', 'pelvis_list', 'pelvis_rotation', 'pelvis_tx', 'pelvis_ty', 'pelvis_tz',
                'hip_flexion_r', 'hip_adduction_r', 'hip_rotation_r', 'knee_angle_r', 'ankle_angle_r', 'subtalar_angle_r', 'mtp_angle_r',
                'hip_flexion_l', 'hip_adduction_l', 'hip_rotation_l', 'knee_angle_l', 'ankle_angle_l', 'subtalar_angle_l', 'mtp_angle_l']
        with open(out / 'kinematics' / f'{stem}_LSTM.mot', 'w') as f:
            f.write(f'Coordinates\nversion=1\nnRows={N}\nnColumns={len(cols)}\ninDegrees=yes\n\nUnits are S.I. units (second, meters, Newtons, ...)\n'
                    'If the header above contains a line with \'inDegrees\', this indicates whether rotational values are in degrees (yes) or radians (no).\n\nendheader\n')
            f.write('\t'.join(cols) + '\n')
            idx = np.where(rows)[0]
            for i in idx:
                r = {c: 0.0 for c in cols}
                r['time'] = Fall[i] / fps
                r['pelvis_ty'] = PH
                for s, suf in (('R', '_r'), ('L', '_l')):
                    r['hip_flexion' + suf] = ang[s]['hip'][i]
                    r['knee_angle' + suf] = ang[s]['knee'][i]
                    r['ankle_angle' + suf] = ang[s]['ankle'][i]
                f.write('\t'.join(f'{r[c]:.6f}' for c in cols) + '\n')
    # ---------------- videos and JSON
    W, H = 540, 960
    for cam, off in offs.items():
        kind = 'side' if 'side' in cam else 'rear'
        jdirs = {d: out / d / f'{cam}_json' for d in ('pose', 'pose-sync', 'pose-associated')}
        for d in jdirs.values():
            d.mkdir(parents=True, exist_ok=True)
        if not a.no_video:
            (out / 'videos').mkdir(exist_ok=True)
            vw = cv2.VideoWriter(str(out / 'videos' / f'{cam}.mp4'), cv2.VideoWriter_fourcc(*'mp4v'), fps, (W, H))
        # video frame v shows world (synced) frame F = v - off
        for v in range(0, F0 + N + 20 + off):
            F = v - off
            k = np.searchsorted(Fall, F)
            if k >= len(Fall) or Fall[k] != F:
                continue
            P2 = {n: proj(pts[n][k:k + 1], kind, W, H)[0] for n in H26}
            if not a.no_video:
                img = np.full((H, W, 3), 235, np.uint8)
                cv2.putText(img, f'{cam} video frame {v}', (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (90, 90, 90), 2)
                for p, q in EDGES:
                    cv2.line(img, tuple(int(c) for c in P2[p]), tuple(int(c) for c in P2[q]), (120, 120, 120), 9)
                vw.write(img)
            me = {'person_id': [-1], 'pose_keypoints_2d': [float(c) for n in H26 for c in (*P2[n], 0.9)]}
            people = [me]
            for e in range(a.people - 1):     # bystanders, offset sideways, slightly lower confidence
                dx = (e + 1) * 170 * (-1) ** e
                people.append({'person_id': [-1], 'pose_keypoints_2d': [float(c) for n in H26 for c in (P2[n][0] + dx, P2[n][1] + 20, 0.85)]})
            if a.people > 1:
                rng.shuffle(people)
            if a.empty_every and v % a.empty_every == 0:
                people = []
            raw = json.dumps({'version': 1.3, 'people': people})
            (jdirs['pose'] / f'{cam}_{v:06d}.json').write_text(raw)
            if F > 0:   # Pose2Sim drops non-positive synced numbers
                (jdirs['pose-sync'] / f'{cam}_{F:06d}.json').write_text(raw)
                assoc = {'version': 1.3, 'people': [me] if people else [{}]}
                (jdirs['pose-associated'] / f'{cam}_{F:06d}.json').write_text(json.dumps(assoc))
        if not a.no_video:
            vw.release()
    (out / 'gaitkit.toml').write_text(f'operated_side = "{a.faults if a.faults in "RL" else "R"}"\nside_cam = "cam01"\nrear_cam = "cam02"\n'
                                      'board = "letter"\nspeed = "synthetic"\nfootwear = "synthetic"\n')
    print(f'wrote {out} (faults={a.faults}, stride={a.stride}s, TRC frames {F0}..{F0 + N - 1}, offsets {offs})')


if __name__ == '__main__':
    main()
