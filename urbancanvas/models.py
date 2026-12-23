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

# 設計コンセプト判定の辞書。(語, 種類, 値, 重み)
#   concept: 値は CONCEPTS のいずれか。重みはそのコンセプトへの寄与
#   feature: 空間特徴（terrace=テラス・屋外、courtyard=中庭）
#   program: 用途のヒント（PROGRAMS のキー）。用途欄の値は自動変更しない
CONCEPT_LEXICON: tuple[tuple[str, str, str, int], ...] = (
    ("開放的", "concept", "開放感", 2), ("開放感", "concept", "開放感", 2), ("開放", "concept", "開放感", 2),
    ("眺望", "concept", "開放感", 2), ("見晴らし", "concept", "開放感", 2), ("抜け", "concept", "開放感", 2),
    ("広々", "concept", "開放感", 2), ("広がり", "concept", "開放感", 2), ("解放", "concept", "開放感", 2),
    ("海の家", "concept", "開放感", 2), ("海辺", "concept", "開放感", 2), ("海", "concept", "開放感", 2),
    ("浜", "concept", "開放感", 2), ("ビーチ", "concept", "開放感", 2), ("マリン", "concept", "開放感", 2),
    ("湖", "concept", "開放感", 1), ("景色", "concept", "開放感", 1), ("眺め", "concept", "開放感", 1),
    ("明るい", "concept", "開放感", 1), ("風通し", "concept", "開放感", 1), ("休憩", "concept", "開放感", 1),
    ("カフェ", "concept", "開放感", 1),
    ("緑地", "concept", "緑との調和", 2), ("緑", "concept", "緑との調和", 2), ("自然", "concept", "緑との調和", 2),
    ("庭", "concept", "緑との調和", 2), ("植栽", "concept", "緑との調和", 2), ("樹木", "concept", "緑との調和", 2),
    ("森", "concept", "緑との調和", 2), ("林", "concept", "緑との調和", 2), ("公園", "concept", "緑との調和", 2),
    ("芝生", "concept", "緑との調和", 2), ("里山", "concept", "緑との調和", 2), ("ガーデン", "concept", "緑との調和", 2),
    ("水辺", "concept", "緑との調和", 1), ("環境", "concept", "緑との調和", 1), ("花", "concept", "緑との調和", 1),
    ("機能的", "concept", "機能性", 2), ("機能", "concept", "機能性", 2), ("効率的", "concept", "機能性", 2),
    ("効率", "concept", "機能性", 2), ("動線", "concept", "機能性", 2), ("合理", "concept", "機能性", 2),
    ("使いやすさ", "concept", "機能性", 2), ("図書館", "concept", "機能性", 2), ("工場", "concept", "機能性", 2),
    ("事務所", "concept", "機能性", 2), ("オフィス", "concept", "機能性", 2), ("倉庫", "concept", "機能性", 2),
    ("病院", "concept", "機能性", 2), ("物流", "concept", "機能性", 2), ("便利", "concept", "機能性", 1),
    ("整理", "concept", "機能性", 1), ("学校", "concept", "機能性", 1), ("作業", "concept", "機能性", 1),
    ("中庭", "concept", "緑との調和", 2), ("中庭", "feature", "courtyard", 0),
    ("コートヤード", "feature", "courtyard", 0), ("パティオ", "feature", "courtyard", 0),
    ("テラス", "feature", "terrace", 0), ("屋外", "feature", "terrace", 0), ("縁側", "feature", "terrace", 0),
    ("ベランダ", "feature", "terrace", 0), ("バルコニー", "feature", "terrace", 0), ("デッキ", "feature", "terrace", 0),
    ("住宅", "program", "住宅", 0), ("住まい", "program", "住宅", 0), ("家", "program", "住宅", 0),
    ("住戸", "program", "住宅", 0), ("マンション", "program", "住宅", 0), ("戸建", "program", "住宅", 0),
    ("店舗", "program", "商業", 0), ("カフェ", "program", "商業", 0), ("海の家", "program", "商業", 0),
    ("レストラン", "program", "商業", 0), ("飲食", "program", "商業", 0), ("商業", "program", "商業", 0),
    ("ホテル", "program", "商業", 0), ("物販", "program", "商業", 0),
    ("図書館", "program", "公共", 0), ("公民館", "program", "公共", 0), ("役所", "program", "公共", 0),
    ("市民", "program", "公共", 0), ("ホール", "program", "公共", 0), ("博物館", "program", "公共", 0),
    ("美術館", "program", "公共", 0),
    ("学校", "program", "教育", 0), ("教室", "program", "教育", 0), ("大学", "program", "教育", 0),
    ("保育", "program", "教育", 0), ("幼稚園", "program", "教育", 0), ("研究", "program", "教育", 0),
)
DEFAULT_CONCEPT = "機能性"


@dataclass(frozen=True)
class ConceptResult:
    matched: bool  # コンセプトを表す語が1つでも一致したか
    concept: str | None
    ranking: tuple[str, ...]  # スコア順（同点は CONCEPTS の順）
    keywords: tuple[str, ...]
    features: tuple[str, ...]
    program_hint: str | None


def interpret_concept(text: str) -> ConceptResult:
    """自由入力を辞書で解釈する。長い語から順に照合し、一致した部分は次の照合から除外する（二重計上を防ぐ）。"""
    entries: dict[str, list[tuple[str, str, int]]] = {}
    for word, kind, value, weight in CONCEPT_LEXICON:
        entries.setdefault(word, []).append((kind, value, weight))

    remaining = text
    scores = {concept: 0 for concept in CONCEPTS}
    keywords: list[str] = []
    features: list[str] = []
    programs: list[str] = []
    for word in sorted(entries, key=len, reverse=True):
        if word not in remaining:
            continue
        keywords.append(word)
        for kind, value, weight in entries[word]:
            if kind == "concept":
                scores[value] += weight
            elif kind == "feature" and value not in features:
                features.append(value)
            elif kind == "program":
                programs.append(value)
        remaining = remaining.replace(word, "\0" * len(word))

    matched = any(scores.values())
    ranking = tuple(sorted(CONCEPTS, key=lambda c: -scores[c]))
    return ConceptResult(
        matched=matched,
        concept=ranking[0] if matched else None,
        ranking=ranking,
        keywords=tuple(keywords),
        features=tuple(features),
        program_hint=programs[0] if programs else None,
    )


@dataclass
class Project:
    """敷地・条件設定。座標系は敷地南西隅を原点とし、道路は南側 (y=0 の辺) に接する。"""

    program: str = "住宅"
    concept_text: str = "緑との調和"
    concept_choice: str = DEFAULT_CONCEPT  # 辞書に一致しない時にユーザーが選ぶ近い方向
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
    def concept_result(self) -> ConceptResult:
        return interpret_concept(self.concept_text)

    @property
    def concept(self) -> str:
        """一致した語から判定したコンセプト。一致しない場合はユーザーが選んだ近い方向。"""
        result = self.concept_result
        return result.concept if result.matched else self.concept_choice

    @property
    def concept_ranking(self) -> tuple[str, ...]:
        result = self.concept_result
        if result.matched:
            return result.ranking
        return (self.concept_choice,) + tuple(c for c in CONCEPTS if c != self.concept_choice)

    @property
    def features(self) -> tuple[str, ...]:
        return self.concept_result.features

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
