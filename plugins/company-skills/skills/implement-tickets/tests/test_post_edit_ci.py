"""Exercise the CI decision through the command used by the session."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "post_edit_ci.py"


class PostEditCI(unittest.TestCase):
    def decide(self, runs, *, expected=("validate",), current_head="abc",
               before_write="2026-12-17T08:00:00Z", provider_date=None):
        request = {
            "head": "abc",
            "currentHead": current_head,
            "beforeWrite": before_write,
            "expected": expected,
            "baseline": {"validate": [1]},
            "runs": runs,
        }
        if provider_date is not None:
            request["providerDate"] = provider_date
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

    def test_provider_date_sets_cutoff_when_the_host_clock_is_fast(self):
        run = {
            "check": "validate", "id": 2, "createdAt": "2026-12-17T08:00:01Z",
            "status": "completed", "conclusion": "success",
        }
        self.assertEqual(self.decide([run], before_write="2026-12-17T08:00:04.250Z",
                                     provider_date="Thu, 17 Dec 2026 08:00:00 GMT"),
                         {"state": "passed", "waitingFor": []})


    def test_freshness_at_provider_timestamp_precision(self):
        cases = (
            ("baseline run in checkpoint second", 1, "08:00:00Z", "pending"),
            ("baseline run after checkpoint", 1, "08:00:01Z", "pending"),
            ("new run in earlier second", 2, "07:59:59Z", "pending"),
            ("new run in checkpoint second", 2, "08:00:00Z", "failed"),
            ("new run before checkpoint at millisecond precision", 2, "08:00:00.249Z", "pending"),
            ("new run in checkpoint millisecond", 2, "08:00:00.250Z", "failed"),
            ("new run after checkpoint", 2, "08:00:01Z", "failed"),
        )
        for name, run_id, created_at, state in cases:
            with self.subTest(name=name):
                run = {
                    "check": "validate", "id": run_id, "createdAt": f"2026-12-17T{created_at}",
                    "status": "completed", "conclusion": "failure",
                }
                self.assertEqual(
                    self.decide([run], before_write="2026-12-17T08:00:00.250500Z"),
                    {"state": state, "waitingFor": ["validate"] if state == "pending" else []},
                )
