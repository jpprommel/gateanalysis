"""Overlay videos: both synced cameras side by side with the measured lines drawn on, plus a live heel-height trace.
usage: render.py <series_dir> <res_dir> <sync_dir> <out_dir> [segment ...]"""
import sys, os, json, pickle, subprocess, numpy as np, cv2
sd, rd, sync, out = sys.argv[1:5]; only = sys.argv[5:]; os.makedirs(out, exist_ok=True)
res = json.load(open(f'{rd}/results.json')); curves = pickle.load(open(f'{rd}/curves.pkl', 'rb')); S = res['segments']
from analyze_cfg import AN
from segments import FOCUS
REF = 'L' if FOCUS == 'R' else 'R'; REFNAME = {'L': 'left', 'R': 'right'}[REF]
PW, PH, STRIP = 720, 1280, 200
G, R_, Y, W, B, K = (90, 200, 90), (50, 50, 235), (0, 215, 255), (255, 255, 255), (235, 170, 60), (40, 40, 40)
NORM_CM = 9.5
def label(img, txt, org, scale=0.8, col=W, bg=K):
    (w, h), base = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, scale, 2); x, y = org
    cv2.rectangle(img, (x-6, y-h-8), (x+w+6, y+base+4), bg, -1); cv2.putText(img, txt, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, col, 2, cv2.LINE_AA)
def dashed(img, p, q, col, th=2, dash=14):
    p, q = np.array(p, float), np.array(q, float); n = max(1, int(np.linalg.norm(q-p)/dash))
    for i in range(0, n, 2): cv2.line(img, tuple(np.int32(p+(q-p)*i/n)), tuple(np.int32(p+(q-p)*min(i+1, n)/n)), col, th, cv2.LINE_AA)
def window(crop):
    x0, y0, x1, y1 = crop; h = max((y1-y0)*1.12, (x1-x0)*1.08*16/9); h = min(h, 1920); w = h*9/16
    cx, cy = (x0+x1)/2, (y0+y1)/2; wx0 = min(max(0, cx-w/2), 1080-w); wy0 = min(max(0, cy-h/2+0.02*h), 1920-h)
    return wx0, wy0, w, h
class Panel:
    def __init__(self, vid, win): self.cap = cv2.VideoCapture(vid); self.win = win; self.pos = -1
    def get(self, f):
        if self.pos != f: self.cap.set(1, int(f))
        ok, im = self.cap.read(); self.pos = f+1; x, y, w, h = self.win
        return cv2.resize(im[int(y):int(y+h), int(x):int(x+w)], (PW, PH), interpolation=cv2.INTER_AREA)
    def pt(self, x, y): wx, wy, w, h = self.win; return int((x-wx)*PW/w), int((y-wy)*PH/h)

def ref_height(name):
    """median peak heel height of the reference foot (the one not being examined) in the same session, side camera"""
    v = [S[n]['summary']['height_cm']['med'] for n in S if S[n]['session'] == name[0] and S[n]['stance'] == REF and 'height_cm' in S[n]['summary']]
    if not v: v = [S[n]['summary']['height_cm']['med'] for n in S if S[n]['stance'] == REF and 'height_cm' in S[n]['summary']]
    return float(np.median(v))

for name, kind, st, rk, sk, win, sees in AN:
    if only and name not in only: continue
    c = curves[name]; s = S[name]; ses = name[0]
    if not s['reps']: continue
    ta, tb = max(c['t'][0], s['reps'][0]['t0']-1.5), min(c['t'][-1], s['reps'][-1]['t1']+1.5); fr = np.arange(int(ta*30), int(tb*30))
    Rr = pickle.load(open(f'{sd}/{rk}.pkl', 'rb')) if rk else None; Ss = pickle.load(open(f'{sd}/{sk}.pkl', 'rb')) if sk else None
    panels = []   # (Panel, kind)
    if Rr: panels.append((Panel(f'{sync}/{ses}_{rk.split("_")[1]}.mp4', window(Rr['crop'])), 'rear'))
    if Ss: panels.append((Panel(f'{sync}/{ses}_{sk.split("_")[1]}.mp4', window(Ss['crop'])), 'side'))
    if len(panels) == 1:
        other = 'iphone' if (rk or sk).endswith('ipad') else 'ipad'
        panels.append((Panel(f'{sync}/{ses}_{other}.mp4', (0, 0, 1080, 1920)), 'raw'))
    ip = lambda F, a: np.interp(fr, F, a)
    if Rr:
        rl = {}
        for l, d in Rr['legs'].items():
            leg = st if l == 'S' else l
            if kind == 'single' and win is not None: leg = st
            rl[leg] = {k: ip(Rr['frames'], d[k]) for k in ('xn','yn','topx','topy','xh','yh','yb')}
            cr = c['rear'][leg]; tt = c['t']*30
            rl[leg]['heel'] = np.interp(fr, tt, cr['heel']); rl[leg]['ml'] = np.interp(fr, tt, cr['ml_mm']); rl[leg]['rise'] = np.interp(fr, tt, cr['heel_est_cm'])
    if Ss:
        so = {k: ip(Ss['frames'], Ss['s'][k]) for k in ('yb','xt','xh','yh_bot','xp','xn','yn','topx','topy')}
        so['h'] = np.interp(fr, c['t']*30, c['h']); so['pitch'] = np.interp(fr, c['t']*30, c['pitch']); cm = c['cm_side']
    ref = ref_height(name); tsig = c['t']; sig = c['sig']
    rep_of = np.full(len(fr), -1); top_of = np.zeros(len(fr), bool)
    for j, rp in enumerate(s['reps']):
        m = (fr/30 >= rp['t0']) & (fr/30 <= rp['t1']); rep_of[m] = j
    Wd, Ht = PW*2, PH+STRIP
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{Wd}x{Ht}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                           '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', f'{out}/{name}_overlay.mp4'], stdin=subprocess.PIPE)
    legtxt = {'R': 'right', 'L': 'left'}
    title = f"{name}: " + ('both feet' if kind == 'two' else f'single leg, {legtxt[st]}')
    heights = [rp.get('height_cm', rp.get('height_est_cm', np.nan)) for rp in s['reps']]
    for i, f in enumerate(fr):
        canvas = np.full((Ht, Wd, 3), 30, np.uint8)
        for pi, (P, pk) in enumerate(panels):
            im = P.get(f); pt = P.pt
            if pk == 'rear':
                for leg, d in rl.items():
                    n_ = pt(d['xn'][i], d['yn'][i]); top = pt(d['topx'][i], d['topy'][i]); hl = pt(d['xh'][i], d['yh'][i])
                    # neutral reference: the shank line continued down through the heel (dashed green)
                    v = np.array(n_, float)-np.array(top, float); v /= (np.linalg.norm(v)+1e-9); L = np.linalg.norm(np.array(hl)-np.array(n_))
                    dashed(im, n_, tuple(np.int32(np.array(n_)+v*L*1.25)), G, 2)
                    cv2.line(im, top, n_, B, 4, cv2.LINE_AA)
                    bad = d['heel'][i] < -5.0; cv2.line(im, n_, hl, R_ if bad else G, 5, cv2.LINE_AA)
                    wob = abs(d['ml'][i]) > 5.0; cv2.circle(im, n_, 10, R_ if wob else Y, -1, cv2.LINE_AA)
                    tx = max(8, min(PW-300, n_[0]-150)); ty = max(170, top[1]-20) if kind == 'single' else max(170, top[1]-20)
                    label(im, f"{leg} heel {'tilts in' if d['heel'][i] >= 0 else 'tilts out'} {abs(d['heel'][i]):.0f} deg", (tx, ty), 0.7, W, (40, 40, 200) if bad else K)
                    if wob: label(im, 'wobble', (n_[0]+16, n_[1]+8), 0.7, W, (40, 40, 200))
                    if kind == 'two': label(im, f"{leg} rise ~{max(0, d['rise'][i]):.1f} cm", (tx, ty-40), 0.7)
                label(im, 'REAR  (blue: shin line, dashed: neutral heel line)', (12, 40), 0.62)
            elif pk == 'side':
                yb = so['yb'][i]; fl0, fl1 = pt(0, yb), pt(1080, yb); cv2.line(im, (0, fl0[1]), (PW, fl0[1]), W, 1, cv2.LINE_AA)
                hb = pt(so['xh'][i], so['yh_bot'][i]); pv = pt(so['xp'][i], yb); toe = pt(so['xt'][i], yb)
                for cmv, col, txt in ((ref, G, f'{REFNAME} foot {ref:.1f} cm'), (NORM_CM, (200, 200, 200), f'typical max ~{NORM_CM:.1f} cm')):
                    yy = pt(0, yb-cmv/cm)[1]; x_a, x_b = sorted((hb[0]+(-140 if toe[0] > hb[0] else 140), hb[0]+(60 if toe[0] > hb[0] else -60)))
                    dashed(im, (max(0, x_a), yy), (min(PW, x_b), yy), col, 2); label(im, txt, (max(6, min(PW-330, x_a)), yy-10), 0.6, col)
                j = rep_of[i]; low = j >= 0 and kind == 'single' and st == FOCUS and heights[j] < 0.9*ref
                colh = R_ if (low and so['h'][i] > 0.6*heights[j]) else Y
                cv2.line(im, hb, (hb[0], fl0[1]), colh, 5, cv2.LINE_AA); cv2.circle(im, hb, 9, colh, -1, cv2.LINE_AA)
                if so['h'][i] > 0.8: cv2.line(im, hb, pv, B, 3, cv2.LINE_AA)
                cv2.circle(im, pv, 8, B, -1, cv2.LINE_AA); cv2.circle(im, toe, 7, W, -1, cv2.LINE_AA)
                cv2.line(im, pt(so['xn'][i], so['yn'][i]), pt(so['topx'][i], so['topy'][i]), B, 4, cv2.LINE_AA)
                label(im, f"heel {max(0, so['h'][i]):.1f} cm   foot angle {so['pitch'][i]:.0f} deg", (12, 84), 0.75, W, (40, 40, 200) if colh == R_ else K)
                label(im, 'SIDE  ' + (f'({sees})' if sees else ''), (12, 40), 0.62)
            else: label(im, 'second camera (not measured)', (12, 40), 0.62)
            canvas[:PH, pi*PW:(pi+1)*PW] = im
        # strip: heel-height trace
        x0s, x1s, y0s, y1s = 70, Wd-20, PH+34, PH+STRIP-18; ymax = max(NORM_CM+0.5, np.nanmax(sig)+0.5)
        X = lambda t: int(x0s+(t-ta)/(tb-ta)*(x1s-x0s)); Yv = lambda v: int(y1s-(max(0, v)/ymax)*(y1s-y0s))
        for cmv, col in ((ref, G), (NORM_CM, (160, 160, 160))): dashed(canvas, (x0s, Yv(cmv)), (x1s, Yv(cmv)), col, 1, 10)
        m = (tsig >= ta) & (tsig <= tb); pts = np.array([[X(t), Yv(v)] for t, v in zip(tsig[m], sig[m])], np.int32)
        cv2.polylines(canvas, [pts], False, Y, 2, cv2.LINE_AA)
        for j, rp in enumerate(s['reps']):
            lowj = kind == 'single' and st == FOCUS and heights[j] < 0.9*ref
            col = (150, 150, 150) if rp.get('outlier') else (R_ if lowj else G)
            cv2.circle(canvas, (X(rp['tp']), Yv(np.interp(rp['tp'], tsig, sig))), 6, col, -1, cv2.LINE_AA)
            if rp.get('outlier'): cv2.putText(canvas, 'excluded', (X(rp['tp'])-30, y0s-8), 0, 0.45, (150,150,150), 1, cv2.LINE_AA)
        cv2.line(canvas, (X(f/30), y0s-6), (X(f/30), y1s), W, 1)
        cv2.putText(canvas, f'{title}   |   heel height (cm) per rep   |   rep {max(0, rep_of[i])+1}/{len(s["reps"])}', (x0s, PH+22), cv2.FONT_HERSHEY_SIMPLEX, 0.62, W, 1, cv2.LINE_AA)
        cv2.putText(canvas, f'{ymax:.0f}', (20, y0s+6), 0, 0.5, W, 1); cv2.putText(canvas, '0', (40, y1s), 0, 0.5, W, 1)
        ff.stdin.write(canvas.tobytes())
    ff.stdin.close(); ff.wait(); print('done', name, len(fr), flush=True)
