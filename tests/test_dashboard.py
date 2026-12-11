import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_DATA = ROOT / "data" / "processed-rebuild" / "games_main.csv"


@unittest.skipUnless(importlib.util.find_spec("streamlit") and MAIN_DATA.is_file(),
                     "dashboard verification requires Streamlit and the prepared dataset")
class PredictionDashboardTests(unittest.TestCase):
    def test_two_required_inputs_and_optional_publisher_update_the_result(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="prediction_year").value, 2017)
        self.assertEqual(app.selectbox(key="prediction_genre").value, "Action")
        self.assertEqual(app.text_input(key="prediction_publisher").value, "")
        blank = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(blank.loc["日本", "岭回归"], 4.8357)
        self.assertEqual(blank.loc["日本", "留出样本"], 332)

        app.text_input(key="prediction_publisher").set_value("Example Studio (unseen)")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        updated = app.dataframe[0].value.set_index("地区")
        self.assertEqual(list(updated.index), ["北美", "日本", "PAL", "Other"])
        self.assertAlmostEqual(updated.loc["日本", "岭回归"], 3.6645)
        self.assertAlmostEqual(updated.loc["日本", "中位数基线 MAE"], 4.6807)
        self.assertAlmostEqual(updated.loc["日本", "岭回归 MAE"], 4.7346)
        self.assertTrue(any(all(word in item.value for word in ("北美", "PAL", "并列")) for item in app.info))
