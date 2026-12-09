"""Tests that reviews run none of the change's code, as ADR 0017 says (ticket #264, spec #263).

CI is the complete record of a change's builds, checks, and tests. A review cites CI only as evidence for a finding, never runs the
change's tests, never builds it, and never runs its package scripts. Nothing grants that, so there is no yes to look
for. These tests read every review skill in the plugin, so the old rules cannot come back in any language, and check
that the shared text a contributor builds a review skill from states the rule.

The review-skill check is a tripwire, not a proof. It flags each sentence that names a command or phrase that runs
the change's code, unless the clause that names it says the review does not run it, or says it is CI's. Only a list
under a heading that says the review never runs it is let through whole.
"""

from pathlib import Path
import re
import unittest

from test_contributing_links import relative_links, section


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"
ADR_0002 = "docs/adr/0002-reviews-run-no-code-from-the-change-without-a-yes.md"
ADR_0017 = "docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md"
PROCESS = REPO / ".claude/skills/building-language-skills"

# Commands and phrases that run the change's code: its tests, its build, its package scripts, or an install of its
# dependencies. One list for every language, so a review skill in any language is held to it. Commands are matched in
# lowercase, as they are typed, so "a Go tool" in prose is the language, not `go tool`. Tool and phrase names that prose
# capitalises match in any case.
RUNS_CODE = [
    r"go (test|build|run|generate|tool)",
    r"make (test|build|check|all)",
    r"-coverprofile",
    r"(?i:coverage (profile|report))",
    r"(?i:race-enabled)",
    r"(?i:run(s|ning)? (the change's|its|the|their) (own )?tests)",
    r"(npm|pnpm|yarn|bun) (test|run|install|ci)",
    r"(?i:vitest)",
    r"(?i:publint)",
    r"(?i:attw)",
    r"tsc (-b|--build)",
    r"(?i:pytest)",
    r"(tox|nox)",
    r"pip install",
    r"uv (run|sync)",
    r"cargo (test|build|run|nextest|bench)",
]
# A match is a whole word that is not part of a package name or path, such as `@vitest/coverage-v8` or
# `@fast-check/vitest`: no `@`, `/`, letter, digit, `_` or `-` touches it on either side.
RUNS_CODE_RE = re.compile("|".join(f"(?<![@/\\w-])(?:{p})(?![/\\w-])" for p in RUNS_CODE))
# A package named beside its version, as in "`vitest` `5.1.1`" or "`vitest` at `5.1.1`", is not a command.
VERSION_AFTER_RE = re.compile(r"`?\s*(?:at\s+)?`v?\d+\.\d+")
# ADR 0017 lets a review fetch its check suite's own tools into `.<lang>-review-tools/`; that install is not the
# change's dependencies.
REVIEW_TOOLS_RE = re.compile(r"\.[a-z]+-review-tools\b")


def names_a_command(clause):
    """Return whether a clause names a command or phrase that runs the change's code."""
    if REVIEW_TOOLS_RE.search(clause):
        return False
    return any(not VERSION_AFTER_RE.match(clause, m.end()) for m in RUNS_CODE_RE.finditer(clause))

# A clause that names one of those may stay when it says the review does not run it, or that the result is CI's.
NOT_RUN_RE = re.compile(r"\b(never|not|no|none|nothing|cannot|neither|nor)\b|n't\b", re.I)
CI_RE = re.compile(r"\bCI\b|\bworkflows?\b", re.I)
# The one kind of heading whose list says what the review does not run, such as "Commands the review never runs".
NEVER_RUNS_HEADING_RE = re.compile(r"^#+ .*\bnever runs?\b", re.I)
# Code spans and command-line flags are left out before looking for a negation, though not for CI, so the "no" in `--no-save` is not one.
CODE_OR_FLAG_RE = re.compile(r"`[^`]*`|(?<![\w-])--?[A-Za-z][\w-]*")
# A comma-separated part that is only code spans, as in a list of commands, takes its clause from the part before it.
LIST_ITEM_RE = re.compile(r"^\s*(?:(?:and|or)\s+)?(?:`[^`]*`\s*(?:\([^)]*\))?\s*)+[.!?]?\s*$")

# The yes of ADR 0002, and the tests a review held back without one.
YES_RE = re.compile(r"\byes\b", re.I)
HELD_BACK_RE = re.compile(r"\b(held|hold|holds|holding)[- ]back\b", re.I)

# Wordings of ADR 0002's yes rule in shared text. Shared text may still use "yes" for an approval gate (ADR 0013) or
# a grill's answer, so only these are ruled out there.
YES_RULE_PHRASES = (
    "yes from the request",
    "the yes comes from",
    "without a yes",
    "only with a yes",
    "there is no yes",
    "yes to run",
    "a held-back",
)


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(path):
    return Path(path).read_text(encoding="utf-8")


def review_skills():
    """Return the directory of every review skill in the plugin: one named <lang>-review."""
    return sorted(path for path in SKILLS.glob("*-review") if (path / "SKILL.md").is_file())


def review_pages(skill):
    """Return the pages of a review skill that describe what a review does or a correct review reports."""
    pages = [skill / "SKILL.md", *sorted((skill / "references").rglob("*.md"))]
    prompts = skill / "tests/prompts.md"
    if prompts.is_file():
        pages.append(prompts)
    pages += sorted((skill / "tests/fixtures").rglob("expected-findings.md"))
    return pages


def sentences(text):
    """Yield (heading, sentence) for each sentence of a Markdown page.

    A person's request in double quotes is left out, since a request may ask for a test run. Each line is split into
    sentences; a table row stays one unit.
    """
    heading = ""
    for line in text.splitlines():
        if line.startswith("#"):
            heading = line
            continue
        line = re.sub(r'"[^"\n]*"', '""', line)
        if line.lstrip().startswith("|"):
            yield heading, line
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            if sentence.strip():
                yield heading, sentence


def clauses(sentence):
    """Return the clauses of a sentence, each with the clause that governs a bare list of code spans in it.

    A sentence splits at colons and semicolons, then at commas. A part that is only code spans, such as "`go build`"
    in "no `go test`, `go build`, or `go generate`", belongs to the part before it.
    """
    out = []
    for chunk in re.split(r"[:;]", sentence):
        governing = ""
        for part in chunk.split(","):
            if LIST_ITEM_RE.match(part) and governing:
                out.append(governing + "," + part)
            else:
                governing = part
                out.append(part)
    return out


def runs_code(text):
    """Return each sentence of text that describes running the change's code, a yes, or a held-back test."""
    found = []
    for heading, sentence in sentences(text):
        if YES_RE.search(sentence) or HELD_BACK_RE.search(sentence):
            found.append(sentence.strip())
        elif RUNS_CODE_RE.search(sentence) and not NEVER_RUNS_HEADING_RE.match(heading):
            if any(names_a_command(c) and not (NOT_RUN_RE.search(CODE_OR_FLAG_RE.sub(" ", c)) or CI_RE.search(c))
                   for c in clauses(sentence)):
                found.append(sentence.strip())
    return found


class DetectorTest(unittest.TestCase):
    """The tripwire flags what describes running the change's code, and lets the rule itself through."""

    def test_flags_a_step_that_runs_the_tests(self):
        for text in (
            "Run `go test -race -count=1 ./...` in the worktree.",
            "Then run its tests with `pytest`.",
            "| Tests | `npm test` | Testing |",
            "Build the package with `cargo build` first.",
            # PR 266 review: a negation or CI elsewhere in the sentence, or a
            # heading that names CI, must not let a run step through.
            "When CI has no result, run `pnpm test` in the worktree.",
            "## The check suite in CI\n\n1. Run `go test -race ./...`.",
            "Then run `make test` to see the failures.",
            "Run `go tool mockgen` first.",
            # A "no" inside a flag or a code span is not a negation.
            "Install the dependencies with `npm install --ignore-scripts --no-save`.",
            "Install them with npm install --no-save.",
            "Run `vitest` in the worktree.",
            "Then run `npx vitest@5.1.1 run` here.",
        ):
            with self.subTest(text=text):
                self.assertEqual(len(runs_code(text)), 1)

    def test_flags_a_yes_and_a_held_back_test(self):
        for text in ("The review records where the yes came from.", "Record each held-back check as not run."):
            with self.subTest(text=text):
                self.assertEqual(runs_code(text), [text])

    def test_lets_through_the_rule_and_cis_results(self):
        for text in (
            "The review never runs `go test`.",
            "Quote CI's result for the race-enabled tests on the head commit.",
            "## Commands the review never runs\n\n- `go test`, `go build`, or `go generate`.",
            '- "Review PR 12 and run its tests." The review gives CI\'s result.',
            "The base workflow runs `go run golang.org/x/vuln/cmd/govulncheck@v1.10.0 ./...`.",
            "It runs none of the change's code: no `go test`, `go build`, or `go generate`.",
            # A package name is not a command, and "Go" in prose is the language.
            "The change adds `@vitest/coverage-v8`, a tool of the TypeScript check suite, with a caret range.",
            "The change adds `@fast-check/vitest` with a caret range.",
            "osv-scanner is a Go tool of it.",
            "Go test files end in `_test.go`.",
            # A package named beside its version is not a command.
            "Every other tool is pinned exactly, `vitest` at `5.1.1` among them.",
            "A fresh install resolved `@vitest/coverage-v8` `5.1.2` beside `vitest` `5.1.1`.",
            # ADR 0017 lets a review fetch its suite's own tools into `.<lang>-review-tools/`.
            "```sh\nnpm install --prefix=<worktree>/.typescript-review-tools --ignore-scripts <package>@<version>\n```",
        ):
            with self.subTest(text=text):
                self.assertEqual(runs_code(text), [])


class ReviewSkillsTest(unittest.TestCase):
    def test_finds_the_review_skills(self):
        names = [skill.name for skill in review_skills()]
        self.assertIn("golang-review", names)

    def test_no_review_skill_runs_the_changes_code_or_looks_for_a_yes(self):
        for skill in review_skills():
            for page in review_pages(skill):
                with self.subTest(page=str(page.relative_to(SKILLS))):
                    self.assertEqual(runs_code(read(page)), [])

    def test_review_templates_keep_findings_without_check_inventories(self):
        for skill in review_skills():
            report = read(skill / "references/output.md")
            with self.subTest(skill=skill.name):
                self.assertNotRegex(report, r"(?m)^## (Checks|Check suite in CI|Advisory checks)$")
                self.assertNotIn("not run:", report)
                self.assertIn("only as evidence for a finding", report)
                self.assertIn("## Findings", report)
                self.assertIn("## Verdict", report)

    def test_each_review_skill_says_it_runs_none_of_the_changes_code(self):
        for skill in review_skills():
            with self.subTest(skill=skill.name):
                self.assertIn("runs none of the change's code", flat(read(skill / "SKILL.md")))


class SharedTextTest(unittest.TestCase):
    """The text a contributor builds a review skill from states ADR 0017 and no rule about a yes."""

    def assertNoYesRule(self, text):
        for phrase in YES_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text.lower())

    def test_adr_0017_supersedes_adr_0002(self):
        adr = flat(read(REPO / ADR_0017))
        self.assertIn("Status: accepted", adr)
        self.assertIn("Supersedes [ADR 0002]", adr)
        self.assertIn("there is no yes to look for", adr)
        self.assertIn("superseded by [ADR 0017]", flat(read(REPO / ADR_0002)))

    def test_glossary_execution_surface_follows_adr_0017(self):
        text = read(REPO / "GLOSSARY.md")
        entry = re.search(r"^\*\*Execution surface\*\*:\n(.+?)(?:\n\n|\Z)", text, re.M | re.S)
        self.assertIsNotNone(entry)
        entry = flat(entry.group(1))
        self.assertIn("ADR 0017", entry)
        self.assertNotIn("ADR 0002", entry)
        self.assertIn("run code from the repository", entry)
        self.assertNotRegex(entry, r"\byes\b")

    def test_fix_loop_docs_cite_adr_0017(self):
        adr = flat(read(REPO / "docs/adr/0014-the-fix-loop-acts-only-on-trusted-feedback.md"))
        self.assertIn("ADR 0017", adr)
        self.assertNotIn("ADR 0002", adr)
        text = read(REPO / "GLOSSARY.md")
        entry = re.search(r"^\*\*Trusted feedback\*\*:\n(.+?)(?:\n\n|\Z)", text, re.M | re.S)
        self.assertIsNotNone(entry)
        entry = flat(entry.group(1))
        self.assertIn("ADR 0017", entry)
        self.assertNotIn("ADR 0002", entry)

    def test_contributing_language_rules_follow_adr_0017(self):
        contributing = read(REPO / "CONTRIBUTING.md")
        body = section(contributing, "Language skills")
        links = set(relative_links(body))
        self.assertIn(ADR_0017, links)
        self.assertNotIn(ADR_0002, links)
        text = flat(body)
        self.assertIn("A review never runs the change's tests, never builds it, and never runs its package scripts", text)
        self.assertNotIn("checks.md#before-running-tests", text)
        self.assertNoYesRule(text)

    def test_contributing_skill_change_reviews_check_adr_0017(self):
        body = section(read(REPO / "CONTRIBUTING.md"), "Reviewing a skill change")
        self.assertIn(ADR_0017, set(relative_links(body)))
        self.assertIn("A review skill runs none of the change's code", flat(body))
        self.assertNoYesRule(flat(body))

    def test_readme_describes_golang_review_by_adr_0017(self):
        readme = read(REPO / "README.md")
        row = re.search(r"(?m)^\| `golang-review` \|.*$", readme)
        self.assertIsNotNone(row)
        self.assertNotIn("quotes CI", row.group(0))
        self.assertIn("runs none of the change's code", row.group(0))
        self.assertNotIn("race-enabled tests with coverage", row.group(0))
        self.assertNoYesRule(flat(readme))

    def test_the_process_skill_follows_adr_0017(self):
        for name in ("SKILL.md", "references/tickets.md", "references/gotchas.md"):
            text = read(PROCESS / name)
            with self.subTest(page=name):
                self.assertIn("ADR 0017", text)
                self.assertNotIn("0002", text)
                self.assertNoYesRule(flat(text))


if __name__ == "__main__":
    unittest.main()
