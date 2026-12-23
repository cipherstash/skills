import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run


class RunTests(unittest.TestCase):
    def test_expected_tips_require_full_unique_sha(self):
        sha = "a" * 40
        self.assertEqual(run.expected_tips([f"515={sha}"]), {515: sha})
        for values in (["515=aaaaaaa"], [f"515={sha}", f"515={sha}"]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                run.expected_tips(values)

    def test_even_a_reset_fixture_requires_the_supplied_tip(self):
        _, seed, codes = run.FIXTURES[515]
        ids = {"PRRT_kwDOUksfi87" + code for code in codes}
        with patch.object(run, "head", return_value=seed), patch.object(run, "threads", return_value=ids):
            with self.assertRaises(ValueError):
                run.fixture_state(515, "a" * 40)
            self.assertEqual(run.fixture_state(515, seed), (True, set()))

    def test_resume_uses_verified_evidence_and_rejects_gaps(self):
        config = {"fixtures": [515, 516], "expected_tips": {"515": "a" * 40, "516": "b" * 40}}
        with TemporaryDirectory() as folder:
            root = Path(folder)

            def mark(name):
                output = root/name
                output.mkdir()
                (output/"verified.json").write_text('{"complete":true}')
                (output/"evidence.json").write_text(json.dumps({"head": "c" * 40}))

            mark("515-baseline-1")
            pending, tips = run.pending_trials(root, config)
            self.assertEqual(pending[0], (515, "candidate", 1))
            self.assertEqual(tips, {515: "c" * 40, 516: "b" * 40})
            mark("515-candidate-2")
            with self.assertRaises(ValueError):
                run.pending_trials(root, config)
