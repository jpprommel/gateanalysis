"""Track the four Sharpie marks through a set (forward and backward from the init frame).
Prediction: pyramidal Lucas-Kanade flow of a 5x5 patch grid around each mark (median, forward-backward checked).
Correction: snap to the darkness-weighted centre of the mark (black-hat filter) within a small window, so the track cannot drift.
usage: toe_track.py <sync_dir> <results.json> <out_dir> [set ...]"""
import sys, json, pickle, numpy as np, cv2
from toe_init import INIT, NAMES
sync, resf, out = sys.argv[1:4]; only = sys.argv[4:]
S = json.load(open(resf))['segments']
LK = dict(winSize=(21, 21), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
KB = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
def snap(g, p, r=9):
    x, y = int(round(p[0])), int(round(p[1])); h, w = g.shape
    x0, y0, x1, y1 = max(0, x-r-8), max(0, y-r-8), min(w, x+r+9), min(h, y+r+9)
    bh = cv2.morphologyEx(g[y0:y1, x0:x1], cv2.MORPH_BLACKHAT, KB).astype(np.float32)
    cy, cx = y-y0, x-x0; bh = bh[max(0, cy-r):cy+r+1, max(0, cx-r):cx+r+1]
    oy, ox = y0+max(0, cy-r), x0+max(0, cx-r)
    thr = max(12.0, np.percentile(bh, 92)); m = np.clip(bh-thr, 0, None)
    if m.sum() < 30: return p, 0.0                                   # mark not visible enough: keep the flow prediction
    ys, xs = np.mgrid[0:bh.shape[0], 0:bh.shape[1]]
    return np.array([ox+(xs*m).sum()/m.sum(), oy+(ys*m).sum()/m.sum()]), float(m.max())
def grid(p, s=6): return np.array([[p[0]+dx, p[1]+dy] for dx in (-2*s, -s, 0, s, 2*s) for dy in (-2*s, -s, 0, s, 2*s)], np.float32)
def run(frames_iter, gray0, pts0):
    prev = gray0; P = [np.array(p, float) for p in pts0]; res = []
    for f, g in frames_iter:
        new = []; q = []
        for k, p in enumerate(P):
            G = grid(p).reshape(-1, 1, 2); n1, st1, _ = cv2.calcOpticalFlowPyrLK(prev, g, G, None, **LK)
            b1, st2, _ = cv2.calcOpticalFlowPyrLK(g, prev, n1, None, **LK)
            ok = (st1.ravel() == 1) & (st2.ravel() == 1) & (np.linalg.norm((b1-G).reshape(-1, 2), axis=1) < 1.0)
            d = np.median((n1-G).reshape(-1, 2)[ok], 0) if ok.sum() >= 5 else np.zeros(2)
            r, jmp = (4, 3) if k == 3 else (9, 6)                # big-toe mark sits just above the dark toe/floor crease
            s_, c = snap(g, p+d, r)
            if np.linalg.norm(s_-(p+d)) > jmp: s_ = p+d; c = 0.0           # snapped onto something else: trust the flow
            new.append(s_); q.append(c)
        P = new; prev = g; res.append((f, [p.copy() for p in P], q))
    return res
def frames(cap, fs):
    for f in fs:
        cap.set(1, f) if f != frames.pos else None; ok, im = cap.read(); frames.pos = f+1
        yield f, cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
for n, (f0, pts) in INIT.items():
    if only and n not in only: continue
    s = S[n]; ta, tb = int((s['reps'][0]['t0']-1.5)*30), int((s['reps'][-1]['t1']+1.5)*30)
    cap = cv2.VideoCapture(f'{sync}/{n[0]}_ipad.mp4'); cap.set(1, f0); ok, im = cap.read(); g0 = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    p0 = [snap(g0, np.array(p, float), 4 if k == 3 else 9)[0] for k, p in enumerate(pts)]
    frames.pos = -1; fw = run(frames(cap, range(f0+1, tb+1)), g0, p0)
    frames.pos = -1; bw = run(frames(cap, range(f0-1, ta-1, -1)), g0, p0)
    allr = sorted([(f0, p0, [1.0]*4)] + fw + bw, key=lambda t: t[0])
    F = np.array([t[0] for t in allr]); XY = np.array([[p for p in t[1]] for t in allr]); C = np.array([t[2] for t in allr])
    pickle.dump(dict(frames=F, xy=XY, conf=C, names=NAMES), open(f'{out}/{n}_marks.pkl', 'wb'))
    print(n, len(F), 'frames, snapped share per mark', np.round((C > 0).mean(0), 2), flush=True)
