import pytest

from urbancanvas.models import SITE_SHAPES, Project
from urbancanvas.site import build_neighbors, build_site, buildable_area, road_polygon


def test_rectangle_site_matches_area_and_aspect_ratio():
    site = build_site(Project(site_area=800, aspect_ratio=2.0))
    minx, miny, maxx, maxy = site.bounds
    assert site.area == pytest.approx(800)
    assert (maxy - miny) / (maxx - minx) == pytest.approx(2.0)


def test_trapezoid_site_keeps_requested_area():
    site = build_site(Project(site_area=600, aspect_ratio=1.2, site_shape=SITE_SHAPES[1]))
    assert site.area == pytest.approx(600)


def test_buildable_area_applies_road_and_side_setbacks():
    project = Project(site_area=800, setback_road=3.0, setback_side=1.0)
    site = build_site(project)
    buildable = buildable_area(site, project)
    assert buildable.bounds[1] == pytest.approx(3.0)
    assert buildable.bounds[0] == pytest.approx(1.0)
    assert buildable.within(site)


def test_neighbors_avoid_site_and_road():
    project = Project()
    site = build_site(project)
    neighbors = build_neighbors(site, 9.0, project.road_width)
    assert neighbors
    road = road_polygon(site, project.road_width)
    for neighbor in neighbors:
        assert not neighbor.geom.intersects(site)
        assert not neighbor.geom.intersects(road)
