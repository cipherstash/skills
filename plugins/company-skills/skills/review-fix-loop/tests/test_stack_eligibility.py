"""Eligibility of an upper PR after its requested lower loops finish."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "stack_eligibility.py"
A, B = "a" * 40, "b" * 40
LOWER = {"audited": A, "head": A, "result": "complete", "reasons": []}


class EligibilityTest(unittest.TestCase):
    def check(self, expected, lower, base=A, *args):
        run = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True,
                             input=json.dumps({"base": base, "lower": lower}))
        self.assertEqual(run.returncode, expected, run.stderr)
        return json.loads(run.stdout) if expected != 2 else None

    def test_only_listed_partial_reasons_pass(self):
        allowed = ["pre-existing", "ci-unrelated", "ci-untrusted", "ci-missing", "ci-incomplete",
                   "ci-inapplicable", "ci-running", "review-pending", "review-timeout", "review-eligibility-unknown"]
        for reason in allowed + ["open", "undecided", "ci-caused", "recovery", "conflict", "permission-unknown", "other"]:
            with self.subTest(reason=reason):
                row = dict(LOWER, result="partial", reasons=["pre-existing", reason])
                result = self.check(0 if reason in allowed else 1, {"p": row}, A, "p", "--direct", "p")
                if reason == "ci-running":
                    self.assertEqual(result["running"], ["p"])

    def test_every_requested_lower_must_pass(self):
        for row in [{}, dict(LOWER, head=B), dict(LOWER, audited=None), dict(LOWER, result="partial"),
                    dict(LOWER, result="unknown"), dict(LOWER, reasons=["open"])]:
            with self.subTest(row=row):
                result = self.check(1, {"p": row, "q": LOWER}, A, "p", "q", "--direct", "q")
                self.assertIn("p", result["blocked"])
        self.check(2, {"q": LOWER}, A, "p", "q", "--direct", "q")

    def test_base_matches_direct_head_or_fresh_intervening_branch(self):
        for base, args, code in [(A, ["--direct", "p"], 0), (B, ["--direct", "p"], 1),
                                 (B, ["--branch", B], 0), (B, ["--branch", A], 1),
                                 (None, ["--branch", B], 1), ("bad", ["--branch", "bad"], 1)]:
            with self.subTest(base=base, args=args):
                self.check(code, {"p": LOWER}, base, "p", *args)
