from app.models import Flag


def test_exact_retrieval_for_flag(checker):
    f = checker.analyze("Retinol, Glycolic Acid", explain=False).flags
    r1 = next(x for x in f if x.rule_id == "R1")
    ids = {c.id for c in checker.rag.for_flag(r1)}
    assert "N_RET_ACID" in ids and "ING_retinol" in ids


def test_semantic_search_finds_relevant_note(checker):
    hits = checker.rag.search("can I use retinol with glycolic acid together?")
    assert "N_RET_ACID" in [c.id for c, _ in hits[:3]]


def test_search_pregnancy(checker):
    assert "N_PREG" in [c.id for c, _ in checker.rag.search("is retinol ok during pregnancy", 3)]


def test_explainer_falls_back_without_llm(checker):
    flags = checker.analyze("Retinol, Glycolic Acid", explain=False).flags
    used = checker.explainer.explain(flags, use_llm=False)
    assert used is False and all(f.explanation == f.message for f in flags)


def test_explainer_uses_llm_output_but_not_invented_flags(checker, monkeypatch):
    from app import explain, llm
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(explain.llm, "complete", lambda *a, **k: '{"explanations": {"f1": "Plain words.", "f99": "invented"}}')
    flags = checker.analyze("Retinol, Glycolic Acid", explain=False).flags
    n = len(flags)
    assert checker.explainer.explain(flags, use_llm=True) is True
    assert flags[0].explanation == "Plain words." and len(flags) == n
