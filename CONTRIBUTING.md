# 开发与协作规范

## 本地环境与变更范围

使用 Python 3.12，按 [README](README.md) 创建独立环境。运行平台和完整测试时安装 `requirements-dashboard.txt`。在仓库根目录执行命令。新增依赖时记录依赖用途和实际验证过的版本。

- 按 [README 的项目结构](README.md#项目结构) 放置源码。数据、分析和建模从仓库根目录以模块方式运行，页面用根目录的 `dashboard.py` 启动。Notebook 可调用公共模块来解释分析步骤、图表和结果。
- 使用清楚的函数与字段命名。复用已有字段口径，尤其是 `record_id`、`title_group`、`release_year` 和销量单位。规则修改须同步更新相关说明和验收记录。
- 对照数据中观察到的情况讨论缺失、异常值和冲突。报告数量时写明筛选条件与分母。修正原始值时记录证据、规则和影响行数。

## 分支、提交与评审

从当前团队基线创建任务分支，例如 `eda/sales-distribution` 或 `model/title-group-split`。每个提交涵盖一个可检查的改动，提交说明可以使用 `data:`、`feat:`、`docs:` 或 `test:` 等前缀。数据契约有变化时，与依赖该数据的成员一同核对。

1. 用 `git status --short` 和 `git diff` 检查本批改动。
2. 逐个暂存涉及的文件，运行 `git diff --cached --check` 和 `git diff --cached --stat` 确认范围与格式。
3. 记录实际验收命令、结果及相关数据版本，再提交。团队复核时附上改动原因、运行证据和受影响的下游步骤。

公开仓库保留代码、文档、可复现配置及合适的汇总结果。Raw、Cleaned、生成的逐条记录数据、本地环境、账号凭据及个人路径留在本地。数据许可经核实后再决定如何分发数据副本。

## 按改动验收

数据准备的常用检查命令如下。把 Raw 放到 README 指定的路径。若要和现有交接版本并排比较，可用 `python -m src.data.prepare_samples --output-dir <路径>` 生成到单独的目录。

```text
python -m src.data.prepare_samples
python -m unittest discover -s tests -v
git diff --check
```

用 `python -m src.prepare_data --raw "data/raw/Video Games Sales (1980-2024) - Raw.csv"` 可以复核早期审查流程，产物默认写入 `data/processed/`。

| 改动 | 交接证据 |
| --- | --- |
| 数据审查与清洗 | 原始文件 SHA-256、`dataset_manifest.json`、样本流失记录、字段及单位说明。抽查 `record_id` 能追溯来源，评分和地区缺失保留，同标题同平台冲突候选保留并标记。 |
| 全局和区域 EDA | 输入数据清单指纹、图表与解释。图表注明分析范围、样本量、单位，区域比较注明样本条件与占比分母。需要核对冲突候选的影响时，比较主样本与排除已标记记录的结果。 |
| 建模与评估 | 输入数据清单指纹、可复现切分与参数。验证不同集合间标题组互斥，训练内完成预处理及模型选择，冻结方案后在相同测试集比较基线与候选模型。 |
| 文档 | 查看相对链接、目录与命令，核对数据口径、团队分工和实测数字。 |

## 交接与贡献说明

交接时提供 Git 提交、数据版本及可复现命令。领取任务和完成人工复核后更新 [README](README.md) 的待办状态，保留尚待核对的结果和限制。

记录各成员实际调整的文件或分析、复核者和验证结果。
