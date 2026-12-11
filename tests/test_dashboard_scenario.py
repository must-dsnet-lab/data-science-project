import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDITED_DATA = ROOT / "data" / "processed-rebuild" / "games_audited.csv"


@unittest.skipUnless(importlib.util.find_spec("streamlit") and AUDITED_DATA.is_file(),
                     "scenario verification requires the dashboard dependencies and audited dataset")
class ScenarioDashboardTests(unittest.TestCase):
    def open_scenario(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=25).run()
        self.assertIn("情景试算", app.radio(key="dashboard_page").options)
        return app.radio(key="dashboard_page").set_value("情景试算").run()

    def test_future_scenario_shows_its_own_inputs_and_historical_reference(self):
        app = self.open_scenario()
        self.assertFalse(app.exception)
        app.number_input(key="scenario_year").set_value(2027).run()
        app.button(key="scenario_submit").click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any("未验证情景" in warning.value for warning in app.warning))
        self.assertTrue(any("2027" in caption.value and "PS4" in caption.value for caption in app.caption))
        self.assertTrue(any("2018" in caption.value and "PS4" in caption.value for caption in app.caption))
        self.assertEqual(tuple(app.dataframe[0].value.columns), ("地区", "参考销量（万份）"))
        self.assertEqual(len(app.dataframe[0].value), 4)

        app.radio(key="dashboard_page").set_value("四区销量预测").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="prediction_year").options, ["2016", "2017", "2018"])
        self.assertIn("岭回归 MAE", app.dataframe[0].value.columns)

    def test_platform_without_coverage_needs_an_explicit_comparison(self):
        app = self.open_scenario()
        self.assertEqual(len(app.selectbox(key="scenario_platform").options), 79)
        app.selectbox(key="scenario_platform").set_value("ps5").run()
        app.number_input(key="scenario_year").set_value(2027).run()
        app.button(key="scenario_submit").click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any("数据不足" in message.value for message in app.warning))
        self.assertFalse(app.dataframe)

        app.selectbox(key="scenario_reference_platform").set_value("ps4").run()
        app.button(key="scenario_submit").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("2027" in caption.value and "PS5" in caption.value for caption in app.caption))
        self.assertTrue(any("2018" in caption.value and "PS4" in caption.value for caption in app.caption))
        self.assertEqual(len(app.dataframe[0].value), 4)

        app.selectbox(key="scenario_platform").set_value("ns").run()
        self.assertIsNone(app.selectbox(key="scenario_reference_platform").value)
        app.button(key="scenario_submit").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("数据不足" in message.value for message in app.warning))
        self.assertFalse(app.dataframe)
