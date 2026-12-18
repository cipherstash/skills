"""Check that the verdict checks accept evidence for every kind of finding a verifier judges.

A production failure is settled by evidence about the failure. A test gap or convention has failure scenario
`n/a`, so it is settled by evidence about the assertion or the written rule.
"""

import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills"

# (guide, kind of finding, phrases of which the Evidence section must contain at least one)
CASES = (
    ("review-audit/references/check-verdicts.md", "production failure", ("removed the failure",)),
    ("review-audit/references/check-verdicts.md", "test gap", ("assertion now exists", "now asserts")),
    ("review-audit/references/check-verdicts.md", "convention", ("complies",)),
    ("review-fix/references/refuted-check.md", "production failure", ("impossible",)),
    ("review-fix/references/refuted-check.md", "test gap", ("already asserts",)),
    ("review-fix/references/refuted-check.md", "convention", ("complies",)),
    ("review-fix/references/refuted-check.md", "inapplicable rule", ("does not apply",)),
)


def evidence(path):
    text = re.sub(r"\s+", " ", (SKILLS / path).read_text(encoding="utf-8"))
    return text.split("## Evidence", 1)[1].split("##", 1)[0]


class GapVerdicts(unittest.TestCase):
    def test_evidence_check_accepts_each_kind_of_finding(self):
        for path, kind, phrases in CASES:
            with self.subTest(path=path, kind=kind):
                section = evidence(path)
                self.assertTrue(any(p in section for p in phrases), f"{path} Evidence names none of {phrases}")


if __name__ == "__main__":
    unittest.main()
