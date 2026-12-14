import hashlib
import io
import zipfile

import numpy as np
import pytest
from conftest import PASSWORD, natural_pixels
from PIL import ExifTags, Image, ImageDraw

from veilforge.core.errors import ImageError
from veilforge.core.forensics import (
    VERDICT_CONFIRMED, VERDICT_NONE, VERDICT_SUSPECTED, analyze, statistics, verify_payload,
)
from veilforge.core.forensics.planes import bit_plane
from veilforge.core.stego import embed, extract


def titles(result):
    return [f.title for f in result.findings]


def zip_bytes():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("note.txt", "hidden")
    return buffer.getvalue()


@pytest.mark.parametrize("name", ["a.png", "a.bmp", "a.jpg", "a.tif"])
def test_clean_images_have_no_indicators(make_image, name):
    path = make_image(name)
    result = analyze(path)
    assert result.risk == "No indicators found", titles(result)
    assert result.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert result.segments and len(result.channels) == 3


@pytest.mark.parametrize("name,options", [
    ("a.png", {}), ("a.bmp", {}), ("a.jpg", {"progressive": True}), ("a.tif", {"compression": "tiff_lzw"}),
])
def test_appended_archive_is_found(make_image, name, options):
    path = make_image(name, **options)
    path.write_bytes(path.read_bytes() + zip_bytes())
    result = analyze(path)
    assert "Data appended after the end of the image" in titles(result)
    assert "ZIP archive signature inside the file" in titles(result)
    assert result.risk == "High indicators"


def test_png_crc_and_extension_mismatch(make_image, tmp_path):
    data = bytearray(make_image("a.png").read_bytes())
    data[29] ^= 0xFF  # inside the IHDR CRC
    broken = tmp_path / "b.png"
    broken.write_bytes(bytes(data))
    try:
        assert "Malformed file structure" in titles(analyze(broken))
    except ImageError:
        pass  # the decoder may refuse it outright, which is also safe
    renamed = tmp_path / "c.jpg"
    renamed.write_bytes(make_image("a.png").read_bytes())
    assert "File extension does not match the content" in titles(analyze(renamed))


def test_gps_and_redaction(make_image):
    exif = Image.Exif()
    exif[0x013B] = "Jane Person"
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps.update({1: "N", 2: (24.0, 28.0, 0.0), 3: "E", 4: (39.0, 36.0, 36.0)})
    path = make_image("a.jpg", exif=exif)
    result = analyze(path)
    assert result.location == (24.466667, 39.61)
    assert "GPS location recorded" in titles(result)
    import json

    full, redacted = json.dumps(result.to_dict()), json.dumps(result.to_dict(redact=True))
    for secret in ("Jane Person", "24.466667", "39.61", path.name, "tmp_path"):
        if secret != "tmp_path":
            assert secret in full
        assert secret not in redacted


def test_sequential_and_heavy_lsb_embedding_is_indicated(tmp_path):
    rng = np.random.default_rng(5)
    pixels = natural_pixels(400, 400)
    flat = pixels.reshape(-1).copy()
    half = flat.size // 2
    flat[:half] = (flat[:half] & 254) | rng.integers(0, 2, half, dtype=np.uint8)
    path = tmp_path / "s.png"
    Image.fromarray(flat.reshape(pixels.shape)).save(path)
    result = analyze(path)
    assert "Chi-square test indicates sequential LSB embedding" in titles(result)
    assert "RS analysis suggests altered least-significant bits" in titles(result)


def test_rs_estimate_tracks_embedding_rate():
    channel = natural_pixels(400, 400, 1)
    rng = np.random.default_rng(6)
    assert statistics.rs_estimate(channel) < 0.15  # below the reporting threshold
    half = np.where(rng.random(channel.shape) < 0.5, (channel & 254) | rng.integers(0, 2, channel.shape), channel)
    assert 0.35 < statistics.rs_estimate(half.astype(np.uint8)) < 0.65


def test_entropy_and_bit_planes():
    assert statistics.entropy(np.zeros(100, np.uint8)) == 0
    assert statistics.entropy(np.arange(256, dtype=np.uint8)) == pytest.approx(8)
    channel = np.array([[0b10000001, 0b00000000]], np.uint8)
    assert bit_plane(channel, 0).tolist() == [[255, 0]]
    assert bit_plane(channel, 7).tolist() == [[255, 0]]
    with pytest.raises(ValueError):
        bit_plane(channel, 8)


@pytest.mark.parametrize("mode", ["L", "RGBA", "P", "1", "CMYK"])
def test_other_modes_analyse(make_image, mode):
    name = "a.tif" if mode == "CMYK" else "a.png"
    assert analyze(make_image(name, mode)).mode == mode


def test_sixteen_bit_and_tiny_images(tmp_path):
    Image.fromarray((np.arange(4096, dtype=np.uint16) * 16).reshape(64, 64)).save(tmp_path / "w.tif")
    assert analyze(tmp_path / "w.tif").width == 64
    Image.new("RGB", (1, 1)).save(tmp_path / "t.png")
    assert analyze(tmp_path / "t.png").skipped


def test_hostile_input_never_crashes(make_image, tmp_path):
    rng = np.random.default_rng(11)
    for name in ("a.png", "a.bmp", "a.jpg", "a.tif"):
        original = make_image(name, size=(64, 48)).read_bytes()
        for trial in range(60):
            data = bytearray(original[: int(rng.integers(8, len(original) + 1))] if trial % 2 else original)
            for index in rng.integers(0, len(data), 6):
                data[index] = int(rng.integers(0, 256))
            path = tmp_path / ("fuzz_" + name)
            path.write_bytes(bytes(data))
            try:
                analyze(path)
            except ImageError:
                pass


SPECKLES = "Scattered one-step changes in flat areas"


def graphic(path, background):
    """A screenshot-like picture: large, perfectly flat areas."""
    image = Image.new("RGB", (640, 480), background)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 640, 60), fill=(32, 41, 64))
    for row in range(4):
        draw.rounded_rectangle((40, 90 + row * 90, 600, 150 + row * 90), 10, fill=(120, 150, 200))
    image.save(path)
    return path


@pytest.mark.parametrize("background", [(0, 0, 0), (255, 255, 255), (128, 128, 128), (245, 246, 250)])
def test_message_in_flat_graphic_is_potential_steganography(tmp_path, background):
    source = graphic(tmp_path / "g.png", background)
    target = tmp_path / "h.png"
    assert analyze(source).verdict == VERDICT_NONE
    embed(source, target, "meet at the usual place at nine", PASSWORD)
    result = analyze(target)
    assert SPECKLES in titles(result), titles(result)
    assert result.verdict == VERDICT_SUSPECTED  # statistics alone never say "detected"


@pytest.mark.parametrize("name", ["p.png", "p.jpg"])
def test_only_the_right_password_confirms_a_message(make_image, tmp_path, name):
    source = make_image(name)
    target = tmp_path / ("hidden_" + name)
    embed(source, target, "meet at nine", PASSWORD)
    before = target.read_bytes()
    result = analyze(target)
    assert result.verdict == VERDICT_NONE  # a small message in photo-like content leaves no visible trace
    assert verify_payload(result, "wrong password") is None
    assert verify_payload(analyze(source), PASSWORD) is None

    finding = verify_payload(result, PASSWORD)
    result.findings.append(finding)
    assert result.verdict == VERDICT_CONFIRMED
    report = str(result.to_dict())
    assert VERDICT_CONFIRMED in report and "meet at nine" not in report and PASSWORD not in report
    assert target.read_bytes() == before
    assert result.sha256 == hashlib.sha256(before).hexdigest()
    assert (result.width, result.height) == (320, 240)
    assert extract(target, PASSWORD) == "meet at nine"


def test_verdicts_for_structure_and_metadata(make_image):
    exif = Image.Exif()
    exif.get_ifd(ExifTags.IFD.GPSInfo).update({1: "N", 2: (1.0, 0.0, 0.0), 3: "E", 4: (1.0, 0.0, 0.0)})
    path = make_image("a.jpg", exif=exif)
    assert analyze(path).verdict == VERDICT_NONE  # GPS is a privacy risk, not a sign of hidden data
    path.write_bytes(path.read_bytes() + b"extra bytes after the end marker")
    assert analyze(path).verdict == VERDICT_CONFIRMED
