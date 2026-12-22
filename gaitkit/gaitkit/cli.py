"""gaitkit command line.

  gaitkit init SESSION [--board letter|tabloid] [--op R] [--height 1.78]
  gaitkit run SESSION [--force] [analyze options]          (Pose2Sim on your laptop, then analyze)
  gaitkit analyze SESSION                                   (from existing Pose2Sim outputs, no model weights)
  gaitkit analyze --trc X.trc [--mot X.mot] [--side-video V --side-json DIR] [--rear-video V --rear-json DIR]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from gaitkit import __version__


def _analyze_args(p):
    p.add_argument('--op', choices=['R', 'L'], help='operated side (default: from gaitkit.toml, else R)')
    p.add_argument('--out', help='report folder (default: SESSION/report)')
    p.add_argument('--reference', help='CSV of reference curves (see gaitkit/reference.py); default approximate textbook')
    p.add_argument('--flag-ref', choices=['self', 'textbook'], default='self',
                   help='what the red flags in the video compare against (default: your other leg)')
    p.add_argument('--no-video', action='store_true', help='skip the overlay videos')
    p.add_argument('--embed', action='store_true', help='also inline a 10 s video excerpt so report.html is a single file')
    p.add_argument('--max-frames', type=int, help='limit rendered frames (quick look)')
    p.add_argument('--speed', help='treadmill speed, e.g. "2.5 mph"')
    p.add_argument('--footwear', help='e.g. "shoes" or "barefoot"')


def main(argv=None):
    ap = argparse.ArgumentParser(prog='gaitkit', description='Two-phone treadmill gait analysis on top of Pose2Sim.')
    ap.add_argument('--version', action='version', version=__version__)
    sub = ap.add_subparsers(dest='cmd', required=True)

    pi = sub.add_parser('init', help='create a Pose2Sim session folder and Config.toml')
    pi.add_argument('session')
    pi.add_argument('--board', choices=['letter', 'tabloid'], default='letter')
    pi.add_argument('--op', choices=['R', 'L'], default='R')
    pi.add_argument('--height', default='auto', help='your height in metres (more stable than auto)')
    pi.add_argument('--speed'); pi.add_argument('--footwear')
    pi.add_argument('--overwrite', action='store_true')

    pr = sub.add_parser('run', help='run Pose2Sim on the session, then analyze')
    pr.add_argument('session')
    pr.add_argument('--force', action='store_true', help='redo Pose2Sim steps even if outputs exist')
    pr.add_argument('--board', choices=['letter', 'tabloid'], help='default: from gaitkit.toml')
    _analyze_args(pr)

    pa = sub.add_parser('analyze', help='analyze existing Pose2Sim outputs (no pose model needed)')
    pa.add_argument('session', nargs='?', help='Pose2Sim session folder (auto-finds trc, mot, videos, json)')
    pa.add_argument('--trc'); pa.add_argument('--mot')
    pa.add_argument('--side-video'); pa.add_argument('--side-json')
    pa.add_argument('--rear-video'); pa.add_argument('--rear-json')
    pa.add_argument('--side-offset', type=int, help='video frame = TRC Frame# + offset (default: auto)')
    pa.add_argument('--rear-offset', type=int)
    pa.add_argument('--json-numbering', choices=['synced', 'video'], help='JSON numbers follow TRC Frame# (synced) or the raw video')
    _analyze_args(pa)

    a = ap.parse_args(argv)
    try:
        if a.cmd == 'init':
            from gaitkit.pose2sim_project import init_session, BOARDS
            cfg = init_session(a.session, a.board, a.height, a.op, a.speed, a.footwear, a.overwrite)
            print(f'Created {cfg}\nBoard: {BOARDS[a.board]["desc"]}\nNext: put your clips where {Path(a.session) / "README_STEPS.txt"} says, then run:\n  gaitkit run {a.session}')
        elif a.cmd == 'run':
            from gaitkit.pose2sim_project import run_pose2sim, load_meta
            meta = load_meta(a.session)
            board = a.board or meta.get('board', 'letter')
            t0 = time.time()
            run_pose2sim(a.session, board=board, force=a.force)
            print(f'Pose2Sim finished in {(time.time() - t0) / 60:.1f} min')
            a.trc = a.mot = a.side_video = a.side_json = a.rear_video = a.rear_json = None
            a.side_offset = a.rear_offset = a.json_numbering = None
            analyze(a)
        else:
            analyze(a)
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as e:
        print(f'\ngaitkit: {e}', file=sys.stderr)
        sys.exit(2)


def analyze(a):
    from gaitkit import analysis, recommend, report
    from gaitkit.reference import Reference
    from gaitkit.pose2sim_project import find_outputs, cam_json_dir, cam_video, camera_offset, load_meta

    log = []
    def say(msg):
        print(msg); log.append(msg)

    session = Path(a.session) if a.session else None
    meta = load_meta(session) if session else {}
    op = a.op or meta.get('operated_side', 'R')
    trc, mot = (Path(a.trc) if a.trc else None), (Path(a.mot) if a.mot else None)
    if session and not trc:
        o = find_outputs(session)
        trc, mot = o['trc'], mot or o['mot']
    if trc is None:
        raise FileNotFoundError('No .trc found. Give a session folder with pose-3d/, or --trc.')
    out_dir = Path(a.out) if a.out else ((session / 'report') if session else trc.parent / 'report')
    out_dir.mkdir(parents=True, exist_ok=True)
    say(f'TRC: {trc}')
    say(f'MOT: {mot or "none (planar angles)"}')
    reference = Reference.from_csv(a.reference) if a.reference else Reference.textbook()
    trial = analysis.read_trc(trc)
    mot_data = None
    if mot:
        try:
            mot_data = analysis.read_mot(mot)
        except Exception as e:
            say(f'Could not use {mot} ({e}); falling back to planar angles.')
    out = analysis.analyse(trial, mot_data, reference)
    recs = recommend.recommendations(out['metrics'], op)
    report.save_results(out, recs, out_dir, op)
    for n in out['notes']:
        say('note: ' + n)

    videos = {}
    if not a.no_video:
        from gaitkit.render import render
        side_cam, rear_cam = meta.get('side_cam', 'cam01'), meta.get('rear_cam', 'cam02')
        jobs = []
        for label, cam, v, j, off, panel in (('Side camera', side_cam, a.side_video, a.side_json, a.side_offset, True),
                                             ('Rear camera', rear_cam, a.rear_video, a.rear_json, a.rear_offset, False)):
            numbering = a.json_numbering
            if session and not v:
                v = cam_video(session, cam)
            if session and not j:
                j, numbering_auto = cam_json_dir(session, cam)
                numbering = numbering or numbering_auto
            if off is None:
                off = camera_offset(session, cam) if session else 0
            if v and j:
                jobs.append((label, Path(v), Path(j), off, numbering or 'synced', panel))
            elif v or j:
                say(f'{label}: need both a video and its pose JSON folder; skipped.')
        for label, v, j, off, numbering, panel in jobs:
            name = ('overlay_side.mp4' if panel else 'overlay_rear.mp4')
            t0 = time.time()
            st = render(out, v, j, out_dir / name, op=op, offset=off, json_numbering=numbering, panel=panel,
                        flag_ref=a.flag_ref, reference=reference, title=label, max_frames=a.max_frames)
            say(f'{label}: {name} ({st["written"]} frames, offset {off}, json {numbering}; '
                f'missing video {st["no_video"]}, missing json {st["no_json"]}, no person {st["no_person"]}) in {time.time() - t0:.0f} s')
            videos[label] = name
        if a.embed and videos:
            from gaitkit.video import excerpt
            first = next(iter(videos))
            ex = out_dir / 'excerpt.mp4'
            excerpt(out_dir / videos[first], ex, 10)
            videos = {f'{first} (10 s excerpt, embedded)': report.data_uri(ex), **videos}
    rmeta = dict(speed=a.speed or meta.get('speed'), footwear=a.footwear or meta.get('footwear'))
    path = report.write_report(out, recs, op, reference, out_dir, videos, rmeta, log)
    say(f'\nReport: {path}')
    top = recs['items'][:3]
    if top:
        say('Top focus areas: ' + '; '.join(f'{i + 1}. {t["title"]}' for i, t in enumerate(top)))
    return path


if __name__ == '__main__':
    main()
