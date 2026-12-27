import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.evaluation.metrics import evaluate_skill_extraction
from cyberjobs.extraction.skills_dict import SkillTaxonomy


class TestMetrics(unittest.TestCase):
    def test_perfect_prediction(self):
        gold = pd.DataFrame([
            {"jd_id": "j1", "skill_name": "Linux"},
            {"jd_id": "j1", "skill_name": "Python"},
        ])
        pred = pd.DataFrame([
            {"jd_id": "j1", "skill_name": "Linux"},
            {"jd_id": "j1", "skill_name": "Python"},
        ])
        summary, errors = evaluate_skill_extraction(gold, pred, tax=SkillTaxonomy(),
                                                     predictor_name="test")
        self.assertEqual(summary["overall"]["f1"], 1.0)
        self.assertTrue(errors.empty)

    def test_fp_fn_counts(self):
        gold = pd.DataFrame([
            {"jd_id": "j1", "skill_name": "Linux"},
            {"jd_id": "j1", "skill_name": "Python"},
        ])
        pred = pd.DataFrame([
            {"jd_id": "j1", "skill_name": "Linux"},
            {"jd_id": "j1", "skill_name": "Docker"},
        ])
        summary, errors = evaluate_skill_extraction(gold, pred, tax=SkillTaxonomy(),
                                                     predictor_name="test")
        o = summary["overall"]
        self.assertEqual((o["tp"], o["fp"], o["fn"]), (1, 1, 1))
        self.assertAlmostEqual(o["precision"], 0.5)
        self.assertAlmostEqual(o["recall"], 0.5)
        dirs = set(zip(errors["direction"], errors["skill_name"]))
        self.assertIn(("FN", "Python"), dirs)
        self.assertIn(("FP", "Docker"), dirs)


if __name__ == "__main__":
    unittest.main()
