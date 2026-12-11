# R20 历史发行窗口与厂商选择

这轮把预测页从 2016–2018 年扩展到三个历史发行窗口。每条输入仍对应一款游戏在一个平台上的发行。结果是北美、日本、PAL 和 Other 的累计销量估计，页面同时给出对应发行窗口的训练年份和留出误差。

## 评估方法与平台范围

每批只用更早发行的记录训练。对留出期的候选记录，凡是训练集里出现过的标题，无论训练记录在哪个平台，都从留出集中移除。各地区仅使用该地区有观测的销量，观测为零的记录也参与。平台在同一窗口内的四个地区都达到 10 条训练标签和 30 条留出标签时，才可在预测页选择该窗口。训练中位数和岭回归在同一批留出记录上计算 MAE、RMSE 与 R²。 [R19 样本门槛](platform_holdout_expansion.md) · [R20 报告](../reports/r20_historical_windows/historical_windows.json)

| 训练发行年份 | 留出发行年份 | 可选平台 |
| --- | --- | --- |
| 2000–2009 | 2010–2012 | DS、PS3、PSP、Wii、Xbox 360 |
| 2000–2012 | 2013–2015 | 3DS、PS3、PS Vita、Xbox 360 |
| 2000–2015 | 2016–2018 | 3DS、PS4、PS Vita |

两批新增留出分别剔除 **91** 和 **64** 条训练中见过的标题记录，剩下 **3,236** 和 **1,720** 条记录，两批的训练与留出标题组交集均为 **0**。

例如，选 PS3 的 2011 年，就会使用第一批模型与 PS3 留出误差。换到 2014 年，会使用第二批模型与对应的 PS3 误差。以日本为例，两个窗口的岭回归 MAE 分别为 **9.59** 和 **6.31** 万份，中位数基线分别为 **9.00** 和 **6.80** 万份。误差来自对应窗口的所有留出年份。评估按同一份历史快照中的发行年份切分，快照里的累计销量可能在训练窗口结束后才汇总，且缺少统一的发售后观测期。

## 厂商选择

发行商和开发商的可搜索列表来自 2000–2015 年训练记录里的名称。可直接选择拼写，也可输入新名称后按 Enter，或清空保留为未填写。模型仍按当前窗口和地区的训练记录编码厂商字段。某名称在清单内出现，只表示它出现在历史训练数据里，其在当前地区可能归入低频或未见类别。

## 本机验收

```powershell
.\.venv\Scripts\python.exe -m src.modeling.evaluate_historical_windows
.\.venv\Scripts\python.exe -m src.modeling.platform_prediction --platform PS3 --year 2011 --genre Action
.\.venv\Scripts\python.exe -m src.modeling.platform_prediction --platform PS3 --year 2014 --genre Action
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

1. 选 `PS3`。页面应允许选择 `2010` 到 `2015`。先估计 `2011`、再估计 `2014`，确认结果的留出窗口分别显示 `2010–2012`、`2013–2015`。日本留出样本数应从 `276` 变为 `204`。
2. 搜索并选择已有发行商 `Sony Computer Entertainment`。给开发商录入新名称 `Demo Studio`，按 Enter 确认后提交。结果显示这两个名称。清空开发商再提交，检查结果回到未填写。
3. 切回 `PS4`，年份应只提供 `2016` 到 `2018`。使用 `2017`、`Action`、发行商 `Example Studio (unseen)`，开发商留空。四区预测应复现 R13 固定样例。 [固定样例](ps4_holdout_evaluation.md)
