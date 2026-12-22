"""PROTOCOL.md section 5 conformance: parse the contract's literal examples."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import Checker  # noqa: E402
from server.channels import CHANNELS, GPIO, WIRE_COLOUR_NAME  # noqa: E402
from server.protocol import (  # noqa: E402
    ProtocolError,
    parse_meta_line,
    parse_serial_line,
    serial_data_line,
    validate_data,
    validate_hello,
)

# Copied verbatim out of PROTOCOL.md section 5.
HELLO = {
    "type": "hello",
    "foot": "left",
    "fw_version": "1.0.0",
    "sample_rate_hz": 100,
    "adc_bits": 12,
    "channels": ["hallux", "met1", "met23", "met5", "midfoot", "heel"],
    "gpio": [36, 39, 34, 35, 32, 33],
    "mac": "AA:BB:CC:DD:EE:FF",
}
DATA = {
    "type": "data",
    "foot": "left",
    "samples": [
        {"seq": 1024, "t_ms": 10240, "mv": [812, 1433, 1201, 640, 310, 2104]},
        {"seq": 1025, "t_ms": 10250, "mv": [820, 1440, 1198, 644, 312, 2110]},
    ],
}
SERIAL_META = "# foot=left fw=1.0.0 rate=100 ch=hallux,met1,met23,met5,midfoot,heel"
SERIAL_DATA = "D,1024,10240,812,1433,1201,640,310,2104"


def run() -> bool:
    c = Checker("protocol (PROTOCOL.md section 5)")

    c.eq(list(CHANNELS), HELLO["channels"], "section 2 channel order matches hello example")
    c.eq(list(GPIO), HELLO["gpio"], "section 2 GPIO map matches hello example")
    c.eq(
        list(WIRE_COLOUR_NAME),
        ["White", "Yellow", "Green", "Blue", "Purple", "Grey"],
        "section 2 wire colours",
    )

    h = validate_hello(HELLO)
    c.eq(h["foot"], "left", "hello.foot")
    c.eq(h["fw_version"], "1.0.0", "hello.fw_version")
    c.eq(h["sample_rate_hz"], 100, "hello.sample_rate_hz")
    c.eq(h["adc_bits"], 12, "hello.adc_bits")
    c.eq(h["channels"], HELLO["channels"], "hello.channels")
    c.eq(h["gpio"], HELLO["gpio"], "hello.gpio")
    c.eq(h["mac"], "AA:BB:CC:DD:EE:FF", "hello.mac")

    foot, samples = validate_data(DATA)
    c.eq(foot, "left", "data.foot")
    c.eq(len(samples), 2, "data.samples length")
    c.eq(sorted(samples[0].keys()), ["mv", "seq", "t_ms"], "sample field names")
    c.eq(samples[0]["seq"], 1024, "data.samples[0].seq")
    c.eq(samples[0]["t_ms"], 10240, "data.samples[0].t_ms")
    c.eq(samples[0]["mv"], [812, 1433, 1201, 640, 310, 2104], "data.samples[0].mv")
    c.eq(samples[1]["seq"], 1025, "data.samples[1].seq")
    c.eq(samples[1]["mv"], [820, 1440, 1198, 644, 312, 2110], "data.samples[1].mv")
    c.ok(all(isinstance(v, int) for v in samples[0]["mv"]), "mv values are integers")

    c.eq(h["warnings"], [], "contract-conformant hello produces no warnings")
    odd = validate_hello({**HELLO, "gpio": [36, 39, 34, 35, 32, 99]})
    c.ok(bool(odd["warnings"]), "mismatched gpio map is flagged as a warning")

    # Rejections.
    for bad, kind, label in [
        ({"type": "data", "foot": "left", "samples": [{"seq": 1, "t_ms": 1, "mv": [1, 2, 3]}]},
         "data", "rejects short mv array"),
        ({"type": "data", "foot": "middle", "samples": []}, "data", "rejects unknown foot"),
        ({"type": "hello", "fw_version": "1.0.0"}, "hello", "rejects hello without foot"),
        ({"type": "nonsense"}, "data", "rejects unknown message type"),
    ]:
        try:
            validate_hello(bad) if kind == "hello" else validate_data(bad)
            c.ok(False, label, "no exception raised")
        except ProtocolError:
            c.ok(True, label)

    meta = parse_meta_line(SERIAL_META)
    c.eq(meta["foot"], "left", "serial meta foot")
    c.eq(meta["fw_version"], "1.0.0", "serial meta fw")
    c.eq(meta["sample_rate_hz"], 100, "serial meta rate")
    c.eq(meta["channels"], list(CHANNELS), "serial meta channel list")

    kind, payload = parse_serial_line(SERIAL_DATA)
    c.eq(kind, "data", "serial data line recognised")
    c.eq(payload["seq"], 1024, "serial seq")
    c.eq(payload["t_ms"], 10240, "serial t_ms")
    c.eq(payload["mv"], [812, 1433, 1201, 640, 310, 2104], "serial mv")

    c.eq(serial_data_line(1024, 10240, payload["mv"]), SERIAL_DATA,
         "serial_data_line round-trips exactly")
    c.eq(parse_serial_line(SERIAL_META)[0], "meta", "'#' line classified as meta")
    c.eq(parse_serial_line(""), None, "blank line ignored")
    c.eq(parse_serial_line("garbage"), None, "garbage line ignored, not fatal")
    try:
        parse_serial_line("D,1,2,3")
        c.ok(False, "rejects truncated D line")
    except ProtocolError:
        c.ok(True, "rejects truncated D line")

    return c.summary()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
