<div align="center">

# 🛡️ VEILFORGE 2.0

### Premium Steganography & Image Forensics Suite for Windows

*Hide encrypted text or files inside images · Recover them · Examine any image for signs of hidden data · 100% on-device.*

<br/>

![status](https://img.shields.io/badge/status-active-brightgreen?style=for-the-badge)
![version](https://img.shields.io/badge/version-2.1.0-blue?style=for-the-badge)
![license](https://img.shields.io/badge/license-MIT-yellow?style=for-the-badge)
![python](https://img.shields.io/badge/python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Qt](https://img.shields.io/badge/Qt-PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![platform](https://img.shields.io/badge/platform-Windows%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![encryption](https://img.shields.io/badge/AES--256--GCM-sealed-crimson?style=for-the-badge&logo=letsencrypt&logoColor=white)
![downloads](https://img.shields.io/github/downloads/Yaman-RedTeam/veilforge-2.0/total?style=for-the-badge&color=purple&label=downloads)

**[⬇️ Download Latest](https://github.com/Yaman-RedTeam/veilforge-2.0/releases/latest)** · **[🚀 Usage](#-usage-guide)** · **[🔒 Security](#-security--privacy)** · **[📸 Screenshots](#-screenshots)** · **[⚠️ Limits](#️-limitations)**

<img src="docs/screenshots/dashboard.png" alt="VEILFORGE 2.0 Dashboard" width="880"/>

</div>

---

## 📘 About VEILFORGE

**VEILFORGE 2.0** is a Windows desktop application that hides AES-256-GCM encrypted content inside ordinary images and then examines any image for signs of hidden data. Everything runs on your computer — the app **makes no network connections**, keeps nothing in the cloud, and never uploads your files.

> ⚠️ **Responsible Use Only** — VEILFORGE is intended for cybersecurity researchers, digital forensics examiners, authorized penetration testers and privacy-conscious users. Use it only on images you are allowed to examine or modify, and within the laws that apply to you.

---

## ✨ Key Features

### 🔐 Steganography
- Hide **text messages** (up to 1 MB) in PNG, BMP, TIFF and JPEG images
- Hide **whole files** — documents, photos, audio, video or anything else
- Two storage methods: **inside the pixels** (harder to notice) or **attach to the image file** (up to 200 MB, fits video)
- **Password-protected** with AES-256-GCM and Argon2id key derivation
- The original file is never changed; every output is extracted again before it is saved

### 🔎 Image Forensics
- SHA-256 fingerprint, file entropy, dimensions and colour mode
- Bit planes, colour channels, metadata and GPS inspection
- File structure analysis: appended data and embedded file signatures
- Statistical steganalysis: chi-square, RS analysis and flat-area speckles
- **Risk indicator** with three honest verdicts — never claims an image is clean

### 📊 Reports
- Export as **PDF**, **HTML** or **JSON**
- Optional redaction of identifying details (names, paths, GPS)
- Live preview before export

---

## 📸 Screenshots

| | |
|:---:|:---:|
| ![Hide message](docs/screenshots/hide.png) | ![Forensics](docs/screenshots/forensics.png) |
| ![Bit plane](docs/screenshots/bitplane.png) | ![Metadata](docs/screenshots/metadata.png) |
| ![Extract message](docs/screenshots/extract.png) | ![Reports](docs/screenshots/reports.png) |

---

## 🧰 Technology Stack

![Python](https://img.shields.io/badge/-Python_3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/-PySide6_(Qt)-41CD52?style=flat-square&logo=qt&logoColor=white)
![Pillow](https://img.shields.io/badge/-Pillow-02569B?style=flat-square&logo=python&logoColor=white)
![NumPy](https://img.shields.io/badge/-NumPy-013243?style=flat-square&logo=numpy&logoColor=white)
![cryptography](https://img.shields.io/badge/-cryptography-FF6B6B?style=flat-square&logo=keycdn&logoColor=white)
![jpeglib](https://img.shields.io/badge/-jpeglib-4B8BBE?style=flat-square)
![pytest](https://img.shields.io/badge/-pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![PyInstaller](https://img.shields.io/badge/-PyInstaller-FFD43B?style=flat-square&logo=python&logoColor=black)
![Inno Setup](https://img.shields.io/badge/-Inno_Setup_6-A6A6A6?style=flat-square)

---

## 💾 Installation

Download from the **[Releases](https://github.com/Yaman-RedTeam/veilforge-2.0/releases/latest)** page. Python is not needed.

| File | Use |
|---|---|
| `VeilForge-2.1.0-Setup-x64.exe` | Installer (no administrator rights needed) |
| `VeilForge-2.1.0-Portable-x64.zip` | Unzip anywhere and run `VeilForge\VeilForge.exe` |
| `SHA256SUMS.txt` | Checksums for both downloads |

**Windows will warn you.** The builds are not code-signed, so SmartScreen shows *"Windows protected your PC"*. Check the download first, then choose **More info → Run anyway**:

```powershell
Get-FileHash .\VeilForge-2.1.0-Setup-x64.exe -Algorithm SHA256
```

The result must match the line in `SHA256SUMS.txt`.

**Requirements:** 64-bit Windows 11, or Windows 10 version 1809 or later. Version 2.1.0 has been tested on Windows 11 only.

The portable version keeps its settings in `%LOCALAPPDATA%\VeilForge2`, the same place as the installed one.

---

## 🚀 Usage Guide

### Hide a text message
Open **Hide Message**, choose an image, type the text, enter a password of at least 8 characters twice, and save the new image. The original is not changed.

### Hide a file
In **Hide Message**, switch to *File*, choose the file, then pick how to store it:

| Method | Size | Noticeable? |
|---|---|---|
| **Inside the pixels** | Small — a 1920×1080 PNG holds ~380 KB, the same picture as JPEG ~17 KB; 8 MB at most | Harder to notice |
| **Attach to the image file** | Up to 200 MB, so video fits | Easy: the file grows, and *Image Forensics* reports hidden data |

### Extract
Open **Extract Message**, choose the image and enter the password. A recovered file is only written to disk when you choose **Save file…**, and is never opened for you.

### Examine an image
Open **Image Forensics** and choose a file. *Bit Plane*, *Metadata* and *Reports* then work on the same image.

> `Ctrl+1` to `Ctrl+9` switch between pages. Animations can be turned off in *Settings*.
> Images are limited to 40 megapixels and 256 MB, text messages to 1 MB and attached files to 200 MB.

---

## 🧭 The Risk Indicator

| Verdict | When it appears |
|---|---|
| 🔴 **Hidden Data Detected** | Data is appended after the end of the image, **or** you entered the password under *Verify a VEILFORGE message* and the message was authenticated |
| 🟡 **Potential Steganography Detected** | Suspicious patterns only: chi-square or RS statistics, embedded file signatures, or one-step changes scattered through perfectly flat areas. Not proof |
| 🟢 **No Suspicious Indicators Detected** | Nothing above was found. **This does not mean the image is clean** |

VEILFORGE encrypts its messages and writes no plaintext marker, so nothing can confirm one without the password. The flat-area check can notice them in screenshots and graphics, sometimes; in photographs it cannot.

---

## 📁 Project Structure

```
src/veilforge/core/       # encryption, steganography, forensics, reports (no UI code)
src/veilforge/services/   # background tasks, settings, shared state
src/veilforge/ui/         # window, pages, theme
tests/                    # automated tests
packaging/                # build script, PyInstaller spec, installer script
docs/screenshots/         # README screenshots rendered from the real UI
```

---

## 🔒 Security & Privacy

| | |
|---|---|
| **Key derivation** | Argon2id (3 passes, 64 MiB, 4 lanes) with a random 16-byte salt |
| **Encryption** | AES-256-GCM, after zlib compression when it helps; any change is detected |
| **PNG / BMP / TIFF** | One bit per colour sample (±1), at password-dependent positions; alpha channel is never touched |
| **JPEG** | Least significant bits of DCT coefficients, without recompressing; progressive files are saved as baseline |
| **Large files** | The image is left as it is and the encrypted file is appended after it |
| **Safety** | At most half of the usable positions are filled; each output is extracted again before it is saved |
| **Privacy** | No network. No telemetry. Passwords and messages are never saved by the app |

There is no plaintext marker. The salt sits at positions that depend only on the image, and everything else depends on the password.

---

## ⚠️ Limitations

- **Hidden content is fragile.** Resizing, re-compressing, editing, screenshotting or uploading to most social networks and messengers destroys it. Send the image file itself, unchanged (in a messenger, as a **Document** rather than as a **Photo**).
- **A recovered file is only as safe as whoever made the image.** Check it before opening it. VEILFORGE warns about file types that can run code.
- **Hidden does not mean undetectable.** Encryption protects what a message says. A determined analyst may still detect that something is there, particularly with large messages or JPEG.
- **Forensic results are heuristics.** No result means an image is safe. A small message in a photograph, including VEILFORGE's own, is normally **not** detected without its password.
- A wrong password, a damaged image and an image with no message give the same error, on purpose.
- There is no password recovery.
- Content hidden with other tools, or the earlier VEILFORGE, cannot be extracted.
- Version 2.0.0 cannot open files hidden by 2.1.0. Text messages work both ways.

---

## 🧪 What Was Tested

- Automated tests cover every supported format and colour mode, non-English paths, wrong passwords, tampering, capacity, damaged input files, report escaping and redaction, and every button on every page.
- Layout tests check that no page overflows sideways and the sidebar does not overlap at 980×640, 1280×720 and 1600×900.
- Each release build runs a self-test with no Python on the path.
- Statistical checks were tried on 14 wallpapers that ship with Windows: none of the originals or their PNG copies was flagged, and all copies with heavy naive LSB embedding were. This is a small sample, not an accuracy figure.
- The flat-area check flagged **none of 620** clean Windows system images used to tune it, and **none of 49** other clean images. Among 36 of those others with large flat areas, it noticed VEILFORGE messages of 20, 200 and 2,000 bytes in 12, 17 and 29. These are small samples of mostly interface graphics, not an accuracy figure.

---

## 🛠️ Build from Source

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

---

## 📜 License

**MIT** — see [LICENSE](LICENSE). Bundled components keep their own licences; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## 🌐 Connect With The Developer

<div align="center">

**Follow the author for red team walkthroughs, tool releases, and CTF write-ups:**

[![GitHub](https://img.shields.io/badge/GitHub-YAMAN--REDTEAM-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Yaman-RedTeam)
[![YouTube](https://img.shields.io/badge/YouTube-%40YamanRedTeam-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@YamanRedTeam)
[![Instagram](https://img.shields.io/badge/Instagram-%40YAMAN.REDTEAM-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://instagram.com/yaman.redteam)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-YAMAN--REDTEAM-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://linkedin.com/in/yaman-redteam)

</div>

---

<div align="center">

### ⚡ Developed by [Yaman.RedTeam](https://github.com/Yaman-RedTeam) ⚡

**Made with ❤️ for authorized cybersecurity research and digital forensics.**

</div>
