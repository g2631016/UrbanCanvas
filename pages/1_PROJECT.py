import streamlit as st

from urbancanvas import ui
from urbancanvas.models import PROGRAMS, SITE_SHAPES, Project
from urbancanvas.plotting import site_figure

st.set_page_config(page_title="UrbanCanvas | PROJECT", layout="wide")
st.title("PROJECT｜敷地・条件設定")
st.caption("Phase 1 MVP：敷地条件・用途・規模・設計コンセプトを入力します。入力内容はすべてのページで共有されます。")

prev = ui.get_project()


def _index(options, value):
    return list(options).index(value) if value in options else 0


col_a, col_b, col_c = st.columns(3)
with col_a:
    st.subheader("用途・コンセプト")
    program = st.selectbox("用途", list(PROGRAMS), index=_index(PROGRAMS, prev.program))
    concept_text, concept_choice = ui.concept_input(prev.concept_text, prev.concept_choice)

with col_b:
    st.subheader("敷地")
    site_area = st.number_input("敷地面積 (m²)", min_value=50.0, max_value=50000.0, value=float(prev.site_area), step=10.0)
    site_shape = st.selectbox("敷地形状", list(SITE_SHAPES), index=_index(SITE_SHAPES, prev.site_shape))
    aspect_ratio = st.slider("奥行き ÷ 間口（形状比）", min_value=0.5, max_value=3.0, value=float(prev.aspect_ratio), step=0.1)
    road_width = st.number_input("道路幅員 (m)（敷地の南側）", min_value=1.0, max_value=30.0, value=float(prev.road_width), step=0.5)
    setback_road = st.number_input("道路後退 (m)", min_value=0.0, max_value=10.0, value=float(prev.setback_road), step=0.5)
    setback_side = st.number_input("隣地後退 (m)", min_value=0.0, max_value=10.0, value=float(prev.setback_side), step=0.5)
    neighbor_height = st.number_input("周辺建物の想定高さ (m)", min_value=3.0, max_value=60.0, value=float(prev.neighbor_height), step=1.0)

with col_c:
    st.subheader("規模")
    max_floors = st.number_input("階数上限（階）", min_value=1, max_value=20, value=int(prev.max_floors), step=1)
    height_limit = st.number_input("高さ上限 (m)", min_value=3.0, max_value=80.0, value=float(prev.height_limit), step=0.5)
    max_coverage = st.slider("建ぺい率の上限 (%)", min_value=10, max_value=90, value=int(round(prev.max_coverage * 100)), step=5) / 100
    target_far = st.slider("目標容積率 (%)", min_value=50, max_value=1000, value=int(round(prev.target_far * 100)), step=10) / 100

project = Project(
    program=program,
    concept_text=concept_text,
    concept_choice=concept_choice,
    site_area=site_area,
    aspect_ratio=aspect_ratio,
    site_shape=site_shape,
    road_width=road_width,
    setback_road=setback_road,
    setback_side=setback_side,
    neighbor_height=neighbor_height,
    max_floors=int(max_floors),
    height_limit=height_limit,
    max_coverage=max_coverage,
    target_far=target_far,
)
ui.set_project(project)

st.divider()
left, right = st.columns([1, 1])
with left:
    st.plotly_chart(site_figure(project), width="stretch")
with right:
    st.subheader("導出される条件")
    st.markdown(
        f"- 階高（用途）：**{project.floor_height:.1f} m**\n"
        f"- 実効階数：**{project.effective_floors} 階**（階数上限と高さ上限から算出）\n"
        f"- 建ぺい率上限：**{project.max_coverage * 100:.0f}%**　目標容積率：**{project.target_far * 100:.0f}%**\n"
        f"- 目標延床面積の目安：**{project.target_far * project.site_area:,.0f} m²**"
    )
    if project.effective_floors * project.floor_height > project.height_limit:
        st.warning("高さ上限が階高より小さいため、1階のみ（高さ上限を超える）として扱います。")
    st.info("条件を変えると、2〜5 のページの案も自動で作り直されます。")
    st.caption("※ 本アプリの評価は概念的・簡易的なものです。建築基準法への適合判定ではありません。")
