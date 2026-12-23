import pytest
from shapely.geometry import box

from urbancanvas.freeform import SHAPE_L, Building, Courtyard, building_height, freeform_option, parts, polygon, validate
from urbancanvas.metrics import evaluate
from urbancanvas.models import Project
from urbancanvas.site import build_site


def _site_project() -> tuple[Project, object]:
    project = Project(site_area=400.0)
    return project, build_site(project)


def test_l_shape_area_is_body_plus_arm():
    building = Building("L", 0, 0, 10, 8, 2, shape=SHAPE_L, arm_width=4, arm_depth=3)
    assert polygon(building).area == pytest.approx(10 * 8 + 4 * 3)


def test_rotation_90_swaps_extents_and_keeps_area():
    building = Building("L", 0, 0, 10, 8, 2, shape=SHAPE_L, arm_width=4, arm_depth=3)
    rotated = Building("L", 0, 0, 10, 8, 2, shape=SHAPE_L, arm_width=4, arm_depth=3, rotation=90)
    minx, miny, maxx, maxy = polygon(building).bounds
    rminx, rminy, rmaxx, rmaxy = polygon(rotated).bounds
    assert polygon(rotated).area == pytest.approx(polygon(building).area)
    assert rmaxx - rminx == pytest.approx(maxy - miny)
    assert rmaxy - rminy == pytest.approx(maxx - minx)


def test_overlapping_buildings_are_reported():
    _, site = _site_project()
    buildings = [Building("A", 5, 5, 8, 8, 2), Building("B", 10, 5, 8, 8, 2)]
    errors = validate(site, buildings)
    assert any("重なって" in e for e in errors)


def test_touching_buildings_are_not_overlapping():
    _, site = _site_project()
    buildings = [Building("A", 2, 2, 8, 8, 2), Building("B", 10, 2, 8, 8, 2)]
    assert validate(site, buildings) == []


def test_building_outside_site_is_reported():
    _, site = _site_project()
    errors = validate(site, [Building("A", 15, 5, 8, 8, 2)])
    assert any("敷地の外" in e for e in errors)


def test_courtyard_overlapping_building_is_reported():
    _, site = _site_project()
    yard = Courtyard(6, 6, 4, 4)
    errors = validate(site, [Building("A", 5, 5, 8, 8, 2)], yard)
    assert any("中庭と" in e for e in errors)


def test_height_is_floors_times_floor_height():
    building = Building("A", 0, 0, 8, 8, 3)
    assert building_height(building, 3.5) == pytest.approx(10.5)


def test_freeform_option_metrics_use_floors_and_l_area():
    project = Project(site_area=400.0, program="住宅")
    building = Building("L", 5, 5, 10, 8, 2, shape=SHAPE_L, arm_width=4, arm_depth=3)
    metrics = evaluate(project, freeform_option([building], None)).metrics
    assert metrics["building_area"] == pytest.approx(92.0)
    assert metrics["gfa"] == pytest.approx(92.0 * 2)
    assert metrics["max_height"] == pytest.approx(2 * project.floor_height)
    assert metrics["within_site"] == 1.0


def test_freeform_courtyard_counts_as_green():
    project = Project(site_area=400.0)
    yard = Courtyard(2, 2, 4, 4)
    metrics = evaluate(project, freeform_option([], yard)).metrics
    assert metrics["green_area"] == pytest.approx(16.0)


def test_parts_of_rectangle_are_single():
    assert len(parts(Building("A", 0, 0, 5, 5, 1))) == 1
    assert len(parts(Building("L", 0, 0, 5, 5, 1, shape=SHAPE_L, arm_width=2, arm_depth=2))) == 2
