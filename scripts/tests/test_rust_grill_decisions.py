"""Tests that the Rust grill's decisions are recorded in the shared text, from ticket #153's drafts as reviewed in #168.

The Rust grill folded `rust-sdk-dx`, `rust-security` and `rust-testing` into `rust-practices` (ADR 0007), decided that
Rust reviews compile nothing (ADR 0008, rewritten for ADRs 0013 and 0017), and gave Rust's check suite conditional checks
(ADR 0009, GLOSSARY.md **Conditional check**). A Rust PR may not write shared text, so these land on their own.
With `rust-practices` coming, CONTRIBUTING.md no longer exempts Rust from the practices-skill rules.
"""

from pathlib import Path
import unittest

from test_contributing_links import relative_links, section


REPO = Path(__file__).resolve().parents[2]
ADR = REPO / "docs/adr"
CONTRIBUTING = REPO / "CONTRIBUTING.md"
GLOSSARY = REPO / "GLOSSARY.md"
TICKETS = REPO / ".claude/skills/building-language-skills/references/tickets.md"

ADR_0007 = "docs/adr/0007-fold-the-rust-convention-skills-into-rust-practices.md"
ADR_0008 = "docs/adr/0008-rust-reviews-compile-nothing.md"
ADR_0009 = "docs/adr/0009-rust-check-suite-has-conditional-checks.md"


def read(path):
    return path.read_text(encoding="utf-8")


class AdrTest(unittest.TestCase):
    def assert_adr(self, path, title, phrases):
        file = REPO / path
        self.assertTrue(file.exists(), f"{path} does not exist")
        text = read(file)
        self.assertTrue(text.startswith(f"# {title}\n\nStatus: accepted, 2026-11-27"), text[:200])
        for heading in ("## Considered options", "## Consequences"):
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", text)
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_adr_0007_folds_the_three_skills_into_rust_practices(self):
        self.assert_adr(ADR_0007, "Fold the Rust convention skills into rust-practices", (
            "We fold the three into `rust-practices` as references",
            "`rust-review` reads only `rust-practices`",
            "**Add `rust-practices` beside the three, linking to them by name.** Rejected",
            "deprecated aliases for one release, under **Renaming a skill**",
        ))

    def test_adr_0008_rust_reviews_compile_nothing(self):
        self.assert_adr(ADR_0008, "Rust reviews compile nothing", (
            "So `rust-review` compiles nothing.",
            "It quotes CI's result for each of them on the reviewed head commit.",
            "Nothing grants a compile, and the review never asks for one (ADR 0013).",
            "rustfmt `--check`, cargo-deny, cargo-shear, and semgrep",
            "It never uses `cargo install`",
            "It runs each tool by its path, never as `cargo <subcommand>`.",
            "It sets `RUSTUP_TOOLCHAIN` to its own pinned toolchain, sets `RUSTC`, and leaves `RUSTC_WRAPPER` and "
            "`RUSTC_WORKSPACE_WRAPPER` empty",
            "**Compile once the user says yes, and ask before building any dependency change.** Rejected",
        ))

    def test_adr_0008_has_no_yes_and_no_question(self):
        text = " ".join(read(REPO / ADR_0008).split())
        for phrase in ("without a yes", "asks before", "until the user says yes", "Compiles run offline"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)
        for adr in ("0013-invoking-a-skill-is-the-request-for-its-outcome.md",
                    "0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md"):
            with self.subTest(adr=adr):
                self.assertIn(f"]({adr})", text)

    def test_adr_0009_gives_rusts_suite_conditional_checks(self):
        self.assert_adr(ADR_0009, "Rust's check suite has conditional checks", (
            "Miri for `unsafe`, cargo-semver-checks and a publish dry run for published crates",
            "the review reports a missing-check line",
            "**Require them for every crate.** Rejected",
            "this ADR covers only Rust",
        ))

    def test_numbers_are_unique(self):
        numbers = [path.name[:4] for path in ADR.glob("[0-9][0-9][0-9][0-9]-*.md")]
        self.assertEqual(sorted(set(numbers)), sorted(numbers))


class GlossaryTest(unittest.TestCase):
    def test_conditional_check_is_a_language_skills_term(self):
        body = section(read(GLOSSARY), "Language skills")
        self.assertIn(
            "**Conditional check**:\n"
            "A check in a language's check suite that applies only to a module or crate with a named property, such as "
            "Rust's Miri for crates that contain `unsafe`. Where the property holds, the check must be in place like "
            "any other, covering each module or crate that has the property. Only Rust's suite has conditional checks "
            "([ADR 0009](docs/adr/0009-rust-check-suite-has-conditional-checks.md)). Another language adds them through "
            "its own ADR.\n"
            "_Avoid_: Optional check, tier 2\n",
            body,
        )


class ContributingTest(unittest.TestCase):
    def setUp(self):
        self.text = read(CONTRIBUTING)
        self.language_skills = section(self.text, "Language skills")

    def test_rust_is_no_longer_exempt(self):
        for phrase in ("Rust is exempt", "The exemption ends when a `rust-practices` skill is added."):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.text)

    def test_names_rusts_decision_and_links_adr_0007(self):
        self.assertIn(
            "A language that already has convention skills needs a grill decision on what happens to them before you "
            "build its skills. "
            "Rust's grill decided to fold its three into `rust-practices` ([ADR 0007](" + ADR_0007 + ")).",
            self.language_skills,
        )
        self.assertIn(ADR_0007, set(relative_links(self.language_skills)))

    def test_release_ticket_may_update_skills_that_name_replaced_ones(self):
        pull_requests = self.language_skills.split("\nPull requests:\n", 1)[1].split("\n### ", 1)[0]
        self.assertIn(
            "Three exceptions: the main PR bumps the version, as [Releases](#releases) says, after merging `main`; the "
            "release ticket PR updates the catalogs, the company-skills dependencies, and the README, as [Taking in "
            "upstream material](#taking-in-upstream-material) says; and when a language's skills replace released "
            "convention skills, the release ticket PR may also update other skills, and the lines of this "
            "file, that name them.\n",
            pull_requests,
        )
        self.assertNotIn("Two exceptions", pull_requests)
        self.assertNotIn("\n- When a language's skills replace released convention skills", pull_requests)



if __name__ == "__main__":
    unittest.main()
