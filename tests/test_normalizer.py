import pytest


@pytest.mark.parametrize("raw,expected", [
    ("Aqua", "water"), ("Water", "water"), ("Eau", "water"), ("Aqua (Water)", "water"), ("AQUA/WATER/EAU", "water"),
    ("Parfum", "parfum"), ("Fragrance", "parfum"), ("Parfum (Fragrance)", "parfum"), ("Fragrance/Parfum", "parfum"),
    ("Tocopherol", "tocopherol"), ("Vitamin E", "tocopherol"),
    ("Retinol", "retinol"), ("Retinyl Palmitate", "retinyl_palmitate"),
    ("Hyaluronic Acid", "sodium_hyaluronate"), ("CI 77891", "titanium_dioxide"),
    ("Butyrospermum Parkii (Shea) Butter", "shea_butter"),
])
def test_exact_and_alias(checker, raw, expected):
    assert checker.normalizer.match(raw).id == expected


def test_retinol_is_not_retinyl_palmitate(checker):
    assert checker.normalizer.match("Retinol").id != checker.normalizer.match("Retinyl Palmitate").id


def test_fuzzy_typo_matches(checker):
    m = checker.normalizer.match("Glycerln")            # OCR error
    assert m.id == "glycerin" and m.method == "fuzzy"


def test_unknown_stays_unmatched(checker):
    assert checker.normalizer.match("Cocos Nucifera Oil").id is None


def test_short_strings_never_fuzzy(checker):
    assert checker.normalizer.match("Aqu").id is None


def test_retinal_vs_retinol_do_not_cross_match(checker):
    assert checker.normalizer.match("Retinal").id == "retinal"


def test_accents_folded(checker):
    assert checker.normalizer.match("Glycérine").id == "glycerin"
