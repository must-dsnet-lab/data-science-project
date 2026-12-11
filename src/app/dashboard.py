"""Local dashboard for estimated cumulative sales by region."""

from datetime import date
from decimal import Decimal, InvalidOperation

import numpy as np
import pandas as pd
import streamlit as st

from src.modeling.evaluate_ps4_holdout import OUTPUT as R13_REPORT
from src.modeling.evaluate_ps4_holdout import R09_REPORT, R12_REPORT
from src.modeling.platform_prediction import HISTORICAL_REPORT, PLATFORM_REPORT, HistoricalPredictor, load_historical_predictor, platform_label
from src.data.sample_data import INPUT_DIR
from src.modeling.scenario_prediction import ScenarioPredictor, load_scenario_predictor
from src.modeling.split_model_data import REGION_TARGETS

REGION_NAMES = dict(zip(REGION_TARGETS, ("北美", "日本", "PAL", "Other"), strict=True))
DEFAULT_RELEASE_YEAR = 2017
RIDGE_COLOR = "#10675d"
BASELINE_COLOR = "#9bb0a9"


def source_signature() -> tuple[tuple[int, int], ...]:
    files = (
        INPUT_DIR / "games_main.csv", INPUT_DIR / "dataset_manifest.json",
        R09_REPORT, R12_REPORT, R13_REPORT, PLATFORM_REPORT, HISTORICAL_REPORT,
    )
    stats = [path.stat() for path in files]
    return tuple((record.st_size, record.st_mtime_ns) for record in stats)


@st.cache_resource(show_spinner="正在载入预测模型…")
def cached_predictor(signature: tuple[tuple[int, int], ...]) -> HistoricalPredictor:
    # Streamlit keys the fitted resource by the input-file revision.
    return load_historical_predictor()


@st.cache_resource(show_spinner="正在载入历史参照…")
def cached_scenario_predictor(historical_signature: tuple[tuple[int, int], ...],
                              audit_revision: tuple[int, int]) -> ScenarioPredictor:
    return load_scenario_predictor(cached_predictor(historical_signature))


def in_ten_thousands(value: str) -> float:
    return float(Decimal(value) * 100)


def show_results(result: dict) -> pd.DataFrame:
    release = result["input"]
    st.subheader("四区销量估计")
    st.caption(f"{release['release_year']} 年 · {platform_label(release['console_key'])} · {release['genre']}")
    train_start, train_end = result["training_release_years_inclusive"]
    holdout_start, holdout_end = result["evaluated_release_years_inclusive"]
    st.caption(f"历史累计销量 · 训练 {train_start}–{train_end} 年 · 留出评估 {holdout_start}–{holdout_end} 年")
    if release["publisher"] or release["developer"]:
        st.text(f"发行商 {release['publisher'] or '未填写'} · 开发商 {release['developer'] or '未填写'}")

    leaders = [REGION_NAMES[region] for region in result["ridge"]["leading_regions"]]
    if len(leaders) == 1:
        st.info(f"岭回归估计领先地区为 {leaders[0]}。")
    else:
        st.info(f"岭回归估计 {'、'.join(leaders)} 并列领先，按 1 万份精度比较。")

    ranked = result["ridge"]["sales_million"]
    medians = result["median_baseline"]["sales_million"]
    holdout = result["ps4_holdout_evidence"] if release["console_key"] == "ps4" else result["platform_holdout_evidence"]
    rows = []
    for region in REGION_TARGETS:
        evidence = holdout[region]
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


def organization_select(label: str, options: tuple[str, ...], key: str, previous: str) -> str:
    if key not in st.session_state and previous:
        st.session_state[key] = previous
    return st.selectbox(label, options, index=None, key=key, accept_new_options=True,
                        placeholder="搜索历史名称，或输入后按 Enter") or ""


def show_prediction() -> None:
    try:
        signature = source_signature()
        predictor = cached_predictor(signature)
    except FileNotFoundError:
        st.error("缺少主样本或评估报告。请运行 `python prepare_samples.py` 生成主样本，并确认 R09、R12、R13、R19、R20 报告。")
        return
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        st.error(f"模型载入失败。{error}")
        return

    same_data = st.session_state.get("prediction_signature") == signature
    previous = st.session_state["prediction_result"]["input"] if same_data else {}
    form_column, results_column = st.columns([1, 2], gap="large")
    with form_column:
        st.subheader("发行条件")
        default_platform = previous.get("console_key", predictor.platforms[0])
        platform = st.selectbox("平台", predictor.platforms, index=predictor.platforms.index(default_platform),
                                format_func=platform_label, key="prediction_platform", required=True)
        years = predictor.years_for(platform)
        default_year = int(previous.get("release_year", DEFAULT_RELEASE_YEAR))
        if default_year not in years:
            default_year = DEFAULT_RELEASE_YEAR if DEFAULT_RELEASE_YEAR in years else years[-1]
        year = st.selectbox("发行年份", years, index=years.index(default_year), key="prediction_year", required=True)
        genres = predictor.genres_for(platform, year)
        with st.form("prediction", enter_to_submit=False, border=False):
            default_genre = previous.get("genre", "Action")
            genre_index = genres.index(default_genre) if default_genre in genres else 0
            genre = st.selectbox("游戏类型", genres, index=genre_index, key="prediction_genre", required=True)
            publisher = organization_select("发行商（选填）", predictor.publishers, "prediction_publisher", previous.get("publisher", ""))
            developer = organization_select("开发商（选填）", predictor.developers, "prediction_developer", previous.get("developer", ""))
            submitted = st.form_submit_button("估计四区销量", type="primary", width="stretch")

    if submitted or not same_data:
        st.session_state["prediction_result"] = predictor.predict(year, genre, platform=platform, publisher=publisher, developer=developer)
        st.session_state["prediction_signature"] = signature
    with results_column:
        table = show_results(st.session_state["prediction_result"])

    st.subheader("预测明细与留出误差")
    st.caption("销量与 MAE 均以万份计。MAE 越低，历史留出记录上的平均绝对误差越小。")
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        name: st.column_config.NumberColumn(format="%.2f")
        for name in ("岭回归", "中位数基线", "岭回归 MAE", "中位数基线 MAE")
    })


def show_scenario_result(predictor: ScenarioPredictor, result: dict) -> None:
    release = result["input"]
    target = predictor.platform_label(release["console_key"])
    st.subheader("试算结果")
    st.caption(f"发行条件 · {target} · {release['release_year']} 年 · {release['genre']}")
    if release["publisher"] or release["developer"]:
        st.text(f"发行商 {release['publisher'] or '未填写'} · 开发商 {release['developer'] or '未填写'}")

    reference = result["reference"]
    if reference is None or reference["console_key"] != release["console_key"]:
        counts = result["platform_sales_coverage"]
        coverage = " · ".join(f"{REGION_NAMES[region]} {counts[region]:,} 条" for region in REGION_TARGETS)
        st.caption(f"{target} 在数据集中的有效销量记录 · {coverage}")
    if reference is None:
        st.warning("数据不足。该平台缺少可用于四区试算的历史参照。可手动选择一个历史对照平台。")
        return

    comparison = predictor.platform_label(reference["console_key"])
    train_start, train_end = reference["training_release_years_inclusive"]
    window_start, window_end = reference["evaluated_release_years_inclusive"]
    st.caption(f"历史参照 · {comparison} · {reference['release_year']} 年 · 发行窗口 {window_start}–{window_end} 年")
    st.caption(f"计划年份用于选择历史参照。销量按参照年份的条件估计，训练发行年份为 {train_start}–{train_end} 年。")
    if reference["console_key"] != release["console_key"]:
        st.info(f"你选择了 {comparison} 作对照。下方是该对照平台的四区参考销量。")

    sales = result["ridge"]["sales_million"]
    value = "参考销量（万份）"
    table = pd.DataFrame([{"地区": REGION_NAMES[region], value: in_ten_thousands(sales[region])}
                          for region in REGION_TARGETS])
    st.bar_chart(table, x="地区", y=value, x_label="", color=RIDGE_COLOR,
                 horizontal=True, sort=False, height=240, alt="四个地区的历史参照销量")
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={value: st.column_config.NumberColumn(format="%.2f")})


def clear_scenario_reference() -> None:
    st.session_state.pop("scenario_reference_platform", None)


def show_scenario() -> None:
    st.warning("未验证情景。试算使用历史销量参照，结果用于比较发行假设。")
    try:
        historical_signature = source_signature()
        audited = (INPUT_DIR / "games_audited.csv").stat()
        audit_revision = (audited.st_size, audited.st_mtime_ns)
        predictor = cached_scenario_predictor(historical_signature, audit_revision)
    except FileNotFoundError:
        st.error("缺少审查后的样本或历史评估报告。请先按 README 从 Raw 重建数据。")
        return
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        st.error(f"情景试算载入失败。{error}")
        return

    signature = (historical_signature, audit_revision)
    same_data = st.session_state.get("scenario_signature") == signature
    previous = st.session_state["scenario_result"] if same_data else {}
    previous_input = previous.get("input", {})
    historical = predictor.historical

    def option_label(key: str) -> str:
        coverage = "有历史参照" if key in historical.platforms else "缺少自身参照"
        return f"{predictor.platform_label(key)} · {coverage}"

    form_column, results_column = st.columns([1, 2], gap="large")
    with form_column:
        st.subheader("试算条件")
        default_platform = previous_input.get("console_key", predictor.platforms[0])
        platform = st.selectbox("计划发行平台", predictor.platforms, index=predictor.platforms.index(default_platform),
                                format_func=option_label, key="scenario_platform", required=True,
                                on_change=clear_scenario_reference)
        year = st.number_input("计划发行年份", min_value=1, max_value=9999, step=1, format="%d",
                               value=previous_input.get("release_year", date.today().year + 1), key="scenario_year")
        reference_platform = None
        if platform not in historical.platforms:
            prior_reference = (previous.get("reference") or {}).get("console_key")
            restore_reference = previous_input.get("console_key") == platform and prior_reference in historical.platforms
            reference_platform = st.selectbox(
                "历史对照平台（选填）", historical.platforms,
                index=historical.platforms.index(prior_reference) if restore_reference else None,
                format_func=predictor.platform_label, key="scenario_reference_platform",
                placeholder="选择可作为参照的历史平台",
            )
        genres = predictor.genres_for(platform, year, reference_platform=reference_platform)
        default_genre = previous_input.get("genre", "Action")
        genre_index = genres.index(default_genre) if default_genre in genres else 0
        with st.form("scenario", enter_to_submit=False, border=False):
            genre = st.selectbox("游戏类型", genres, index=genre_index, key="scenario_genre", required=True)
            publisher = organization_select("发行商（选填）", historical.publishers, "scenario_publisher",
                                            previous_input.get("publisher", ""))
            developer = organization_select("开发商（选填）", historical.developers, "scenario_developer",
                                            previous_input.get("developer", ""))
            submitted = st.form_submit_button("运行试算", type="primary", width="stretch", key="scenario_submit")

    if submitted:
        st.session_state["scenario_result"] = predictor.estimate(
            year, genre, platform=platform, publisher=publisher, developer=developer, reference_platform=reference_platform,
        )
        st.session_state["scenario_signature"] = signature
        previous = st.session_state["scenario_result"]
    if previous:
        with results_column:
            show_scenario_result(predictor, previous)


def main() -> None:
    st.set_page_config(page_title="游戏销量分析平台", layout="wide")
    st.title("游戏销量分析平台")
    page = st.radio("功能", ["四区销量预测", "多维销量探索", "情景试算"], horizontal=True,
                    key="dashboard_page", label_visibility="collapsed")
    if page == "四区销量预测":
        show_prediction()
    elif page == "情景试算":
        show_scenario()
    else:
        from src.app.dashboard_exploration import show_exploration

        show_exploration()


if __name__ == "__main__":
    main()
