"""Photo -> ingredient text, with two backends: a vision LLM and a Tesseract OCR baseline."""
from __future__ import annotations

import base64
import io
import json
import re
import shutil
from dataclasses import dataclass

from PIL import Image, ImageOps

from . import llm

VISION_PROMPT = (
    "Transcribe the INGREDIENT LIST from this product label exactly as printed. "
    "Do not translate, correct spelling, reorder, or add ingredients. Keep commas and parentheses. "
    "If several languages are printed, return the English list if present, otherwise the first one. "
    'Return ONLY JSON: {"ingredients_text": "<verbatim text after the word Ingredients>", '
    '"language": "<iso code>", "legible": true|false}. '
    'If no ingredient list is visible, use "ingredients_text": "" and "legible": false.'
)
VISION_BACKEND, OCR_BACKEND = "Vision LLM", "OCR (Tesseract)"


@dataclass
class ReadResult:
    text: str
    legible: bool
    backend: str
    note: str = ""


def prepare_image(data: bytes, max_side: int = 1568) -> tuple[bytes, str]:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue(), "image/jpeg"


def extract_ingredient_block(text: str) -> str:
    """Keep text from the word 'Ingredients' onward if it appears (used for OCR output)."""
    m = re.search(r"(?i)\b(ingredients?|inci)\s*[:：]", text)
    return text[m.start():] if m else text


def ocr_available() -> bool:
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract  # noqa: F401
        return True
    except ImportError:
        return False


class LabelReader:
    def available_backends(self) -> list[str]:
        out = []
        if llm.available():
            out.append(VISION_BACKEND)
        if ocr_available():
            out.append(OCR_BACKEND)
        return out

    def read(self, data: bytes, backend: str = VISION_BACKEND) -> ReadResult:
        return self.read_ocr(data) if backend == OCR_BACKEND else self.read_vision(data)

    def read_vision(self, data: bytes) -> ReadResult:
        jpeg, mt = prepare_image(data)
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(jpeg).decode()}},
            {"type": "text", "text": VISION_PROMPT},
        ]
        raw = llm.complete("You are a precise OCR transcriber. Output JSON only.", content, max_tokens=1500)
        try:
            d = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
            text, legible = str(d.get("ingredients_text", "")), bool(d.get("legible", bool(d.get("ingredients_text"))))
        except Exception:
            text, legible = raw.strip(), True
        note = "" if legible and text else "No legible ingredient list found. Try a sharper, closer photo."
        return ReadResult(text.strip(), legible and bool(text.strip()), VISION_BACKEND, note)

    def read_ocr(self, data: bytes) -> ReadResult:
        import pytesseract
        img = ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(Image.open(io.BytesIO(data)))))
        if max(img.size) < 1600:
            scale = 1600 / max(img.size)
            img = img.resize((int(img.width * scale), int(img.height * scale)))
        text = extract_ingredient_block(pytesseract.image_to_string(img, config="--psm 6")).strip()
        return ReadResult(text, bool(text), OCR_BACKEND, "" if text else "OCR found no text.")
