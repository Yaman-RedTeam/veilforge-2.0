"""Entropy and classic steganalysis statistics (chi-square and RS analysis)."""

from __future__ import annotations

import math

import numpy as np


def entropy(data: np.ndarray) -> float:
    """Shannon entropy in bits per byte of a uint8 array."""
    counts = np.bincount(data.reshape(-1), minlength=256)
    p = counts[counts > 0] / data.size
    return float(-(p * np.log2(p)).sum()) + 0.0


def block_entropy(channel: np.ndarray, block: int = 16) -> np.ndarray:
    """Entropy of each block, for a heat map. Large images use larger blocks."""
    height, width = channel.shape
    block = max(block, math.ceil(max(height, width) / 96))
    rows, cols = max(1, height // block), max(1, width // block)
    return np.array(
        [[entropy(channel[r * block : (r + 1) * block, c * block : (c + 1) * block]) for c in range(cols)] for r in range(rows)]
    )


def _upper_tail(statistic: float, dof: int) -> float:
    """P(chi-square with ``dof`` degrees of freedom > statistic), Wilson-Hilferty."""
    spread = 2.0 / (9.0 * dof)
    z = ((statistic / dof) ** (1.0 / 3.0) - (1.0 - spread)) / math.sqrt(spread)
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def _pair_statistic(first: np.ndarray, second: np.ndarray) -> tuple[float, int] | None:
    expected = (first + second) / 2.0
    keep = expected > 4
    if keep.sum() < 8:
        return None
    return float((((first - expected) ** 2)[keep] / expected[keep]).sum()), int(keep.sum()) - 1


def pair_probability(histogram: np.ndarray) -> float | None:
    """Westfeld chi-square: near 1 means each pair of values is suspiciously equal."""
    result = _pair_statistic(histogram[0::2].astype(float), histogram[1::2].astype(float))
    return None if result is None else _upper_tail(*result)


def _looks_replaced(histogram: np.ndarray) -> bool:
    """Balanced (2k, 2k+1) pairs while the neighbouring (2k+1, 2k+2) pairs are not.

    A smooth natural histogram balances both, so the second condition prevents
    the classic false positive of the plain chi-square test.
    """
    probability = pair_probability(histogram)
    if probability is None or probability <= 0.95:
        return False
    aligned = _pair_statistic(histogram[0::2].astype(float), histogram[1::2].astype(float))
    shifted = _pair_statistic(histogram[1:-1:2].astype(float), histogram[2::2].astype(float))
    return shifted is not None and shifted[0] > 3 * aligned[0]


def sequential_chi_square(samples: np.ndarray, steps: int = 20) -> float:
    """Fraction of the sample stream, from the start, that looks LSB-replaced."""
    longest = 0.0
    counts = np.zeros(256, dtype=np.int64)
    previous = 0
    for step in range(1, steps + 1):
        stop = samples.size * step // steps
        counts += np.bincount(samples[previous:stop], minlength=256)
        previous = stop
        if stop >= 2000 and _looks_replaced(counts):
            longest = step / steps
    return longest

def dct_chi_square(coefficients: np.ndarray) -> float | None:
    """Chi-square over JPEG coefficient pairs (2,3), (-2,-1), ... skipping 0 and 1."""
    limit = 128
    values = coefficients[(coefficients >= -limit) & (coefficients < limit)].astype(np.int64)
    histogram = np.bincount(values + limit, minlength=2 * limit)
    histogram[limit] = histogram[limit + 1] = 0
    return pair_probability(histogram)


_MASK = np.array([0, 1, 1, 0], dtype=np.int16)


def _variation(groups: np.ndarray) -> np.ndarray:
    return np.abs(np.diff(groups, axis=1)).sum(axis=1)


def _regular_singular(groups: np.ndarray, sign: int) -> tuple[float, float]:
    if sign > 0:
        flipped = groups ^ 1
    else:
        flipped = ((groups + 1) ^ 1) - 1
    mixed = np.where(_MASK == 1, flipped, groups)
    before, after = _variation(groups), _variation(mixed)
    return float((after > before).mean()), float((after < before).mean())


def rs_estimate(channel: np.ndarray) -> float | None:
    """Estimated share of samples carrying LSB-embedded data (0..1), or None if unreliable."""
    width = channel.shape[1] // 4 * 4
    if width < 4 or channel.size < 4096:
        return None
    groups = channel[:, :width].reshape(-1, 4).astype(np.int16)
    r, s = _regular_singular(groups, 1)
    rm, sm = _regular_singular(groups, -1)
    r1, s1 = _regular_singular(groups ^ 1, 1)
    rm1, sm1 = _regular_singular(groups ^ 1, -1)
    if r + s < 0.1 or rm + sm < 0.1:  # flat or saturated image
        return None
    d0, d1, m0, m1 = r - s, r1 - s1, rm - sm, rm1 - sm1
    a, b, c = 2 * (d1 + d0), m0 - m1 - d1 - 3 * d0, d0 - m0
    if abs(a) < 1e-12:
        roots = [] if abs(b) < 1e-12 else [-c / b]
    else:
        discriminant = b * b - 4 * a * c
        if discriminant < 0:
            return None
        roots = [(-b + sign * math.sqrt(discriminant)) / (2 * a) for sign in (1, -1)]
    if not roots:
        return None
    z = min(roots, key=abs)
    if abs(z - 0.5) < 1e-9:
        return None
    estimate = z / (z - 0.5)
    return float(min(max(estimate, 0.0), 1.0)) if -0.2 <= estimate <= 1.2 else None


def flat_area_speckles(pixels: np.ndarray, strip: int = 512) -> tuple[int, int, int, int, int]:
    """Look for single samples off by one inside perfectly flat areas.

    ``pixels`` is (height, width, colour channels). Where all eight neighbours of a pixel are
    identical, returns (flat samples examined, one higher, one lower, one step away from pure
    black or white, pixels that differ in any other way). The middle three count pixels with
    exactly one channel changed. A sample at 0 or 255 can only move one way, so it is counted
    apart from the ones that could have gone either way.

    Untouched flat graphics have next to none of these; LSB embedding leaves them scattered
    wherever it wrote into a flat area.
    """
    height, width, depth = pixels.shape
    examined = plus = minus = saturated = other = 0
    for top in range(0, max(height - 2, 0), strip):
        block = pixels[top : top + strip + 2]
        rows = block.shape[0]
        if rows < 3 or width < 3:
            break
        reference = block[:-2, :-2]
        flat = np.ones(reference.shape[:2], bool)
        for dy, dx in ((0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (2, 2)):
            flat &= (block[dy : rows - 2 + dy, dx : width - 2 + dx] == reference).all(axis=2)
        base = reference[flat]
        difference = block[1:-1, 1:-1][flat].astype(np.int16) - base.astype(np.int16)
        changed = (difference != 0).sum(axis=1)
        single = (changed == 1) & (np.abs(difference).sum(axis=1) == 1)
        at_limit = (((base == 0) | (base == 255)) & (difference != 0)).any(axis=1)
        total = difference.sum(axis=1)
        examined += int(flat.sum()) * depth
        plus += int((single & ~at_limit & (total == 1)).sum())
        minus += int((single & ~at_limit & (total == -1)).sum())
        saturated += int((single & at_limit).sum())
        other += int(((changed > 0) & ~single).sum())
    return examined, plus, minus, saturated, other


def speckles_suggest_embedding(examined: int, plus: int, minus: int, saturated: int, other: int) -> bool:
    """Whether the speckles look like embedding rather than the picture's own detail.

    They must be numerous, far outnumber other irregularities and, where both directions were
    possible, go both ways. The thresholds were tuned on clean Windows system graphics; they
    are a heuristic, not a proof.
    """
    either_way = plus + minus
    lone = either_way + saturated
    return (
        examined >= MIN_FLAT_SAMPLES
        and lone >= MIN_SPECKLES
        and lone >= MIN_SPECKLE_RATE * examined
        and lone >= SPECKLE_PURITY * max(other, 1)
        and (either_way < MIN_SPECKLES or min(plus, minus) >= SPECKLE_BALANCE * either_way)
    )


MIN_FLAT_SAMPLES = 50_000
MIN_SPECKLES = 30
MIN_SPECKLE_RATE = 5e-5
SPECKLE_PURITY = 8
SPECKLE_BALANCE = 0.2
