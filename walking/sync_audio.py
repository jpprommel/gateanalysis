"""Time offset between two recordings of the same event, from their sound tracks.

  python sync_audio.py side.MOV rear.MOV

Prints rear_minus_side_s: an event at time t in the side file is at t + rear_minus_side_s in the rear file.
Coarse pass: onset envelopes at 400 Hz over the whole recording. Fine pass: whitened raw audio at 8 kHz near the coarse lag.
The coarse pass is needed because raw audio alone gives several near-equal peaks. The answer is checked on each half separately;
if the halves disagree, do not use it.
"""
import argparse
import subprocess
import sys

import numpy as np
from scipy.signal import fftconvolve

SR = 8000


def audio(path):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                       capture_output=True)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float64)
    if r.returncode or len(x) < SR:
        raise SystemExit(f'{path}: no usable sound track. {r.stderr.decode()[-200:]}')
    return x


def envelope(x):
    d = np.abs(np.diff(x, prepend=x[0]))
    k = SR // 100                                    # 10 ms
    d = np.convolve(d, np.ones(k) / k, 'same')[::SR // 400]
    return (d - d.mean()) / (d.std() + 1e-9)


def lag(a, b):
    """samples to add to an index in a to land on the same event in b, and peak sharpness"""
    c = fftconvolve(b, a[::-1])
    i = int(np.argmax(c))
    far = np.abs(np.arange(len(c)) - i) > 40
    return i - (len(a) - 1), float(c[i] / (np.abs(c[far]).max() + 1e-9))


def whiten(x):
    n = 1 << int(np.ceil(np.log2(len(x))))
    F = np.fft.rfft(x - x.mean(), n)
    return np.fft.irfft(F / (np.abs(F) + 1e-3 * np.abs(F).max()), n)[:len(x)]


def offset(a, b):
    coarse, sharp = lag(envelope(a), envelope(b))
    coarse *= SR // 400
    # fine: the overlapping part, up to 60 s from its middle, +/- 50 ms around the coarse lag
    s, e = max(0, -coarse), min(len(a), len(b) - coarse)
    if e - s < SR:
        raise SystemExit('The recordings barely overlap at the best match; they are probably not of the same event.')
    mid, half = (s + e) // 2, min(e - s, 60 * SR) // 2
    A, B = whiten(a[mid - half:mid + half]), whiten(b[mid - half + coarse:mid + half + coarse])
    w = SR // 20
    c = fftconvolve(B, A[::-1])[len(A) - 1 - w:len(A) + w]
    return (coarse + int(np.argmax(c)) - w) / SR, sharp


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('side'); ap.add_argument('rear')
    ap.add_argument('--max-disagree-ms', type=float, default=20)
    p = ap.parse_args()
    a, b = audio(p.side), audio(p.rear)
    off, sharp = offset(a, b)
    print(f'rear_minus_side_s = {off:.3f}   (peak is {sharp:.1f}x the next best)')
    # each half of the side recording against the whole rear recording
    h = len(a) // 2
    o1 = offset(a[:h], b)[0]
    o2 = offset(a[h:], b)[0] + h / SR * -1
    print(f'first half {o1:.3f} s, second half {o2:.3f} s')
    if max(abs(o1 - off), abs(o2 - off)) * 1000 > p.max_disagree_ms:
        print('The halves disagree. Do not trust this offset: look for a pause in one recording, or sync on a visible event.', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
