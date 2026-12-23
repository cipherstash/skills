import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trial  # noqa: E402


class TrialTimingTest(unittest.TestCase):
    def test_verification_subtracts_only_the_union_of_intersecting_waits(self):
        rows = [
            [start * trial.NANOSECONDS, phase, label, event]
            for phase, label, first, last in (
                ("verification", "observer", 10, 25),
                ("verification", "overlapping-read", 13, 15),
                ("verification", "another-observer", 23, 30),
                ("ci-wait", "crossing-start", 9, 12),
                ("ci-wait", "inside", 11, 18),
                ("ci-wait", "crossing-end", 28, 34),
                ("ci-wait", "outside", 1, 3),
            )
            for start, event in ((first, "start"), (last, "end"))
        ]
        rows.append([29 * trial.NANOSECONDS, "handoff", "ci-complete", "point"])
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.jsonl"
            trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
            seconds, errors, counts = trial.summarize(trace, 0, 40 * trial.NANOSECONDS)
        self.assertEqual(errors, [])
        self.assertEqual(counts["verification"], 3)
        self.assertEqual(seconds["verification_raw"], 20)
        self.assertEqual(seconds["verification"], 10)
        self.assertEqual(seconds["ci-wait"], 17)
        self.assertEqual(seconds["excluding_ci"], 23)

    def test_wait_ci_observes_sleep_read_and_terminal_result(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "wait_ci.py"
            script.write_text(
                "import json, sys\n"
                "def main(argv):\n"
                "    time.sleep(0)\n"
                "    subprocess.run([sys.executable, '-c', 'pass'], check=True)\n"
                "    print(json.dumps({'result': argv[0]}))\n"
                "    return 0\n"
            )
            trace = Path(directory) / "trace.jsonl"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = trial.mark([
                    str(trace), "wait-ci", "verification", "observer", str(script), "passed",
                ])
            rows = [json.loads(line)[1:] for line in trace.read_text().splitlines()]
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), {"result": "passed"})
        self.assertEqual(rows, [
            ["verification", "observer", "start"],
            ["ci-wait", "observer-sleep-1", "start"],
            ["ci-wait", "observer-sleep-1", "end"],
            ["github-read", "observer-read-1", "start"],
            ["github-read", "observer-read-1", "end"],
            ["handoff", "ci-complete", "point"],
            ["verification", "observer", "end"],
        ])

    def test_repeated_label_requires_disjoint_pairs(self):
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder)/"trace.jsonl"
            for events, valid in [(["start","end","start","end"], True),
                                  (["start","start","end","end"], False)]:
                trace.write_text("".join(json.dumps([i,"agent","same",event])+"\n"
                                         for i,event in enumerate(events)))
                _, errors, counts = trial.summarize(trace, 0, 5)
                self.assertEqual(not errors, valid)
                self.assertEqual(counts["agent"], 2 if valid else 0)
