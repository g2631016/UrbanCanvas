"""Streamlit 共通部品（セッション状態・編集表とモデルの変換・表示整形）。"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

import pandas as pd
import streamlit as st

from .freeform import SHAPE_L, SHAPE_RECT, Building, Courtyard
from .generator import generate_options
from .metrics import METRIC_SPECS, Evaluation
from .models import CONCEPTS, DesignOption, GreenZone, Project, Volume, interpret_concept

DISCLAIMER = (
    "⚠️ 本アプリの評価は、概念設計段階の検討を支援するための**概念的・簡易的な評価**です。"
    "建築基準法などの法令への適合判定、および構造安全性の判定は行いません。"
    "実際の設計では、専門家による法令確認と構造検討が必要です。"
)

VOLUME_COLUMNS = [
    "name", "cx", "cy", "width", "depth", "floors", "rotation",
    "void_type", "void_ratio", "terrace_ratio", "window_ratio", "material", "color",
]
GREEN_COLUMNS = ["name", "x", "y", "width", "height"]


def init_state() -> None:
    st.session_state.setdefault("project", Project())
    st.session_state.setdefault("options", [])


def get_project() -> Project:
    init_state()
    return st.session_state["project"]


def set_project(project: Project) -> None:
    st.session_state["project"] = project


def concept_input(prev_text: str, prev_choice: str) -> tuple[str, str]:
    """設計コンセプトの自由入力欄（トップとPROJECTで共通）。
    辞書に一致した場合は判定結果を、一致しない場合は警告と近い方向の選択肢を表示する。戻り値は (入力, 選択)。"""
    text = st.text_input(
        "設計コンセプト（自由入力）",
        value=prev_text,
        placeholder="例：海の家、図書館、公園の休憩所、テラスのある住宅",
        help="辞書にある語から、開放感・緑との調和・機能性のいずれかを判定します。",
    )
    result = interpret_concept(text)
    choice = prev_choice
    if result.matched:
        st.caption(f"判定：**{result.concept}**（一致：{'、'.join(result.keywords)}）")
    else:
        st.warning("一致しませんでした。近い方向を選んでください。（辞書にない語は判定できません）")
        choice = st.selectbox(
            "近い設計コンセプト",
            list(CONCEPTS),
            index=list(CONCEPTS).index(prev_choice) if prev_choice in CONCEPTS else 2,
        )
    if result.program_hint:
        st.caption(f"用途のヒント：{result.program_hint}（用途欄は変更していません）")
    if result.features:
        labels = {"terrace": "テラス・屋外", "courtyard": "中庭"}
        st.caption("空間の特徴：" + "、".join(labels[f] for f in result.features))
    return text, choice


def get_options() -> list[DesignOption]:
    init_state()
    return st.session_state["options"]


def set_options(options: list[DesignOption]) -> None:
    st.session_state["options"] = options


def reset_designs() -> None:
    """生成案・保存した案・DESIGN で作成中のボリュームを空にする。敷地と条件は残す。"""
    st.session_state["options"] = []
    st.session_state["options_project"] = get_project()
    st.session_state["free_buildings"] = []
    st.session_state["free_courtyard"] = None
    st.session_state["free_version"] = st.session_state.get("free_version", 0) + 1
    st.session_state["blank_volumes"] = []
    st.session_state["blank_version"] = st.session_state.get("blank_version", 0) + 1


def ensure_options(project: Project, force: bool = False) -> list[DesignOption]:
    """条件が変わった時・未生成の時、または force 時に案を生成し直す。失敗時は空リストを返す。"""
    init_state()
    stale = st.session_state.get("options_project") != project
    if force or stale:
        try:
            st.session_state["options"] = generate_options(project)
        except ValueError as error:
            st.session_state["options"] = []
            st.error(str(error))
        st.session_state["options_project"] = project
    return st.session_state["options"]


def show_disclaimer() -> None:
    st.warning(DISCLAIMER)


def format_value(value: float | None, unit: str) -> str:
    if value is None:
        return "—"
    if unit == "判定":
        return "はい" if value >= 0.5 else "いいえ"
    if unit == "%":
        return f"{value * 100:.1f}%"
    if unit == "階":
        return f"{value:.0f}階"
    return f"{value:,.1f} {unit}"


def free_state() -> None:
    st.session_state.setdefault("free_buildings", [Building("建物A", 10.0, 10.0, 10.0, 10.0, 2)])
    st.session_state.setdefault("free_courtyard", None)
    st.session_state.setdefault("free_version", 0)


def get_free_buildings() -> list[Building]:
    free_state()
    return st.session_state["free_buildings"]


def set_free_buildings(buildings: list[Building]) -> None:
    st.session_state["free_buildings"] = buildings


def get_free_courtyard() -> Courtyard | None:
    free_state()
    return st.session_state["free_courtyard"]


def set_free_courtyard(courtyard: Courtyard | None) -> None:
    st.session_state["free_courtyard"] = courtyard


BUILDING_COLUMNS = ["name", "shape", "x", "y", "width", "depth", "arm_width", "arm_depth", "floors", "rotation"]


def buildings_frame(buildings: list[Building]) -> pd.DataFrame:
    rows = [
        {
            "name": b.name,
            "shape": b.shape,
            "x": b.x,
            "y": b.y,
            "width": b.width,
            "depth": b.depth,
            "arm_width": b.arm_width,
            "arm_depth": b.arm_depth,
            "floors": b.floors,
            "rotation": f"{b.rotation}°",
        }
        for b in buildings
    ]
    return pd.DataFrame(rows, columns=BUILDING_COLUMNS)


def buildings_from_frame(df: pd.DataFrame) -> list[Building]:
    buildings = []
    for i, row in enumerate(df.to_dict("records")):
        width, depth, floors = _num(row.get("width")), _num(row.get("depth")), _num(row.get("floors"))
        if not width or not depth or not floors:
            continue  # 途中で追加された未入力行は無視する
        buildings.append(
            Building(
                name=str(row.get("name") or "").strip() or f"建物{i + 1}",
                x=_num(row.get("x"), 0.0),
                y=_num(row.get("y"), 0.0),
                width=width,
                depth=depth,
                floors=max(1, int(floors)),
                shape=SHAPE_L if row.get("shape") == SHAPE_L else SHAPE_RECT,
                arm_width=_num(row.get("arm_width"), 0.0),
                arm_depth=_num(row.get("arm_depth"), 0.0),
                rotation=90 if str(row.get("rotation")).startswith("90") else 0,
            )
        )
    return buildings


def options_to_json(project: Project, evals: list[Evaluation]) -> str:
    """条件・各案の形状・指標を JSON にする（比較ページの書き出し用）。"""
    payload = {
        "project": asdict(project),
        "options": [
            {
                "name": ev.option.name,
                "strategy": ev.option.strategy,
                "volumes": [asdict(v) for v in ev.option.volumes],
                "greens": [asdict(g) for g in ev.option.greens],
                "metrics": ev.metrics,
            }
            for ev in evals
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def metrics_frame(evals: list[Evaluation]) -> pd.DataFrame:
    rows = []
    for key, label, unit in METRIC_SPECS:
        row = {"指標": label}
        for ev in evals:
            row[ev.option.name] = format_value(ev.metrics.get(key), unit)
        rows.append(row)
    return pd.DataFrame(rows)


def _format_delta(delta: float | None, unit: str) -> str:
    if delta is None:
        return "—"
    if unit == "%":
        return f"{delta * 100:+.1f}pt"
    return f"{delta:+,.1f} {unit}"


def comparison_frame(before: Evaluation, after: Evaluation, keys: list[str]) -> pd.DataFrame:
    rows = []
    specs = {key: (label, unit) for key, label, unit in METRIC_SPECS}
    for key in keys:
        label, unit = specs[key]
        b, a = before.metrics.get(key), after.metrics.get(key)
        delta = None if b is None or a is None else a - b
        rows.append(
            {
                "指標": label,
                "編集前": format_value(b, unit),
                "編集後": format_value(a, unit),
                "差分": _format_delta(delta, unit),
            }
        )
    return pd.DataFrame(rows)


def volumes_frame(volumes: list[Volume]) -> pd.DataFrame:
    return pd.DataFrame([{col: getattr(v, col) for col in VOLUME_COLUMNS} for v in volumes], columns=VOLUME_COLUMNS)


def greens_frame(greens: list[GreenZone]) -> pd.DataFrame:
    return pd.DataFrame([{col: getattr(g, col) for col in GREEN_COLUMNS} for g in greens], columns=GREEN_COLUMNS)


def _num(value: Any, default: float | None = None) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return default if math.isnan(number) else number


def volumes_from_frame(df: pd.DataFrame) -> list[Volume]:
    volumes = []
    for i, row in enumerate(df.to_dict("records")):
        width, depth, floors = _num(row.get("width")), _num(row.get("depth")), _num(row.get("floors"))
        if not width or not depth or not floors:
            continue  # 途中で追加された未入力行は無視する
        name = str(row.get("name") or "").strip() or f"棟{i + 1}"
        volumes.append(
            Volume(
                name=name,
                cx=_num(row.get("cx"), 0.0),
                cy=_num(row.get("cy"), 0.0),
                width=width,
                depth=depth,
                floors=max(1, int(floors)),
                rotation=_num(row.get("rotation"), 0.0),
                void_type=str(row.get("void_type") or "なし"),
                void_ratio=_num(row.get("void_ratio"), 0.0),
                terrace_ratio=_num(row.get("terrace_ratio"), 0.0),
                window_ratio=_num(row.get("window_ratio"), 0.4),
                material=str(row.get("material") or "コンクリート"),
                color=str(row.get("color") or "#B8B8B8"),
            )
        )
    return volumes


def greens_from_frame(df: pd.DataFrame) -> list[GreenZone]:
    greens = []
    for i, row in enumerate(df.to_dict("records")):
        width, height = _num(row.get("width")), _num(row.get("height"))
        if not width or not height:
            continue
        greens.append(
            GreenZone(
                name=str(row.get("name") or "").strip() or f"緑地{i + 1}",
                x=_num(row.get("x"), 0.0),
                y=_num(row.get("y"), 0.0),
                width=width,
                height=height,
            )
        )
    return greens
