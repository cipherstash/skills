"""Competing publishers use the same GitHub pending slot."""
import contextlib
import io
import json
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_find_attestation import OTHER, PINNED, SCRIPT, attestation, review

sys.path.insert(0, str(SCRIPT.parent))
from _github import pull_from_url
import find_attestation as lookup
import publish_attestation as posting

PULL = pull_from_url("https://example.org/o/r/pull/7")
ACCOUNT = "cipherstash-agent"


class PendingGitHub:
    """The fixture stages one pending review per account and releases the slot on submission."""

    def __init__(self):
        self.reviews = []
        self.events = []
        self.wait_for_submission = None
        self.submitted = threading.Event()
        self.lose_create_response = False
        self.lose_submit_response = False
        self.lock = threading.Lock()

    def entries(self, pull, kind):
        with self.lock:
            return [dict(item) for item in self.reviews] if kind == "reviews" else []

    def get(self, host, path):
        if path == PULL.path:
            return {"head": {"sha": PINNED}}
        return next(item for item in self.entries(PULL, "reviews") if path.endswith(f"/{item['id']}"))

    def gh(self, api, method_flag, method, endpoint, host_flag, host, *args):
        if self.wait_for_submission == threading.current_thread().name and endpoint.endswith("/reviews"):
            if not self.submitted.wait(timeout=5):
                raise AssertionError("winner never submitted")
        with self.lock:
            self.events.append((method, endpoint))
            if method == "DELETE":
                self.reviews[:] = [item for item in self.reviews if not endpoint.endswith(f"/{item['id']}")]
                return {}
            payload = json.loads(Path(args[1]).read_text())
            if endpoint.endswith("/reviews"):
                if any(item["state"] == "PENDING" for item in self.reviews):
                    raise posting.GhError("one pending review per account (HTTP 422)")
                assert "event" not in payload
                draft = review(len(self.reviews) + 1, body=payload["body"], state="PENDING")
                self.reviews.append(draft)
                if self.lose_create_response:
                    raise posting.GhError("i/o timeout")
                return dict(draft)
            assert payload["event"] == "COMMENT"
            draft = next(item for item in self.reviews if endpoint.endswith(f"/{item['id']}/events"))
            assert draft["state"] == "PENDING"
            draft["state"] = "COMMENTED"
            self.submitted.set()
            if self.lose_submit_response:
                raise posting.GhError("i/o timeout")
            return dict(draft)


class Publication(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.payload = Path(scratch, "review.json")
        self.payload.write_text(json.dumps({
            "body": attestation(extra="Reviewers: correctness\n"),
            "commit_id": PINNED,
            "event": "COMMENT",
            "comments": [],
        }))
        self.github = PendingGitHub()
        self.enterContext(patch.multiple(posting, gh=self.github.gh, get=self.github.get, entries=self.github.entries))

    def publish(self, kept=None):
        return posting.publish(PULL, self.payload, [], PINNED, OTHER, ACCOUNT, set(), kept)

    def test_cli_accepts_the_guarded_publication_command(self):
        args = ["--pr", "https://example.org/o/r/pull/7", "--reviewed", PINNED, "--base", OTHER,
                "--reviewers", "correctness", "--payload", str(self.payload)]
        output = io.StringIO()
        with patch.multiple(lookup, get=lambda host, endpoint: {"login": ACCOUNT}, entries=self.github.entries):
            with contextlib.redirect_stdout(output):
                self.assertEqual(posting.main(args, publisher=posting.publish), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["posted"]["id"], 1)
        self.assertEqual(result["login"], ACCOUNT)
        self.assertEqual(result["reviews_before"], [])

    def test_both_saw_a_miss_but_only_one_submits(self):
        initial_miss = threading.Barrier(2)

        def contender(late):
            if late:
                self.github.wait_for_submission = threading.current_thread().name
            initial_miss.wait(timeout=5)
            return self.publish()

        with ThreadPoolExecutor(max_workers=2) as executor:
            winner = executor.submit(contender, False)
            late = executor.submit(contender, True)
            self.assertEqual(winner.result()["posted"]["id"], 1)
            self.assertEqual(late.result()["review"]["id"], 1)
        self.assertEqual([item["state"] for item in self.github.reviews], ["COMMENTED"])
        self.assertEqual([call[1] for call in self.github.events if call[1].endswith("/events")],
                         [f"{PULL.path}/reviews/1/events"])
        self.assertEqual(self.github.events[-1], ("DELETE", f"{PULL.path}/reviews/2"))

    def test_existing_pending_review_is_never_submitted_or_deleted(self):
        self.github.reviews.append(review(7, state="PENDING"))
        self.assertIn("draft_rejected", self.publish())
        self.assertEqual(self.github.events, [("POST", f"{PULL.path}/reviews")])
        self.assertEqual(self.github.reviews[0]["state"], "PENDING")

    def test_lost_create_response_preserves_the_pending_draft(self):
        self.github.lose_create_response = True
        with self.assertRaisesRegex(posting.GhError, "timeout"):
            self.publish()
        self.assertEqual(self.github.events, [("POST", f"{PULL.path}/reviews")])
        self.assertEqual(self.github.reviews[0]["state"], "PENDING")

    def test_lost_submit_response_reuses_the_exact_review_id(self):
        self.github.lose_submit_response = True
        self.assertEqual(self.publish()["posted"]["id"], 1)
        self.assertEqual(len(self.github.events), 2)

    def test_draft_missing_requested_reviewer_cannot_publish(self):
        with self.assertRaises(posting.InputError):
            self.publish({"correctness", "spec"})
        self.assertEqual(self.github.events, [])
