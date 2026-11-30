"""Evaluation harness.

  python -m eval.evaluate                      # text mode: normalisation + flags from truth_text
  python -m eval.evaluate --reader ocr         # also read images with Tesseract
  python -m eval.evaluate --reader vision      # also read images with the vision LLM (needs API key)
  python -m eval.evaluate --suggest            # print current matches to help you hand-label truth_ids

Metrics: reading precision/recall + character error rate (image cases), normalisation accuracy,
flag precision/recall/F1 (end-to-end on the read text), and citation validity.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from app.models import Profile
from app.pipeline import Checker
from app.splitter import split_ingredients
from app.text import fold
from app.vision import OCR_BACKEND, VISION_BACKEND

ROOT = Path(__file__).resolve().parent


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def run(dataset: Path, reader: str | None, suggest: bool = False) -> dict:
    cases = json.loads(dataset.read_text(encoding="utf-8"))["cases"]
    checker = Checker()
    backend = {"ocr": OCR_BACKEND, "vision": VISION_BACKEND}.get(reader or "")
    agg = Counter()
    cer_vals: list[float] = []
    per_case = []
    for c in cases:
        truth_names = split_ingredients(c["truth_text"])
        if suggest:
            print(f"\n{c['id']}")
            for n in truth_names:
                m = checker.normalizer.match(n)
                print(f"   {n!r:45} -> {m.id} ({m.method})")
            continue
        # 1) reading
        pred_text = c["truth_text"]
        img = ROOT / c["image"] if c.get("image") else None
        if backend and img and img.exists():
            pred_text = checker.reader.read(img.read_bytes(), backend).text
            pred_names = split_ingredients(pred_text)
            tc, pc = Counter(map(fold, truth_names)), Counter(map(fold, pred_names))
            tp = sum((tc & pc).values())
            agg["read_tp"] += tp
            agg["read_fp"] += sum(pc.values()) - tp
            agg["read_fn"] += sum(tc.values()) - tp
            t_flat, p_flat = " ".join(truth_names).lower(), " ".join(pred_names).lower()
            cer_vals.append(Levenshtein.distance(t_flat, p_flat) / max(1, len(t_flat)))
        # 2) normalisation (on the truth names, so matching is measured separately from reading)
        for name, tid in zip(truth_names, c.get("truth_ids", [None] * len(truth_names))):
            got = checker.normalizer.match(name).id
            if tid is None:
                agg["norm_unknown_total"] += 1
                agg["norm_unknown_wrong_match"] += got is not None
            else:
                agg["norm_total"] += 1
                agg["norm_correct"] += got == tid
        # 3) flags (end-to-end on the read text)
        rep = checker.analyze(pred_text, Profile.from_dict(c.get("profile")), explain=False)
        got_flags, want = {f.rule_id for f in rep.flags}, set(c.get("expected_flags", []))
        agg["flag_tp"] += len(got_flags & want)
        agg["flag_fp"] += len(got_flags - want)
        agg["flag_fn"] += len(want - got_flags)
        # 4) citations
        agg["flags_total"] += len(rep.flags) + len(rep.dropped_flags)
        agg["flags_cited"] += sum(1 for f in rep.flags if f.source_ids and all(checker.kb.source_ok(s) for s in f.source_ids))
        per_case.append({"id": c["id"], "got": sorted(got_flags), "expected": sorted(want),
                         "missing": sorted(want - got_flags), "extra": sorted(got_flags - want)})
    if suggest:
        return {}
    res = {"cases": len(cases), "reader": backend or "none (text only)"}
    if agg["read_tp"] + agg["read_fp"] + agg["read_fn"]:
        p, r, f1 = prf(agg["read_tp"], agg["read_fp"], agg["read_fn"])
        res["reading"] = {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3),
                          "mean_char_error_rate": round(sum(cer_vals) / len(cer_vals), 3)}
    if agg["norm_total"]:
        res["normalisation"] = {"accuracy": round(agg["norm_correct"] / agg["norm_total"], 3),
                                "false_match_rate_on_unknowns": round(agg["norm_unknown_wrong_match"] / agg["norm_unknown_total"], 3) if agg["norm_unknown_total"] else None}
    p, r, f1 = prf(agg["flag_tp"], agg["flag_fp"], agg["flag_fn"])
    res["flags"] = {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}
    res["citations_valid"] = round(agg["flags_cited"] / agg["flags_total"], 3) if agg["flags_total"] else 1.0
    res["per_case"] = per_case
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(ROOT / "dataset.json"))
    ap.add_argument("--reader", choices=["ocr", "vision"])
    ap.add_argument("--suggest", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results.json"))
    a = ap.parse_args()
    res = run(Path(a.dataset), a.reader, a.suggest)
    if res:
        Path(a.out).write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
