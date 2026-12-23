import streamlit as st

from urbancanvas import ui
from urbancanvas.metrics import AXIS_DEFINITIONS, axis_scores, commentary, evaluate
from urbancanvas.plotting import plan_figure, radar_figure

st.set_page_config(page_title="UrbanCanvas | COMPARE", layout="wide")
st.title("COMPARE｜比較")
st.caption("Phase 3：複数案を並べ、評価軸ごとに比較します。単一の総合スコアで優劣は決めません。")
ui.show_disclaimer()

project = ui.get_project()
options = ui.ensure_options(project)
if len(options) < 1:
    st.stop()
names = [o.name for o in options]
selected_names = st.multiselect("比較する案", names, default=names[:3])
axes = st.multiselect("重視する評価軸（レーダーチャートに表示）", list(AXIS_DEFINITIONS), default=list(AXIS_DEFINITIONS))

selected = [o for o in options if o.name in selected_names]
if not selected:
    st.info("比較する案を1つ以上選んでください。")
    st.stop()

evals = [evaluate(project, o) for o in selected]

st.subheader("配置の比較")
for column, ev in zip(st.columns(len(evals)), evals):
    with column:
        st.plotly_chart(plan_figure(ev, title=ev.option.name, height=360), width="stretch")

st.subheader("数値の比較")
st.dataframe(ui.metrics_frame(evals), width="stretch", hide_index=True)
st.download_button(
    "比較データを JSON で書き出す",
    data=ui.options_to_json(project, evals),
    file_name="urbancanvas_compare.json",
    mime="application/json",
)

st.subheader("評価軸ごとの比較")
if not axes:
    st.info("評価軸を1つ以上選ぶと、レーダーチャートを表示します。")
else:
    series = {ev.option.name: [axis_scores(ev.metrics)[a] for a in axes] for ev in evals}
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(radar_figure(axes, series), width="stretch")
    with right:
        st.markdown("**評価軸の定義（0〜1で正規化）**")
        st.markdown("\n".join(f"- **{a}**：{AXIS_DEFINITIONS[a][0]}" for a in axes))

st.subheader("各案のメリット・デメリット")
for column, ev in zip(st.columns(len(evals)), evals):
    pros, cons = commentary(ev.metrics)
    with column:
        st.markdown(f"**{ev.option.name}**")
        st.markdown("メリット\n" + ("\n".join(f"- {p}" for p in pros) or "- 特記事項なし"))
        st.markdown("デメリット・留意点\n" + ("\n".join(f"- {c}" for c in cons) or "- 特記事項なし"))
