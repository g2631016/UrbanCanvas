import pytest
from shapely.geometry import box

from urbancanvas.metrics import evaluate
from urbancanvas.models import SITE_SHAPES, DesignOption, Project, Volume
from urbancanvas.rectangle import RECT_SHAPES, centered_rectangle, generate_rectangle_options


def test_centered_rectangle_has_requested_area_and_center():
    width, depth, cx, cy = centered_rectangle(box(0, 0, 30, 40), 420, 1.0)
    assert width * depth == pytest.approx(420)
    assert (cx, cy) == (15, 20)


@pytest.mark.parametrize("shape", list(RECT_SHAPES))
def test_oversized_rectangle_shrinks_inside_container_keeping_aspect(shape):
    container = box(0, 0, 30, 40)
    width, depth, cx, cy = centered_rectangle(container, 960, RECT_SHAPES[shape])
    assert width / depth == pytest.approx(RECT_SHAPES[shape])
    assert container.buffer(1e-6).contains(box(cx - width / 2, cy - depth / 2, cx + width / 2, cy + depth / 2))


@pytest.mark.parametrize("shape", SITE_SHAPES)
def test_rectangle_options_stay_within_site(shape):
    project = Project(site_shape=shape, site_area=800.0)
    for option in generate_rectangle_options(project, 0.8, list(RECT_SHAPES)):
        assert evaluate(project, option).metrics["within_site"] == 1.0


def test_rectangle_option_uses_project_floors_for_gfa():
    project = Project(max_floors=2, height_limit=20.0)
    (option,) = generate_rectangle_options(project, 0.3, ["正方形寄り"])
    metrics = evaluate(project, option).metrics
    assert metrics["max_floors"] == project.effective_floors
    assert metrics["gfa"] == pytest.approx(metrics["building_area"] * project.effective_floors)


def test_building_outside_site_is_flagged():
    project = Project(site_area=100.0, aspect_ratio=1.0)
    outside = DesignOption("outside", "test", [Volume("A", cx=13.0, cy=5.0, width=5.0, depth=5.0, floors=1)])
    metrics = evaluate(project, outside).metrics
    assert metrics["within_site"] == 0.0
    assert metrics["min_margin"] == 0.0


def test_minimum_margin_is_distance_to_site_boundary():
    project = Project(site_area=100.0, aspect_ratio=1.0)
    inside = DesignOption("inside", "test", [Volume("A", cx=5.0, cy=5.0, width=2.0, depth=2.0, floors=1)])
    metrics = evaluate(project, inside).metrics
    assert metrics["within_site"] == pytest.approx(1.0)
