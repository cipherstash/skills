# Tests for the rust-practices examples workspace, its assets, and the references that quote it.
# Run: python3 -m unittest discover -s tests (from the skill directory).
#
# The Rust check suite (references/checks.md) runs over the examples workspace in CI, in the validate workflow's
# rust-check-suite job. These tests run none of the suite's checks, and need no cargo or rustup. They check that every
# quoted block matches its source, that every example is quoted, that each reference states the edition and minimum
# Rust version the workspace targets, and that the workspace uses the lint baseline in assets/lints.toml.
#
# The CommonMark fence parser is copied from typescript-practices' tests/test_examples.py, with the fence aliases and
# source extensions changed for Rust.
import re
import tomllib
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
EXAMPLES = SKILL / "examples"
REFERENCES = SKILL / "references"
ASSETS = SKILL / "assets"

# The 17 references of the spec's references table (cipherstash/skills#161): the first slice (#162) and the rest (#163).
EXPECTED_REFERENCES = {
    "checks.md",
    "errors.md",
    "unsafe-and-ffi.md",
    "api-design.md",
    "documentation.md",
    "ownership-and-traits.md",
    "async.md",
    "security-secrets.md",
    "security-crypto.md",
    "serialization.md",
    "testing.md",
    "testing-mocks.md",
    "stress-testing.md",
    "napi-testing.md",
    "fuzzing.md",
    "dependencies.md",
    "performance.md",
}
# The convention skills folded into rust-practices (ADR 0007), each now a deprecated alias for one release.
ALIASES = ("rust-sdk-dx", "rust-security", "rust-testing")
# The detached cargo-fuzz workspace, whose committed corpus pull request CI replays.
FUZZ = EXAMPLES / "fuzz"
# The [workspace.lints] baseline (grill R6 on cipherstash/skills#63, and #162).
BASELINE_LINTS = {
    "rust": {"unsafe_code"},
    "clippy": {"dbg_macro", "print_stdout", "print_stderr", "undocumented_unsafe_blocks"},
}

# Fenced code blocks follow CommonMark: an opener is up to three spaces of indent, then three or more backticks or
# tildes, then an info string whose first word is the language. A backtick opener's info string has no backtick.
OPENER_RE = re.compile(r"^(?P<indent> {0,3})(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
# The fence aliases of Rust.
LANGUAGES = {"rust", "rs"}
# Any line that looks like it opens a block in one of LANGUAGES, at any indent. Every such line outside another block
# must be a real opener, so no block is skipped.
LIKE_RE = re.compile(
    r"^\s*(?:`{3,}|~{3,})\s*(?:" + "|".join(sorted(LANGUAGES)) + r")(?:[\s,]|$)", re.IGNORECASE
)
SOURCE_RE = re.compile(r"\]\(\.\./examples/([^)#]+\.rs)\)")


def closes(line, fence):
    """Report whether line closes a block opened with fence.

    A closer has up to three spaces of indent, whatever the opener's indent, then at least as many of the same fence
    character, then only whitespace.
    """
    stripped = line.lstrip(" ")
    if len(line) - len(stripped) > 3:
        return False
    run = len(stripped) - len(stripped.lstrip(fence[0]))
    return run >= len(fence) and not stripped[run:].strip()


def swallowed(line, fence):
    """Report whether line opens a fence that the block opened with fence cannot hold.

    A fence of the same character, at least as long, inside the block means the block was left open: the inner
    block's closer would close the outer block instead.
    """
    stripped = line.lstrip()
    run = len(stripped) - len(stripped.lstrip(fence[0]))
    return run >= len(fence)


def language_of(info):
    """Return the language word of a fence's info string, such as rust for `rust,ignore` or `rust title`."""
    words = info.split()
    return words[0].split(",")[0].lower() if words else ""


def parse_fences(text):
    """Return (blocks, problems) for the Rust blocks in text.

    blocks is a list of (line number, source path or None, code). Each code line has up to the opener's indent
    removed. problems lists, by line, each line that looks like a Rust fence but is not a valid opener or sits inside
    a block that it would close, and each block of any language with no closer.
    """
    blocks, problems = [], []
    lines = text.splitlines(keepends=True)
    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\n")
        opener = OPENER_RE.match(line)
        if opener and opener["fence"][0] == "`" and "`" in opener["info"]:
            opener = None
        if not opener:
            if LIKE_RE.match(line):
                problems.append(f"line {i + 1}: looks like a Rust fence but does not open one")
            i += 1
            continue
        fence, indent = opener["fence"], len(opener["indent"])
        counted = language_of(opener["info"]) in LANGUAGES
        body, j = [], i + 1
        while j < len(lines) and not closes(lines[j].rstrip("\n"), fence):
            content = lines[j]
            if LIKE_RE.match(content) and swallowed(content, fence):
                problems.append(f"line {j + 1}: looks like a Rust fence inside the block that line {i + 1} opens")
            body.append(content[min(indent, len(content) - len(content.lstrip(" "))) :])
            j += 1
        if j == len(lines):
            problems.append(f"line {i + 1}: block has no closing fence")
        elif counted:
            lead = next((l for l in reversed(lines[:i]) if l.strip()), "")
            source = SOURCE_RE.search(lead)
            blocks.append((i + 1, source.group(1) if source else None, "".join(body)))
        i = j + 1
    return blocks, problems


def quoted_blocks(text):
    """Yield (line number, source path or None, code) for each Rust block in text."""
    yield from parse_fences(text)[0]


def excerpt_problem(code, source_text):
    """Return why code is not a whole-item excerpt of source_text, or None.

    A quoted block must be non-empty and must match a run of whole lines in the source that starts after a blank line
    (or the start of the file) and ends before a blank line (or the end of the file), so it cannot begin or end in the
    middle of an item or its comment.
    """
    if not code.strip():
        return "block is empty"
    block = code.splitlines()
    lines = source_text.splitlines()
    for start in range(len(lines) - len(block) + 1):
        if lines[start : start + len(block)] != block:
            continue
        end = start + len(block)
        if (start == 0 or not lines[start - 1].strip()) and (end == len(lines) or not lines[end].strip()):
            return None
    if code not in source_text:
        return "block is not a verbatim excerpt"
    return "block starts or ends inside an item or comment"


def read_toml(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))


def workspace():
    return read_toml(EXAMPLES / "Cargo.toml")["workspace"]


def members():
    return [EXAMPLES / member for member in workspace()["members"]]


def references():
    return sorted(REFERENCES.glob("*.md"))


def fuzz_targets():
    """Return each [[bin]] of the detached fuzz workspace's crate."""
    return read_toml(FUZZ / "Cargo.toml").get("bin", [])


def example_sources():
    """Return every Rust source file of the workspace's crates and the fuzz targets, relative to examples/."""
    sources = [path for member in members() for path in (member / "src").rglob("*.rs")]
    sources += [FUZZ / target["path"] for target in fuzz_targets()]
    return sorted(path.relative_to(EXAMPLES).as_posix() for path in sources)


def reference(name):
    return (REFERENCES / name).read_text(encoding="utf-8")


def frontmatter(path):
    """Return the top-level keys of a SKILL.md's frontmatter, each value as a string without its quotes."""
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if match is None:
        raise AssertionError(f"{path} has no frontmatter")
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


class QuotedSnippetsTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(references(), "no references found")

    def test_every_block_is_quoted_from_the_examples_workspace(self):
        for path in references():
            text = path.read_text(encoding="utf-8")
            for line, source, code in quoted_blocks(text):
                where = f"{path.name}:{line}"
                with self.subTest(block=where):
                    self.assertIsNotNone(source, f"{where}: put a link to ../examples/<file> on the line before the block")
                    target = (EXAMPLES / source).resolve()
                    self.assertTrue(target.is_relative_to(EXAMPLES.resolve()), where)
                    self.assertNotIn("target", target.relative_to(EXAMPLES.resolve()).parts, where)
                    self.assertTrue(target.is_file(), f"{where}: {source} does not exist")
                    problem = excerpt_problem(code, target.read_text(encoding="utf-8"))
                    self.assertIsNone(problem, f"{where}: {problem} (examples/{source})")

    def test_no_block_is_skipped(self):
        for path in references():
            with self.subTest(reference=path.name):
                self.assertEqual(parse_fences(path.read_text(encoding="utf-8"))[1], [])

    def test_every_example_source_is_quoted(self):
        # An example no reference quotes is code beyond the spec's examples list.
        quoted = {source for path in references() for _, source, _ in quoted_blocks(path.read_text(encoding="utf-8"))}
        sources = example_sources()
        self.assertTrue(sources, "no example sources found")
        self.assertEqual([source for source in sources if source not in quoted], [])

    def test_each_reference_states_its_edition_and_minimum_rust(self):
        package = workspace()["package"]
        for path in references():
            with self.subTest(reference=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertIn(f"edition {package['edition']} with a minimum of Rust {package['rust-version']}", text)

    def test_long_references_start_with_contents(self):
        for path in references():
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > 100:
                with self.subTest(reference=path.name):
                    first_section = next((l for l in lines if l.startswith("## ")), "")
                    self.assertEqual(first_section, "## Contents")


class ReferenceIndexTest(unittest.TestCase):
    def test_has_the_17_references_of_the_spec(self):
        self.assertEqual({path.name for path in references()}, EXPECTED_REFERENCES)

    def test_skill_md_lists_every_reference_with_when_to_read_it(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for name in sorted(EXPECTED_REFERENCES):
            with self.subTest(reference=name):
                link = re.escape(f"[references/{name}](references/{name})")
                row = re.search(rf"^\| {link} \| (.+) \|$", text, re.M)
                self.assertIsNotNone(row, f"SKILL.md's reference table has no row for {name}")

    def test_description_takes_over_the_triggers_of_the_folded_skills(self):
        description = frontmatter(SKILL / "SKILL.md")["description"].lower()
        for trigger in ("library", "sdk", "secret", "crypto", "test", "nextest", "mocktail"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, description)
        for alias in ALIASES:
            with self.subTest(alias=alias):
                self.assertNotIn(alias, description)


class FoldedSkillsTest(unittest.TestCase):
    """rust-sdk-dx, rust-security and rust-testing are deprecated aliases (CONTRIBUTING.md, Renaming a skill)."""

    def test_each_alias_points_to_rust_practices_and_runs_only_by_name(self):
        for alias in ALIASES:
            directory = SKILL.parent / alias
            with self.subTest(alias=alias):
                fields = frontmatter(directory / "SKILL.md")
                self.assertEqual(fields["name"], alias)
                self.assertTrue(fields["description"].startswith("Deprecated alias for rust-practices"))
                self.assertNotEqual(fields.get("disable-model-invocation"), "true")
                self.assertNotIn("user-invocable", fields)
                body = (directory / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn("../rust-practices/SKILL.md", body)
                self.assertIn("`references/` paths resolve from `../rust-practices/`", body)
                policy = (directory / "agents" / "openai.yaml").read_text(encoding="utf-8")
                self.assertRegex(policy, r"(?m)^\s+allow_implicit_invocation: false$")

    def test_no_rule_is_kept_in_two_places(self):
        for alias in ALIASES:
            directory = SKILL.parent / alias
            with self.subTest(alias=alias):
                files = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file())
                self.assertEqual(files, ["SKILL.md", "agents/openai.yaml", "tests/prompts.md"])
                self.assertNotIn("```", (directory / "SKILL.md").read_text(encoding="utf-8"))

    def test_behaviour_cases_cover_each_alias_and_each_old_area(self):
        for alias in ALIASES:
            with self.subTest(alias=alias):
                cases = (SKILL.parent / alias / "tests" / "prompts.md").read_text(encoding="utf-8")
                self.assertIn(f"`/{alias}`", cases)
        cases = (SKILL / "tests" / "prompts.md").read_text(encoding="utf-8")
        for name in ("api-design.md", "security-secrets.md", "security-crypto.md", "testing.md", "testing-mocks.md"):
            with self.subTest(reference=name):
                self.assertIn(f"references/{name}", cases)


class ReferenceRulesTest(unittest.TestCase):
    """The audited defects (C1 to C14 and U1 to U13, on cipherstash/skills#63) stay fixed in the references."""

    def test_api_design_never_adds_must_use_to_a_result(self):
        text = reference("api-design.md")
        self.assertIn("double_must_use", text)
        self.assertNotRegex(text, r"(?i)`#\[must_use\]` on (?:every )?functions? (?:that )?return(?:s|ing)? `Result`")

    def test_api_design_gives_the_call_site_reason_for_impl_into_string(self):
        text = reference("api-design.md")
        self.assertIn("impl Into<String>", text)
        self.assertNotRegex(text, r"(?i)forces (?:the )?caller to allocate")
        self.assertNotIn("interior mutability", text)

    def test_api_design_cites_the_api_guidelines_naming_ids(self):
        text = reference("api-design.md")
        for guideline in ("C-CASE", "C-CONV", "C-GETTER", "C-ITER"):
            with self.subTest(guideline=guideline):
                self.assertIn(guideline, text)

    def test_async_follows_tokio_on_locks_blocking_work_and_traits(self):
        text = reference("async.md")
        self.assertIn("std::sync::Mutex", text)
        self.assertIn("spawn_blocking", text)
        self.assertIn("Pin<Box<Sleep>>", text)
        self.assertNotRegex(text, r"(?i)use `async-trait`|#\[async_trait\]")

    def test_security_crypto_prefers_argon2id_and_names_both_rng_functions(self):
        text = reference("security-crypto.md")
        self.assertIn("Argon2id", text)
        self.assertRegex(text, r"(?i)bcrypt[^.]*legacy")
        self.assertIn("rand::rng()", text)
        self.assertIn("thread_rng()", text)

    def test_testing_follows_the_suite(self):
        text = reference("testing.md") + reference("testing-mocks.md")
        self.assertIn("cargo-llvm-cov", text)
        self.assertNotIn("#[allow(clippy::unwrap_used)]\nmod", text)
        self.assertNotRegex(text, r"\bfn test_")
        self.assertIn("rand 0.9", text)
        self.assertRegex(text, r"(?i)serial_test[^.]*finding")

    def test_fuzzing_replays_in_pr_ci_and_runs_campaigns_on_a_schedule(self):
        text = reference("fuzzing.md")
        self.assertIn("replays each target’s corpus once", text)
        self.assertIn("-runs=0", reference("checks.md"))
        self.assertRegex(text, r"(?i)on a schedule")

    def test_dependencies_names_its_tools_and_leaves_suppression_to_110(self):
        text = reference("dependencies.md")
        for phrase in ("cargo-deny", "assets/deny.toml", "cargo-shear", "cargo update --package"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for name in ("checks.md", "dependencies.md"):
            with self.subTest(reference=name):
                body = reference(name)
                self.assertIn("https://github.com/cipherstash/skills/issues/110", body)
                self.assertNotRegex(body, r"(?i)\bask (?:the )?(?:repository'?s? )?owners?")

    def test_performance_adapts_microsoft_guidelines(self):
        self.assertRegex(reference("performance.md"), r"\bM-[A-Z]+(?:-[A-Z]+)*\b")


class FuzzWorkspaceTest(unittest.TestCase):
    def test_is_a_detached_workspace_left_out_of_the_examples_workspace(self):
        self.assertIn("workspace", read_toml(FUZZ / "Cargo.toml"))
        self.assertIn("fuzz", workspace().get("exclude", []))
        self.assertTrue((FUZZ / "Cargo.lock").is_file(), "commit fuzz/Cargo.lock")

    def test_uses_the_lint_baseline_and_the_targeted_edition(self):
        fuzz = read_toml(FUZZ / "Cargo.toml")
        self.assertEqual(fuzz["workspace"]["lints"], read_toml(ASSETS / "lints.toml")["workspace"]["lints"])
        self.assertEqual(fuzz.get("lints"), {"workspace": True})
        self.assertEqual(fuzz["package"]["edition"], workspace()["package"]["edition"])

    def test_each_target_has_a_committed_corpus_and_imports_black_box(self):
        targets = fuzz_targets()
        self.assertTrue(targets, "the fuzz workspace has no target")
        for target in targets:
            with self.subTest(target=target["name"]):
                corpus = FUZZ / "corpus" / target["name"]
                self.assertTrue(corpus.is_dir() and any(corpus.iterdir()), "commit a seed corpus")
                self.assertIn("use std::hint::black_box;", (FUZZ / target["path"]).read_text(encoding="utf-8"))
                self.assertEqual((target.get("test"), target.get("doc"), target.get("bench")), (False, False, False))

    def test_ignores_fuzz_output(self):
        ignored = (EXAMPLES / ".gitignore").read_text(encoding="utf-8").split()
        for entry in ("fuzz/artifacts/", "fuzz/coverage/"):
            with self.subTest(entry=entry):
                self.assertIn(entry, ignored)


class ErrorRulesTest(unittest.TestCase):
    # Distinct causes in variant fields and #[from] are the default. At a cryptographic or authentication boundary
    # they would be an oracle, so both the rule list and errors.md must send that case to the one opaque error in the
    # Secrets and cryptography rules and security-crypto.md.
    def test_skill_md_errors_rules_name_the_opaque_error_at_a_crypto_boundary(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        errors = text.split("### Errors", 1)[1].split("\n### ", 1)[0]
        self.assertRegex(errors, r"cryptographic or authentication boundary[^\n]*one opaque error[^\n]*Secrets and cryptography")

    def test_errors_md_names_the_opaque_error_at_a_crypto_boundary(self):
        text = (REFERENCES / "errors.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"cryptographic or authentication boundary[^\n]*one opaque error[^\n]*security-crypto\.md")
        self.assertIn("oracle", text)


class ExamplesWorkspaceTest(unittest.TestCase):
    def test_targets_edition_2024_and_rust_1_89(self):
        package = workspace()["package"]
        self.assertEqual((package["edition"], package["rust-version"]), ("2024", "1.89"))

    def test_commits_the_lockfile_and_ignores_build_output(self):
        self.assertTrue((EXAMPLES / "Cargo.lock").is_file(), "commit examples/Cargo.lock")
        self.assertIn("target/", (EXAMPLES / ".gitignore").read_text(encoding="utf-8").split())

    def test_every_crate_inherits_the_workspace_settings_and_lints(self):
        for member in members():
            with self.subTest(crate=member.name):
                manifest = read_toml(member / "Cargo.toml")
                self.assertEqual(manifest.get("lints"), {"workspace": True})
                for key in ("edition", "rust-version", "publish"):
                    self.assertEqual(manifest["package"].get(key), {"workspace": True}, key)

    def test_uses_the_lint_baseline(self):
        self.assertEqual(workspace()["lints"], read_toml(ASSETS / "lints.toml")["workspace"]["lints"])


class AssetsTest(unittest.TestCase):
    def test_the_baseline_sets_each_lint(self):
        lints = read_toml(ASSETS / "lints.toml")["workspace"]["lints"]
        for tool, names in BASELINE_LINTS.items():
            for name in sorted(names):
                with self.subTest(lint=f"{tool}::{name}"):
                    self.assertEqual(lints[tool][name], "deny")

    def test_secret_attributes_preserve_baseline_denials(self):
        text = (ASSETS / "lints.toml").read_text()
        for name in BASELINE_LINTS["clippy"]:
            with self.subTest(lint=name):
                self.assertNotIn(f"#![warn(clippy::{name})]", text)

    def test_transitive_unmaintained_advisories_are_checked(self):
        self.assertEqual(read_toml(ASSETS / "deny.toml")["advisories"]["unmaintained"], "all")

    def test_installed_references_keep_relative_links_inside_the_skill(self):
        for path in references():
            for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", path.read_text()):
                if "://" not in target:
                    with self.subTest(reference=path.name, target=target):
                        self.assertTrue((path.parent / target).resolve().is_relative_to(SKILL.resolve()))

    def test_unsafe_code_is_denied_not_forbidden(self):
        # forbid cannot be lifted, so a module with a reason could never allow unsafe code.
        self.assertEqual(read_toml(ASSETS / "lints.toml")["workspace"]["lints"]["rust"]["unsafe_code"], "deny")

    def test_lints_toml_holds_the_attribute_block_for_crates_that_handle_secrets(self):
        text = (ASSETS / "lints.toml").read_text(encoding="utf-8")
        for attribute in (
            "#![deny(unsafe_code)]",
            "#![warn(clippy::unwrap_used)]",
            "#![warn(clippy::expect_used)]",
            "#![warn(clippy::panic)]",
            "#![warn(clippy::mem_forget)]",
        ):
            with self.subTest(attribute=attribute):
                self.assertIn(f"# {attribute}\n", text)

    def test_the_secrets_block_preserves_workspace_denies(self):
        attrs = (ASSETS / "lints.toml").read_text()
        crate = (EXAMPLES / "security/src/lib.rs").read_text()
        for name, level in workspace()["lints"]["clippy"].items():
            if level != "deny":
                continue
            for source in (attrs, crate):
                with self.subTest(lint=name):
                    self.assertNotRegex(source, rf"#!\[(?:allow|warn)\(clippy::{name}\)\]")

    def test_the_lint_rule_allows_the_attribute_blocks_test_relaxations(self):
        # The attribute block's cfg_attr(test, allow(...)) lines lift four lints for the whole crate in test builds.
        # SKILL.md's lint rule must name that exception, or it contradicts the block it points to.
        lints = (ASSETS / "lints.toml").read_text(encoding="utf-8")
        relaxed = re.findall(r"^# #!\[cfg_attr\(test, allow\(([^)]+)\)\)\]$", lints, re.MULTILINE)
        self.assertEqual(relaxed, ["clippy::unwrap_used", "clippy::expect_used", "clippy::panic", "unused_results"])
        skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        rule = next(line for line in skill_md.splitlines() if "never for a whole crate" in line)
        self.assertIn("cfg_attr(test", rule)
        self.assertIn("test builds", rule)

    def test_deny_toml_configures_all_four_checks(self):
        config = read_toml(ASSETS / "deny.toml")
        for section in ("advisories", "licenses", "bans", "sources"):
            with self.subTest(section=section):
                self.assertIn(section, config)

    def test_no_advisory_suppression_rule_until_110_settles(self):
        config = read_toml(ASSETS / "deny.toml")
        self.assertNotIn("ignore", config["advisories"])
        self.assertIn("https://github.com/cipherstash/skills/issues/110", (ASSETS / "deny.toml").read_text(encoding="utf-8"))
        for path in references():
            with self.subTest(reference=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(?i)\bignore\s*=|\[advisories\]")


class LicenceTest(unittest.TestCase):
    def test_carries_the_upstream_licence_and_a_notice(self):
        self.assertIn("MIT License", (SKILL / "LICENSE").read_text(encoding="utf-8"))
        notice = (SKILL / "NOTICE").read_text(encoding="utf-8")
        for phrase in ("skills/rust-engineer", "36f3fe8", "Pragmatic Rust Guidelines", "microsoft/rust-guidelines"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, notice)

    def test_microsoft_material_cites_its_guideline_ids(self):
        notice = (SKILL / "NOTICE").read_text(encoding="utf-8")
        cited = set(re.findall(r"\bM-[A-Z][A-Z-]*[A-Z]\b", notice))
        self.assertTrue(cited, "the NOTICE names no Microsoft guideline")
        text = "".join(path.read_text(encoding="utf-8") for path in [SKILL / "SKILL.md", *references()])
        for guideline in sorted(cited):
            with self.subTest(guideline=guideline):
                self.assertIn(guideline, text)

    def test_drops_the_upstream_persona_metadata_and_nightly_sections(self):
        text = "".join(path.read_text(encoding="utf-8") for path in [SKILL / "SKILL.md", *references()])
        for phrase in ("You are a", "metadata:", "related-skills", "Output Templates", "#![feature", "Try Blocks"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)


class QuotedBlocksParserTest(unittest.TestCase):
    LINK = "From [`lib.rs`](../examples/a/src/lib.rs):\n\n"

    def test_reads_source_from_the_line_before_the_fence(self):
        text = self.LINK + "```rust\nfn a() {}\n```\n"
        self.assertEqual(list(quoted_blocks(text)), [(3, "a/src/lib.rs", "fn a() {}\n")])

    def test_block_without_a_source_link(self):
        self.assertEqual(list(quoted_blocks("Prose.\n\n```rust\nfn a() {}\n```\n")), [(3, None, "fn a() {}\n")])

    def test_counts_every_alias_and_rustdoc_attributes(self):
        for info in ("rust", "rs", "Rust", "RS", "rust,ignore", "rust title"):
            with self.subTest(info=info):
                text = f"{self.LINK}```{info}\nx;\n```\n"
                self.assertEqual(list(quoted_blocks(text)), [(3, "a/src/lib.rs", "x;\n")])

    def test_rejects_an_empty_block(self):
        self.assertEqual(excerpt_problem("\n", "fn a() {}\n"), "block is empty")

    def test_accepts_whole_items(self):
        source = "/// A does a.\nfn a() {}\n\nfn b() {}\n"
        self.assertIsNone(excerpt_problem("/// A does a.\nfn a() {}\n", source))
        self.assertIsNone(excerpt_problem("fn b() {}\n", source))

    def test_rejects_a_partial_item(self):
        source = "/// A does a.\nfn a() {\n    b();\n}\n"
        cut = "block starts or ends inside an item or comment"
        self.assertEqual(excerpt_problem("fn a() {\n", source), cut)
        self.assertEqual(excerpt_problem("    b();\n}\n", source), cut)

    def test_rejects_text_not_in_the_source(self):
        self.assertEqual(excerpt_problem("fn c() {}\n", "fn a() {}\n"), "block is not a verbatim excerpt")

    def test_reads_every_kind_of_fence(self):
        for opener, closer in (("~~~rust", "~~~"), ("````rust", "````"), ("``` rust", "```")):
            with self.subTest(fence=opener):
                text = f"{self.LINK}{opener}\nx;\n{closer}\n"
                self.assertEqual(list(quoted_blocks(text)), [(3, "a/src/lib.rs", "x;\n")])

    def test_reads_an_indented_fence_closed_at_column_zero(self):
        text = "1. From [`lib.rs`](../examples/a/src/lib.rs):\n\n   ```rust\n   x;\n```\n"
        self.assertEqual(list(quoted_blocks(text)), [(3, "a/src/lib.rs", "x;\n")])

    def test_reads_a_fence_closed_by_a_longer_fence(self):
        text = self.LINK + "~~~rust\nx;\n~~~~\n"
        self.assertEqual(list(quoted_blocks(text)), [(3, "a/src/lib.rs", "x;\n")])

    def test_a_shorter_or_different_fence_does_not_close(self):
        text = "````rust\nx;\n```\n~~~~\n````\n"
        self.assertEqual(list(quoted_blocks(text)), [(1, None, "x;\n```\n~~~~\n")])

    def test_a_doc_comment_fence_inside_a_block_does_not_close_it(self):
        text = self.LINK + "```rust\n/// ```\n/// a();\n/// ```\nfn a() {}\n```\n"
        self.assertEqual(list(quoted_blocks(text)), [(3, "a/src/lib.rs", "/// ```\n/// a();\n/// ```\nfn a() {}\n")])

    def test_reports_a_block_with_no_closer(self):
        for alias in sorted(LANGUAGES):
            with self.subTest(alias=alias):
                self.assertEqual(parse_fences(f"```{alias}\nx;\n")[1], ["line 1: block has no closing fence"])

    def test_reports_a_block_of_any_language_with_no_closer(self):
        # An unclosed block in another language swallows every Rust block after it.
        for info in ("sh", "toml", ""):
            with self.subTest(info=info):
                text = f"```{info}\nx\n\n{self.LINK}~~~rust\ny;\n~~~\n"
                self.assertEqual(parse_fences(text), ([], ["line 1: block has no closing fence"]))

    def test_reports_a_rust_fence_that_closes_the_block_around_it(self):
        text = f"```sh\nx\n\n{self.LINK}```rust\ny;\n```\n"
        self.assertEqual(parse_fences(text), ([], ["line 6: looks like a Rust fence inside the block that line 1 opens"]))

    def test_reports_a_fence_like_line_that_opens_nothing(self):
        for alias in sorted(LANGUAGES):
            with self.subTest(alias=alias):
                self.assertEqual(
                    parse_fences(f"    ```{alias}\nx;\n    ```\n")[1],
                    ["line 1: looks like a Rust fence but does not open one"],
                )

    def test_a_backtick_in_the_info_string_opens_nothing(self):
        self.assertEqual(
            parse_fences("```rust `x`\ny;\n```\n")[1],
            ["line 1: looks like a Rust fence but does not open one", "line 3: block has no closing fence"],
        )

    def test_ignores_a_fence_inside_another_block(self):
        self.assertEqual(parse_fences("````md\n```rust\nx;\n```\n````\n"), ([], []))

    def test_ignores_other_languages(self):
        for info in ("sh", "toml", "rustc-output", "go", ""):
            with self.subTest(info=info):
                self.assertEqual(parse_fences(f"```{info}\ncargo test\n```\n"), ([], []))


if __name__ == "__main__":
    unittest.main()
