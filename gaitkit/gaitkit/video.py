"""Browser-playable H.264 video writing (libx264, yuv420p, faststart) through an ffmpeg pipe."""
from __future__ import annotations

import shutil
import subprocess

import numpy as np


def ffmpeg_exe():
    exe = shutil.which('ffmpeg')
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise RuntimeError('ffmpeg not found. Install it (macOS: brew install ffmpeg; Windows: winget install ffmpeg) '
                           'or run: pip install imageio-ffmpeg')


class H264Writer:
    def __init__(self, path, fps, size, crf=23):
        w, h = size
        if w % 2 or h % 2:
            raise ValueError('frame width and height must be even for yuv420p')
        self.size = (w, h)
        self.proc = subprocess.Popen(
            [ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}',
             '-r', f'{fps:.3f}', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf),
             '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)],
            stdin=subprocess.PIPE)
        self.n = 0

    def write(self, frame: np.ndarray):
        if frame.shape[1] != self.size[0] or frame.shape[0] != self.size[1]:
            raise ValueError(f'frame size {frame.shape[1]}x{frame.shape[0]} != {self.size}')
        self.proc.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
        self.n += 1

    def close(self):
        self.proc.stdin.close()
        rc = self.proc.wait()
        if rc != 0:
            raise RuntimeError(f'ffmpeg exited with code {rc}')


def excerpt(src, dst, seconds=10.0, start=0.0):
    """Copy a short H.264 excerpt (re-encoded small) for embedding in a single-file report."""
    subprocess.run([ffmpeg_exe(), '-y', '-loglevel', 'error', '-ss', f'{start:.2f}', '-i', str(src), '-t', f'{seconds:.2f}',
                    '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '30',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', str(dst)], check=True)
