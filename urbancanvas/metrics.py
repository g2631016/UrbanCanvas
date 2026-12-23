"""評価指標の計算（簡易・概念評価）。建築基準法への適合判定や構造安全性の判定は行わない。"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .massing import VolumeParts, building_outline, green_outline, option_parts
from .models import DesignOption, Project
from .site import build_neighbors, build_site, buildable_area, road_polygon, Neighbor

SUN_LATITUDE = 35.7  # 東京付近を想定
WINTER_SOLSTICE_DECLINATION = -23.44  # 冬至の太陽赤緯 (度)
SHADOW_HOURS = tuple(range(9, 16))
DAYLIGHT_ANGLE_LIMIT = 45.0  # 見上げ角の目安 (度)
GRID_SPACING = 5.0  # 採光サンプルの格子間隔 (m)
POINT_CLEARANCE = 0.5  # 建物輪郭からこれ未満の点は評価しない (m)

METRIC_SPECS: list[tuple[str, str, str]] = [
    ("site_area", "敷地面積", "m²"),
    ("within_site", "敷地内に収まるか", "判定"),
    ("min_margin", "敷地境界までの最小余白", "m"),
    ("building_area", "建築面積", "m²"),
    ("gfa", "延床面積", "m²"),
    ("coverage", "建ぺい率（建築面積÷敷地面積）", "%"),
    ("far", "容積率（延床面積÷敷地面積）", "%"),
    ("green_area", "緑地面積（中庭を含む）", "m²"),
    ("green_ratio", "緑地率", "%"),
    ("open_ratio", "オープンスペース率（建物以外の敷地）", "%"),
    ("max_floors", "最高階数", "階"),
    ("max_height", "最高高さ", "m"),
    ("neighbor_height", "周辺建物の想定高さ", "m"),
    ("height_diff", "周辺建物との高さ差（＋は周辺より高い）", "m"),
    ("min_neighbor_gap", "周辺建物との最短距離", "m"),
    ("shadow_neighbor_ratio", "冬至日・周辺敷地の日影率（9〜15時平均）", "%"),
    ("shadow_site_ratio", "冬至日・敷地内オープンスペースの日影率（9〜15時平均）", "%"),
    ("daylight_ratio", "簡易採光の良好率（見上げ角45°以下の点の割合）", "%"),
    ("terrace_area", "テラス面積", "m²"),
    ("avg_window_ratio", "平均開口率", "%"),
    ("outside_buildable", "建築可能範囲からはみ出た建物面積", "m²"),
]


@dataclass
class Evaluation:
    project: Project
    option: DesignOption
    site: Polygon
    buildable: Polygon
    road: Polygon
    neighbors: list[Neighbor]
    neighbor_union: Polygon
    parts: list[VolumeParts]
    heights: list[float]
    building: Polygon
    greens: Polygon
    shadows: dict[int, Polygon]
    daylight: list[tuple[float, float, float]]
    metrics: dict[str, float | None]


def shadow_vector(hour: int, latitude: float = SUN_LATITUDE) -> tuple[float, float] | None:
    """冬至日の指定時刻における、建物高さ1mあたりの影の平面ベクトル (x:東, y:北)。太陽が地平線下なら None。"""
    hour_angle = math.radians((hour - 12) * 15)
    lat = math.radians(latitude)
    dec = math.radians(WINTER_SOLSTICE_DECLINATION)
    sin_alt = math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(hour_angle)
    altitude = math.asin(sin_alt)
    if altitude <= 0:
        return None
    # 南から西回りの方位角。影は太陽と反対側に伸びる。
    azimuth = math.atan2(
        math.sin(hour_angle),
        math.cos(hour_angle) * math.sin(lat) - math.tan(dec) * math.cos(lat),
    )
    length = 1 / math.tan(altitude)
    return math.sin(azimuth) * length, math.cos(azimuth) * length


def _shadow_at(parts: list[VolumeParts], heights: list[float], hour: int) -> Polygon:
    vector = shadow_vector(hour)
    if vector is None:
        return Polygon()
    dx, dy = vector
    shapes = []
    for part, height in zip(parts, heights):
        moved = affinity.translate(part.plan, dx * height, dy * height)
        shapes.append(unary_union([part.plan, moved]).convex_hull)
    return unary_union(shapes) if shapes else Polygon()


def daylight_samples(site: Polygon, obstacles: list[tuple[Polygon, float]]) -> list[tuple[float, float, float]]:
    """敷地内の格子点ごとに、最も高い障害物への見上げ角 (度) を求める。"""
    minx, miny, maxx, maxy = site.bounds
    samples = []
    y = miny + GRID_SPACING / 2
    while y < maxy:
        x = minx + GRID_SPACING / 2
        while x < maxx:
            point = Point(x, y)
            if site.contains(point):
                angle = _vertical_angle(point, obstacles)
                if angle is not None:
                    samples.append((x, y, angle))
            x += GRID_SPACING
        y += GRID_SPACING
    return samples


def _vertical_angle(point: Point, obstacles: list[tuple[Polygon, float]]) -> float | None:
    best = 0.0
    for geom, height in obstacles:
        distance = point.distance(geom)
        if distance < POINT_CLEARANCE:
            return None
        best = max(best, math.degrees(math.atan2(height, distance)))
    return best


def good_light_ratio(samples: list[tuple[float, float, float]]) -> float | None:
    if not samples:
        return None
    good = sum(1 for _, _, angle in samples if angle <= DAYLIGHT_ANGLE_LIMIT)
    return good / len(samples)


def _mean_share(shadows: dict[int, Polygon], zone: Polygon) -> float | None:
    if zone.area <= 0:
        return None
    total = sum(shadow.intersection(zone).area for shadow in shadows.values())
    return total / (zone.area * len(shadows))


def evaluate(project: Project, option: DesignOption) -> Evaluation:
    site = build_site(project)
    buildable = buildable_area(site, project)
    road = road_polygon(site, project.road_width)
    neighbors = build_neighbors(site, project.neighbor_height, project.road_width)
    neighbor_union = unary_union([n.geom for n in neighbors]) if neighbors else Polygon()

    parts = option_parts(option)
    heights = [v.floors * project.floor_height for v in option.volumes]
    building = building_outline(parts)
    greens = green_outline(option, parts, site).difference(building)
    open_space = site.difference(building)
    shadows = {hour: _shadow_at(parts, heights, hour) for hour in SHADOW_HOURS}

    obstacles = [(part.plan, height) for part, height in zip(parts, heights)]
    if neighbors:
        obstacles.append((neighbor_union, project.neighbor_height))
    daylight = daylight_samples(site, obstacles)

    has_neighbors = bool(neighbors)
    inside = building.is_empty or site.buffer(1e-6).contains(building)
    site_area = site.area
    building_area = building.area
    gfa = sum(p.gfa(v.floors) for p, v in zip(parts, option.volumes))
    max_height = max(heights, default=0.0)
    metrics: dict[str, float | None] = {
        "site_area": site_area,
        "within_site": 1.0 if inside else 0.0,
        "min_margin": site.exterior.distance(building) if inside and not building.is_empty else 0.0,
        "building_area": building_area,
        "gfa": gfa,
        "coverage": building_area / site_area,
        "far": gfa / site_area,
        "green_area": greens.area,
        "green_ratio": greens.area / site_area,
        "open_ratio": 1 - building.intersection(site).area / site_area,
        "max_floors": float(max((v.floors for v in option.volumes), default=0)),
        "max_height": max_height,
        "neighbor_height": project.neighbor_height if has_neighbors else None,
        "height_diff": max_height - project.neighbor_height if has_neighbors else None,
        "min_neighbor_gap": building.distance(neighbor_union) if has_neighbors and building_area > 0 else None,
        "shadow_neighbor_ratio": _mean_share(shadows, neighbor_union) if has_neighbors else None,
        "shadow_site_ratio": _mean_share(shadows, open_space),
        "daylight_ratio": good_light_ratio(daylight),
        "terrace_area": sum(p.terrace.area for p in parts if p.terrace is not None),
        "avg_window_ratio": (
            sum(v.window_ratio for v in option.volumes) / len(option.volumes) if option.volumes else None
        ),
        "outside_buildable": building.difference(buildable).area,
    }
    return Evaluation(
        project=project,
        option=option,
        site=site,
        buildable=buildable,
        road=road,
        neighbors=neighbors,
        neighbor_union=neighbor_union,
        parts=parts,
        heights=heights,
        building=building,
        greens=greens,
        shadows=shadows,
        daylight=daylight,
        metrics=metrics,
    )


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


AXIS_DEFINITIONS: dict[str, tuple[str, Callable[[dict[str, float | None]], float]]] = {
    "開放感": (
        "オープンスペース率 60% で満点",
        lambda m: _clamp((m["open_ratio"] or 0) / 0.6),
    ),
    "緑との調和": (
        "緑地率 30% で満点",
        lambda m: _clamp((m["green_ratio"] or 0) / 0.3),
    ),
    "空間効率": (
        "延床面積÷建築面積（平均階数）が 6 で満点",
        lambda m: _clamp((m["gfa"] or 0) / m["building_area"] / 6) if m["building_area"] else 0.0,
    ),
    "採光": (
        "見上げ角 45° 以下の点の割合（簡易）",
        lambda m: m["daylight_ratio"] or 0.0,
    ),
    "日影配慮": (
        "周辺敷地の日影率 0% で満点、30% 以上で0点",
        lambda m: _clamp(1 - (m["shadow_neighbor_ratio"] or 0) / 0.3),
    ),
}


def axis_scores(metrics: dict[str, float | None]) -> dict[str, float]:
    return {name: _clamp(fn(metrics)) for name, (_, fn) in AXIS_DEFINITIONS.items()}


def commentary(metrics: dict[str, float | None]) -> tuple[list[str], list[str]]:
    """指標から機械的に作るメリット・デメリット。総合評価は行わない。"""
    pros: list[str] = []
    cons: list[str] = []
    if metrics["open_ratio"] >= 0.5:
        pros.append("建物以外のオープンスペースが敷地の半分以上あり、開放感を得やすい")
    elif metrics["open_ratio"] < 0.3:
        cons.append("建物が敷地の大部分を覆い、外部の開放感が小さい")
    if metrics["green_ratio"] >= 0.2:
        pros.append("緑地率が20%以上あり、緑との調和を図りやすい")
    elif metrics["green_ratio"] < 0.1:
        cons.append("緑地率が10%未満で、緑との調和に課題がある")
    daylight = metrics["daylight_ratio"]
    if daylight is not None:
        if daylight >= 0.7:
            pros.append("見上げ角45°以下の採光良好な点が多い（簡易評価）")
        elif daylight < 0.5:
            cons.append("建物に近い点が多く、採光に不利な可能性がある（簡易評価）")
    shadow = metrics["shadow_neighbor_ratio"]
    if shadow is not None:
        if shadow <= 0.05:
            pros.append("冬至日に周辺敷地へ落ちる日影が小さい")
        elif shadow >= 0.2:
            cons.append("冬至日に周辺敷地へ広く日影が落ちる")
    gap = metrics["min_neighbor_gap"]
    if gap is not None and gap < 4:
        cons.append("周辺建物との距離が4m未満で、圧迫感が出る可能性がある")
    if metrics["building_area"] > 0 and metrics["gfa"] / metrics["building_area"] >= 3:
        pros.append("建築面積に対して延床面積を確保しやすい（階数が多い）")
    if metrics["terrace_area"] > 0:
        pros.append("テラスを設け、屋外で過ごせる空間を確保している")
    if metrics["outside_buildable"] > 1:
        cons.append("建築可能範囲からはみ出した部分がある")
    if metrics["within_site"] < 0.5:
        cons.append("建物が敷地の外にはみ出している")
    return pros, cons
