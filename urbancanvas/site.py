"""敷地形状・道路・後退線・周辺建物の幾何。"""

from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .models import SITE_SHAPES, Project

TRAPEZOID_TOP_RATIO = 0.7  # 道路と反対側の辺長 / 道路側の辺長
NEIGHBOR_BLOCK = 12.0  # 周辺建物1棟の一辺 (m)
NEIGHBOR_GAP = 6.0  # 周辺建物同士・敷地との最小間隔 (m)
NEIGHBOR_MARGIN = 30.0  # 周辺建物を配置する敷地外の範囲 (m)


@dataclass(frozen=True)
class Neighbor:
    geom: Polygon
    height: float


def build_site(project: Project) -> Polygon:
    area = project.site_area
    ratio = project.aspect_ratio
    if project.site_shape == SITE_SHAPES[1]:
        base = math.sqrt(area / (0.85 * ratio))
        depth = ratio * base
        inset = (1 - TRAPEZOID_TOP_RATIO) / 2 * base
        return Polygon([(0, 0), (base, 0), (base - inset, depth), (inset, depth)])
    width = math.sqrt(area / ratio)
    return box(0, 0, width, area / width)


def road_polygon(site: Polygon, road_width: float) -> Polygon:
    minx, _, maxx, _ = site.bounds
    return box(minx - NEIGHBOR_MARGIN, -road_width, maxx + NEIGHBOR_MARGIN, 0)


def buildable_area(site: Polygon, project: Project) -> Polygon:
    """隣地後退と道路後退を反映した建築可能範囲。"""
    inner = site.buffer(-project.setback_side, join_style="mitre")
    road_cut = box(-1e5, -1e5, 1e5, site.bounds[1] + project.setback_road)
    return inner.difference(road_cut)


def build_neighbors(site: Polygon, height: float, road_width: float) -> list[Neighbor]:
    """敷地外に格子状の周辺建物を配置する（概念的な周辺環境の再現）。"""
    minx, miny, maxx, maxy = site.bounds
    keep_out = unary_union([site.buffer(NEIGHBOR_GAP / 2), road_polygon(site, road_width)])
    step = NEIGHBOR_BLOCK + NEIGHBOR_GAP
    neighbors: list[Neighbor] = []
    x = minx - NEIGHBOR_MARGIN
    while x < maxx + NEIGHBOR_MARGIN:
        y = miny - NEIGHBOR_MARGIN - road_width
        while y < maxy + NEIGHBOR_MARGIN:
            block = box(x, y, x + NEIGHBOR_BLOCK, y + NEIGHBOR_BLOCK)
            if not block.intersects(keep_out):
                neighbors.append(Neighbor(block, height))
            y += step
        x += step
    return neighbors
