import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import trial


class IntervalTests(unittest.TestCase):
    def test_marker_records_effective_interval_and_helper_result(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            script = folder / "wait_ci.py"
            script.write_text(
                "import argparse, json\n"
                "def parse_args(argv):\n"
                "    parser = argparse.ArgumentParser()\n"
                "    parser.add_argument('--interval', type=float, default=10)\n"
                "    return parser.parse_args(argv)\n"
                "def main(argv):\n"
                "    args = parse_args(argv)\n"
                "    time.sleep(args.interval)\n"
                "    print(json.dumps(dict(result='passed', polls=2, waitedSeconds=12.5, head='sha')))\n"
                "    return 0\n"
            )
            trace = folder / "trace.jsonl"
            command = [str(trace), "wait-ci", "verification", "observer", str(script)]
            with (patch.object(trial.time, "sleep") as sleep,
                  patch.object(trial.time, "time", return_value=1234),
                  contextlib.redirect_stdout(io.StringIO())):
                self.assertEqual(trial.mark(command), 0)
                self.assertEqual(trial.mark(command + ["--interval=15"]), 0)
                self.assertEqual(trial.mark(["--interval", "10", *command, "--interval=15"]), 0)
                self.assertEqual(trial.mark(["--interval", "20", *command, "--interval", "10"]), 0)
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [10, 15, 10, 20])
            rows = [json.loads(line) for line in (folder / "polls.jsonl").read_text().splitlines()]
            self.assertEqual([row.pop("interval") for row in rows], [10, 15, 10, 20])
            self.assertEqual(rows, [
                dict(label="observer", status="passed", polls=2, waitedSeconds=12.5,
                     head="sha", exitCode=0, observedEpoch=1234)
            ] * 4)
