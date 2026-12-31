import pytest

from core.places import countries_in, describe_point, find_place


@pytest.mark.parametrize("title, summary, home, expected", [
    ("Floods displace hundreds in Kasese", "KAMPALA - Officials said", "Uganda", "Kasese"),
    ("Fire guts stalls at Katwe Market", "Traders in Kampala count losses", "Uganda", "Kampala"),
    ("Fire destroys homes in Busia", "", "Kenya", "Busia"),
    ("Bridge washed away near Fort Portal", "", "Uganda", "Fort Portal"),
    ("Floods hit Same District", "", "Tanzania", "Same"),
])
def test_finds_the_town(title, summary, home, expected):
    assert find_place(title, summary, home).name == expected


@pytest.mark.parametrize("title, home", [
    ("Same old story as the rains return", "Tanzania"),
    ("Fires Hit Same Area Again", "Tanzania"),
    ("Fire destroys homes in Busia", None),  # Kenya and Uganda both have one
    ("Fire tears through Paris market", "Uganda"),
    ("Floods in Gulu", "Kenya and Zambia are not Uganda"),
])
def test_would_rather_say_nothing_than_guess(title, home):
    if home and "not" in home:
        assert find_place(title, "Reported from Zambia") is None
    else:
        assert find_place(title, "", home) is None


def test_south_sudan_is_not_sudan():
    assert countries_in("Floods in South Sudan") == {"South Sudan"}


def test_points_are_described_by_a_known_town():
    assert describe_point(2.77, 32.30) == "Gulu, Uganda"
    assert "km from" in describe_point(2.95, 32.30)
    assert describe_point(1.01, 34.33) == "Bududa, Uganda"  # small, but exactly there
    assert describe_point(-11.9, 51.9) is None  # open sea
