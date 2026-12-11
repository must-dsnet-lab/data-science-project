import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDITED_DATA = ROOT / "data" / "processed-rebuild" / "games_audited.csv"


@unittest.skipUnless(importlib.util.find_spec("streamlit") and importlib.util.find_spec("matplotlib") and AUDITED_DATA.is_file(),
                     "exploration verification requires the dashboard dependencies and audited dataset")
class DashboardExplorationTests(unittest.TestCase):
    def test_filters_recompute_regional_shares_and_preserve_prediction(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=25).run()
        self.assertFalse(app.exception)
        app.text_input(key="prediction_publisher").set_value("Example Studio (unseen)")
        app.button[0].click().run()
        app.radio(key="dashboard_page").set_value("多维销量探索").run()

        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["记录数"], "15,141")
        self.assertEqual(metrics["头部约 10% 销量份额"], "56.32%")

        app.radio(key="analysis_view").set_value("地区结构").run()
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["四区可比"], "1,763")
        app.multiselect(key="analysis_platforms").set_value(["ps4"]).run()
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual((metrics["记录数"], metrics["四区可比"]), ("196", "82"))
        equal = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(equal.loc["PAL", "份额（%）"], 43.035825)

        app.radio(key="analysis_weight").set_value("销量汇总").run()
        pooled = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(pooled.loc["PAL", "份额（%）"], 46.705549)

        app.radio(key="dashboard_page").set_value("四区销量预测").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.text_input(key="prediction_publisher").value, "Example Studio (unseen)")
        prediction = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(prediction.loc["日本", "岭回归"], 3.6645)

    def test_coverage_uses_raw_and_unmatched_training_filters_stay_empty(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=25).run()
        app.radio(key="dashboard_page").set_value("多维销量探索").run()
        app.radio(key="analysis_view").set_value("数据覆盖").run()
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["Raw 记录数"], "64,016")
        self.assertEqual(metrics["总销量有观测"], "18,922")

        app.radio(key="analysis_view").set_value("地区结构").run()
        app.multiselect(key="analysis_platforms").set_value(["ns"]).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("筛选没有记录" in entry.value for entry in app.info))
        self.assertFalse(app.dataframe)
