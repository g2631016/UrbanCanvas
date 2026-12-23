from dataclasses import replace

import streamlit as st

from urbancanvas import ui
from urbancanvas.freeform import SHAPE_L, SHAPE_RECT, Building, Courtyard, building_height, freeform_option, validate
from urbancanvas.metrics import evaluate
from urbancanvas.plotting import plan_figure
from urbancanvas.site import build_site

st.set_page_config(page_title="UrbanCanvas | DESIGN", layout="wide")
st.title("DESIGN｜自由設計")
st.caption("何もない敷地に、建物ボリュームを自由に配置します。座標は敷地南西隅が原点、道路は南側（y=0）です。")

project = ui.get_project()
site = build_site(project)
minx, miny, maxx, maxy = site.bounds
ui.free_state()


def _bump_version() -> None:
    st.session_state["free_version"] += 1


def add_building() -> None:
    buildings = ui.get_free_buildings()
    new = Building(f"建物{len(buildings) + 1}", minx + 1.0, miny + 1.0, 8.0, 8.0, 2)
    ui.set_free_buildings(buildings + [new])
    _bump_version()


def duplicate_building() -> None:
    buildings = ui.get_free_buildings()
    index = st.session_state.get("free_pick")
    if index is None or index >= len(buildings):
        return
    source = buildings[index]
    copy = replace(source, name=f"{source.name}（複製）", x=source.x + source.width + 1.0)
    ui.set_free_buildings(buildings + [copy])
    _bump_version()


def delete_building() -> None:
    buildings = ui.get_free_buildings()
    index = st.session_state.get("free_pick")
    if index is None or index >= len(buildings):
        return
    ui.set_free_buildings(buildings[:index] + buildings[index + 1 :])
    _bump_version()


left, right = st.columns([1, 1])

with left:
    st.subheader("建物")
    buildings = ui.get_free_buildings()
    if buildings:
        st.selectbox(
            "複製・削除する建物",
            options=list(range(len(buildings))),
            format_func=lambda i: buildings[i].name,
            key="free_pick",
        )
    c1, c2, c3 = st.columns(3)
    c1.button("建物を追加", on_click=add_building, width="stretch")
    c2.button("選択した建物を複製", on_click=duplicate_building, width="stretch", disabled=not buildings)
    c3.button("選択した建物を削除", on_click=delete_building, width="stretch", disabled=not buildings)

    edited = st.data_editor(
        ui.buildings_frame(buildings),
        num_rows="dynamic",
        key=f"free_editor_{st.session_state['free_version']}",
        width="stretch",
        hide_index=True,
        column_config={
            "name": st.column_config.TextColumn("名称"),
            "shape": st.column_config.SelectboxColumn("形状", options=[SHAPE_RECT, SHAPE_L]),
            "x": st.column_config.NumberColumn("左下 x (m)", step=0.5),
            "y": st.column_config.NumberColumn("左下 y (m)", step=0.5),
            "width": st.column_config.NumberColumn("幅 (m)", min_value=0.5, step=0.5),
            "depth": st.column_config.NumberColumn("奥行き (m)", min_value=0.5, step=0.5),
            "arm_width": st.column_config.NumberColumn("L字の翼 幅 (m)", min_value=0.0, step=0.5),
            "arm_depth": st.column_config.NumberColumn("L字の翼 奥行き (m)", min_value=0.0, step=0.5),
            "floors": st.column_config.NumberColumn("階数", min_value=1, max_value=30, step=1),
            "rotation": st.column_config.SelectboxColumn("向き", options=["0°", "90°"]),
        },
    )
    buildings = ui.buildings_from_frame(edited)
    ui.set_free_buildings(buildings)

    st.subheader("中庭（敷地内の空地）")
    has_yard = st.checkbox("中庭を設定する", value=ui.get_free_courtyard() is not None)
    courtyard = None
    if has_yard:
        current = ui.get_free_courtyard() or Courtyard(
            minx + (maxx - minx) * 0.35, miny + (maxy - miny) * 0.35, 6.0, 6.0
        )
        cx1, cx2 = st.columns(2)
        cy1, cy2 = st.columns(2)
        yard_x = cx1.number_input("中庭 左下 x (m)", value=float(current.x), step=0.5)
        yard_y = cx2.number_input("中庭 左下 y (m)", value=float(current.y), step=0.5)
        yard_w = cy1.number_input("中庭 幅 (m)", min_value=0.5, value=float(current.width), step=0.5)
        yard_h = cy2.number_input("中庭 奥行き (m)", min_value=0.5, value=float(current.height), step=0.5)
        courtyard = Courtyard(yard_x, yard_y, yard_w, yard_h)
    ui.set_free_courtyard(courtyard)

errors = validate(site, buildings, courtyard)

with right:
    st.subheader("配置図")
    if not buildings:
        st.info("建物を追加すると、ここに配置図と指標が表示されます。")
    else:
        for error in errors:
            st.error(error)
        option = freeform_option(buildings, courtyard, name="自由設計案")
        ev = evaluate(project, option)
        st.plotly_chart(plan_figure(ev, title="自由設計", height=520, annotate=True), width="stretch")
        st.caption("色：建物ごとの色、緑：中庭（緑化として算入）。階数・高さは図中に表示します。")
        st.markdown(
            "\n".join(
                f"- **{b.name}**：{b.floors}階・高さ {building_height(b, project.floor_height):.1f} m"
                for b in buildings
            )
        )

        m = ev.metrics
        cards = st.columns(4)
        cards[0].metric("建築面積", ui.format_value(m["building_area"], "m²"))
        cards[1].metric("延床面積", ui.format_value(m["gfa"], "m²"))
        cards[2].metric("建ぺい率", ui.format_value(m["coverage"], "%"))
        cards[3].metric("緑地率", ui.format_value(m["green_ratio"], "%"))
        cards = st.columns(2)
        cards[0].metric("敷地内に収まるか", ui.format_value(m["within_site"], "判定"))
        cards[1].metric("敷地境界までの最小余白", ui.format_value(m["min_margin"], "m"))

        if st.button(
            "この案を比較候補に保存",
            type="primary",
            disabled=bool(errors),
        ):
            saved = replace(option, name=f"自由設計案{len(ui.get_options()) + 1}")
            ui.set_options(ui.get_options() + [saved])
            st.success("保存しました。5. EVALUATE・6. COMPARE で評価・比較できます。")

        with st.expander("指標一覧"):
            st.dataframe(ui.metrics_frame([ev]), width="stretch", hide_index=True)
