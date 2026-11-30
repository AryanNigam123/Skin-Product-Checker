from app.routine import RoutineProduct


def test_compare_finds_cross_conflict(checker):
    c = checker.compare("Aqua, Retinol", "Aqua, Glycolic Acid, Glycerin", explain=False)
    assert any(f.rule_id == "R1" and f.scope == "cross" for f in c.cross_flags)
    assert "Water" not in c.shared and "Aqua" in c.shared
    assert c.only_a == ["Retinol"] and "Glycerin" in c.only_b


def test_compare_no_cross_when_conflict_is_within_one_product(checker):
    c = checker.compare("Retinol, Glycolic Acid", "Aqua, Glycerin", explain=False)
    assert c.cross_flags == []


def _prod(checker, name, text, n):
    return RoutineProduct(name, checker.product_ids(text), n)


def test_routine_separates_conflicting_products(checker):
    products = [_prod(checker, "Retinol serum", "Aqua, Retinol", 3), _prod(checker, "AHA toner", "Aqua, Glycolic Acid", 3),
                _prod(checker, "Moisturiser", "Aqua, Glycerin", 7)]
    plan = checker.plan_routine(products, separate_days=True)
    assert plan.ok and plan.mode == "separate days"
    for day in plan.schedule.values():
        names = day["AM"] + day["PM"]
        assert not ("Retinol serum" in names and "AHA toner" in names)
    assert sum("Retinol serum" in d["PM"] for d in plan.schedule.values()) == 3
    assert all("Moisturiser" in d["AM"] + d["PM"] for d in plan.schedule.values())


def test_retinoid_goes_pm_and_sunscreen_am(checker):
    plan = checker.plan_routine([_prod(checker, "Ret", "Retinol", 2), _prod(checker, "SPF", "Zinc Oxide", 7)])
    assert all("Ret" not in d["AM"] for d in plan.schedule.values())
    assert all("SPF" in d["AM"] for d in plan.schedule.values())


def test_routine_falls_back_to_sessions_when_days_too_tight(checker):
    products = [_prod(checker, "Ret", "Retinol", 5), _prod(checker, "AHA", "Glycolic Acid", 5)]
    plan = checker.plan_routine(products, separate_days=True)   # 5+5 > 7 days, can't be separate days
    assert plan.ok and plan.mode == "separate sessions"


def test_routine_reports_internal_conflict(checker):
    plan = checker.plan_routine([_prod(checker, "Combo", "Retinol, Glycolic Acid", 2)])
    assert any("already contains" in n for n in plan.notes)
