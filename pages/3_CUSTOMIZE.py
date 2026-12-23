import streamlit as st

from urbancanvas import ui
from urbancanvas.metrics import evaluate
from urbancanvas.models import DesignOption, MATERIALS, VOID_TYPES
from urbancanvas.plotting import plan_figure

st.set_page_config(page_title="UrbanCanvas | CUSTOMIZE", layout="wide")
st.title("CUSTOMIZE｜編集")
st.caption("Phase 2：建物の幅・奥行き・高さ、配置、中庭・吹き抜け・テラス、開口・外壁、緑地を編集し、編集前後を比較します。")

project = ui.get_project()
options = ui.ensure_options(project)
if not options:
    st.stop()
names = [o.name for o in options]
base = options[st.selectbox("編集する案", range(len(options)), format_func=lambda i: names[i])]

st.subheader("ボリューム（建物）")
st.caption("cx, cy は敷地南西隅を原点とした中心座標 (m)。道路は y=0 の南側。高さは階数×用途の階高で決まります。")
volume_df = st.data_editor(
    ui.volumes_frame(base.volumes),
    num_rows="dynamic",
    key=f"volumes-{base.id}",
    width="stretch",
    column_config={
        "name": st.column_config.TextColumn("名称"),
        "cx": st.column_config.NumberColumn("中心 x (m)", step=0.5),
        "cy": st.column_config.NumberColumn("中心 y (m)", step=0.5),
        "width": st.column_config.NumberColumn("幅 (m)", min_value=1.0, step=0.5),
        "depth": st.column_config.NumberColumn("奥行き (m)", min_value=1.0, step=0.5),
        "floors": st.column_config.NumberColumn("階数", min_value=1, max_value=30, step=1),
        "rotation": st.column_config.NumberColumn("回転 (°)", min_value=-180.0, max_value=180.0, step=5.0),
        "void_type": st.column_config.SelectboxColumn("空洞", options=list(VOID_TYPES)),
        "void_ratio": st.column_config.NumberColumn("空洞の大きさ (0–0.8)", min_value=0.0, max_value=0.8, step=0.05),
        "terrace_ratio": st.column_config.NumberColumn("テラス比率 (0–0.5)", min_value=0.0, max_value=0.5, step=0.05),
        "window_ratio": st.column_config.NumberColumn("開口率 (0–1)", min_value=0.0, max_value=1.0, step=0.05),
        "material": st.column_config.SelectboxColumn("外壁素材", options=list(MATERIALS)),
        "color": st.column_config.TextColumn("外壁色 (#RRGGBB)"),
    },
)

st.subheader("緑地・オープンスペース")
green_df = st.data_editor(
    ui.greens_frame(base.greens),
    num_rows="dynamic",
    key=f"greens-{base.id}",
    width="stretch",
    column_config={
        "name": st.column_config.TextColumn("名称"),
        "x": st.column_config.NumberColumn("左下 x (m)", step=0.5),
        "y": st.column_config.NumberColumn("左下 y (m)", step=0.5),
        "width": st.column_config.NumberColumn("幅 (m)", min_value=0.5, step=0.5),
        "height": st.column_config.NumberColumn("奥行き (m)", min_value=0.5, step=0.5),
    },
)

edited = DesignOption(
    name=f"{base.name}（編集）",
    strategy=base.strategy,
    volumes=ui.volumes_from_frame(volume_df),
    greens=ui.greens_from_frame(green_df),
    note="編集案",
)
if not edited.volumes:
    st.warning("ボリュームが1つもありません。少なくとも1棟を残してください。")
    st.stop()

before = evaluate(project, base)
after = evaluate(project, edited)
inside = after.metrics["within_site"] >= 0.5
if not inside:
    st.error("建物が敷地の外にはみ出しています。敷地内に収めてから保存してください。")

st.subheader("編集前後の比較")
left, right = st.columns(2)
with left:
    st.plotly_chart(plan_figure(before, title="編集前", height=420), width="stretch")
with right:
    st.plotly_chart(plan_figure(after, title="編集後", height=420), width="stretch")

keys = ["building_area", "gfa", "coverage", "far", "green_ratio", "open_ratio", "max_height", "shadow_neighbor_ratio", "daylight_ratio", "outside_buildable"]
st.dataframe(ui.comparison_frame(before, after, keys), width="stretch", hide_index=True)

if st.button("編集後の案を保存（比較候補に追加）", type="primary", disabled=not inside):
    ui.set_options(options + [edited])
    st.success(f"「{edited.name}」を保存しました。5. COMPARE で比較できます。")
