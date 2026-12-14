"""Hiding whole files: in the pixels, or attached to the image."""

import numpy as np
import pytest
from conftest import PASSWORD
from PIL import Image

from veilforge.core import crypto
from veilforge.core.errors import CapacityError, ExtractionError, ImageError, VeilForgeError
from veilforge.core.forensics import VERDICT_CONFIRMED, analyze, verify_payload
from veilforge.core.stego import (
    embed, embed_file, extract, inspect_carrier, is_risky, kind_of, reveal, safe_filename,
)


def secret_file(folder, name, size, seed=3):
    path = folder / name
    path.write_bytes(np.random.default_rng(seed).bytes(size))
    return path


@pytest.mark.parametrize("cover", ["c.png", "c.bmp", "c.tif", "c.jpg"])
def test_file_in_pixels_round_trip(make_image, tmp_path, cover):
    source = make_image(cover, size=(960, 720))  # JPEG pixels hold very little
    secret = secret_file(tmp_path, "réport 2026.pdf", 900)
    result = embed_file(source, tmp_path / ("o_" + cover), secret, PASSWORD)
    assert not result.attached and result.message_bytes == 900
    found = reveal(result.path, PASSWORD)
    assert (found.name, found.data, found.text) == ("réport 2026.pdf", secret.read_bytes(), None)
    assert result.path.stat().st_size < source.stat().st_size * 2
    with pytest.raises(ExtractionError):
        reveal(result.path, "wrong password")
    with pytest.raises(VeilForgeError, match="holds a hidden file"):
        extract(result.path, PASSWORD)


@pytest.mark.parametrize("cover", ["c.png", "c.bmp", "c.tif", "c.jpg"])
def test_large_file_attached_to_image(make_image, tmp_path, cover):
    source = make_image(cover)
    secret = secret_file(tmp_path, "clip.mp4", 3 * 1024 * 1024)
    with pytest.raises(CapacityError):
        embed_file(source, tmp_path / ("p_" + cover), secret, PASSWORD)
    assert not (tmp_path / ("p_" + cover)).exists()

    result = embed_file(source, tmp_path / ("o_" + cover), secret, PASSWORD, attach=True)
    assert result.attached
    assert result.path.read_bytes().startswith(source.read_bytes())  # the image itself is untouched
    assert np.array_equal(np.array(Image.open(result.path)), np.array(Image.open(source)))
    found = reveal(result.path, PASSWORD)
    assert (found.name, found.data) == ("clip.mp4", secret.read_bytes())
    with pytest.raises(ExtractionError):
        reveal(result.path, "wrong password")

    analysis = analyze(result.path)
    assert analysis.verdict == VERDICT_CONFIRMED  # appended data is visible without any password
    finding = verify_payload(analysis, PASSWORD)
    assert "a file of 3,145,728 bytes" in finding.evidence and "clip.mp4" not in finding.evidence


def test_attachment_wins_over_an_older_message_and_text_still_works(make_image, tmp_path):
    message = embed(make_image("c.png"), tmp_path / "m.png", "older note", PASSWORD).path
    assert extract(message, PASSWORD) == "older note"
    both = embed_file(message, tmp_path / "b.png", secret_file(tmp_path, "a.wav", 50), PASSWORD, attach=True).path
    assert reveal(both, PASSWORD).name == "a.wav"


def test_attached_data_that_was_altered_is_rejected(make_image, tmp_path):
    out = embed_file(make_image("c.png"), tmp_path / "o.png", secret_file(tmp_path, "a.bin", 500), PASSWORD, attach=True)
    data = bytearray(out.path.read_bytes())
    data[-100] ^= 1
    out.path.write_bytes(bytes(data))
    with pytest.raises(ExtractionError):
        reveal(out.path, PASSWORD)


def test_refusals(make_image, tmp_path):
    source = make_image("c.png")
    secret = secret_file(tmp_path, "s.png", 200)
    for attach in (False, True):
        for target in (source, secret):
            with pytest.raises(VeilForgeError, match="never overwritten"):
                embed_file(source, target, secret, PASSWORD, attach=attach)
        with pytest.raises(VeilForgeError, match="empty"):
            embed_file(source, tmp_path / "o.png", secret_file(tmp_path, "e.bin", 0), PASSWORD, attach=attach)
        with pytest.raises(ValueError):
            embed_file(source, tmp_path / "o.png", secret, "short", attach=attach)
    with pytest.raises(ImageError, match="save it as PNG"):
        embed_file(source, tmp_path / "o.jpg", secret, PASSWORD, attach=True)


def test_names_from_a_hostile_image_are_made_safe(make_image, tmp_path):
    out = tmp_path / "o.png"
    out.write_bytes(
        make_image("c.png").read_bytes() + crypto.seal_attachment("..\\..\\Startup/run‮gpj.exe", b"x", PASSWORD)
    )
    name = reveal(out, PASSWORD).name
    assert name == "rungpj.exe" and is_risky(name)
    assert safe_filename("../../etc/passwd") == "passwd"
    assert safe_filename('a<b>:"c|?*.txt') == "abc.txt"
    assert safe_filename("CON.txt") == "_CON.txt"
    assert safe_filename(" .. ") == "recovered.bin"
    assert len(safe_filename("n" * 400 + ".pdf")) == 150 and safe_filename("n" * 400 + ".pdf").endswith(".pdf")
    assert not is_risky("holiday.jpg")
    assert [kind_of(n) for n in ("a.DOCX", "b.jpg", "c.mp3", "d.mkv", "e.zip")] == [
        "Document", "Photo", "Audio", "Video", "File",
    ]


def test_capacity_above_the_message_limit(tmp_path):
    Image.new("RGB", (3200, 2400), (90, 90, 90)).save(tmp_path / "big.png")
    assert inspect_carrier(tmp_path / "big.png").capacity > crypto.MAX_MESSAGE_BYTES
    secret = secret_file(tmp_path, "s.bin", crypto.MAX_MESSAGE_BYTES + 50_000)
    out = embed_file(tmp_path / "big.png", tmp_path / "o.png", secret, PASSWORD)
    assert reveal(out.path, PASSWORD).data == secret.read_bytes()
    with pytest.raises(CapacityError, match="1 MB"):
        embed(tmp_path / "big.png", tmp_path / "t.png", "x" * (crypto.MAX_MESSAGE_BYTES + 1), PASSWORD)
