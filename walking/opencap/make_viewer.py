"""Self-contained 3D viewer (no external libraries) of the OpenCap-chain reconstruction, plus a comparison chart."""
import json, base64, io
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
from oc_chain import read_trc
from session import ROOT, load, walks

OUT = ROOT / 'opencap/opencap_viewer.html'
_cfg = load(); _first = {}
for _w in walks(_cfg): _first.setdefault(_cfg['segments'][_w]['condition'], _w)
WALKS = [(w, f'{c}: {w}') for c, w in _first.items()]      # the first walk of each condition
SEC = 20
KEEP = ['Head', 'Neck', 'RShoulder', 'LShoulder', 'RElbow', 'LElbow', 'RWrist', 'LWrist',
        'r.ASIS_study', 'L.ASIS_study', 'r.PSIS_study', 'L.PSIS_study', 'RHJC_study', 'LHJC_study',
        'r_knee_study', 'r_mknee_study', 'L_knee_study', 'L_mknee_study',
        'r_ankle_study', 'r_mankle_study', 'L_ankle_study', 'L_mankle_study',
        'r_calc_study', 'r_toe_study', 'r_5meta_study', 'L_calc_study', 'L_toe_study', 'L_5meta_study',
        'r_thigh1_study', 'r_thigh2_study', 'r_thigh3_study', 'L_thigh1_study', 'L_thigh2_study', 'L_thigh3_study',
        'r_sh1_study', 'r_sh2_study', 'r_sh3_study', 'L_sh1_study', 'L_sh2_study', 'L_sh3_study']


def mot(p):
    L = open(p).read().splitlines(); i = [k for k, l in enumerate(L) if l.strip().lower() == 'endheader'][0]
    c = L[i + 1].split('\t'); d = np.loadtxt(L[i + 2:]); return {n: d[:, j] for j, n in enumerate(c)}


data = {}
for w, label in WALKS:
    names, t, d = read_trc(ROOT / f'opencap/{w}/{w}_augmented.trc')
    idx = {n: i for i, n in enumerate(names)}
    n0 = max(0, len(t) // 2 - SEC * 15); n1 = min(len(t), n0 + SEC * 30)
    P = np.stack([d[n0:n1, 3 * idx[k]:3 * idx[k] + 3] for k in KEEP], 1)  # F x M x 3
    # knee and ankle centres, for drawing
    c = P[:, :, :].mean(axis=(0, 1)); P = P - np.array([c[0], 0, c[2]])
    m = mot(ROOT / f'opencap/{w}/{w}.mot')
    ang = {k: np.round(m[k][n0:n1], 1).tolist() for k in ('hip_flexion_r', 'hip_flexion_l', 'knee_angle_r', 'knee_angle_l', 'ankle_angle_r',
                                                          'ankle_angle_l', 'subtalar_angle_r', 'subtalar_angle_l', 'hip_rotation_r', 'hip_rotation_l',
                                                          'hip_adduction_r', 'hip_adduction_l')}
    data[w] = dict(label=label, frames=np.round(P, 3).reshape(len(P), -1).tolist(), ang=ang)

cmp_ = json.load(open(ROOT / 'opencap/opencap_comparison.json'))['summary']
items = [('fpa', 'Foot turn-out (toe-out +)', 'p2s', 'oc'), ('ankle_df', 'Ankle bend over foot, mid-stance', 'p2s', 'oc'),
         ('hip_ext', 'Hip extension, end of stance', 'p2s', 'oc'), ('knee_load', 'Knee bend at landing', 'p2s', 'oc'),
         ('subtalar', 'Heel tilt (inversion +), stance', 'subtalar_p2s', 'subtalar_oc'),
         ('hiprot', 'Hip rotation (internal +), stance', 'hiprot_p2s', 'hiprot_oc'),
         ('hipadd', 'Hip adduction (+), stance', 'hipadd_p2s', 'hipadd_oc')]
fig, ax = plt.subplots(figsize=(9.5, 4.6))
for i, (k, lab, a, b) in enumerate(items):
    va = cmp_[k][a] if k in cmp_ else cmp_[a]['diff']
    vb = cmp_[k][b] if k in cmp_ else cmp_[b]['diff']
    y = len(items) - 1 - i
    ax.scatter(va, np.full(len(va), y + 0.15), color='#0f766e', s=22, alpha=.8)
    ax.scatter(vb, np.full(len(vb), y - 0.15), color='#c2410c', s=22, alpha=.8)
    ax.plot([np.mean(va)] * 2, [y + 0.02, y + 0.28], color='#0f766e', lw=3)
    ax.plot([np.mean(vb)] * 2, [y - 0.28, y - 0.02], color='#c2410c', lw=3)
ax.axvline(0, color='#888', lw=1)
ax.set_yticks(range(len(items))); ax.set_yticklabels([l for _, l, _, _ in items][::-1], fontsize=9)
ax.set_xlabel('Right minus left (degrees). Dots = walks, bar = average')
ax.scatter([], [], color='#0f766e', label='Pose2Sim model chain (used in the report)')
ax.scatter([], [], color='#c2410c', label='OpenCap model chain (LaiUhlrich2022 + LSTM markers)')
ax.legend(fontsize=8, frameon=False, loc='lower right'); ax.grid(axis='x', alpha=.25)
for s in ('top', 'right'): ax.spines[s].set_visible(False)
fig.tight_layout(); b = io.BytesIO(); fig.savefig(b, format='png', dpi=150); plt.close(fig)
open(ROOT / 'opencap/opencap_comparison.png', 'wb').write(b.getvalue())
chart = base64.b64encode(b.getvalue()).decode()

SEG = [  # (a, b, side)
    ('Head', 'Neck', 'T'), ('Neck', 'RShoulder', 'T'), ('Neck', 'LShoulder', 'T'), ('RShoulder', 'RElbow', 'R'), ('RElbow', 'RWrist', 'R'),
    ('LShoulder', 'LElbow', 'L'), ('LElbow', 'LWrist', 'L'),
    ('r.ASIS_study', 'L.ASIS_study', 'T'), ('L.ASIS_study', 'L.PSIS_study', 'T'), ('L.PSIS_study', 'r.PSIS_study', 'T'), ('r.PSIS_study', 'r.ASIS_study', 'T'),
    ('RHJC_study', 'KR', 'R'), ('KR', 'AR', 'R'), ('LHJC_study', 'KL', 'L'), ('KL', 'AL', 'L'),
    ('r_knee_study', 'r_mknee_study', 'R'), ('L_knee_study', 'L_mknee_study', 'L'), ('r_ankle_study', 'r_mankle_study', 'R'), ('L_ankle_study', 'L_mankle_study', 'L'),
    ('r_calc_study', 'r_toe_study', 'R'), ('r_calc_study', 'r_5meta_study', 'R'), ('r_5meta_study', 'r_toe_study', 'R'), ('AR', 'r_calc_study', 'R'),
    ('L_calc_study', 'L_toe_study', 'L'), ('L_calc_study', 'L_5meta_study', 'L'), ('L_5meta_study', 'L_toe_study', 'L'), ('AL', 'L_calc_study', 'L'),
    ('Neck', 'MID_PELVIS', 'T')]

html = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>OpenCap chain: 3D viewer and comparison</title>
<style>body{margin:0;font:15px/1.5 system-ui,-apple-system,sans-serif;background:#f6f4ee;color:#1f2a2e}main{max-width:1100px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:20px;margin:28px 0 8px}.sub{color:#5b6468;margin:0}.card{background:#fff;border:1px solid #ddd8c9;border-radius:12px;padding:14px 16px;margin:12px 0}
#wrap{display:flex;gap:16px;flex-wrap:wrap}#cv{background:#1f2a2e;border-radius:12px;cursor:grab;touch-action:none}#side{flex:1 1 260px;min-width:240px}
button,select{font:inherit;padding:5px 10px;border-radius:8px;border:1px solid #c9c3b2;background:#fff;margin:2px}table{border-collapse:collapse;width:100%;font-size:14px}
td,th{padding:4px 6px;border-bottom:1px solid #eee;text-align:right}td:first-child,th:first-child{text-align:left}.r{color:#c2410c;font-weight:600}.l{color:#2563eb;font-weight:600}
img{max-width:100%}</style></head><body><main>
<h1>OpenCap processing chain on this session</h1>
<p class="sub">OpenCap's cloud service only accepts recordings made in its app, so its open-source processing was run on the 3D keypoints already reconstructed from your clips:
OpenCap's marker estimator (Stanford LSTM v0.3) turned 26 tracked points into 43 anatomical markers, which drove OpenCap's body model (LaiUhlrich2022) with OpenCap's scaling and joint-angle settings.</p>
<h2>3D viewer</h2>
<div id="wrap"><canvas id="cv" width="640" height="640"></canvas><div id="side">
<div class="card"><select id="walk"></select><br><button id="play">Pause</button><button id="slow">Speed: 1x</button>
<button data-v="side">Side</button><button data-v="back">Back</button><button data-v="front">Front</button><button data-v="top">Top</button>
<p class="sub" style="margin-top:8px">Drag to rotate, scroll to zoom. Orange is your right leg, blue your left. The thin triangles are the feet (heel, big toe, fifth toe base).</p></div>
<div class="card"><table><tr><th>OpenCap model, this frame</th><th class="r">Right</th><th class="l">Left</th></tr>
<tr><td>Hip flexion</td><td id="hf_r"></td><td id="hf_l"></td></tr><tr><td>Hip rotation (internal +)</td><td id="hr_r"></td><td id="hr_l"></td></tr>
<tr><td>Hip adduction (+)</td><td id="ha_r"></td><td id="ha_l"></td></tr><tr><td>Knee flexion</td><td id="k_r"></td><td id="k_l"></td></tr>
<tr><td>Ankle (dorsiflexion +)</td><td id="a_r"></td><td id="a_l"></td></tr><tr><td>Heel tilt (inversion +)</td><td id="s_r"></td><td id="s_l"></td></tr></table>
<p class="sub" id="fr"></p></div></div></div>
<h2>How the two model chains compare</h2>
<div class="card"><img src="data:image/png;base64,__CHART__" alt="Right minus left differences in each walk, Pose2Sim chain versus OpenCap chain"></div>
<div class="card"><p class="sub">Both chains start from the same 2D tracking and the same 3D points, so agreement shows the result does not hinge on one body model; it does not remove errors from the camera tracking itself.
Heel tilt in particular rests on a few foot points and should be confirmed with heel and calf markers or a clinical exam.</p></div>
</main><script>
const D=__DATA__, KEEP=__KEEP__, SEG=__SEG__;
const cv=document.getElementById('cv'),cx=cv.getContext('2d');let W=null,f=0,play=true,speed=1,yaw=-0.75,pitch=0.25,zoom=300;
const sel=document.getElementById('walk');for(const k in D){const o=document.createElement('option');o.value=k;o.textContent=D[k].label;sel.appendChild(o)}
function load(k){W=D[k];f=0}load(sel.value);sel.onchange=()=>load(sel.value);
document.getElementById('play').onclick=e=>{play=!play;e.target.textContent=play?'Pause':'Play'};
document.getElementById('slow').onclick=e=>{speed=speed==1?0.5:speed==0.5?0.25:1;e.target.textContent='Speed: '+speed+'x'};
const views={side:[-1.5708,0.1],back:[0,0.1],front:[3.1416,0.1],top:[-1.5708,1.45]};
document.querySelectorAll('button[data-v]').forEach(b=>b.onclick=()=>{[yaw,pitch]=views[b.dataset.v]});
let drag=null;cv.onpointerdown=e=>{drag=[e.clientX,e.clientY,yaw,pitch];cv.setPointerCapture(e.pointerId)};
cv.onpointermove=e=>{if(!drag)return;yaw=drag[2]+(e.clientX-drag[0])*0.01;pitch=Math.max(-1.5,Math.min(1.5,drag[3]+(e.clientY-drag[1])*0.01))};
cv.onpointerup=()=>drag=null;cv.onwheel=e=>{e.preventDefault();zoom*=e.deltaY<0?1.1:0.9};
function pt(fr,name){const P=W.frames[fr];
 const g=n=>{const i=KEEP.indexOf(n);return [P[3*i],P[3*i+1],P[3*i+2]]};const av=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2,(a[2]+b[2])/2];
 if(name=='KR')return av(g('r_knee_study'),g('r_mknee_study'));if(name=='KL')return av(g('L_knee_study'),g('L_mknee_study'));
 if(name=='AR')return av(g('r_ankle_study'),g('r_mankle_study'));if(name=='AL')return av(g('L_ankle_study'),g('L_mankle_study'));
 if(name=='MID_PELVIS'){const a=av(g('r.ASIS_study'),g('L.ASIS_study')),b=av(g('r.PSIS_study'),g('L.PSIS_study'));return av(a,b)}return g(name)}
function proj(p){const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
 let x=p[0]*cy-p[2]*sy, z=p[0]*sy+p[2]*cy, y=p[1]-0.9; const y2=y*cp-z*sp, z2=y*sp+z*cp; const s=zoom/(1+z2*0.12);
 return [320+x*s,320-y2*s,z2]}
function draw(){cx.clearRect(0,0,640,640);
 cx.strokeStyle='rgba(255,255,255,0.12)';cx.lineWidth=1;for(let i=-10;i<=10;i++){for(const [a,b] of [[[i*0.1,0,-1],[i*0.1,0,1]],[[-1,0,i*0.1],[1,0,i*0.1]]]){const A=proj(a),B=proj(b);cx.beginPath();cx.moveTo(A[0],A[1]);cx.lineTo(B[0],B[1]);cx.stroke()}}
 const ar=proj([-0.6,0,0]),ah=proj([-0.9,0,0]);cx.strokeStyle='rgba(255,255,255,0.4)';cx.beginPath();cx.moveTo(ar[0],ar[1]);cx.lineTo(ah[0],ah[1]);cx.stroke();cx.fillStyle='rgba(255,255,255,0.5)';cx.font='12px system-ui';cx.fillText('belt moves this way',ah[0]-20,ah[1]+16);
 const fr=Math.floor(f)%W.frames.length;const segs=SEG.map(s=>{const A=proj(pt(fr,s[0])),B=proj(pt(fr,s[1]));return [A,B,s[2],(A[2]+B[2])/2]}).sort((a,b)=>b[3]-a[3]);
 for(const [A,B,s] of segs){cx.strokeStyle=s=='R'?'#f97316':s=='L'?'#3b82f6':'#e5e7eb';cx.lineWidth=s=='T'?3:4;cx.beginPath();cx.moveTo(A[0],A[1]);cx.lineTo(B[0],B[1]);cx.stroke()}
 for(const n of KEEP){const A=proj(pt(fr,n));cx.fillStyle=n[0]=='r'||n[0]=='R'?'#fed7aa':n[0]=='L'?'#bfdbfe':'#fff';cx.beginPath();cx.arc(A[0],A[1],2.5,0,6.3);cx.fill()}
 const a=W.ang,set=(id,v)=>document.getElementById(id).textContent=v.toFixed(0)+'°';
 set('hf_r',a.hip_flexion_r[fr]);set('hf_l',a.hip_flexion_l[fr]);set('hr_r',a.hip_rotation_r[fr]);set('hr_l',a.hip_rotation_l[fr]);
 set('ha_r',a.hip_adduction_r[fr]);set('ha_l',a.hip_adduction_l[fr]);set('k_r',a.knee_angle_r[fr]);set('k_l',a.knee_angle_l[fr]);
 set('a_r',a.ankle_angle_r[fr]);set('a_l',a.ankle_angle_l[fr]);set('s_r',a.subtalar_angle_r[fr]);set('s_l',a.subtalar_angle_l[fr]);
 document.getElementById('fr').textContent='Frame '+(fr+1)+' of '+W.frames.length+' (30 fps)';
 if(play)f+=speed;requestAnimationFrame(draw)}
draw();
</script></body></html>"""
html = html.replace('__DATA__', json.dumps(data, separators=(',', ':'))).replace('__KEEP__', json.dumps(KEEP)).replace('__SEG__', json.dumps(SEG)).replace('__CHART__', chart)
open(OUT, 'w').write(html)
print('wrote', OUT, len(html) // 1024, 'KB')
