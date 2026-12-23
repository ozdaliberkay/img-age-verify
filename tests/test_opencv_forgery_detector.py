"""US-2 white-box tests: classical copy-move forgery detection (SIFT / ORB / AKAZE + RANSAC).

Every test uses synthetic images built in tests/helpers.py, so no image files or downloads are needed.
Test IDs (TC-2xx) refer to docs/STD_US2_KLASIK_SAHTECILIK.md.
"""

from __future__ import annotations

import numpy as np
import pytest

from config import Config
from detectors import DetectorStatus, OpenCVForgeryDetector, VerdictLevel
from detectors.opencv_forgery_detector import (
    CopyMoveCluster,
    dedupe_keypoints,
    estimate_copy_direction,
    find_clusters,
    forgery_score,
    orient_cluster,
    self_match,
)
from tests.helpers import (
    encode,
    encode_jpeg,
    paste_copy,
    paste_rotated_copy,
    textured_image,
)

SRC_XY, DST_XY, SIZE = (80, 60), (320, 300), 110


def _inside(bbox, x, y, w, h, tol=12):  # pylint: disable=too-many-arguments,too-many-positional-arguments
    """True when bbox [x1, y1, x2, y2] lies within the (x, y, w, h) block, allowing a small tolerance."""
    x1, y1, x2, y2 = bbox
    return x1 >= x - tol and y1 >= y - tol and x2 <= x + w + tol and y2 <= y + h + tol


# ----------------------------------------------------------------------------- TC-201
def test_clean_image_has_no_copy_regions():
    result = OpenCVForgeryDetector().analyze(encode(textured_image(seed=0)))

    assert result.status == DetectorStatus.COMPLETED
    assert result.verdict == VerdictLevel.CLEAN
    assert result.score < Config.AI_THRESHOLD_SUSPICIOUS
    assert result.details["regions"] == []
    assert {a["algorithm"] for a in result.details["algorithms"]} == {"SIFT", "ORB", "AKAZE"}


# ----------------------------------------------------------------------------- TC-202
@pytest.mark.parametrize("seed", [0, 2])
def test_copy_move_is_detected_and_localised(seed):
    forged = paste_copy(textured_image(seed=seed), SRC_XY, DST_XY, SIZE)
    result = OpenCVForgeryDetector().analyze(encode(forged))

    assert result.verdict == VerdictLevel.AI_DETECTED
    assert result.score >= Config.AI_THRESHOLD_DETECTED
    assert result.details["agreeing_algorithms"] >= 2  # SIFT, ORB and AKAZE confirm each other

    region = result.details["regions"][0]
    assert region["direction_known"] is True
    assert _inside(region["source_bbox"], *SRC_XY, SIZE, SIZE)
    assert _inside(region["target_bbox"], *DST_XY, SIZE, SIZE)
    # Pure translation: shift = DST - SRC, no rotation, scale 1.
    assert region["transform"]["dx"] == pytest.approx(DST_XY[0] - SRC_XY[0], abs=4)
    assert region["transform"]["dy"] == pytest.approx(DST_XY[1] - SRC_XY[1], abs=4)
    assert abs(region["transform"]["rotation_deg"]) < 2
    assert region["transform"]["scale"] == pytest.approx(1.0, abs=0.02)
    assert result.details["match_lines"], "UI needs match lines to draw on the image"


# ----------------------------------------------------------------------------- TC-202b
@pytest.mark.parametrize("encoder", [encode, encode_jpeg], ids=["png", "jpeg"])
@pytest.mark.parametrize("seed", [0, 3])
def test_copy_pasted_to_the_left_keeps_true_source_and_direction(seed, encoder):
    """The copy is pasted up-left of the original: boxes must not swap and the shift must be negative."""
    src_xy, dst_xy = DST_XY, SRC_XY  # original block at (320, 300), pasted at (80, 60)
    forged = paste_copy(textured_image(seed=seed), src_xy, dst_xy, SIZE)
    result = OpenCVForgeryDetector().analyze(encoder(forged))

    region = result.details["regions"][0]
    assert region["direction_known"] is True
    assert _inside(region["source_bbox"], *src_xy, SIZE, SIZE), "Kaynak kutusu orijinal bölgede olmalı"
    assert _inside(region["target_bbox"], *dst_xy, SIZE, SIZE), "Kopya kutusu yapıştırılan bölgede olmalı"
    assert region["transform"]["dx"] == pytest.approx(dst_xy[0] - src_xy[0], abs=4)  # -240
    assert region["transform"]["dy"] == pytest.approx(dst_xy[1] - src_xy[1], abs=4)  # -240
    lx1, ly1, lx2, ly2, _ = result.details["match_lines"][0]
    assert _inside([lx1, ly1, lx1, ly1], *src_xy, SIZE, SIZE)
    assert _inside([lx2, ly2, lx2, ly2], *dst_xy, SIZE, SIZE)


def test_rotated_copy_pasted_to_the_left_points_back_to_original():
    original_xy, pasted_xy = (300, 300), (60, 80)
    forged = paste_rotated_copy(textured_image(seed=2), original_xy, pasted_xy, angle=30)
    region = OpenCVForgeryDetector().analyze(encode(forged)).details["regions"][0]

    assert region["direction_known"] is True
    assert _inside(region["source_bbox"], *original_xy, 120, 120)
    assert _inside(region["target_bbox"], *pasted_xy, 120, 120)
    assert region["transform"]["dx"] < 0
    assert region["transform"]["dy"] < 0


# ----------------------------------------------------------------------------- TC-203
def test_copy_move_survives_jpeg_compression():
    forged = paste_copy(textured_image(seed=1), SRC_XY, DST_XY, SIZE)
    result = OpenCVForgeryDetector().analyze(encode_jpeg(forged, quality=85))

    assert result.verdict == VerdictLevel.AI_DETECTED
    assert len(result.details["regions"]) >= 1


# ----------------------------------------------------------------------------- TC-204
def test_rotated_copy_is_found_by_akaze():
    forged = paste_rotated_copy(textured_image(seed=2), angle=30)
    result = OpenCVForgeryDetector(algorithms=["AKAZE"]).analyze(encode(forged))

    assert result.verdict in (VerdictLevel.AI_DETECTED, VerdictLevel.SUSPICIOUS)
    assert result.details["regions"][0]["transform"]["rotation_deg"] == pytest.approx(-30, abs=5)


# ----------------------------------------------------------------------------- TC-205
def test_flat_image_is_not_evaluated_and_does_not_vote():
    result = OpenCVForgeryDetector().analyze(encode(np.full((120, 160, 3), 90, np.uint8)))

    assert result.status == DetectorStatus.COMPLETED
    assert result.verdict == VerdictLevel.UNAVAILABLE
    assert result.score is None  # VerdictEngine ignores modules without a score
    assert "yeterli anahtar nokta yok" in result.summary


@pytest.mark.parametrize(
    "payload, message",
    [
        (b"not an image", "okunamadı"),
        (encode(np.zeros((20, 20, 3), np.uint8)), "çok küçük"),
    ],
)
def test_invalid_or_tiny_image_returns_controlled_error(payload, message):
    result = OpenCVForgeryDetector().analyze(payload)
    assert result.status == DetectorStatus.ERROR
    assert message in result.summary


def test_unknown_algorithm_name_is_reported():
    result = OpenCVForgeryDetector(algorithms=["SURF_X"]).analyze(encode(textured_image(256)))
    assert result.status == DetectorStatus.ERROR
    assert "SURF_X" in result.summary


# ----------------------------------------------------------------------------- unit level (white-box)
def test_ratio_test_rejects_ambiguous_repeated_descriptors():
    """Three identical descriptors (repetitive texture) are ambiguous; one unique pair is accepted."""
    import cv2

    points = np.array([[0, 0], [100, 0], [200, 0], [0, 100], [100, 100]], np.float32)
    descriptors = np.array(
        [[10] * 8, [10] * 8, [10] * 8, [200] * 8, [201] * 8], dtype=np.float32
    )  # rows 0-2 repeat 3 times, rows 3-4 are a unique copy pair
    src, dst = self_match(points, descriptors, cv2.NORM_L2, ratio=0.6, min_shift=20)

    assert len(src) == 1
    assert src[0].tolist() == [0, 100]
    assert dst[0].tolist() == [100, 100]


def test_min_shift_discards_neighbouring_keypoints():
    import cv2

    points = np.array([[0, 0], [5, 0], [300, 300]], np.float32)
    descriptors = np.array([[1] * 8, [1.1] * 8, [90] * 8], np.float32)
    src, _ = self_match(points, descriptors, cv2.NORM_L2, ratio=0.6, min_shift=20)
    assert len(src) == 0


def test_ransac_separates_consistent_copy_from_random_pairs():
    rng = np.random.default_rng(3)
    src_copy = rng.uniform(0, 100, (25, 2)).astype(np.float32)
    dst_copy = src_copy + np.array([150, 40], np.float32)  # one copy-move operation
    src_noise = rng.uniform(0, 400, (15, 2)).astype(np.float32)
    dst_noise = rng.uniform(0, 400, (15, 2)).astype(np.float32)

    clusters = find_clusters(
        np.vstack([src_copy, src_noise]), np.vstack([dst_copy, dst_noise]),
        min_inliers=10, max_clusters=3, reproj_threshold=3.0,
    )

    assert len(clusters) == 1
    assert clusters[0].inliers >= 25
    info = clusters[0].transform_info()
    assert (info["dx"], info["dy"]) == pytest.approx((150, 40), abs=1)


def test_dedupe_keeps_strongest_keypoint_per_location():
    import cv2

    kps = [cv2.KeyPoint(10.2, 10.1, 5, 0, 0.1), cv2.KeyPoint(9.8, 9.9, 5, 90, 0.9), cv2.KeyPoint(50, 50, 5, 0, 0.5)]
    kept = dedupe_keypoints(kps, limit=10)
    assert len(kept) == 2
    assert kept[0].response == pytest.approx(0.9)


def test_forgery_score_is_monotonic_and_bounded():
    m = Config.FORGERY_MIN_INLIERS
    assert forgery_score(0, 0, m) < 0.1
    assert forgery_score(m, 1, m) == pytest.approx(0.5)
    assert forgery_score(m, 1, m) < forgery_score(m, 3, m) < forgery_score(m + 20, 3, m) <= 0.98


def test_orient_cluster_flips_pairs_when_copy_is_on_the_source_side():
    """White-box: the seam check decides direction independently of the temporary (left-first) order."""
    import cv2

    original_xy, pasted_xy = (320, 300), (80, 60)  # copy pasted to the LEFT -> left-first order is wrong
    gray = cv2.cvtColor(paste_copy(textured_image(seed=1), original_xy, pasted_xy, SIZE), cv2.COLOR_RGB2GRAY)
    rng = np.random.default_rng(0)
    left = rng.uniform(15, 95, (30, 2)).astype(np.float32) + np.array(pasted_xy, np.float32)
    shift = np.array(original_xy, np.float32) - np.array(pasted_xy, np.float32)
    raw = CopyMoveCluster(left, left + shift, np.array([[1, 0, shift[0]], [0, 1, shift[1]]], np.float64))

    assert estimate_copy_direction(gray, raw) is False  # raw.dst is the original, not the copy
    oriented, known = orient_cluster(gray, raw)
    assert known is True
    assert oriented.transform_info()["dx"] == pytest.approx(-240)
    assert np.allclose(oriented.src, raw.dst)
    assert np.allclose(oriented.dst, raw.src)


def test_direction_is_unknown_when_no_pasted_area_is_found():
    """No seam evidence (random image, fake cluster) -> do not guess the direction."""
    gray = np.random.default_rng(5).integers(0, 255, (200, 200)).astype(np.uint8)
    pts = np.array([[20, 20], [40, 30], [30, 50]], np.float32)
    fake = CopyMoveCluster(pts, pts + 100, np.array([[1, 0, 100], [0, 1, 100]], np.float64))

    oriented, known = orient_cluster(gray, fake)
    assert known is False
    assert oriented is fake
