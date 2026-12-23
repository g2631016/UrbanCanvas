"""ボリュームの幾何（建築面積・中庭・吹き抜け・テラス）と延床面積。"""

from __future__ import annotations

from dataclasses import dataclass

from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .models import DesignOption, Volume

MAX_VOID_RATIO = 0.8
MAX_TERRACE_RATIO = 0.5


@dataclass(frozen=True)
class VolumeParts:
    outer: Polygon
    courtyard: Polygon | None
    atrium: Polygon | None
    terrace: Polygon | None

    @property
    def plan(self) -> Polygon:
        """建築面積の輪郭。中庭は除き、屋根のある吹き抜けは含む。"""
        return self.outer if self.courtyard is None else self.outer.difference(self.courtyard)

    @property
    def net_floor(self) -> Polygon:
        """各階の床面積。中庭と吹き抜けは延床面積から除外する（簡易仮定）。"""
        geom = self.outer
        for hole in (self.courtyard, self.atrium):
            if hole is not None:
                geom = geom.difference(hole)
        return geom

    def gfa(self, floors: int) -> float:
        """延床面積。最上階のテラス面積は床面積から差し引く。"""
        terrace_area = self.terrace.area if self.terrace is not None else 0.0
        return max(0.0, self.net_floor.area * floors - terrace_area)


def _rect(x: float, y: float, w: float, h: float) -> Polygon:
    return box(x, y, x + max(w, 0.0), y + max(h, 0.0))


def _place(geom: Polygon, volume: Volume) -> Polygon:
    rotated = affinity.rotate(geom, volume.rotation, origin=(0, 0))
    return affinity.translate(rotated, volume.cx, volume.cy)


def volume_parts(volume: Volume) -> VolumeParts:
    hw, hd = volume.width / 2, volume.depth / 2
    outer = box(-hw, -hd, hw, hd)
    ratio = min(max(volume.void_ratio, 0.0), MAX_VOID_RATIO)
    void = None
    if ratio > 0 and volume.void_type != "なし":
        void = box(-hw * ratio, -hd * ratio, hw * ratio, hd * ratio)
    terrace_ratio = min(max(volume.terrace_ratio, 0.0), MAX_TERRACE_RATIO)
    terrace = box(-hw, -hd, hw, -hd + volume.depth * terrace_ratio) if terrace_ratio > 0 else None
    courtyard = void if volume.void_type == "中庭" else None
    atrium = void if volume.void_type == "吹き抜け" else None

    def place(geom: Polygon | None) -> Polygon | None:
        return None if geom is None else _place(geom, volume)

    return VolumeParts(place(outer), place(courtyard), place(atrium), place(terrace))


def option_parts(option: DesignOption) -> list[VolumeParts]:
    return [volume_parts(v) for v in option.volumes]


def building_outline(parts: list[VolumeParts]) -> Polygon:
    if not parts:
        return Polygon()
    return unary_union([p.plan for p in parts])


def green_outline(option: DesignOption, parts: list[VolumeParts], site: Polygon) -> Polygon:
    """緑地領域（指定の緑地と中庭）を敷地内に限定して返す。建物との重なりは含む。"""
    pieces = [_rect(g.x, g.y, g.width, g.height) for g in option.greens]
    pieces += [p.courtyard for p in parts if p.courtyard is not None]
    if not pieces:
        return Polygon()
    return unary_union(pieces).intersection(site)
