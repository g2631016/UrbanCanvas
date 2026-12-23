"""UI から独立したデータモデル。長さは m、面積は m²、角度は度で扱う。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

# 用途ごとの階高 (m)
PROGRAMS: dict[str, float] = {"住宅": 3.0, "商業": 4.0, "公共": 4.5, "教育": 4.0}
CONCEPTS = ("開放感", "緑との調和", "機能性")
SITE_SHAPES = ("矩形", "台形（道路と反対側が狭い）")
VOID_TYPES = ("なし", "中庭", "吹き抜け")
MATERIALS = ("コンクリート", "木材", "金属パネル", "ガラス", "レンガ")


@dataclass
class Project:
    """敷地・条件設定。座標系は敷地南西隅を原点とし、道路は南側 (y=0 の辺) に接する。"""

    program: str = "住宅"
    concept: str = "緑との調和"
    site_area: float = 800.0
    aspect_ratio: float = 1.0  # 奥行き / 間口
    site_shape: str = SITE_SHAPES[0]
    road_width: float = 6.0
    setback_road: float = 2.0
    setback_side: float = 1.0
    neighbor_height: float = 9.0
    max_floors: int = 3
    height_limit: float = 13.0
    max_coverage: float = 0.6  # 建ぺい率上限（0〜1）
    target_far: float = 1.5  # 目標容積率（0〜）

    @property
    def floor_height(self) -> float:
        return PROGRAMS[self.program]

    @property
    def effective_floors(self) -> int:
        """階数上限と高さ上限から決まる実効階数。"""
        by_height = int(self.height_limit // self.floor_height)
        return max(1, min(self.max_floors, by_height))


@dataclass
class Volume:
    """矩形の建物ボリューム。cx, cy は敷地座標系での中心、rotation は度。"""

    name: str
    cx: float
    cy: float
    width: float
    depth: float
    floors: int
    rotation: float = 0.0
    void_type: str = "なし"  # 中庭（開放・緑化）または吹き抜け（屋根あり）
    void_ratio: float = 0.0  # 空洞の一辺の比率（幅・奥行きそれぞれに掛ける）
    terrace_ratio: float = 0.0  # 最上階テラス（建築面積に対する比率、南側に配置）
    window_ratio: float = 0.4  # 開口率（ファサード）
    material: str = "コンクリート"
    color: str = "#B8B8B8"


@dataclass
class GreenZone:
    """緑地・オープンスペースの矩形領域。"""

    name: str
    x: float
    y: float
    width: float
    height: float


@dataclass
class DesignOption:
    """設計案。strategy は生成時の配置方針名。"""

    name: str
    strategy: str
    volumes: list[Volume]
    greens: list[GreenZone] = field(default_factory=list)
    note: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
