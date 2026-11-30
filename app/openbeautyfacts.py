"""Product lookup by barcode from Open Beauty Facts (crowdsourced: always let the user review the text)."""
from __future__ import annotations

import requests

from .config import settings

URL = "https://world.openbeautyfacts.org/api/v2/product/{code}.json"


def lookup(barcode: str, timeout: int = 10) -> dict | None:
    code = "".join(ch for ch in barcode if ch.isdigit())
    if not code:
        return None
    r = requests.get(URL.format(code=code), timeout=timeout,
                     params={"fields": "product_name,brands,ingredients_text,ingredients_text_en"},
                     headers={"User-Agent": settings.obf_user_agent})
    r.raise_for_status()
    data = r.json()
    if data.get("status") != 1:
        return None
    p = data.get("product", {})
    return {"name": p.get("product_name", ""), "brand": p.get("brands", ""),
            "ingredients_text": p.get("ingredients_text_en") or p.get("ingredients_text", "")}
