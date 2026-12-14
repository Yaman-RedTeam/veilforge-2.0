"""Run every forensic check on one file and collect the findings."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from ..errors import ExtractionError, ImageError
from ..images import format_for_extension, open_image
from . import statistics, structure
from .findings import CONFIRMED, SUSPECTED, Confidence, Finding, Severity, risk_level, verdict
from .metadata import Entry, extract_metadata
from .planes import bit_plane, channel_arrays

DISCLAIMER = (
    "These results come from structural checks and statistical heuristics. They cannot prove that an "
    "image is safe or free of hidden data: well-encrypted, small or unfamiliar payloads are often "
    "undetectable. Statistical indicators can also occur in ordinary images."
)


@dataclass
class AnalysisResult:
    path: Path
    analysed_at: str
    format: str
    mode: str
    width: int
    height: int
    size: int
    sha256: str
    file_entropy: float
    channels: list[dict]
    lsb_entropy: dict[str, float]
    entropy_map: np.ndarray
    segments: list[dict]
    metadata: list[Entry]
    location: tuple[float, float] | None
    findings: list[Finding] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    @property
    def risk(self) -> str:
        return risk_level(self.findings)

    @property
    def verdict(self) -> str:
        return verdict(self.findings)

    def to_dict(self, redact: bool = False) -> dict:
        metadata = []
        for entry in self.metadata:
            item = entry.to_dict()
            if redact and entry.sensitive:
                item["value"] = "[redacted]"
            metadata.append(item)
        findings = [f.to_dict() for f in self.findings]
        if redact:
            for item in findings:
                if item["title"] == "GPS location recorded":
                    item["evidence"] = "[redacted]"
        location = None
        if self.location:
            location = "[redacted]" if redact else {"latitude": self.location[0], "longitude": self.location[1]}
        return {
            "tool": "VEILFORGE 2.0",
            "developer": "DEVELOPED BY YAMAN.REDTEAM",
            "analysed_at": self.analysed_at,
            "redacted": redact,
            "file": {
                "name": "[redacted]" if redact else self.path.name,
                "path": "[redacted]" if redact else str(self.path),
                "size_bytes": self.size,
                "sha256": self.sha256,
                "format": self.format,
                "mode": self.mode,
                "width": self.width,
                "height": self.height,
                "entropy_bits_per_byte": round(self.file_entropy, 4),
            },
            "assessment": {"verdict": self.verdict, "risk_indicators": self.risk, "disclaimer": DISCLAIMER},
            "findings": findings,
            "channels": self.channels,
            "lsb_plane_entropy": self.lsb_entropy,
            "gps": location,
            "metadata": metadata,
            "structure": self.segments,
            "checks_skipped": self.skipped,
        }


def _structure_findings(fmt: str, data: bytes, parsed: structure.Structure) -> list[Finding]:
    findings = []
    for problem in parsed.problems[:10]:
        findings.append(Finding(
            "Malformed file structure", Severity.MEDIUM, Confidence.CONFIRMED, problem,
            "The file does not follow its format. This can be damage, a faulty tool or deliberate editing.",
        ))

    trailing = len(data) - parsed.end if parsed.end is not None else 0
    searched: list[tuple[str, int, int]] = list(parsed.hidden_areas)
    # TIFF writers may pad the end of a file by a few bytes.
    if trailing > (8 if fmt == "TIFF" else 0):
        tail = data[parsed.end :]
        searched.append(("data after the end of the image", parsed.end, len(data)))
        if fmt in ("JPEG", "MPO") and tail.startswith(b"\xff\xd8"):
            findings.append(Finding(
                "Additional JPEG after the main image", Severity.LOW, Confidence.CONFIRMED,
                f"{trailing:,} bytes starting at offset {parsed.end}.",
                "Cameras and phones often store extra pictures this way, but it can also carry other content.",
            ))
        elif not tail.strip(b"\x00"):
            findings.append(Finding(
                "Zero padding after the image", Severity.INFO, Confidence.CONFIRMED,
                f"{trailing:,} zero bytes.", "Padding with zeros usually carries no information.",
            ))
        else:
            sample = np.frombuffer(tail, dtype=np.uint8)
            findings.append(Finding(
                "Data appended after the end of the image", Severity.MEDIUM, Confidence.CONFIRMED,
                f"{trailing:,} bytes from offset {parsed.end}, entropy {statistics.entropy(sample):.2f} bits/byte, "
                f"starts with {tail[:12].hex(' ')}.",
                "Image viewers ignore this data. It is a common way to attach hidden files.",
                hidden_data=CONFIRMED,
            ))

    seen = set()
    for where, start, stop in searched:
        for kind, offset in structure.find_signatures(data, start, stop):
            if (kind, offset) not in seen:
                seen.add((kind, offset))
                findings.append(Finding(
                    f"{kind} signature inside the file", Severity.HIGH, Confidence.LIKELY,
                    f"Signature at offset {offset}, in {where}.",
                    "Another file appears to be embedded. Do not extract or run it unless you trust the source.",
                    hidden_data=SUSPECTED,
                ))
    # Archives and documents hidden elsewhere (long, validated signatures only).
    for kind, offset in structure.find_signatures(data):
        already = any(k == kind for k, _ in seen)
        if not already and kind in ("ZIP archive", "RAR archive", "7-Zip archive"):
            findings.append(Finding(
                f"Possible {kind} signature in image data", Severity.LOW, Confidence.INDICATIVE,
                f"Byte pattern at offset {offset}.",
                "Short byte patterns can occur by chance in compressed data.",
                hidden_data=SUSPECTED,
            ))
    return findings


def _statistical_findings(fmt: str, path: Path, mode: str, channels: dict, skipped: list[str]) -> list[Finding]:
    findings = []
    if fmt in ("JPEG", "MPO"):
        if mode not in ("RGB", "L"):
            skipped.append("JPEG coefficient statistics (only RGB and greyscale are supported).")
            return findings
        from ..stego.jpeg import JpegCarrier

        try:
            coefficients = JpegCarrier(path).coefficients
        except ImageError:
            skipped.append("JPEG coefficient statistics (the coefficients could not be read).")
            return findings
        probability = statistics.dct_chi_square(coefficients)
        if probability is not None and probability > 0.95:
            findings.append(Finding(
                "JPEG coefficient pairs are unusually balanced", Severity.MEDIUM, Confidence.INDICATIVE,
                f"Chi-square probability {probability:.3f} over DCT coefficient pairs.",
                "This pattern appears when many coefficient least-significant bits have been replaced.",
                hidden_data=SUSPECTED,
            ))
        return findings

    colour = {name: data for name, data in channels.items() if name != "Alpha"}
    estimates = {name: statistics.rs_estimate(data) for name, data in colour.items()}
    usable = [v for v in estimates.values() if v is not None]
    if not usable:
        skipped.append("RS analysis (image too small, flat or saturated).")
    else:
        average = sum(usable) / len(usable)
        if average > 0.15:
            findings.append(Finding(
                "RS analysis suggests altered least-significant bits",
                Severity.MEDIUM if average > 0.30 else Severity.LOW, Confidence.INDICATIVE,
                "Estimated share of samples carrying data: "
                + ", ".join(f"{n} {v:.0%}" for n, v in estimates.items() if v is not None) + ".",
                "Estimates of a few percent are normal; noisy or processed images can read high without "
                "hidden data.",
                hidden_data=SUSPECTED,
            ))
    interleaved = np.stack(list(colour.values()), axis=2).reshape(-1)
    fraction = statistics.sequential_chi_square(interleaved)
    if fraction > 0:
        findings.append(Finding(
            "Chi-square test indicates sequential LSB embedding",
            Severity.MEDIUM, Confidence.INDICATIVE,
            f"Value pairs are balanced across roughly the first {fraction:.0%} of the samples.",
            "Simple tools write data from the start of the image, which produces this pattern.",
            hidden_data=SUSPECTED,
        ))
    examined, plus, minus, saturated, other = statistics.flat_area_speckles(np.stack(list(colour.values()), axis=2))
    if statistics.speckles_suggest_embedding(examined, plus, minus, saturated, other):
        findings.append(Finding(
            "Scattered one-step changes in flat areas", Severity.MEDIUM, Confidence.INDICATIVE,
            f"{plus + minus + saturated:,} single samples differ by exactly 1 from a perfectly flat surrounding "
            f"({plus:,} higher, {minus:,} lower, {saturated:,} next to pure black or white; "
            f"{other:,} other irregularities).",
            "LSB embedding, including VEILFORGE's, leaves this where it writes into flat areas such as "
            "screenshots and graphics. Some image processing can too. It does not prove a message is there.",
            hidden_data=SUSPECTED,
        ))
    return findings


def analyze(path: str | Path) -> AnalysisResult:
    path = Path(path)
    image = open_image(path)
    data = path.read_bytes()
    fmt, mode = image.format, image.mode
    channels = channel_arrays(image)
    skipped: list[str] = []

    parsed = structure.parse(fmt, data)
    findings = _structure_findings(fmt, data, parsed)
    findings += _statistical_findings(fmt, path, mode, channels, skipped)

    expected = format_for_extension(path)
    actual = "JPEG" if fmt == "MPO" else fmt
    if expected != actual:
        findings.append(Finding(
            "File extension does not match the content", Severity.LOW, Confidence.CONFIRMED,
            f"Extension '{path.suffix}' but the content is {actual}.",
            "Renamed files can be a mistake or an attempt to mislead.",
        ))

    metadata, location = extract_metadata(image)
    if location:
        findings.append(Finding(
            "GPS location recorded", Severity.LOW, Confidence.CONFIRMED,
            f"Latitude {location[0]}, longitude {location[1]}.",
            "Sharing this file reveals where it was taken.",
        ))
    findings.sort(key=lambda f: -f.severity)

    stats = [
        {
            "channel": name,
            "mean": round(float(values.mean()), 2),
            "std_dev": round(float(values.std()), 2),
            "min": int(values.min()),
            "max": int(values.max()),
            "entropy": round(statistics.entropy(values), 4),
            "histogram": np.bincount(values.reshape(-1), minlength=256).tolist(),
        }
        for name, values in channels.items()
    ]
    lsb = {
        name: round(statistics.entropy(np.packbits(bit_plane(values, 0).reshape(-1) > 0)), 4)
        for name, values in channels.items()
    }
    grey = np.array(image.convert("L")) if "Grey" not in channels else channels["Grey"]
    return AnalysisResult(
        path=path.resolve(),
        analysed_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        format=actual,
        mode=mode,
        width=image.width,
        height=image.height,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        file_entropy=statistics.entropy(np.frombuffer(data, dtype=np.uint8)),
        channels=stats,
        lsb_entropy=lsb,
        entropy_map=statistics.block_entropy(grey),
        segments=parsed.segments,
        metadata=metadata,
        location=location,
        findings=findings,
        skipped=skipped,
    )


def verify_payload(result: AnalysisResult, password: str) -> Finding | None:
    """Try to open a VEILFORGE message in the analysed file.

    A finding means the message is there for certain: the payload is authenticated. None means
    either that there is no such message or that the password is wrong; the two look the same.
    """
    from ..stego import reveal

    if hashlib.sha256(result.path.read_bytes()).hexdigest() != result.sha256:
        raise ImageError("The file has changed since it was analysed. Analyse it again.")
    try:
        secret = reveal(result.path, password)
    except ExtractionError:
        return None
    if secret.text is None:
        what, size = "file", len(secret.data)
    else:
        what, size = "text message", len(secret.text.encode("utf-8"))
    return Finding(
        VERIFIED_TITLE, Severity.HIGH, Confidence.CONFIRMED,
        f"The password opened an authenticated AES-256-GCM payload: a {what} of {size:,} bytes.",
        "Content hidden with VEILFORGE 2.0 is in this file. It is not shown or saved here.",
        hidden_data=CONFIRMED,
    )


VERIFIED_TITLE = "VEILFORGE hidden content verified"
