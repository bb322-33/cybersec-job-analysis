import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.extraction.skills_dict import SkillTaxonomy


class TestRegexBaseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tax = SkillTaxonomy()

    def test_taxonomy_loaded(self):
        self.assertGreaterEqual(len(self.tax.canonical_names), 150)

    def test_core_skills(self):
        text = ("岗位要求：熟悉 TCP/IP、BGP/OSPF 路由，掌握 Java（了解 JavaScript 优先），"
                "会用 BurpSuite 与 MSF，持有 CISP-PTE 或 OSCP，了解 Docker/K8s、Sigma 与 ATT&CK。")
        names = {h["skill_name"] for h in self.tax.extract(text)}
        for expected in ["TCP/IP协议栈", "BGP", "OSPF", "Java", "JavaScript",
                         "Burp Suite", "Metasploit", "CISP-PTE", "OSCP",
                         "Docker", "Kubernetes", "Sigma规则", "MITRE ATT&CK"]:
            self.assertIn(expected, names, f"未命中 {expected}")

    def test_java_not_match_javascript_as_java(self):
        names = {h["skill_name"] for h in self.tax.extract("熟练使用 JavaScript 与 Node.js")}
        self.assertIn("JavaScript", names)
        self.assertNotIn("Java", names)

    def test_normalize_alias(self):
        self.assertEqual(self.tax.normalize("k8s"), "Kubernetes")
        self.assertEqual(self.tax.normalize("等保2.0"), "等级保护2.0")
        self.assertEqual(self.tax.normalize("Some Unknown Skill"), "Some Unknown Skill")


if __name__ == "__main__":
    unittest.main()
