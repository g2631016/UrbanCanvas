import pytest

from urbancanvas.generator import generate_options
from urbancanvas.models import CONCEPTS, DEFAULT_CONCEPT, Project, interpret_concept


@pytest.mark.parametrize(
    "text, expected",
    [
        ("開放", "開放感"),
        ("開放感のある住宅", "開放感"),
        ("海の家", "開放感"),
        ("緑や自然を感じたい", "緑との調和"),
        ("中庭のある家", "緑との調和"),
        ("公園の休憩所", "緑との調和"),
        ("機能的で動線が短い", "機能性"),
        ("図書館", "機能性"),
        ("効率よく使いたい", "機能性"),
    ],
)
def test_keywords_select_concept(text, expected):
    assert interpret_concept(text).concept == expected


@pytest.mark.parametrize(
    "text, program",
    [("海の家", "商業"), ("カフェ", "商業"), ("図書館", "公共"), ("学校", "教育"), ("住宅", "住宅")],
)
def test_program_hint_from_representative_words(text, program):
    assert interpret_concept(text).program_hint == program


def test_unmatched_text_is_reported_as_not_matched():
    result = interpret_concept("ふつうの建物")
    assert not result.matched
    assert result.concept is None


def test_unmatched_text_uses_user_choice_for_concept():
    project = Project(concept_text="ふつうの建物", concept_choice="緑との調和")
    assert project.concept == "緑との調和"
    assert project.concept_ranking[0] == "緑との調和"
    assert Project(concept_text="ふつうの建物").concept == DEFAULT_CONCEPT


def test_space_features_are_detected():
    assert "terrace" in interpret_concept("屋外テラスのある海の家").features
    assert "courtyard" in interpret_concept("中庭のある住宅").features


def test_most_matched_concept_wins():
    result = interpret_concept("緑と自然と庭、少し開放")
    assert result.concept == "緑との調和"
    assert "緑" in result.keywords


def test_overlapping_words_are_not_double_counted():
    # 「海の家」の中の「海」「家」は二重に数えない
    result = interpret_concept("海の家")
    assert result.keywords == ("海の家",)


@pytest.mark.parametrize(
    "text, first_strategy",
    [
        ("海の家", "開放的配置"),
        ("図書館", "複数ボリューム型"),
        ("公園の休憩所", "中庭型"),
        ("機能的で中庭のある学校", "中庭型"),
    ],
)
def test_generated_options_follow_input(text, first_strategy):
    project = Project(concept_text=text)
    options = generate_options(project)
    assert options[0].strategy == first_strategy
    assert {o.strategy for o in options} == {"中庭型", "複数ボリューム型", "開放的配置"}


def test_terrace_feature_adds_terraces_to_all_options():
    options = generate_options(Project(concept_text="テラスのある海の家"))
    for option in options:
        assert all(v.terrace_ratio >= 0.2 for v in option.volumes)


def test_unrelated_terrace_free_text_has_no_terrace():
    options = generate_options(Project(concept_text="図書館"))
    assert all(v.terrace_ratio == 0 for o in options for v in o.volumes if o.strategy != "開放的配置")
