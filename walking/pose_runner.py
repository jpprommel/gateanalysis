"""2D pose on a clip with rtmlib (YOLOX-m + RTMPose-m Halpe26). Detect every DET frames, else track from last keypoints.
Keeps the target person: largest box near the previous target (ignores mirror reflections/bystanders).
Saves <out>.npz with kp (N,26,2), sc (N,26), boxes (N,4)."""
import os, sys, time, numpy as np, cv2
from rtmlib import YOLOX, RTMPose
CK = os.environ.get('RTMLIB_CKPT', os.path.expanduser('~/.cache/rtmlib/hub/checkpoints')) + '/'
det = YOLOX(CK+'yolox_m_8xb8-300e_humanart-c2c7a14a.onnx', model_input_size=(640,640), backend='onnxruntime', device='cpu')
pose = RTMPose(CK+'rtmpose-m_simcc-body7_pt-body7-halpe26_700e-256x192-4d3e73dd_20230605.onnx', model_input_size=(192,256), backend='onnxruntime', device='cpu')
src, out = sys.argv[1], sys.argv[2]; DET = int(sys.argv[3]) if len(sys.argv) > 3 else 8
cap = cv2.VideoCapture(src); N = int(cap.get(7))
KP = np.full((N,26,2), np.nan, np.float32); SC = np.zeros((N,26), np.float32); BX = np.full((N,4), np.nan, np.float32)
prev = None; t0 = time.time()
def area(b): return (b[2]-b[0])*(b[3]-b[1])
def iou(a,b):
    x1,y1,x2,y2 = max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])
    i = max(0,x2-x1)*max(0,y2-y1); return i/(area(a)+area(b)-i+1e-9)
for i in range(N):
    ok, f = cap.read()
    if not ok: break
    box = None
    if prev is None or i % DET == 0:
        bs = det(f)
        if len(bs):
            if prev is None: box = max(bs, key=area)
            else:
                cand = [b for b in bs if iou(b,prev) > 0.2]
                box = max(cand, key=area) if cand else (max(bs, key=area) if area(max(bs, key=area)) > 0.6*area(prev) else prev)
        else: box = prev
    else: box = prev
    if box is None: continue
    k, s = pose(f, bboxes=[box]); k, s = k[0], s[0]
    KP[i], SC[i], BX[i] = k, s, box
    good = s > 0.3
    if good.sum() >= 8:
        x0,y0 = k[good].min(0); x1,y1 = k[good].max(0); w,h = x1-x0, y1-y0
        prev = np.array([x0-0.15*w, y0-0.12*h, x1+0.15*w, y1+0.08*h], np.float32)
    else: prev = None
    if i % 300 == 0: print(f'{src.split("/")[-1]} {i}/{N} {time.time()-t0:.0f}s', flush=True)
np.savez_compressed(out, kp=KP, sc=SC, boxes=BX, fps=cap.get(5), size=(int(cap.get(3)), int(cap.get(4))))
print('done', out, f'{time.time()-t0:.0f}s')
