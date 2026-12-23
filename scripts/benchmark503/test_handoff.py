import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff  # noqa: E402

S = handoff.NANOSECONDS


def write(rows, extra=""):
    directory = tempfile.mkdtemp()
    path = Path(directory) / "trace.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows) + extra)
    return path


def points(**seconds):
    return [[int(value * S), "handoff", label.replace("_", "-"), "point"] for label, value in seconds.items()]


class SummarizeTest(unittest.TestCase):
    def test_report_before_dispatch(self):
        path = write(points(ci_complete=10, coordinator_receipt=12, report_start=15, report_end=20, resolver_dispatch=26))
        summary = handoff.summarize(path)
        self.assertEqual(summary["report_order"], "before_dispatch")
        self.assertEqual(summary["durations"]["ci_complete_to_receipt"], 2.0)
        self.assertEqual(summary["durations"]["receipt_to_report_start"], 3.0)
        self.assertEqual(summary["durations"]["report_preparation"], 5.0)
        self.assertEqual(summary["durations"]["receipt_to_resolver_dispatch"], 14.0)
        self.assertEqual(summary["durations"]["ci_complete_to_resolver_dispatch"], 16.0)
        self.assertEqual(summary["durations"]["receipt_to_first_action"], 3.0)
        self.assertEqual(summary["durations"]["report_dispatch_gap"], 6.0)
        self.assertEqual(set(summary["markers"].values()), {"present"})
        self.assertEqual(summary["errors"], [])
        json.dumps(summary)

    def test_report_after_dispatch(self):
        path = write(points(ci_complete=0, coordinator_receipt=1, resolver_dispatch=2, report_start=4, report_end=9))
        summary = handoff.summarize(path)
        self.assertEqual(summary["report_order"], "after_dispatch")
        self.assertEqual(summary["durations"]["receipt_to_resolver_dispatch"], 1.0)
        self.assertEqual(summary["durations"]["report_preparation"], 5.0)
        self.assertEqual(summary["durations"]["receipt_to_first_action"], 1.0)
        self.assertEqual(summary["durations"]["report_dispatch_gap"], 2.0)

    def test_report_overlapping_dispatch(self):
        path = write(points(ci_complete=0, coordinator_receipt=1, report_start=2, resolver_dispatch=3, report_end=5))
        summary = handoff.summarize(path)
        self.assertEqual(summary["report_order"], "overlapping")
        self.assertEqual(summary["durations"]["report_dispatch_gap"], 0.0)

    def test_missing_marker_is_unknown(self):
        path = write(points(ci_complete=0, report_start=2, report_end=3, resolver_dispatch=4))
        summary = handoff.summarize(path)
        self.assertEqual(summary["markers"]["coordinator-receipt"], "missing")
        self.assertIsNone(summary["durations"]["ci_complete_to_receipt"])
        self.assertIsNone(summary["durations"]["receipt_to_first_action"])
        self.assertEqual(summary["durations"]["ci_complete_to_resolver_dispatch"], 4.0)
        self.assertEqual(summary["report_order"], "before_dispatch")

    def test_repeated_marker_is_ambiguous(self):
        rows = points(ci_complete=0, coordinator_receipt=1, report_start=2, report_end=3, resolver_dispatch=4)
        rows.append([5 * S, "handoff", "resolver-dispatch", "point"])
        summary = handoff.summarize(write(rows))
        self.assertEqual(summary["markers"]["resolver-dispatch"], "ambiguous")
        self.assertIsNone(summary["durations"]["receipt_to_resolver_dispatch"])
        self.assertEqual(summary["report_order"], "unknown")
        self.assertIsNone(summary["durations"]["report_dispatch_gap"])

    def test_wrong_event_is_ambiguous(self):
        rows = points(ci_complete=0, coordinator_receipt=1)
        rows.append([2 * S, "handoff", "report-start", "start"])
        summary = handoff.summarize(write(rows))
        self.assertEqual(summary["markers"]["report-start"], "ambiguous")
        self.assertIsNone(summary["durations"]["receipt_to_report_start"])
        self.assertTrue(summary["errors"])

    def test_out_of_order_duration_is_unknown(self):
        path = write(points(coordinator_receipt=1, ci_complete=3, report_start=4, report_end=5, resolver_dispatch=6))
        summary = handoff.summarize(path)
        self.assertIsNone(summary["durations"]["ci_complete_to_receipt"])
        self.assertEqual(summary["durations"]["ci_complete_to_resolver_dispatch"], 3.0)
        self.assertIn("ci_complete_to_receipt: coordinator-receipt precedes ci-complete", summary["errors"])

    def test_report_end_before_start_leaves_order_unknown(self):
        path = write(points(ci_complete=0, coordinator_receipt=1, report_end=2, report_start=3, resolver_dispatch=4))
        summary = handoff.summarize(path)
        self.assertIsNone(summary["durations"]["report_preparation"])
        self.assertEqual(summary["report_order"], "unknown")

    def test_ignores_other_phases_and_reports_bad_rows(self):
        rows = points(ci_complete=0, coordinator_receipt=1, report_start=2, report_end=3, resolver_dispatch=4)
        rows += [[0, "ci-wait", "poll-1", "start"], [S, "ci-wait", "poll-1", "end"], [S, "handoff", "other", "point"]]
        summary = handoff.summarize(write(rows, extra="not json\n\n"))
        self.assertEqual(set(summary["markers"].values()), {"present"})
        self.assertEqual(len(summary["errors"]), 2)

    def test_empty_trace(self):
        summary = handoff.summarize(write([]))
        self.assertEqual(set(summary["markers"].values()), {"missing"})
        self.assertTrue(all(value is None for value in summary["durations"].values()))
        self.assertEqual(summary["report_order"], "unknown")


if __name__ == "__main__":
    unittest.main()
