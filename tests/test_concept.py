import pytest

from urbancanvas.models import DEFAULT_CONCEPT, Project, classify_concept


@pytest.mark.parametrize(
    "text, expected",
    [
        ("開放", "開放感"),
        ("開放感のある住宅", "開放感"),
        ("緑や自然を感じたい", "緑との調和"),
        ("中庭のある家", "緑との調和"),
        ("機能的で動線が短い", "機能性"),
        ("効率よく使いたい", "機能性"),
    ],
)
def test_keywords_select_concept(text, expected):
    assert classify_concept(text)[0] == expected


def test_unmatched_text_falls_back_to_default_without_hits():
    assert classify_concept("ふつうの建物") == (DEFAULT_CONCEPT, [])


def test_most_matched_concept_wins():
    concept, hits = classify_concept("緑と自然と庭、少し開放")
    assert concept == "緑との調和"
    assert "緑" in hits


def test_project_concept_follows_text():
    assert Project(concept_text="広く開放的に").concept == "開放感"
