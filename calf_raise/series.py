"""Per-frame measurements (10 Hz) for one segment and camera from the saved masks -> dict of arrays."""
import glob, numpy as np, cv2
from geom import *
from segments import EMPTY_T

def _open(mask_dir, sync_dir, key):
    M, F, crop = load_masks(glob.glob(f"{mask_dir}/{key}_*.npz")); ses, cam = key[0], key.split("_")[1]
    cap = cv2.VideoCapture(f"{sync_dir}/{ses}_{cam}.mp4"); sk = Skin(cap, M, F, crop, empty_frame=int(EMPTY_T[ses]*30))
    return M, F, crop, sk

def hampel(a, k=5, nsig=4.0):
    a = np.asarray(a, float).copy(); n = len(a)
    for i in range(n):
        w = a[max(0, i-k):i+k+1]; w = w[np.isfinite(w)]
        if len(w) < 4: continue
        med = np.median(w); mad = 1.4826*np.median(np.abs(w-med))+1e-6
        if not np.isfinite(a[i]) or abs(a[i]-med) > nsig*mad+0.5: a[i] = med
    return a

def interp_nan(a):
    a = np.asarray(a, float).copy(); ok = np.isfinite(a)
    if ok.sum() < 2: return a
    a[~ok] = np.interp(np.where(~ok)[0], np.where(ok)[0], a[ok]); return a

def rear_series(mask_dir, sync_dir, key, kind):
    M, F, crop, sk = _open(mask_dir, sync_dir, key); n = len(F)
    legs = ['L', 'R'] if kind == 'two' else ['S']
    out = {l: {k: np.full(n, np.nan) for k in ('xn','yn','wn','xh','yh','yb','shank','heel_rel','topx','topy')} for l in legs}
    prev = {l: None for l in legs}; wn_hint = {l: None for l in legs}
    for i in range(n):
        m = sk.mask(M[i], sk.frame(F[i])); seeds = floor_seeds(m, crop)
        if not seeds: continue
        if kind == 'two':
            if len(seeds) < 2: continue
            seeds = sorted(seeds); pick = {'L': seeds[0], 'R': seeds[-1]}
        else:
            # standing leg: the floor blob closest to where it was; first frame: the widest blob
            if prev['S'] is None:
                rows = np.where(m.any(1))[0]; yb = rows.max(); occ = m[max(0,yb-120):yb+1].any(0)
                rr = [(b-a, crop[0]+(a+b)/2) for a, b in runs(occ)]; pick = {'S': max(rr)[1]}
            else: pick = {'S': min(seeds, key=lambda s: abs(s-prev['S']))}
        for l in legs:
            r = rear_leg(m, crop, pick[l], wn_hint[l])
            if r is None: continue
            for k in ('xn','yn','wn','xh','yh','yb','shank','heel_rel'): out[l][k][i] = r[k]
            out[l]['topx'][i], out[l]['topy'][i] = r['top']; prev[l] = r['xh']
        if i == 40:
            for l in legs:
                w = out[l]['wn'][:41]; wn_hint[l] = np.nanmedian(w) if np.isfinite(w).sum() > 10 else None
    for l in legs:
        out[l]['valid'] = np.isfinite(out[l]['xn'])
        for k in list(out[l]):
            if k != 'valid': out[l][k] = interp_nan(hampel(out[l][k]))
    return dict(frames=F, crop=crop, legs=out)

def side_series(mask_dir, sync_dir, key, toe_dir):
    M, F, crop, sk = _open(mask_dir, sync_dir, key); n = len(F)
    MM = [sk.mask(M[i], sk.frame(F[i])) for i in range(n)]
    keys = ('yb','xt','xh','yh','yh_bot','h','xp','pitch','L','xn','yn','wn','lean','topx','topy')
    o = {k: np.full(n, np.nan) for k in keys}
    # pass 1: foot length from the frames where the foot is flattest
    Ls, hs, tmp = [], [], []
    for i in range(n):
        r = side_foot(MM[i], crop, toe_dir); tmp.append(r)
        if r: Ls.append(r['L']); hs.append(r['h'])
    Ls, hs = np.array(Ls), np.array(hs); Lf = float(np.median(Ls[hs <= np.percentile(hs, 30)]))
    xh0 = np.median([r['xh'] for r in tmp if r and r['h'] <= np.percentile(hs, 30)])
    for i in range(n):
        m = MM[i]; r = side_foot(m, crop, toe_dir, Lf, seed_x=xh0+toe_dir*0.5*Lf)
        if r is None: continue
        for k in ('yb','xt','xh','yh','yh_bot','h','xp','pitch','L'): o[k][i] = r[k]
        s = side_shank(m, crop, r['xh']+toe_dir*0.22*Lf, r['yb'], Lf)
        if s:
            for k in ('xn','yn','wn','lean'): o[k][i] = s[k]
            o['topx'][i], o['topy'][i] = s['top']
    o['valid'] = np.isfinite(o['h'])
    for k in keys: o[k] = interp_nan(hampel(o[k]))
    o['lean'] = o['lean']*toe_dir          # + = shank leaning toward the toes
    return dict(frames=F, crop=crop, Lf=Lf, s=o)
