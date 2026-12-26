"""Settings: environment variables, then ~/.printq/config.json, then defaults (Creality K2 SE)."""
import json
import math
import os
import shutil
import sys
from pathlib import Path

SPACING = 5.0
MARGIN = 1.0  # bed edge; 3 mm stops two spool holders interlocking
PORT = 7431
HOST = "127.0.0.1"
OVERNIGHT_SECONDS = 8 * 3600
PACKAGE_DIR = Path(__file__).resolve().parent
PROFILES_DIR = PACKAGE_DIR / "profiles"
RUNBOOK = PACKAGE_DIR / "RUNBOOK.md"

_MAC_ORCA = "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer"


def home() -> Path:
    h = Path(os.environ.get("PRINTQ_HOME", Path.home() / ".printq"))
    for sub in ("parts", "processes", "plans"):
        (h / sub).mkdir(parents=True, exist_ok=True)
    return h


def _file() -> dict:
    p = home() / "config.json"
    return json.loads(p.read_text()) if p.exists() else {}


def set_value(key: str, value) -> None:
    data = _file()
    data[key] = value
    (home() / "config.json").write_text(json.dumps(data, indent=2))


def moonraker() -> str | None:
    """Printer's Moonraker URL, or None if not set yet."""
    url = os.environ.get("PRINTQ_MOONRAKER") or _file().get("moonraker")
    return url.rstrip("/") if url else None


def bed() -> tuple[float, float]:
    """Printable bed size (x, y) in mm; the origin is the front-left corner."""
    x, y = _file().get("bed", (220.0, 215.0))
    return float(x), float(y)


def max_z() -> float:
    return float(_file().get("max_z", 245.0))


def orca() -> str:
    """OrcaSlicer executable."""
    found = os.environ.get("PRINTQ_ORCA") or _file().get("orca")
    if found:
        return found
    if sys.platform == "darwin":
        return _MAC_ORCA
    return shutil.which("orca-slicer") or shutil.which("OrcaSlicer") or "orca-slicer"


def machine() -> Path:
    return Path(_file().get("machine") or PROFILES_DIR / "k2se-machine.json")


def filament() -> Path:
    return Path(_file().get("filament") or PROFILES_DIR / "k2se-pla.json")


def process() -> Path:
    """Process profile for jobs added without --process."""
    return Path(_file().get("process") or PROFILES_DIR / "base-process.json")


def parse_mm(text: str) -> float:
    v = float(text)
    if not (math.isfinite(v) and v > 0):
        raise ValueError(f"{text}: must be a size in mm above 0")
    return v


def parse_bed(text: str) -> tuple[float, float]:
    """'220x215' -> (220.0, 215.0)"""
    x, sep, y = text.lower().partition("x")
    if not sep:
        raise ValueError(f"{text}: bed must look like 220x215")
    return parse_mm(x), parse_mm(y)
