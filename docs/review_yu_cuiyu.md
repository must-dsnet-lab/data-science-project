# Yu Cuiyu 复核记录

2026-12-26。按 [README 的小组复核待办](../README.md#小组复核待办) 和 [组员复核记录](defense_and_review.md#组员复核记录) 的要求，在本人环境独立复跑并核对。本文只记录本次复核；另一位组员的复核与本人试讲尚未进行。

## 环境与起点

| 项目 | 记录 |
| --- | --- |
| 日期 | 2026-12-26（Asia/Shanghai） |
| 机器与系统 | Apple M2，macOS 26.0.1 |
| 解释器 | 仓库内 `.venv/bin/python`（Python 3.12.16）；`scripts/env_check.py` 输出该路径和 `True` |
| 依赖 | 按 `requirements-dashboard.txt` 安装：numpy 2.5.4、pandas 3.1.0、matplotlib 3.11.2、streamlit 1.68.0；`pip check` 无冲突 |
| Git | `cf39841 Merge pull request #4 from must-dsnet-lab/codex/verify-sales-eda`，开始时工作区干净 |
| Raw 数据 | `data/raw/Video Games Sales (1980-2024) - Raw.csv`，8,255,648 字节；SHA-256 `33780cc77d2395d82628c6f9120cc0905355a4804d5616dee06bdae414aff0d1`；64,016 行、14 列 |

## 本次运行的命令

以下命令都在仓库根目录运行，`.venv` 是本次新建的 Python 3.12.16 虚拟环境。前 16 条即 README「从 Raw 复现」的顺序；随后是环境检查、PS4 固定示例、PS3 两个窗口和 R21 三条情景命令。

```bash
./.venv/bin/python -m src.data.read_raw
./.venv/bin/python -m src.data.audit_dates_keys
./.venv/bin/python -m src.data.prepare_samples
./.venv/bin/python -m src.analysis.audit_sales_coverage
./.venv/bin/python -m src.analysis.analyze_global_sales
./.venv/bin/python -m src.analysis.analyze_global_segments
./.venv/bin/python -m src.analysis.analyze_regional_sales
./.venv/bin/python -m src.analysis.analyze_regional_segments
./.venv/bin/python -m src.modeling.split_model_data
./.venv/bin/python -m src.modeling.evaluate_median_baseline
./.venv/bin/python -m src.modeling.train_sales_regression
./.venv/bin/python -m src.modeling.train_regional_models
./.venv/bin/python -m src.modeling.evaluate_ps4_holdout
./.venv/bin/python -m src.modeling.evaluate_platform_holdouts
./.venv/bin/python -m src.modeling.evaluate_historical_windows
./.venv/bin/python -m unittest discover -s tests -v
./.venv/bin/python scripts/env_check.py
./.venv/bin/python -m src.modeling.platform_prediction --platform PS4 --year 2017 --genre Action --publisher 'Example Studio (unseen)'
./.venv/bin/python -m src.modeling.platform_prediction --platform PS3 --year 2011 --genre Action
./.venv/bin/python -m src.modeling.platform_prediction --platform PS3 --year 2014 --genre Action
./.venv/bin/python -m src.modeling.scenario_prediction --platform PS4 --year 2027 --genre Action
./.venv/bin/python -m src.modeling.scenario_prediction --platform PS5 --year 2027 --genre Action
./.venv/bin/python -m src.modeling.scenario_prediction --platform PS5 --year 2027 --genre Action --reference-platform PS4
```

另以 `--server.headless true --server.port 8501` 启动过 `streamlit run dashboard.py`；`/_stcore/health` 返回 `ok`，首页返回 HTTP 200，随后已停止。本次没有在浏览器中逐页人工验收。

## 结果

### 1. 全量重跑、测试与产物

- 15 个复现模块依次退出码 0。`src.data.read_raw` 输出 64,016 行、14 列；`src.modeling.split_model_data` 输出 **15,141 条训练记录、1,859 条留出记录、标题组交集 0**。重建清单为 audited 64,016、main 17,102、main 四区可比 2,049、main 有有效 score 3,866、main 总销量为零 1,284。
- `python -m unittest discover -s tests -v`：**Ran 51 tests in 4.493s — OK**。
- 重跑后比较提交：`git status --short` 只出现 `reports/r07_global_sales/global_sales_concentration.png`。尺寸同为 1566×1008 RGBA，文件 138,110→138,118 字节，104 个像素有通道差 1 灰阶（其余像素一致）。这属于本机重绘的舍入级差异，不影响任何数值结论；已 `git checkout --` 还原为提交版，工作区回到干净状态。其余报告与数据产物的数值一致。
- 历史记录里的「45 项测试」对应旧提交 `e887e27`；当前 `cf39841` 的测试收集为 51 项，本次复核按 51 项记录。

### 2. PS4 固定示例与并列规则

命令输出（训练 2000–2015，评估 2016–2018，`ranking_resolution_million = 0.01`）：

| 方法 | 北美 | 日本 | PAL | Other | 0.01 刻度下的领先 |
| --- | --- | --- | --- | --- | --- |
| 岭回归（百万份） | 0.113379 | 0.036645 | 0.113091 | 0.045891 | 北美与 PAL 并列（同为 0.11） |
| 岭回归（万份） | 11.34 | 3.66 | 11.31 | 4.59 | 同上 |
| 中位数基线（百万份） | 0.120000 | 0.040000 | 0.040000 | 0.010000 | 仅北美（0.12） |
| 中位数基线（万份） | 12.00 | 4.00 | 4.00 | 1.00 | 仅北美 |

并列规则（`src/modeling/evaluate_ps4_holdout.py` 的 `leading_region` 与 [评估文档](ps4_holdout_evaluation.md)）：先把四区销量按 0.01 百万份（1 万份）`ROUND_HALF_UP` 舍入，再取最大值；最大值不唯一即为并列。报告约定并把规则核对一致：**实测并列的 5 条不进入命中率分母；预测为并列按未命中处理**。

在 `data/processed-rebuild` 的留出切分上，用 `observed_target_records` 与 `fit_ridge` 独立重算预测并按上述规则计票，得到与 `reports/r13_ps4_holdout/ps4_holdout_evaluation.json` 相同的计数：

- PS4 留出 650 条（647 个标题组）；四区可比 151 条；实测并列 5 条；唯一实测 146 条（北美 54、日本 15、PAL 77、Other 0）。
- 中位数基线命中 **54 / 146（36.99%）**；岭回归命中 **83 / 146（56.85%）**。
- 岭回归有 7 条预测并列（其中 6 条落在唯一实测记录上）；其命中按实际领先地区为北美 16、日本 2、PAL 65。
- 分区留出 MAE（基线 → 岭回归，百万份）：北美 505 条，0.191960 → 0.173285；日本 332 条，0.046807 → 0.047346；PAL 288 条，0.403958 → 0.360517；Other 538 条，0.076989 → 0.078719。仅北美与 PAL 的岭回归 MAE 更低，与 [PS4 评估文档](ps4_holdout_evaluation.md) 一致。

### 3. PS3 跨窗口

`platform_prediction` 对 PS3 的 2011 与 2014 两次输出（日本）：

| 计划发行年 | 训练区间 | 评估窗口 | 日本留出条数 | 基线 MAE（万份） | 岭回归 MAE（万份） |
| --- | --- | --- | --- | --- | --- |
| 2011 | 2000–2009 | 2010–2012 | 276 | 9.00 | 9.59 |
| 2014 | 2000–2012 | 2013–2015 | 204 | 6.80 | 6.31 |

- 两个窗口都包含 PS3：2010–2012 的合格平台为 ds、ps3、psp、wii、x360；2013–2015 为 3ds、ps3、psv、x360。PS3 在该两窗口的训练/留出记录数为 399/545 与 958/312。
- PS3 的日本留出 MAE 与 `reports/r20_historical_windows/historical_windows.json` 一致：2010–2012 窗口岭回归略差于中位数基线；重新拟合的 2013–2015 窗口岭回归较好。`docs/historical_prediction_windows.md` 所写 9.59、6.31 万份成立。

### 4. R21 情景试算

| 命令中的条件 | `status` | `reference` | 四区有效标签数（北美/日本/PAL/Other） | 岭回归四区（万份） |
| --- | --- | --- | --- | --- |
| PS4、2027、Action | `unvalidated_scenario` | PS4 · 2018（训练 2000–2015，评估 2016–2018） | 687 / 480 / 482 / 758 | 14.99 / 4.62 / 14.85 / 5.78 |
| PS5、2027、Action | `insufficient_data` | `null` | 0 / 0 / 0 / 0 | `null` |
| PS5、2027、Action，`--reference-platform PS4` | `unvalidated_scenario` | PS4 · 2018 | 0 / 0 / 0 / 0 | 14.99 / 4.62 / 14.85 / 5.78 |

手动对照时 `input.console_key` 仍为 `ps5`，`reference.console_key` 为 `ps4`，符合 README 的说明：目标平台仍是 PS5，参考值来自 PS4 的 2018 年情景。

## 仍需组内填写

- 复核人尚未指定，本人试讲尚未进行；这两项应由其他组员实际完成后再填入 [组员复核记录](defense_and_review.md#组员复核记录)。
- 本次核对未发现 README 所列数值与重跑结果有矛盾。逐字节复现方面只有上面那 1 张 PNG 的 104 个像素 1 灰阶差异；已保留提交版，未改动其他报告。
