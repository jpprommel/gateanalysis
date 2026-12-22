"""Rep detection and per-rep metrics from the cached series. Writes results.json and curves.pkl."""
import sys, json, pickle, numpy as np
from scipy.signal import find_peaks
sd, out = sys.argv[1], sys.argv[2]
from segments import FOOT_CM      # every cm value scales with this
FPS = 10.0
# name, kind, stance leg, rear series, side series, time window (s, synced clock) or None, side camera sees
from analyze_cfg import AN
load = lambda k: pickle.load(open(f'{sd}/{k}.pkl', 'rb'))
def sm(a, k=3): return np.convolve(np.pad(a, k//2, mode='edge'), np.ones(k)/k, mode='valid')
def hp(a, k=11): return a-sm(a, k)

def find_reps(sig):
    s = sm(sig, 3); lo, hi = np.percentile(s, [10, 97]); rng = hi-lo
    pk, _ = find_peaks(s, prominence=0.4*rng, distance=6, height=lo+0.5*rng)
    reps = []
    for j, p in enumerate(pk):
        a0 = pk[j-1] if j else max(0, p-40); b1 = pk[j+1] if j+1 < len(pk) else min(len(s)-1, p+40)
        a = a0+int(np.argmin(s[a0:p+1])); b = p+int(np.argmin(s[p:b1+1]))
        # tighten the start/end to where the heel actually leaves / returns (within 10 % of the peak height)
        base = min(s[a], s[b]); th = base+0.1*(s[p]-base)
        while a < p and s[a+1] < th: a += 1
        while b > p and s[b-1] < th: b -= 1
        if s[p]-max(s[a], s[b]) > 0.3*rng and b-a >= 8 and p-a >= 3 and b-p >= 3: reps.append((a, p, b))
    return reps

def phases(sig, a, p, b):
    base = min(sig[a], sig[b]); amp = sig[p]-base; idx = np.arange(a, b+1)
    top = idx[sig[a:b+1] >= base+0.85*amp]; bot = idx[sig[a:b+1] <= base+0.2*amp]
    return top, bot, amp

res, curves = {}, {}
# pass 1: side scale and ankle-rise calibration
ankle_cm = {'L': [], 'R': []}; heel_per_ankle = []
for name, kind, st, rk, sk, win, sees in AN:
    R = load(rk) if rk else None; S = load(sk) if sk else None
    F = (R or S)['frames']; t = F/30.0; sel = np.ones(len(t), bool) if win is None else (t >= win[0]) & (t <= win[1])
    c = dict(t=t[sel], name=name, kind=kind, stance=st, sees=sees, sel=sel)
    if S:
        o = S['s']; cm = FOOT_CM/S['Lf']; c['cm_side'] = cm
        h = o['h'][sel]*cm; h = h-np.percentile(h, 5)
        c.update(h=h, pitch=o['pitch'][sel], lean=o['lean'][sel], s_yn=o['yn'][sel], s_xn=o['xn'][sel], s_valid=o['valid'][sel])
        c['s_rise'] = (np.percentile(c['s_yn'], 95)-c['s_yn'])*cm
    if R:
        c['rear'] = {}
        for l, d in R['legs'].items():
            leg = st if l == 'S' else l; sgn = 1 if leg == 'R' else -1      # + = lateral / inversion for either leg
            rise = np.percentile(d['yn'][sel], 95)-d['yn'][sel]
            c['rear'][leg] = dict(rise_px=rise, xn=d['xn'][sel], wn=float(np.median(d['wn'][sel])), heel=sgn*d['heel_rel'][sel],
                                  shank=sgn*d['shank'][sel], sgn=sgn, valid=d['valid'][sel])
    if S and R and kind == 'single':
        r = c['rear'][st]; top = c['s_rise'] > 0.6*np.percentile(c['s_rise'], 95)
        k = np.median(r['rise_px'][top]/c['s_rise'][top]); r['px_per_cm'] = float(k); ankle_cm[st].append(r['wn']/k)
        heel_per_ankle.append(np.median(c['h'][top]/c['s_rise'][top]))
    curves[name] = c
ankle = {l: float(np.median(v)) for l, v in ankle_cm.items()}; ANK = float(np.median(ankle_cm['L']+ankle_cm['R'])); ankle['used'] = ANK; hpa = float(np.median(heel_per_ankle))
print('ankle width cm (from rear/side cross-calibration):', ankle, 'by clip', {l: np.round(v, 2).tolist() for l, v in ankle_cm.items()}, 'heel rise per ankle rise', round(hpa, 2), np.round(heel_per_ankle, 2))

for name, kind, st, rk, sk, win, sees in AN:
    c = curves[name]; t = c['t']
    for leg, r in c.get('rear', {}).items():
        r['px_per_cm'] = r['wn']/ANK                              # same ruler for every rear clip and both legs: the ankle width
        r['rise_cm'] = r['rise_px']/r['px_per_cm']; r['heel_est_cm'] = r['rise_cm']*hpa
        r['ml_mm'] = hp(r['xn'])*r['sgn']/r['px_per_cm']*10; r['x_cm'] = (r['xn']-np.median(r['xn']))*r['sgn']/r['px_per_cm']
    if 'h' in c: sig = c['h']; src = 'side camera (heel height)'
    elif kind == 'two': sig = (c['rear']['L']['heel_est_cm']+c['rear']['R']['heel_est_cm'])/2; src = 'rear camera (ankle rise, converted)'
    else: sig = c['rear'][st]['heel_est_cm']; src = 'rear camera (ankle rise, converted)'
    c['sig'] = sig; reps = find_reps(sig); out_reps = []
    for a, p, b in reps:
        top, bot, amp = phases(sm(sig), a, p, b); d = dict(t0=float(t[a]), tp=float(t[p]), t1=float(t[b]), dur=float(t[b]-t[a]), top_s=float(len(top)/FPS))
        if 'h' in c:
            d['height_cm'] = float(np.max(c['h'][a:b+1])-min(c['h'][a], c['h'][b])); d['pitch'] = float(np.percentile(c['pitch'][top], 90))
            d['lean_change'] = float(np.median(c['lean'][top])-np.median(c['lean'][bot]))
            d['pf'] = d['pitch']-d['lean_change']
            d['ap_mm'] = float(np.std(hp(c['s_xn'])[a:b+1])*c['cm_side']*10)
        for leg, r in c.get('rear', {}).items():
            q = {} if kind == 'single' else None; pre = '' if kind == 'single' else leg+'_'
            d[pre+'ankle_rise_cm'] = float(np.max(r['rise_cm'][a:b+1])-min(r['rise_cm'][a], r['rise_cm'][b]))
            if 'h' not in c or kind == 'two': d[pre+'height_est_cm'] = d[pre+'ankle_rise_cm']*hpa
            d[pre+'heel_bottom'] = float(np.median(r['heel'][bot])); d[pre+'heel_top'] = float(np.median(r['heel'][top]))
            d[pre+'heel_change'] = d[pre+'heel_top']-d[pre+'heel_bottom']
            d[pre+'shank_change'] = float(np.median(r['shank'][top])-np.median(r['shank'][bot]))
            d[pre+'ml_shift_cm'] = float(np.median(r['x_cm'][top])-np.median(r['x_cm'][bot]))
            d[pre+'wobble_mm'] = float(np.sqrt(np.mean(r['ml_mm'][a:b+1]**2)))
            d[pre+'wobble_top_mm'] = float(np.ptp(r['x_cm'][top])*10) if len(top) > 2 else float('nan')
            d[pre+'shank_wobble'] = float(np.std(hp(r['shank'])[a:b+1]))
        out_reps.append(d)
    hk = [d.get('height_cm', d.get('height_est_cm', np.nanmean([d.get('L_height_est_cm', np.nan), d.get('R_height_est_cm', np.nan)]))) for d in out_reps]
    med = np.nanmedian(hk) if hk else np.nan
    for d, h in zip(out_reps, hk):
        d['outlier'] = bool(h < 0.75*med or h > 1.3*med or d['dur'] < 0.7)    # false starts and tracking spikes
    kept = [d for d in out_reps if not d['outlier']]
    keys = sorted({k for d in out_reps for k in d if k not in ('t0','tp','t1','outlier')})
    summ = {k: dict(mean=float(np.nanmean([d[k] for d in kept])), sd=float(np.nanstd([d[k] for d in kept])), med=float(np.nanmedian([d[k] for d in kept]))) for k in keys} if kept else {}
    res[name] = dict(kind=kind, stance=st, side_sees=sees, has_rear=bool(rk), has_side=bool(sk), rep_source=src, n_reps=len(kept), n_outliers=len(out_reps)-len(kept), reps=out_reps, summary=summ,
                     t0=float(t[0]), t1=float(t[-1]), session=name[0])
    c['reps'] = reps
    c['flags'] = {}
    hk = 'height_cm' if 'h' in c and kind == 'single' else None
    line = f"{name} {kind} {st or ''} reps={len(out_reps)}"
    for k in ('height_cm','height_est_cm','L_height_est_cm','R_height_est_cm','pitch','pf','lean_change','heel_bottom','heel_top','heel_change','L_heel_change','R_heel_change','ml_shift_cm','wobble_mm','L_wobble_mm','R_wobble_mm','shank_wobble','dur','top_s'):
        if k in summ: line += f" | {k} {summ[k]['mean']:.1f}±{summ[k]['sd']:.1f}"
    print(line)
json.dump(dict(foot_cm=FOOT_CM, ankle_width_cm=ankle, heel_per_ankle=hpa, segments=res), open(f'{out}/results.json', 'w'), indent=1)
pickle.dump(curves, open(f'{out}/curves.pkl', 'wb'))
