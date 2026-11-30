from app.splitter import split_ingredients, split_label


def test_basic_split_and_header():
    assert split_ingredients("Ingredients: Aqua, Glycerin, Retinol.") == ["Aqua", "Glycerin", "Retinol"]


def test_parentheses_not_split():
    assert split_ingredients("Aqua (Water, Eau), Glycerin") == ["Aqua (Water, Eau)", "Glycerin"]


def test_numeric_comma_kept():
    assert "1,2-Hexanediol" in split_ingredients("Aqua, 1,2-Hexanediol, Glycerin")


def test_line_wraps_and_hyphenation():
    assert split_ingredients("Aqua, Glyc-\nerin,\nRetinol") == ["Aqua", "Glycerin", "Retinol"]


def test_percent_and_asterisk_stripped():
    assert split_ingredients("Niacinamide 5%, Aloe Barbadensis Leaf Juice*") == ["Niacinamide", "Aloe Barbadensis Leaf Juice"]


def test_may_contain_separated():
    main, opt = split_label("Aqua, Glycerin. May contain: CI 77891, CI 77491")
    assert main == ["Aqua", "Glycerin"] and opt == ["CI 77891", "CI 77491"]


def test_plus_minus_list():
    main, opt = split_label("Aqua, Glycerin +/- CI 77891")
    assert opt == ["CI 77891"]


def test_trailing_directions_cut():
    assert split_ingredients("Aqua, Glycerin. Directions: apply daily") == ["Aqua", "Glycerin"]


def test_empty():
    assert split_label("") == ([], [])
