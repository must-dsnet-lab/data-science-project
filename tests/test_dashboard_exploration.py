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
        custom = "Example Studio (unseen)"
        publisher = app.selectbox(key="prediction_publisher")
        developer = app.selectbox(key="prediction_developer")
        # AppTest needs custom display strings to serialize the browser's widget state.
        publisher.options.append(custom)
        publisher.set_value(custom)
        developer.set_value("Nintendo")
        app.button[0].click().run()
        publisher = app.selectbox(key="prediction_publisher")
        publisher.options.append(custom)
        submitted = app.dataframe[0].value.copy()
        app.radio(key="dashboard_page").set_value("多维销量探索").run()

        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["记录数"], "15,141")
        self.assertEqual(metrics["头部约 10% 销量份额"], "56.32%")

        app.radio(key="analysis_view").set_value("地区结构").run()
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["四区可比"], "1,763")
        self.assertEqual(metrics["四区总销量（万份）"], "217,369")
        overall = app.dataframe[0].value.set_index("地区")
        self.assertNotIn("四区销量分母（万份）", overall.columns)
        self.assertEqual(overall.loc["日本", "份额排名"], 3)
        self.assertAlmostEqual(overall.loc["北美", "每条平均销量（万份）"], 100390 / 1763)
        app.multiselect(key="analysis_platforms").set_value(["ps4"]).run()
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual((metrics["记录数"], metrics["四区可比"]), ("196", "82"))
        equal = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(equal.loc["PAL", "份额（%）"], 43.035825)

        app.radio(key="analysis_weight").set_value("销量汇总").run()
        pooled = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(pooled.loc["PAL", "份额（%）"], 46.705549)
        self.assertEqual(pooled.loc["PAL", "份额排名"], 1)
        self.assertAlmostEqual(pooled.loc["PAL", "地区销量（万份）"], 8889)
        self.assertAlmostEqual(pooled.loc["PAL", "每条平均销量（万份）"], 8889 / 82)

        app.radio(key="dashboard_page").set_value("四区销量预测").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="prediction_publisher").value, custom)
        self.assertEqual(app.selectbox(key="prediction_developer").value, "Nintendo")
        self.assertTrue(app.dataframe[0].value.equals(submitted))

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
