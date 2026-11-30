"""Seed your evaluation set from Open Beauty Facts.

  python -m scripts.fetch_off_labels 3600523000000 4005900000000

Writes draft cases to eval/draft_cases.json. OBF is crowdsourced, so you MUST compare each
truth_text with the physical pack and correct it before using it as ground truth.
"""
import json
import sys
from pathlib import Path

from app import openbeautyfacts


def main(codes: list[str]) -> None:
    cases = []
    for code in codes:
        p = openbeautyfacts.lookup(code)
        if not p or not p["ingredients_text"]:
            print(f"{code}: not found / no ingredients")
            continue
        cases.append({"id": f"obf_{code}", "image": None, "truth_text": p["ingredients_text"], "truth_ids": [],
                      "profile": {}, "expected_flags": [], "_product": f"{p['brand']} {p['name']}"})
        print(f"{code}: {p['brand']} {p['name']}")
    out = Path("eval/draft_cases.json")
    out.write_text(json.dumps({"cases": cases}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}; hand-verify, fill truth_ids/expected_flags, then move into eval/dataset.json")


if __name__ == "__main__":
    main(sys.argv[1:])
