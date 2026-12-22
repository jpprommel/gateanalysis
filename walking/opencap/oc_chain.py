"""OpenCap processing chain on our own 3D keypoints.

Steps (following opencap-core main.py / utilsAugmenter.py / utilsOpenSim.py):
1. our triangulated Halpe-26 keypoints (.trc, metres, Y up)  ->  gaps filled by interpolation
2. OpenCap marker augmenter, Stanford LSTM v0.3 (lower + upper), as shipped in ONNX form with Pose2Sim
   -> 43 anatomical markers (ASIS, PSIS, knee/ankle medial+lateral, calcaneus, toe, 5th metatarsal, ...)
3. OpenCap model LaiUhlrich2022 + its augmenter marker set, scaled with OpenCap's 'any pose' scaling setup
4. OpenCap inverse-kinematics setup (Setup_IK.xml), patellas and muscles removed as OpenCap does
Usage: python oc_chain.py <walk> <in.trc> <outdir> <height_m> <mass_kg>
"""
import sys, os, copy
import numpy as np, onnxruntime as ort, opensim
from Pose2Sim.markerAugmentation import getOpenPoseMarkers_lowerExtremity2, getMarkers_upperExtremity_noPelvis2
import Pose2Sim

OC = os.environ.get("OPENCAP_PIPELINE", os.path.dirname(os.path.abspath(__file__)) + "/opensimPipeline")   # from opencap-core, see THIRD_PARTY.md
AUG = os.path.dirname(Pose2Sim.__file__) + '/MarkerAugmenter/LSTM'


def read_trc(p):
    L = open(p).read().splitlines()
    names = [n for n in L[3].split('\t')[2:] if n.strip()]
    rows = [l.split('\t') for l in L[5:] if l.strip()]
    t = np.array([float(r[1]) for r in rows])
    d = np.array([[float(x) if x.strip() not in ('', 'nan', 'NaN') else np.nan for x in r[2:2 + 3 * len(names)]] for r in rows])
    return names, t, d


def write_trc(p, names, t, d, rate=30):
    with open(p, 'w') as f:
        f.write(f'PathFileType\t4\t(X/Y/Z)\t{os.path.basename(p)}\n')
        f.write('DataRate\tCameraRate\tNumFrames\tNumMarkers\tUnits\tOrigDataRate\tOrigDataStartFrame\tOrigNumFrames\n')
        f.write(f'{rate}\t{rate}\t{len(t)}\t{len(names)}\tm\t{rate}\t1\t{len(t)}\n')
        f.write('Frame#\tTime\t' + '\t\t\t'.join(names) + '\t\t\t\n')
        f.write('\t\t' + '\t'.join(f'X{i + 1}\tY{i + 1}\tZ{i + 1}' for i in range(len(names))) + '\t\n\n')
        for i in range(len(t)):
            f.write(f'{i + 1}\t{t[i]:.5f}\t' + '\t'.join(f'{v:.6f}' for v in d[i]) + '\n')


def augment(names, d, height, mass):
    N = len(d); idx = np.arange(N)
    d = d.copy()
    for c in range(d.shape[1]):
        ok = ~np.isnan(d[:, c])
        d[:, c] = np.interp(idx, idx[ok], d[ok, c]) if ok.sum() > 1 else 0.0
    col = {n: d[:, 3 * i:3 * i + 3] for i, n in enumerate(names)}
    ref = col['Hip']
    out_names, out = [], []
    for kind, (feat, resp) in (('v0.3_lower', getOpenPoseMarkers_lowerExtremity2()), ('v0.3_upper', getMarkers_upperExtremity_noPelvis2())):
        x = np.hstack([col[m] - ref for m in feat]) / height
        x = np.hstack([x, np.full((N, 1), height), np.full((N, 1), mass)])
        mu, sd = np.load(f'{AUG}/{kind}/mean.npy', allow_pickle=True), np.load(f'{AUG}/{kind}/std.npy', allow_pickle=True)
        x = ((x - mu) / sd)[None].astype(np.float32)
        y = ort.InferenceSession(f'{AUG}/{kind}/model.onnx').run(['output_0'], {'inputs': x})[0][0]
        y = y * height + np.tile(ref, (1, y.shape[1] // 3))
        out_names += resp; out.append(y)
    return names + out_names, np.hstack([d] + out)


def scale(trc, outdir, mass, height, t0, t1):
    gen = opensim.Model(f'{OC}/Models/LaiUhlrich2022.osim')
    gen.set_MarkerSet(opensim.MarkerSet(f'{OC}/Models/LaiUhlrich2022_markers_augmenter.xml'))
    p_gen = f'{outdir}/LaiUhlrich2022_generic.osim'; gen.printToXML(p_gen)
    tr = opensim.ArrayDouble(t0, 0); tr.insert(1, t1)
    st = opensim.ScaleTool(f'{OC}/Scaling/Setup_scaling_LaiUhlrich2022_any_pose.xml')
    st.setName('LaiUhlrich2022_scaled'); st.setSubjectMass(mass); st.setSubjectHeight(height)
    st.getGenericModelMaker().setModelFileName(os.path.basename(p_gen))
    trc_b = os.path.basename(trc)
    ms = st.getModelScaler(); ms.setMarkerFileName(trc_b); ms.setOutputModelFileName(''); ms.setOutputScaleFileName(''); ms.setTimeRange(tr)
    mp = st.getMarkerPlacer(); mp.setMarkerFileName(trc_b); out = f'{outdir}/LaiUhlrich2022_scaled.osim'
    mp.setOutputModelFileName(os.path.basename(out)); mp.setOutputMotionFileName('scale_pose.mot'); mp.setOutputMarkerFileName(''); mp.setTimeRange(tr)
    model = opensim.Model(p_gen)
    coords = [c.getName() for c in model.getCoordinateSet() if not c.getDefaultLocked()]
    mk = [m.getName() for m in model.getMarkerSet()]
    for task in mp.getIKTaskSet():
        if task.getConcreteClassName() == 'IKCoordinateTask' and task.getName() not in coords: task.setApply(False)
        if task.getConcreteClassName() == 'IKMarkerTask' and task.getName() not in mk: task.setApply(False)
    p_setup = f'{outdir}/Setup_Scale.xml'; st.printToXML(p_setup)
    cwd = os.getcwd(); os.chdir(outdir)
    try: opensim.ScaleTool('Setup_Scale.xml').run()
    finally: os.chdir(cwd)
    return out


def ik(model_path, trc, outdir, name):
    m = opensim.Model(model_path)
    m.getForceSet().setSize(0)
    cs = m.getConstraintSet()
    for c in ('patellofemoral_knee_angle_r_con', 'patellofemoral_knee_angle_l_con'): cs.remove(cs.getIndex(c, 0))
    bs = m.getBodySet()
    for b in ('patella_r', 'patella_l'): bs.remove(bs.getIndex(b, 0))
    js = m.getJointSet()
    for j in ('patellofemoral_r', 'patellofemoral_l'): js.remove(js.getIndex(j, 0))
    m.initSystem()  # opencap-core references finalizeConnections without calling it
    p_np = model_path.replace('.osim', '_no_patella.osim'); m.printToXML(p_np)
    t = opensim.InverseKinematicsTool(f'{OC}/IK/Setup_IK.xml')
    t.setName(name); t.set_model_file(os.path.basename(p_np)); t.set_marker_file(os.path.basename(trc)); t.setResultsDir('.')
    t.set_report_errors(True); t.set_report_marker_locations(False)
    out = f'{outdir}/{name}.mot'; t.set_output_motion_file(f'{name}.mot')
    # use the whole trial
    _, tt, _ = read_trc(trc); t.set_time_range(0, tt[0]); t.set_time_range(1, tt[-1])
    p = f'{outdir}/Setup_IK_{name}.xml'; t.printToXML(p)
    cwd = os.getcwd(); os.chdir(outdir)
    try: opensim.InverseKinematicsTool(os.path.basename(p)).run()
    finally: os.chdir(cwd)
    return out


if __name__ == '__main__':
    walk, src, outdir = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    H = float(sys.argv[4])
    M = float(sys.argv[5])
    os.makedirs(outdir, exist_ok=True)
    opensim.Logger.setLevelString('error')
    names, t, d = read_trc(src)
    an, ad = augment(names, d, H, M)
    p_aug = f'{outdir}/{walk}_augmented.trc'; write_trc(p_aug, an, t, ad)
    mid = t[len(t) // 2]
    model = scale(p_aug, outdir, M, H, mid, mid + 0.5)
    mot = ik(model, p_aug, outdir, walk)
    print('done', mot)
