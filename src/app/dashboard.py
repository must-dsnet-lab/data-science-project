"""Local dashboard for estimated cumulative sales by region."""

from datetime import date
from decimal import Decimal, InvalidOperation

import numpy as np
import pandas as pd
import streamlit as st

from src.app.presentation import navigation, sales_chart, tr
from src.data.sample_data import INPUT_DIR
from src.modeling.evaluate_ps4_holdout import OUTPUT as R13_REPORT
from src.modeling.evaluate_ps4_holdout import R09_REPORT, R12_REPORT
from src.modeling.platform_prediction import (
    HISTORICAL_REPORT,
    PLATFORM_REPORT,
    HistoricalPredictor,
    load_historical_predictor,
    platform_label,
)
from src.modeling.scenario_prediction import ScenarioPredictor, load_scenario_predictor
from src.modeling.split_model_data import REGION_TARGETS

DEFAULT_RELEASE_YEAR = 2017


def region_name(region: str) -> str:
    return {
        "na_sales": tr("北美", "North America"),
        "jp_sales": tr("日本", "Japan"),
        "pal_sales": "PAL",
        "other_sales": "Other",
    }[region]


def source_signature() -> tuple[tuple[int, int], ...]:
    files = (
        INPUT_DIR / "games_main.csv",
        INPUT_DIR / "dataset_manifest.json",
        R09_REPORT,
        R12_REPORT,
        R13_REPORT,
        PLATFORM_REPORT,
        HISTORICAL_REPORT,
    )
    stats = [path.stat() for path in files]
    return tuple((record.st_size, record.st_mtime_ns) for record in stats)


@st.cache_resource(show_spinner=False)
def cached_predictor(signature: tuple[tuple[int, int], ...]) -> HistoricalPredictor:
    # Streamlit keys the fitted resource by the input-file revision.
    return load_historical_predictor()


@st.cache_resource(show_spinner=False)
def cached_scenario_predictor(
    historical_signature: tuple[tuple[int, int], ...], audit_revision: tuple[int, int]
) -> ScenarioPredictor:
    return load_scenario_predictor(cached_predictor(historical_signature))


def in_ten_thousands(value: str) -> float:
    return float(Decimal(value) * 100)


def show_results(result: dict) -> pd.DataFrame:
    release = result["input"]
    st.subheader(tr("四区销量估计", "Regional sales estimates"))
    st.caption(
        tr(
            f"{release['release_year']} 年 · {platform_label(release['console_key'])} · {release['genre']}",
            f"{release['release_year']} · {platform_label(release['console_key'])} · {release['genre']}",
        )
    )
    train_start, train_end = result["training_release_years_inclusive"]
    holdout_start, holdout_end = result["evaluated_release_years_inclusive"]
    st.caption(
        tr(
            f"历史累计销量 · 训练 {train_start}–{train_end} 年 · 留出评估 {holdout_start}–{holdout_end} 年",
            f"Cumulative sales · Training {train_start}–{train_end} · Holdout {holdout_start}–{holdout_end}",
        )
    )
    if release["publisher"] or release["developer"]:
        st.text(
            tr(
                f"发行商 {release['publisher'] or '未填写'} · 开发商 {release['developer'] or '未填写'}",
                f"Publisher {release['publisher'] or '—'} · Developer {release['developer'] or '—'}",
            )
        )

    leaders = [region_name(region) for region in result["ridge"]["leading_regions"]]
    if len(leaders) == 1:
        st.info(tr(f"岭回归估计领先地区为 {leaders[0]}。", f"Highest ridge estimate · {leaders[0]}"))
    else:
        st.info(
            tr(
                f"岭回归估计 {'、'.join(leaders)} 并列领先，按 1 万份精度比较。",
                f"{', '.join(leaders)} tie for first to the nearest 10,000 copies.",
            )
        )

    ranked = result["ridge"]["sales_million"]
    medians = result["median_baseline"]["sales_million"]
    holdout = (
        result["ps4_holdout_evidence"] if release["console_key"] == "ps4" else result["platform_holdout_evidence"]
    )
    rows = []
    for region in REGION_TARGETS:
        evidence = holdout[region]
        rows.append(
            {
                tr("地区", "Region"): region_name(region),
                tr("岭回归", "Ridge"): in_ten_thousands(ranked[region]),
                tr("中位数基线", "Median baseline"): in_ten_thousands(medians[region]),
                tr("留出样本", "Holdout size"): evidence["records"],
                tr("岭回归 MAE", "Ridge MAE"): in_ten_thousands(evidence["ridge_mae_million"]),
                tr("中位数基线 MAE", "Median MAE"): in_ten_thousands(evidence["median_mae_million"]),
            }
        )
    table = pd.DataFrame(rows)
    sales_chart(
        table,
        tr("地区", "Region"),
        [tr("岭回归", "Ridge"), tr("中位数基线", "Median baseline")],
        tr("累计销量（万份）", "Cumulative sales (10k copies)"),
        tr("四区销量估计", "Regional sales estimates"),
    )
    return table


def organization_select(label: str, options: tuple[str, ...], key: str, previous: str) -> str:
    if key not in st.session_state and previous:
        st.session_state[key] = previous
    return (
        st.selectbox(
            label,
            options,
            index=None,
            key=key,
            accept_new_options=True,
            placeholder=tr("搜索或输入名称后按 Enter", "Search or type, then Enter"),
        )
        or ""
    )


def show_prediction() -> None:
    try:
        signature = source_signature()
        predictor = cached_predictor(signature)
    except FileNotFoundError:
        st.error(
            tr(
                "缺少主样本或评估报告。请运行 `python -m src.data.prepare_samples` 生成主样本，并确认 R09、R12、R13、R19、R20 报告。",
                "Run `python -m src.data.prepare_samples` and check R09, R12, R13, R19 and R20 reports.",
            )
        )
        return
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        st.error(tr(f"模型载入失败。{error}", f"Model load failed. {error}"))
        return

    same_data = st.session_state.get("prediction_signature") == signature
    previous = st.session_state["prediction_result"]["input"] if same_data else {}
    form_column, results_column = st.columns([1, 2], gap="medium")
    with form_column, st.container(key="controls"):
        st.subheader(tr("发行条件", "Release conditions"))
        default_platform = previous.get("console_key", predictor.platforms[0])
        platform = st.selectbox(
            tr("平台", "Platform"),
            predictor.platforms,
            index=predictor.platforms.index(default_platform),
            format_func=platform_label,
            key="prediction_platform",
            required=True,
        )
        years = predictor.years_for(platform)
        default_year = int(previous.get("release_year", DEFAULT_RELEASE_YEAR))
        if default_year not in years:
            default_year = DEFAULT_RELEASE_YEAR if DEFAULT_RELEASE_YEAR in years else years[-1]
        year = st.selectbox(
            tr("发行年份", "Release year"),
            years,
            index=years.index(default_year),
            key="prediction_year",
            required=True,
        )
        genres = predictor.genres_for(platform, year)
        with st.form("prediction", enter_to_submit=False, border=False):
            default_genre = previous.get("genre", "Action")
            genre_index = genres.index(default_genre) if default_genre in genres else 0
            genre = st.selectbox(
                tr("游戏类型", "Genre"), genres, index=genre_index, key="prediction_genre", required=True
            )
            publisher = organization_select(
                tr("发行商（选填）", "Publisher (optional)"),
                predictor.publishers,
                "prediction_publisher",
                previous.get("publisher", ""),
            )
            developer = organization_select(
                tr("开发商（选填）", "Developer (optional)"),
                predictor.developers,
                "prediction_developer",
                previous.get("developer", ""),
            )
            submitted = st.form_submit_button(
                tr("估计四区销量", "Estimate sales"), type="primary", width="stretch"
            )

    if submitted or not same_data:
        st.session_state["prediction_result"] = predictor.predict(
            year, genre, platform=platform, publisher=publisher, developer=developer
        )
        st.session_state["prediction_signature"] = signature
    with results_column, st.container(key="results"):
        table = show_results(st.session_state["prediction_result"])

    with st.container(key="details"):
        st.subheader(tr("预测明细与留出误差", "Estimates and holdout errors"))
        st.caption(
            tr(
                "销量与 MAE 均以万份计。MAE 越低，历史留出记录上的平均绝对误差越小。",
                "Sales and mean absolute error (MAE) are in units of 10,000 copies. Lower MAE indicates smaller holdout errors.",
            )
        )
        st.dataframe(
            table,
            hide_index=True,
            width="stretch",
            column_config={
                name: st.column_config.NumberColumn(format="%.2f")
                for name in (
                    tr("岭回归", "Ridge"),
                    tr("中位数基线", "Median baseline"),
                    tr("岭回归 MAE", "Ridge MAE"),
                    tr("中位数基线 MAE", "Median MAE"),
                )
            },
        )


def show_scenario_result(predictor: ScenarioPredictor, result: dict) -> None:
    release = result["input"]
    target = predictor.platform_label(release["console_key"])
    st.subheader(tr("试算结果", "Scenario results"))
    st.caption(
        tr(
            f"发行条件 · {target} · {release['release_year']} 年 · {release['genre']}",
            f"Release · {target} · {release['release_year']} · {release['genre']}",
        )
    )
    if release["publisher"] or release["developer"]:
        st.text(
            tr(
                f"发行商 {release['publisher'] or '未填写'} · 开发商 {release['developer'] or '未填写'}",
                f"Publisher {release['publisher'] or '—'} · Developer {release['developer'] or '—'}",
            )
        )

    reference = result["reference"]
    if reference is None or reference["console_key"] != release["console_key"]:
        counts = result["platform_sales_coverage"]
        coverage = " · ".join(
            tr(f"{region_name(region)} {counts[region]:,} 条", f"{region_name(region)} {counts[region]:,}")
            for region in REGION_TARGETS
        )
        st.caption(
            tr(f"{target} 在数据集中的有效销量记录 · {coverage}", f"{target} observed sales records · {coverage}")
        )
    if reference is None:
        st.warning(
            tr(
                "数据不足。该平台缺少可用于四区试算的历史参照。可手动选择一个历史对照平台。",
                "Insufficient data for a four-region estimate. Choose a historical comparison platform.",
            )
        )
        return

    comparison = predictor.platform_label(reference["console_key"])
    train_start, train_end = reference["training_release_years_inclusive"]
    window_start, window_end = reference["evaluated_release_years_inclusive"]
    st.caption(
        tr(
            f"历史参照 · {comparison} · {reference['release_year']} 年 · 发行窗口 {window_start}–{window_end} 年",
            f"Reference · {comparison} · {reference['release_year']} · Window {window_start}–{window_end}",
        )
    )
    st.caption(
        tr(
            f"计划年份用于选择历史参照。销量按参照年份的条件估计，训练发行年份为 {train_start}–{train_end} 年。",
            f"The planned year selects the historical reference. Estimates use reference-year conditions and training releases from {train_start}–{train_end}.",
        )
    )
    if reference["console_key"] != release["console_key"]:
        st.info(
            tr(
                f"你选择了 {comparison} 作对照。下方是该对照平台的四区参考销量。",
                f"Estimates below use your comparison platform, {comparison}.",
            )
        )

    sales = result["ridge"]["sales_million"]
    value = tr("参考销量（万份）", "Reference sales (10k copies)")
    table = pd.DataFrame(
        [
            {tr("地区", "Region"): region_name(region), value: in_ten_thousands(sales[region])}
            for region in REGION_TARGETS
        ]
    )
    sales_chart(
        table, tr("地区", "Region"), [value], value, tr("四个地区的历史参照销量", "Historical estimates by region")
    )
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={value: st.column_config.NumberColumn(format="%.2f")},
    )


def clear_scenario_reference() -> None:
    st.session_state.pop("scenario_reference_platform", None)


def show_scenario() -> None:
    st.warning(
        tr(
            "未验证情景。试算使用历史销量参照，结果用于比较发行假设。",
            "Unvalidated scenario · Historical sales estimates support comparisons between release assumptions.",
        )
    )
    try:
        historical_signature = source_signature()
        audited = (INPUT_DIR / "games_audited.csv").stat()
        audit_revision = (audited.st_size, audited.st_mtime_ns)
        predictor = cached_scenario_predictor(historical_signature, audit_revision)
    except FileNotFoundError:
        st.error(
            tr(
                "缺少审查后的样本或历史评估报告。请先按 README 从 Raw 重建数据。",
                "Missing audited data or historical reports. Rebuild from Raw as described in the README.",
            )
        )
        return
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        st.error(tr(f"情景试算载入失败。{error}", f"Scenario load failed. {error}"))
        return

    signature = (historical_signature, audit_revision)
    same_data = st.session_state.get("scenario_signature") == signature
    previous = st.session_state["scenario_result"] if same_data else {}
    previous_input = previous.get("input", {})
    historical = predictor.historical

    supported = tr("有历史参照", "Historical data")
    unsupported = tr("缺少自身参照", "No reference")

    def option_label(key: str) -> str:
        coverage = supported if key in historical.platforms else unsupported
        return f"{predictor.platform_label(key)} · {coverage}"

    form_column, results_column = st.columns([1, 2], gap="medium")
    with form_column, st.container(key="controls"):
        st.subheader(tr("试算条件", "Scenario settings"))
        default_platform = previous_input.get("console_key", predictor.platforms[0])
        platform = st.selectbox(
            tr("计划发行平台", "Target platform"),
            predictor.platforms,
            index=predictor.platforms.index(default_platform),
            format_func=option_label,
            key="scenario_platform",
            required=True,
            on_change=clear_scenario_reference,
        )
        year = st.number_input(
            tr("计划发行年份", "Planned year"),
            min_value=1,
            max_value=9999,
            step=1,
            format="%d",
            value=previous_input.get("release_year", date.today().year + 1),
            key="scenario_year",
        )
        reference_platform = None
        if platform not in historical.platforms:
            prior_reference = (previous.get("reference") or {}).get("console_key")
            restore_reference = (
                previous_input.get("console_key") == platform and prior_reference in historical.platforms
            )
            reference_platform = st.selectbox(
                tr("历史对照平台（选填）", "Comparison platform (optional)"),
                historical.platforms,
                index=historical.platforms.index(prior_reference) if restore_reference else None,
                format_func=predictor.platform_label,
                key="scenario_reference_platform",
                placeholder=tr("选择可作为参照的历史平台", "Select a historical platform"),
            )
        genres = predictor.genres_for(platform, year, reference_platform=reference_platform)
        default_genre = previous_input.get("genre", "Action")
        genre_index = genres.index(default_genre) if default_genre in genres else 0
        with st.form("scenario", enter_to_submit=False, border=False):
            genre = st.selectbox(
                tr("游戏类型", "Genre"), genres, index=genre_index, key="scenario_genre", required=True
            )
            publisher = organization_select(
                tr("发行商（选填）", "Publisher (optional)"),
                historical.publishers,
                "scenario_publisher",
                previous_input.get("publisher", ""),
            )
            developer = organization_select(
                tr("开发商（选填）", "Developer (optional)"),
                historical.developers,
                "scenario_developer",
                previous_input.get("developer", ""),
            )
            submitted = st.form_submit_button(
                tr("运行试算", "Run scenario"), type="primary", width="stretch", key="scenario_submit"
            )

    if submitted:
        st.session_state["scenario_result"] = predictor.estimate(
            year,
            genre,
            platform=platform,
            publisher=publisher,
            developer=developer,
            reference_platform=reference_platform,
        )
        st.session_state["scenario_signature"] = signature
        previous = st.session_state["scenario_result"]
    with results_column, st.container(key="results"):
        if previous:
            show_scenario_result(predictor, previous)
        else:
            st.subheader(tr("历史参照", "Historical reference"))
            st.info(
                tr(
                    "选择发行条件并运行试算，查看四区参考销量。",
                    "Set release conditions and run the scenario to see estimates by region.",
                )
            )
            st.caption(
                tr(
                    "若平台缺少自身参照，可在左侧选择历史对照平台。",
                    "For a platform without history, select a comparison platform in the form.",
                )
            )


def main() -> None:
    st.set_page_config(page_title="游戏销量分析平台", layout="wide")
    page = navigation()
    if page == "四区销量预测":
        show_prediction()
    elif page == "情景试算":
        show_scenario()
    else:
        from src.app.dashboard_exploration import show_exploration

        show_exploration()


if __name__ == "__main__":
    main()
