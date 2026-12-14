"""Gather licence texts of bundled components into build/licenses."""

import shutil
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "licenses"
PACKAGES = ("pillow", "numpy", "cryptography", "jpeglib", "cffi", "pyinstaller")


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "packaging" / "licenses", OUT)
    for name in PACKAGES:
        found = 0
        for entry in metadata.distribution(name).files or []:
            if ".dist-info" in str(entry) and any(k in entry.name.upper() for k in ("LICEN", "COPYING", "NOTICE")):
                target = OUT / f"{name}-{found}-{entry.name}"
                shutil.copyfile(entry.locate(), target)
                found += 1
        if not found:
            raise SystemExit(f"No licence file found for {name}")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        raise SystemExit("Python LICENSE.txt not found")
    shutil.copyfile(python_license, OUT / "Python-LICENSE.txt")
    print(f"Collected {len(list(OUT.iterdir()))} licence files")


if __name__ == "__main__":
    main()
