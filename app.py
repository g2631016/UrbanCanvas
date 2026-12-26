from dataclasses import replace
from pathlib import Path

import streamlit as st

from urbancanvas import ui
from urbancanvas.generator import STRATEGY_DESCRIPTIONS
from urbancanvas.metrics import evaluate
from urbancanvas.models import PROGRAMS, DesignOption, Volume
from urbancanvas.plotting import plan_figure
from urbancanvas.site import build_site

BLANK_COLUMNS = ["name", "cx", "cy", "width", "depth", "floors", "rotation", "void_type", "void_ratio"]

st.set_page_config(page_title="UrbanCanvas", layout="wide")

st.title("UrbanCanvas")
st.caption("Explore. Design. Evaluate. 建築設計の可能性を、データとテクノロジーで広げる。")
st.image(
    str(Path(__file__).resolve().parent / "assets" / "hero_urbancanvas.png"),
    width="stretch",
    alt="白い建物と緑地のある敷地の鳥瞰イラスト（オリジナル）",
)

prev = ui.get_project()
c1, c2, c3, c4, c5 = st.columns(5)
program = c1.selectbox("用途", list(PROGRAMS), index=list(PROGRAMS).index(prev.program))
with c2:
    concept_text, concept_choice = ui.concept_input(prev.concept_text, prev.concept_choice)
site_area = c3.number_input("敷地面積 (m²)", min_value=50.0, max_value=50000.0, value=float(prev.site_area), step=10.0)
max_floors = c4.number_input("階数上限", min_value=1, max_value=20, value=int(prev.max_floors), step=1)
height_limit = c5.number_input("高さ上限 (m)", min_value=3.0, max_value=80.0, value=float(prev.height_limit), step=0.5)

project = replace(
    prev,
    program=program,
    concept_text=concept_text,
    concept_choice=concept_choice,
    site_area=site_area,
    max_floors=int(max_floors),
    height_limit=height_limit,
)
ui.set_project(project)

regenerate = st.button("この条件で案を生成", type="primary")
st.button("案をリセット", on_click=ui.reset_designs)
options = ui.ensure_options(project, force=regenerate)

if options:
    columns = st.columns(len(options))
    for column, option in zip(columns, options):
        ev = evaluate(project, option)
        with column:
            st.plotly_chart(plan_figure(ev, title=option.name, height=340), width="stretch")
            st.markdown(f"**{option.strategy}**：{STRATEGY_DESCRIPTIONS.get(option.strategy, '')}")
            m = ev.metrics
            st.markdown(
                f"- 建築面積：{ui.format_value(m['building_area'], 'm²')}　延床面積：{ui.format_value(m['gfa'], 'm²')}\n"
                f"- 建ぺい率：{ui.format_value(m['coverage'], '%')}　緑地率：{ui.format_value(m['green_ratio'], '%')}\n"
                f"- 最高高さ：{ui.format_value(m['max_height'], 'm')}（{int(m['max_floors'])}階）"
            )

if not options:
    st.info("まだ案はありません。「この条件で案を生成」を押すか、下の白紙の敷地に配置してください。")

st.divider()
st.subheader("白紙の敷地に自分で配置する")
st.caption("敷地の中心に1棟置いています。行を追加・編集すると図と指標がすぐ更新されます。座標は敷地南西隅が原点、道路は y=0 の南側です。")

site = build_site(project)
minx, miny, maxx, maxy = site.bounds
if "blank_volumes" not in st.session_state:
    st.session_state["blank_volumes"] = [Volume("棟1", (minx + maxx) / 2, (miny + maxy) / 2, 10.0, 10.0, 2)]

edit_col, plan_col = st.columns([2, 3])
with edit_col:
    blank_df = st.data_editor(
        ui.volumes_frame(st.session_state["blank_volumes"])[BLANK_COLUMNS],
        num_rows="dynamic",
        key=f"blank_editor_{st.session_state.get('blank_version', 0)}",
        width="stretch",
        hide_index=True,
        column_config={
            "name": st.column_config.TextColumn("名称"),
            "cx": st.column_config.NumberColumn("中心 x (m)", step=0.5),
            "cy": st.column_config.NumberColumn("中心 y (m)", step=0.5),
            "width": st.column_config.NumberColumn("幅 (m)", min_value=1.0, step=0.5),
            "depth": st.column_config.NumberColumn("奥行き (m)", min_value=1.0, step=0.5),
            "floors": st.column_config.NumberColumn("階数", min_value=1, max_value=30, step=1),
            "rotation": st.column_config.NumberColumn("回転 (°)", min_value=-180.0, max_value=180.0, step=5.0),
            "void_type": st.column_config.SelectboxColumn("空洞", options=["なし", "中庭", "吹き抜け"]),
            "void_ratio": st.column_config.NumberColumn("空洞の大きさ (0–0.8)", min_value=0.0, max_value=0.8, step=0.05),
        },
    )

blank_option = DesignOption(name="手動配置の案", strategy="手動配置", volumes=ui.volumes_from_frame(blank_df))
with plan_col:
    if not blank_option.volumes:
        st.info("ボリュームを追加してください。")
    else:
        blank_ev = evaluate(project, blank_option)
        st.plotly_chart(plan_figure(blank_ev, title="手動配置", height=420), width="stretch")
        m = blank_ev.metrics
        st.markdown(
            f"- 建築面積：{ui.format_value(m['building_area'], 'm²')}　延床面積：{ui.format_value(m['gfa'], 'm²')}\n"
            f"- 建ぺい率：{ui.format_value(m['coverage'], '%')}　緑地率：{ui.format_value(m['green_ratio'], '%')}\n"
            f"- 最高高さ：{ui.format_value(m['max_height'], 'm')}　冬至日の周辺日影率：{ui.format_value(m['shadow_neighbor_ratio'], '%')}"
        )
        if blank_ev.metrics["within_site"] < 0.5:
            st.error("建物が敷地の外にはみ出しています。敷地内に収めてから保存してください。")
        if st.button("この配置を案として保存", disabled=blank_ev.metrics["within_site"] < 0.5):
            ui.set_options(options + [replace(blank_option, name=f"手動案{len(options) + 1}")])
            st.rerun()

st.divider()
st.markdown("**次のステップ**")
links = st.columns(6)
links[0].page_link("pages/1_PROJECT.py", label="1. 条件を詳しく設定")
links[1].page_link("pages/2_GENERATE.py", label="2. 案の生成・一覧")
links[2].page_link("pages/3_DESIGN.py", label="3. 自由設計（DESIGN）")
links[3].page_link("pages/4_CUSTOMIZE.py", label="4. 案を編集")
links[4].page_link("pages/5_EVALUATE.py", label="5. 評価・日影・採光")
links[5].page_link("pages/6_COMPARE.py", label="6. 案を比較")

ui.show_disclaimer()
