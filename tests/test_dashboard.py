import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_DATA = ROOT / "data" / "processed-rebuild" / "games_main.csv"


@unittest.skipUnless(importlib.util.find_spec("streamlit") and MAIN_DATA.is_file(),
                     "dashboard verification requires Streamlit and the prepared dataset")
class PredictionDashboardTests(unittest.TestCase):
    def test_custom_publisher_updates_the_estimate_and_can_be_cleared(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="prediction_year").value, 2017)
        self.assertEqual(app.selectbox(key="prediction_genre").value, "Action")
        self.assertIsNone(app.selectbox(key="prediction_publisher").value)
        blank = app.dataframe[0].value.set_index("地区")
        self.assertAlmostEqual(blank.loc["日本", "岭回归"], 4.8357)
        self.assertEqual(blank.loc["日本", "留出样本"], 332)

        publisher = app.selectbox(key="prediction_publisher")
        custom = "Example Studio (unseen)"
        self.assertNotIn(custom, publisher.options)
        # AppTest needs the display string in its option list to serialize an entered value.
        publisher.options.append(custom)
        publisher.set_value(custom)
        app.button[0].click().run()
        self.assertFalse(app.exception)
        updated = app.dataframe[0].value.set_index("地区")
        self.assertEqual(list(updated.index), ["北美", "日本", "PAL", "Other"])
        self.assertAlmostEqual(updated.loc["日本", "岭回归"], 3.6645)
        self.assertAlmostEqual(updated.loc["日本", "中位数基线 MAE"], 4.6807)
        self.assertAlmostEqual(updated.loc["日本", "岭回归 MAE"], 4.7346)
        self.assertTrue(any(all(word in item.value for word in ("北美", "PAL", "并列")) for item in app.info))

        app.selectbox(key="prediction_publisher").set_value(None)
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.selectbox(key="prediction_publisher").value)
        cleared = app.dataframe[0].value.set_index("地区")
        self.assertTrue(cleared.equals(blank))

    def test_historical_organization_suggestions_supply_canonical_names(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=20).run()
        self.assertFalse(app.exception)
        publisher = app.selectbox(key="prediction_publisher")
        developer = app.selectbox(key="prediction_developer")
        self.assertIn("Capcom", publisher.options)
        self.assertIn("Nintendo", developer.options)
        publisher.set_value("Capcom")
        developer.set_value("Nintendo")
        app.button[0].click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any("发行商 Capcom · 开发商 Nintendo" in item.value for item in app.text))

    def test_platform_selection_displays_the_matching_holdout_sample(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=20).run()
        app.selectbox(key="prediction_platform").set_value("3ds")
        app.button[0].click().run()

        self.assertFalse(app.exception)
        results = app.dataframe[0].value.set_index("地区")
        self.assertEqual(list(results["留出样本"]), [50, 112, 44, 56])
        self.assertAlmostEqual(results.loc["日本", "岭回归 MAE"], 8.6784)

        app.selectbox(key="prediction_platform").set_value("psv")
        app.button[0].click().run()
        results = app.dataframe[0].value.set_index("地区")
        self.assertEqual(list(results["留出样本"]), [37, 288, 34, 48])
        self.assertAlmostEqual(results.loc["日本", "岭回归 MAE"], 1.9507)

    def test_eligible_years_and_genres_react_before_a_new_estimate_is_submitted(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="prediction_year").options, ["2016", "2017", "2018"])
        original = app.dataframe[0].value

        app.selectbox(key="prediction_platform").set_value("3ds").run()
        self.assertEqual(app.selectbox(key="prediction_year").options, [str(year) for year in range(2013, 2019)])
        app.selectbox(key="prediction_year").set_value(2014).run()
        self.assertIn("Board Game", app.selectbox(key="prediction_genre").options)
        self.assertTrue(app.dataframe[0].value.equals(original))
        self.assertTrue(any("2016–2018" in item.value for item in app.caption))

        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("2014 年 · 3DS" in item.value for item in app.caption))
        self.assertTrue(any("2000–2012" in item.value and "2013–2015" in item.value for item in app.caption))
        self.assertFalse(app.dataframe[0].value.equals(original))

        app.selectbox(key="prediction_platform").set_value("ds").run()
        self.assertEqual(app.selectbox(key="prediction_year").options, ["2010", "2011", "2012"])
        self.assertNotIn("Board Game", app.selectbox(key="prediction_genre").options)
        self.assertTrue(any("2014 年 · 3DS" in item.value for item in app.caption))
