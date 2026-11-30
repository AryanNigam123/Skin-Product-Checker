"""Command-line helper:  python -m app.cli "Aqua, Retinol, Glycolic Acid, Parfum" --allergy linalool"""
import argparse

from .models import Profile
from .pipeline import Checker


def main() -> None:
    ap = argparse.ArgumentParser(description="Skincare ingredient checker")
    ap.add_argument("text", help="ingredient list text")
    ap.add_argument("--skin", default="normal")
    ap.add_argument("--condition", action="append", default=[])
    ap.add_argument("--allergy", action="append", default=[])
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()
    c = Checker()
    r = c.analyze(a.text, Profile(a.skin, a.condition, a.allergy), explain=not a.no_llm)
    for i in r.items:
        print(f"  {i.raw!r:40} -> {i.inci or '??'} [{i.method}]")
    print()
    for f in r.flags:
        print(f"[{f.severity.upper()}] {f.title}: {', '.join(f.items)}\n   {f.explanation}\n   sources: {', '.join(f.source_ids)}")
    print("\n" + r.disclaimer)


if __name__ == "__main__":
    main()
