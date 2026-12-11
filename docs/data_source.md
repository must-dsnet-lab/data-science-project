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

## 上游对照与适用范围

早期审查将 Raw 与本地留存的 `vgchartz-2024.csv` 对照，64,016 条记录顺序一致。统一发行日期和更新日期的格式后，有三条记录的 `publisher` 在 Raw 中是 `08-Apr`，在对照文件中是 `8-4`。项目保留 Raw 原值。差异与表格自动日期转换现象相符，具体转换过程仍待核实。 [Kaggle 上游数据集](https://www.kaggle.com/datasets/asaniczka/video-game-sales-2024) · [早期审查记录](data_quality_report.md)

VGChartz 说明其于 2018 年底停止自行估算软件销量，之后依据发行商或开发商公布的数字记录销量或出货量。项目用全量 Raw 检查覆盖，重点分析有有效总销量的 2000–2018 年发行记录，各区模型另外检查本区标签。 [VGChartz 数据方法](https://www.vgchartz.com/methodology.php) · [本项目样本规则](sample_preparation.md)

## 复现

把 Raw 原样放进仓库的 `data/raw/`。在仓库根目录用项目的 Python 环境运行，将参数换成自己的 Cleaned CSV 路径。

```powershell
python -m src.data.compare_sources --cleaned-reference "<Cleaned CSV 的路径>"
```

命令输出文件校验值、列差异、逐条核对结果和一条可追溯的样例。下载后可用 PowerShell 的 `Get-FileHash -Algorithm SHA256`、macOS 的 `shasum -a 256` 或 Linux 的 `sha256sum` 核对上表。原下载日期、Kaggle 版本号和公开再分发许可待核实。仓库只发布复现代码、约定和汇总产物，Raw、对照 CSV 和逐条记录的生成数据保存在本地。
