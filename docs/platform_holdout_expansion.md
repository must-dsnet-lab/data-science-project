# R19 多平台销量预测与留出评估

这轮检验同一模型能否用于更多平台，并让预测页在切换平台时显示对应的评估结果。每条输入对应一款游戏在一个平台上的发行。输出是该发行记录在北美、日本、PAL 和 Other 的累计销量估计。

## 平台覆盖与误差

四个岭回归模型使用 2000–2015 年的全平台数据训练，每区只用对应销量有观测的行。中位数基线也在相同的全平台训练标签上计算。2016–2018 年的留出集已剔除在训练中出现过的标题。本轮按平台和地区分别评估两种方法，在每个地区至少有 **10 条该平台的训练标签**和 **30 条该平台的留出标签**时，才把该平台加入四区预测页。这两个数字是报告和展示的门槛，效果以各区实际误差衡量。 [标题留出规则](model_split.md) · [既定模型方案](regional_models.md)

训练和留出分组共包含 28 个平台，3 个满足门槛。下表数字顺序为北美、日本、PAL、Other。 [全平台覆盖和各区误差](../reports/r19_platform_holdout/platform_holdout_evaluation.json)

| 平台 | 训练标签数 | 留出标签数 | 日本 MAE（岭回归／中位数，万份） |
| --- | --- | --- | ---: |
| PS4 | 151／105／175／186 | 505／332／288／538 | 4.73／4.68 |
| 3DS | 187／258／201／239 | 50／112／44／56 | 8.68／9.88 |
| PS Vita | 124／290／144／159 | 37／288／34／48 | 1.95／2.98 |

例如，Xbox One 的日本地区只有 6 条留出标签。Switch 的 2016–2018 年留出集包含四区标签，训练期的该平台标签数为 0。这两个平台均未达到当前窗口的页面门槛。

3DS 和 PS Vita 在北美、日本、PAL 的岭回归 MAE 都低于中位数基线，Other 地区的中位数基线误差较低。MAE 是对应平台和地区留出记录的平均绝对误差。单款游戏的实际误差仍会随游戏和市场变化。

## 本机验收

在仓库根目录运行以下命令，重算多平台留出报告并启动页面。模型输出 JSON 以百万份计，预测页面以万份计。

```powershell
.\.venv\Scripts\python.exe -m src.modeling.evaluate_platform_holdouts
.\.venv\Scripts\python.exe -m src.modeling.platform_prediction --platform 3DS --year 2017 --genre Action
.\.venv\Scripts\python.exe -m src.modeling.platform_prediction --platform "PS Vita" --year 2017 --genre Action
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

1. 打开「四区销量预测」，年份选 `2017`、类型选 `Action`，发行商和开发商留空。
2. 分别选择 `PS4`、`3DS`、`PS Vita` 并提交。每次应看到四区估计，日本留出标签数应依次为 `332`、`112`、`288`，岭回归 MAE 应依次显示 `4.7346`、`8.6784`、`1.9507` 万份。
3. 切换到探索页再返回，结果保留最后提交的平台。

扩大历史发行年份和未验证条件的未来情景试算见后续轮次。 [项目开发计划](game_sales_platform_plan.md#预测范围扩展与验收)
