"""Silhouette geometry for calf raises. All coordinates in full-frame pixels (1080x1920)."""
import numpy as np, cv2

def load_masks(files):
    M, F = [], []; crop = None
    for f in sorted(files):
        d = np.load(f); M.append(d['m']); F.append(d['frames']); crop = d['crop']
    return np.concatenate(M), np.concatenate(F), [int(v) for v in crop]

def full_mask(m320, crop):
    x0, y0, x1, y1 = crop
    p = cv2.resize(m320, (x1-x0, y1-y0), interpolation=cv2.INTER_LINEAR)
    return p > 127

class Skin:
    """Background gate. The cameras do not move, so the empty-scene colour of each pixel can be learned from the frames
    where the person mask is not on it. U2-Net sometimes spills onto the baseboard or wall; pixels that still look
    like the empty scene are removed from the mask."""
    def __init__(self, cap, M, F, crop, n=30, empty_frame=None):
        x0, y0, x1, y1 = crop; self.crop = crop; self.cap = cap; self.pos = -1
        idx = np.linspace(0, len(F)-1, min(n, len(F))).astype(int); imgs = []; free = []
        k = np.ones((25,25), np.uint8)
        for i in idx:
            im = self.frame(F[i])
            lab = cv2.cvtColor(cv2.GaussianBlur(im[y0:y1, x0:x1], (5,5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
            p = cv2.resize(M[i], (x1-x0, y1-y0), interpolation=cv2.INTER_LINEAR)
            imgs.append(lab); free.append(cv2.dilate((p > 20).astype(np.uint8), k) == 0)
        imgs = np.array(imgs); free = np.array(free)
        imgs[~free] = np.nan
        with np.errstate(all='ignore'): self.bg = np.nanmedian(imgs, 0)
        self.known = free.sum(0) >= 3
        if empty_frame is not None:   # a frame of the empty scene fills the pixels the legs always cover
            e = cv2.cvtColor(cv2.GaussianBlur(self.frame(empty_frame)[y0:y1, x0:x1], (5,5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
            if self.known.any(): e += np.median((self.bg-e)[self.known], 0)      # exposure / white-balance drift
            self.bg[~self.known] = e[~self.known]; self.known[:] = True
    def frame(self, f):
        f = int(f)
        if 0 <= f-self.pos < 40:
            while self.pos < f: self.cap.grab(); self.pos += 1
        elif self.pos != f: self.cap.set(1, f)
        ok, im = self.cap.read(); self.pos = f+1; return im
    def mask(self, m320, im, thr=14.0):
        x0, y0, x1, y1 = self.crop
        p = cv2.resize(m320, (x1-x0, y1-y0), interpolation=cv2.INTER_LINEAR)
        lab = cv2.cvtColor(cv2.GaussianBlur(im[y0:y1, x0:x1], (5,5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
        d = np.abs(lab-self.bg); d = np.nan_to_num(0.5*d[...,0]+d[...,1]+d[...,2], nan=1e3)
        m = ((p > 127) & (~self.known | (d > thr))).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9,9), np.uint8))     # marker dots, hair, scar
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7,7), np.uint8))
        ff = np.pad(m, 1); cv2.floodFill(ff, None, (0,0), 2)                  # fill holes
        return ff[1:-1,1:-1] != 2

def runs(row):
    """list of (start, end_exclusive) of True runs"""
    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))

def leg_profile(mask, seed_x, y_bot, max_up, min_w=12):
    """Follow one leg upward from row y_bot starting at the run containing/nearest seed_x.
    Returns arrays y, left, right (edges) until the run is lost or it merges/splits abruptly."""
    ys, L, R = [], [], []; prev = None
    for y in range(y_bot, max(y_bot-max_up, 0)-1, -1):
        rs = [r for r in runs(mask[y]) if r[1]-r[0] >= min_w]
        if not rs:
            if prev is None: continue
            break
        if prev is None:
            r = min(rs, key=lambda r: 0 if r[0] <= seed_x < r[1] else min(abs(r[0]-seed_x), abs(r[1]-seed_x)))
        else:
            ov = [(min(r[1], prev[1])-max(r[0], prev[0]), r) for r in rs]
            o, r = max(ov, key=lambda t: t[0])
            if o <= 0: break
        ys.append(y); L.append(r[0]); R.append(r[1]); prev = r
    return np.array(ys), np.array(L, float), np.array(R, float)

def smooth(a, k):
    k = max(1, int(k)) | 1
    if len(a) < k: return a.copy()
    pad = np.pad(a, k//2, mode='edge'); return np.convolve(pad, np.ones(k)/k, mode='valid')

def fit_axis(ys, cs):
    """x = a*y + b ; returns a (dx/dy), b"""
    if len(ys) < 5: return np.nan, np.nan
    a, b = np.polyfit(ys, cs, 1); return a, b

def rear_leg(mask, crop, seed_x, wn_hint=None):
    """Rear view of one standing leg. Returns dict (full-frame px) or None."""
    x0, y0, x1, y1 = crop; H = mask.shape[0]
    col = mask[:, max(0, int(seed_x-x0)-80):int(seed_x-x0)+80]
    rows = np.where(col.any(1))[0]
    if len(rows) == 0: return None
    yb = rows.max()
    ys, L, R = leg_profile(mask, seed_x-x0, yb, H)
    if len(ys) < 60: return None
    w = smooth(R-L, 9); c = smooth((L+R)/2, 5)
    n = len(ys); wn0 = wn_hint or np.percentile(w[int(n*0.15):int(n*0.7)], 5)
    # going up from the floor: skip the foot (search the neck between 0.8 and 3.2 ankle-widths above the floor)
    lo, hi = int(1.3*wn0), min(n-1, int(3.4*wn0))
    if hi-lo < 10: return None
    i_n = lo+int(np.argmin(w[lo:hi])); wn = w[i_n]
    # neck centre: average rows within +-0.15 wn
    k = max(2, int(0.15*wn)); sl = slice(max(0, i_n-k), i_n+k+1)
    xn, yn = c[sl].mean(), ys[sl].mean()
    up = (np.arange(n) >= i_n+int(0.3*wn)) & (np.arange(n) <= i_n+int(1.8*wn))
    a_s, b_s = fit_axis(ys[up], c[up])
    dn = (np.arange(n) <= i_n-int(0.9*wn)) & (np.arange(n) >= i_n-int(1.4*wn))
    if dn.sum() < 4 or not np.isfinite(a_s): return None
    xh, yh = c[dn].mean(), ys[dn].mean()
    shank = np.degrees(np.arctan(-a_s))                        # + = top of shank leans to image right
    heel_line = np.degrees(np.arctan2(xn-xh, yh-yn))           # direction heel->neck vs vertical, + = neck right of heel
    return dict(xn=xn+x0, yn=yn+y0, wn=wn, xh=xh+x0, yh=yh+y0, yb=yb+y0, shank=shank, heel_rel=heel_line-shank,
                top=(a_s*(yn-1.8*wn)+b_s+x0, yn-1.8*wn+y0), a_s=a_s)

def side_foot(mask, crop, toe_dir, L_hint=None, seed_x=None):
    """Side view of the standing foot. toe_dir = +1 toes to image right, -1 to the left. Returns dict or None."""
    x0, y0, x1, y1 = crop; H, W = mask.shape
    rows = np.where(mask.any(1))[0]
    if len(rows) == 0: return None
    yb = rows.max()
    band = int(0.5*(L_hint or 0.35*W))
    sub = mask[max(0, yb-band):yb+1].astype(np.uint8)
    nlab, lab = cv2.connectedComponents(sub)
    bl = lab[-3:]; ids = np.unique(bl[bl > 0])
    if len(ids) == 0: return None
    foot = np.isin(lab, ids)
    if seed_x is not None:   # keep the components touching the floor near the standing foot only
        keep = [i for i in ids if abs(np.where((lab == i).any(0))[0].mean()+x0-seed_x) < 0.9*(L_hint or 300)]
        if keep: foot = np.isin(lab, keep)
    yy, xx = np.where(foot); yy = yy+max(0, yb-band)
    # floor contact region
    low = yy >= yb-max(3, int(0.02*(L_hint or 300)))
    xt = xx[np.argmax(toe_dir*xx - 0.0*yy)] if True else None
    near_floor = yy >= yb-int(0.25*(L_hint or 300))
    xt = (xx[near_floor]*toe_dir).max()*toe_dir                       # toe tip
    score = -toe_dir*xx*0.7071 + yy*0.7071
    i = np.argmax(score); xhp, yhp = xx[i], yy[i]                       # heel corner (back + down)
    Lf = L_hint or abs(xt-xhp)
    zone = np.abs(xx-xhp) <= 0.10*Lf if toe_dir*(xx-xhp).mean() >= 0 else np.abs(xx-xhp) <= 0.10*Lf
    yh_bot = yy[zone].max()
    h = yb-yh_bot
    xp = (xx[low]*-toe_dir).max()*-toe_dir                             # rear end of the floor contact (pivot)
    pitch = np.degrees(np.arctan2(h, max(1.0, abs(xp-xhp)))) if h > 0.04*Lf else 0.0
    return dict(yb=yb+y0, xt=xt+x0, xh=xhp+x0, yh=yhp+y0, yh_bot=yh_bot+y0, h=float(h), xp=xp+x0, pitch=pitch, L=abs(xt-xhp))

def side_shank(mask, crop, seed_x, yb, Lf):
    """Follow the standing leg up from the ankle in a side view; returns neck and forward-lean axis."""
    x0, y0, x1, y1 = crop
    y_start = int(yb-y0-0.30*Lf)
    if y_start < 10: return None
    ys, L, R = leg_profile(mask, seed_x-x0, y_start, int(1.1*Lf))
    if len(ys) < 30: return None
    w = smooth(R-L, 9); c = smooth((L+R)/2, 5); n = len(ys)
    i_n = int(np.argmin(w[:max(10, int(0.55*Lf))])); wn = w[i_n]
    up = (np.arange(n) >= i_n) & (np.arange(n) <= i_n+int(2.0*wn)) & (w < 1.7*wn)
    a, b = fit_axis(ys[up], c[up])
    if not np.isfinite(a): return None
    return dict(xn=c[i_n]+x0, yn=ys[i_n]+y0, wn=wn, lean=np.degrees(np.arctan(-a)), top=(a*(ys[i_n]-2*wn)+b+x0, ys[i_n]-2*wn+y0))

def floor_seeds(mask, crop, band=120, min_w=40):
    """x centres (full-frame) of the separate skin blobs standing on the floor (lowest `band` rows of the mask)."""
    rows = np.where(mask.any(1))[0]
    if len(rows) == 0: return []
    yb = rows.max(); occ = mask[max(0, yb-band):yb+1].any(0)
    return [crop[0]+(a+b)/2 for a, b in runs(occ) if b-a >= min_w]
