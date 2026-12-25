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
        self.check(2, {"p": LOWER}, B, "p", "--direct", "typo")

    def test_base_matches_direct_head_or_fresh_intervening_branch(self):
        for base, args, code in [(A, ["--direct", "p"], 0), (B, ["--direct", "p"], 1),
                                 (B, ["--branch", B], 0), (B, ["--branch", A], 1),
                                 (None, ["--branch", B], 1), ("bad", ["--branch", "bad"], 1)]:
            with self.subTest(base=base, args=args):
                self.check(code, {"p": LOWER}, base, "p", *args)

    def test_pr_ids_match_in_any_case(self):
        mixed, lower_id = "Org/Repo#1", "org/repo#1"
        stale = dict(LOWER, head=B)
        for name, key, row, requested, direct, code in [
                ("requested differs", lower_id, LOWER, mixed, lower_id, 0),
                ("key differs", mixed, LOWER, lower_id, lower_id, 0),
                ("direct differs", lower_id, LOWER, lower_id, mixed, 0),
                ("request as typed, facts as printed", lower_id, LOWER, mixed, mixed, 0),
                ("direct head still compared", lower_id, dict(LOWER, audited=B, head=B), lower_id, mixed, 1),
                ("lower state still checked", mixed, stale, lower_id, lower_id, 1)]:
            with self.subTest(name):
                result = self.check(code, {key: row}, A, requested, "--direct", direct)
                if code:
                    self.assertEqual([k.lower() for k in result["blocked"]], [lower_id])

    def test_keys_differing_only_in_case_are_rejected(self):
        self.check(2, {"Org/Repo#1": dict(LOWER, head=B), "org/repo#1": LOWER}, A,
                   "org/repo#1", "--direct", "org/repo#1")
