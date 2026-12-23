"""自由設計モードの純粋な計算。四角形・L字型のボリューム、中庭、重なり・敷地外の判定。

L字型は「本体の矩形」と「右上に付く翼の矩形」の合成として扱う。
向き（0°/90°）は建物の外接矩形の中心まわりの回転で、90° のときは幅と奥行きを入れ替えた配置になる。
"""

from __future__ import annotations

from dataclasses import dataclass

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .models import DesignOption, GreenZone, Volume

SHAPE_RECT = "四角形"
SHAPE_L = "L字型"
ARM_SUFFIX = "（翼）"
FREE_PALETTE = ("#C9B79C", "#A7C4BC", "#D8C3A5", "#B5C7D3", "#E0C3C3")
OVERLAP_TOLERANCE = 1e-6


@dataclass
class Building:
    name: str
    x: float  # 本体矩形の左下 x (m)
    y: float  # 本体矩形の左下 y (m)
    width: float
    depth: float
    floors: int
    shape: str = SHAPE_RECT
    arm_width: float = 0.0  # L字型の翼の幅（本体の幅以下）
    arm_depth: float = 0.0  # L字型の翼の奥行き
    rotation: int = 0  # 0 または 90


@dataclass
class Courtyard:
    x: float
    y: float
    width: float
    height: float


def parts(building: Building) -> list[tuple[float, float, float, float]]:
    """(中心x, 中心y, 幅, 奥行き) の矩形列。向きを反映済み。"""
    rects = [(building.x + building.width / 2, building.y + building.depth / 2, building.width, building.depth)]
    if building.shape == SHAPE_L:
        aw, ad = building.arm_width, building.arm_depth
        rects.append((building.x + building.width - aw / 2, building.y + building.depth + ad / 2, aw, ad))
    if building.rotation != 90:
        return rects
    minx = min(cx - w / 2 for cx, _, w, _ in rects)
    maxx = max(cx + w / 2 for cx, _, w, _ in rects)
    miny = min(cy - d / 2 for _, cy, _, d in rects)
    maxy = max(cy + d / 2 for _, cy, _, d in rects)
    ox, oy = (minx + maxx) / 2, (miny + maxy) / 2
    # 反時計回り 90°: 相対位置 (dx, dy) → (-dy, dx)、幅と奥行きを入れ替える
    return [(ox - (cy - oy), oy + (cx - ox), d, w) for cx, cy, w, d in rects]


def polygon(building: Building) -> Polygon:
    return unary_union([box(cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2) for cx, cy, w, d in parts(building)])


def courtyard_polygon(courtyard: Courtyard) -> Polygon:
    return box(courtyard.x, courtyard.y, courtyard.x + courtyard.width, courtyard.y + courtyard.height)


def volumes_of(building: Building, color: str) -> list[Volume]:
    """建物を既存の評価で使える Volume に変換する（L字は2つの Volume）。階数は全体で同じ。"""
    volumes = []
    for i, (cx, cy, w, d) in enumerate(parts(building)):
        name = building.name if i == 0 else building.name + ARM_SUFFIX
        volumes.append(Volume(name=name, cx=cx, cy=cy, width=w, depth=d, floors=building.floors, color=color))
    return volumes


def freeform_option(buildings: list[Building], courtyard: Courtyard | None, name: str = "自由設計案") -> DesignOption:
    volumes = []
    for i, building in enumerate(buildings):
        volumes += volumes_of(building, FREE_PALETTE[i % len(FREE_PALETTE)])
    greens = []
    if courtyard is not None:
        greens.append(GreenZone("中庭", courtyard.x, courtyard.y, courtyard.width, courtyard.height))
    return DesignOption(
        name=name,
        strategy="自由設計",
        volumes=volumes,
        greens=greens,
        note="敷地に建物を自由に配置した案です。",
    )


def validate(site: Polygon, buildings: list[Building], courtyard: Courtyard | None = None) -> list[str]:
    """敷地外・重なり・L字の寸法・中庭の不整合を日本語のメッセージで返す。空なら問題なし。"""
    errors: list[str] = []
    shapes = []
    for building in buildings:
        if building.shape == SHAPE_L and not (0 < building.arm_width <= building.width and building.arm_depth > 0):
            errors.append(f"「{building.name}」：L字の翼が本体の範囲を超えているか、寸法が0以下です。")
        geom = polygon(building)
        shapes.append((building.name, geom))
        if not site.buffer(OVERLAP_TOLERANCE).contains(geom):
            errors.append(f"「{building.name}」が敷地の外にはみ出しています。")
    for i in range(len(shapes)):
        for j in range(i + 1, len(shapes)):
            name_a, geom_a = shapes[i]
            name_b, geom_b = shapes[j]
            if geom_a.intersection(geom_b).area > OVERLAP_TOLERANCE:
                errors.append(f"「{name_a}」と「{name_b}」が重なっています。")
    if courtyard is not None:
        yard = courtyard_polygon(courtyard)
        if not site.buffer(OVERLAP_TOLERANCE).contains(yard):
            errors.append("中庭が敷地の外にはみ出しています。")
        for name, geom in shapes:
            if yard.intersection(geom).area > OVERLAP_TOLERANCE:
                errors.append(f"中庭と「{name}」が重なっています。")
    return errors


def building_height(building: Building, floor_height: float) -> float:
    return building.floors * floor_height
