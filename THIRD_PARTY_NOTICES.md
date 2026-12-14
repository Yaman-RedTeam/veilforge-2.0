# Third-party notices

VEILFORGE 2.0 itself is released under the MIT License (see `LICENSE`). Windows builds also
contain the components below, each under its own licence. Full licence texts are in the
`licenses` folder of the installed or portable application.

| Component | Licence | Source |
|---|---|---|
| Qt 6 and PySide6 / Shiboken6 | LGPL-3.0 | https://code.qt.io/cgit/pyside/pyside-setup.git/ and https://download.qt.io/ |
| jpeglib | MPL-2.0 | https://github.com/martinbenes1996/jpeglib |
| libjpeg 6b (inside jpeglib) | IJG licence | https://www.ijg.org/ |
| Pillow (and the image libraries it bundles) | MIT-CMU and others | https://github.com/python-pillow/Pillow |
| NumPy | BSD-3-Clause and others | https://github.com/numpy/numpy |
| cryptography | Apache-2.0 or BSD-3-Clause | https://github.com/pyca/cryptography |
| OpenSSL (inside cryptography) | Apache-2.0 | https://www.openssl.org/ |
| cffi | MIT-0 | https://github.com/python-cffi/cffi |
| Python | PSF License | https://www.python.org/ |
| PyInstaller bootloader | GPL-2.0 with a distribution exception | https://github.com/pyinstaller/pyinstaller |

This software is based in part on the work of the Independent JPEG Group.

## Qt under the LGPL

Qt and PySide6 are used unmodified and are linked dynamically. They are separate DLL and `.pyd`
files under `_internal`, which you may replace with your own compatible builds. You may also
rebuild the whole application from source with `packaging/build.ps1`.
