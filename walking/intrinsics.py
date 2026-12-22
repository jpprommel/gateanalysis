"""Focal length per camera from the checkerboard clips (inner corners 9x5 and 6x4). Writes intrinsics.json in the session folder.
Principal point fixed at the image centre, no distortion. Few or similar board views give a poor focal length: see docs/04."""
import cv2, numpy as np, json
from session import ROOT, load, calibrations
CAL = calibrations(load())
res={}
for cam in ('side','rear'):
    obj_all, img_all, sig = [], [], []
    for name in CAL:
        cap=cv2.VideoCapture(str(ROOT/f'clips/{name}_{cam}.mp4')); n=int(cap.get(7))
        for i in range(0,n,12):
            cap.set(1,i); ok,f=cap.read()
            if not ok: break
            g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY); gs=cv2.resize(g,None,fx=0.5,fy=0.5)
            for pat in ((9,5),(6,4)):
                ok2,c=cv2.findChessboardCornersSB(gs,pat)
                if not ok2: continue
                c=cv2.cornerSubPix(g,(c*2).astype(np.float32),(7,7),(-1,-1),(cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_MAX_ITER,40,0.01)).reshape(-1,2)
                # signature: centroid + corner-span vector, to drop near-duplicate views
                s=np.r_[c.mean(0)/50, (c[-1]-c[0])/20, pat[0]]
                if any(np.linalg.norm(s-t)<1.0 for t in sig): continue
                sig.append(s)
                o=np.zeros((pat[0]*pat[1],3),np.float32); o[:,:2]=np.mgrid[0:pat[0],0:pat[1]].T.reshape(-1,2)
                obj_all.append(o); img_all.append(c.astype(np.float32))
    if len(obj_all) < 8: raise SystemExit(f'{cam}: only {len(obj_all)} distinct board views; film the board closer and tilt it more.')
    W,H=1080,1920
    flags=cv2.CALIB_FIX_K1|cv2.CALIB_FIX_K2|cv2.CALIB_FIX_K3|cv2.CALIB_ZERO_TANGENT_DIST|cv2.CALIB_FIX_ASPECT_RATIO|cv2.CALIB_FIX_PRINCIPAL_POINT
    K0=np.array([[1500,0,W/2],[0,1500,H/2],[0,0,1]],float)
    rms,K,dist,rv,tv=cv2.calibrateCamera(obj_all,img_all,(W,H),K0,None,flags=flags|cv2.CALIB_USE_INTRINSIC_GUESS)
    # per-view errors, drop worst 20% and redo
    errs=[]
    for o,im,r,t in zip(obj_all,img_all,rv,tv):
        p,_=cv2.projectPoints(o,r,t,K,dist); errs.append(np.sqrt(((p.reshape(-1,2)-im)**2).sum(1).mean()))
    keep=np.argsort(errs)[:max(8,int(0.8*len(errs)))]
    rms,K,dist,rv,tv=cv2.calibrateCamera([obj_all[i] for i in keep],[img_all[i] for i in keep],(W,H),K,dist,flags=flags|cv2.CALIB_USE_INTRINSIC_GUESS)
    print(cam,'views',len(obj_all),'kept',len(keep),'rms px %.2f'%rms,'f %.0f cx %.0f cy %.0f'%(K[0,0],K[0,2],K[1,2]),'dist',np.round(dist.ravel()[:2],3))
    res[cam]=dict(K=K.tolist(),dist=dist.ravel().tolist(),rms=rms,views=len(keep))
json.dump(res,open(ROOT/'intrinsics.json','w'),indent=1)
