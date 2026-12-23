import streamlit as st

from urbancanvas import ui
from urbancanvas.generator import STRATEGY_DESCRIPTIONS, generate_options
from urbancanvas.metrics import evaluate
from urbancanvas.plotting import plan_figure

st.set_page_config(page_title="UrbanCanvas | GENERATE", layout="wide")
st.title("GENERATE｜案の生成")
st.caption("Phase 1 MVP：条件に応じて、配置・形状の異なる複数案を自動生成します（ルールベース）。")

project = ui.get_project()

if st.button("現在の条件から案を生成", type="primary"):
    try:
        ui.set_options(generate_options(project))
    except ValueError as error:
        st.error(str(error))

options = ui.get_options()
if not options:
    st.info("「現在の条件から案を生成」を押すと、3つの案が作成されます。")
    st.stop()

st.markdown(f"設計コンセプト「**{project.concept}**」を重視した順に並べています。案は 3. CUSTOMIZE で編集できます。")

columns = st.columns(len(options))
for column, option in zip(columns, options):
    ev = evaluate(project, option)
    with column:
        st.plotly_chart(plan_figure(ev, title=option.name, height=380), width="stretch")
        st.markdown(f"**{option.strategy}**：{STRATEGY_DESCRIPTIONS.get(option.strategy, option.note)}")
        m = ev.metrics
        st.markdown(
            f"- 建築面積：{ui.format_value(m['building_area'], 'm²')}\n"
            f"- 延床面積：{ui.format_value(m['gfa'], 'm²')}\n"
            f"- 建ぺい率：{ui.format_value(m['coverage'], '%')}／容積率：{ui.format_value(m['far'], '%')}\n"
            f"- 緑地率：{ui.format_value(m['green_ratio'], '%')}\n"
            f"- 最高高さ：{ui.format_value(m['max_height'], 'm')}（{int(m['max_floors'])}階）"
        )
