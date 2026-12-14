"""Container parsing for PNG, JPEG, BMP and TIFF, and embedded-file signatures.

Every parser treats the input as hostile: offsets are bounds-checked and loops
always advance.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field


@dataclass
class Structure:
    segments: list[dict] = field(default_factory=list)  # name, offset, length
    end: int | None = None  # offset just past the logical end of the image
    problems: list[str] = field(default_factory=list)
    hidden_areas: list[tuple[str, int, int]] = field(default_factory=list)  # description, start, stop

    def add(self, name: str, offset: int, length: int) -> None:
        if len(self.segments) < 4000:
            self.segments.append({"name": name, "offset": offset, "length": length})


_PNG_STANDARD = {
    "IHDR", "PLTE", "IDAT", "IEND", "tRNS", "cHRM", "gAMA", "iCCP", "sBIT", "sRGB", "cICP", "mDCv",
    "cLLi", "tEXt", "zTXt", "iTXt", "bKGD", "hIST", "pHYs", "sPLT", "tIME", "eXIf", "acTL", "fcTL", "fdAT",
}


def parse_png(data: bytes) -> Structure:
    result = Structure()
    pos = 8
    while pos + 12 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        raw_type = data[pos + 4 : pos + 8]
        name = raw_type.decode("latin-1")
        if not raw_type.isalpha() or pos + 12 + length > len(data):
            result.problems.append(f"Invalid or truncated chunk at offset {pos}.")
            return result
        body_end = pos + 8 + length
        if zlib.crc32(data[pos + 4 : body_end]) != struct.unpack_from(">I", data, body_end)[0]:
            result.problems.append(f"CRC mismatch in {name} chunk at offset {pos}.")
        result.add(name, pos, length + 12)
        if name not in _PNG_STANDARD:
            result.hidden_areas.append((f"non-standard {name} chunk", pos + 8, body_end))
        elif name in ("tEXt", "zTXt", "iTXt", "iCCP", "eXIf"):
            result.hidden_areas.append((f"{name} chunk", pos + 8, body_end))
        pos = body_end + 4
        if name == "IEND":
            result.end = pos
            return result
    result.problems.append("The PNG has no IEND chunk.")
    return result


def parse_jpeg(data: bytes) -> Structure:
    result = Structure()
    pos = 2
    result.add("SOI", 0, 2)
    size = len(data)
    while pos + 2 <= size:
        if data[pos] != 0xFF:
            result.problems.append(f"Unexpected data between segments at offset {pos}.")
            found = data.find(b"\xff", pos)
            if found < 0:
                break
            pos = found
            continue
        marker = data[pos + 1]
        if marker == 0xFF:  # fill byte
            pos += 1
            continue
        if marker == 0xD9:
            result.add("EOI", pos, 2)
            result.end = pos + 2
            return result
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if pos + 4 > size:
            break
        length = struct.unpack_from(">H", data, pos + 2)[0]
        if length < 2 or pos + 2 + length > size:
            result.problems.append(f"Invalid segment length at offset {pos}.")
            return result
        name = f"APP{marker - 0xE0}" if 0xE0 <= marker <= 0xEF else {
            0xDA: "SOS", 0xDB: "DQT", 0xC4: "DHT", 0xC0: "SOF0", 0xC1: "SOF1", 0xC2: "SOF2",
            0xFE: "COM", 0xDD: "DRI",
        }.get(marker, f"0xFF{marker:02X}")
        result.add(name, pos, length + 2)
        if name.startswith("APP") or name == "COM":
            result.hidden_areas.append((f"{name} segment", pos + 4, pos + 2 + length))
        pos += 2 + length
        if marker == 0xDA:  # skip entropy-coded data
            while True:
                pos = data.find(b"\xff", pos)
                if pos < 0 or pos + 1 >= size:
                    result.problems.append("The JPEG has no end-of-image marker.")
                    return result
                following = data[pos + 1]
                if following == 0x00 or 0xD0 <= following <= 0xD7:
                    pos += 2
                elif following == 0xFF:
                    pos += 1
                else:
                    break
    result.problems.append("The JPEG has no end-of-image marker.")
    return result


def parse_bmp(data: bytes) -> Structure:
    result = Structure()
    if len(data) < 30:
        result.problems.append("The BMP header is truncated.")
        return result
    declared, pixel_offset = struct.unpack_from("<I4xI", data, 2)
    header_size = struct.unpack_from("<I", data, 14)[0]
    if header_size == 12:
        width, height, _, bits = struct.unpack_from("<HHHH", data, 18)
        compression, colours, entry = 0, 0, 3
    elif len(data) >= 54 and header_size >= 40:
        width, height, _, bits, compression, image_size = struct.unpack_from("<iiHHII", data, 18)
        colours, entry = struct.unpack_from("<I", data, 46)[0], 4
    else:
        result.problems.append("Unknown BMP header type.")
        return result
    result.add("File header", 0, 14)
    result.add("DIB header", 14, header_size)
    palette = (colours or (1 << bits if bits <= 8 else 0)) * entry
    masks = 12 if compression == 3 and header_size == 40 else 0
    used = 14 + header_size + masks + palette
    if pixel_offset > used:
        result.hidden_areas.append(("gap before the pixel data", used, min(pixel_offset, len(data))))
    if compression in (0, 3):
        pixel_bytes = (abs(width) * bits + 31) // 32 * 4 * abs(height)
    else:
        pixel_bytes = image_size
    result.add("Pixel data", pixel_offset, pixel_bytes)
    end = pixel_offset + pixel_bytes
    if end > len(data):
        result.problems.append("The pixel data is truncated.")
    elif header_size >= 124 and len(data) >= 14 + 124:
        profile_offset, profile_size = struct.unpack_from("<II", data, 14 + 112)
        if profile_offset and profile_size:
            end = max(end, 14 + profile_offset + profile_size)
    if declared != len(data):
        result.problems.append(f"The header declares {declared:,} bytes but the file has {len(data):,}.")
    result.end = min(end, len(data))
    return result


_TIFF_TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
_TIFF_SUB_IFDS = {330, 34665, 34853, 40965}


def parse_tiff(data: bytes) -> Structure:
    result = Structure()
    order = "<" if data[:2] == b"II" else ">"
    if len(data) < 8 or struct.unpack_from(order + "H", data, 2)[0] != 42:
        result.problems.append("BigTIFF or unknown TIFF variant: structure was not analysed.")
        return result
    end = 8
    pending = [struct.unpack_from(order + "I", data, 4)[0]]
    seen: set[int] = set()

    def values(kind: int, count: int, at: int) -> list[int]:
        code = {3: "H", 4: "I", 13: "I"}.get(kind)
        if not code or count > 1_000_000 or at + count * _TIFF_TYPE_SIZE[kind] > len(data):
            return []
        return list(struct.unpack_from(f"{order}{count}{code}", data, at))

    while pending and len(seen) < 200:
        ifd = pending.pop()
        if ifd == 0 or ifd in seen:
            continue
        seen.add(ifd)
        if ifd + 2 > len(data):
            result.problems.append(f"Directory offset {ifd} is outside the file.")
            continue
        count = struct.unpack_from(order + "H", data, ifd)[0]
        table_end = ifd + 2 + count * 12 + 4
        if table_end > len(data):
            result.problems.append(f"Directory at offset {ifd} is truncated.")
            continue
        result.add("IFD", ifd, table_end - ifd)
        end = max(end, table_end)
        offsets: dict[int, list[int]] = {}
        for i in range(count):
            entry = ifd + 2 + i * 12
            tag, kind, number = struct.unpack_from(order + "HHI", data, entry)
            size = _TIFF_TYPE_SIZE.get(kind, 0) * number
            at = entry + 8
            if size > 4:
                at = struct.unpack_from(order + "I", data, entry + 8)[0]
                if at + size > len(data):
                    result.problems.append(f"Tag {tag} points outside the file.")
                    continue
                end = max(end, at + size)
            if tag in (273, 279, 324, 325, 513, 514) or tag in _TIFF_SUB_IFDS:
                offsets[tag] = values(kind, number, at)
        for start_tag, length_tag in ((273, 279), (324, 325), (513, 514)):
            for start, length in zip(offsets.get(start_tag, []), offsets.get(length_tag, [])):
                end = max(end, start + length)
        for tag in _TIFF_SUB_IFDS:
            pending.extend(offsets.get(tag, []))
        pending.append(struct.unpack_from(order + "I", data, table_end - 4)[0])
    result.end = min(end + (end & 1), len(data))
    return result


def parse(fmt: str, data: bytes) -> Structure:
    parser = {"PNG": parse_png, "JPEG": parse_jpeg, "MPO": parse_jpeg, "BMP": parse_bmp, "TIFF": parse_tiff}[fmt]
    try:
        return parser(data)
    except (struct.error, IndexError, KeyError, ValueError):
        return Structure(problems=["The container structure could not be parsed."])


_SIGNATURES = [
    (b"PK\x03\x04", "ZIP archive"),
    (b"Rar!\x1a\x07", "RAR archive"),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip archive"),
    (b"%PDF-", "PDF document"),
    (b"\x7fELF", "ELF executable"),
    (b"MZ", "Windows executable"),
]


def _plausible(data: bytes, at: int, magic: bytes) -> bool:
    if magic == b"PK\x03\x04":
        if at + 30 > len(data):
            return False
        version, _, method = struct.unpack_from("<HHH", data, at + 4)
        return version <= 63 and method in (0, 1, 6, 8, 9, 12, 14, 93, 95, 98, 99)
    if magic == b"MZ":
        if at + 64 > len(data):
            return False
        pe = struct.unpack_from("<I", data, at + 60)[0]
        return pe < 4096 and data[at + pe : at + pe + 4] == b"PE\x00\x00"
    if magic == b"%PDF-":
        return data[at + 5 : at + 6].isdigit()
    if magic == b"\x7fELF":
        return data[at + 4 : at + 5] in (b"\x01", b"\x02")
    return True


def find_signatures(data: bytes, start: int = 0, stop: int | None = None) -> list[tuple[str, int]]:
    """Return (kind, offset) for the first plausible hit of each file signature."""
    stop = len(data) if stop is None else stop
    hits = []
    for magic, kind in _SIGNATURES:
        at = data.find(magic, start, stop)
        for _ in range(2000):
            if at < 0:
                break
            if _plausible(data, at, magic):
                hits.append((kind, at))
                break
            at = data.find(magic, at + 1, stop)
    return sorted(hits, key=lambda hit: hit[1])
