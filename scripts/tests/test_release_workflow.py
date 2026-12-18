"""Tests that releases are made by release-please, and that CI checks what release-please needs (ADR 0022).

scripts/tests/test_check_pr_title.py and scripts/tests/test_check_release_version.py test what each command decides.
These tests check that the `validate` job runs both commands on every pull request, that the release workflow runs
release-please with the release GitHub App's token, and that release-please's config matches the plugin.
"""

import importlib.util
import json
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import yaml

import language_drift


REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("validate", REPO / "scripts/validate.py")
validate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate)

VALIDATE = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text())
JOB = VALIDATE["jobs"]["validate"]
STEPS = JOB["steps"]
RELEASE = yaml.safe_load((REPO / ".github/workflows/release.yml").read_text())
CONFIG = json.loads((REPO / "release-please-config.json").read_text())
RELEASE_MANIFEST = json.loads((REPO / ".release-please-manifest.json").read_text())
PACKAGE = validate.PLUGIN_PATH
TITLE_COMMAND = "python3 scripts/check_pr_title.py"
VERSION_COMMAND = 'python3 scripts/check_release_version.py "$BASE" "$HEAD_BRANCH"'
PINNED = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def triggers(workflow):
    # PyYAML reads the bare key `on` as the boolean true.
    return workflow.get("on", workflow.get(True))


def step_running(command):
    matches = [step for step in STEPS if command in (step.get("run") or "")]
    if len(matches) != 1:
        raise AssertionError(f"want one validate step that runs {command}, found {len(matches)}")
    return matches[0]


def uses(steps, action):
    matches = [step for step in steps if (step.get("uses") or "").startswith(f"{action}@")]
    if len(matches) != 1:
        raise AssertionError(f"want one step that uses {action}, found {len(matches)}")
    return matches[0]


class ValidateJobTests(unittest.TestCase):
    def test_runs_on_every_pull_request_with_no_path_or_branch_filter(self):
        self.assertEqual(language_drift.trigger_problems(VALIDATE, "validate"), [])

    def test_runs_again_when_a_title_or_base_is_edited(self):
        # The default activity types leave out edited, which GitHub sends when a pull request's title or base
        # changes. Without it, fixing a title, or retargeting a stacked pull request to main, keeps the old result.
        types = (triggers(VALIDATE)["pull_request"] or {}).get("types")
        self.assertEqual(types, ["opened", "synchronize", "reopened", "edited"], msg="pull_request activity types")

    def test_body_edit_run_records_evidence_for_the_verified_write(self):
        record = step_running("GITHUB_EVENT_PATH")
        upload = uses(STEPS, "actions/upload-artifact")
        self.assertEqual(record.get("if"), "${{ github.event_name == 'pull_request' && github.event.action == 'edited' }}")
        self.assertEqual(upload.get("if"), "${{ steps.pr-body-edit.outputs.recorded == 'true' }}")
        self.assertEqual(upload["with"]["name"], "pr-body-edit-${{ github.run_attempt }}")
        self.assertEqual(upload["with"]["path"], "${{ runner.temp }}/pr-body-edit.json")
        pr = {
            "number": 508,
            "head": {"sha": "head"},
            "base": {"ref": "main", "sha": "base"},
            "body": "Café\r\n\r\nCloses #500\r\n",
            "updated_at": "2026-12-17T08:00:01Z",
        }

        def digest(body):
            return sha256(body.encode("utf-8")).hexdigest()

        cases = (
            ("description edit", {"body": {"from": None}}, {
                "pr": 508, "head": "head", "base": pr["base"], "updatedAt": pr["updated_at"],
                "beforeBodySha256": digest(""), "afterBodySha256": digest(pr["body"]),
            }),
            ("description replacement", {"body": {"from": "Café\r\n"}}, {
                "pr": 508, "head": "head", "base": pr["base"], "updatedAt": pr["updated_at"],
                "beforeBodySha256": digest("Café\r\n"), "afterBodySha256": digest(pr["body"]),
            }),
            ("title edit", {"title": {"from": "Original title"}}, None),
            ("base edit", {"base": {"ref": {"from": "feature"}}}, None),
        )
        for name, changes, expected in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                event_path = Path(tmp) / "event.json"
                event_path.write_text(json.dumps({"pull_request": pr, "changes": changes}))
                outputs = Path(tmp) / "outputs"
                subprocess.run(
                    ["bash", "-e", "-c", record["run"]], check=True, cwd=tmp,
                    env={**os.environ, "GITHUB_EVENT_PATH": str(event_path),
                         "GITHUB_OUTPUT": str(outputs), "RUNNER_TEMP": tmp},
                )
                evidence = Path(tmp) / "pr-body-edit.json"
                self.assertEqual(json.loads(evidence.read_text()) if evidence.exists() else None, expected)
                self.assertEqual(outputs.read_text() if outputs.exists() else None,
                                 "recorded=true\n" if expected else None)

    def test_the_version_bump_check_is_gone(self):
        self.assertFalse((REPO / "scripts/check_version_bump.py").exists())
        for step in STEPS:
            self.assertNotIn("check_version_bump", step.get("run") or "")

    def test_each_check_runs_only_on_pull_requests_and_after_a_failed_step(self):
        # On a push to main there is no title or base, and a failed step must not hide these checks' results.
        for command in (TITLE_COMMAND, VERSION_COMMAND):
            with self.subTest(command=command):
                self.assertEqual(
                    step_running(command).get("if"), "${{ !cancelled() && github.event_name == 'pull_request' }}"
                )

    def test_passes_the_title_through_the_environment(self):
        # Through env, not an expression in the script, so a title is never run as shell.
        step = step_running(TITLE_COMMAND)
        self.assertEqual(step.get("env"), {"TITLE": "${{ github.event.pull_request.title }}"})
        self.assertNotIn("${{", step["run"])

    def test_passes_the_base_and_head_branches_through_the_environment(self):
        step = step_running(VERSION_COMMAND)
        self.assertEqual(step.get("env"), {"BASE": "${{ github.base_ref }}", "HEAD_BRANCH": "${{ github.head_ref }}"})
        self.assertNotIn("${{", step["run"])

    def test_fetches_the_base_before_the_version_check(self):
        run = step_running(VERSION_COMMAND)["run"]
        fetch = 'git fetch --no-tags origin "+refs/heads/$BASE:refs/remotes/origin/$BASE"'
        self.assertIn(fetch, run)
        self.assertLess(run.index(fetch), run.index(VERSION_COMMAND))

    def test_checks_out_the_history_the_version_check_needs(self):
        # The command compares with the merge base of the base and the pull request, so it needs their history.
        checkout = uses(STEPS, "actions/checkout")
        self.assertEqual(checkout.get("with", {}).get("fetch-depth"), 0)

    def test_does_not_ignore_either_checks_exit_status(self):
        # Without their conditions, which test_each_check_runs_only_on_pull_requests_and_after_a_failed_step checks:
        # exit_problems fails any condition but ${{ !cancelled() }}, and these steps must also skip pushes.
        steps = [
            {key: value for key, value in step_running(command).items() if key != "if"}
            for command in (TITLE_COMMAND, VERSION_COMMAND)
        ]
        only = {**VALIDATE, "jobs": {"validate": {**JOB, "steps": steps}}}
        self.assertEqual(language_drift.exit_problems(only, "validate"), [])


class ReleaseWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.job = RELEASE["jobs"]["release-please"]
        self.steps = self.job["steps"]

    def test_runs_on_each_push_to_main_only(self):
        self.assertEqual(triggers(RELEASE), {"push": {"branches": ["main"]}})

    def test_runs_one_release_at_a_time_without_cancelling_one(self):
        self.assertEqual(RELEASE.get("concurrency"), {"group": "release", "cancel-in-progress": False})

    def test_gives_github_token_no_permissions(self):
        # release-please acts with the App's token, so a Release PR it opens starts the validate workflow, which a
        # pull request opened with GITHUB_TOKEN would not.
        self.assertEqual(RELEASE.get("permissions"), {})
        self.assertNotIn("permissions", self.job)

    def test_pins_every_action_to_a_commit(self):
        for step in self.steps:
            with self.subTest(step=step.get("uses")):
                self.assertRegex(step.get("uses") or "", PINNED)

    def test_creates_a_token_from_the_release_app(self):
        token = uses(self.steps, "actions/create-github-app-token")
        self.assertEqual(token.get("id"), "app-token")
        self.assertEqual(
            token.get("with"),
            {
                "client-id": "${{ vars.RELEASE_APP_CLIENT_ID }}",
                "private-key": "${{ secrets.RELEASE_APP_PRIVATE_KEY }}",
                "permission-contents": "write",
                "permission-pull-requests": "write",
            },
        )

    def test_runs_release_please_with_that_token_and_the_config_files(self):
        token = uses(self.steps, "actions/create-github-app-token")
        release = uses(self.steps, "googleapis/release-please-action")
        self.assertLess(self.steps.index(token), self.steps.index(release))
        self.assertEqual(
            release.get("with"),
            {
                "token": "${{ steps.app-token.outputs.token }}",
                "config-file": "release-please-config.json",
                "manifest-file": ".release-please-manifest.json",
            },
        )


class ReleasePleaseConfigTests(unittest.TestCase):
    def setUp(self):
        self.package = CONFIG["packages"][PACKAGE]

    def test_releases_only_the_company_skills_plugin(self):
        self.assertEqual(list(CONFIG["packages"]), [PACKAGE])

    def test_tags_read_v_and_the_version(self):
        self.assertEqual(CONFIG.get("release-type"), "simple")
        self.assertIs(CONFIG.get("include-component-in-tag"), False)
        self.assertIs(CONFIG.get("bump-minor-pre-major"), True)

    def test_writes_the_changelog_inside_the_plugin(self):
        self.assertEqual(self.package.get("changelog-path"), "CHANGELOG.md")

    def test_raises_the_version_in_every_plugin_manifest(self):
        files = self.package.get("extra-files")
        self.assertEqual([entry["type"] for entry in files], ["json"] * len(validate.MANIFESTS))
        self.assertEqual([entry["jsonpath"] for entry in files], ["$.version"] * len(validate.MANIFESTS))
        self.assertEqual([f"{PACKAGE}/{entry['path']}" for entry in files], list(validate.MANIFESTS))

    def test_starts_from_a_commit_on_main(self):
        self.assertRegex(CONFIG.get("bootstrap-sha", ""), r"^[0-9a-f]{40}$")

    def test_shows_features_fixes_and_docs_and_hides_the_other_types(self):
        sections = {entry["type"]: entry for entry in CONFIG["changelog-sections"]}
        visible = {kind: entry["section"] for kind, entry in sections.items() if not entry.get("hidden")}
        self.assertEqual(
            visible, {"feat": "Features", "fix": "Bug Fixes", "docs": "Documentation", "revert": "Reverts"}
        )
        hidden = {kind for kind, entry in sections.items() if entry.get("hidden") is True}
        self.assertEqual(hidden, {"chore", "test", "ci", "refactor", "build", "style", "perf"})

    def test_the_release_manifest_holds_the_plugins_version(self):
        # release-please raises both together, so they differ only when someone changed one by hand.
        versions = {json.loads((REPO / path).read_text())["version"] for path in validate.MANIFESTS}
        self.assertEqual(RELEASE_MANIFEST, {PACKAGE: versions.pop()})
        self.assertEqual(versions, set())


def section(text, heading, level="##"):
    """Return the body of the Markdown section under heading, up to the next heading of the same level."""
    return text.split(f"\n{level} {heading}\n", 1)[1].split(f"\n{level} ", 1)[0]


def glossary_entry(term):
    text = (REPO / "GLOSSARY.md").read_text(encoding="utf-8")
    return text.split(f"\n**{term}**:\n", 1)[1].split("\n\n", 1)[0]


class ReleaseDocsTests(unittest.TestCase):
    def test_an_adr_records_that_release_please_makes_releases(self):
        adrs = sorted((REPO / "docs/adr").glob("*-releases-are-made-by-release-please.md"))
        self.assertEqual(len(adrs), 1)
        text = adrs[0].read_text(encoding="utf-8")
        for decision in ("squash", "release-please--", "code-improver", "#release", "--ref release"):
            with self.subTest(decision=decision):
                self.assertIn(decision, text)

    def test_adr_0012_says_its_version_bump_check_is_superseded(self):
        text = (REPO / "docs/adr/0012-content-checks-gate-every-pull-request.md").read_text(encoding="utf-8")
        self.assertIn("Superseded in part", text)
        self.assertIn("releases-are-made-by-release-please.md", text)

    def test_contributing_says_how_to_release(self):
        releases = section((REPO / "CONTRIBUTING.md").read_text(encoding="utf-8"), "Releases")
        for text in ("Release PR", "`feat`", "`fix`", "`docs`", "Never change the version by hand",
                     "`version_bump: false`", "`scripts/check_release_version.py`", "`scripts/check_pr_title.py`"):
            with self.subTest(text=text):
                self.assertIn(text, releases)
        self.assertNotIn("check_version_bump", releases)

    def test_the_content_checks_list_the_new_checks(self):
        checks = section((REPO / "CONTRIBUTING.md").read_text(encoding="utf-8"), "Content checks")
        self.assertIn("**Pull request title**", checks)
        self.assertIn("**Release version**", checks)
        self.assertNotIn("**Version bump**", checks)
        entry = glossary_entry("Content check")
        self.assertIn("release version check", entry)
        self.assertNotIn("version bump check", entry)

    def test_the_glossary_defines_release_and_release_pr(self):
        self.assertIn("v<version>", glossary_entry("Release"))
        self.assertIn("_Avoid_: Version bump", glossary_entry("Release"))
        self.assertIn("release-please", glossary_entry("Release PR"))
        self.assertIn("_Avoid_: Feature PR, version bump PR", glossary_entry("Release PR"))

    def test_the_feature_pr_carries_no_bump(self):
        entry = glossary_entry("Feature PR")
        self.assertNotIn("version bump", entry)
        self.assertIn("A feature PR is not a release PR.", entry)
        self.assertNotIn("release PR", entry.split("_Avoid_:", 1)[1])


if __name__ == "__main__":
    unittest.main()
