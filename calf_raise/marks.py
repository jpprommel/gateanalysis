"""Detect the Sharpie marks on the inner side of the foot (side camera)."""
import numpy as np, cv2
def detect(im, foot_box, min_a=25, max_a=900):
    x0, y0, x1, y1 = [int(v) for v in foot_box]; roi = im[y0:y1, x0:x1]
    g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV); skinish = (hsv[..., 1] > 35) & (hsv[..., 2] > 90)
    skin = cv2.erode(cv2.morphologyEx(skinish.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)), np.ones((9, 9), np.uint8)) > 0
    m = ((bh > 28) & skin).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(m); out = []
    for i in range(1, n):
        a = st[i, 4]; w, h = st[i, 2], st[i, 3]
        if not (min_a <= a <= max_a): continue
        if max(w, h) > 3.2*min(w, h): continue            # elongated: scar, crease, edge
        dark = float(bh[lab == i].mean())
        out.append(dict(x=cen[i, 0]+x0, y=cen[i, 1]+y0, a=int(a), w=int(w), h=int(h), dark=dark))
    return out
