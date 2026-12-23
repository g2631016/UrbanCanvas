from dataclasses import replace

import streamlit as st

from urbancanvas import ui
from urbancanvas.generator import STRATEGY_DESCRIPTIONS
from urbancanvas.metrics import evaluate
from urbancanvas.models import CONCEPTS, PROGRAMS
from urbancanvas.plotting import plan_figure

st.set_page_config(page_title="UrbanCanvas", layout="wide")

st.title("UrbanCanvas")
st.caption("Explore. Design. Evaluate. 建築設計の可能性を、データとテクノロジーで広げる。")

prev = ui.get_project()
c1, c2, c3, c4, c5 = st.columns(5)
program = c1.selectbox("用途", list(PROGRAMS), index=list(PROGRAMS).index(prev.program))
concept = c2.selectbox("設計コンセプト", list(CONCEPTS), index=list(CONCEPTS).index(prev.concept))
site_area = c3.number_input("敷地面積 (m²)", min_value=50.0, max_value=50000.0, value=float(prev.site_area), step=10.0)
max_floors = c4.number_input("階数上限", min_value=1, max_value=20, value=int(prev.max_floors), step=1)
height_limit = c5.number_input("高さ上限 (m)", min_value=3.0, max_value=80.0, value=float(prev.height_limit), step=0.5)

project = replace(
    prev,
    program=program,
    concept=concept,
    site_area=site_area,
    max_floors=int(max_floors),
    height_limit=height_limit,
)
ui.set_project(project)

regenerate = st.button("この条件で案を生成", type="primary")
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

st.divider()
st.markdown("**次のステップ**")
links = st.columns(5)
links[0].page_link("pages/1_PROJECT.py", label="1. 条件を詳しく設定")
links[1].page_link("pages/2_GENERATE.py", label="2. 案の生成・一覧")
links[2].page_link("pages/3_CUSTOMIZE.py", label="3. 案を編集")
links[3].page_link("pages/4_EVALUATE.py", label="4. 評価・日影・採光")
links[4].page_link("pages/5_COMPARE.py", label="5. 案を比較")

ui.show_disclaimer()
