"""Exercise the published reservation command across invocations."""

import fcntl
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/review-fix-loop/scripts/reserve.py"


class ReservationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for run in ("original", "resume", "other"):
            path = self.root / run
            path.mkdir()
            (path / "checkpoint.json").write_text(json.dumps(dict(
                target="https://github.com/example/project/pull/1", run=run,
                original="original", cap=2, reservations=[], decisions=["pending"])))

    def reserve(self, run, number, success=True):
        result = subprocess.run([sys.executable, SCRIPT, self.root / "original", run, str(number), "finding"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)

    def test_resume_of_resume_preserves_immediate_predecessor(self):
        for run, predecessor in (("original", None), ("resume", "original"), ("other", "resume")):
            path = self.root / run / "checkpoint.json"
            data = json.loads(path.read_text())
            data["predecessorRunId"] = predecessor
            path.write_text(json.dumps(data))
        self.reserve("resume", 1)
        self.reserve("other", 2)
        checkpoint = json.loads((self.root / "other/checkpoint.json").read_text())
        self.assertEqual(checkpoint["predecessorRunId"], "resume")
        self.assertEqual(checkpoint["original"], "original")
        self.reserve("other", 3, False)

    def test_stale_round_and_cap(self):
        self.reserve("original", 1)
        self.reserve("resume", 1, False)
        self.reserve("resume", 2)
        self.reserve("other", 3, False)
        checkpoint = json.loads((self.root / "resume/checkpoint.json").read_text())
        self.assertEqual(checkpoint["decisions"], ["pending"])
        self.assertEqual(checkpoint["reservations"], [{"round": 2, "ids": ["finding"]}])

    def test_busy_lock_and_missing_registered_record(self):
        with (self.root / "original/allowance.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.reserve("resume", 1, False)
        self.reserve("resume", 1)
        (self.root / "resume/checkpoint.json").unlink()
        self.reserve("other", 2, False)
