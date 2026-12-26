# 历史游戏销量分析平台

澳门科技大学 Data Science 小组项目。项目从 Kaggle Raw 重建销量样本，研究全球销量集中度和地区结构，并用历史未见标题检验四区累计销量估计。每条记录对应一款游戏在一个平台上的发行。四个地区为北美、日本、PAL 和 Other，地区定义沿用数据源。

| 功能 | 可以查看什么 |
| --- | --- |
| 四区销量预测 | 选择经评估的平台和历史发行年份，比较岭回归、中位数基线及对应窗口的各区留出样本数和误差。 |
| 多维销量探索 | 按年份、平台和类型筛选，查阅全球集中度、地区结构、数据覆盖及图表底表。 |
| 情景试算 | 输入计划发行条件，查看按历史参照得出的四区参考销量。缺少自身参照的平台会显示数据覆盖，也可手动选一个历史对照平台。 |

[英文技术报告](docs/final_project_report.md) · [六步证据与答辩核对](docs/defense_and_review.md) · [开发记录](docs/game_sales_platform_plan.md)

## 项目结构

| 路径 | 内容 |
| --- | --- |
| `dashboard.py` | Streamlit 启动入口。 |
| [`src/app/`](src/app) | 四区销量预测、多维探索和情景试算页面。 |
| [`src/data/`](src/data) | Raw 数据审查、样本重建与样本读取。 |
| [`src/analysis/`](src/analysis) | 销量集中度、地区结构、分组比较和数据覆盖分析。 |
| [`src/modeling/`](src/modeling) | 样本切分、基线与岭回归、留出评估、预测和试算。 |
| [`scripts/`](scripts)、[`tests/`](tests) | 环境检查和自动化测试。 |
| [`docs/`](docs)、[`reports/`](reports)、[`notebooks/`](notebooks) | 方法说明、结果产物和早期数据审查笔记。 |

数据保存在本机的 `data/`。从仓库根目录用 `python -m src.<目录>.<模块>` 运行数据、分析和建模命令。早期审查保留原有 `python -m src.prepare_data` 入口。

## 本机启动

从组内交付的 Git 版本检出代码，或解压组内提供的代码包。在 Windows PowerShell 中进入包含 `dashboard.py` 和 `requirements-dashboard.txt` 的仓库根目录。以下命令使用 Python 3.12，已核对的 Windows 解释器版本为 3.12.10。

### 1. 下载并校验 Raw

打开 Kaggle 用户 `bhushandivekar` 的数据集，点击下载。若下载的是 ZIP，解压后取出 **`Video Games Sales (1980-2024) - Raw.csv`**，按原名放到仓库的 `data/raw/`。保留原文件字节，重建脚本会验证 SHA-256。发布者的 `Video_Games_Sales_Cleaned.csv` 仅用于可选的字段及缺失值对照。 [Kaggle 数据集](https://www.kaggle.com/datasets/bhushandivekar/video-game-sales-and-industry-data-1980-2024) · [发布者文件列表](https://www.kaggle.com/code/bhushandivekar/video-games-sales-eda/input) · [数据来源说明](docs/data_source.md)

```powershell
New-Item -ItemType Directory -Force -Path '.\data\raw' | Out-Null
# 将解压后的 Raw CSV 放到上面创建的目录，再执行校验。
$rawCsv = '.\data\raw\Video Games Sales (1980-2024) - Raw.csv'
(Get-Item -LiteralPath $rawCsv).Length
(Get-FileHash -LiteralPath $rawCsv -Algorithm SHA256).Hash
```

应得到 **8,255,648 字节**，SHA-256 为 `33780cc77d2395d82628c6f9120cc0905355a4804d5616dee06bdae414aff0d1`。PowerShell 通常以大写显示哈希，字母大小写等价。Raw 有 **64,016 条数据、14 列**。

### 2. 安装依赖并重建

在仓库根目录逐条执行下列命令。`python --version` 应显示 `3.12.x`。虚拟环境可直接用其中的解释器运行。若某条命令报错，先按[排错说明](#命令行核对与定位问题)处理再继续。

```powershell
python --version
if (-not (Test-Path -LiteralPath '.\.venv\Scripts\python.exe')) { python -m venv .venv }
$projectPython = '.\.venv\Scripts\python.exe'
& $projectPython --version
& $projectPython -m pip install -r requirements-dashboard.txt
& $projectPython -m pip check
& $projectPython -m src.data.prepare_samples
```

脚本在 `data/processed-rebuild/` 生成以下文件。本地原始数据、生成数据和虚拟环境均由 Git 忽略。历史评估报告随代码交付，页面启动时会校验报告与重建数据是否对应。 [样本及台账](docs/sample_preparation.md)

| 生成文件 | 核对内容 |
| --- | --- |
| `games_audited.csv` | 64,016 条审查记录，保留来源行号、纳入状态及四区可比标记。 |
| `games_main.csv` | 2000–2018 年的 17,102 条主样本，其中 2,049 条四区可比。 |
| `cleaning_ledger.csv` | 按筛选顺序记录纳入及排除数量。 |
| `dataset_manifest.json` | 数据版本 `r06-rebuild`、Raw 与生成文件 SHA-256、筛选参数及计数。 |

### 3. 启动页面

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

打开终端显示的本机地址，默认是 [127.0.0.1:8501](http://127.0.0.1:8501)。首次进入预测或试算页时，页面会加载样本并拟合模型。依赖与样本已准备好时，后续从仓库根目录执行启动命令即可。回到终端按 `Ctrl+C` 关闭服务。

## 页面演示与验收

### 四区销量预测

1. 选择 **PS4 → 2017 → Action**。在发行商输入 `Example Studio (unseen)`，按 Enter 确认，开发商留空，点击 **估计四区销量**。
2. 核对岭回归估计。北美、日本、PAL、Other 分别约为 **11.34、3.66、11.31、4.59 万份**，按最接近的 1 万份比较时，北美与 PAL 并列领先。日本有 **332 条**留出标签，岭回归与中位数基线的 MAE 分别约为 **4.73**、**4.68 万份**。
3. 改选 **PS3 → 2011 → Action**，然后改为 **2014**，分别提交。两次结果应分别显示 **2010–2012** 和 **2013–2015** 的留出窗口，日本样本数分别为 **276** 和 **204**。发行商与开发商支持搜索历史名称、输入并确认新名称，也可清空。 [历史窗口验收](docs/historical_prediction_windows.md) · [PS4 固定示例](docs/ps4_holdout_evaluation.md#ps4-预测示例)

| 留出发行年份 | 训练发行年份 | 已评估平台 |
| --- | --- | --- |
| 2010–2012 | 2000–2009 | DS、PS3、PSP、Wii、Xbox 360 |
| 2013–2015 | 2000–2012 | 3DS、PS3、PS Vita、Xbox 360 |
| 2016–2018 | 2000–2015 | 3DS、PS4、PS Vita |

### 多维销量探索

| 视图 | 操作及预期结果 |
| --- | --- |
| 全球销量 | 保持 2000–2015 年，平台与类型留空。应显示 **15,141 条**记录及头部约 10% 占 **56.32%**。切换发行批次、平台或类型分组，核对图表与底表同步变化。 |
| 地区结构 | 保持 2000–2015 年，只选 **PS4**，类型留空，地区分组用 **总体**。应有 **196 条**记录、**82 条**四区可比。切换 **逐条等权**和**销量汇总**，PAL 占比分别为 **43.04%** 和 **46.71%**。 |
| 数据覆盖 | 清空平台和类型，年份用完整范围，并勾选 **含发行年未知的记录**。应看到 **64,016 条** Raw 记录、**18,922 条**有总销量观测。试切换年份、平台、类型或销量档分组。 |

返回预测页，核对上一次提交的发行条件和结果。探索页的筛选与预测表单各自保存状态。 [探索页验收及分母](docs/sales_exploration_dashboard.md)

### 情景试算

厂商字段留空，计划发行年份输入 **2027**，类型选 **Action**。每次修改后点击 **运行试算**。

| 计划平台与对照条件 | 应显示的结果 |
| --- | --- |
| PS4 | 计划发行仍显示 **PS4 · 2027 年**，历史参照是 **PS4 · 2018 年**。北美、日本、PAL、Other 的参考销量约为 **14.99、4.62、14.85、5.78 万份**。 |
| PS5，历史对照留空 | 页面显示 **数据不足**，PS5 四区有效销量标签各 **0 条**。 |
| PS5，手动选 PS4 为历史对照 | 计划发行仍显示 **PS5 · 2027 年**。页面标明对照是 **PS4 · 2018 年**，四区参考值来自该 PS4 情景。 |

同一平台有自身参照时，系统选离计划年份最近的已评估发行年份，等距时选较早年份。页面显示的训练范围和参照发行年份解释了参考值的来源。旧平台、近年平台和未来年份的试算都带有 **未验证情景**标识。 [情景规则及验收](docs/scenario_trial.md)

## 从 Raw 复现

启动流程中的 `src/data/prepare_samples.py` 会重建四份数据产物。若需要完整复算审查、图表和评估，可在仓库根目录按顺序运行。复算图表和评估脚本会将结果写入 `reports/` 下的默认路径。用 Git 检出的组员可执行 `git log -1 --oneline`，记录当前提交以便复核。

```powershell
$projectPython = '.\.venv\Scripts\python.exe'
& $projectPython -m src.data.read_raw
& $projectPython -m src.data.audit_dates_keys
& $projectPython -m src.data.prepare_samples
& $projectPython -m src.analysis.audit_sales_coverage
& $projectPython -m src.analysis.analyze_global_sales
& $projectPython -m src.analysis.analyze_global_segments
& $projectPython -m src.analysis.analyze_regional_sales
& $projectPython -m src.analysis.analyze_regional_segments
& $projectPython -m src.modeling.split_model_data
& $projectPython -m src.modeling.evaluate_median_baseline
& $projectPython -m src.modeling.train_sales_regression
& $projectPython -m src.modeling.train_regional_models
& $projectPython -m src.modeling.evaluate_ps4_holdout
& $projectPython -m src.modeling.evaluate_platform_holdouts
& $projectPython -m src.modeling.evaluate_historical_windows
& $projectPython -m unittest discover -s tests -v
```

`src/data/read_raw.py` 应输出 **64,016 行、14 列**，时间与标题划分应输出 **15,141 条训练记录、1,859 条未见标题留出记录、标题组交集 0**。测试涵盖数据覆盖、拆分、模型、历史窗口、浏览器页面逻辑、情景参照等。 [历史窗口评估 JSON](reports/r20_historical_windows/historical_windows.json) · [多平台评估 JSON](reports/r19_platform_holdout/platform_holdout_evaluation.json) · [PS4 评估 JSON](reports/r13_ps4_holdout/ps4_holdout_evaluation.json)

### 命令行核对与定位问题

预测和试算命令输出 JSON，销量单位为 **百万份**。页面按 **万份**显示，同一数值换算时乘以 100。

```powershell
$projectPython = '.\.venv\Scripts\python.exe'
& $projectPython .\scripts\env_check.py
& $projectPython -m src.modeling.platform_prediction --platform PS4 --year 2017 --genre Action --publisher 'Example Studio (unseen)'
& $projectPython -m src.modeling.scenario_prediction --platform PS4 --year 2027 --genre Action
& $projectPython -m src.modeling.scenario_prediction --platform PS5 --year 2027 --genre Action
& $projectPython -m src.modeling.scenario_prediction --platform PS5 --year 2027 --genre Action --reference-platform PS4
```

`scripts/env_check.py` 应输出当前项目虚拟环境中的解释器路径与 `True`。试算的 PS5 无对照结果中，`status` 为 `insufficient_data`、`reference` 为 `null`。手动选择 PS4 后，`status` 为 `unvalidated_scenario`，可从 `input` 与 `reference` 核对两种平台及各自年份。

| 现象 | 检查与处理 |
| --- | --- |
| 找不到 Python，或显示了其他版本 | 用 `Get-Command python` 核对路径，使用 Python 3.12 的解释器创建 `.venv`。`.venv` 已存在时，核对其中解释器的版本。 |
| 依赖未装或导入失败 | 用项目解释器重跑 `-m pip install -r requirements-dashboard.txt` 和 `-m pip check`，确认安装命令成功结束。 |
| Raw 找不到或 SHA-256 不符 | 核对完整文件名、存放路径和指纹。重新从 Kaggle 解压正确的 Raw 快照。 |
| 生成目录内文件不同，或样本指纹不符 | 保留现有数据作为排查记录，将旧的 `data/processed-rebuild/` 改名后重新运行 `src/data/prepare_samples.py`，确保默认目录里的四份文件来自同一次重建。 |
| 找不到评估报告，或模型文档与样本版本不符 | 确认代码与 `reports/` 来自同一交付版本，再核对 Raw 和重建数据。需要复算报告时，按上面的顺序执行。 |
| 本机页面打不开或端口被占用 | 保持启动终端运行，按终端地址打开。可给启动命令加 `--server.port 8502`，然后打开 `http://127.0.0.1:8502`。 |

若另外取得发布者的 Cleaned CSV，可复现 Raw/Cleaned 字段与评分对照。 [缺失值审查](docs/missing_values_audit.md)

```powershell
$projectPython = '.\.venv\Scripts\python.exe'
$cleanedReference = Read-Host '输入 Cleaned CSV 的完整路径'
& $projectPython -m src.data.compare_sources --cleaned-reference $cleanedReference
& $projectPython -m src.data.audit_missing_values --cleaned-reference $cleanedReference
```

## 方法、结果与适用范围

| 研究问题 | 方法与主要结果 |
| --- | --- |
| 全球销量集中在多少条记录上？ | 按累计销量排序，训练期头部约 10% 占 **56.32%**。在 2000–2003 年发行批次占 **51.20%**，2012–2015 年占 **63.11%**。 [全球分析](docs/global_sales_analysis.md) · [分层结果](docs/global_sales_segments.md) |
| 四区可比样本的地区结构如何？ | 四区销量都有有效观测，总销量和四区和都为正，且两者差不超过 **0.025 百万份**时才纳入地区份额分析。逐条等权先算每条记录的份额再平均，销量汇总先累加各区销量再算份额。日本的销量汇总占比在 Role-Playing 为 **18.16%**，Shooter 为 **2.90%**。 [地区分析](docs/regional_sales_analysis.md) · [地区分层](docs/regional_sales_segments.md) |
| 能估计未见标题的分区销量和领先地区吗？ | 每个历史窗口只用更早发行的记录训练，按规范化标题剔除留出集中的已见标题。四个地区各自对照训练中位数与岭回归。2016–2018 年 PS4 留出中，岭回归降低了北美与 PAL 的 MAE，中位数在日本和 Other 的 MAE 较低。151 条四区可比记录中，5 条实测并列单列，剩余 146 条的领先地区命中由 **54 增至 83**。 [时间与标题划分](docs/model_split.md) · [模型](docs/regional_models.md) · [评估与并列规则](docs/ps4_holdout_evaluation.md) |

记录为零的销量参与分析，空白销量表示缺少观测。各区模型只用本区有观测的标签，输入为平台、发行年份、类型、发行商和开发商。训练期内按标题分五折验证。历史预测页要求每个平台在同一窗口内四个地区均至少有 10 条训练标签和 30 条留出标签。 [模型口径](docs/sales_regression.md) · [覆盖门槛](docs/platform_holdout_expansion.md)

覆盖率随年份、平台和地区变化。训练期全球销量至少 100 万份的记录有 **49.20%** 四区可比，正销量但不足 10 万份的记录则为 **1.16%**。地区份额和领先地区结果应结合可比样本与分母解读。2019–2020 年仅 **63 条**记录同时有有效发行日期和总销量，2021–2024 年为 **0 条**。销量是快照中的累计值，各游戏缺少统一的发行后观测期。情景试算的历史参照数值只适用于比较发行假设。验证较新市场需要同口径的较新四区销量及独立留出。 [覆盖与候选记录敏感性](docs/sales_coverage_analysis.md) · [年限依据](docs/global_sales_analysis.md#年限依据)

## 早期数据审查与协作资料

项目保留了 `data-audit` 阶段的 Notebook、数据字典、质量报告和 `src/` 脚本。复查早期审查时可用 `python -m src.prepare_data --raw "data/raw/Video Games Sales (1980-2024) - Raw.csv"` 生成 `data/processed/`。当前前端加载 `src/data/prepare_samples.py` 生成的 `data/processed-rebuild/`，请按本页「本机启动」步骤准备。 [审查 Notebook](notebooks/01_data_audit.ipynb) · [数据字典](docs/data_dictionary.md) · [数据质量报告](docs/data_quality_report.md)

组员在复核与开发时记录代码版本、运行命令和实际结果。课程提交时间和格式请以课程正式通知为准。 [开发规范](CONTRIBUTING.md) · [仓库协作指令](AGENTS.md) · [课程要求核对](docs/course_requirements.md)

## 小组复核待办

下表沿用问题定义中的协调分工。个人贡献在完成后按实际工作与证据填写。

| 成员 | 建议复核动作 |
| --- | --- |
| Xu Yanxi | 核验 Raw 指纹、主样本及清洗台账。复算四区可比覆盖率与排除同标题同平台候选的敏感性结果。 |
| Feng Sunzhou | 在本人环境启动应用，复算一组发行批次及 PS4 两种 PAL 份额，记录筛选条件、分母与截图。 |
| Yu Cuiyu | 从 Raw 重跑模型和留出评估。核对 PS3 跨窗口、PS4 固定预测及并列规则，并复算 PS5 缺标签和手动对照两条路径。（2026-12-26 已复跑，见 [复核明细](docs/review_yu_cuiyu.md)；复核人与试讲待其他组员填写。） |

至少一位组员在自己的环境完整复现并走完三个页面。每位组员完成一次试讲并登记实际动作、日期、环境、Git 提交、命令、输出或截图、复核人。 [组员复核记录](docs/defense_and_review.md#组员复核记录) · [答辩抽问练习](docs/defense_and_review.md#抽问练习)
