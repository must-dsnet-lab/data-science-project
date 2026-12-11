"""Local dashboard for estimated cumulative sales by region."""

from decimal import Decimal, InvalidOperation

import numpy as np
import pandas as pd
import streamlit as st

from evaluate_ps4_holdout import OUTPUT as R13_REPORT
from evaluate_ps4_holdout import R09_REPORT, R12_REPORT
from platform_prediction import PS4Predictor, load_ps4_predictor
from sample_data import INPUT_DIR, TRAIN_YEARS
from split_model_data import REGION_TARGETS, TEST_YEARS

REGION_NAMES = dict(zip(REGION_TARGETS, ("北美", "日本", "PAL", "Other"), strict=True))
RIDGE_COLOR = "#10675d"
BASELINE_COLOR = "#9bb0a9"


def source_signature() -> tuple[tuple[int, int], ...]:
    files = (INPUT_DIR / "games_main.csv", INPUT_DIR / "dataset_manifest.json", R09_REPORT, R12_REPORT, R13_REPORT)
    stats = [path.stat() for path in files]
    return tuple((record.st_size, record.st_mtime_ns) for record in stats)


@st.cache_resource(show_spinner="正在载入预测模型…")
def cached_predictor(signature: tuple[tuple[int, int], ...]) -> PS4Predictor:
    # Streamlit keys the fitted resource by the input-file revision.
    return load_ps4_predictor()


def in_ten_thousands(value: str) -> float:
    return float(Decimal(value) * 100)


def show_results(result: dict) -> pd.DataFrame:
    release = result["input"]
    st.subheader("四区销量估计")
    st.caption(f"{release['release_year']} 年 · PS4 · {release['genre']}")
    if release["publisher"] or release["developer"]:
        st.text(f"发行商 {release['publisher'] or '未填写'} · 开发商 {release['developer'] or '未填写'}")

    leaders = [REGION_NAMES[region] for region in result["ridge"]["leading_regions"]]
    if len(leaders) == 1:
        st.info(f"岭回归估计领先地区为 {leaders[0]}。")
    else:
        st.info(f"岭回归估计 {'、'.join(leaders)} 并列领先，按 1 万份精度比较。")

    ranked = result["ridge"]["sales_million"]
    medians = result["median_baseline"]["sales_million"]
    rows = []
    for region in REGION_TARGETS:
        evidence = result["ps4_holdout_evidence"][region]
        rows.append({
            "地区": REGION_NAMES[region],
            "岭回归": in_ten_thousands(ranked[region]),
            "中位数基线": in_ten_thousands(medians[region]),
            "留出样本": evidence["records"],
            "岭回归 MAE": in_ten_thousands(evidence["ridge_mae_million"]),
            "中位数基线 MAE": in_ten_thousands(evidence["median_mae_million"]),
        })
    table = pd.DataFrame(rows)
    st.bar_chart(table, x="地区", y=["岭回归", "中位数基线"], x_label="", y_label="累计销量（万份）",
                 color=[RIDGE_COLOR, BASELINE_COLOR], horizontal=True, stack=False, sort=False,
                 height=290, alt="北美、日本、PAL 和 Other 的岭回归与中位数销量估计")
    return table


def show_prediction() -> None:
    st.caption(f"PS4 历史累计销量 · 训练 {TRAIN_YEARS[0]}–{TRAIN_YEARS[1]} 年 · 留出评估 {TEST_YEARS[0]}–{TEST_YEARS[1]} 年")

    try:
        signature = source_signature()
        predictor = cached_predictor(signature)
    except FileNotFoundError:
        st.error("缺少项目数据或评估报告。请在仓库根目录确认 R09、R12、R13 报告，并运行 `python prepare_samples.py` 生成主样本。")
        return
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        st.error(f"模型载入失败。{error}")
        return

    same_data = st.session_state.get("prediction_signature") == signature
    previous = st.session_state["prediction_result"]["input"] if same_data else {}
    form_column, results_column = st.columns([1, 2], gap="large")
    with form_column, st.form("prediction"):
        st.subheader("发行条件")
        st.selectbox("平台", ["PS4"], disabled=True)
        years = list(range(TEST_YEARS[0], TEST_YEARS[1] + 1))
        year = st.selectbox("发行年份", years, index=years.index(int(previous.get("release_year", years[1]))), key="prediction_year")
        default_genre = previous.get("genre", "Action")
        genre_index = predictor.genres.index(default_genre) if default_genre in predictor.genres else 0
        genre = st.selectbox("游戏类型", predictor.genres, index=genre_index, key="prediction_genre")
        publisher = st.text_input("发行商（选填）", value=previous.get("publisher", ""), key="prediction_publisher")
        developer = st.text_input("开发商（选填）", value=previous.get("developer", ""), key="prediction_developer")
        submitted = st.form_submit_button("估计四区销量", type="primary", width="stretch")

    if submitted or not same_data:
        st.session_state["prediction_result"] = predictor.predict(year, genre, publisher=publisher, developer=developer)
        st.session_state["prediction_signature"] = signature
    with results_column:
        table = show_results(st.session_state["prediction_result"])

    st.subheader("预测明细与留出误差")
    st.caption("销量与 MAE 均以万份计。MAE 越低，历史留出记录上的平均绝对误差越小。")
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        name: st.column_config.NumberColumn(format="%.2f")
        for name in ("岭回归", "中位数基线", "岭回归 MAE", "中位数基线 MAE")
    })


def main() -> None:
    st.set_page_config(page_title="游戏销量分析平台", layout="wide")
    st.title("游戏销量分析平台")
    page = st.radio("功能", ["四区销量预测", "多维销量探索"], horizontal=True,
                    key="dashboard_page", label_visibility="collapsed")
    if page == "四区销量预测":
        show_prediction()
    else:
        from dashboard_exploration import show_exploration

        show_exploration()


if __name__ == "__main__":
    main()
