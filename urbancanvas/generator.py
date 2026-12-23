"""設計案の自動生成（ルールベース）。生成AIや最適化は将来拡張とする。"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .models import DesignOption, GreenZone, Project, Volume
from .site import build_site, buildable_area

STRATEGY_DESCRIPTIONS = {
    "中庭型": "中央に中庭を設けた一体のボリューム。中庭は緑化されるものとして緑地に算入します。",
    "複数ボリューム型": "3つの棟に分け、棟間の抜けと隣棟間の余白を確保します。階数に変化を付けています。",
    "開放的配置": "建物を敷地の奥側に寄せ、道路側に緑地・オープンスペースを広く残します。最上階にテラスを設けています。",
}
CONCEPT_STRATEGY = {
    "開放感": "開放的配置",
    "緑との調和": "中庭型",
    "機能性": "複数ボリューム型",
}
TERRACE_FEATURE_RATIO = 0.2
COURTYARD_RATIO = 0.4
OPEN_TERRACE_RATIO = 0.25
CLUSTER_GAP = 4.0
CROSS_RATIO = 0.6
OPEN_WIDTH_RATIO = 0.7
FOOTPRINT_SAFETY = 0.9
FIT_STEPS = 15
FIT_SHRINK = 0.05
PALETTE = ("#C9B79C", "#A7C4BC", "#D8C3A5")


@dataclass(frozen=True)
class _Cell:
    """建物1棟の配置情報。dx, dy は建築可能範囲の中心からの相対位置。"""

    dx: float
    dy: float
    w: float
    d: float
    name: str
    floors: int
    void_type: str = "なし"
    void_ratio: float = 0.0
    terrace_ratio: float = 0.0


@dataclass(frozen=True)
class _Context:
    site: Polygon
    buildable: Polygon
    center: tuple[float, float]
    bw: float
    bd: float
    footprint: float
    floors: int


def generate_options(project: Project) -> list[DesignOption]:
    site = build_site(project)
    buildable = buildable_area(site, project)
    if buildable.area <= 0:
        raise ValueError("建築可能範囲がありません。道路後退・隣地後退を見直してください。")
    floors = project.effective_floors
    footprint = min(
        project.target_far * site.area / floors,
        project.max_coverage * site.area,
        buildable.area * FOOTPRINT_SAFETY,
    )
    if footprint <= 0:
        raise ValueError("目標容積率または建ぺい率上限が0以下です。")

    minx, miny, maxx, maxy = buildable.bounds
    ctx = _Context(
        site=site,
        buildable=buildable,
        center=(buildable.centroid.x, buildable.centroid.y),
        bw=maxx - minx,
        bd=maxy - miny,
        footprint=footprint,
        floors=floors,
    )
    builders = {
        "中庭型": _courtyard_option,
        "複数ボリューム型": _multi_option,
        "開放的配置": _open_option,
    }
    options = []
    for i, strategy in enumerate(_ordered_strategies(project)):
        option = builders[strategy](ctx)
        if "terrace" in project.features:
            volumes = [replace(v, terrace_ratio=max(v.terrace_ratio, TERRACE_FEATURE_RATIO)) for v in option.volumes]
            option = replace(option, volumes=volumes)
        options.append(
            replace(option, name=f"案{i + 1}：{strategy}", note=STRATEGY_DESCRIPTIONS[strategy])
        )
    return options


def _ordered_strategies(project: Project) -> list[str]:
    """コンセプトの順位（一致語のスコア順）を配置方針の順に変換する。中庭の語があれば中庭型を先頭に。"""
    ranking = list(project.concept_ranking)
    if "courtyard" in project.features:
        ranking = ["緑との調和"] + [c for c in ranking if c != "緑との調和"]
    return [CONCEPT_STRATEGY[c] for c in ranking]


def _rect(cell: _Cell, center: tuple[float, float]) -> Polygon:
    cx, cy = center
    return box(
        cx + cell.dx - cell.w / 2,
        cy + cell.dy - cell.d / 2,
        cx + cell.dx + cell.w / 2,
        cy + cell.dy + cell.d / 2,
    )


def _fit(cells: list[_Cell], ctx: _Context) -> list[_Cell]:
    """建築可能範囲に収まるまで全体を段階的に縮小する。"""
    for step in range(FIT_STEPS):
        scale = 1 - step * FIT_SHRINK
        scaled = [
            replace(c, dx=c.dx * scale, dy=c.dy * scale, w=c.w * scale, d=c.d * scale)
            for c in cells
        ]
        union = unary_union([_rect(c, ctx.center) for c in scaled])
        if ctx.buildable.buffer(1e-6).contains(union):
            return scaled
    raise ValueError("建築可能範囲に収まる配置が見つかりませんでした。条件を見直してください。")


def _to_volumes(cells: list[_Cell], ctx: _Context) -> list[Volume]:
    cx, cy = ctx.center
    return [
        Volume(
            name=c.name,
            cx=cx + c.dx,
            cy=cy + c.dy,
            width=c.w,
            depth=c.d,
            floors=c.floors,
            void_type=c.void_type,
            void_ratio=c.void_ratio,
            terrace_ratio=c.terrace_ratio,
            color=PALETTE[i % len(PALETTE)],
        )
        for i, c in enumerate(cells)
    ]


def _courtyard_option(ctx: _Context) -> DesignOption:
    outer_area = ctx.footprint / (1 - COURTYARD_RATIO**2)
    width = math.sqrt(outer_area * ctx.bw / ctx.bd)
    depth = outer_area / width
    cell = _Cell(0.0, 0.0, width, depth, "中庭棟", ctx.floors, "中庭", COURTYARD_RATIO)
    return DesignOption(name="", strategy="中庭型", volumes=_to_volumes(_fit([cell], ctx), ctx))


def _multi_option(ctx: _Context) -> DesignOption:
    long_axis_x = ctx.bw >= ctx.bd
    cross = (ctx.bd if long_axis_x else ctx.bw) * CROSS_RATIO
    length = (ctx.footprint / 3) / cross
    pitch = length + CLUSTER_GAP
    floor_plan = (ctx.floors, max(1, ctx.floors - 1), ctx.floors)
    cells = []
    for i, floors in enumerate(floor_plan):
        offset = (i - 1) * pitch
        name = f"棟{i + 1}"
        if long_axis_x:
            cells.append(_Cell(offset, 0.0, length, cross, name, floors))
        else:
            cells.append(_Cell(0.0, offset, cross, length, name, floors))
    return DesignOption(name="", strategy="複数ボリューム型", volumes=_to_volumes(_fit(cells, ctx), ctx))


def _open_option(ctx: _Context) -> DesignOption:
    width = ctx.bw * OPEN_WIDTH_RATIO
    depth = ctx.footprint / width
    cell = _Cell(0.0, ctx.bd / 2 - depth / 2, width, depth, "開放棟", ctx.floors, terrace_ratio=OPEN_TERRACE_RATIO)
    fitted = _fit([cell], ctx)[0]
    bottom = ctx.center[1] + fitted.dy - fitted.d / 2
    site_minx, site_miny, site_maxx, _ = ctx.site.bounds
    greens = []
    if bottom > site_miny:
        greens.append(
            GreenZone("道路側オープンスペース（緑地）", site_minx, site_miny, site_maxx - site_minx, bottom - site_miny)
        )
    return DesignOption(
        name="", strategy="開放的配置", volumes=_to_volumes([fitted], ctx), greens=greens
    )
