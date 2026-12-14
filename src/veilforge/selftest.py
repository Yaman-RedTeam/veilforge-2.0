"""End-to-end check used to verify a packaged build: ``VeilForge.exe --selftest out.txt``."""

from __future__ import annotations

import tempfile
import traceback
from pathlib import Path

import numpy as np
from PIL import Image

from . import __version__
from .core.forensics import analyze
from .core.reports import write_report
from .core.stego import embed, embed_file, extract, reveal
from .resources import read_notice
from .ui.art import Hero
from .ui.main_window import NAVIGATION, MainWindow


def run(output: str) -> int:
    lines, failures = [f"VEILFORGE {__version__} self-test"], 0

    def check(name, function):
        nonlocal failures
        try:
            function()
            lines.append(f"PASS {name}")
        except Exception:
            failures += 1
            lines.append(f"FAIL {name}\n{traceback.format_exc()}")

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        y, x = np.mgrid[0:200, 0:260]
        noise = np.random.default_rng(1).normal(0, 3, (200, 260, 3))
        pixels = np.clip(np.stack([x, y, (x + y) // 2], axis=2) % 256 + noise, 0, 255).astype(np.uint8)
        for suffix in ("png", "bmp", "tif", "jpg"):
            source, target = folder / f"in.{suffix}", folder / f"out.{suffix}"

            def round_trip(source=source, target=target):
                Image.fromarray(pixels).save(source)
                embed(source, target, "self-test ✓", "self-test-password")
                assert extract(target, "self-test-password") == "self-test ✓"

            check(f"hide and extract {suffix}", round_trip)
        for attach, name in ((False, "hide a file in pixels"), (True, "attach a file")):

            def file_trip(attach=attach):
                secret, target = folder / "secret.bin", folder / "with-file.png"
                secret.write_bytes(bytes(range(256)) * 4)
                embed_file(folder / "in.png", target, secret, "self-test-password", attach=attach)
                assert reveal(target, "self-test-password").data == secret.read_bytes()

            check(name, file_trip)
        for fmt in ("json", "html", "pdf"):

            def report(fmt=fmt):
                path = write_report(analyze(folder / "out.jpg"), folder / f"r.{fmt}", fmt)
                assert path.stat().st_size > 500

            check(f"{fmt} report", report)

        def window():
            main = MainWindow()
            for key, _ in NAVIGATION:
                main.navigate(key)
                main.pages[key].grab()

        check("all pages render", window)

        def banner():
            hero = Hero()
            assert not hero.image.isNull()

        check("banner image bundled", banner)

        def notices():
            assert "MIT" in read_notice("LICENSE") and "PySide6" in read_notice("THIRD_PARTY_NOTICES.md")

        check("licence files bundled", notices)
    lines.append("RESULT: " + ("OK" if not failures else f"{failures} FAILED"))
    Path(output).write_text("\n".join(lines), encoding="utf-8")
    return 1 if failures else 0
