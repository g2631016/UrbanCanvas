import pytest
from shapely.geometry import box

from urbancanvas.massing import volume_parts
from urbancanvas.metrics import daylight_samples, good_light_ratio, shadow_vector
from urbancanvas.models import Volume


def _volume(**kwargs) -> Volume:
    base = dict(name="A", cx=0.0, cy=0.0, width=10.0, depth=10.0, floors=2)
    base.update(kwargs)
    return Volume(**base)


def test_courtyard_is_excluded_from_building_area_and_gfa():
    parts = volume_parts(_volume(void_type="中庭", void_ratio=0.5))
    assert parts.plan.area == pytest.approx(75.0)
    assert parts.gfa(2) == pytest.approx(150.0)


def test_atrium_counts_in_building_area_but_not_gfa():
    parts = volume_parts(_volume(void_type="吹き抜け", void_ratio=0.5))
    assert parts.plan.area == pytest.approx(100.0)
    assert parts.gfa(2) == pytest.approx(150.0)


def test_terrace_reduces_gfa():
    parts = volume_parts(_volume(terrace_ratio=0.2))
    assert parts.terrace.area == pytest.approx(20.0)
    assert parts.gfa(2) == pytest.approx(180.0)


def test_rotation_keeps_area_and_swaps_extent():
    parts = volume_parts(_volume(width=10.0, depth=4.0, rotation=90.0))
    minx, miny, maxx, maxy = parts.outer.bounds
    assert parts.outer.area == pytest.approx(40.0)
    assert maxx - minx == pytest.approx(4.0)
    assert maxy - miny == pytest.approx(10.0)


def test_winter_noon_shadow_points_north_and_afternoon_points_east():
    dx, dy = shadow_vector(12)
    assert dx == pytest.approx(0.0, abs=1e-9)
    assert dy > 0
    afternoon_dx, _ = shadow_vector(15)
    assert afternoon_dx > 0


def test_no_shadow_when_sun_is_below_horizon():
    assert shadow_vector(0) is None


def test_daylight_is_unobstructed_without_obstacles():
    site = box(0, 0, 20, 20)
    samples = daylight_samples(site, [])
    assert samples
    assert good_light_ratio(samples) == pytest.approx(1.0)


def test_tall_tower_blocks_daylight_nearby():
    site = box(0, 0, 20, 20)
    tower = box(8, 8, 12, 12)
    samples = daylight_samples(site, [(tower, 200.0)])
    assert good_light_ratio(samples) == pytest.approx(0.0)
