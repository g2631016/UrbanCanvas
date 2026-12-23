import streamlit as st

from urbancanvas import ui

st.set_page_config(page_title="UrbanCanvas", layout="wide")

st.title("UrbanCanvas")
st.subheader("Explore. Design. Evaluate. 建築設計の可能性を、データとテクノロジーで広げる。")
st.markdown(
    """
UrbanCanvas は、敷地条件や用途、設計者の希望をもとに複数の建築デザイン案を生成し、
自由に編集しながら、建物と周辺環境との関係をデータとして可視化・分析するツールです。
単一の数値的な最適解を出すのではなく、人間の創造性や設計の選択肢を広げることを目指します。

| ページ | 内容 | フェーズ |
|---|---|---|
| 1. PROJECT | 敷地・条件設定（用途、敷地、道路、周辺、規模、コンセプト） | Phase 1 |
| 2. GENERATE | 中庭型・複数ボリューム型・開放的配置の案を自動生成 | Phase 1 |
| 3. CUSTOMIZE | 形状・配置・高さ・中庭・テラス・開口・緑地の編集と編集前後比較 | Phase 2 |
| 4. EVALUATE | 面積・占有率・緑地率・周辺関係・簡易採光と日影 | Phase 3 |
| 5. COMPARE | 複数案の並列比較（評価軸ごとに表示、総合スコアなし） | Phase 3 |

左のサイドバーから 1. PROJECT のページを開いて、条件の入力から始めてください。
"""
)
ui.show_disclaimer()
