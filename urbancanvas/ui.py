"""Streamlit 共通部品（セッション状態・編集表とモデルの変換・表示整形）。"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
import streamlit as st

from .generator import generate_options
from .metrics import METRIC_SPECS, Evaluation
from .models import DesignOption, GreenZone, Project, Volume, classify_concept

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


def concept_input(prev_text: str) -> str:
    """設計コンセプトの自由入力欄。判定結果と一致キーワードを表示する（トップとPROJECTで共通）。"""
    text = st.text_input(
        "設計コンセプト（自由入力）",
        value=prev_text,
        placeholder="例：開放的で緑を感じる住宅",
        help="「開放感」「緑との調和」「機能性」のいずれかに、含まれるキーワードで判定します。",
    )
    concept, hits = classify_concept(text)
    if hits:
        st.caption(f"判定：**{concept}**（一致：{'、'.join(hits)}）")
    else:
        st.caption(f"判定：**{concept}**（一致するキーワードがないため既定値）")
    return text


def get_options() -> list[DesignOption]:
    init_state()
    return st.session_state["options"]


def set_options(options: list[DesignOption]) -> None:
    st.session_state["options"] = options


def ensure_options(project: Project, force: bool = False) -> list[DesignOption]:
    """条件が変わった時・未生成の時、または force 時に案を生成し直す。失敗時は空リストを返す。"""
    init_state()
    stale = st.session_state.get("options_project") != project
    if force or stale or not st.session_state["options"]:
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
    if unit == "%":
        return f"{value * 100:.1f}%"
    if unit == "階":
        return f"{value:.0f}階"
    return f"{value:,.1f} {unit}"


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
