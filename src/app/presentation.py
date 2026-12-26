"""Shared display controls and fixed-scale, labeled sales charts."""

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


def tr(zh: str, en: str) -> str:
    return en if st.session_state.get("english") else zh


def navigation() -> str:
    st.html(Path(__file__).with_name("dashboard.css"))
    with st.container(key="masthead"):
        brand, language = st.columns([5, 1], vertical_alignment="center")
        language.toggle("English", key="english")
        brand.title(tr("游戏销量分析平台", "Game Sales Analytics"))
    pages = {"四区销量预测": "Regional estimates", "多维销量探索": "Sales explorer", "情景试算": "Scenarios"}
    return st.radio(
        tr("功能", "Pages"),
        list(pages),
        format_func=pages.get if st.session_state.english else str,
        horizontal=True,
        key="dashboard_page",
        label_visibility="collapsed",
        width="stretch",
    )


def sales_chart(table: pd.DataFrame, category: str, measures: list[str], title: str, alt_text: str) -> None:
    """Use a shared zero baseline. Long lists scroll vertically without rescaling."""
    data = table.melt(id_vars=category, value_vars=measures, var_name="series", value_name="amount")
    grouped = len(measures) > 1
    percent = "%" in measures[0]
    number = ",.2f"
    data["label"] = data["amount"].map(
        lambda value: "—" if pd.isna(value) else format(value, number) + ("%" if percent else "")
    )
    maximum = data["amount"].max()
    upper = 100 if percent else (maximum if pd.notna(maximum) and maximum > 0 else 1)
    base = alt.Chart(data).encode(
        y=alt.Y(category, type="nominal", sort=None, title=None, axis=alt.Axis(labelLimit=138, labelPadding=10)),
        x=alt.X(
            "amount:Q",
            title=title,
            scale=alt.Scale(domain=[0, upper], nice=False, rangeMax=alt.ExprRef(expr="width - 70")),
            axis=alt.Axis(tickCount=5, format="~s"),
        ),
        tooltip=[
            alt.Tooltip(category, type="nominal"),
            alt.Tooltip("series:N", title=tr("指标", "Metric")),
            alt.Tooltip("label:N", title=tr("数值", "Value")),
        ],
    )
    if grouped:
        base = base.encode(yOffset=alt.YOffset("series:N", sort=measures))
    bars = base.mark_bar(cornerRadiusEnd=5, size=15 if grouped else 21, color="#6653d9")
    if grouped:
        bars = bars.encode(
            color=alt.Color(
                "series:N",
                title=None,
                scale=alt.Scale(domain=measures, range=["#6653d9", "#26b3a3"]),
                legend=alt.Legend(orient="top", symbolType="circle", labelLimit=215),
            )
        )
    labels = base.mark_text(align="left", dx=6, fontSize=12, fontWeight=600, color="#283354").encode(
        text="label:N"
    )
    height = max(210, len(table) * (76 if grouped else 44))
    chart = (
        (bars + labels)
        .properties(height=height, description=alt_text)
        .configure_view(stroke=None)
        .configure_axis(
            domain=False,
            ticks=False,
            labelColor="#465274",
            titleColor="#566284",
            labelFontSize=12,
            titlePadding=12,
            gridColor="#edf0f7",
        )
        .configure_legend(labelFontSize=12, labelColor="#394367")
        .configure(background="transparent")
    )
    with st.container(height=440 if height > 420 else "content", border=False):
        st.altair_chart(chart, width="stretch", theme=None)
