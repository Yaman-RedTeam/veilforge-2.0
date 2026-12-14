# VEILFORGE 2.0

**Steganography and image forensics for Windows.**
**DEVELOPED BY YAMAN.REDTEAM**

Hide encrypted text and files inside images, recover them, and examine images for signs of hidden data.
Everything runs on your computer; the app makes no network connections.

![Dashboard](docs/screenshots/dashboard.png)

## Features

- **Hide and extract messages** in PNG, BMP, TIFF and JPEG, protected by a password.
- **Hide files** too: documents, photos, audio, video or anything else.
- **Image forensics:** SHA-256, entropy, bit planes, colour channels, metadata and GPS, file
  structure, appended or embedded files, and statistical steganalysis.
- **Reports** in PDF, HTML and JSON, with optional redaction of identifying details.

| | |
|---|---|
| ![Hide message](docs/screenshots/hide.png) | ![Forensics](docs/screenshots/forensics.png) |
| ![Bit plane](docs/screenshots/bitplane.png) | ![Metadata](docs/screenshots/metadata.png) |
| ![Extract message](docs/screenshots/extract.png) | ![Reports](docs/screenshots/reports.png) |

## Install

Download from this repository's **Releases** page. Python is not needed.

| File | Use |
|---|---|
| `VeilForge-2.1.0-Setup-x64.exe` | Installer (no administrator rights needed) |
| `VeilForge-2.1.0-Portable-x64.zip` | Unzip anywhere and run `VeilForge\VeilForge.exe` |
| `SHA256SUMS.txt` | Checksums for both downloads |

**Windows will warn you.** The builds are not code-signed, so SmartScreen shows "Windows protected
your PC". Check the download first, then choose **More info → Run anyway**:

```powershell
Get-FileHash .\VeilForge-2.1.0-Setup-x64.exe -Algorithm SHA256
```

The result must match the line in `SHA256SUMS.txt`.

**Requirements:** 64-bit Windows 11, or Windows 10 version 1809 or later. Version 2.1.0 has been
tested on Windows 11 only.

The portable version keeps its settings in `%LOCALAPPDATA%\VeilForge2`, the same place as the
installed one.

## Use

**Hide a message:** open *Hide Message*, choose an image, type the text, enter a password of at
least 8 characters twice, and save the new image. The original is not changed.

**Hide a file:** in *Hide Message*, switch to *File*, choose the file, then pick how to store it:

| Method | Size | Noticeable? |
|---|---|---|
| **Inside the pixels** | Small. A 1920×1080 PNG holds about 380 KB, the same picture as JPEG about 17 KB; 8 MB at most | Harder to notice |
| **Attach to the image file** | Up to 200 MB, so video fits | Easy: the file grows, and *Image Forensics* reports hidden data |

**Extract it:** open *Extract Message*, choose the image and enter the password. A recovered file is
only written to disk when you choose *Save file…*, and is never opened for you.

**Examine an image:** open *Image Forensics* and choose a file. *Bit Plane*, *Metadata* and
*Reports* then work on the same image.

`Ctrl+1` to `Ctrl+9` switch between pages. Animations can be turned off in *Settings*.

Images are limited to 40 megapixels and 256 MB, text messages to 1 MB and attached files to 200 MB.

## Limits you should know

- **Hidden content is fragile.** Resizing, re-compressing, editing, screenshotting or uploading to
  most social networks and messengers destroys it. Send the image file itself, unchanged (in a
  messenger, as a document rather than as a photo).
- **A recovered file is only as safe as whoever made the image.** Check it before opening it.
- **Hidden does not mean undetectable.** Encryption protects what a message says. A determined
  analyst may still detect that something is there, particularly with large messages or JPEG.
- **Forensic results are heuristics.** No result means an image is safe. In particular, a small
  message in a photograph, including VEILFORGE's own, is normally **not** detected without its
  password.
- A wrong password, a damaged image and an image with no message give the same error, on purpose.
- There is no password recovery.
- Content hidden with other tools, or the earlier VEILFORGE, cannot be extracted.
- Version 2.0.0 cannot open files hidden by 2.1.0. Text messages work both ways.

## The risk indicator

| Result | When |
|---|---|
| **Hidden Data Detected** | Data is appended after the end of the image, or you entered the password under *Verify a VEILFORGE message* and the message was authenticated |
| **Potential Steganography Detected** | Suspicious patterns only: chi-square or RS statistics, embedded file signatures, or one-step changes scattered through perfectly flat areas. Not proof |
| **No Suspicious Indicators Detected** | Nothing above was found. **This does not mean the image is clean** |

VEILFORGE encrypts its messages and writes no marker, so nothing can confirm one without the
password. The flat-area check can notice them in screenshots and graphics, sometimes; in
photographs it cannot.

## How hiding works

| Step | Method |
|---|---|
| Key | Argon2id (3 passes, 64 MiB, 4 lanes) with a random 16-byte salt |
| Encryption | AES-256-GCM, after zlib compression when it helps; any change is detected |
| PNG, BMP, TIFF | One bit per colour sample (±1), at password-dependent positions; alpha is untouched |
| JPEG | Least significant bits of DCT coefficients, without recompressing; progressive files are saved as baseline |
| Large files | The image is left as it is and the encrypted file is appended after it |
| Safety | At most half of the usable positions are filled; each output is extracted again before it is saved |

There is no plaintext marker. The salt sits at positions that depend only on the image, and
everything else depends on the password.

## What was tested

- Automated tests cover every supported format and colour mode, non-English paths, wrong
  passwords, tampering, capacity, damaged input files, report escaping and redaction, and every
  button on every page.
- Layout tests check that no page overflows sideways and the sidebar does not overlap at 980x640,
  1280x720 and 1600x900.
- Each release build runs a self-test with no Python on the path.
- Statistical checks were tried on 14 wallpapers that ship with Windows: none of the originals or
  their PNG copies was flagged, and all copies with heavy naive LSB embedding were. This is a small
  sample, not an accuracy figure.
- The flat-area check flagged none of 620 clean Windows system images used to tune it, and none of
  49 other clean images. Among 36 of those others with large flat areas, it noticed VEILFORGE
  messages of 20, 200 and 2,000 bytes in 12, 17 and 29. These are small samples of mostly interface
  graphics, not an accuracy figure.

## Build from source

Needs Windows and Python 3.12. The installer also needs [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# run the app
$env:PYTHONPATH = "src"; .\.venv\Scripts\python.exe -m veilforge

# run the tests
.\.venv\Scripts\python.exe -m pytest

# build the .exe, ZIP, installer and checksums into release\
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

```text
src/veilforge/core/       encryption, steganography, forensics, reports (no UI code)
src/veilforge/services/   background tasks, settings, shared state
src/veilforge/ui/         window, pages, theme
tests/                    automated tests
packaging/                build script, PyInstaller spec, installer script
```

## Responsible use

Use VEILFORGE only on images you are allowed to examine or modify, and within the laws that apply
to you.

## Licence

MIT © 2026 YAMAN.REDTEAM. Bundled components keep their own licences; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
