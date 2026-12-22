"""Big-toe bend and arch from the tracked Sharpie marks. Writes toe_results.json and toe_curves.pkl.
usage: toe_analyze.py <toe_dir> <series_dir> <res_dir>"""
import sys, json, pickle, numpy as np
from toe_init import INIT, FOOT
from segments import TOE_DIR
td, sd, rd = sys.argv[1:4]
S = json.load(open(f'{rd}/results.json'))['segments']; curves = pickle.load(open(f'{rd}/curves.pkl', 'rb'))
def ang(v): return np.degrees(np.arctan2(-v[..., 1], v[..., 0]))          # direction in degrees, up = positive (image y points down)
def sm(a, k=5): return np.convolve(np.pad(a, k//2, mode='edge'), np.ones(k)/k, mode='valid')
out, cv = {}, {}
for n in INIT:
    d = pickle.load(open(f'{td}/{n}_marks.pkl', 'rb')); F = d['frames']; P = d['xy'].astype(float).copy()
    P[..., 0] *= TOE_DIR[n[0]]                                            # mirror so the toes always point to +x
    ank, nav, mtp, hal = P[:, 0], P[:, 1], P[:, 2], P[:, 3]
    met = ang(mtp-nav); toe = ang(hal-mtp)                                # metatarsal line and big-toe line, vs image horizontal
    bend = sm(toe-met)                                                    # + = big toe bent upward relative to the metatarsal (extension)
    ser = pickle.load(open(f'{sd}/{n}_ipad.pkl', 'rb')); Lf = ser['Lf']; o = ser['s']
    yb = np.interp(F, ser['frames'], o['yb']); nav_h = (yb-d['xy'][:, 1, 1])/Lf*100        # navicular height, % of foot length
    c = curves[n]; h = np.interp(F/30, c['t'], c['h'])                    # heel height (cm) from the outline analysis
    reps = []
    for r in S[n]['reps']:
        if r['outlier']: continue
        pre = (F/30 >= r['t0']-0.6) & (F/30 <= r['t0']); rep = (F/30 >= r['t0']) & (F/30 <= r['t1'])
        if pre.sum() < 3 or rep.sum() < 5: continue
        hh = h[rep]; top = rep.copy(); top[rep] = hh >= np.percentile(hh, 85)
        b0 = np.median(bend[pre])
        reps.append(dict(t0=r['t0'], tp=r['tp'], flat_bend=float(b0), top_bend=float(np.median(bend[top])), bend_change=float(np.median(bend[top])-b0),
                         nav_h_flat=float(np.median(nav_h[pre])), heel_top=float(np.median(h[top]))))
    # bend (change from flat) against heel height: binned medians, all frames
    b = bend-np.median([q['flat_bend'] for q in reps]); up = h > 0.5; slope, icpt = np.polyfit(h[up], b[up], 1)
    bins = {f'{lo}': float(np.median(b[(h >= lo-.5) & (h < lo+.5)])) for lo in range(1, 8) if ((h >= lo-.5) & (h < lo+.5)).sum() > 8}
    summ = {k: dict(mean=float(np.mean([q[k] for q in reps])), sd=float(np.std([q[k] for q in reps]))) for k in reps[0] if k not in ('t0', 'tp')}
    out[n] = dict(foot=FOOT[n], n_reps=len(reps), reps=reps, summary=summ, deg_per_cm=float(slope), bend_by_heel_cm=bins,
                  foot_len_px=float(Lf), flat_arch_note='navicular height as % of foot length, standing flat on one leg')
    cv[n] = dict(F=F, bend=b, nav_h=nav_h, h=h, xy=d['xy'])
    s = summ; print(f"{n} {FOOT[n]} reps={len(reps)} | toe bend change {s['bend_change']['mean']:.1f}±{s['bend_change']['sd']:.1f} | per cm {slope:.2f} | heel {s['heel_top']['mean']:.1f} | navH {s['nav_h_flat']['mean']:.1f}% | bins {bins}")
json.dump(out, open(f'{rd}/toe_results.json', 'w'), indent=1); pickle.dump(cv, open(f'{rd}/toe_curves.pkl', 'wb'))
