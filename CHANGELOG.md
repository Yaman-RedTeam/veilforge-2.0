# Changelog

## 2.1.0

- Hide whole files (documents, photos, audio, video or any other) as well as text: inside the
  pixels for small files, or attached to the image file for large ones, up to 200 MB.
- Recovered files are saved only when asked, with cleaned-up names and a warning for types that
  can run code.
- Position selection is faster and uses much less memory for large content.

## 2.0.0

First release of VEILFORGE 2.0, developed by YAMAN.REDTEAM.

- Password-protected, encrypted messages in PNG, BMP, TIFF and JPEG images.
- Image forensics with findings rated by severity and confidence.
- Risk indicator with three results: hidden data detected, potential steganography, or no
  suspicious indicators. A VEILFORGE message can be confirmed with its password, and a new check
  looks for one-step changes in flat areas.
- PDF, HTML and JSON reports with optional redaction.
- Windows installer and portable ZIP.
- Cyber-forensics interface: sidebar with a sliding highlight and status panel, dashboard with module
  cards, session statistics and recent activity, live report preview, and bit plane thumbnails.
- A colour for each module, used on its sidebar icon, dashboard card, page header and controls.

Known limits: builds are unsigned; Windows 10 is untested; a small message in a photograph is not
detected without its password.
