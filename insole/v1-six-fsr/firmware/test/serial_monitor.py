#!/usr/bin/env python3
"""
serial_monitor.py -- zero-dependency live readout for the insole firmware.

Reads the PROTOCOL.md section 5.5 CSV stream from an ESP32 over USB and draws a
live six-channel bar graph. This exists so you can prove the hardware works
before the dashboard or the WiFi bridge exist at all.

    D,<seq>,<t_ms>,<hallux>,<met1>,<met23>,<met5>,<midfoot>,<heel>
    # foot=left fw=1.0.0 rate=100 ch=hallux,met1,met23,met5,midfoot,heel

Requires: Python 3.8+ and pyserial.   pip install pyserial

Usage:
    python3 serial_monitor.py                      # auto-detect the board
    python3 serial_monitor.py --list               # show candidate ports
    python3 serial_monitor.py --port /dev/cu.usbserial-0001
    python3 serial_monitor.py --raw                # dump raw lines, no UI
    python3 serial_monitor.py --cmd "set foot right"   # send a command first

Press Ctrl-C to stop.
"""

import argparse
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit(
        "pyserial is not installed.\n"
        "  Install it with:   python3 -m pip install pyserial\n"
    )

# Must match PROTOCOL.md section 2 channel order exactly.
CHANNELS = ["hallux", "met1", "met23", "met5", "midfoot", "heel"]
NUM_CHANNELS = len(CHANNELS)

# ADC_11db on the ESP32 covers roughly 0-3.3 V. Bars are scaled against this.
FULL_SCALE_MV = 3300

BAR_WIDTH = 44
REFRESH_HZ = 20  # how often the screen is redrawn, not the sample rate

# Candidate USB-serial chips used on ESP32 DevKitC boards and clones.
PORT_HINTS = ("usbserial", "SLAB_USBtoUART", "wchusbserial", "ttyUSB", "ttyACM",
              "usbmodem", "CP210", "CH340")


def find_port():
    """Pick the most likely ESP32 port, or None."""
    ports = list(list_ports.comports())
    for p in ports:
        if any(h.lower() in p.device.lower() for h in PORT_HINTS):
            return p.device
    for p in ports:
        desc = f"{p.description} {p.manufacturer or ''}".lower()
        if any(h.lower() in desc for h in ("cp210", "ch340", "silicon labs",
                                           "wch", "ftdi", "espressif")):
            return p.device
    return None


def list_serial_ports():
    ports = list(list_ports.comports())
    if not ports:
        print("No serial ports found. Is the board plugged in with a DATA "
              "cable (not a charge-only cable)?")
        return
    print("Available serial ports:")
    for p in ports:
        print(f"  {p.device:28}  {p.description}")


def bar(mv, width=BAR_WIDTH):
    """Render one channel as a text bar, scaled against full scale."""
    frac = max(0.0, min(1.0, mv / FULL_SCALE_MV))
    filled = int(round(frac * width))
    return "#" * filled + "." * (width - filled)


class Stats:
    def __init__(self):
        self.lines = 0
        self.bad = 0
        self.gaps = 0
        self.missing = 0
        self.last_seq = None
        self.lo = [None] * NUM_CHANNELS
        self.hi = [None] * NUM_CHANNELS
        self.t0 = time.time()
        self.rate_window = []

    def update(self, seq, mv):
        self.lines += 1
        if self.last_seq is not None:
            delta = (seq - self.last_seq) & 0xFFFFFFFF
            if delta != 1:
                self.gaps += 1
                if 1 < delta < 100000:
                    self.missing += delta - 1
        self.last_seq = seq
        for i, v in enumerate(mv):
            if self.lo[i] is None or v < self.lo[i]:
                self.lo[i] = v
            if self.hi[i] is None or v > self.hi[i]:
                self.hi[i] = v
        now = time.time()
        self.rate_window.append(now)
        cutoff = now - 2.0
        while self.rate_window and self.rate_window[0] < cutoff:
            self.rate_window.pop(0)

    @property
    def hz(self):
        if len(self.rate_window) < 2:
            return 0.0
        span = self.rate_window[-1] - self.rate_window[0]
        return (len(self.rate_window) - 1) / span if span > 0 else 0.0


def parse_header(line, meta):
    """Pull foot/fw/rate out of a `# key=value ...` comment line."""
    for token in line.lstrip("#").strip().split():
        if "=" in token:
            k, _, v = token.partition("=")
            if k in ("foot", "fw", "rate", "mac", "transport"):
                meta[k] = v


def draw(meta, stats, mv, header_note):
    out = []
    out.append("\033[H\033[J")  # cursor home + clear screen
    out.append("  INSOLE SERIAL MONITOR   "
               f"foot={meta.get('foot','?'):5}  fw={meta.get('fw','?'):6}  "
               f"rate={meta.get('rate','?')} Hz\n")
    out.append(f"  mac={meta.get('mac','?')}   "
               f"measured={stats.hz:6.1f} Hz   samples={stats.lines}\n")
    out.append("  " + "-" * (BAR_WIDTH + 34) + "\n")
    for i, name in enumerate(CHANNELS):
        v = mv[i] if mv else 0
        lo = stats.lo[i] if stats.lo[i] is not None else 0
        hi = stats.hi[i] if stats.hi[i] is not None else 0
        out.append(f"  {name:>8} {v:5d} mV |{bar(v)}| "
                   f"min{lo:5d} max{hi:5d}\n")
    out.append("  " + "-" * (BAR_WIDTH + 34) + "\n")
    out.append(f"  seq gaps={stats.gaps}  samples missing={stats.missing}  "
               f"unparsable lines={stats.bad}\n")
    if header_note:
        out.append(f"  last note: {header_note[:90]}\n")
    out.append("\n  Press each sensor in turn -- its bar should rise.\n")
    out.append("  A bar pinned at max that never moves usually means that "
               "channel is not wired\n  (input-only pins float high with "
               "nothing connected).\n")
    out.append("  Ctrl-C to quit.\n")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="serial port (auto-detected if omitted)")
    ap.add_argument("--baud", type=int, default=115200,
                    help="baud rate (default 115200, set by PROTOCOL.md)")
    ap.add_argument("--list", action="store_true", help="list serial ports and exit")
    ap.add_argument("--raw", action="store_true",
                    help="print raw lines instead of the bar display")
    ap.add_argument("--cmd", action="append", default=[],
                    help="send a firmware command on connect (repeatable), "
                         "e.g. --cmd 'set foot right'")
    args = ap.parse_args()

    if args.list:
        list_serial_ports()
        return 0

    port = args.port or find_port()
    if not port:
        print("Could not auto-detect the board.\n")
        list_serial_ports()
        print("\nRe-run with:  python3 serial_monitor.py --port <device>")
        return 1

    try:
        ser = serial.Serial(port, args.baud, timeout=0.2)
    except serial.SerialException as exc:
        print(f"Could not open {port}: {exc}")
        print("\nIf the Arduino IDE Serial Monitor is open, close it first -- "
              "only one program can hold the port.")
        return 1

    print(f"Connected to {port} at {args.baud} baud. Waiting for data...")
    # The ESP32 resets when the port opens (DTR/RTS); give it a moment to boot.
    time.sleep(0.5)
    ser.reset_input_buffer()

    # Ask for the `# foot=... fw=... rate=...` header straight away rather than
    # waiting up to 10 s for the firmware's periodic repeat.
    ser.write(b"header\n")

    for c in args.cmd:
        ser.write((c + "\n").encode("utf-8"))
        print(f"  sent: {c}")
        time.sleep(0.2)

    meta = {}
    stats = Stats()
    last_mv = [0] * NUM_CHANNELS
    header_note = ""
    last_draw = 0.0

    try:
        while True:
            raw = ser.readline()
            if not raw:
                # No data. Still refresh so the Hz readout decays visibly.
                if not args.raw and time.time() - last_draw > 1.0 / REFRESH_HZ:
                    last_draw = time.time()
                    draw(meta, stats, last_mv, header_note)
                continue

            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue

            if args.raw:
                print(line)
                continue

            if line.startswith("#"):
                parse_header(line, meta)
                header_note = line.lstrip("# ").strip()
                continue

            if not line.startswith("D,"):
                stats.bad += 1
                continue

            parts = line.split(",")
            # D + seq + t_ms + 6 channels
            if len(parts) != 3 + NUM_CHANNELS:
                stats.bad += 1
                continue
            try:
                seq = int(parts[1])
                mv = [int(x) for x in parts[3:]]
            except ValueError:
                stats.bad += 1
                continue

            stats.update(seq, mv)
            last_mv = mv

            now = time.time()
            if now - last_draw > 1.0 / REFRESH_HZ:
                last_draw = now
                draw(meta, stats, last_mv, header_note)

    except KeyboardInterrupt:
        print("\n\nStopped.")
        if stats.lines:
            print(f"  {stats.lines} samples, {stats.hz:.1f} Hz, "
                  f"{stats.gaps} sequence gaps, {stats.bad} unparsable lines.")
            for i, name in enumerate(CHANNELS):
                print(f"  {name:>8}: min {stats.lo[i]} mV   max {stats.hi[i]} mV")
        else:
            print("  No data lines received. Check the baud rate (115200) and "
                  "that `stream on` is set.")
        return 0
    finally:
        ser.close()


if __name__ == "__main__":
    sys.exit(main())
