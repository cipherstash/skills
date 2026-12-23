import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import poll_report


S = 10**9


def write_run(root, name, label="pushed-head", interval=10, polls=3, reads_per_poll=3, labelled=True):
    run = root / name
    run.mkdir(parents=True)
    (run / "verified.json").write_text(json.dumps({"complete": True}))
    (run / "seconds.json").write_text(json.dumps({"wall": 600.0, "excluding_ci": 400.0}))
    (run / "handoff.json").write_text(json.dumps({"durations": {"ci_complete_to_resolver_dispatch": 12.5}, "errors": []}))
    rows = [[0, "verification", "publisher-snapshot", "start"], [1 * S, "verification", "publisher-snapshot", "end"],
            [100 * S, "verification", label, "start"]]
    now = 100 * S
    reads = 0
    for poll in range(1, polls + 1):
        for _ in range(reads_per_poll):
            reads += 1
            read_label = f"{label}-read-{reads}" if labelled else f"poll-{reads}"
            rows += [[now, "github-read", read_label, "start"], [now + S, "github-read", read_label, "end"]]
            now += S
        rows += [[now, "ci-wait", f"{label}-sleep-{poll}", "start"], [now + interval * S, "ci-wait", f"{label}-sleep-{poll}", "end"]]
        now += interval * S
    rows += [[now, "github-read", "other-read-1", "start"], [now + S, "github-read", "other-read-1", "end"],
             [now + S, "verification", label, "end"]]
    (run / "trace.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    return run


def write_root(root, baseline="abc", candidate="abc", **kwargs):
    (root / "config.json").write_text(json.dumps({"fixtures": [516], "revisions": {"baseline": baseline, "candidate": candidate}}))
    for arm, interval in (("baseline", 10), ("candidate", 20)):
        for run in (1, 2, 3):
            write_run(root, f"516-{arm}-{run}", interval=interval, **kwargs)


class PollReportTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def run_main(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = poll_report.main([str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_observer_metrics(self):
        run = write_run(self.root, "516-baseline-1")
        data = poll_report.load_run(run)
        self.assertEqual(data["observer_label"], "pushed-head")
        self.assertEqual(data["reads"], 9)
        self.assertEqual(data["observer_sleep"], 30)
        self.assertEqual(data["observer_elapsed"], 40)
        self.assertEqual(data["observer_non_sleep"], 10)
        self.assertEqual(data["sleep_interval"], 10)
        self.assertEqual(data["ci_to_dispatch"], 12.5)

    def test_unlabelled_reads_are_not_counted_as_zero(self):
        run = write_run(self.root, "516-baseline-1", labelled=False)
        self.assertIsNone(poll_report.load_run(run)["reads"])

    def test_overlapping_waits_are_counted_once(self):
        self.assertEqual(poll_report.union_seconds([(0, 10 * S), (5 * S, 12 * S), (20 * S, 21 * S)]), 13)

    def test_report_medians(self):
        write_root(self.root)
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("| Sleep (s) | 30.0 | 60.0 | 30.0 |", out)
        self.assertIn("| Observer requests | 9 | 9 | 0 |", out)
        self.assertIn("| CI to dispatch (s) | 12.5 | 12.5 | 0.0 |", out)
        self.assertIn("Detection lag is not measured", out)

    def test_refuses_different_revisions(self):
        write_root(self.root, baseline="abc", candidate="def")
        code, out, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("different revisions", err)

    def test_refuses_missing_run(self):
        write_root(self.root)
        for path in (self.root / "516-candidate-3").iterdir():
            path.unlink()
        (self.root / "516-candidate-3").rmdir()
        code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("516-candidate-3", err)

    def test_refuses_incomplete_run(self):
        write_root(self.root)
        (self.root / "516-baseline-2" / "verified.json").write_text(json.dumps({"complete": False}))
        code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("verified.json", err)

    def test_refuses_run_without_observer_wait(self):
        run = self.root / "516-baseline-1"
        write_run(self.root, "516-baseline-1")
        (run / "trace.jsonl").write_text(json.dumps([0, "verification", "x", "start"]) + "\n"
                                         + json.dumps([S, "verification", "x", "end"]) + "\n")
        with self.assertRaisesRegex(poll_report.ReportError, "ci-wait"):
            poll_report.load_run(run)


if __name__ == "__main__":
    unittest.main()
