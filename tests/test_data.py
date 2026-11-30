def test_data_integrity(checker):
    assert checker.kb.validate() == []


def test_all_26_eu_allergens_present(checker):
    n = [i for i in checker.kb.ingredients.values() if "eu_allergen" in i["categories"]]
    assert len(n) == 26
