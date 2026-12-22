"""Wire-format parsing and validation, straight from PROTOCOL.md section 5.

Kept separate from transport so the same code validates WebSocket JSON and
serial CSV, and so the tests can exercise the contract's literal examples.
"""

from __future__ import annotations

from .channels import CHANNELS, N_CH

VALID_FEET = ("left", "right")


class ProtocolError(ValueError):
    pass


def validate_hello(msg: dict) -> dict:
    """Check a section 5.1 `hello`. Returns a normalised copy.

    Only `foot` is strictly required; everything else is reported as-is so a
    firmware that omits an optional field still connects (and the UI shows the
    gap) rather than being silently rejected.
    """
    if msg.get("type") != "hello":
        raise ProtocolError("not a hello frame")
    foot = msg.get("foot")
    if foot not in VALID_FEET:
        raise ProtocolError(f"hello.foot must be 'left' or 'right', got {foot!r}")
    out = {
        "type": "hello",
        "foot": foot,
        "fw_version": msg.get("fw_version"),
        "sample_rate_hz": msg.get("sample_rate_hz"),
        "adc_bits": msg.get("adc_bits"),
        "channels": msg.get("channels"),
        "gpio": msg.get("gpio"),
        "mac": msg.get("mac"),
    }
    warnings = []
    ch = msg.get("channels")
    if isinstance(ch, list) and list(ch) != list(CHANNELS):
        warnings.append(
            f"channel order {ch} does not match the contract {list(CHANNELS)}"
        )
    gp = msg.get("gpio")
    if isinstance(gp, list) and list(gp) != [36, 39, 34, 35, 32, 33]:
        warnings.append(f"gpio map {gp} does not match the contract [36,39,34,35,32,33]")
    out["warnings"] = warnings
    return out


def validate_data(msg: dict) -> tuple[str, list[dict]]:
    """Check a section 5.2 `data` frame. Returns (foot, samples)."""
    if msg.get("type") != "data":
        raise ProtocolError("not a data frame")
    foot = msg.get("foot")
    if foot not in VALID_FEET:
        raise ProtocolError(f"data.foot must be 'left' or 'right', got {foot!r}")
    samples = msg.get("samples")
    if not isinstance(samples, list):
        raise ProtocolError("data.samples must be a list")
    out = []
    for s in samples:
        if not isinstance(s, dict):
            continue
        mv = s.get("mv")
        if not isinstance(mv, (list, tuple)) or len(mv) != N_CH:
            raise ProtocolError(
                f"each sample needs exactly {N_CH} mv values in order {list(CHANNELS)}"
            )
        out.append(
            {"seq": int(s.get("seq") or 0), "t_ms": int(s.get("t_ms") or 0),
             "mv": [int(round(float(v))) for v in mv]}
        )
    return foot, out


# ----------------------------------------------------------------- serial ---
#   # foot=left fw=1.0.0 rate=100 ch=hallux,met1,met23,met5,midfoot,heel
#   D,1024,10240,812,1433,1201,640,310,2104


def parse_meta_line(line: str) -> dict:
    """Parse a '#' metadata comment into a hello-shaped dict."""
    body = line.lstrip("#").strip()
    kv: dict[str, str] = {}
    for tok in body.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip()] = v.strip()
    out: dict = {"type": "hello"}
    if "foot" in kv and kv["foot"] in VALID_FEET:
        out["foot"] = kv["foot"]
    if "fw" in kv:
        out["fw_version"] = kv["fw"]
    if "fw_version" in kv:
        out["fw_version"] = kv["fw_version"]
    if "rate" in kv:
        try:
            out["sample_rate_hz"] = int(kv["rate"])
        except ValueError:
            pass
    if "ch" in kv:
        out["channels"] = [c for c in kv["ch"].split(",") if c]
    if "mac" in kv:
        out["mac"] = kv["mac"]
    if "adc_bits" in kv:
        try:
            out["adc_bits"] = int(kv["adc_bits"])
        except ValueError:
            pass
    out["_raw"] = body
    return out


def parse_serial_line(line: str) -> tuple[str, dict] | None:
    """Parse one serial line.

    Returns ("meta", hello-ish dict), ("data", {"seq","t_ms","mv"}) or None for
    blank / unrecognised lines.
    """
    line = line.strip()
    if not line:
        return None
    if line.startswith("#"):
        return ("meta", parse_meta_line(line))
    parts = [p.strip() for p in line.split(",")]
    if parts[0].upper() != "D":
        return None
    if len(parts) != 3 + N_CH:
        raise ProtocolError(
            f"data line needs D,seq,t_ms + {N_CH} mv values ({3 + N_CH} fields), "
            f"got {len(parts)}: {line!r}"
        )
    try:
        seq = int(parts[1])
        t_ms = int(parts[2])
        mv = [int(float(p)) for p in parts[3:]]
    except ValueError as exc:
        raise ProtocolError(f"non-numeric field in {line!r}") from exc
    return ("data", {"seq": seq, "t_ms": t_ms, "mv": mv})


def serial_meta_line(foot: str, fw: str = "1.0.0", rate: int = 100) -> str:
    return f"# foot={foot} fw={fw} rate={rate} ch={','.join(CHANNELS)}"


def serial_data_line(seq: int, t_ms: int, mv: list[int]) -> str:
    return "D," + ",".join(str(int(v)) for v in [seq, t_ms, *mv])
