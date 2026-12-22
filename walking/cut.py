"""Cut synced, matched clips from the originals: clips/<segment>_<side|rear>.mp4 at 1080x1920, 30 fps.
Both clips of a pair start at the same instant. usage: cut.py [segment ...]   (default: all; existing clips are kept)"""
import json
import os
import subprocess
import sys

from session import ROOT, load

cfg = load()
out = ROOT / 'clips'
out.mkdir(exist_ok=True)
for seg in sys.argv[1:] or cfg['segments']:
    s = cfg['segments'][seg]
    cond = cfg['conditions'][s['condition']]
    for cam in ('side', 'rear'):
        dst = out / f'{seg}_{cam}.mp4'
        if dst.exists():
            print('exists', dst.name); continue
        start = s['start_s'] + (cond['rear_minus_side_s'] if cam == 'rear' else 0.0)
        if start < 0:
            raise SystemExit(f'{seg}: the {cam} camera was not recording yet (starts at {start:.2f} s). Move start_s later.')
        tmp = str(dst) + '.part.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{start:.3f}', '-i', str(ROOT / cond[cam]), '-t', f"{s['duration_s']:.3f}", '-an',
                        '-vf', 'scale=1080:1920,fps=30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                        '-movflags', '+faststart', tmp], check=True)
        os.replace(tmp, dst); print('done', dst.name)
json.dump(dict(conditions=cfg['conditions'], segments=cfg['segments'], fps=30, size='1080x1920'), open(out / 'manifest.json', 'w'), indent=1)
