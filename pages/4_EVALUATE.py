import streamlit as st

from urbancanvas import ui
from urbancanvas.metrics import SHADOW_HOURS, commentary, evaluate
from urbancanvas.plotting import daylight_figure, plan_figure

st.set_page_config(page_title="UrbanCanvas | EVALUATE", layout="wide")
st.title("EVALUATE｜評価・分析")
st.caption("Phase 3：面積・占有率・緑地率・周辺との関係・簡易採光と日影を確認します。")
ui.show_disclaimer()

options = ui.get_options()
if not options:
    st.info("先に 2. GENERATE で案を生成してください。")
    st.stop()

project = ui.get_project()
names = [o.name for o in options]
option = options[st.selectbox("評価する案", range(len(options)), format_func=lambda i: names[i])]
ev = evaluate(project, option)
m = ev.metrics

st.subheader("主要指標")
cards = st.columns(4)
cards[0].metric("建築面積", ui.format_value(m["building_area"], "m²"))
cards[1].metric("延床面積", ui.format_value(m["gfa"], "m²"))
cards[2].metric("建ぺい率", ui.format_value(m["coverage"], "%"))
cards[3].metric("容積率", ui.format_value(m["far"], "%"))
cards = st.columns(4)
cards[0].metric("緑地率", ui.format_value(m["green_ratio"], "%"))
cards[1].metric("オープンスペース率", ui.format_value(m["open_ratio"], "%"))
cards[2].metric("最高高さ", ui.format_value(m["max_height"], "m"))
cards[3].metric("簡易採光の良好率", ui.format_value(m["daylight_ratio"], "%"))

left, right = st.columns([3, 2])
with left:
    hour = st.select_slider("日影を表示する時刻（冬至日）", options=list(SHADOW_HOURS), value=12, format_func=lambda h: f"{h}:00")
    st.plotly_chart(plan_figure(ev, title=f"配置図と {hour}:00 の日影", shadow_hour=hour, height=500), width="stretch")
with right:
    st.plotly_chart(daylight_figure(ev, height=500), width="stretch")

st.subheader("指標一覧")
st.dataframe(ui.metrics_frame([ev]), width="stretch", hide_index=True)

pros, cons = commentary(m)
col_pro, col_con = st.columns(2)
with col_pro:
    st.markdown("**メリット（指標からの機械的な記述）**")
    st.markdown("\n".join(f"- {p}" for p in pros) or "- 特記事項なし")
with col_con:
    st.markdown("**デメリット・留意点**")
    st.markdown("\n".join(f"- {c}" for c in cons) or "- 特記事項なし")

with st.expander("計算の前提・簡略化"):
    st.markdown(
        "- 日影：冬至日（太陽赤緯 −23.44°）、緯度 35.7° を仮定。建物は高さ（階数×階高）で伸ばした凸包として近似。\n"
        "- 採光：敷地内 5m 格子点で、建物・周辺建物への見上げ角が 45° 以下かを判定する簡易指標。\n"
        "- 延床面積：中庭・吹き抜けは延床面積から除外。最上階テラスは床面積から差し引く。\n"
        "- 緑地：指定の緑地と中庭（緑化されるものとして算入）。建物と重なる部分は除く。\n"
        "- 周辺建物：敷地外に格子状に配置した想定値（実際の周辺データではありません）。"
    )
