"""Active v0.1 detector: Scans EXIF, XMP, PNG chunks, and C2PA markers for AI generation clues."""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Tuple

from PIL import ExifTags, Image

from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel

# Strong indicators directly pointing to AI generation tools or standards
AI_SIGNATURE_PATTERNS: List[Tuple[str, str]] = [
    (r"chatgpt", "ChatGPT"),
    (r"gpt[\s\-]?4o|gpt[\s\-]?image", "OpenAI GPT Image"),
    (r"openai", "OpenAI"),
    (r"truepic", "Truepic (OpenAI C2PA)"),
    (r"dall[\s·\-]?e", "DALL-E"),
    (r"stable\s*diffusion", "Stable Diffusion"),
    (r"automatic1111|a1111", "AUTOMATIC1111 WebUI"),
    (r"comfyui|\"class_type\"", "ComfyUI Workflow"),
    (r"invokeai", "InvokeAI"),
    (r"fooocus", "Fooocus"),
    (r"midjourney", "Midjourney"),
    (r"adobe\s*firefly|firefly", "Adobe Firefly"),
    (r"novelai", "NovelAI"),
    (r"leonardo\.ai", "Leonardo.ai"),
    (r"ideogram", "Ideogram"),
    (r"flux[\.\s\-]?(1|dev|schnell|pro)?", "FLUX"),
    (r"black\s*forest\s*labs", "Black Forest Labs"),
    (r"sdxl", "SDXL"),
    (r"imagen|synthid", "Google Imagen / SynthID"),
    (r"bing\s*image\s*creator", "Bing Image Creator"),
    (r"trainedalgorithmicmedia", "IPTC/C2PA TrainedAlgorithmicMedia"),
    (r"compositewithtrainedalgorithmicmedia", "IPTC/C2PA CompositeWithTrainedAlgorithmicMedia"),
]

# Generation parameter keys commonly embedded by diffusion UIs (e.g. PNG tEXt / EXIF UserComment)
GENERATION_PARAM_PATTERNS: List[Tuple[str, str]] = [
    (r"negative\s*prompt\s*:", "Negative prompt parametresi"),
    (r"cfg\s*scale\s*:", "CFG Scale parametresi"),
    (r"denoising\s*strength\s*:", "Denoising Strength parametresi"),
    (r"model\s*hash\s*:", "Model Hash bilgisi"),
    (r"\bsampler\s*:", "Sampler bilgisi"),
    (r"\bsteps\s*:\s*\d+", "Sampling Steps bilgisi"),
    (r"\bseed\s*:\s*\d+", "Seed değeri"),
]

EXIF_TAG_NAMES = {tag_id: name for tag_id, name in ExifTags.TAGS.items()}


class MetadataAIDetector(BaseDetector):
    """Scans image metadata (EXIF, XMP, PNG chunks, C2PA) for AI-generated content markers."""

    detector_id = "metadata_ai_detector"
    name = "Metadata & Yapısal AI Kontrolü"
    category = "ai_detection"
    version_target = "v0.1"
    enabled = True

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        extracted_fields: Dict[str, str] = {}
        camera_fields: Dict[str, str] = {}
        raw_texts: List[str] = []

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                # 1. Inspect img.info (PNG tEXt/iTXt/zTXt, JPEG comment, XMP, etc.)
                for key, value in (img.info or {}).items():
                    if key in {"icc_profile"}:
                        continue
                    text_val = self._coerce_to_text(value)
                    if text_val:
                        key_str = str(key)
                        extracted_fields[f"info.{key_str}"] = self._truncate(text_val, 300)
                        raw_texts.append(f"{key_str}: {text_val}")

                # 2. Inspect EXIF tags
                exif = img.getexif()
                if exif:
                    for tag_id, value in exif.items():
                        tag_name = EXIF_TAG_NAMES.get(tag_id, f"Tag_{tag_id}")
                        text_val = self._coerce_to_text(value)
                        if not text_val:
                            continue
                        extracted_fields[f"exif.{tag_name}"] = self._truncate(text_val, 300)
                        raw_texts.append(f"{tag_name}: {text_val}")
                        if tag_name in {"Make", "Model", "LensModel", "ExposureTime", "ISOSpeedRatings", "FNumber"}:
                            camera_fields[tag_name] = text_val

            # 3. Scan raw XMP block & C2PA/JUMBF markers directly in bytes
            xmp_block = self._extract_xmp_block(image_bytes)
            if xmp_block:
                extracted_fields["xmp.raw"] = self._truncate(xmp_block, 400)
                raw_texts.append(xmp_block)

            lower_bytes = image_bytes.lower()
            has_c2pa = b"c2pa" in lower_bytes or b"jumb" in lower_bytes or b"cabx" in lower_bytes
            if has_c2pa:
                extracted_fields["container.c2pa"] = "C2PA / JUMBF veri bloğu tespit edildi"
                c2pa_text = self._extract_printable_strings(image_bytes)
                if c2pa_text:
                    raw_texts.append(c2pa_text)

        except Exception as exc:
            return DetectorResult(
                detector_id=self.detector_id,
                name=self.name,
                category=self.category,
                version_target=self.version_target,
                status=DetectorStatus.ERROR,
                verdict=VerdictLevel.UNAVAILABLE,
                summary=f"Metadata okunurken hata oluştu: {exc}",
            )

        combined_text = "\n".join(raw_texts)
        matched_signatures = self._find_matches(combined_text, AI_SIGNATURE_PATTERNS)
        matched_params = self._find_matches(combined_text, GENERATION_PARAM_PATTERNS)

        findings: List[str] = []
        for label in matched_signatures:
            findings.append(f"AI üretim aracı/standardı izi: {label}")
        for label in matched_params:
            findings.append(f"Üretim parametresi izi: {label}")

        if has_c2pa:
            findings.append("Görselde C2PA / Content Credentials (JUMBF) metadata bloğu bulundu.")

        if camera_fields:
            cam_summary = ", ".join(f"{k}={v}" for k, v in list(camera_fields.items())[:4])
            findings.append(f"Kamera EXIF bilgisi mevcut ({cam_summary}).")
        elif not extracted_fields:
            findings.append("Görselde EXIF veya gömülü metadata bulunamadı (sosyal medya/ekran görüntüsü veya temizlenmiş olabilir).")

        # Determine verdict and confidence
        if matched_signatures or len(matched_params) >= 2:
            verdict = VerdictLevel.AI_DETECTED
            confidence = min(0.98, 0.72 + 0.10 * len(matched_signatures) + 0.06 * len(matched_params))
            summary = "Metadata/C2PA içinde yapay zeka üretimine işaret eden açık etiket veya imzalar tespit edildi."
        elif has_c2pa or len(matched_params) == 1:
            verdict = VerdictLevel.SUSPICIOUS
            confidence = 0.60 if has_c2pa else 0.55
            summary = (
                "Görselde C2PA / Content Credentials bloğu bulundu; AI üretim kaynağı olasılığı için ek doğrulama önerilir."
                if has_c2pa
                else "Metadata içinde kısmi üretim parametresi izi bulundu; ek doğrulama önerilir."
            )
        else:
            verdict = VerdictLevel.CLEAN
            confidence = 0.20 if not extracted_fields else 0.10
            summary = "Metadata taramasında doğrudan AI üretimine işaret eden bir etiket bulunamadı."

        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            status=DetectorStatus.COMPLETED,
            verdict=verdict,
            confidence=round(confidence, 2),
            summary=summary,
            findings=findings,
            details={
                "metadata_count": len(extracted_fields),
                "matched_signatures": matched_signatures,
                "matched_parameters": matched_params,
                "has_camera_exif": bool(camera_fields),
                "has_c2pa": has_c2pa,
                "extracted_fields": extracted_fields,
            },
        )

    @staticmethod
    def _coerce_to_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            # Decode UTF-8 / Latin-1 gracefully, strip null bytes common in UserComment
            decoded = value.decode("utf-8", errors="ignore").replace("\x00", "").strip()
            if not decoded:
                decoded = value.decode("latin-1", errors="ignore").replace("\x00", "").strip()
            return decoded
        return str(value).strip()

    @staticmethod
    def _truncate(text: str, limit: int) -> str:
        return text if len(text) <= limit else f"{text[:limit]}..."

    @staticmethod
    def _extract_xmp_block(image_bytes: bytes) -> str:
        match = re.search(rb"<x:xmpmeta.*?</x:xmpmeta>", image_bytes, flags=re.DOTALL | re.IGNORECASE)
        if not match:
            return ""
        return match.group(0).decode("utf-8", errors="ignore").strip()

    @staticmethod
    def _extract_printable_strings(image_bytes: bytes, min_len: int = 4) -> str:
        """Extract printable ASCII runs from binary metadata/C2PA boxes."""
        tokens = re.findall(rb"[ -~]{" + str(min_len).encode("ascii") + rb",}", image_bytes)
        return " ".join(t.decode("ascii", errors="ignore") for t in tokens)

    @staticmethod
    def _find_matches(text: str, patterns: List[Tuple[str, str]]) -> List[str]:
        if not text:
            return []
        found: List[str] = []
        for pattern, label in patterns:
            if re.search(pattern, text, flags=re.IGNORECASE):
                if label not in found:
                    found.append(label)
        return found
