"""Tests for scripts/build_guides.py, which renders the generated guides from templates/.

Each test copies the script into a temporary checkout and runs its command line there, as a contributor and CI do.
"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import jinja2


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/build_guides.py"
GUIDE = "golang-practices/references/checks.md"
TEMPLATE = f"templates/skills/{GUIDE}"
OUTPUT = f"plugins/company-skills/skills/{GUIDE}"


def comment(template):
    return (
        f"<!-- Generated from {template} in cipherstash/skills by scripts/build_guides.py. "
        "Edit the template, then run python3 scripts/build_guides.py. -->\n\n"
    )


class Checkout:
    def __init__(self, test):
        temp = tempfile.TemporaryDirectory()
        test.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "scripts").mkdir()
        shutil.copy(SCRIPT, self.root / "scripts/build_guides.py")

    def write(self, files):
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def read(self, name):
        return (self.root / name).read_bytes().decode("utf-8")

    def run(self, *args, root=None):
        """Run the build in this checkout, or in root, a copy of it such as a clone."""
        root = root or self.root
        return subprocess.run(
            [sys.executable, str(root / "scripts/build_guides.py"), *args],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in sorted(self.root.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        }


class BuildTests(unittest.TestCase):
    def test_build_writes_the_mirrored_guide_with_its_source_comment(self):
        checkout = Checkout(self)
        checkout.write({TEMPLATE: "# Go check suite\n\nRun the checks.\n"})
        result = checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(checkout.read(OUTPUT), comment(TEMPLATE) + "# Go check suite\n\nRun the checks.\n")

    def test_an_include_on_its_own_line_renders_its_text_in_place(self):
        checkout = Checkout(self)
        checkout.write({
            TEMPLATE: '# Go check suite\n\nIntro.\n\n{% include "includes/policy.md" %}\n\nAfter.\n',
            "templates/includes/policy.md": "- rule one\n- rule two\n",
        })
        result = checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            checkout.read(OUTPUT), comment(TEMPLATE) + "# Go check suite\n\nIntro.\n\n- rule one\n- rule two\n\nAfter.\n"
        )
        # An include is not an entry point: nothing is written for it.
        self.assertEqual(
            sorted(name for name in checkout.snapshot() if name.startswith("plugins/")), [OUTPUT]
        )

    def test_an_include_without_a_final_newline_still_ends_its_line(self):
        checkout = Checkout(self)
        checkout.write({
            TEMPLATE: '# Go check suite\n\n{% include "includes/policy.md" %}\n- after\n',
            "templates/includes/policy.md": "- rule one\n- rule two",
        })
        result = checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            checkout.read(OUTPUT), comment(TEMPLATE) + "# Go check suite\n\n- rule one\n- rule two\n- after\n"
        )
        result = checkout.run("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_an_include_with_crlf_endings_keeps_its_own_final_newline(self):
        checkout = Checkout(self)
        checkout.write({
            TEMPLATE: '# Go check suite\n\n{% include "includes/policy.md" %}\n- after\n',
            "templates/includes/policy.md": "- rule one\r\n- rule two\r\n",
        })
        result = checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            checkout.read(OUTPUT), comment(TEMPLATE) + "# Go check suite\n\n- rule one\n- rule two\n- after\n"
        )

    def test_the_source_comment_names_the_repository_that_holds_the_template(self):
        # The guide is read where scripts/ and templates/ do not exist, so the comment says where they live.
        checkout = Checkout(self)
        checkout.write({TEMPLATE: "# Go check suite\n"})
        self.assertEqual(checkout.run().returncode, 0)
        first_line = checkout.read(OUTPUT).splitlines()[0]
        self.assertIn(f"{TEMPLATE} in cipherstash/skills", first_line)

    def test_a_template_with_frontmatter_keeps_the_frontmatter_first(self):
        skill = "templates/skills/golang-practices/SKILL.md"
        output = "plugins/company-skills/skills/golang-practices/SKILL.md"
        frontmatter = "---\nname: golang-practices\ndescription: Go.\n---\n"
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                checkout = Checkout(self)
                checkout.write({skill: (frontmatter + "\n# Go\n").replace("\n", newline)})
                result = checkout.run()
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                # Jinja2 renders every line ending as LF.
                self.assertEqual(checkout.read(output), frontmatter + "\n" + comment(skill) + "# Go\n")
                result = checkout.run("--check")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

                (checkout.root / skill).unlink()
                result = checkout.run("--check")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f"orphaned: {output} names {skill}", result.stderr)

    def test_a_second_build_writes_the_same_bytes(self):
        checkout = Checkout(self)
        checkout.write({
            TEMPLATE: '# Go check suite\n\n{% include "includes/policy.md" %}\n',
            "templates/includes/policy.md": "Policy: café, `code`, and a trailing space \n",
        })
        self.assertEqual(checkout.run().returncode, 0)
        first = checkout.snapshot()
        self.assertEqual(checkout.run().returncode, 0)
        self.assertEqual(checkout.snapshot(), first)


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.checkout = Checkout(self)
        self.checkout.write({
            TEMPLATE: "# Go check suite\n\nText.\n",
            TS_TEMPLATE: "# TypeScript check suite\n\nText.\n",
            # A hand-written guide beside the generated ones is neither generated nor orphaned.
            "plugins/company-skills/skills/golang-practices/references/testing.md": "# Testing\n",
        })
        result = self.checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def check(self):
        """Run the check, assert it wrote nothing, and return its result."""
        before = self.checkout.snapshot()
        result = self.checkout.run("--check")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.checkout.snapshot(), before)
        return result

    def test_fresh_guides_pass(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_missing_guide_fails_and_is_named(self):
        (self.checkout.root / OUTPUT).unlink()
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"missing: {OUTPUT}", result.stderr)
        self.assertNotIn(TS_OUTPUT, result.stderr)

    def test_a_stale_guide_fails_and_is_named(self):
        self.checkout.write({TS_TEMPLATE: "# TypeScript check suite\n\nNew text.\n"})
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"stale: {TS_OUTPUT}", result.stderr)
        self.assertNotIn(f"stale: {OUTPUT}", result.stderr)

    def test_a_hand_edited_guide_is_stale(self):
        self.checkout.write({OUTPUT: self.checkout.read(OUTPUT) + "Hand edit.\n"})
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"stale: {OUTPUT}", result.stderr)

    def test_every_problem_is_named_in_one_run(self):
        (self.checkout.root / OUTPUT).unlink()
        self.checkout.write({TS_TEMPLATE: "# TypeScript check suite\n\nNew text.\n"})
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"missing: {OUTPUT}", result.stderr)
        self.assertIn(f"stale: {TS_OUTPUT}", result.stderr)

    def test_the_failure_says_how_to_fix_it(self):
        (self.checkout.root / OUTPUT).unlink()
        self.assertIn("python3 scripts/build_guides.py", self.check().stderr)


class OrphanTests(unittest.TestCase):
    def setUp(self):
        self.checkout = Checkout(self)
        self.checkout.write({TEMPLATE: "# Go check suite\n\nText.\n", TS_TEMPLATE: "# TypeScript check suite\n"})
        self.assertEqual(self.checkout.run().returncode, 0)
        # The author removes a template but leaves its generated guide behind.
        (self.checkout.root / TS_TEMPLATE).unlink()

    def test_check_names_the_orphaned_guide_and_writes_nothing(self):
        before = self.checkout.snapshot()
        result = self.checkout.run("--check")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"orphaned: {TS_OUTPUT}", result.stderr)
        self.assertIn(TS_TEMPLATE, result.stderr)
        self.assertEqual(self.checkout.snapshot(), before)

    def test_build_reports_the_orphan_and_leaves_it_for_the_author(self):
        result = self.checkout.run()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"orphaned: {TS_OUTPUT}", result.stderr)
        self.assertTrue((self.checkout.root / TS_OUTPUT).exists(), "the build deleted an orphaned guide")

    def test_retiring_the_orphan_by_hand_clears_it(self):
        # The author either deletes the guide or turns it into a hand-written one by removing the source comment.
        text = self.checkout.read(TS_OUTPUT)
        self.checkout.write({TS_OUTPUT: text.removeprefix(comment(TS_TEMPLATE))})
        result = self.checkout.run("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class HandWrittenGuideTests(unittest.TestCase):
    """A template added at the path of a hand-written guide does not replace that guide."""

    def setUp(self):
        self.checkout = Checkout(self)
        self.checkout.write({
            TEMPLATE: "# Go check suite\n\nTemplate text.\n",
            TS_TEMPLATE: "# TypeScript check suite\n",
            OUTPUT: "# Go check suite\n\nHand-written text.\n",
        })

    def test_both_modes_name_the_guide_and_write_nothing(self):
        for args in ((), ("--check",)):
            with self.subTest(args=args):
                before = self.checkout.snapshot()
                result = self.checkout.run(*args)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn(f"hand-written: {OUTPUT}", result.stderr)
                self.assertEqual(self.checkout.snapshot(), before)

    def test_a_guide_without_the_comment_line_is_hand_written_even_if_it_mentions_it(self):
        self.checkout.write({OUTPUT: "# Go check suite\n\n" + comment(TEMPLATE)})
        result = self.checkout.run()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"hand-written: {OUTPUT}", result.stderr)


class UsageTests(unittest.TestCase):
    def test_an_unknown_argument_is_a_usage_error_and_writes_nothing(self):
        checkout = Checkout(self)
        checkout.write({TEMPLATE: "# Go check suite\n"})
        before = checkout.snapshot()
        result = checkout.run("--chekc")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(checkout.snapshot(), before)

    def test_without_jinja2_it_says_how_to_install_it(self):
        # A None entry in sys.modules makes `import jinja2` raise ImportError.
        code = (
            "import runpy, sys; sys.modules['jinja2'] = None; "
            f"runpy.run_path({str(SCRIPT)!r}, run_name='__main__')"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("python3 -m pip install jinja2==", result.stderr)


TS_TEMPLATE ="templates/skills/typescript-practices/references/checks.md"
TS_OUTPUT = "plugins/company-skills/skills/typescript-practices/references/checks.md"


class RenderFailureTests(unittest.TestCase):
    def setUp(self):
        self.checkout = Checkout(self)
        # Both outputs are stale, so a build that wrote either one would change it.
        self.checkout.write({
            TEMPLATE: "# Go check suite\n\nNew text.\n",
            OUTPUT: comment(TEMPLATE) + "# Go check suite\n\nOld text.\n",
            TS_OUTPUT: comment(TS_TEMPLATE) + "# TypeScript check suite\n\nOld text.\n",
        })

    def assert_fails_untouched(self, args, *diagnostics):
        before = self.checkout.snapshot()
        result = self.checkout.run(*args)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        for diagnostic in diagnostics:
            self.assertIn(diagnostic, result.stderr)
        self.assertEqual(self.checkout.snapshot(), before)

    def test_a_missing_include_names_the_template_and_the_include_and_writes_nothing(self):
        self.checkout.write({TS_TEMPLATE: '# TypeScript check suite\n\n{% include "includes/gone.md" %}\n'})
        for args in ((), ("--check",)):
            with self.subTest(args=args):
                self.assert_fails_untouched(
                    args, f"{TS_TEMPLATE}: missing include includes/gone.md"
                )

    def test_a_missing_include_inside_an_include_names_the_include_that_uses_it(self):
        self.checkout.write({
            TS_TEMPLATE: '# TypeScript check suite\n\n{% include "includes/policy.md" %}\n',
            "templates/includes/policy.md": 'Policy.\n\n{% include "includes/gone.md" %}\n',
        })
        self.assert_fails_untouched((), "templates/includes/policy.md: missing include includes/gone.md")

    def test_a_template_error_names_the_template_and_line_and_writes_nothing(self):
        self.checkout.write({TS_TEMPLATE: "# TypeScript check suite\n\n{% if %}\n"})
        self.assert_fails_untouched((), f"{TS_TEMPLATE}:3:")

    def test_templates_that_are_not_utf8_are_each_named_and_nothing_is_written(self):
        latin1 = "# Check suite\n\nCaf\u00e9.\n".encode("latin-1")
        (self.checkout.root / TEMPLATE).write_bytes(latin1)
        (self.checkout.root / TS_TEMPLATE).parent.mkdir(parents=True, exist_ok=True)
        (self.checkout.root / TS_TEMPLATE).write_bytes(latin1)
        for args in ((), ("--check",)):
            with self.subTest(args=args):
                self.assert_fails_untouched(args, f"error: {TEMPLATE}", f"error: {TS_TEMPLATE}")

    def test_an_include_that_is_not_utf8_is_named(self):
        self.checkout.write({TS_TEMPLATE: '# TypeScript check suite\n\n{% include "includes/policy.md" %}\n'})
        (self.checkout.root / "templates/includes").mkdir(parents=True, exist_ok=True)
        (self.checkout.root / "templates/includes/policy.md").write_bytes("Caf\u00e9.\n".encode("latin-1"))
        self.assert_fails_untouched((), "templates/includes/policy.md")

    def test_an_undefined_value_fails_instead_of_rendering_empty(self):
        self.checkout.write({TS_TEMPLATE: "# TypeScript check suite\n\n{{ policy }}\n"})
        self.assert_fails_untouched((), f"{TS_TEMPLATE}:3:", "'policy' is undefined")


class RepositoryTests(unittest.TestCase):
    def test_both_check_guides_are_generated_from_their_templates(self):
        for skill in ("golang-practices", "typescript-practices"):
            with self.subTest(skill=skill):
                template = f"templates/skills/{skill}/references/checks.md"
                self.assertTrue((REPO / template).is_file(), f"{template} is missing")
                guide = (REPO / f"plugins/company-skills/skills/{skill}/references/checks.md").read_text("utf-8")
                self.assertTrue(guide.startswith(comment(template)), f"{skill}'s checks.md has no source comment")

    def test_the_committed_guides_are_fresh(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--check"], cwd=REPO, capture_output=True, text=True, timeout=60
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


TRIGGERS = "templates/includes/check-suite-triggers.md"
SKILLS_WITH_TRIGGERS = ("golang-practices", "typescript-practices")


class SharedGitInstructionsTest(unittest.TestCase):
    def test_callers_render_the_shared_git_instructions(self):
        language_targets = [f"{lang}-review/references/target.md" for lang in ("golang", "rust", "typescript")]
        author = "authoring-pull-requests/SKILL.md"
        stack = "authoring-pull-requests/references/stack.md"
        workers = "implement-tickets/references/agent-briefs.md"
        github = "using-github/SKILL.md"
        vanta = "vanta-remediate/SKILL.md"
        callers = {
            "github-prerequisite": [
                f"{skill}/SKILL.md" for skill in (
                    "review-pr", "review-post", "review-audit", "review-cross-check",
                    "review-fix", "review-fix-loop", "review-resolve", "vanta-remediate",
                )
            ],
            "git-signatures": [author, stack, workers, github, vanta],
            "git-push": [author, workers, github, vanta],
            "git-lease": [author, stack, "authoring-pull-requests/references/rest.md", workers, github],
            "github-transport": [github, workers, "linking-github-issues/SKILL.md",
                                 "authoring-pull-requests/references/pr-body.md", "filing-github-issues/SKILL.md"],
            "github-write": ["authoring-pull-requests/references/pr-body.md", "filing-github-issues/SKILL.md"],
            "github-wording": [author, "filing-github-issues/SKILL.md", "linking-github-issues/SKILL.md"],
            "review-target-pr-and-branch": language_targets,
            "review-target-worktree": language_targets,
            "review-target-local": language_targets,
        }
        for include, paths in callers.items():
            for path in paths:
                with self.subTest(include=include, path=path):
                    template = (REPO / "templates/skills" / path).read_text()
                    self.assertIn('{% include "includes/' + include + '.md" %}', template.splitlines())


WORDING = "templates/includes/github-wording.md"
SKILLS_WITH_WORDING = ("authoring-pull-requests", "filing-github-issues", "linking-github-issues")


class SharedGitHubWordingTests(unittest.TestCase):
    """Filing, linking and pull request authoring take the GitHub wording rules from one include."""

    def test_the_include_covers_each_visibility_outcome(self):
        lines = (REPO / WORDING).read_text("utf-8").splitlines()
        for outcome in (
            "  - `false`: the repository is public. Name it, and use `owner/repo#N` for its issues and pull requests.",
            "  - `true`: the repository is private. Leave its name out.",
            "  - A 404 or any other error: you cannot check, so the visibility is unknown. Leave the name out.",
            "  When a name is left out, go on with the rest of the text. In your report, outside GitHub, name each reference or link you did not write and why.",
        ):
            with self.subTest(outcome=outcome):
                self.assertIn(outcome, lines)

    def test_each_skill_renders_the_rules_once_and_states_no_copy_of_its_own(self):
        rule = "**Never** name a private repository anywhere on GitHub"
        for skill in SKILLS_WITH_WORDING:
            with self.subTest(skill=skill):
                guide = (REPO / f"plugins/company-skills/skills/{skill}/SKILL.md").read_text("utf-8")
                self.assertEqual(guide.count(rule), 1)
                self.assertIn("## GitHub wording", guide)
                self.assertNotIn("Wording rules in the filing-github-issues skill", guide)

    def test_pull_request_body_guidance_points_at_the_shared_rules(self):
        body = (REPO / "plugins/company-skills/skills/authoring-pull-requests/references/pr-body.md").read_text("utf-8")
        self.assertIn("(../SKILL.md#github-wording)", body)
        self.assertNotIn("filing-github-issues", body)

    def test_closing_guidance_uses_the_shared_github_wording(self):
        closure = 'include "includes/github-issue-closure.md"'
        wording = 'include "includes/github-wording.md"'
        for path in (REPO / "templates").rglob("*.md"):
            text = path.read_text("utf-8")
            if closure in text:
                with self.subTest(path=path):
                    self.assertTrue(wording in text or "#github-wording)" in text)

    def test_authoring_owns_issue_closing_guidance(self):
        body = (REPO / "plugins/company-skills/skills/authoring-pull-requests/references/pr-body.md").read_text("utf-8")
        self.assertIn("Write `Closes owner/repo#N` only when that repository is public", body)
        self.assertIn("use `Refs #N` and report that the issue remains unlinked", body)
        self.assertIn("then read it back to verify the change", body)
        self.assertNotIn("linking-github-issues", body)

    def test_closing_guidance_says_the_bottom_pull_request_carries_the_stacks_closing_lines(self):
        body = (REPO / "plugins/company-skills/skills/authoring-pull-requests/references/pr-body.md").read_text("utf-8")
        rule = next((p for p in body.split("\n\n") if p.startswith("In a stack built by `implement-tickets`")), "")
        for text in ("bottom pull request", "every verified ticket in the stack", "merges together from its top",
                     "Merging the bottom pull request alone would close the other tickets early",
                     "on the default branch", "the separate feature pull request into the default branch has the closing lines"):
            with self.subTest(text=text):
                self.assertIn(text, rule)

    def test_closing_guidance_asks_for_the_work_and_the_merge_order_on_any_stack_that_merges_from_its_top(self):
        body = (REPO / "plugins/company-skills/skills/authoring-pull-requests/references/pr-body.md").read_text("utf-8")
        rule = next((p for p in body.split("\n\n") if p.startswith("On any stack that merges from its top")), "")
        for text in ("names the pull request that contains each such issue's work", "says that the stack merges from its top"):
            with self.subTest(text=text):
                self.assertIn(text, rule)
        self.assertRegex(rule, r"from the bottom[^.]*put each closing line on the pull request that contains the work")

    def test_a_filing_back_link_names_a_repository_only_when_it_is_public(self):
        guide = (REPO / "plugins/company-skills/skills/filing-github-issues/SKILL.md").read_text("utf-8")
        cases = (REPO / "plugins/company-skills/skills/filing-github-issues/tests/prompts.md").read_text("utf-8")
        for text in (
            "Cross-reference another repository with the full `owner/repo#N` form only when that repository is public",
            "On a related issue in the same repository, name the new issue as `#N`.",
            "On a related issue in another repository, name it as `owner/repo#N` only when the new issue's repository is public.",
            "When it is private, or its visibility is unknown, post no back-link there, and name that related issue and why in the report.",
        ):
            with self.subTest(text=text):
                self.assertIn(text, guide)
        self.assertNotIn("post a short comment that names the new issue (`owner/repo#N`)", guide)
        self.assertIn("posts no back-link on a related issue in a public repository", cases)
        self.assertNotIn("so links work from both sides", guide)
        self.assertNotIn("a back-link comment is posted on each related issue,", cases)


class TargetResolutionTests(unittest.TestCase):
    def test_issue_and_review_entry_points_render_their_repository_rule(self):
        for skill in ("filing-github-issues", "linking-github-issues", "authoring-pull-requests",
                      "review-pr", "review-post", "review-audit", "review-cross-check",
                      "review-fix", "review-fix-loop", "review-resolve", "using-github", "vanta-remediate"):
            with self.subTest(skill=skill):
                template = (REPO / "templates/skills" / skill / "SKILL.md").read_text()
                self.assertIn('{% include "includes/repo-resolution.md" %}', template)

    def test_language_reviews_and_push_readback_compose_the_common_checks(self):
        includes = REPO / "templates/includes"
        target = (includes / "review-target-pr-and-branch.md").read_text()
        self.assertIn('{% include "includes/repo-resolution.md" %}', target)
        for name in ("review-target-pr-and-branch.md", "review-target-worktree.md", "git-push.md"):
            with self.subTest(name=name):
                self.assertIn('{% include "includes/verify-head.md" %}', (includes / name).read_text())


class SharedTriggerPolicyTests(unittest.TestCase):
    """The Go and TypeScript check guides take their trigger rules from one shared include."""

    def test_each_check_template_includes_the_shared_trigger_rules_once(self):
        line = f'{{% include "{TRIGGERS.removeprefix("templates/")}" %}}'
        for skill in SKILLS_WITH_TRIGGERS:
            with self.subTest(skill=skill):
                template = (REPO / f"templates/skills/{skill}/references/checks.md").read_text("utf-8")
                self.assertEqual(template.splitlines().count(line), 1, f"{skill}'s template must include {TRIGGERS}")

    def test_one_edit_to_the_shared_rules_changes_both_guides(self):
        checkout = Checkout(self)
        shutil.copytree(REPO / "templates", checkout.root / "templates")
        result = checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        outputs = [f"plugins/company-skills/skills/{skill}/references/checks.md" for skill in SKILLS_WITH_TRIGGERS]
        before = {output: checkout.read(output) for output in outputs}

        # Render the shared Markdown without the include's Jinja comment.
        environment = jinja2.Environment(trim_blocks=True, keep_trailing_newline=True)
        original = environment.from_string(checkout.read(TRIGGERS)).render()
        self.assertTrue(original.strip())

        # Rephrase the rule without changing when a trigger counts.
        edited = "- runs for pull requests. A trigger with a path filter counts only when a changes job fails closed;\n"
        if edited == original:
            edited = edited.replace("runs for pull requests", "runs on `pull_request`")
        checkout.write({TRIGGERS: edited})
        result = checkout.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for output in outputs:
            with self.subTest(output=output):
                self.assertEqual(before[output].count(original), 1)
                self.assertEqual(checkout.read(output), before[output].replace(original, edited, 1))

    def test_contributing_says_where_to_edit_the_rules_and_what_the_pr_carries(self):
        contributing = (REPO / "CONTRIBUTING.md").read_text("utf-8")
        self.assertIn(f"`{TRIGGERS}`", contributing)
        for skill in SKILLS_WITH_TRIGGERS:
            self.assertIn(f"`plugins/company-skills/skills/{skill}/references/checks.md`", contributing)
        # Go's guide now states the path-filter rule, so CONTRIBUTING.md no longer says it is silent on it.
        self.assertNotIn("does not yet state every case, such as path-filtered triggers", contributing)


class SharedChecksRuleTests(unittest.TestCase):
    """Every skill that checks a change states one rule: local tests for the change, the full suite in CI."""

    def test_each_skill_renders_the_shared_checks_rule_once(self):
        rule = (REPO / "templates/includes/checks.md").read_text("utf-8")
        for guide in ("review-fix/references/checks.md", "review-fix-loop/SKILL.md", "authoring-pull-requests/SKILL.md"):
            with self.subTest(guide=guide):
                template = (REPO / "templates/skills" / guide).read_text("utf-8")
                self.assertEqual(template.splitlines().count('{% include "includes/checks.md" %}'), 1)
                rendered = (REPO / "plugins/company-skills/skills" / guide).read_text("utf-8")
                self.assertEqual(rendered.count(rule), 1)


if __name__ == "__main__":
    unittest.main()
