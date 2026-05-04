#!/usr/bin/env python3
"""Check Python and CARLA API compatibility for this project."""

from __future__ import annotations

import argparse
import glob
import os
import sys
from pathlib import Path


DEFAULT_CARLA_ROOT = Path(r"D:\Software\CARLA_0.9.13\WindowsNoEditor")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--carla-root",
        default=os.environ.get("CARLA_ROOT", str(DEFAULT_CARLA_ROOT)),
        help="Directory containing CarlaUE4.exe.",
    )
    return parser.parse_args()


def add_carla_egg(carla_root: Path) -> Path | None:
    py_tag = f"{sys.version_info.major}.{sys.version_info.minor}"
    platform_tag = "win-amd64" if os.name == "nt" else "linux-x86_64"
    dist_dir = carla_root / "PythonAPI" / "carla" / "dist"
    pattern = str(dist_dir / f"carla-*py{py_tag}-{platform_tag}.egg")
    matches = sorted(glob.glob(pattern))
    if not matches:
        return None
    egg = Path(matches[0])
    sys.path.insert(0, str(egg))
    return egg


def main() -> int:
    args = parse_args()
    carla_root = Path(args.carla_root)

    print("Python executable:", sys.executable)
    print("Python version:", sys.version.split()[0])
    print("CARLA root:", carla_root)

    if sys.version_info[:2] != (3, 7):
        print("ERROR: CARLA 0.9.13 Windows package requires Python 3.7 for the bundled API.")
        return 2

    egg = add_carla_egg(carla_root)
    if egg is None:
        print("ERROR: Matching CARLA egg was not found under PythonAPI/carla/dist.")
        return 3

    print("CARLA egg:", egg)

    try:
        import carla  # type: ignore
    except ImportError as exc:
        print("ERROR: failed to import carla:", exc)
        return 4

    print("CARLA module:", carla)
    print("Environment check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
