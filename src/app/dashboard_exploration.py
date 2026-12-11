"""Interactive coverage, global sales, and regional share views."""

from decimal import InvalidOperation

import pandas as pd
import streamlit as st

from src.analysis.analyze_global_segments import MIN_RECORDS
from src.analysis.analyze_regional_segments import MIN_COMPARABLE_RECORDS, SEGMENT_FIELDS, summarize_segments
from src.analysis.audit_sales_coverage import BANDS, band_coverage, coverage_counts, group_coverage
from src.analysis.platform_analysis import filter_records, global_breakdown, global_overview, load_analysis_data
from src.data.sample_data import INPUT_DIR, TRAIN_YEARS, GameRecord

TEAL = "#10675d"
GRAY_GREEN = "#9bb0a9"
REGIONS = {"North America": "北美", "Japan": "日本", "PAL": "PAL", "Other": "Other"}
GROUPS = {"总体": (), "平台": SEGMENT_FIELDS["platform"], "游戏类型": SEGMENT_FIELDS["genre"],
          "平台与类型": SEGMENT_FIELDS["platform_genre"]}
BAND_LABELS = dict(zip(BANDS, ("零销量", "大于 0 至不足 10 万", "10 万至不足 100 万", "至少 100 万"), strict=True))


def data_revision() -> tuple[tuple[int, int], ...]:
    files = (INPUT_DIR / "games_audited.csv", INPUT_DIR / "games_main.csv", INPUT_DIR / "dataset_manifest.json")
    stats = [path.stat() for path in files]
    return tuple((item.st_size, item.st_mtime_ns) for item in stats)


@st.cache_resource(show_spinner="正在载入分析数据…")
def cached_analysis_data(revision: tuple[tuple[int, int], ...]) -> tuple[list[GameRecord], list[GameRecord]]:
    # The revision participates in the cache key. Each view only reads the rows.
    return load_analysis_data()


def platform_name(key: str) -> str:
    return {"xone": "Xbox One", "ns": "Switch", "Unknown": "未知"}.get(key, key.upper())


def numeric(value: str, scale: float = 1) -> float | None:
    return float(value) * scale if value != "" else None


def percent_label(value: str) -> str:
    return f"{float(value):.2f}%" if value != "" else "—"


def count_metrics(metrics: dict[str, str]) -> None:
    for column, (label, value) in zip(st.columns(len(metrics)), metrics.items(), strict=True):
        column.metric(label, value)


def figure_and_table(table: pd.DataFrame, x: str, y, *, horizontal: bool, alt: str,
                     plot: pd.DataFrame | None = None) -> None:
    display = table if plot is None else plot
    if not display.empty:
        colors = TEAL if isinstance(y, str) else [TEAL, GRAY_GREEN]
        st.bar_chart(display, x=x, y=y, color=colors, horizontal=horizontal,
                     stack=False, sort=False, height=min(400, max(235, 25 * len(display))), alt=alt)
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        name: st.column_config.NumberColumn(format="%.2f")
        for name in table.select_dtypes(include="floating").columns
    })


def show_coverage(rows: list[GameRecord]) -> None:
    summary = coverage_counts(rows)
    count_metrics({
        "Raw 记录数": f"{summary['raw_records']:,}", "总销量有观测": f"{summary['observed_total_records']:,}",
        "进入主样本": f"{summary['main_records']:,}", "四区可比": f"{summary['comparable_main_records']:,}",
    })
    choices = {"发行年份": "release_year", "平台": "console_key", "游戏类型": "genre", "销量档": "band"}
    dimension = st.selectbox("覆盖分组", choices, key="analysis_coverage_group")
    field = choices[dimension]
    if field == "band":
        eligible = [row for row in rows if row["main_exclusion"] == "included"]
        st.caption("销量档只含当前筛选中的主样本。四区可比率以每档主样本为分母。")
        table = pd.DataFrame([{
            "销量档（份）": BAND_LABELS[row["total_sales_band_million"]], "主样本": row["main_records"],
            "四区可比": row["comparable_records"], "四区可比率（%）": numeric(row["comparable_pct_of_main"]),
        } for row in band_coverage(eligible)])
        figure_and_table(table, "销量档（份）", "四区可比率（%）", horizontal=True, alt="按销量档比较覆盖率",
                         plot=table.dropna(subset=["四区可比率（%）"]))
        return

    st.caption("总销量观测率以 Raw 记录为分母。地区有效标签数与四区可比率以主样本为分母。")
    names = {"na_sales": "北美", "jp_sales": "日本", "pal_sales": "PAL", "other_sales": "Other"}
    table = pd.DataFrame([{
        dimension: platform_name(row[field]) if field == "console_key" else ("未知" if row[field] == "Unknown" else row[field]),
        "Raw 记录": row["raw_records"], "总销量有观测": row["observed_total_records"],
        "主样本": row["main_records"], "四区可比": row["comparable_main_records"],
        **{f"{label}有效标签": row[f"{target}_observed_in_main"] for target, label in names.items()},
        "总销量观测率（%）": numeric(row["observed_total_pct_of_raw"]),
        "四区可比率（%）": numeric(row["comparable_pct_of_main"]),
    } for row in group_coverage(rows, field)])
    figure_and_table(table, dimension, ["总销量观测率（%）", "四区可比率（%）"],
                     horizontal=field != "release_year", alt=f"按{dimension}比较数据覆盖率")


def show_global_sales(rows: list[GameRecord]) -> None:
    overview = global_overview(rows)
    count_metrics({
        "记录数": f"{overview['records']:,}", "独立标题组": f"{overview['title_groups']:,}",
        "中位销量（万份）": f"{numeric(overview['median_sales_million'], 100):,.2f}",
        "头部约 10% 销量份额": percent_label(overview["top_decile_sales_share_pct"]),
    })
    dimensions = {"发行批次": "release_cohort", "游戏类型": "genre", "平台": "platform",
                  "发行商": "publisher", "开发商": "developer"}
    column, measure_column = st.columns(2)
    dimension = column.selectbox("销量分组", dimensions, key="analysis_global_group")
    measure = measure_column.selectbox("图表指标", ["中位销量（万份）", "头部约 10% 销量份额（%）", "合计销量（万份）"],
                                       key="analysis_global_measure")
    rows_by_group = []
    for row in global_breakdown(rows, dimensions[dimension]):
        status = row["group_status"]
        label = row["group"]
        if status == "missing":
            label = "未知"
        elif status == "pooled_low_count":
            label = f"其他低样本类别（{row['labels_represented']} 类）"
        elif dimension == "平台":
            label = platform_name(label)
        rows_by_group.append({
            "分组": label, "记录数": row["records"], "独立标题组": row["title_groups"],
            "合计销量（万份）": numeric(row["total_sales_million"], 100),
            "中位销量（万份）": numeric(row["median_sales_million"], 100),
            "头部约 10% 销量份额（%）": numeric(row["top_decile_sales_share_pct"]),
            "样本状态": "达标" if status == "supported" else "样本不足或未知",
        })
    table = pd.DataFrame(rows_by_group)
    chart = table.loc[table["样本状态"] == "达标"].dropna(subset=[measure])
    st.caption(f"销量记录为游戏发行后的累计值。图表比较各组至少 {MIN_RECORDS} 条的结果，底表保留低样本分组。")
    if chart.empty:
        st.info("当前分组没有满足展示条件的数值，可查看底表中的记录数。")
    figure_and_table(table, "分组", measure, horizontal=True, alt=f"按{dimension}比较{measure}", plot=chart)


def show_regional_sales(rows: list[GameRecord]) -> None:
    comparable = sum(row["regional_status"] == "comparable" for row in rows)
    count_metrics({"记录数": f"{len(rows):,}", "四区可比": f"{comparable:,}", "覆盖率": f"{100 * comparable / len(rows):.2f}%"})
    grouping_column, weight_column = st.columns(2)
    grouping = grouping_column.selectbox("地区分组", GROUPS, key="analysis_regional_group")
    weight = weight_column.radio("地区占比算法", ["逐条等权", "销量汇总"], horizontal=True, key="analysis_weight")
    field = "equal_record_share_pct" if weight == "逐条等权" else "pooled_sales_share_pct"
    group_fields = GROUPS[grouping]
    region = st.selectbox("查看地区", list(REGIONS.values()), index=1, key="analysis_region") if group_fields else None
    summary = []
    for row in summarize_segments(rows, group_fields):
        label = REGIONS[row["region"]]
        if region is not None and label != region:
            continue
        group = " · ".join(platform_name(row[key]) if key == "console_key" else row[key] or "未知" for key in group_fields)
        entry = {"分组": group} if group_fields else {}
        summary.append({
            **entry, "地区": label, "份额（%）": numeric(row[field]), "全部记录": row["training_records"],
            "四区可比": row["comparable_records"], "覆盖率（%）": numeric(row["coverage_pct"]),
            "四区销量分母（万份）": numeric(row["four_region_sales_million"], 100),
            "样本状态": "达标" if row["enough_comparable_records"] else "样本不足",
        })
    table = pd.DataFrame(summary)
    chart = table.loc[table["样本状态"] == "达标"].dropna(subset=["份额（%）"])
    st.caption(f"逐条等权先计算各条记录的地区份额再平均。销量汇总先累加销量再计算份额。图表使用至少 {MIN_COMPARABLE_RECORDS} 条四区可比记录的分组。")
    if chart.empty:
        st.info("当前分组四区可比样本不足。没有可比记录的份额留空。")
    figure_and_table(table, "分组" if group_fields else "地区", "份额（%）", horizontal=True,
                     alt=f"地区销量份额 · {weight}", plot=chart)


def show_exploration() -> None:
    try:
        audited, training = cached_analysis_data(data_revision())
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        st.error(f"分析数据载入失败。请先运行 `python prepare_samples.py` 生成并校验样本。{error}")
        return

    functions = {"全球销量": show_global_sales, "地区结构": show_regional_sales, "数据覆盖": show_coverage}
    view = st.radio("分析视图", functions, horizontal=True, key="analysis_view")
    coverage = view == "数据覆盖"
    platforms = sorted({row["console_key"] for row in audited if row["console_key"]})
    genres = sorted({row["genre"] for row in audited if row["genre"]})
    dated = [int(row["release_year"]) for row in audited if row["release_year"]] if coverage else []
    bounds = (min(dated), max(dated)) if coverage else TRAIN_YEARS
    with st.container(border=True):
        left, middle, right = st.columns(3)
        years = left.slider("发行年份", *bounds, value=bounds,
                            key="analysis_coverage_years" if coverage else "analysis_training_years")
        selected_platforms = middle.multiselect("平台", platforms, format_func=platform_name,
                                                placeholder="全部平台", key="analysis_platforms")
        selected_genres = right.multiselect("游戏类型", genres, placeholder="全部类型", key="analysis_genres")
        include_unknown = st.checkbox("含发行年未知的记录", value=True, key="analysis_unknown_year") if coverage else False

    records = filter_records(audited if coverage else training, years, selected_platforms, selected_genres,
                             include_unknown_year=include_unknown)
    if not records:
        st.info("当前筛选没有记录。请调整发行年份、平台或游戏类型。")
        return
    functions[view](records)
