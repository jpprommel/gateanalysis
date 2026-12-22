"""Person masks with U2-Net (human seg) on a crop around the lower legs. 10 fps. Resumable in chunks.
usage: masks.py <sync_dir> <out_dir> <model.onnx> <budget_s> [session ...]"""
import sys, os, time, json, glob, numpy as np, cv2, onnxruntime as ort
from segments import SEGS, MASK_CAMS, BAND
sync, out, model, budget = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]); sessions = sys.argv[5:] or ['A','B','C']
T0 = time.time(); os.makedirs(out, exist_ok=True)
so = ort.SessionOptions(); so.intra_op_num_threads = os.cpu_count()
net = ort.InferenceSession(model, so, providers=['CPUExecutionProvider']); inp = net.get_inputs()[0].name
def seg(im):
    x = cv2.resize(im, (320,320), interpolation=cv2.INTER_AREA)[:,:,::-1].astype(np.float32)/255
    x = ((x-[0.485,0.456,0.406])/[0.229,0.224,0.225]).transpose(2,0,1)[None].astype(np.float32)
    o = net.run(None, {inp: x})[0][0,0]
    return np.clip(o*255, 0, 255).astype(np.uint8)
STEP, CH = 3, 60
cj = os.path.join(out, 'crops.json'); crops = json.load(open(cj)) if os.path.exists(cj) else {}
for name, (ses, t0, t1, kind) in SEGS.items():
    if ses not in sessions: continue
    for cam in MASK_CAMS[ses]:
        key = f'{name}_{cam}'; cap = cv2.VideoCapture(f'{sync}/{ses}_{cam}.mp4')
        if key not in crops:   # coarse pass: 1 frame/s on the full frame -> crop box around the lower legs
            U = np.zeros((1920,1080), np.float32); nU = 0
            for t in np.arange(t0+0.5, t1, 1.0):
                cap.set(1, int(t*30)); ok, im = cap.read()
                if ok: U += cv2.resize(seg(im), (1080,1920)) > 127; nU += 1
            ys = np.where((U > 0.3*nU).any(1))[0]; bot = int(ys.max()); band = BAND.get((ses,cam), 850)
            U = U > 0.1*nU
            top = max(0, bot-band); xs = np.where(U[top:bot+1].any(0))[0]
            crops[key] = [max(0,int(xs.min())-40), top, min(1080,int(xs.max())+40), min(1920,bot+50)]
            json.dump(crops, open(cj,'w')); print('crop', key, crops[key], flush=True)
        x0,y0,x1,y1 = crops[key]; frames = list(range(int(t0*30), int(t1*30), STEP))
        for c in range(0, len(frames), CH):
            f = f'{out}/{key}_{c//CH:03d}.npz'
            if os.path.exists(f): continue
            if time.time()-T0 > budget-CH*0.5: print('budget', flush=True); sys.exit(0)
            fr = frames[c:c+CH]; cap.set(1, fr[0]); M = []; pos = fr[0]
            for i in fr:
                while pos < i: cap.grab(); pos += 1
                ok, im = cap.read(); pos += 1
                M.append(seg(im[y0:y1, x0:x1]) if ok else np.zeros((320,320), np.uint8))
            np.savez_compressed(f+'.tmp.npz', m=np.array(M), frames=np.array(fr), crop=np.array(crops[key])); os.replace(f+'.tmp.npz', f)
            print('saved', f, round(time.time()-T0), flush=True)
print('ALLDONE')
