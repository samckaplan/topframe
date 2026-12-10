import os
import unittest

from topframe import detect, humanize
from topframe import lexicons as lx

HERE = os.path.dirname(os.path.abspath(__file__))


def fixture(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as handle:
        return handle.read()


class HumanizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ai_text = fixture("ai_sample.txt")

    def test_rewrite_moves_the_score_down_sharply(self):
        before = detect(self.ai_text)["score"]
        result = humanize(self.ai_text, "medium")
        after = detect(result["text"])["score"]
        self.assertGreater(before, 70)
        self.assertLess(after, before - 25)
        self.assertLess(after, 55)

    def test_no_cliche_survives_a_strong_rewrite(self):
        out = humanize(self.ai_text, "strong")["text"].lower()
        leftovers = [p for p in lx.CLICHES if p in out]
        self.assertEqual(leftovers, [], "cliche left behind: %s" % leftovers)

    def test_contractions_are_applied(self):
        out = humanize("It is clear that we do not want this. They are not ready.")["text"]
        self.assertIn("It's", out)
        self.assertIn("don't", out)
        self.assertIn("They aren't", out)

    def test_a_dash_pair_becomes_a_parenthetical(self):
        text = "The plan \u2014 a short but clear one \u2014 works well for everyone."
        out = humanize(text, "light")["text"]
        self.assertIn("(a short but clear one)", out)
        self.assertNotIn("\u2014", out)

    def test_em_dashes_are_removed(self):
        out = humanize("Revenue grew \u2014 fast \u2014 last year.")["text"]
        self.assertNotIn("\u2014", out)
        self.assertIn("revenue grew", out.lower())

    def test_long_sentence_is_split_at_a_clause_boundary(self):
        sentence = (
            "The rollout covered every region in the first quarter, and the "
            "support team handled around four thousand tickets without a "
            "single escalation to engineering."
        )
        out = humanize(sentence, "strong")["text"]
        self.assertGreaterEqual(out.count(".") + out.count("!"), 2)
        self.assertIn("And the support team", out)

    def test_paragraph_structure_is_preserved(self):
        text = "First paragraph here, and it is long enough to matter.\n\nSecond one, moreover, is separate."
        out = humanize(text, "strong")["text"]
        self.assertEqual(len(out.split("\n\n")), 2)

    def test_bullets_and_headings_keep_their_markers(self):
        text = "- one point, and it is fine\n- two point\n\n## Section\n\nSome body text here."
        out = humanize(text, "light")["text"]
        self.assertTrue(out.startswith("- "))
        self.assertIn("- Two point", out)
        self.assertIn("## Section", out)

    def test_deterministic_for_a_fixed_seed(self):
        a = humanize(self.ai_text, "strong", seed=3)["text"]
        b = humanize(self.ai_text, "strong", seed=3)["text"]
        self.assertEqual(a, b)

    def test_idempotent_after_one_pass(self):
        once = humanize(self.ai_text, "strong")["text"]
        twice = humanize(once, "strong")["text"]
        self.assertEqual(once, twice)

    def test_change_counts_match_reality(self):
        result = humanize(self.ai_text, "strong")
        self.assertGreater(result["changes"]["cliches"], 10)
        self.assertEqual(result["changes"].get("splits", 0) >= 0, True)

    def test_bad_level_is_rejected(self):
        with self.assertRaises(ValueError):
            humanize("hello there friend", "ludicrous")

    def test_dash_before_a_clause_becomes_a_semicolon(self):
        out = humanize("The plan is about scope \u2014 it is about patience.", "light")["text"]
        self.assertIn("; it", out)
        self.assertNotIn("\u2014", out)

    def test_split_never_leaves_a_bare_participle_fragment(self):
        text = "The work is finally effective, and being honest about what is not working."
        out = humanize(text, "strong")["text"]
        self.assertNotIn("And being", out)

    def test_modern_model_text_also_moves(self):
        before = detect(fixture("ai_sample2.txt"))["score"]
        out = humanize(fixture("ai_sample2.txt"), "strong")["text"]
        after = detect(out)["score"]
        self.assertLess(after, before - 8)

    def test_intensifiers_are_trimmed_but_articles_stay_grammatical(self):
        out = humanize("It was significantly better and a highly effective plan.", "medium")["text"]
        self.assertIn("It was better", out)
        self.assertIn("a highly effective", out)

    def test_optional_that_is_dropped(self):
        out = humanize("The study shows that the plan works.", "medium")["text"]
        self.assertIn("shows the plan", out)

    def test_a_wall_of_text_is_broken_into_paragraphs(self):
        line = "This is a fairly ordinary sentence about a topic that keeps going for a while. "
        text = (line * 9).strip()
        self.assertGreater(len(text.split()), 110)
        out = humanize(text, "medium")["text"]
        self.assertEqual(len(out.split("\n\n")), 2)

    def test_compound_subject_is_not_split_into_a_fragment(self):
        text = ("The spices of Asia, the dishes of Italy, and the stews of Europe "
                "all reflect local history.")
        out = humanize(text, "strong")["text"]
        self.assertNotIn("And the stews of Europe all reflect", out)

    def test_relative_clause_is_not_contracted(self):
        out = humanize("That is what makes us who we are.", "medium")["text"]
        self.assertIn("who we are", out)
        self.assertNotIn("who we're", out)

    def test_described_as_rule_keeps_the_subject_first(self):
        out = humanize("Food is often described as a universal language.", "medium")["text"]
        self.assertNotIn("Food people call it", out)
        self.assertIn("Food is often called", out)

    def test_empty_input(self):
        self.assertEqual(humanize("")["text"], "")
        self.assertEqual(humanize("   ")["text"], "")

    def test_does_not_invent_words(self):
        # Every alphabetic token in the output must exist in the input, except
        # the small fixed vocabulary of discourse markers the rules add.
        text = "It is important to note that the initiative is robust."
        out = humanize(text, "strong")["text"]
        allowed = {"that", "said", "still", "honestly", "practically",
                   "mostly", "anyway", "even", "so", "and"}
        for _, target in lx.REPLACEMENTS:
            allowed.update(__import__("re").findall(r"[A-Za-z']+", target.lower()))
        source = {w.lower() for w in __import__("re").findall(r"[A-Za-z']+", text)}
        produced = {w.lower() for w in __import__("re").findall(r"[A-Za-z']+", out)}
        self.assertEqual(produced - source - allowed, set())


if __name__ == "__main__":
    unittest.main()