"""Exercise the CI decision through the command used by the session."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "post_edit_ci.py"


class PostEditCI(unittest.TestCase):
    def decide(self, runs, *, expected=("validate",), current_head="abc"):
        request = {
            "head": "abc",
            "currentHead": current_head,
            "beforeWrite": "2026-12-17T08:00:00Z",
            "expected": expected,
            "baseline": {"validate": [1]},
            "runs": runs,
        }
        result = subprocess.run(
            [sys.executable, str(SCRIPT)], input=json.dumps(request),
            text=True, capture_output=True, check=True,
        )
        return json.loads(result.stdout)

    def test_delayed_run_on_same_head_does_not_reuse_green(self):
        earlier = {
            "check": "validate", "id": 1, "createdAt": "2026-12-17T07:59:00Z",
            "status": "completed", "conclusion": "success",
        }
        self.assertEqual(self.decide([earlier]), {"state": "pending", "waitingFor": ["validate"]})
        fresh = {**earlier, "id": 2, "createdAt": "2026-12-17T08:00:30Z", "status": "queued"}
        self.assertEqual(self.decide([earlier, fresh]), {"state": "pending", "waitingFor": ["validate"]})
        self.assertEqual(self.decide([earlier, {**fresh, "status": "completed"}]),
                         {"state": "passed", "waitingFor": []})

    def test_failure_is_visible_even_while_another_check_is_missing(self):
        failed = {
            "check": "validate", "id": 2, "createdAt": "2026-12-17T08:00:30Z",
            "status": "completed", "conclusion": "failure",
        }
        self.assertEqual(self.decide([failed], expected=("validate", "lint")),
                         {"state": "failed", "waitingFor": ["lint"]})

    def test_moving_head_invalidates_even_a_fresh_success(self):
        fresh = {
            "check": "validate", "id": 2, "createdAt": "2026-12-17T08:00:30Z",
            "status": "completed", "conclusion": "success",
        }
        self.assertEqual(self.decide([fresh], current_head="def"),
                         {"state": "unverified", "waitingFor": []})

    def test_known_no_edit_triggers_differs_from_unknown_configuration(self):
        self.assertEqual(self.decide([], expected=[]), {"state": "not triggered", "waitingFor": []})
        self.assertEqual(self.decide([], expected=None), {"state": "unknown", "waitingFor": []})

    def test_late_visible_run_created_before_edit_is_still_old(self):
        old = {
            "check": "validate", "id": 3, "createdAt": "2026-12-17T07:59:45Z",
            "status": "completed", "conclusion": "success",
        }
        self.assertEqual(self.decide([old]), {"state": "pending", "waitingFor": ["validate"]})
