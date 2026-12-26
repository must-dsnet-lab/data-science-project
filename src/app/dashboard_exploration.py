"""Interactive coverage, global sales, and regional share views."""

from decimal import InvalidOperation

import pandas as pd
import streamlit as st

from src.analysis.analyze_global_segments import MIN_RECORDS
from src.analysis.analyze_regional_segments import (
    MIN_COMPARABLE_RECORDS,
    SEGMENT_FIELDS,
    summarize_segments,
)
from src.analysis.audit_sales_coverage import (
    BANDS,
    band_coverage,
    coverage_counts,
    group_coverage,
)
from src.analysis.platform_analysis import (
    filter_records,
    global_breakdown,
    global_overview,
    load_analysis_data,
)
from src.app.presentation import sales_chart, tr
from src.data.prepare_samples import REGION_TOLERANCE
from src.data.sample_data import INPUT_DIR, TRAIN_YEARS, GameRecord

ENGLISH = {
    "全球销量": "Global sales",
    "地区结构": "Regional mix",
    "数据覆盖": "Coverage",
    "发行年份": "Release year",
    "平台": "Platform",
    "游戏类型": "Genre",
    "销量档": "Sales band",
    "发行批次": "Release cohort",
    "发行商": "Publisher",
    "开发商": "Developer",
    "PAL": "PAL",
    "Other": "Other",
    "总体": "Overall",
    "平台与类型": "Platform and genre",
    "逐条等权": "Equal weights",
    "销量汇总": "Pooled sales",
    "北美": "North America",
    "日本": "Japan",
    "未知": "Unknown",
    "中位销量（万份）": "Median sales (10k copies)",
    "合计销量（万份）": "Total sales (10k copies)",
    "头部约 10% 销量份额（%）": "Top decile share (%)",
    "头部约 10% 销量份额": "Top decile share",
    "记录数": "Records",
    "独立标题组": "Distinct titles",
    "地区": "Region",
    "份额（%）": "Share (%)",
    "四区可比": "Comparable",
    "覆盖率": "Coverage",
    "覆盖率（%）": "Coverage (%)",
    "份额排名": "Share rank",
    "地区销量（万份）": "Sales (10k copies)",
    "每条平均销量（万份）": "Mean per record (10k copies)",
    "四区总销量（万份）": "Total sales (10k copies)",
    "四区销量分母（万份）": "Regional sum (10k copies)",
    "样本状态": "Sample status",
    "全部记录": "All records",
    "达标": "Eligible",
    "样本不足": "Small sample",
    "样本不足或未知": "Small or unknown",
    "分组": "Group",
    "主样本": "Main sample",
    "总销量有观测": "Observed sales",
    "进入主样本": "Main sample",
    "Raw 记录数": "Raw records",
    "Raw 记录": "Raw records",
    "销量档（份）": "Sales band (copies)",
    "四区可比率（%）": "Comparable (%)",
    "总销量观测率（%）": "Observed sales (%)",
    "零销量": "Zero",
    "大于 0 至不足 10 万": "0 < sales < 100k",
    "10 万至不足 100 万": "100k to <1M",
    "至少 100 万": "1M or more",
}


def option_format():
    return ENGLISH.get if st.session_state.get("english") else str


def translate(value: str) -> str:
    return tr(value, ENGLISH.get(value, value))


REGIONS = {"North America": "北美", "Japan": "日本", "PAL": "PAL", "Other": "Other"}
GROUPS = {
    "总体": (),
    "平台": SEGMENT_FIELDS["platform"],
    "游戏类型": SEGMENT_FIELDS["genre"],
    "平台与类型": SEGMENT_FIELDS["platform_genre"],
}
BAND_LABELS = dict(zip(BANDS, ("零销量", "大于 0 至不足 10 万", "10 万至不足 100 万", "至少 100 万"), strict=True))


def data_revision() -> tuple[tuple[int, int], ...]:
    files = (INPUT_DIR / "games_audited.csv", INPUT_DIR / "games_main.csv", INPUT_DIR / "dataset_manifest.json")
    stats = [path.stat() for path in files]
    return tuple((item.st_size, item.st_mtime_ns) for item in stats)


@st.cache_resource(show_spinner=False)
def cached_analysis_data(revision: tuple[tuple[int, int], ...]) -> tuple[list[GameRecord], list[GameRecord]]:
    # The revision participates in the cache key. Each view only reads the rows.
    return load_analysis_data()


def platform_name(key: str) -> str:
    return {"xone": "Xbox One", "ns": "Switch", "Unknown": translate("未知")}.get(key, key.upper())


def numeric(value: str, scale: float = 1) -> float | None:
    return float(value) * scale if value != "" else None


def percent_label(value: str) -> str:
    return f"{float(value):.2f}%" if value != "" else "—"


def count_metrics(metrics: dict[str, str]) -> None:
    for column, (label, value) in zip(st.columns(len(metrics)), metrics.items(), strict=True):
        column.metric(translate(label), value)


def figure_and_table(table: pd.DataFrame, x: str, y, *, alt: str, plot: pd.DataFrame | None = None) -> None:
    display = table if plot is None else plot
    if not display.empty:
        measures = [y] if isinstance(y, str) else y
        title = translate(y) if isinstance(y, str) else tr("覆盖率（%）", "Coverage (%)")
        sales_chart(display.rename(columns=translate), translate(x), list(map(translate, measures)), title, alt)
    table = table.rename(columns=translate)
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            name: st.column_config.NumberColumn(format="%.2f")
            for name in table.select_dtypes(include="floating").columns
        },
    )


def show_coverage(rows: list[GameRecord]) -> None:
    summary = coverage_counts(rows)
    count_metrics(
        {
            "Raw 记录数": f"{summary['raw_records']:,}",
            "总销量有观测": f"{summary['observed_total_records']:,}",
            "进入主样本": f"{summary['main_records']:,}",
            "四区可比": f"{summary['comparable_main_records']:,}",
        }
    )
    choices = {"发行年份": "release_year", "平台": "console_key", "游戏类型": "genre", "销量档": "band"}
    dimension = st.selectbox(
        tr("覆盖分组", "Group coverage by"), choices, format_func=option_format(), key="analysis_coverage_group"
    )
    field = choices[dimension]
    if field == "band":
        eligible = [row for row in rows if row["main_exclusion"] == "included"]
        st.caption(
            tr(
                "销量档只含当前筛选中的主样本。四区可比率以每档主样本为分母。",
                "Each sales band uses the filtered main sample as its coverage denominator.",
            )
        )
        table = pd.DataFrame(
            [
                {
                    "销量档（份）": translate(BAND_LABELS[row["total_sales_band_million"]]),
                    "主样本": row["main_records"],
                    "四区可比": row["comparable_records"],
                    "四区可比率（%）": numeric(row["comparable_pct_of_main"]),
                }
                for row in band_coverage(eligible)
            ]
        )
        figure_and_table(
            table,
            "销量档（份）",
            "四区可比率（%）",
            alt=tr("按销量档比较覆盖率", "Coverage by sales band"),
            plot=table.dropna(subset=["四区可比率（%）"]),
        )
        return

    st.caption(
        tr(
            "总销量观测率以 Raw 记录为分母。地区有效标签数与四区可比率以主样本为分母。",
            "Observed sales use all raw records. Regional counts and comparability use the main sample.",
        )
    )
    names = {"na_sales": "北美", "jp_sales": "日本", "pal_sales": "PAL", "other_sales": "Other"}
    table = pd.DataFrame(
        [
            {
                dimension: platform_name(row[field])
                if field == "console_key"
                else (translate("未知") if row[field] == "Unknown" else row[field]),
                "Raw 记录": row["raw_records"],
                "总销量有观测": row["observed_total_records"],
                "主样本": row["main_records"],
                "四区可比": row["comparable_main_records"],
                **{
                    tr(f"{label}有效标签", f"{translate(label)} observed"): row[f"{target}_observed_in_main"]
                    for target, label in names.items()
                },
                "总销量观测率（%）": numeric(row["observed_total_pct_of_raw"]),
                "四区可比率（%）": numeric(row["comparable_pct_of_main"]),
            }
            for row in group_coverage(rows, field)
        ]
    )
    figure_and_table(
        table,
        dimension,
        ["总销量观测率（%）", "四区可比率（%）"],
        alt=tr(f"按{dimension}比较数据覆盖率", f"Coverage by {translate(dimension)}"),
    )


def show_global_sales(rows: list[GameRecord]) -> None:
    overview = global_overview(rows)
    count_metrics(
        {
            "记录数": f"{overview['records']:,}",
            "独立标题组": f"{overview['title_groups']:,}",
            "中位销量（万份）": f"{numeric(overview['median_sales_million'], 100):,.2f}",
            "头部约 10% 销量份额": percent_label(overview["top_decile_sales_share_pct"]),
        }
    )
    dimensions = {
        "发行批次": "release_cohort",
        "游戏类型": "genre",
        "平台": "platform",
        "发行商": "publisher",
        "开发商": "developer",
    }
    column, measure_column = st.columns(2)
    dimension = column.selectbox(
        tr("销量分组", "Group sales by"), dimensions, format_func=option_format(), key="analysis_global_group"
    )
    measure = measure_column.selectbox(
        tr("图表指标", "Metric"),
        ["中位销量（万份）", "头部约 10% 销量份额（%）", "合计销量（万份）"],
        format_func=option_format(),
        key="analysis_global_measure",
    )
    rows_by_group = []
    for row in global_breakdown(rows, dimensions[dimension]):
        status = row["group_status"]
        label = row["group"]
        if status == "missing":
            label = translate("未知")
        elif status == "pooled_low_count":
            label = tr(
                f"其他低样本类别（{row['labels_represented']} 类）",
                f"Other small groups ({row['labels_represented']})",
            )
        elif dimension == "平台":
            label = platform_name(label)
        rows_by_group.append(
            {
                "分组": label,
                "记录数": row["records"],
                "独立标题组": row["title_groups"],
                "合计销量（万份）": numeric(row["total_sales_million"], 100),
                "中位销量（万份）": numeric(row["median_sales_million"], 100),
                "头部约 10% 销量份额（%）": numeric(row["top_decile_sales_share_pct"]),
                "样本状态": translate("达标") if status == "supported" else translate("样本不足或未知"),
            }
        )
    table = pd.DataFrame(rows_by_group)
    chart = table.loc[table["样本状态"] == translate("达标")].dropna(subset=[measure])
    st.caption(
        tr(
            f"销量记录为游戏发行后的累计值。图表比较各组至少 {MIN_RECORDS} 条的结果，底表保留低样本分组。",
            f"Cumulative sales since release. The chart requires {MIN_RECORDS} records per group. The table includes smaller groups.",
        )
    )
    if chart.empty:
        st.info(
            tr(
                "当前分组没有满足展示条件的数值，可查看底表中的记录数。",
                "No group qualifies for the chart. See the record counts below.",
            )
        )
    figure_and_table(
        table,
        "分组",
        measure,
        alt=tr(f"按{dimension}比较{measure}", f"{translate(measure)} by {translate(dimension)}"),
        plot=chart,
    )


def show_regional_sales(rows: list[GameRecord]) -> None:
    overall = summarize_segments(rows, ())
    comparable = overall[0]["comparable_records"]
    total = numeric(overall[0]["four_region_sales_million"], 100)
    count_metrics(
        {
            "记录数": f"{len(rows):,}",
            "四区可比": f"{comparable:,}",
            "覆盖率": f"{100 * comparable / len(rows):.2f}%",
            "四区总销量（万份）": f"{total:,.0f}" if comparable else "—",
        }
    )
    grouping_column, weight_column = st.columns(2)
    grouping = grouping_column.selectbox(
        tr("地区分组", "Group regions by"), GROUPS, format_func=option_format(), key="analysis_regional_group"
    )
    weight = weight_column.radio(
        tr("地区占比算法", "Share calculation"),
        ["逐条等权", "销量汇总"],
        horizontal=True,
        format_func=option_format(),
        key="analysis_weight",
    )
    field = "equal_record_share_pct" if weight == "逐条等权" else "pooled_sales_share_pct"
    group_fields = GROUPS[grouping]
    region = (
        st.selectbox(
            tr("查看地区", "Region"),
            list(REGIONS.values()),
            index=1,
            format_func=option_format(),
            key="analysis_region",
        )
        if group_fields
        else None
    )
    summary = []
    segments = summarize_segments(rows, group_fields) if group_fields else overall
    for row in segments:
        label = REGIONS[row["region"]]
        if region is not None and label != region:
            continue
        group = " · ".join(
            platform_name(row[key]) if key == "console_key" else row[key] or translate("未知")
            for key in group_fields
        )
        count = row["comparable_records"]
        sales = numeric(row["region_sales_million"], 100) if count else None
        entry = {
            "地区": translate(label),
            "地区销量（万份）": sales,
            "份额（%）": numeric(row[field]),
            "每条平均销量（万份）": sales / count if count else None,
        }
        if group_fields:
            entry = {
                "分组": group,
                **entry,
                "全部记录": row["training_records"],
                "四区可比": count,
                "覆盖率（%）": numeric(row["coverage_pct"]),
                "四区销量分母（万份）": numeric(row["four_region_sales_million"], 100) if count else None,
                "样本状态": translate("达标") if row["enough_comparable_records"] else translate("样本不足"),
            }
        summary.append(entry)

    table = pd.DataFrame(summary)
    if group_fields:
        chart = table.loc[table["四区可比"] >= MIN_COMPARABLE_RECORDS]
    else:
        table = table.sort_values("份额（%）", ascending=False, kind="stable")
        ranks = table["份额（%）"].rank(method="min", ascending=False).astype("Int64")
        table.insert(0, "份额排名", ranks)
        chart = table if comparable >= MIN_COMPARABLE_RECORDS else table.iloc[:0]

    if weight == "销量汇总":
        st.caption(
            tr(
                "销量汇总份额 = 地区销量 ÷ 四区总销量。",
                "Pooled share = regional sales ÷ total sales across all four regions.",
            )
        )
    else:
        st.caption(
            tr(
                "逐条等权份额 = 每条记录的地区销量占其四区销量的比例，再取平均。",
                "Equal-weight share = average of each record’s regional share.",
            )
        )
    if chart.empty:
        st.info(
            tr(
                "当前分组四区可比样本不足。没有可比记录的份额留空。",
                "Too few comparable records. Groups without comparable records have blank shares.",
            )
        )
    figure_and_table(
        table,
        "分组" if group_fields else "地区",
        "份额（%）",
        alt=tr(f"地区销量份额 · {weight}", f"Regional shares · {translate(weight)}"),
        plot=chart,
    )

    with st.expander(tr("可比样本与计算方法", "Sample and calculations")):
        tolerance = round(REGION_TOLERANCE * 1_000_000)
        st.write(
            tr(
                f"四区可比记录要求四区销量均有效，全球销量和四区合计均为正，且两者相差不超过 {tolerance:,} 份。覆盖率 = 四区可比记录数 ÷ 筛选后记录数。",
                f"Comparable records have valid sales in all four regions. Global and combined regional sales must both be positive and differ by at most {tolerance:,} copies. Coverage is the fraction of filtered records that qualify.",
            )
        )
        st.write(
            tr(
                f"地区销量仅汇总可比记录。每条平均销量 = 地区销量 ÷ 该组可比记录数。总体排名按当前份额从高到低排列，相同份额并列。图表仅显示至少 {MIN_COMPARABLE_RECORDS} 条可比记录的组。",
                f"Regional sales include only comparable records. Mean sales divide regional sales by the group’s comparable count. Overall ranks use the selected share, with ties sharing a rank. Charts require {MIN_COMPARABLE_RECORDS} comparable records per group.",
            )
        )


def show_exploration() -> None:
    try:
        audited, training = cached_analysis_data(data_revision())
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        st.error(
            tr(
                f"分析数据载入失败。请先运行 `python -m src.data.prepare_samples` 生成并校验样本。{error}",
                f"Run `python -m src.data.prepare_samples` to rebuild the sample. {error}",
            )
        )
        return

    functions = {"全球销量": show_global_sales, "地区结构": show_regional_sales, "数据覆盖": show_coverage}
    view = st.radio(
        tr("分析视图", "View"),
        functions,
        horizontal=True,
        width="stretch",
        label_visibility="collapsed",
        format_func=option_format(),
        key="analysis_view",
    )
    coverage = view == "数据覆盖"
    platforms = sorted({row["console_key"] for row in audited if row["console_key"]})
    genres = sorted({row["genre"] for row in audited if row["genre"]})
    dated = [int(row["release_year"]) for row in audited if row["release_year"]] if coverage else []
    bounds = (min(dated), max(dated)) if coverage else TRAIN_YEARS
    with st.container(key="controls"):
        left, middle, right = st.columns(3)
        years = left.slider(
            translate("发行年份"),
            *bounds,
            value=bounds,
            key="analysis_coverage_years" if coverage else "analysis_training_years",
        )
        selected_platforms = middle.multiselect(
            translate("平台"),
            platforms,
            format_func=platform_name,
            placeholder=tr("全部平台", "All platforms"),
            key="analysis_platforms",
        )
        selected_genres = right.multiselect(
            translate("游戏类型"), genres, placeholder=tr("全部类型", "All genres"), key="analysis_genres"
        )
        include_unknown = (
            st.checkbox(
                tr("含发行年未知的记录", "Include unknown release years"), value=True, key="analysis_unknown_year"
            )
            if coverage
            else False
        )

    records = filter_records(
        audited if coverage else training,
        years,
        selected_platforms,
        selected_genres,
        include_unknown_year=include_unknown,
    )
    if not records:
        st.info(
            tr(
                "当前筛选没有记录。请调整发行年份、平台或游戏类型。",
                "No matches. Adjust the years, platforms or genres.",
            )
        )
        return
    with st.container(key="explorer"):
        functions[view](records)
