import json
from pathlib import Path
import subprocess
import tempfile
import unittest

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
            ledger.write_text(json.dumps({
                "adoptedWorktrees": [{"path": str(adopted), "branch": "adopted"}],
                "workerWorktrees": [{"path": str(worker)}],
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
                "commit": worker_head, "reason": "registered worker checkout",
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
