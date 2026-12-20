import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.baseline import verify
from src.evaluation import ROOT
from src.reviews import Reviews, tasks


class Persistence(TestCase):
    def test_clean_snapshot_and_corruption(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            manifest = "evaluation/phase8_manifest.json"
            records = json.loads((ROOT / manifest).read_bytes())
            for name in [manifest, "baseline_phase8.sha256", *records]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                copyfile(ROOT / name, root / name)
            self.assertEqual(verify(root), 29)
            path = root / "evaluation/ground_truth.csv"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(root)
            copyfile(ROOT / "evaluation/ground_truth.csv", path)
            (root / "baseline_phase8.zip").write_bytes(b"broken")
            with self.assertRaises(ValueError):
                verify(root)

    def test_drafts_across_sessions(self):
        with TemporaryDirectory() as d, patch("src.reviews.PRIVATE", Path(d)), \
                patch("src.ui.review_view.unlock", return_value=True):
            def session():
                app = AppTest.from_string("from src.ui.review_view import review\nreview()", default_timeout=25).run()
                app.radio[0].set_value("Expected documents").run()
                return app

            def press(name):
                next(b for b in app.button if b.label == name).click().run()
                self.assertFalse(app.exception)

            app = session()
            app.radio[1].set_value("Approved").run()
            app.text_area[0].set_value("temporary").run()
            press("Update evaluation results")
            self.assertTrue(app.warning)
            self.assertFalse(Reviews().all())
            app = session()
            self.assertEqual(app.radio[1].value, "Approved")
            self.assertEqual(app.text_area[0].value, "temporary")
            press("Save and next")
            self.assertFalse(Reviews().drafts())
            self.assertEqual(Reviews().metrics()["labels"], 0)
            app = session()
            self.assertEqual(app.selectbox[0].value, 1)
            app.radio[1].set_value("Needs correction").run()
            press("Discard draft")
            self.assertIsNone(app.radio[1].value)
            press("Update evaluation results")
            self.assertEqual(Reviews().metrics()["labels"], 1)

    def test_concurrent_edit_and_full_queue(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "reviews.db"
            group = "Expected documents"
            for row in tasks(group):
                store = Reviews(path)
                key = row["key"]
                store.draft(key, None, None, "Approved", "", "")
                with self.assertRaises(ValueError):
                    Reviews(path).save(group, key, None, "Needs correction")
                store.save(group, key, None, "Approved", draft=store.drafts()[key])
            self.assertEqual(Reviews(path).publish()["labels"], 27)
            self.assertEqual(Reviews(path).metrics()["labels"], 27)
