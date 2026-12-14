import numpy as np
import pytest
from conftest import PASSWORD
from PIL import Image

from veilforge.core import crypto
from veilforge.core.errors import CapacityError, ExtractionError, ImageError, VeilForgeError
from veilforge.core.stego import embed, extract, inspect_carrier

MESSAGE = "Secret: مرحبا · 你好 · 🔐\nsecond line"


def test_positions_are_distinct_prefix_stable_and_key_dependent():
    a = crypto.keyed_positions(b"k" * 32, 5000, 100)
    b = crypto.keyed_positions(b"k" * 32, 5000, 2400)
    assert np.array_equal(a, b[:100])
    assert len(np.unique(b)) == 2400 and b.max() < 5000
    assert not np.array_equal(a, crypto.keyed_positions(b"j" * 32, 5000, 100))
    excluded = b[:50]
    assert not np.isin(crypto.keyed_positions(b"k" * 32, 5000, 2000, exclude=excluded), excluded).any()


@pytest.mark.parametrize(
    "name,mode,output",
    [
        ("a.png", "RGB", "o.png"),
        ("a.png", "RGBA", "o.png"),
        ("a.png", "RGBA", "o.tif"),
        ("a.png", "L", "o.bmp"),
        ("a.png", "LA", "o.png"),
        ("a.png", "P", "o.png"),
        ("a.png", "1", "o.png"),
        ("a.bmp", "RGB", "o.bmp"),
        ("a.bmp", "RGB", "o.png"),
        ("a.tif", "RGB", "o.tif"),
        ("a.tif", "CMYK", "o.tif"),
        ("a.jpg", "RGB", "o.jpg"),
        ("a.jpeg", "L", "o.jpeg"),
    ],
)
def test_round_trip(make_image, tmp_path, name, mode, output):
    source = make_image(name, mode)
    before = source.read_bytes()
    result = embed(source, tmp_path / output, MESSAGE, PASSWORD)
    assert extract(result.path, PASSWORD) == MESSAGE
    assert source.read_bytes() == before
    assert not list(tmp_path.glob(".vf_*"))


def test_non_ascii_paths(tmp_path, make_image):
    folder = tmp_path / "ünï çødé 图"
    folder.mkdir()
    for suffix in (".png", ".jpg"):
        source = make_image("src" + suffix)
        moved = folder / ("мой файл" + suffix)
        moved.write_bytes(source.read_bytes())
        out = embed(moved, folder / ("выход" + suffix), MESSAGE, PASSWORD).path
        assert extract(out, PASSWORD) == MESSAGE


@pytest.mark.parametrize("options", [{"progressive": True}, {"quality": 60}, {"subsampling": 0, "quality": 98}])
def test_jpeg_variants_keep_metadata_and_tables(make_image, tmp_path, options):
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    source = make_image("a.jpg", exif=exif.tobytes(), comment=b"hello", **options)
    out = embed(source, tmp_path / "o.jpg", MESSAGE, PASSWORD).path
    assert extract(out, PASSWORD) == MESSAGE
    with Image.open(source) as a, Image.open(out) as b:
        assert a.quantization == b.quantization
        assert b.getexif()[0x010F] == "TestCam"
        assert b.info.get("comment") == b"hello"
        assert not b.info.get("progressive")  # written as baseline, and the user is told
        if options.get("progressive"):
            assert any("Progressive" in note for note in inspect_carrier(source).notes)
        # coefficients change by one quantisation step, so pixels stay close
        assert np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).mean() < 6


def test_raster_changes_are_at_most_one_level(make_image, tmp_path):
    source = make_image("a.png")
    out = embed(source, tmp_path / "o.png", MESSAGE, PASSWORD).path
    difference = np.abs(np.asarray(Image.open(source), np.int16) - np.asarray(Image.open(out), np.int16))
    assert difference.max() == 1


def test_extreme_pixel_values(tmp_path):
    for value in (0, 255):
        source = tmp_path / f"flat{value}.png"
        Image.new("RGB", (64, 64), (value,) * 3).save(source)
        out = embed(source, tmp_path / f"o{value}.png", MESSAGE, PASSWORD).path
        assert extract(out, PASSWORD) == MESSAGE


@pytest.mark.parametrize("name", ["a.png", "a.jpg"])
def test_wrong_password_and_clean_image_fail_the_same_way(make_image, tmp_path, name):
    source = make_image(name)
    out = embed(source, tmp_path / ("o" + source.suffix), MESSAGE, PASSWORD).path
    errors = []
    for path, password in ((out, "wrong password"), (source, PASSWORD)):
        with pytest.raises(ExtractionError) as info:
            extract(path, password)
        errors.append(str(info.value))
    assert errors[0] == errors[1]


def test_tampering_is_detected(make_image, tmp_path):
    out = embed(make_image("a.png"), tmp_path / "o.png", MESSAGE, PASSWORD).path
    pixels = np.array(Image.open(out))
    pixels ^= 1
    Image.fromarray(pixels).save(out)
    with pytest.raises(ExtractionError):
        extract(out, PASSWORD)


def test_recompressed_jpeg_loses_message(make_image, tmp_path):
    out = embed(make_image("a.jpg"), tmp_path / "o.jpg", MESSAGE, PASSWORD).path
    Image.open(out).save(tmp_path / "again.jpg", quality=80)
    with pytest.raises(ExtractionError):
        extract(tmp_path / "again.jpg", PASSWORD)


def test_capacity_is_exact(make_image, tmp_path):
    source = make_image("a.png", size=(100, 100))
    capacity = inspect_carrier(source).capacity
    rng = np.random.default_rng(3)
    text = "".join(chr(c) for c in rng.integers(33, 127, capacity * 2))  # barely compressible
    import zlib

    fits = text
    while len(zlib.compress(fits.encode(), 9)) > capacity:
        fits = fits[:-8]
    out = embed(source, tmp_path / "o.png", fits, PASSWORD).path
    assert extract(out, PASSWORD) == fits
    with pytest.raises(CapacityError):
        embed(source, tmp_path / "p.png", text, PASSWORD)
    assert not (tmp_path / "p.png").exists()


def test_rejections(make_image, tmp_path):
    source = make_image("a.png", "RGBA")
    with pytest.raises(VeilForgeError):
        embed(source, source, MESSAGE, PASSWORD)
    with pytest.raises(ImageError):
        embed(source, tmp_path / "o.bmp", MESSAGE, PASSWORD)  # would drop alpha
    with pytest.raises(ImageError):
        embed(source, tmp_path / "o.jpg", MESSAGE, PASSWORD)  # lossy
    with pytest.raises(ValueError):
        embed(source, tmp_path / "o.png", MESSAGE, "short")
    with pytest.raises(ValueError):
        embed(source, tmp_path / "o.png", "", PASSWORD)
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"not an image")
    with pytest.raises(ImageError):
        inspect_carrier(junk)
    frames = [Image.new("RGB", (40, 40), c) for c in ("red", "blue")]
    frames[0].save(tmp_path / "multi.tif", save_all=True, append_images=frames[1:])
    with pytest.raises(ImageError):
        inspect_carrier(tmp_path / "multi.tif")
