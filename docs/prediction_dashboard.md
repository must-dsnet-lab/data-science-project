# R16 预测页面验收

页面沿用 R15 预测组件。首次加载后复用同一组已拟合的模型，按下表单按钮只更新当前发行场景的预测。右侧图比较岭回归和中位数基线，下方明细同时显示 PS4 留出样本数和两种 MAE。 [R15 预测验收](platform_prediction.md) · [R13 留出评估](ps4_holdout_evaluation.md)

## 本机启动

已生成 `data/processed-rebuild/` 且装好页面依赖时，在项目根目录直接运行启动命令。新环境先安装依赖并从 Raw 生成样本。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dashboard.txt
.\.venv\Scripts\python.exe -m src.data.prepare_samples
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

在浏览器打开 [本机页面](http://127.0.0.1:8501)。端口由启动终端显示。关闭服务可在该终端按 `Ctrl+C`。

## 核对步骤

1. 初始场景为 PS4、2017 年、Action，发行商和开发商均为空。日本岭回归应显示 **4.84 万份**。
2. 在发行商输入 `Example Studio (unseen)`，开发商继续留空，点击 **估计四区销量**。
3. 核对岭回归的四区估计，北美 **11.34**、日本 **3.66**、PAL **11.31**、Other **4.59**，单位为万份。领先地区提示应显示 **北美与 PAL 并列**，它们按 1 万份精度得到相同值。
4. 日本的评估证据应显示 **332** 条留出记录，中位数基线 MAE 为 **4.68 万份**，岭回归 MAE 为 **4.73 万份**。

可在项目目录运行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_dashboard.py -v` 重跑页面验收测试。
