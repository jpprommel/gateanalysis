"""Big-toe overlay videos: zoomed inner side of the foot with the tracked marks, toe-bend angle drawn at the toe joint,
and a live plot of toe bend against heel height next to the other foot's curve (the reference).
usage: toe_render.py <res_dir> <sync_dir> <out_dir> [set ...]"""
import sys, os, json, pickle, subprocess, numpy as np, cv2
from toe_init import INIT, FOOT
from segments import FOCUS
REF = 'L' if FOCUS == 'R' else 'R'; REFNAME = {'L': 'left', 'R': 'right'}[REF]; REFSETS = [n for n in INIT if FOOT[n] == REF]
rd, sync, out = sys.argv[1:4]; only = sys.argv[4:]; os.makedirs(out, exist_ok=True)
T = json.load(open(f'{rd}/toe_results.json')); CV = pickle.load(open(f'{rd}/toe_curves.pkl', 'rb'))
H = np.arange(1, 8); REF = np.array([[T[n]['bend_by_heel_cm'].get(str(h), np.nan) for h in H] for n in REFSETS])
ref_lo, ref_hi = np.nanmin(REF, 0), np.nanmax(REF, 0); ref_mid = np.nanmean(REF, 0)
VW, PW, HT = 900, 540, 900
W, K, G, R_, Y, B, GR = (255, 255, 255), (40, 40, 40), (90, 200, 90), (50, 50, 235), (0, 215, 255), (235, 170, 60), (150, 150, 150)
def label(img, txt, org, sc=0.75, col=W, bg=K):
    (w, h), b = cv2.getTextSize(txt, 0, sc, 2); x, y = org; cv2.rectangle(img, (x-6, y-h-8), (x+w+6, y+b+4), bg, -1); cv2.putText(img, txt, (x, y), 0, sc, col, 2, cv2.LINE_AA)
for n in INIT:
    if only and n not in only: continue
    c = CV[n]; F, xy, bend, h = c['F'], c['xy'], c['bend'], c['h']
    A = xy.reshape(-1, 2); cx, cy = A[:, 0].mean(), A[:, 1].mean(); side = max(np.ptp(A[:, 0]), np.ptp(A[:, 1]))*1.35
    x0, y0 = int(cx-side/2), int(cy-side*0.55); sc = VW/side
    cap = cv2.VideoCapture(f'{sync}/{n[0]}_ipad.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{VW+PW}x{HT}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                           '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', f'{out}/{n}_bigtoe.mp4'], stdin=subprocess.PIPE)
    foot = 'right' if FOOT[n] == 'R' else 'left'
    # plot frame
    px0, px1, py0, py1 = VW+70, VW+PW-30, 140, 700; hx = lambda v: int(px0+(v/8)*(px1-px0)); by = lambda v: int(py1-(v/35)*(py1-py0))
    base = np.full((HT, PW, 3), 30, np.uint8); base_full = np.zeros((HT, VW+PW, 3), np.uint8); base_full[:, VW:] = base
    for v in range(0, 36, 5):
        cv2.line(base_full, (px0, by(v)), (px1, by(v)), (60, 60, 60), 1); cv2.putText(base_full, f'{v}', (px0-40, by(v)+5), 0, 0.5, W, 1)
    for v in range(0, 9): cv2.putText(base_full, f'{v}', (hx(v)-5, py1+22), 0, 0.5, W, 1)
    poly = np.array([[hx(a), by(b)] for a, b in zip(H, ref_hi)]+[[hx(a), by(b)] for a, b in zip(H[::-1], ref_lo[::-1])], np.int32)
    ov = base_full.copy(); cv2.fillPoly(ov, [poly], (60, 110, 60)); base_full = cv2.addWeighted(ov, 0.6, base_full, 0.4, 0)
    cv2.polylines(base_full, [np.array([[hx(a), by(b)] for a, b in zip(H, ref_mid)], np.int32)], False, G, 2, cv2.LINE_AA)
    cv2.putText(base_full, 'heel height (cm)', (px0+150, py1+50), 0, 0.6, W, 1, cv2.LINE_AA)
    cv2.putText(base_full, 'big-toe bend (deg)', (VW+10, py0-20), 0, 0.6, W, 1, cv2.LINE_AA)
    cv2.putText(base_full, f'green band: {REFNAME} foot ({", ".join(REFSETS)})', (VW+20, 60), 0, 0.6, G, 1, cv2.LINE_AA)
    cv2.putText(base_full, f'yellow: this set ({foot})', (VW+20, 90), 0, 0.6, Y, 1, cv2.LINE_AA)
    cv2.putText(base_full, 'Grey line: 35-40 deg, minimum the toe joint', (VW+20, 770), 0, 0.5, GR, 1, cv2.LINE_AA)
    cv2.putText(base_full, 'should allow (passive test; 70-90 is typical)', (VW+20, 792), 0, 0.5, GR, 1, cv2.LINE_AA)
    cv2.putText(base_full, 'A calf raise only uses part of the range.', (VW+20, 830), 0, 0.5, GR, 1, cv2.LINE_AA)
    cv2.line(base_full, (px0, by(35)), (px1, by(35)), GR, 1, cv2.LINE_AA)
    S_ = json.load(open(f'{rd}/results.json'))['segments'][n]; inrep = np.zeros(len(F), bool)
    for r_ in S_['reps']:
        if not r_['outlier']: inrep |= (F/30 >= r_['t0']) & (F/30 <= r_['t1'])
    ref_all = np.interp(h, H, ref_mid, left=0); raw = (h > 3) & (bend-ref_all < -4) & (FOOT[n] == FOCUS) & inrep
    BAD = np.convolve(raw.astype(float), np.ones(10)/10, mode='same') >= 0.95          # sustained for about a third of a second
    BAD = np.convolve(BAD.astype(float), np.ones(10), mode='same') > 0                 # show the whole stretch
    trail = []; pos = -1
    for i, f in enumerate(F):
        if pos != f: cap.set(1, int(f))
        ok, im = cap.read(); pos = f+1
        if not ok: break
        pad = cv2.copyMakeBorder(im, 600, 600, 600, 600, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        crop = pad[y0+600:y0+600+int(side), x0+600:x0+600+int(side)]; crop = cv2.resize(crop, (VW, VW))
        P = [((p[0]-x0)*sc, (p[1]-y0)*sc) for p in xy[i]]; P = [tuple(np.int32(p)) for p in P]
        ref_now = np.interp(h[i], H, ref_mid, left=0); dev = bend[i]-ref_now
        bad = bool(BAD[i])
        cv2.line(crop, P[1], P[2], B, 4, cv2.LINE_AA); cv2.line(crop, P[2], P[3], R_ if bad else G, 5, cv2.LINE_AA); cv2.line(crop, P[0], P[1], (200, 200, 200), 2, cv2.LINE_AA)
        # continuation of the metatarsal line (dashed): where the big toe would point with no bend
        v = np.array(P[2], float)-np.array(P[1], float); v /= np.linalg.norm(v)+1e-9; L = np.linalg.norm(np.array(P[3], float)-np.array(P[2], float))
        for k in range(0, 10, 2):
            a = np.array(P[2])+v*L*k/10; b2 = np.array(P[2])+v*L*(k+1)/10; cv2.line(crop, tuple(np.int32(a)), tuple(np.int32(b2)), W, 2, cv2.LINE_AA)
        for k, col in enumerate([(255, 0, 255), B, Y, G]): cv2.circle(crop, P[k], 9, col, -1, cv2.LINE_AA); cv2.circle(crop, P[k], 9, K, 1, cv2.LINE_AA)
        label(crop, f'{n}: {foot} foot, inner side', (14, 36), 0.8)
        label(crop, f'big-toe bend {max(0, bend[i]):4.1f} deg   heel {max(0, h[i]):.1f} cm', (14, 80), 0.8, W, (40, 40, 200) if bad else K)
        if FOOT[n] == FOCUS and h[i] > 2: label(crop, f'{REFNAME} foot at this height: {ref_now:.0f} deg', (14, 122), 0.7, G)
        label(crop, 'marks: ankle bone, navicular, big-toe joint, big toe', (14, VW-20), 0.6)
        frame = base_full.copy(); frame[:, :VW] = crop
        trail.append((hx(max(0, h[i])), by(max(0, bend[i])))); trail = trail[-90:]
        if len(trail) > 1: cv2.polylines(frame, [np.array(trail, np.int32)], False, Y, 2, cv2.LINE_AA)
        cv2.circle(frame, trail[-1], 8, R_ if bad else Y, -1, cv2.LINE_AA)
        ff.stdin.write(frame.tobytes())
    ff.stdin.close(); ff.wait(); print('done', n, len(F), flush=True)
