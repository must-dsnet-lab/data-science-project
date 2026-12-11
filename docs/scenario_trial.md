# R21 未来发行与未验证条件试算

情景试算接收计划发行平台、年份、游戏类型，以及可选的发行商与开发商。页面保留计划发行条件，同时显示估计使用的历史平台、参照发行年份和模型训练年份。每条输入对应一款游戏在一个平台上的发行。

平台列表来自经过指纹校验的全量审查表。本数据快照保留 79 个发行类别，剔除 `All` 和 `Series` 两个汇总分类。平台选项会标明是否有自身的四区历史参照。 [跨平台汇总示例](https://www.vgchartz.com/game/230391/god-of-war-2018/) · [游戏系列汇总示例](https://www.vgchartz.com/game/226282/god-of-war/?region=All)

## 历史参照怎么选

- 平台具备四区历史评估时，使用它距离计划年份最近的已评估年份。距离相同就用较早的年份。模型输入采用参照年份，因此较远的未来年份可能共用同一组历史估计。
- 平台缺少自身的四区参照时，页面显示该平台在已审查数据中的各区有效标签数。可由用户明确选择一个已评估的历史对照平台。此时显示的是该对照平台在类似发行条件下的销量估计。
- 情景页以万份为单位显示四区参考销量。历史留出误差仍在原预测页随对应平台和窗口查看。真实未来市场的预测精度需要用较新、同口径的分区销量独立验证。 [历史评估范围](historical_prediction_windows.md)

## 本机验收

启动应用并打开「情景试算」。年份输入 `2027`，类型选 `Action`，厂商留空。

1. **PS4**。点击「运行试算」，确认发行条件显示 `2027`，历史参照显示 `PS4 · 2018 年`，四区参考销量约为 **14.99、4.62、14.85、5.78 万份**。
2. **PS5**。留空历史对照平台并运行。确认出现数据不足说明，四个地区的有效销量标签数都是 `0`。选择 `PS4` 作对照并再次运行，确认发行条件仍是 PS5、历史参照是 PS4，四区数值与第一组一致。
3. 返回「四区销量预测」。确认 PS4 的历史年份仍为 `2016` 至 `2018`，列出了各区的留出样本和误差。 [本机启动](../README.md#本机启动)

命令行可复算同样的三组情景，JSON 的销量单位为百万份。

```powershell
.\.venv\Scripts\python.exe -m src.modeling.scenario_prediction --platform PS4 --year 2027 --genre Action
.\.venv\Scripts\python.exe -m src.modeling.scenario_prediction --platform PS5 --year 2027 --genre Action
.\.venv\Scripts\python.exe -m src.modeling.scenario_prediction --platform PS5 --year 2027 --genre Action --reference-platform PS4
```
