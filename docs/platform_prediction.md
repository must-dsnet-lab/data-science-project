# R15 四区销量预测接口验收

同一份发行信息传给四个地区模型。预测组件从 2000–2015 年的训练记录分别拟合北美、日本、PAL、Other，每个模型使用自己地区的有效标签。R13 报告提供 2016–2018 年的 PS4 留出误差与样本数，加载时核对数据和模型设置。岭回归、中位数基线和并列规则沿用 R13。 [固定留出评估](ps4_holdout_evaluation.md)

## 本机验收

在项目根目录运行两组预测。第一个使用 R13 的固定示例，第二个只输入年份和类型。平台默认为 PS4。发行商及开发商为空时，沿用训练编码中的缺失列。已填写的未见组织名使用低频或未见列。

```powershell
.\.venv\Scripts\python.exe -m src.modeling.platform_prediction --year 2017 --genre Action --publisher "Example Studio (unseen)"
.\.venv\Scripts\python.exe -m src.modeling.platform_prediction --year 2017 --genre Action
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

核对输出中的 `ridge.sales_million`，单位为百万份。

| 输入 | 北美 `na_sales` | 日本 `jp_sales` | PAL `pal_sales` | Other `other_sales` | 岭回归领先地区 |
| --- | ---: | ---: | ---: | ---: | --- |
| R13 固定示例 | 0.113379 | 0.036645 | 0.113091 | 0.045891 | 北美与 PAL 并列 |
| 发行商、开发商留空 | 0.155984 | 0.048357 | 0.140727 | 0.056449 | 北美 |

固定示例的北美与 PAL 数字有微小差别，均四舍五入到 **0.11 百万份**。`ridge.leading_regions` 因此含 `na_sales` 和 `pal_sales`。两组输入的中位数基线都为 `0.120000`、`0.040000`、`0.040000`、`0.010000`。`ps4_holdout_evidence` 中，日本区应有 **332 条**标签，基线及岭回归 MAE 分别为 `0.046807` 和 `0.047346` 百万份。

## 接口范围

预测接受 PS4、2016–2018 年及训练数据中已有的游戏类型。未来页面可从 `load_ps4_predictor()` 取已拟合的模型与可选类型，再复用同一个对象的 `predict()`。留出误差反映 PS4 的整体历史评估。选定类型及厂商的输入仍使用这个整体证据作为参照。
