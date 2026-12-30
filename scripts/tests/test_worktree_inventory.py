import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = (Path(__file__).resolve().parents[2] /
          "plugins/company-skills/skills/implement-tickets/scripts/worktree_inventory.py")


class WorktreeInventoryTest(unittest.TestCase):
    def test_resume_after_publication_preserves_detached_and_dirty_checkouts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True,
                                               stderr=subprocess.PIPE).strip()

            git("init")
            git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "fixture")
            head = git("rev-parse", "HEAD")
            adopted, worker, unrelated, uncertain = (
                root / name for name in ("adopted", "worker", "unrelated", "uncertain"))
            git("worktree", "add", "-b", "adopted", str(adopted))
            for path in (worker, unrelated, uncertain):
                git("worktree", "add", "--detach", str(path))
            git("update-ref", "refs/remotes/origin/published", head)
            git("-C", str(worker), "-c", "user.name=Test", "-c", "user.email=test@example.org",
                "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "unpublished")
            worker_head = git("-C", str(worker), "rev-parse", "HEAD")
            dirty = adopted / "draft"
            dirty.write_text("keep")
            ledger = root / "progress.json"
            worker_record = json.loads(subprocess.check_output(
                ["python3", str(SCRIPT), "--record-worker", str(worker)], cwd=repo, text=True))
            ledger.write_text(json.dumps({
                "adoptedWorktrees": [{"path": str(adopted), "branch": "adopted"}],
                "workerWorktrees": [worker_record],
                "worktreesLeft": [{"path": str(worker)}],
                "initialWorktrees": [str(repo), str(unrelated)],
            }))

            def inventory():
                return json.loads(subprocess.check_output(
                    ["python3", str(SCRIPT), str(ledger)], cwd=repo, text=True))

            result = inventory()
            self.assertEqual(result, inventory())
            self.assertEqual(result["worktreesLeft"], [{
                "path": str(worker.resolve()), "ownership": "worker", "branch": None,
                "identity": worker_record["identity"], "commit": worker_head, "reason": "registered worker checkout",
            }])
            self.assertEqual(result["adoptedWorktrees"], [{
                "path": str(adopted.resolve()), "ownership": "adopted", "branch": "adopted",
                "commit": head, "reason": "adopted checkout has local changes",
            }])
            self.assertEqual([row["path"] for row in result["uncertainWorktrees"]],
                             [str(uncertain.resolve())])
            self.assertEqual(dirty.read_text(), "keep")
            self.assertTrue(unrelated.is_dir())
            self.assertEqual(git("-C", str(worker), "rev-parse", "HEAD"), worker_head)
            git("branch", "keep-worker-commit", worker_head)
            git("worktree", "remove", str(worker))
            self.assertEqual(inventory()["worktreesLeft"], [])
            git("worktree", "add", "--detach", str(worker), worker_head)
            replaced = inventory()
            self.assertEqual(replaced["worktreesLeft"], [])
            self.assertIn(str(worker.resolve()),
                          [row["path"] for row in replaced["uncertainWorktrees"]])

    def test_reports_hosted_path_missing_from_target_registry(self):
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            inventory = importlib.import_module("worktree_inventory").inventory
        path = Path("/outside/hosted").resolve()
        result = inventory({"hostedBuilds": {"622": {"path": str(path)}}}, [])
        self.assertEqual(result["worktreesLeft"], [])
        self.assertEqual([row["path"] for row in result["uncertainWorktrees"]], [str(path)])

    def test_missing_legacy_path_does_not_hide_registered_checkout(self):
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            inventory = importlib.import_module("worktree_inventory").inventory
        path = Path("/checkout").resolve()
        result = inventory({"worktreesLeft": [{}], "initialWorktrees": []},
                           [(path, {"HEAD": "tip"})])
        self.assertEqual([row["path"] for row in result["uncertainWorktrees"]], [None, str(path)])

    def test_status_disables_optional_index_writes(self):
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            module = importlib.import_module("worktree_inventory")
        path = Path("/adopted")
        with mock.patch.object(module, "git", return_value="") as git:
            module.inventory({"adoptedWorktrees": [{"path": str(path)}]},
                             [(path, {"HEAD": "tip"})])
            git.assert_called_once_with(path, "--no-optional-locks", "status", "--porcelain",
                                        "--untracked-files=all", "--ignore-submodules=none")
