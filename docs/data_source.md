# 数据来源与 Raw/Cleaned 对照

项目使用 Kaggle 用户 `bhushandivekar` 发布的游戏历史销量数据。Raw CSV 是本项目的输入，Cleaned CSV 作为发布者提供的字段和处理对照。文件指纹用于确认组员从同一份文件开始复现。 [Kaggle 数据集](https://www.kaggle.com/datasets/bhushandivekar/video-game-sales-and-industry-data-1980-2024) · [发布者的文件列表](https://www.kaggle.com/code/bhushandivekar/video-games-sales-eda/input)

| 文件 | 行 × 列 | 字节数 | SHA-256 |
| --- | ---: | ---: | --- |
| `Video Games Sales (1980-2024) - Raw.csv` | 64,016 × 14 | 8,255,648 | `33780cc77d2395d82628c6f9120cc0905355a4804d5616dee06bdae414aff0d1` |
| `Video_Games_Sales_Cleaned.csv` | 18,832 × 8 | 1,513,500 | `4a792d2b2a2f049025546f0accfa1872288d1c675b80a835db11637276ffdd3b` |

## 对照结果

- 两表共有七个字段。Cleaned 新增从日期派生的 `release_year`，省略了 Raw 的发行日期、更新日期、封面引用和四个地区销量字段。
- 从 Raw 保留发行日期与总销量都已填的记录，共 18,832 条。按原序与 Cleaned 逐条核对后，标题、平台、类型、发行商、总销量和发行年全部对应。开发商字段有三条原始空白，在 Cleaned 中写作 `Unknown`。
- 例如第一条《Grand Theft Auto V》PS3 记录的 Raw 发行日期为 `17-09-2013`，Cleaned 的发行年为 2013。核对过的字段组合中有四组重复，因此按表内原序和字段一起复核。
- 后续的评分与缺失审查继续从 Raw 出发，本轮的记录对照使用发行信息与总销量。

## 复现

把 Raw 原样放进仓库的 `data/raw/`。在仓库根目录用项目的 Python 环境运行，将参数换成自己的 Cleaned CSV 路径。

```powershell
python compare_sources.py --cleaned-reference "<Cleaned CSV 的路径>"
```

命令输出文件校验值、列差异、逐条核对结果和一条可追溯的样例。原下载日期、Kaggle 版本号和公开再分发许可待核实。
