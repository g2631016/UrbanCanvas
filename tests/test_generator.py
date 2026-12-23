import pytest

from urbancanvas.models import SITE_SHAPES, Project
from urbancanvas.generator import generate_options
from urbancanvas.metrics import AXIS_DEFINITIONS, axis_scores, evaluate


@pytest.mark.parametrize("concept_text", ["開放的な住宅", "緑を感じる住宅", "機能的な住宅"])
@pytest.mark.parametrize("shape", SITE_SHAPES)
def test_generated_options_fit_buildable_area_and_limits(concept_text, shape):
    project = Project(concept_text=concept_text, site_shape=shape)
    options = generate_options(project)
    assert {o.strategy for o in options} == {"中庭型", "複数ボリューム型", "開放的配置"}
    for option in options:
        metrics = evaluate(project, option).metrics
        assert metrics["outside_buildable"] < 1e-3
        assert metrics["coverage"] <= project.max_coverage + 1e-6
        assert metrics["max_floors"] <= project.effective_floors


def test_axis_scores_are_normalized_for_generated_options():
    project = Project()
    for option in generate_options(project):
        scores = axis_scores(evaluate(project, option).metrics)
        assert set(scores) == set(AXIS_DEFINITIONS)
        assert all(0.0 <= s <= 1.0 for s in scores.values())
