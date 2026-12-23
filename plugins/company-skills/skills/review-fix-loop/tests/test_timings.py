import json
import subprocess
import sys
import unittest
from pathlib import Path


def measure(events, end, **fields):
    script = Path(__file__).resolve().parents[1] / "scripts" / "timings.py"
    data = dict(start=0, end=end, events=events, **fields)
    result = subprocess.run([sys.executable, script], input=json.dumps(data),
                            capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


class TimingTests(unittest.TestCase):
    def test_parallel_checks_and_ci_wait(self):
        result = measure([[1, "check", 1, 5], [1, "check", 2, 6],
                          [1, "ci", 6, 8]], 10)
        self.assertEqual(result["wall"], 10)
        self.assertEqual(result["excludingCI"], 8)
        self.assertEqual(result["rounds"]["1"]["check"], 5)
        self.assertEqual(result["overlap"], 3)

    def test_interrupted_agent_survives_resume(self):
        events = [[1, "agent", 2, None]]
        interrupted = measure(events, None)
        self.assertIsNone(interrupted["wall"])
        self.assertIsNone(interrupted["rounds"]["1"]["agent"])
        events[0][3] = 5
        resumed = measure(events, 7)
        self.assertEqual(resumed["rounds"]["1"]["launches"], 1)
        self.assertEqual(resumed["rounds"]["1"]["agent"], 3)

    def test_unknown_launch_count_is_scoped_to_round(self):
        events = [[1, "agent", None, None], [2, "agent", None, None]]
        rounds = measure(events, 10, unknownLaunchRounds=[1])["rounds"]
        self.assertIsNone(rounds["1"]["launches"])
        self.assertEqual(rounds["2"]["launches"], 1)

    def test_unknown_phase_fails(self):
        with self.assertRaises(subprocess.CalledProcessError):
            measure([[1, "checks", 1, 2]], 10)

    def test_outside_window_fails(self):
        for start, end in [(-1, 10), (0, 11), (None, -1), (11, None)]:
            with self.subTest(start=start, end=end):
                with self.assertRaises(subprocess.CalledProcessError):
                    measure([[1, "ci", start, end]], 10)

    def test_reversed_interval_after_unknown_boundary_fails(self):
        with self.assertRaises(subprocess.CalledProcessError):
            measure([[1, "check", None, 5], [1, "check", 6, 2]], 10)

    def test_unknown_launch_round_without_events_survives(self):
        rounds = measure([], 10, unknownLaunchRounds=[2])["rounds"]
        self.assertEqual(rounds, {"2": {"launches": None}})

    def test_invalid_round_fails_in_both_arrays(self):
        for value in [True, -1, 1.0, "1", None]:
            with self.subTest(value=value):
                with self.assertRaises(subprocess.CalledProcessError):
                    measure([[value, "agent", 1, 2]], 10)
                with self.assertRaises(subprocess.CalledProcessError):
                    measure([], 10, unknownLaunchRounds=[value])

    def test_invalid_run_and_event_timestamps_fail(self):
        for value in [True, "1", float("nan"), float("inf"), -float("inf")]:
            with self.subTest(value=value):
                with self.assertRaises(subprocess.CalledProcessError):
                    measure([], value)
                with self.assertRaises(subprocess.CalledProcessError):
                    measure([[0, "check", value, None]], None)

    def test_empty_objects_cannot_stand_in_for_arrays(self):
        with self.assertRaises(subprocess.CalledProcessError):
            measure({}, 10)
        with self.assertRaises(subprocess.CalledProcessError):
            measure([], 10, unknownLaunchRounds={})
