import streamlit as st

from urbancanvas import ui
from urbancanvas.generator import STRATEGY_DESCRIPTIONS
from urbancanvas.metrics import evaluate
from urbancanvas.plotting import plan_figure
from urbancanvas.rectangle import RECT_SHAPES, generate_rectangle_options

st.set_page_config(page_title="UrbanCanvas | GENERATE", layout="wide")
st.title("GENERATE｜案の生成")
st.caption("条件から3つの配置案を作り、面積比と縦横比を指定して中央配置の矩形案も追加できます。")

project = ui.get_project()

force = st.button("条件を反映して案を再生成", type="primary")
st.button("案をリセット", on_click=ui.reset_designs)
ui.ensure_options(project, force=force)

with st.expander("矩形案を追加（面積比・縦横比を指定）", expanded=False):
    coverage = st.slider("面積比（建築面積÷敷地面積）", min_value=5, max_value=80, value=35, step=5) / 100
    shapes = st.multiselect("縦横比", list(RECT_SHAPES), default=list(RECT_SHAPES))
    if st.button("矩形案を追加"):
        if not shapes:
            st.warning("縦横比を1つ以上選んでください。")
        else:
            current = ui.get_options()
            try:
                added = generate_rectangle_options(project, coverage, shapes, label_offset=len(current))
                ui.set_options(current + added)
            except ValueError as error:
                st.error(str(error))

options = ui.get_options()
if not options:
    st.info("まだ案はありません。「条件を反映して案を再生成」か、下の「矩形案を追加」で案を作成してください。")
    st.stop()

st.markdown(f"設計コンセプト「**{project.concept}**」を重視した順に並べています。案は 4. CUSTOMIZE で編集できます。")

for start in range(0, len(options), 3):
    row = options[start : start + 3]
    for column, option in zip(st.columns(3), row):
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
                f"- 敷地内に収まるか：{ui.format_value(m['within_site'], '判定')}\n"
                f"- 最高高さ：{ui.format_value(m['max_height'], 'm')}（{int(m['max_floors'])}階）"
            )
