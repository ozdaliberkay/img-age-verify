"""US-2: Classical (non-AI) copy-move forgery detection with SIFT, ORB and AKAZE keypoints.

Copy-move forgery = a region of the image is copied and pasted somewhere else in the *same* image
(e.g. to hide an object or duplicate a person). The copied region carries the same local texture,
so its keypoint descriptors match the original region's descriptors.

Pipeline (run independently for every keypoint algorithm):

1. Detect keypoints + descriptors on the grayscale image (downscaled to ``FORGERY_MAX_SIDE``).
2. **Self-matching**: match the descriptor set against itself (k-NN). The trivial self match is
   skipped and a 2NN ratio test keeps only *unique* correspondences, which suppresses repetitive
   textures (bricks, tiles, windows) that would otherwise look like copies.
3. Pairs closer than ``FORGERY_MIN_SHIFT`` pixels are discarded (neighbouring keypoints are similar).
4. **RANSAC** fits a similarity transform (translation + rotation + scale) to the pairs.
   A copy-move operation produces many pairs that agree on the *same* transform; random matches do not.
   Up to ``FORGERY_MAX_CLUSTERS`` independent copy operations are extracted.
5. The largest inlier count (and agreement between algorithms) is mapped to a forgery probability.
6. **Direction (source vs. copy)**: keypoints cannot tell which of two identical regions is the original.
   The pasted block leaves a *seam*: along its border the image jumps from pasted to original pixels,
   while the border of the original region continues smoothly. ``estimate_copy_direction`` compares the
   gradient on both borders; the region with the stronger seam is the copy. If the difference is too
   small the direction is reported as unknown instead of guessing.

Strategy pattern: each algorithm is a ``FeatureAlgorithm`` entry in ``FEATURE_ALGORITHMS``;
adding e.g. BRISK only needs one new entry.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from config import Config
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel, score_to_verdict
from detectors.image_utils import ImageDecodeError, decode_rgb, resize_max_side, to_gray

MIN_IMAGE_SIDE = 32  # pixels; smaller images do not contain enough structure for keypoints
MAX_LINES_PER_REGION = 120  # match lines sent to the UI per region (keeps the payload small)


# --------------------------------------------------------------------------- data classes
@dataclass(frozen=True)
class FeatureAlgorithm:
    """One keypoint algorithm: how to build it and which descriptor distance it uses."""

    name: str
    factory: Callable[[int], Any]
    norm_type: int


@dataclass
class CopyMoveCluster:
    """A group of keypoint pairs that agree on one copy-move transform."""

    src: np.ndarray  # (N, 2) points of the original region (after orient_cluster)
    dst: np.ndarray  # (N, 2) points of the pasted region (after orient_cluster)
    matrix: np.ndarray  # 2x3 similarity transform src -> dst

    @property
    def inliers(self) -> int:
        return len(self.src)

    def flipped(self) -> CopyMoveCluster:
        """Same copy pair seen from the other side (dst becomes the original region)."""
        import cv2

        return CopyMoveCluster(self.dst, self.src, cv2.invertAffineTransform(self.matrix))

    def transform_info(self) -> dict[str, float]:
        a, b, _ = self.matrix[0]
        # Shift = how far the copy's centre moved from the original's centre (sign = real direction).
        # The matrix translation is not used: with rotation it describes a turn around pixel (0, 0).
        dx, dy = (self.dst.mean(axis=0) - self.src.mean(axis=0)).tolist()
        # "+ 0.0" turns -0.0 into 0.0 so the UI never shows "-0°".
        return {
            "dx": round(float(dx), 1) + 0.0,
            "dy": round(float(dy), 1) + 0.0,
            "rotation_deg": round(math.degrees(math.atan2(-float(b), float(a))), 0) + 0.0,
            "scale": round(math.hypot(float(a), float(b)), 3),
        }


@dataclass
class AlgorithmReport:
    """Result of one keypoint algorithm on the image."""

    name: str
    keypoints: int = 0
    candidate_pairs: int = 0
    clusters: list[CopyMoveCluster] = field(default_factory=list)
    error: str | None = None

    @property
    def best_inliers(self) -> int:
        return max((c.inliers for c in self.clusters), default=0)

    @property
    def detected(self) -> bool:
        return self.best_inliers >= Config.FORGERY_MIN_INLIERS

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.name,
            "keypoints": self.keypoints,
            "candidate_pairs": self.candidate_pairs,
            "clusters": len(self.clusters),
            "best_inliers": self.best_inliers,
            "detected": self.detected,
            "error": self.error,
        }


# --------------------------------------------------------------------------- algorithms
def _akaze_factory(_: int) -> Any:
    import cv2

    # OpenCV 4.x: cv2.AKAZE_create; OpenCV 5 (contrib) moved it to cv2.xfeatures2d.
    create = getattr(cv2, "AKAZE_create", None) or getattr(getattr(cv2, "xfeatures2d", None), "AKAZE_create", None)
    if create is None:
        raise RuntimeError("Bu OpenCV sürümünde AKAZE bulunamadı")
    return create(threshold=Config.FORGERY_AKAZE_THRESHOLD)


def _build_algorithms() -> dict[str, FeatureAlgorithm]:
    import cv2

    return {
        "SIFT": FeatureAlgorithm("SIFT", lambda n: cv2.SIFT_create(nfeatures=n), cv2.NORM_L2),
        "ORB": FeatureAlgorithm(
            "ORB", lambda n: cv2.ORB_create(nfeatures=n, scaleFactor=1.2, nlevels=8), cv2.NORM_HAMMING
        ),
        "AKAZE": FeatureAlgorithm("AKAZE", _akaze_factory, cv2.NORM_HAMMING),
    }


# --------------------------------------------------------------------------- pure helper functions
def dedupe_keypoints(keypoints: Sequence[Any], limit: int) -> list[Any]:
    """Keep the strongest keypoint per pixel location (SIFT/ORB emit duplicates with other
    orientations / octaves, which would match each other) and at most ``limit`` keypoints."""
    best: dict[tuple[int, int], Any] = {}
    for kp in keypoints:
        key = (int(round(kp.pt[0])), int(round(kp.pt[1])))
        if key not in best or kp.response > best[key].response:
            best[key] = kp
    return sorted(best.values(), key=lambda k: k.response, reverse=True)[:limit]


def extract_features(gray: np.ndarray, algorithm: FeatureAlgorithm) -> tuple[np.ndarray, np.ndarray | None]:
    """Detect + describe keypoints. Returns (points (N, 2), descriptors or None)."""
    detector = algorithm.factory(Config.FORGERY_MAX_KEYPOINTS)
    keypoints = dedupe_keypoints(detector.detect(gray, None), Config.FORGERY_MAX_KEYPOINTS)
    if not keypoints:
        return np.empty((0, 2), np.float32), None
    keypoints, descriptors = detector.compute(gray, keypoints)
    points = np.array([kp.pt for kp in keypoints], dtype=np.float32).reshape(-1, 2)
    return points, descriptors


def _unique_partner(i: int, neighbours: Sequence[Any], ratio: float) -> int | None:
    """Index of keypoint i's match if it passes the 2NN ratio test, else None.

    ">=" also rejects the 0/0 case: several identical copies (tiles, repeated texture) are ambiguous.
    """
    others = [m for m in neighbours if m.trainIdx != i]
    if len(others) < 2 or others[0].distance >= ratio * others[1].distance:
        return None
    return others[0].trainIdx


def _canonical(p: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Left-most point first, so every pair of one copy operation points in the same direction for RANSAC.

    This is only a consistent *temporary* order; the real source/copy direction is decided later by
    ``orient_cluster`` from the paste seam."""
    return (p, q) if (p[0], p[1]) <= (q[0], q[1]) else (q, p)


def self_match(
    points: np.ndarray,
    descriptors: np.ndarray | None,
    norm_type: int,
    ratio: float,
    min_shift: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Match descriptors against themselves; returns canonical (src, dst) point pairs.

    For keypoint i the k-NN list is [i itself, best other, second best other, ...].
    Lowe's 2NN ratio test on the two best *other* neighbours keeps only unambiguous matches.
    """
    import cv2

    if descriptors is None or len(points) < 3:
        return np.empty((0, 2), np.float32), np.empty((0, 2), np.float32)

    knn = cv2.BFMatcher(norm_type).knnMatch(descriptors, descriptors, k=3)
    pairs = {}
    for i, neighbours in enumerate(knn):
        j = _unique_partner(i, neighbours, ratio)
        if j is None or float(np.hypot(*(points[i] - points[j]))) < min_shift:
            continue
        pairs.setdefault((min(i, j), max(i, j)), _canonical(points[i], points[j]))
    src = [a for a, _ in pairs.values()]
    dst = [b for _, b in pairs.values()]
    return np.array(src, np.float32).reshape(-1, 2), np.array(dst, np.float32).reshape(-1, 2)


def find_clusters(
    src: np.ndarray,
    dst: np.ndarray,
    min_inliers: int,
    max_clusters: int,
    reproj_threshold: float,
) -> list[CopyMoveCluster]:
    """Repeated RANSAC: each pass extracts the largest group of pairs sharing one similarity transform."""
    import cv2

    clusters: list[CopyMoveCluster] = []
    remaining_src, remaining_dst = src, dst
    for _ in range(max_clusters):
        if len(remaining_src) < max(min_inliers, 3):
            break
        matrix, mask = cv2.estimateAffinePartial2D(
            remaining_src,
            remaining_dst,
            method=cv2.RANSAC,
            ransacReprojThreshold=reproj_threshold,
            maxIters=2000,
            confidence=0.99,
        )
        if matrix is None or mask is None:
            break
        inlier = mask.ravel().astype(bool)
        if int(inlier.sum()) < min_inliers:
            break
        clusters.append(CopyMoveCluster(remaining_src[inlier], remaining_dst[inlier], matrix))
        remaining_src, remaining_dst = remaining_src[~inlier], remaining_dst[~inlier]
    return clusters


def _seam_strength(gradient: np.ndarray, mask: np.ndarray) -> float:
    """Mean gradient on the mask border divided by the mean gradient in a band around it (~1 = no seam)."""
    import cv2

    border = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    wide = np.ones((13, 13), np.uint8)
    band = ((cv2.dilate(mask, wide) - cv2.erode(mask, wide)) > 0) & ~border
    if not border.any() or not band.any():
        return 0.0
    return float(gradient[border].mean() / (gradient[band].mean() + 1e-6))


def _pasted_mask(gray: np.ndarray, cluster: CopyMoveCluster) -> np.ndarray | None:
    """Pixels around ``cluster.dst`` whose value equals the transformed ``src`` content (the copied area)."""
    import cv2

    h, w = gray.shape
    moved = cv2.warpAffine(gray, cluster.matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=-1000.0)
    agree = (np.abs(gray - moved) < Config.FORGERY_SEAM_TOLERANCE).astype(np.uint8)
    agree = cv2.morphologyEx(agree, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    _, labels = cv2.connectedComponents(agree)
    xs = np.clip(cluster.dst[:, 0].astype(int), 0, w - 1)
    ys = np.clip(cluster.dst[:, 1].astype(int), 0, h - 1)
    ids = labels[ys, xs]
    ids = ids[ids > 0]
    if ids.size == 0:
        return None
    return (labels == np.bincount(ids).argmax()).astype(np.uint8)


def estimate_copy_direction(gray: np.ndarray, cluster: CopyMoveCluster) -> bool | None:
    """True: ``cluster.dst`` is the pasted copy; False: ``cluster.src`` is; None: cannot be decided."""
    import cv2

    gray = gray.astype(np.float32)
    mask_dst = _pasted_mask(gray, cluster)
    if mask_dst is None:
        return None
    h, w = gray.shape
    mask_src = (cv2.warpAffine(mask_dst, cv2.invertAffineTransform(cluster.matrix), (w, h),
                               flags=cv2.INTER_NEAREST) > 0).astype(np.uint8)
    gradient = cv2.magnitude(cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1))
    seam_dst, seam_src = _seam_strength(gradient, mask_dst), _seam_strength(gradient, mask_src)
    if max(seam_dst, seam_src) < Config.FORGERY_SEAM_RATIO * max(min(seam_dst, seam_src), 1e-6):
        return None
    return seam_dst > seam_src


def orient_cluster(gray: np.ndarray, cluster: CopyMoveCluster) -> tuple[CopyMoveCluster, bool]:
    """Return the cluster with src = original and dst = copy, plus whether that direction is known."""
    dst_is_copy = estimate_copy_direction(gray, cluster)
    if dst_is_copy is None:
        return cluster, False
    return (cluster if dst_is_copy else cluster.flipped()), True


def forgery_score(best_inliers: int, agreeing_algorithms: int, min_inliers: int) -> float:
    """Logistic map: ``min_inliers`` -> 0.5; every extra algorithm that confirms the copy raises it."""
    logit = (best_inliers - min_inliers) / 4.0 + 0.8 * max(0, agreeing_algorithms - 1)
    score = 1.0 / (1.0 + math.exp(-logit))
    return float(min(0.98, max(0.02, score)))


def _bbox(points: np.ndarray, scale: float) -> list[int]:
    x1, y1 = points.min(axis=0) / scale
    x2, y2 = points.max(axis=0) / scale
    pad = 6 / scale
    return [int(x1 - pad), int(y1 - pad), int(x2 + pad), int(y2 + pad)]


# --------------------------------------------------------------------------- detector
class OpenCVForgeryDetector(BaseDetector):
    """Classical CV copy-move detector (US-2): SIFT + ORB + AKAZE self-matching with RANSAC verification."""

    detector_id = "opencv_forgery_detector"
    name = "OpenCV (SIFT / ORB / AKAZE) Kopyala-Yapıştır Analizi"
    category = "forensics"
    version_target = "v0.2"
    enabled = True

    def __init__(self, algorithms: Sequence[str] | None = None) -> None:
        self.algorithm_names = list(algorithms or Config.FORGERY_ALGORITHMS)

    def analyze(self, image_bytes: bytes, context: dict[str, Any] | None = None) -> DetectorResult:
        try:
            rgb = decode_rgb(image_bytes)
        except ImageDecodeError as exc:
            return self.error_result(str(exc))
        if min(rgb.shape[:2]) < MIN_IMAGE_SIDE:
            return self.error_result(
                f"Anahtar nokta analizi için görsel çok küçük (en az {MIN_IMAGE_SIDE}×{MIN_IMAGE_SIDE} piksel gerekir)."
            )

        try:
            available = _build_algorithms()
        except ImportError:
            return self.error_result("OpenCV (opencv-python) kurulu değil.")

        unknown = [n for n in self.algorithm_names if n not in available]
        if unknown:
            return self.error_result(f"Bilinmeyen anahtar nokta algoritması: {', '.join(unknown)}")

        small, scale = resize_max_side(rgb, Config.FORGERY_MAX_SIDE)
        gray = to_gray(small).astype(np.uint8)
        reports = [self._run_algorithm(gray, available[n]) for n in self.algorithm_names]
        return self._build_result(reports, scale, gray)

    # ------------------------------------------------------------------ per algorithm
    @staticmethod
    def _run_algorithm(gray: np.ndarray, algorithm: FeatureAlgorithm) -> AlgorithmReport:
        report = AlgorithmReport(algorithm.name)
        try:
            points, descriptors = extract_features(gray, algorithm)
            report.keypoints = len(points)
            src, dst = self_match(
                points, descriptors, algorithm.norm_type, Config.FORGERY_RATIO, Config.FORGERY_MIN_SHIFT
            )
            report.candidate_pairs = len(src)
            report.clusters = find_clusters(
                src, dst, Config.FORGERY_MIN_INLIERS, Config.FORGERY_MAX_CLUSTERS, Config.FORGERY_RANSAC_THRESHOLD
            )
        except Exception as exc:  # pylint: disable=broad-exception-caught  # one failing algorithm must not hide the others
            report.error = str(exc)
        return report

    # ------------------------------------------------------------------ aggregation
    def _build_result(self, reports: list[AlgorithmReport], scale: float, gray: np.ndarray) -> DetectorResult:
        working = [r for r in reports if r.error is None]
        if not working:
            return self.error_result(
                "Hiçbir anahtar nokta algoritması çalıştırılamadı.",
                algorithms=[r.to_dict() for r in reports],
            )

        details = self._base_details(reports, gray.shape[:2])
        findings = [self._algorithm_line(r) for r in reports]
        featureless = self._featureless_result(working, findings, details)
        if featureless is not None:
            return featureless

        return self._scored_result(working, findings, details, scale, gray)

    def _scored_result(
        self,
        working: list[AlgorithmReport],
        findings: list[str],
        details: dict[str, Any],
        scale: float,
        gray: np.ndarray,
    ) -> DetectorResult:
        best, agreeing, score = self._aggregate(working)
        regions, lines = self._regions(best, scale, gray)  # empty when no cluster reaches FORGERY_MIN_INLIERS
        details.update(
            regions=regions,
            match_lines=lines,
            forgery_probability=round(score, 4),
            primary_algorithm=best.name if regions else None,
            agreeing_algorithms=agreeing,
        )
        return self.make_result(
            status=DetectorStatus.COMPLETED,
            verdict=score_to_verdict(score),
            confidence=round(abs(score - 0.5) * 2, 4),
            score=round(score, 4),
            summary=self._summary(regions, agreeing, len(working)),
            findings=findings + [self._region_line(g) for g in regions],
            details=details,
        )

    def _featureless_result(
        self, working: list[AlgorithmReport], findings: list[str], details: dict[str, Any]
    ) -> DetectorResult | None:
        if sum(r.keypoints for r in working) >= Config.FORGERY_MIN_INLIERS * 2:
            return None
        # Flat / featureless images (e.g. a single colour): no evidence either way, so no vote.
        return self.make_result(
            status=DetectorStatus.COMPLETED,
            verdict=VerdictLevel.UNAVAILABLE,
            score=None,
            summary="Görselde yeterli anahtar nokta yok (düz/dokusuz görsel); kopyala-yapıştır değerlendirilemedi.",
            findings=findings,
            details=details,
        )

    @staticmethod
    def _aggregate(working: list[AlgorithmReport]) -> tuple[AlgorithmReport, int, float]:
        """Algorithm with the largest copy cluster, how many algorithms confirm a copy, and the final score."""
        best = max(working, key=lambda r: r.best_inliers)
        agreeing = sum(1 for r in working if r.detected)
        return best, agreeing, forgery_score(best.best_inliers, agreeing, Config.FORGERY_MIN_INLIERS)

    @staticmethod
    def _base_details(reports: list[AlgorithmReport], analysed_hw: tuple[int, int]) -> dict[str, Any]:
        return {
            "algorithm": " + ".join(r.name for r in reports) + " · self-matching + RANSAC",
            "algorithms": [r.to_dict() for r in reports],
            "analysis_size": [int(analysed_hw[1]), int(analysed_hw[0])],
            "min_inliers": Config.FORGERY_MIN_INLIERS,
            "regions": [],
            "match_lines": [],
        }

    @staticmethod
    def _region_line(region: dict[str, Any]) -> str:
        t = region["transform"]
        direction = "kaynak → kopya" if region["direction_known"] else "yön belirsiz"
        return (
            f"Bölge #{region['index']} ({region['algorithm']}, {direction}): {region['inliers']} eşleşme, "
            f"kayma ({t['dx']:+.0f}, {t['dy']:+.0f}) px, dönme {t['rotation_deg']:+.0f}°, ölçek ×{t['scale']:.2f}"
        )

    @staticmethod
    def _regions(
        report: AlgorithmReport, scale: float, gray: np.ndarray
    ) -> tuple[list[dict[str, Any]], list[list[int]]]:
        """Bounding boxes (original-image pixels) of every source/copy region + sampled match lines."""
        regions, lines = [], []
        detected = [c for c in report.clusters if c.inliers >= Config.FORGERY_MIN_INLIERS]
        for idx, raw in enumerate(detected, start=1):
            cluster, direction_known = orient_cluster(gray, raw)
            regions.append({
                "index": idx,
                "algorithm": report.name,
                "inliers": cluster.inliers,
                "source_bbox": _bbox(cluster.src, scale),
                "target_bbox": _bbox(cluster.dst, scale),
                "direction_known": direction_known,
                "transform": cluster.transform_info(),
            })
            step = max(1, cluster.inliers // MAX_LINES_PER_REGION)
            for (x1, y1), (x2, y2) in zip(cluster.src[::step], cluster.dst[::step], strict=True):
                lines.append([int(x1 / scale), int(y1 / scale), int(x2 / scale), int(y2 / scale), idx])
        return regions, lines

    @staticmethod
    def _algorithm_line(report: AlgorithmReport) -> str:
        if report.error:
            return f"{report.name}: çalıştırılamadı ({report.error})"
        state = "kopya bölge bulundu" if report.detected else "tutarlı kopya yok"
        return (
            f"{report.name}: {report.keypoints} anahtar nokta, {report.candidate_pairs} aday eşleşme, "
            f"en büyük küme {report.best_inliers} → {state}"
        )

    @staticmethod
    def _summary(regions: list[dict[str, Any]], agreeing: int, working: int) -> str:
        if not regions:
            return "Görselin içinde birbirinin kopyası olan bölge bulunamadı (kopyala-yapıştır izi yok)."
        return (
            f"{len(regions)} kopyalanmış bölge tespit edildi; {working} algoritmanın {agreeing} tanesi "
            "aynı bölgelerin birbirinin kopyası olduğunu doğruladı."
        )
