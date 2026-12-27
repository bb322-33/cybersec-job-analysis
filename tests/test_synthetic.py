import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.collection.synthetic import generate
from cyberjobs.extraction.skills_dict import SkillTaxonomy


class TestSynthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = generate(n_records=24, seed=1)
        cls.tax = SkillTaxonomy()

    def test_count_and_ids(self):
        self.assertEqual(len(self.records), 24)
        self.assertTrue(all(r["jd_id"].startswith("syn_") for r in self.records))
        self.assertTrue(all(r["is_synthetic"] for r in self.records))

    def test_gold_skills_valid(self):
        valid = set(self.tax.canonical_names)
        for r in self.records:
            self.assertTrue(r["gold_skills"], f"{r['jd_id']} 无金标技能")
            for s in r["gold_skills"]:
                self.assertIn(s, valid, f"{r['jd_id']} 金标技能不在词典: {s}")

    def test_text_nonempty_and_contact_injected_somewhere(self):
        self.assertTrue(all(len(r["jd_text"]) > 100 for r in self.records))
        self.assertGreater(sum(r.get("_injected_contacts", 0) for r in self.records), 0)


if __name__ == "__main__":
    unittest.main()
