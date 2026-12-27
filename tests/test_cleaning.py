import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.cleaning.clean import (normalize_education,
                                      normalize_experience, parse_salary,
                                      redact_pii, normalize_text)


class TestCleaning(unittest.TestCase):
    def test_strip_html_and_entities(self):
        raw = "<div><p>熟悉 <b>Linux</b></p><br>&nbsp;运维</div>"
        text = normalize_text(raw)
        self.assertNotIn("<", text)
        self.assertIn("Linux", text)

    def test_redact_phone_email_idcard(self):
        text = "电话13812345678，邮箱 hr.test@example.com，身份证 11010119900307123X"
        out, counts = redact_pii(text)
        self.assertIn("[PHONE]", out)
        self.assertIn("[EMAIL]", out)
        self.assertIn("[IDCARD]", out)
        self.assertNotIn("13812345678", out)
        self.assertGreaterEqual(sum(counts.values()), 3)

    def test_redact_qq_group(self):
        out, counts = redact_pii("简历投递或加 QQ群：123456789 咨询")
        self.assertIn("[QQ]", out)
        self.assertNotIn("123456789", out)

    def test_salary_k(self):
        self.assertEqual(parse_salary("15-25K·14薪"), (15.0, 25.0))

    def test_salary_qian_wan(self):
        lo, hi = parse_salary("8千-1.2万")
        self.assertEqual(lo, 8.0)
        self.assertEqual(hi, 12.0)

    def test_salary_annual(self):
        lo, hi = parse_salary("24-36万元/年")
        self.assertAlmostEqual(lo, 20.0, places=1)
        self.assertAlmostEqual(hi, 30.0, places=1)

    def test_experience_education(self):
        self.assertEqual(normalize_experience("3-5年"), "3-5年")
        self.assertEqual(normalize_experience("应届毕业生"), "应届/实习")
        self.assertEqual(normalize_education("硕士研究生"), "硕士")
        self.assertEqual(normalize_education("大专"), "大专")


if __name__ == "__main__":
    unittest.main()
