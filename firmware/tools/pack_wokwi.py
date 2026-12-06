"""Copy the flat sketch + diagram + libraries into firmware/wokwi_bundle/ for the wokwi.com web editor.

Why: the web editor wants every file at the top level. We also stamp your TEAM_ID (from the repo's .env)
into the bundle's config.h, because the web editor has no build flags. Optional: `--source plant` sets
SENSOR_SOURCE to SRC_PLANT (mode B, software-in-the-loop).
Usage: python tools/pack_wokwi.py [--source hw|plant] [--team gh-xxxx]
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
OUT = FW / "wokwi_bundle"


def team_from_env() -> str | None:
    """TEAM_ID from the repository's .env (or .env.example), if present."""
    for name in (".env", ".env.example"):
        path = FW.parent / name
        if path.is_file():
            m = re.search(r"^TEAM_ID=(\S+)", path.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1).strip("\"'")
    return None


def main(argv: list[str] | None = None) -> int:
    """Build the bundle; return 0 on success."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", choices=["hw", "plant"], default="hw")
    ap.add_argument("--team", default=None)
    args = ap.parse_args(argv)
    team = args.team or team_from_env() or "gh-change-me"

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    files = sorted(p for p in (FW / "src").iterdir() if p.suffix in {".ino", ".h", ".cpp"})
    for p in files:
        shutil.copy2(p, OUT / p.name)
    shutil.copy2(FW / "diagram.json", OUT / "diagram.json")
    shutil.copy2(FW / "libraries.txt", OUT / "libraries.txt")

    cfg = OUT / "config.h"
    text = cfg.read_text(encoding="utf-8")
    text = re.sub(r'#define TEAM_ID "[^"]*"', f'#define TEAM_ID "{team}"', text, count=1)
    src = "SRC_PLANT" if args.source == "plant" else "SRC_HW"
    text = re.sub(r"#define SENSOR_SOURCE SRC_\w+", f"#define SENSOR_SOURCE {src}", text, count=1)
    cfg.write_bytes(text.encode("utf-8"))

    print(f"wokwi bundle: {OUT} ({len(files) + 2} files, TEAM_ID={team}, SENSOR_SOURCE={src})")
    for p in sorted(OUT.iterdir()):
        print("  ", p.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
