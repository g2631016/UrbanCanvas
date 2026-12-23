"""中央配置の矩形案（試作版の幾何を統合）。面積比と縦横比から矩形を作り、建築可能範囲に収まるまで比率を保って縮小する。"""

from __future__ import annotations

import math

from shapely.geometry import Polygon, box

from .models import DesignOption, Project, Volume
from .site import build_site, buildable_area

RECT_SHAPES = {"正方形寄り": 1.0, "横長": 1.8, "縦長": 1 / 1.8}  # 縦横比 = 幅 ÷ 奥行き
FIT_STEPS = 300
FIT_SHRINK = 0.97
RECT_COLOR = "#C9B79C"


def centered_rectangle(container: Polygon, area: float, aspect: float) -> tuple[float, float, float, float]:
    """面積と縦横比から、容器の中心に置く矩形 (幅, 奥行き, 中心x, 中心y) を返す。
    容器に収まらない場合は、面積比と縦横比を保ったまま縮小する。"""
    width, depth = math.sqrt(area * aspect), math.sqrt(area / aspect)
    minx, miny, maxx, maxy = container.bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    scale = min(1.0, (maxx - minx) / width, (maxy - miny) / depth)
    for _ in range(FIT_STEPS):
        rect = box(
            cx - width * scale / 2,
            cy - depth * scale / 2,
            cx + width * scale / 2,
            cy + depth * scale / 2,
        )
        if container.buffer(1e-6).contains(rect):
            break
        scale *= FIT_SHRINK
    return width * scale, depth * scale, cx, cy


def generate_rectangle_options(
    project: Project, coverage: float, shapes: list[str], label_offset: int = 0
) -> list[DesignOption]:
    """面積比（敷地に対する建築面積）と縦横比の組から、中央配置の矩形案を作る。
    階数・階高は条件設定から決まるため、他の案と同じ指標で比較できる。"""
    site = build_site(project)
    buildable = buildable_area(site, project)
    if buildable.is_empty:
        raise ValueError("建築可能範囲がありません。道路後退・隣地後退を見直してください。")
    area = min(coverage, project.max_coverage) * site.area
    if area <= 0:
        raise ValueError("面積比が0以下です。")
    options = []
    for i, shape in enumerate(shapes):
        width, depth, cx, cy = centered_rectangle(buildable, area, RECT_SHAPES[shape])
        volume = Volume(
            name="矩形棟",
            cx=cx,
            cy=cy,
            width=width,
            depth=depth,
            floors=project.effective_floors,
            color=RECT_COLOR,
        )
        options.append(
            DesignOption(
                name=f"矩形案{label_offset + i + 1}：{shape}",
                strategy="矩形案",
                volumes=[volume],
                note="面積比と縦横比から作った中央配置の矩形です。",
            )
        )
    return options
