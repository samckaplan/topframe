import unittest

from topframe import detect
from topframe import lexicons as lx


def fixture(name):
    path = __import__("os").path.join(
        __import__("os").path.dirname(__file__), "fixtures", name
    )
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class DetectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ai = detect(fixture("ai_sample.txt"))
        cls.human = detect(fixture("human_sample.txt"))

    def test_report_shape(self):
        for key in ("score", "verdict", "confidence", "words", "sentences",
                    "signals", "suspects"):
            self.assertIn(key, self.ai)
        self.assertGreaterEqual(self.ai["score"], 0)
        self.assertLessEqual(self.ai["score"], 100)

    def test_scores_separate_the_fixtures(self):
        self.assertGreater(self.ai["score"], 70.0)
        self.assertLess(self.human["score"], 25.0)
        self.assertGreater(self.ai["score"] - self.human["score"], 40.0)

    def test_verdict_labels(self):
        self.assertIn(self.ai["verdict"], ("leaning AI", "likely AI"))
        self.assertIn(self.human["verdict"], ("likely human", "leaning human"))

    def test_signals_are_sorted_by_influence(self):
        weights = [s["weight"] * abs(s["ai_ness"] - 0.5) for s in self.ai["signals"]]
        self.assertEqual(weights, sorted(weights, reverse=True))

    def test_suspects_quote_real_text(self):
        for suspect in self.ai["suspects"]:
            self.assertIn(suspect["text"], fixture("ai_sample.txt"))
            self.assertTrue(suspect["reasons"])

    def test_cliche_detection_is_actually_firing(self):
        names = {s["name"]: s for s in self.ai["signals"]}
        self.assertGreater(names["cliche_density"]["value"], 1.0)

    def test_empty_and_tiny_inputs(self):
        for text in ("", "   \n\n ", "\t"):
            report = detect(text)
            self.assertEqual(report["score"], 0)
            self.assertEqual(report["words"], 0)
            self.assertEqual(report["signals"], [])

    def test_short_input_is_flagged_as_short(self):
        report = detect("This is a short sentence. It has two of them.")
        self.assertEqual(report["verdict"], "too short to judge")
        self.assertLessEqual(report["confidence"], 0.3)

    def test_lexicons_have_no_duplicate_keys(self):
        self.assertEqual(len(lx.REPLACEMENTS), len(dict(lx.REPLACEMENTS)))
        self.assertEqual(len(lx.CONTRACTIONS), len(dict(lx.CONTRACTIONS)))


if __name__ == "__main__":
    unittest.main()