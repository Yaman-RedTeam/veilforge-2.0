# PyInstaller build description (one-folder, windowed).
from pathlib import Path

root = Path(SPECPATH).parent

analysis = Analysis(
    [str(root / "packaging" / "launcher.py")],
    pathex=[str(root / "src")],
    datas=[
        (str(root / "LICENSE"), "."),
        (str(root / "THIRD_PARTY_NOTICES.md"), "."),
        (str(root / "build" / "licenses"), "licenses"),
        (str(root / "src" / "veilforge" / "ui" / "assets" / "*.png"), "veilforge/ui/assets"),
    ],
    hiddenimports=["jpeglib.cjpeglib.cjpeglib_6b"],
    excludes=[
        "tkinter", "pytest", "PySide6.QtPdf", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork",
        "PIL.ImageTk", "PIL._avif", "PIL.AvifImagePlugin", "PIL._webp", "PIL.WebPImagePlugin",
    ],
)

# Qt parts a widgets-only, offline application does not use.
UNUSED = (
    "opengl32sw.dll", "qt6pdf", "qt6quick", "qt6qml", "qt6virtualkeyboard", "qt6network", "qt6opengl",
    "qpdf.dll", "/translations/", "/tls/", "/networkinformation/", "qtvirtualkeyboard", "qnetworklistmanager",
)


def used(entry):
    name = entry[0].replace("\\", "/").lower()
    if "cjpeglib_" in name and "cjpeglib_6b" not in name:
        return False
    return not any(part in name for part in UNUSED)


analysis.binaries = [e for e in analysis.binaries if used(e)]
analysis.datas = [e for e in analysis.datas if used(e)]

pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="VeilForge",
    console=False,
    upx=False,
    icon=str(root / "build" / "veilforge.ico"),
    version=str(root / "packaging" / "version_info.txt"),
)
COLLECT(exe, analysis.binaries, analysis.datas, name="VeilForge", upx=False)
