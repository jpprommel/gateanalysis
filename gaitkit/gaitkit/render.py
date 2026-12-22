"""Overlay videos.

Side camera: your video with dots and lines (the operated leg turns red where it is more than a threshold
off the chosen reference) + a side panel drawing your operated leg (dark) with two ghosts at the same point
in the stride: the approximate textbook reference (green) and your other leg, mirrored (blue).
Rear camera: dots and lines plus live foot angle per foot.

Frame alignment (Pose2Sim): the TRC 'Frame#' column holds the synchronized frame number F. The JSON files in
pose-sync/ and pose-associated/ are named with F. The original video frame of a camera is F + offset, where
offset is that camera's sync offset (0 for the reference camera). See pose2sim_project.camera_offset().
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import cv2
import numpy as np

from gaitkit.reference import PH101
from gaitkit.video import H264Writer

H26 = {'Nose': 0, 'LShoulder': 5, 'RShoulder': 6, 'LHip': 11, 'RHip': 12, 'LKnee': 13, 'RKnee': 14,
       'LAnkle': 15, 'RAnkle': 16, 'Neck': 18, 'Hip': 19, 'LBigToe': 20, 'RBigToe': 21, 'LSmallToe': 22,
       'RSmallToe': 23, 'LHeel': 24, 'RHeel': 25}
LEG_EDGES = {s: [(s + 'Hip', s + 'Knee', 'hip'), (s + 'Knee', s + 'Ankle', 'knee'), (s + 'Ankle', s + 'Heel', 'ankle'),
                 (s + 'Heel', s + 'BigToe', 'ankle'), (s + 'Ankle', s + 'BigToe', 'ankle')] for s in 'RL'}
TRUNK_EDGES = [('Neck', 'Hip'), ('LShoulder', 'RShoulder'), ('LHip', 'RHip'), ('Neck', 'Nose')]
# Same side-to-side tolerances the report uses to flag a finding (recommend.TOL[...]['side']), so a finding in the
# report shows up as red in the video at the point of the stride where it happens.
THRESH = {'hip': 5.0, 'knee': 7.0, 'ankle': 5.0}
BGR = dict(ok=(70, 170, 70), bad=(40, 40, 225), other=(200, 140, 60), trunk=(200, 200, 200), ghost=(90, 200, 90),
           self=(220, 150, 40), you=(60, 60, 60), text=(40, 40, 40))



def _label(img, txt, org, scale):
    """White text on a solid dark box (outlined text smears after video compression)."""
    (w, h), base = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    x, y = org
    cv2.rectangle(img, (x - 6, y - h - 8), (x + w + 6, y + base + 4), (40, 40, 40), -1)
    cv2.putText(img, txt, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 1, cv2.LINE_AA)

def json_index(json_dir):
    idx = {}
    for p in Path(json_dir).glob('*.json'):
        nums = re.findall(r'\d+', p.stem)
        if nums:
            idx[int(nums[-1])] = p
    if not idx:
        raise FileNotFoundError(f'No pose JSON files in {json_dir}')
    return idx


class PersonPicker:
    """Choose the participant in a JSON frame: first non-empty person in pose-associated files; otherwise the
    person whose hips are closest to the previous pick (ties and first frame: highest lower-body confidence
    times body height). Returns None when nobody usable is in the frame."""

    def __init__(self):
        self.prev = None

    def pick(self, people):
        cands = []
        for p in people or []:
            kp = p.get('pose_keypoints_2d') if isinstance(p, dict) else None
            if not kp or len(kp) < 26 * 3:
                continue
            a = np.asarray(kp, float).reshape(-1, 3)
            legs = [H26[k] for k in ('RHip', 'LHip', 'RKnee', 'LKnee', 'RAnkle', 'LAnkle')]
            conf = float(np.mean(a[legs, 2]))
            if conf < 0.2:
                continue
            hipmid = a[[11, 12], :2].mean(0)
            height = float(np.ptp(a[a[:, 2] > 0.2, 1])) if (a[:, 2] > 0.2).sum() > 2 else 0.0
            cands.append((a, conf, hipmid, height))
        if not cands:
            return None
        if self.prev is None or len(cands) == 1:
            best = max(cands, key=lambda c: c[1] * (1 + c[3]))
        else:
            best = min(cands, key=lambda c: np.linalg.norm(c[2] - self.prev) - 50 * c[1])
        self.prev = best[2]
        return best[0]


def _pt(p):
    return int(round(p[0])), int(round(p[1]))


def _flagged(res, side, joint, i, mode, op):
    if side != op:
        return False
    key = ('devself_' if mode == 'self' else 'dev_') + joint
    v = res[side][key][i]
    return bool(np.isfinite(v) and abs(v) > THRESH[joint])


def _leg_chain(h, k, a, seg, origin, S):
    """Planar leg from angles (hip/knee flexion +, ankle dorsiflexion +), screen coords (y down)."""
    def scr(v): return np.array([v[0], -v[1]])
    th = np.radians(h)
    knee = seg['thigh'] * np.array([np.sin(th), -np.cos(th)])
    ts = np.radians(h - k)
    ds = np.array([np.sin(ts), -np.cos(ts)])
    ank = knee + seg['shank'] * ds
    ang = np.radians(90 + a)
    fd = np.array([ds[0] * np.cos(ang) - ds[1] * np.sin(ang), ds[0] * np.sin(ang) + ds[1] * np.cos(ang)])
    L = seg['foot']
    heel, toe = ank - 0.25 * L * fd, ank + 0.75 * L * fd
    return [origin + S * scr(p) for p in (np.zeros(2), knee, ank, heel, toe)]


def _draw_chain(img, pts, col, w):
    hip, knee, ank, heel, toe = pts
    for p, q in ((hip, knee), (knee, ank), (heel, toe)):
        cv2.line(img, _pt(p), _pt(q), col, w, cv2.LINE_AA)


def render(out, video, json_dir, mp4_out, op='R', offset=0, json_numbering='synced', panel=True,
           flag_ref='self', reference=None, title='', max_frames=None, height=720):
    """Write an H.264 overlay video. json_numbering 'synced': JSON number == TRC Frame#;
    'video': JSON number == original video frame (raw pose/ folder)."""
    res, frames = out['res'], np.asarray(out['frames'])
    oth = 'L' if op == 'R' else 'R'
    idx = json_index(json_dir)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FileNotFoundError(f'Cannot open video {video}')
    nvid = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or out['fps']
    W0, H0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    sc = height / H0
    VW = int(round(W0 * sc / 2) * 2)
    PW = 480 if panel else 0
    wr = H264Writer(mp4_out, out['fps'], (VW + PW, height))
    picker = PersonPicker()
    cur = -1
    frame = None
    stats = dict(written=0, no_video=0, no_json=0, no_person=0)
    seg = out['segments'][op]
    for i, F in enumerate(frames):
        if max_frames and stats['written'] >= max_frames:
            break
        v = int(F) + int(offset)
        if v < 0 or (nvid and v >= nvid):
            stats['no_video'] += 1
            continue
        if v != cur:
            if v < cur or v - cur > 120:
                cap.set(cv2.CAP_PROP_POS_FRAMES, v)
                cur = v - 1
            while cur < v:
                ok = cap.grab()
                cur += 1
                if not ok:
                    break
            ok, frame = cap.retrieve()
            if not ok:
                stats['no_video'] += 1
                continue
        img = cv2.resize(frame, (VW, height))
        jn = int(F) if json_numbering == 'synced' else v
        person = None
        if jn in idx:
            try:
                person = picker.pick(json.load(open(idx[jn])).get('people', []))
            except (json.JSONDecodeError, OSError):
                person = None
        else:
            stats['no_json'] += 1
        if person is None and jn in idx:
            stats['no_person'] += 1
        if person is not None:
            P = {n: person[j, :2] * sc for n, j in H26.items()}
            C = {n: person[j, 2] for n, j in H26.items()}
            for p, q in TRUNK_EDGES:
                if C[p] > 0.2 and C[q] > 0.2:
                    cv2.line(img, _pt(P[p]), _pt(P[q]), BGR['trunk'], 2, cv2.LINE_AA)
            for s in 'RL':
                for p, q, j in LEG_EDGES[s]:
                    if C[p] < 0.2 or C[q] < 0.2:
                        continue
                    col = (BGR['bad'] if _flagged(res, s, j, i, flag_ref, op) else BGR['ok']) if s == op else BGR['other']
                    cv2.line(img, _pt(P[p]), _pt(P[q]), col, 3, cv2.LINE_AA)
            for n, p in P.items():
                if C[n] > 0.2:
                    cv2.circle(img, _pt(p), 5, (255, 255, 255), -1, cv2.LINE_AA)
                    cv2.circle(img, _pt(p), 5, (30, 30, 30), 1, cv2.LINE_AA)
        if title:
            _label(img, title, (12, 28), 0.7)
        if not panel:
            fpa = {s: res[s]['fpa_frame'][i] for s in 'RL'}
            txt = f'foot angle (toe-out +)  R {fpa["R"]:.0f}  L {fpa["L"]:.0f}'
            _label(img, txt, (12, height - 20), 0.65)
            wr.write(img)
            stats['written'] += 1
            continue
        pn = np.full((height, PW, 3), 248, np.uint8)
        ph = res[op]['phase'][i]
        put = lambda t, y, s=0.55, w=1, x=18: cv2.putText(pn, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, s, BGR['text'], w, cv2.LINE_AA)
        put(f'Operated leg ({op}), side view', 34, 0.62, 2)
        ys = 62
        for col, w, lab in ((BGR['you'], 4, 'you'), (BGR['ghost'], 10, 'approx. textbook reference'),
                            (BGR['self'], 3, 'your other leg, mirrored'), (BGR['bad'], 4, 'off vs your other leg' if flag_ref == 'self' else 'off the textbook reference')):
            cv2.line(pn, (18, ys - 5), (52, ys - 5), col, w, cv2.LINE_AA)
            put(lab, ys, x=64)
            ys += 26
        ground = height - 70
        cv2.line(pn, (20, ground), (PW - 20, ground), (170, 170, 170), 2)
        if np.isfinite(ph):
            S = (ground - 300) / (seg['thigh'] + seg['shank'] + 0.05)
            origin = np.array([PW / 2 - 20, 300.0])
            ref_vals = [reference.at(j, ph) for j in ('hip', 'knee', 'ankle')]
            self_vals = [float(np.interp(ph, PH101, res[oth]['cyc'][j].mean(0))) for j in ('hip', 'knee', 'ankle')]
            mine = [res[op]['ang_' + j][i] for j in ('hip', 'knee', 'ankle')]
            _draw_chain(pn, _leg_chain(*ref_vals, seg, origin, S), BGR['ghost'], 12)
            _draw_chain(pn, _leg_chain(*self_vals, seg, origin, S), BGR['self'], 3)
            pts = _leg_chain(*mine, seg, origin, S)
            hip, knee, ank, heel, toe = pts
            for (p, q), j in (((hip, knee), 'hip'), ((knee, ank), 'knee'), ((heel, toe), 'ankle')):
                bad = _flagged(res, op, j, i, flag_ref, op)
                cv2.line(pn, _pt(p), _pt(q), BGR['bad'] if bad else BGR['you'], 4, cv2.LINE_AA)
            cv2.circle(pn, _pt(hip), 6, BGR['you'], -1, cv2.LINE_AA)
            put(f'{ph:3.0f}% of stride', height - 38)
            y = 190
            for j, lab in (('hip', 'hip'), ('knee', 'knee'), ('ankle', 'ankle')):
                d = res[op][('devself_' if flag_ref == 'self' else 'dev_') + j][i]
                put(f'{lab:6s} {mine[("hip", "knee", "ankle").index(j)]:5.0f} deg   ({d:+.0f} vs {"other leg" if flag_ref == "self" else "reference"})', y, 0.5)
                y += 22
        else:
            put('(between counted strides)', height - 38)
        wr.write(np.hstack([img, pn]))
        stats['written'] += 1
    wr.close()
    cap.release()
    return stats
