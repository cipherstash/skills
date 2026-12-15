"""Exercise the installed helper with REST records, including unrequested PRs."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/review-fix-loop/scripts/pr_order.py"


def pr(number, base, head, stack=None, fork="org/repo"):
    return {"number": number, "base": {"ref": base, "repo": {"full_name": "org/repo"}},
            "head": {"ref": head, "repo": {"full_name": fork}}, "stack": stack}


class OrderTest(unittest.TestCase):
    def check(self, records, requested, ready, waiting, blocked, head_gone=()):
        def ids(numbers):
            return [f"org/repo#{n}" for n in numbers]

        result = subprocess.run([sys.executable, SCRIPT, *ids(requested)], input=json.dumps(records),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(ready=ids(ready), waiting=ids(waiting),
                                                         blocked=ids(blocked), headGone=ids(head_gone)))

    def test_missing_head_stops_its_pr_and_blocks_higher_stack_members(self):
        lower = pr(1, "main", "a", {"number": 7, "position": 1})
        lower["head"]["repo"] = None
        higher = pr(2, "dev", "b", {"number": 7, "position": 2})
        self.check([lower, higher, pr(3, "main", "c")], [1, 2, 3], [3], [], [2], head_gone=[1])

    def test_indirect(self):
        records = [pr(3, "b", "c"), pr(2, "a", "b"), pr(1, "main", "a")]
        self.check(records, [3, 1], [1], [3], [])
        self.check(records, [3], [3], [], [])

    def test_cycle_and_descendant(self):
        self.check([pr(1, "b", "a"), pr(2, "a", "b"), pr(3, "b", "c"), pr(4, "main", "d")],
                   [1, 3, 4], [4], [], [1, 3])

    def test_ambiguous(self):
        self.check([pr(1, "main", "a"), pr(2, "dev", "a"), pr(3, "a", "b")], [3], [], [], [3])

    def test_stack_and_unrelated_fork(self):
        self.check([pr(1, "main", "a", {"number": 7, "position": 1}, "fork/repo"),
                    pr(2, "dev", "b", {"number": 7, "position": 2}), pr(3, "a", "c")],
                   [1, 2, 3], [1, 3], [2], [])

    def test_duplicate_records_fail_before_dispatch(self):
        record = pr(1, "main", "a")
        result = subprocess.run([sys.executable, SCRIPT, "org/repo#1"], input=json.dumps([record, record]),
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate", result.stderr)
        self.assertEqual(result.stdout, "")
