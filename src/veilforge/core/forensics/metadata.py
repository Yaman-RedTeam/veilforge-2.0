"""Metadata and EXIF extraction. All values are untrusted text."""

from __future__ import annotations

from dataclasses import dataclass

from PIL import ExifTags, Image

MAX_VALUE_CHARS = 500
# Names (lower case) removed or masked when a report is redacted.
SENSITIVE_NAMES = (
    "artist", "author", "owner", "serial", "copyright", "hostcomputer", "usercomment", "xpauthor",
    "xpcomment", "xptitle", "xpsubject", "xpkeywords", "imageuniqueid", "documentname", "description",
    "comment", "xmp",
)


@dataclass(frozen=True)
class Entry:
    group: str
    name: str
    value: str

    @property
    def sensitive(self) -> bool:
        lowered = self.name.lower()
        return self.group == "GPS" or any(word in lowered for word in SENSITIVE_NAMES)

    def to_dict(self) -> dict:
        return {"group": self.group, "name": self.name, "value": self.value}


def _text(value) -> str:
    if isinstance(value, bytes):
        if value.startswith(b"ASCII\x00\x00\x00"):
            value = value[8:]
        try:
            decoded = value.decode("utf-8").strip("\x00")
        except UnicodeDecodeError:
            decoded = None
        if decoded is None or not decoded.isprintable():
            return f"<{len(value)} bytes of binary data>"
        value = decoded
    text = "".join(ch if ch.isprintable() else " " for ch in str(value)).strip()
    return text if len(text) <= MAX_VALUE_CHARS else text[:MAX_VALUE_CHARS] + "…"


def _degrees(values, reference) -> float | None:
    try:
        d, m, s = (float(v) for v in values)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    result = d + m / 60 + s / 3600
    return -result if str(reference).strip("\x00 ").upper() in ("S", "W") else result


def extract_metadata(image: Image.Image) -> tuple[list[Entry], tuple[float, float] | None]:
    """Return metadata entries and the GPS position, if one is recorded."""
    entries: list[Entry] = []
    location = None

    for key, value in image.info.items():
        if key.startswith("vf_") or key in ("exif",):
            continue
        if key == "icc_profile":
            entries.append(Entry("File", "ICC profile", f"{len(value)} bytes"))
        elif key in ("xmp", "XML:com.adobe.xmp"):
            raw = value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
            entries.append(Entry("XMP", "XMP packet", _text(raw)))
        else:
            entries.append(Entry("File", str(key), _text(value)))

    try:
        exif = image.getexif()
        for tag, value in exif.items():
            if tag not in (34665, 34853, 40965):
                entries.append(Entry("EXIF", ExifTags.TAGS.get(tag, f"Tag {tag}"), _text(value)))
        for tag, value in exif.get_ifd(ExifTags.IFD.Exif).items():
            entries.append(Entry("Camera", ExifTags.TAGS.get(tag, f"Tag {tag}"), _text(value)))
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        for tag, value in gps.items():
            entries.append(Entry("GPS", ExifTags.GPSTAGS.get(tag, f"Tag {tag}"), _text(value)))
        if 2 in gps and 4 in gps:
            latitude = _degrees(gps[2], gps.get(1, "N"))
            longitude = _degrees(gps[4], gps.get(3, "E"))
            if latitude is not None and longitude is not None:
                location = (round(latitude, 6), round(longitude, 6))
    except Exception:  # malformed EXIF must not stop the analysis
        entries.append(Entry("EXIF", "Error", "The EXIF block is damaged and was only partly read."))
    return entries, location
