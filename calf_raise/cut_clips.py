"""Cut one synced clip per exercise and camera from the original recordings (both clips of a pair start at the same instant).
usage: cut_clips.py <originals_dir> <results.json> <out_dir> <budget_s>"""
import sys, os, json, subprocess, time
from segments import OFFSET_IPHONE_MINUS_IPAD as OFF, SRC
src, resf, out, budget = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]); T0 = time.time(); os.makedirs(out, exist_ok=True)
S = json.load(open(resf))['segments']; man = {}
VIEWS = {'A': {'iphone': 'rear45', 'ipad': 'rear'}, 'B': {'iphone': 'rear', 'ipad': 'side'}, 'C': {'iphone': 'rear', 'ipad': 'side'}}
for name, s in S.items():
    if not s['reps']: continue
    ses = name[0]; a = max(0, s['reps'][0]['t0']-2.0); d = s['reps'][-1]['t1']+2.0-a
    what = 'both_feet' if s['kind'] == 'two' else 'single_' + ('right' if s['stance'] == 'R' else 'left')
    for cam in ('iphone', 'ipad'):
        view = VIEWS[ses][cam]
        if name == 'A3': view = {'iphone': 'front45', 'ipad': 'side'}[cam]
        fn = f'{name}_{what}_{view}_{cam}.mp4'; man[fn] = dict(segment=name, camera=cam, view=view, source=SRC[(ses, cam)], synced_start_s=round(a, 3), duration_s=round(d, 3))
        if os.path.exists(f'{out}/{fn}'): continue
        if time.time()-T0 > budget-d*1.3: print('budget'); json.dump(man, open(f'{out}/manifest.partial.json', 'w'), indent=1); sys.exit(0)
        st = a+(OFF[ses] if cam == 'iphone' else 0.0)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{st:.3f}', '-i', f'{src}/{SRC[(ses, cam)]}', '-t', f'{d:.3f}', '-an', '-vf', 'scale=1080:1920', '-c:v', 'libx264',
                        '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', f'{out}/{fn}.part.mp4'], check=True)
        os.replace(f'{out}/{fn}.part.mp4', f'{out}/{fn}'); print('done', fn, round(time.time()-T0), flush=True)
json.dump(dict(note='Each pair of clips (same segment) starts at the same instant; sync from audio cross-correlation.', offsets_iphone_minus_ipad_s=OFF, clips=man), open(f'{out}/manifest.json', 'w'), indent=1)
print('ALLDONE')
