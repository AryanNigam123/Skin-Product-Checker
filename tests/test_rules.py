from app.models import Profile


def rule_ids(report):
    return {f.rule_id for f in report.flags}


def test_retinol_plus_aha_flags_with_source(checker):
    r = checker.analyze("Retinol, Glycolic Acid", explain=False)
    f = next(f for f in r.flags if f.rule_id == "R1")
    assert f.source_ids == ["SRC_AAD"] and set(f.item_ids) == {"retinol", "glycolic_acid"}


def test_retinyl_palmitate_does_not_trigger_retinoid_rules(checker):
    assert not rule_ids(checker.analyze("Retinyl Palmitate, Glycolic Acid", explain=False)) & {"R1", "R2", "R3"}


def test_single_active_no_layer_flag(checker):
    assert "R1" not in rule_ids(checker.analyze("Retinol, Glycerin", explain=False))


def test_eu_allergen_listed(checker):
    r = checker.analyze("Aqua, Linalool, Limonene", explain=False)
    assert [f.items[0] for f in r.flags if f.rule_id == "R10"] == ["Linalool", "Limonene"]


def test_bare_parfum_flagged(checker):
    assert "R11" in rule_ids(checker.analyze("Aqua, Parfum", explain=False))


def test_user_allergy_by_name(checker):
    r = checker.analyze("Aqua, Linalool", Profile(allergies=["Linalool"]), explain=False)
    f = [f for f in r.flags if f.rule_id == "R20"][0]
    assert f.severity == "high" and f.source_ids == ["USER_PROFILE"]


def test_user_allergy_group_fragrance(checker):
    r = checker.analyze("Aqua, Parfum, Lavandula Angustifolia Oil", Profile(allergies=["fragrance"]), explain=False)
    assert len([f for f in r.flags if f.rule_id == "R20"]) == 1
    assert {"Parfum", "Lavandula Angustifolia Oil"} <= set([f for f in r.flags if f.rule_id == "R20"][0].items)


def test_user_allergy_matches_unrecognised_ingredient_text(checker):
    r = checker.analyze("Aqua, Cocos Nucifera Oil", Profile(allergies=["coconut"]), explain=False)
    assert "R20" not in rule_ids(r)         # 'coconut' is not in 'cocos nucifera'; honest miss is documented
    r = checker.analyze("Aqua, Cocos Nucifera Oil", Profile(allergies=["cocos nucifera"]), explain=False)
    assert "R20" in rule_ids(r)


def test_profile_rules(checker):
    r = checker.analyze("Retinol, Parfum", Profile(skin_type="sensitive", conditions=["pregnant"]), explain=False)
    assert {"P1", "P2", "P3"} <= rule_ids(r)


def test_no_profile_no_profile_rules(checker):
    assert not rule_ids(checker.analyze("Retinol, Parfum", explain=False)) & {"P1", "P2", "P3"}


def test_flags_sorted_by_severity(checker):
    r = checker.analyze("Retinol, Glycolic Acid, Linalool", Profile(allergies=["linalool"]), explain=False)
    sev = [f.severity for f in r.flags]
    assert sev == sorted(sev, key=["high", "caution", "info"].index)


def test_flag_without_source_is_dropped(checker):
    checker.kb.rules[0]["source"] = "SRC_DOES_NOT_EXIST"
    try:
        r = checker.analyze("Retinol, Glycolic Acid", explain=False)
        assert "R1" not in rule_ids(r) and any(f.rule_id == "R1" for f in r.dropped_flags)
    finally:
        checker.kb.rules[0]["source"] = "SRC_AAD"


def test_every_displayed_flag_has_valid_source(checker):
    r = checker.analyze("Aqua, Retinol, Glycolic Acid, Salicylic Acid, Benzoyl Peroxide, Ascorbic Acid, Parfum, Linalool, Alcohol Denat.",
                        Profile("sensitive", ["pregnant"], ["limonene"]), explain=False)
    assert r.flags and all(f.source_ids and all(s in checker.kb.sources for s in f.source_ids) for f in r.flags)
