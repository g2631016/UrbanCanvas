"""Plotly による2D平面図・採光図・レーダーチャート。"""

from __future__ import annotations

import plotly.graph_objects as go
from shapely.geometry import Polygon
from shapely.ops import unary_union

from .freeform import ARM_SUFFIX
from .metrics import Evaluation
from .models import Project
from .site import build_neighbors, build_site, buildable_area, road_polygon

ROAD_COLOR = "#BDBDBD"
NEIGHBOR_COLOR = "#E0E0E0"
GREEN_COLOR = "#7CB342"
ATRIUM_COLOR = "#B3E5FC"
TERRACE_COLOR = "#FFE0B2"
SHADOW_COLOR = "#1A237E"


def _rgba(hex_color: str, alpha: float) -> str:
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _polygons(geom) -> list[Polygon]:
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if hasattr(geom, "geoms"):
        return [poly for part in geom.geoms for poly in _polygons(part)]
    return []


def _area(fig: go.Figure, geom, name: str, color: str, alpha: float = 0.7, line: str | None = None, dash: str | None = None) -> None:
    for poly in _polygons(geom):
        xs, ys = poly.exterior.xy
        fig.add_trace(
            go.Scatter(
                x=list(xs),
                y=list(ys),
                mode="lines",
                fill="toself",
                fillcolor=_rgba(color, alpha),
                line=dict(color=line or color, width=1.2, dash=dash),
                name=name,
                hovertemplate=f"{name}<extra></extra>",
                showlegend=False,
            )
        )


def _layout(fig: go.Figure, title: str, height: int) -> None:
    fig.update_layout(
        title=title,
        height=height,
        margin=dict(l=10, r=10, t=45, b=10),
        plot_bgcolor="white",
        xaxis_title="東西 (m)",
        yaxis_title="南北 (m)",
    )
    fig.update_yaxes(scaleanchor="x", scaleratio=1)


def _site_layers(fig, site, road, buildable, neighbor_union, neighbor_height: float) -> None:
    _area(fig, road, "道路", ROAD_COLOR, 0.6)
    _area(fig, neighbor_union, f"周辺建物（想定高さ {neighbor_height:.0f}m）", NEIGHBOR_COLOR, 0.9, line="#9E9E9E")
    _area(fig, site, "敷地", "#FFFFFF", 1.0, line="#424242")
    _area(fig, buildable, "建築可能範囲", "#FFFFFF", 0.0, line="#2E7D32", dash="dot")


def site_figure(project: Project, height: int = 380) -> go.Figure:
    """条件設定の確認用。敷地・道路・建築可能範囲・周辺建物のみを描く。"""
    site = build_site(project)
    neighbors = build_neighbors(site, project.neighbor_height, project.road_width)
    fig = go.Figure()
    _site_layers(
        fig,
        site,
        road_polygon(site, project.road_width),
        buildable_area(site, project),
        unary_union([n.geom for n in neighbors]),
        project.neighbor_height,
    )
    _layout(fig, "敷地・建築可能範囲", height)
    return fig


def plan_figure(
    ev: Evaluation,
    title: str = "配置図",
    shadow_hour: int | None = None,
    height: int = 480,
    annotate: bool = False,
) -> go.Figure:
    fig = go.Figure()
    _site_layers(fig, ev.site, ev.road, ev.buildable, ev.neighbor_union, ev.project.neighbor_height)
    _area(fig, ev.greens, "緑地・オープンスペース", GREEN_COLOR, 0.55)
    if shadow_hour is not None:
        _area(fig, ev.shadows.get(shadow_hour), f"{shadow_hour}時の日影（冬至日）", SHADOW_COLOR, 0.3)
    for volume, part, height_m in zip(ev.option.volumes, ev.parts, ev.heights):
        label = f"{volume.name}（{volume.floors}階・{height_m:.1f}m）"
        _area(fig, part.plan, label, volume.color, 0.95, line="#37474F")
        if part.courtyard is not None:
            _area(fig, part.courtyard, f"{volume.name} 中庭（緑化）", GREEN_COLOR, 0.9)
        if part.atrium is not None:
            _area(fig, part.atrium, f"{volume.name} 吹き抜け", ATRIUM_COLOR, 0.9, line="#0288D1")
        if part.terrace is not None:
            _area(fig, part.terrace, f"{volume.name} テラス", TERRACE_COLOR, 0.9, line="#EF6C00", dash="dot")
    if annotate:
        for volume, part, height_m in zip(ev.option.volumes, ev.parts, ev.heights):
            if volume.name.endswith(ARM_SUFFIX):
                continue
            fig.add_annotation(
                x=part.plan.centroid.x,
                y=part.plan.centroid.y,
                text=f"{volume.name}<br>{volume.floors}階・{height_m:.1f}m",
                showarrow=False,
                bgcolor="rgba(255,255,255,0.75)",
                font=dict(size=11),
            )
    _layout(fig, title, height)
    return fig


def daylight_figure(ev: Evaluation, height: int = 420) -> go.Figure:
    fig = go.Figure()
    _area(fig, ev.site, "敷地", "#FFFFFF", 1.0, line="#424242")
    _area(fig, ev.building, "建物", "#616161", 0.6)
    if ev.daylight:
        fig.add_trace(
            go.Scatter(
                x=[p[0] for p in ev.daylight],
                y=[p[1] for p in ev.daylight],
                mode="markers",
                marker=dict(
                    size=11,
                    color=[p[2] for p in ev.daylight],
                    colorscale="RdYlGn_r",
                    cmin=0,
                    cmax=90,
                    colorbar=dict(title="見上げ角(°)"),
                ),
                hovertemplate="見上げ角 %{marker.color:.1f}°<extra></extra>",
                showlegend=False,
            )
        )
    _layout(fig, "簡易採光図（見上げ角：緑が小さく良好、赤が大きく不利）", height)
    return fig


def radar_figure(axes: list[str], series: dict[str, list[float]]) -> go.Figure:
    fig = go.Figure()
    for name, values in series.items():
        fig.add_trace(
            go.Scatterpolar(r=values + values[:1], theta=axes + axes[:1], fill="toself", name=name)
        )
    fig.update_layout(
        polar=dict(radialaxis=dict(range=[0, 1], visible=True)),
        height=440,
        margin=dict(l=40, r=40, t=30, b=30),
    )
    return fig
