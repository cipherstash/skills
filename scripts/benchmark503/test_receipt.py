import json
from pathlib import Path
import tempfile
import unittest

from receipt import measure


class ReceiptTest(unittest.TestCase):
    def record(self, concurrent=False):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def rows(name, data):
                (root/name).write_text("".join(json.dumps([t*10**9,*rest])+"\n" for t,*rest in data))
            rows("trace.jsonl", [[2,"handoff","ci-complete","point"],
                                [3,"handoff","coordinator-receipt","point"],
                                [9,"handoff","resolver-dispatch","point"]])
            def event(t, name, step, kind="command_execution"):
                return [t, dict(type="item."+step, item=dict(type=kind,id=name))]
            events = [event(1,"observer","started")]
            if concurrent:
                events.append(event(1,"other","started"))
            rows("transcript.jsonl", events+[event(4,"observer","completed"),
                                              event(6,"next","started","tool_call")])
            return measure(root)

    def test_shell_marker_cannot_preempt_return(self):
        data = self.record()
        self.assertEqual(data["completion_to_return"], 2)
        self.assertEqual(data["return_to_next_action"], 2)
        self.assertEqual(data["return_to_dispatch"], 5)

    def test_ambiguous_command_is_unknown(self):
        self.assertIsNone(self.record(True)["return_to_dispatch"])
