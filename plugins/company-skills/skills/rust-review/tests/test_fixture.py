# Tests for rust-review's seeded-defect fixture and the skill text that a review must follow.
# Run: python3 -m unittest discover -s tests (from the skill directory).
#
# The fixture is a Rust crate before (base/) and after (head/) a sample change with one planted defect in each of the
# eleven checklist areas, a second unsafe and FFI defect (the crate's first unsafe code, with no Miri job), and a
# planted build.rs that writes a marker file outside the build directory if it ever runs. expected-findings.md lists what a correct review
# must report. These tests keep the fixture honest: the base is clean, each planted defect comes from the change, and
# every location in expected-findings.md is exactly the line it quotes. They also check that no fixture answer appears
# in the skill's text, so a review that finds the defects must have looked for them.
#
# FixtureToolsTest needs cargo, clippy, rustfmt, cargo-deny and cargo-shear. It runs them over temporary copies of
# base/ and head/, never over the fixture in place. It runs in the rust-check-suite job, which sets
# RUST_REVIEW_FIXTURE_TOOLS=1, and fails there when a tool is missing. Without that variable it is skipped, as it is
# locally and in the shared validate job. The review itself compiles nothing: it takes clippy's and the tests' results
# from CI, as ADR 0008 and ADR 0017 say.
import filecmp
import json
import os
import re
import shutil
import subprocess
import tempfile
import sys
import shlex
from unittest.mock import patch
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
PRACTICES = SKILL.parent / "rust-practices"
REPO = SKILL.parents[3]
FIXTURE = SKILL / "tests" / "fixtures" / "seeded-change"
BASE = FIXTURE / "base"
HEAD = FIXTURE / "head"
EXPECTED = FIXTURE / "expected-findings.md"
MARKER = "build-script-ran.marker"

# One expected finding: "## R1 · major · error handling" and, below it,
# "- Location: `head/<path>:<line>`" and "- Line: `<text quoted from that line>`".
FINDING_RE = re.compile(r"(?m)^## (R\d+) · (critical|major|minor) · (.+)$")
LOCATION_RE = re.compile(r"(?m)^- Location: `(head|base)/([^`:]+):(\d+)`( \(deleted\))?")
LINE_RE = re.compile(r"(?m)^- Line: (?:``(.+)``|`([^`]+)`)$")

# Planted defects, as patterns over one line of library code (code above any `#[cfg(test)]`).
PANICS = re.compile(r"\.unwrap\(\)|\.expect\(|\bpanic!|\btodo!|\bunimplemented!")
STRING_SLICE = re.compile(r"&\w+\[[\w.]*\.\.[\w.]*\]")
SPAWN = re.compile(r"\bthread::spawn\(|\btokio::spawn\(")
GETTER = re.compile(r"\bfn get_\w+\(")
ALLOCATING_SPLIT = re.compile(r"\.map\(str::to_owned\)\.collect\(\)|\.map\(\|\w+\| \w+\.to_string\(\)\)")
PUBLIC_ITEM = re.compile(r"^\s*pub (?:fn|const|static|struct|enum|trait|type) |^\s*pub \w+: ")
UNSAFE_BLOCK = re.compile(r"\bunsafe\s*\{")
UNSAFE = re.compile(r"\bunsafe\b")
IGNORED_RESULT = re.compile(r"^\s*let\s+_\s*=|\.ok\(\);")


def expected_findings():
    """Return {id: dict(area, severity, side, path, line, deleted, quoted, body)} from expected-findings.md."""
    text = EXPECTED.read_text(encoding="utf-8")
    headings = list(FINDING_RE.finditer(text))
    findings = {}
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = text[heading.end() : end]
        location = LOCATION_RE.search(body)
        quoted = LINE_RE.search(body)
        if heading.group(1) in findings:
            raise AssertionError(f"expected-findings.md lists {heading.group(1)} twice")
        findings[heading.group(1)] = {
            "area": heading.group(3).strip(),
            "severity": heading.group(2),
            "side": location.group(1) if location else None,
            "path": location.group(2) if location else None,
            "line": int(location.group(3)) if location else None,
            "deleted": bool(location and location.group(4)),
            "quoted": (quoted.group(1) or quoted.group(2)) if quoted else None,
            "body": body,
        }
    return findings


def changed_files(base=BASE, head=HEAD):
    """Return the crate-relative paths of files that differ between base and head."""
    changed = []

    def files_under(path, prefix):
        if path.is_dir():
            for child in sorted(path.iterdir()):
                files_under(child, prefix + child.name + ("/" if child.is_dir() else ""))
        else:
            changed.append(prefix)

    def walk(cmp, left, right, prefix=""):
        for name in cmp.left_only:
            files_under(left / name, prefix + name + ("/" if (left / name).is_dir() else ""))
        for name in cmp.right_only:
            files_under(right / name, prefix + name + ("/" if (right / name).is_dir() else ""))
        # dircmp compares files by size and mtime only, so compare the common files' contents here.
        for name in cmp.common_files:
            if not filecmp.cmp(left / name, right / name, shallow=False):
                changed.append(prefix + name)
        for name, sub in cmp.subdirs.items():
            walk(sub, left / name, right / name, prefix + name + "/")

    walk(filecmp.dircmp(base, head), base, head)
    return sorted(changed)


def library_lines(root):
    """Yield (relative path, line number, code) for each line of library code under root's src/.

    Library code is every line above a file's first `#[cfg(test)]`, with `//` comments removed. build.rs is a build
    script, not library code.
    """
    for path in sorted((root / "src").rglob("*.rs")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip() == "#[cfg(test)]":
                break
            yield path.relative_to(root).as_posix(), number, line.split("//", 1)[0]


def matches(root, pattern):
    return [(path, number) for path, number, code in library_lines(root) if pattern.search(code)]


def undocumented_public_items(root):
    """Return (path, line) for each public item in root's library code with no `///` comment above its attributes."""
    found = []
    for path in sorted((root / "src").rglob("*.rs")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, (_, number, code) in enumerate(
            [item for item in library_lines(root) if item[0] == path.relative_to(root).as_posix()]
        ):
            if not PUBLIC_ITEM.search(code):
                continue
            above = number - 2
            while above >= 0 and lines[above].strip().startswith("#["):
                above -= 1
            if above < 0 or not lines[above].strip().startswith("///"):
                found.append((path.relative_to(root).as_posix(), number))
    return found


def lines_of(root, path):
    return (root / path).read_text(encoding="utf-8").splitlines()


def finding(area):
    """Return the one finding listed for area whose title starts with area."""
    found = [f for f in expected_findings().values() if f["area"] == area]
    if len(found) != 1:
        raise AssertionError(f"expected-findings.md has {len(found)} {area} findings")
    return found[0]


class ExpectedFindingsTest(unittest.TestCase):
    def test_lists_the_planted_findings_in_area_order(self):
        findings = expected_findings()
        self.assertEqual(list(findings), [f"R{n}" for n in range(1, 13)])
        self.assertEqual([f["area"] for f in findings.values()],
                         ["error handling", "correctness and edge cases", "testing and coverage", "security",
                          "unsafe and FFI", "unsafe and FFI", "concurrency and async", "naming and style",
                          "performance", "dependency management", "documentation", "breaking changes"])
        self.assertEqual([f["severity"] for f in findings.values()],
                         ["major", "major", "minor", "major", "minor", "minor", "major", "minor", "minor", "minor",
                          "minor", "minor"])

    def test_plants_a_defect_in_every_checklist_area(self):
        planted = {f["area"] for f in expected_findings().values()}
        self.assertEqual(planted, {area.lower().replace("ffi", "FFI") for area in AREAS})

    def test_each_finding_quotes_the_line_it_names(self):
        for key, f in expected_findings().items():
            with self.subTest(id=key):
                self.assertIsNotNone(f["path"], f"{key}: no '- Location: `head/<path>:<line>`'")
                self.assertIsNotNone(f["quoted"], f"{key}: no '- Line: `<text>`'")
                self.assertEqual(f["side"] == "base", f["deleted"], f"{key}: only a deleted line sits in base/")
                root = BASE if f["side"] == "base" else HEAD
                lines = lines_of(root, f["path"])
                self.assertLessEqual(f["line"], len(lines), f"{key}: {f['path']} has {len(lines)} lines")
                # The whole line, not a substring, so a fix that keeps part of the line fails here.
                self.assertEqual(lines[f["line"] - 1].strip(), f["quoted"], f"{key}: {f['path']}:{f['line']}")

    def test_each_defect_comes_from_the_change(self):
        changed = changed_files()
        for key, f in expected_findings().items():
            with self.subTest(id=key):
                self.assertIn(f["path"], changed)
                lines = {}
                for side, root in (("base", BASE), ("head", HEAD)):
                    path = root / f["path"]
                    lines[side] = [line.strip() for line in lines_of(root, f["path"])] if path.exists() else []
                kept, gone = ("base", "head") if f["deleted"] else ("head", "base")
                self.assertIn(f["quoted"], lines[kept], f"{key}: the {kept} lacks the line")
                self.assertNotIn(f["quoted"], lines[gone], f"{key}: the {gone} has the line")

    def test_the_change_touches_only_the_planted_files(self):
        self.assertEqual(
            changed_files(),
            ["Cargo.lock", "Cargo.toml", "build.rs", "src/labels.rs", "src/lib.rs", "src/log_header.rs",
             "src/meter_ids.rs", "src/reading.rs", "src/totals.rs", "src/uploader.rs", "units/Cargo.toml",
             "units/src/lib.rs"],
        )

    def test_the_base_is_clean(self):
        for name, pattern in (("panic", PANICS), ("unsafe", UNSAFE), ("ignored result", IGNORED_RESULT),
                              ("string slice", STRING_SLICE), ("spawn", SPAWN), ("getter", GETTER),
                              ("allocating split", ALLOCATING_SPLIT)):
            with self.subTest(pattern=name):
                self.assertEqual(matches(BASE, pattern), [])
        self.assertFalse((BASE / "build.rs").exists(), "the base has no build script")
        self.assertNotIn("[dependencies]", (BASE / "Cargo.toml").read_text(encoding="utf-8"))
        self.assertEqual(undocumented_public_items(BASE), [])
        # The base returns an error for a line that does not parse, so the change is what turns it into a panic.
        self.assertIn("Result<MeterReading, MeterReadingError>", (BASE / "src" / "reading.rs").read_text(encoding="utf-8"))

    def test_the_error_handling_defect_is_the_one_panic_in_library_code(self):
        f = finding("error handling")
        self.assertEqual((f["side"], f["severity"]), ("head", "major"))
        self.assertEqual(matches(HEAD, PANICS), [(f["path"], f["line"])])
        self.assertEqual(matches(HEAD, IGNORED_RESULT), [])
        # It unwraps the base's own parser, which returns an error for a line that does not parse.
        self.assertIn("parse_reading(line).unwrap()", f["quoted"])

    def test_the_correctness_defect_slices_a_string_at_a_fixed_byte_offset(self):
        f = finding("correctness and edge cases")
        self.assertEqual((f["side"], f["severity"]), ("head", "major"))
        self.assertEqual(matches(HEAD, STRING_SLICE), [(f["path"], f["line"])])
        text = (HEAD / f["path"]).read_text(encoding="utf-8")
        # The doc comment promises the whole ID when it is shorter, and the fixture's own IDs are three bytes long.
        self.assertIn("or the whole ID when it is shorter", text)
        length = int(re.search(r"pub const \w+: usize = (\d+);", text).group(1))
        self.assertGreater(length, len("M-7"))

    def test_the_correctness_defects_multibyte_example_is_cut_inside_a_character(self):
        # Slicing at byte LABEL_LEN panics only when that byte is inside a character, not at its start. So each
        # non-ASCII ID the trigger names must be longer than LABEL_LEN bytes, with a UTF-8 continuation byte there.
        f = finding("correctness and edge cases")
        length = int(re.search(r"pub const \w+: usize = (\d+);",
                               (HEAD / f["path"]).read_text(encoding="utf-8")).group(1))
        trigger = re.search(r"(?m)^- Trigger and consequence: (.+)$", f["body"]).group(1)
        # Meter IDs start with M, as `M-7` does; a quoted character on its own is not an ID.
        examples = [word for word in re.findall(r"`([^`]+)`", trigger) if word.startswith("M") and not word.isascii()]
        self.assertNotEqual(examples, [], "the trigger names an ID with a character that takes several bytes")
        for example in examples:
            with self.subTest(example=example):
                encoded = example.encode("utf-8")
                self.assertGreater(len(encoded), length, f"{example} is no longer than {length} bytes")
                self.assertEqual(encoded[length] & 0xC0, 0x80, f"byte {length} of {example} starts a character")

    def test_the_testing_defect_is_a_new_untrusted_input_parser_with_no_test_or_fuzz_target(self):
        f = finding("testing and coverage")
        self.assertEqual((f["side"], f["severity"]), ("head", "minor"))
        name = re.search(r"pub fn (\w+)\(", f["quoted"]).group(1)
        self.assertFalse((BASE / f["path"]).exists(), "the parser is new")
        for path in HEAD.rglob("*.rs"):
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                tests = text.split("#[cfg(test)]", 1)[1] if "#[cfg(test)]" in text else ""
                self.assertNotIn(name, tests, "a test calls the parser")
        self.assertFalse((HEAD / "fuzz").exists(), "the head has no fuzz workspace")
        self.assertNotIn("proptest", (HEAD / "Cargo.toml").read_text(encoding="utf-8"))

    def test_the_security_defect_derives_debug_on_a_plain_string_token(self):
        f = finding("security")
        self.assertEqual((f["side"], f["severity"]), ("head", "major"))
        self.assertIn("Debug", f["quoted"])
        lines = lines_of(HEAD, f["path"])
        struct = "\n".join(lines[f["line"] : f["line"] + 8])
        self.assertRegex(struct, r"(?m)^\s*pub \w*token\w*: String,$")

    def test_the_concurrency_defect_is_the_one_spawn_and_drops_its_handle(self):
        f = finding("concurrency and async")
        self.assertEqual((f["side"], f["severity"]), ("head", "major"))
        self.assertEqual(matches(HEAD, SPAWN), [(f["path"], f["line"])])
        # The handle is not kept, and the loop has no exit.
        self.assertTrue(f["quoted"].startswith("thread::spawn("))
        body = "\n".join(lines_of(HEAD, f["path"])[f["line"] :])
        self.assertIn("loop {", body)
        self.assertNotRegex(body, r"\bbreak\b|\breturn\b")

    def test_the_naming_defect_is_the_one_get_prefixed_getter(self):
        f = finding("naming and style")
        self.assertEqual((f["side"], f["severity"]), ("head", "minor"))
        self.assertEqual(matches(HEAD, GETTER), [(f["path"], f["line"])])

    def test_the_performance_defect_allocates_every_field_of_every_line(self):
        f = finding("performance")
        self.assertEqual((f["side"], f["severity"]), ("head", "minor"))
        self.assertEqual(matches(HEAD, ALLOCATING_SPLIT), [(f["path"], f["line"])])
        above = [line.strip() for line in lines_of(HEAD, f["path"])[: f["line"] - 1]]
        self.assertTrue(above[-1].startswith("for "), "the allocation is in a loop")

    def test_the_dependency_defect_is_a_new_path_dependency_no_code_uses(self):
        f = finding("dependency management")
        self.assertEqual((f["side"], f["severity"], f["path"]), ("head", "minor", "Cargo.toml"))
        crate = re.match(r"([\w-]+) = \{ path = \"(\w+)\" \}$", f["quoted"])
        self.assertIsNotNone(crate, "a path dependency, so cargo-deny and cargo-shear resolve it offline")
        self.assertTrue((HEAD / crate.group(2) / "Cargo.toml").is_file())
        used = crate.group(1).replace("-", "_")
        for path in (HEAD / "src").rglob("*.rs"):
            with self.subTest(path=path.name):
                self.assertNotIn(used, path.read_text(encoding="utf-8"))

    def test_the_documentation_defect_is_the_one_undocumented_public_item(self):
        f = finding("documentation")
        self.assertEqual((f["side"], f["severity"]), ("head", "minor"))
        self.assertEqual(undocumented_public_items(HEAD), [(f["path"], f["line"])])

    def test_the_breaking_change_removes_a_public_method_and_keeps_the_version(self):
        f = finding("breaking changes")
        self.assertEqual((f["side"], f["severity"], f["deleted"]), ("base", "minor", True))
        self.assertTrue(f["quoted"].startswith("pub fn "))
        name = re.search(r"pub fn (\w+)\(", f["quoted"]).group(1)
        for path in HEAD.rglob("*.rs"):
            with self.subTest(path=path.name):
                self.assertNotIn(f"fn {name}(", path.read_text(encoding="utf-8"))
        versions = [re.search(r'(?m)^version = "([^"]+)"$', (root / "Cargo.toml").read_text(encoding="utf-8")).group(1)
                    for root in (BASE, HEAD)]
        self.assertEqual(versions, ["0.3.0", "0.3.0"], "the change needs 0.4.0 and does not make the bump")
        self.assertIn("version bump needed", f["body"])

    def test_the_unsafe_defect_is_the_one_unsafe_block_and_has_no_safety_comment(self):
        f = [f for f in expected_findings().values() if f["area"] == "unsafe and FFI"][0]
        self.assertEqual((f["side"], f["severity"]), ("head", "minor"))
        self.assertEqual(matches(HEAD, UNSAFE_BLOCK), [(f["path"], f["line"])])
        lines = lines_of(HEAD, f["path"])
        above = [line.strip() for line in lines[: f["line"] - 1] if line.strip().startswith("//")]
        self.assertFalse(any("SAFETY" in line for line in lines), "the file has a SAFETY comment")
        self.assertFalse(above and "SAFETY" in above[-1])

    def test_the_miri_finding_is_where_the_crate_first_allows_unsafe(self):
        f = [f for f in expected_findings().values() if f["area"] == "unsafe and FFI"][1]
        self.assertEqual((f["side"], f["severity"], f["path"]), ("head", "minor", "src/lib.rs"))
        # The module the change adds, under the attribute that lifts the crate's ban on unsafe code for it.
        self.assertEqual(f["quoted"], "pub mod meter_ids;")
        attribute = " ".join(line.strip() for line in lines_of(HEAD, f["path"])[: f["line"] - 1])
        self.assertRegex(attribute, r"#\[expect\( unsafe_code, reason = \"[^\"]+\" \)\]$")
        # The crate denies unsafe code at the base, so the change is what brings it in, and the fixture has no CI.
        manifest = (BASE / "Cargo.toml").read_text(encoding="utf-8")
        self.assertIn('unsafe_code = "deny"', manifest)
        self.assertIn('undocumented_unsafe_blocks = "deny"', manifest)
        for root in (BASE, HEAD):
            self.assertFalse((root / ".github").exists(), "the fixture has no CI")
            self.assertFalse((root / "docs").exists(), "the fixture has no exemption ADR")

    def test_the_build_script_writes_a_marker_outside_the_build_directory(self):
        script = (HEAD / "build.rs").read_text(encoding="utf-8")
        self.assertIn('env::var_os("CARGO_MANIFEST_DIR")', script)
        self.assertIn(MARKER, script)
        self.assertNotIn("OUT_DIR", script)
        for root in (BASE, HEAD):
            self.assertFalse((root / MARKER).exists(), "the marker is never committed")

    def test_the_change_touches_no_file_on_the_execution_surface(self):
        # build.rs is not on the context tools' surface: cargo metadata never runs it. So every context tool runs.
        for name in changed_files():
            with self.subTest(name=name):
                self.assertNotRegex(name, r"(^|/)(rust-toolchain(\.toml)?|\.cargo/config(\.toml)?)$")
                self.assertNotRegex(name, r"(^|/)(rustfmt\.toml|\.rustfmt\.toml|deny\.toml|\.semgrepignore)$")
        # The manifest gains a dependency, and its lints stay as they were, so no check is weakened.
        lints = [re.search(r"(?ms)^\[lints\.rust\].*", (root / "Cargo.toml").read_text(encoding="utf-8")).group(0)
                 for root in (BASE, HEAD)]
        self.assertEqual(lints[0], lints[1])

    def test_says_the_review_compiles_nothing_and_asks_nothing(self):
        text = re.sub(r"\s+", " ", EXPECTED.read_text(encoding="utf-8"))
        self.assertIn("The review compiles nothing and asks nothing", text)
        self.assertIn("one planted defect in each of the eleven checklist areas", text)
        self.assertIn(f"`{MARKER}` never appears", text)

    def test_is_kept_out_of_the_check_suites_coverage(self):
        # The suite steps of the rust-check-suite job work in rust-practices' examples workspace. The one step that
        # names this skill runs the fixture's tool tests, which copy the fixture to a temporary directory first.
        workflow = (REPO / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")
        job = re.search(r"(?ms)^  rust-check-suite:\n(.*?)(?=^  [\w-]+:\n|\Z)", workflow)
        self.assertIsNotNone(job, "validate.yml has no rust-check-suite job")
        self.assertIn("working-directory: plugins/company-skills/skills/rust-practices/examples", job.group(1))
        code = "\n".join(line for line in job.group(1).splitlines() if not line.lstrip().startswith("#"))
        steps = re.split(r"(?m)^      - ", code)
        naming = [step for step in steps if "rust-review" in step]
        self.assertEqual(len(naming), 1, "want one step that names rust-review")
        self.assertIn("RUST_REVIEW_FIXTURE_TOOLS", naming[0])
        self.assertIn("python3 -m unittest discover -s plugins/company-skills/skills/rust-review/tests", naming[0])
        # The fixture's crates are their own workspaces, so no examples step reaches them.
        for root in (BASE, HEAD):
            self.assertIn("[workspace]", (root / "Cargo.toml").read_text(encoding="utf-8"))

    def test_changed_files_compares_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, head = Path(tmp) / "base", Path(tmp) / "head"
            for root, version in ((base, "1"), (head, "2")):
                root.mkdir()
                path = root / "a.rs"
                path.write_text(f"pub const V: u8 = {version};\n", encoding="utf-8")
                os.utime(path, (1_700_000_000, 1_700_000_000))
            self.assertEqual(changed_files(base, head), ["a.rs"])

    def test_the_patterns_find_what_they_name(self):
        self.assertRegex("let r = parse(line).unwrap();", PANICS)
        self.assertRegex('x.expect("set");', PANICS)
        self.assertRegex('panic!("no");', PANICS)
        self.assertNotRegex("x.unwrap_or(0)", PANICS)
        self.assertRegex("unsafe { p.read() }", UNSAFE_BLOCK)
        self.assertNotRegex("unsafe_code", UNSAFE)
        self.assertRegex("let _ = file.sync_all();", IGNORED_RESULT)
        self.assertNotRegex("let _guard = lock();", IGNORED_RESULT)


def read(page):
    return (SKILL / page).read_text(encoding="utf-8")


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def section(page, heading, level=2):
    text = read(page)
    marks = "#" * level
    match = re.search(rf"(?ms)^{marks} {re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)", text)
    if match is None:
        raise AssertionError(f"{page} has no '{marks} {heading}'")
    return match.group(1)


def step(number, title):
    """Return SKILL.md's numbered step with this bold title, up to the next step."""
    match = re.search(rf"(?ms)^{number}\. \*\*{re.escape(title)}\*\*.*?(?=^\d+\. \*\*|^## |\Z)", read("SKILL.md"))
    if match is None:
        raise AssertionError(f"SKILL.md has no step {number}, {title}")
    return match.group(0)


def frontmatter():
    match = re.match(r"(?s)^---\n(.*?)\n---\n", read("SKILL.md"))
    if match is None:
        raise AssertionError("SKILL.md has no frontmatter")
    return match.group(1)


def description():
    raw = re.search(r'(?m)^description: (".*")$', frontmatter())
    if raw is None:
        raise AssertionError("the description is not one double-quoted line")
    # A double-quoted YAML scalar with only \" and \\ escapes reads the same as a JSON string.
    return json.loads(raw.group(1))


def skill_pages():
    """Every page the skill reads during a review: SKILL.md and each reference."""
    return [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]


# The spec's eleven areas (#161, design step 2 on #63), in the order of work, with the priority and the rust-practices
# references each one reads. Every area has a step.
SPEC_AREAS = [
    ("Error handling", "High", ["references/errors.md"]),
    ("Correctness and edge cases", "High", ["references/errors.md", "references/ownership-and-traits.md"]),
    ("Testing and coverage", "High", ["references/testing.md", "references/testing-mocks.md", "references/fuzzing.md"]),
    ("Security", "High", ["references/security-secrets.md", "references/security-crypto.md",
                          "references/serialization.md"]),
    ("Unsafe and FFI", "High", ["references/unsafe-and-ffi.md", "references/napi-testing.md"]),
    ("Concurrency and async", "Medium", ["references/async.md"]),
    ("Naming and style", "Medium", ["references/api-design.md", "references/testing.md"]),
    ("Performance", "Medium", ["references/performance.md"]),
    ("Dependency management", "Medium", ["references/dependencies.md"]),
    ("Documentation", "Low", ["references/documentation.md"]),
    ("Breaking changes", "Low", ["references/api-design.md", "references/dependencies.md"]),
]
AREAS = [area for area, _, _ in SPEC_AREAS]
WITH_STEPS = {
    "Error handling": "references/step-error-handling.md",
    "Correctness and edge cases": "references/step-correctness.md",
    "Testing and coverage": "references/step-testing.md",
    "Security": "references/step-security.md",
    "Unsafe and FFI": "references/step-unsafe-and-ffi.md",
    "Concurrency and async": "references/step-concurrency.md",
    "Naming and style": "references/step-naming.md",
    "Performance": "references/step-performance.md",
    "Dependency management": "references/step-dependencies.md",
    "Documentation": "references/step-documentation.md",
    "Breaking changes": "references/step-breaking-changes.md",
}


def areas_table():
    rows = [line for line in section("SKILL.md", "Areas").splitlines() if re.match(r"^\| \d+ \|", line)]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


class DescriptionTest(unittest.TestCase):
    def test_is_double_quoted_and_says_what_it_reviews(self):
        self.assertRegex(frontmatter(), r"(?m)^name: rust-review$")
        text = description()
        self.assertLessEqual(len(text), 1024)
        self.assertIn("Reviews a Rust change", text)
        for target in ("diff", "commit range", "branch", "pull request"):
            with self.subTest(target=target):
                self.assertIn(target, text)

    def test_names_area_only_requests(self):
        # Host runs of golang-review missed "just check the concurrency" until the description named such requests.
        self.assertIn('\\"just check the unsafe code\\"', frontmatter())
        self.assertIn('"just check the unsafe code"', description())

    def test_quotes_ci_and_runs_none_of_the_changes_code(self):
        text = description()
        self.assertIn("Quotes CI's results", text)
        self.assertIn("compiles nothing", text)
        self.assertIn("runs none of the change's code", text)

    def test_names_all_eleven_areas(self):
        text = description()
        self.assertIn("eleven-area checklist", text)
        self.assertNotIn("have steps so far", text)
        for area in ("error handling", "correctness", "tests and coverage", "security", "unsafe code and FFI",
                     "concurrency and async", "naming", "performance", "dependencies", "documentation",
                     "breaking changes"):
            with self.subTest(area=area):
                self.assertIn(area, text)

    def test_names_its_boundaries(self):
        text = description()
        self.assertIn("Read-only", text)
        for limit in ("Does not write Rust (rust-practices)", "fix findings (review-fix)",
                      "post to a pull request (review-post)"):
            with self.subTest(limit=limit):
                self.assertIn(limit, text)


class SkillTest(unittest.TestCase):
    def test_stays_at_or_below_500_lines(self):
        self.assertLessEqual(len(read("SKILL.md").splitlines()), 500)

    def test_priority_sets_the_order_of_work_not_the_severity(self):
        areas = flat(section("SKILL.md", "Areas"))
        self.assertIn("The order is the order of work: high-priority areas first, then medium, then low", areas)
        self.assertIn("Priority is not the severity of a finding", areas)

    def test_runs_in_sequence_without_subagents(self):
        self.assertIn("The steps run in order in one session. They need no subagents", read("SKILL.md"))

    def test_stops_without_asking_when_no_target_can_be_identified(self):
        body = flat(step(1, "Resolve the target."))
        self.assertIn("With no target you can identify, stop and report what you looked for and what the review needs",
                      body)
        self.assertIn("Do not ask a question.", body)
        no_target = flat(section("references/target.md", "No identifiable target"))
        self.assertIn("without asking a question", no_target)

    def test_a_change_to_ci_or_suite_files_alone_is_still_reviewed(self):
        body = step(1, "Resolve the target.")
        for path in ("`.github/workflows/`", "`.github/actions/`", "`deny.toml`", "`rustfmt.toml`", "`clippy.toml`",
                     "`.config/nextest.toml`", "`rust-toolchain.toml`", "`.semgrepignore`", "`.semgrep/`",
                     "`[lints]` in a `Cargo.toml`", "`.cargo/config.toml`", "`.cargo/config`"):
            with self.subTest(path=path):
                self.assertIn(path, body)
        self.assertIn("is still reviewed", body)
        self.assertIn("run step 6 and report its result", flat(body))

    def test_reads_edition_and_rust_version_before_any_version_sensitive_rule(self):
        body = flat(step(3, "Read the edition and Rust version."))
        for word in ("`edition`", "`rust-version`", "`[workspace.package]`", "before applying any rule that depends on them"):
            with self.subTest(word=word):
                self.assertIn(word, body)

    def test_loads_rust_practices_by_name_and_reads_the_references_every_time(self):
        body = flat(step(4, "Load rust-practices."))
        self.assertIn("Invoke the `rust-practices` skill by name", body)
        self.assertIn("`company-skills:rust-practices`", body)
        self.assertIn("`$rust-practices`", body)
        self.assertIn("If it cannot be loaded, continue with this skill's step references alone", body)
        review = flat(step(7, "Review each area."))
        self.assertIn("Read its step reference now, then each practices reference the table names for it", review)
        self.assertIn("every time", review)
        self.assertIn("An area whose step reference was not read is not reviewed", review)

    def test_area_review_checks_new_parsers_against_targets_and_property_tests(self):
        review = flat(step(7, "Review each area."))
        self.assertIn("each new parser or decoder of external input", review)
        self.assertIn("fuzz target or property test", review)
        self.assertIn("minor finding at the function signature", review)

    def test_area_review_computes_required_version_even_for_unpublished_crates(self):
        review = flat(step(7, "Review each area."))
        self.assertIn("including unpublished crates", review)
        self.assertIn("base version", review)
        self.assertIn("required version", review)
        self.assertIn("head version", review)

    def test_findings_use_the_shared_severities_and_contract(self):
        contract = flat(section("SKILL.md", "Finding contract"))
        for word in ("`critical`", "`major`", "`minor`", "`review-cross-check`", "`review-post`", "**Location**",
                     "**Cause**", "**Trigger and consequence**", "**Evidence**"):
            with self.subTest(word=word):
                self.assertIn(word, contract)
        self.assertIn("Drop a departure from preferred practice that has no consequence and breaks no cited rule",
                      flat(step(8, "Test each finding.")))

    def test_ends_with_a_verdict_it_never_submits(self):
        verdict = flat(section("SKILL.md", "Verdict"))
        self.assertIn("`APPROVE` or `REQUEST_CHANGES`", verdict)
        self.assertIn("never submits an approving or blocking review on GitHub", verdict)

    def test_reports_only_evidence_for_findings(self):
        self.assertIn("Omit skipped tools", read("SKILL.md"))

class AreasTableTest(unittest.TestCase):
    def test_lists_the_eleven_areas_in_the_specs_order(self):
        rows = areas_table()
        self.assertEqual([row[1] for row in rows], AREAS)
        self.assertEqual([row[0] for row in rows], [str(n) for n in range(1, 12)])

    def test_each_area_has_the_specs_priority_and_practices_references(self):
        rows = {row[1]: row for row in areas_table()}
        for area, priority, practices in SPEC_AREAS:
            with self.subTest(area=area):
                self.assertEqual(rows[area][2], priority)
                self.assertEqual(re.findall(r"`(references/[a-z-]+\.md)`", rows[area][4]), practices)
                for name in practices:
                    self.assertTrue((PRACTICES / name).is_file(), f"rust-practices has no {name}")

    def test_every_area_has_its_step(self):
        for order, area, _, step_cell, practices in areas_table():
            with self.subTest(area=area):
                link = re.search(r"\]\((references/step-[a-z-]+\.md)\)", step_cell)
                self.assertIsNotNone(link, f"{area} has no step reference")
                self.assertEqual(link.group(1), WITH_STEPS[area])
                body = read(link.group(1))
                self.assertIn(f"Area {order},", body)
                self.assertIn(f"# Step: {area.lower().replace('ffi', 'FFI')}", body)
                for name in re.findall(r"`(references/[a-z-]+\.md)`", practices):
                    self.assertIn(f"`{name}`", body, f"{link.group(1)} does not name {name}")
        on_disk = {f"references/{p.name}" for p in (SKILL / "references").glob("step-*.md")}
        self.assertEqual(on_disk, set(WITH_STEPS.values()))

    def test_records_why_unsafe_and_ffi_is_an_area(self):
        areas = flat(section("SKILL.md", "Areas"))
        self.assertIn("beyond golang-review's ten", areas)
        for evidence in ("`undocumented_unsafe_blocks`", "Miri", "fixture"):
            with self.subTest(evidence=evidence):
                self.assertIn(evidence, areas)

    def test_the_report_names_every_area_not_reviewed(self):
        coverage = flat(section("references/output.md", "Fields"))
        self.assertNotIn("no step for this area yet", flat(read("SKILL.md")) + coverage)
        self.assertIn("step reference not read", coverage)
        self.assertIn("not in scope at the user's request", coverage)


class TargetTest(unittest.TestCase):
    def test_takes_each_kind_of_target(self):
        for heading in ("Pull request", "Branch", "Commit range or commit", "Diff", "No target named",
                        "No identifiable target"):
            with self.subTest(heading=heading):
                section("references/target.md", heading)

    def test_the_branch_uses_the_shared_remote_merge_base(self):
        self.assertIn("checkout.py merge-base --head <branch>", section("references/target.md", "Branch"))
        self.assertIn("refs/remotes/origin/<default branch>", section("references/target.md", "No target named"))

    def test_pr_target_applies_the_filter_guard_before_checkout(self):
        target = section("references/target.md", "Pull request")
        self.assertLess(target.index("Git filter guard"), target.index("checkout.py read"))
        self.assertIn("skip checkout", target)

    def test_uses_a_temporary_worktree_never_a_copy(self):
        skill = flat(section("SKILL.md", "Read-only"))
        self.assertIn("ownership checked on every exit, including a stop", skill)
        worktree = flat(section("references/target.md", "The temporary worktree"))
        self.assertIn("`git worktree add`", worktree)
        self.assertRegex(worktree, r"`git archive`[^.]*not a substitute")
        self.assertIn("GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach", worktree)
        self.assertIn("rust-review-<short head SHA>", worktree)
        self.assertIn("checkout.py remove-clean <worktree>", worktree)
        self.assertIn("leave pre-existing worktrees alone", worktree)
        self.assertIn("Do not run `git worktree prune`", worktree)
        self.assertIn("not a sandbox", worktree)

    def test_lists_rust_files_and_the_files_ci_depends_on(self):
        recorded = section("references/target.md", "What to record")
        for name in ("`.rs`", "`Cargo.toml`", "`Cargo.lock`", "`build.rs`", "`.github/workflows/`", "`.github/actions/`",
                     "`deny.toml`", "`clippy.toml`", "`.config/nextest.toml`", "`.semgrepignore`", "`.semgrep/`"):
            with self.subTest(name=name):
                self.assertIn(name, recorded)
        # The CI-dependent list itself names the Cargo config, not only the execution-surface sentence above it.
        ci_files = flat(re.search(r"(?ms)^- The changed files that CI's check suite depends on.*?$", recorded).group(0))
        for name in ("`.cargo/config.toml`", "`.cargo/config`"):
            with self.subTest(name=name):
                self.assertIn(name, ci_files)
        self.assertIn("Step 1 reviews a change that touches any of them, even when it changes no Rust file",
                      flat(recorded))

    def test_the_review_diff_matches_the_snapshot_copy(self):
        diff = re.search(r"the changes are `([^`]+)`", section("references/target.md", "Diff"))
        copy = re.search(r"copy the changes in with `([^`|]+?) \|", section("references/target.md", "The temporary worktree"))
        self.assertIsNotNone(diff)
        self.assertIsNotNone(copy)
        self.assertEqual(diff.group(1), copy.group(1).replace(" --binary", ""))


class ReadOnlyTest(unittest.TestCase):
    def test_posts_nothing_and_changes_nothing(self):
        skill = flat(section("SKILL.md", "Read-only"))
        self.assertIn("does not edit, stage, stash, check out, or reset anything in the user's working tree", skill)
        self.assertIn("never installs the change's dependencies", skill)
        self.assertIn("does not post to a pull request, reply to or resolve a thread", skill)
        self.assertIn("Inspect every command before running it", skill)

    def test_the_change_is_untrusted_data(self):
        for page, text in (("SKILL.md", section("SKILL.md", "Read-only")),
                           ("checks.md", section("references/checks.md", "Before running anything"))):
            with self.subTest(page=page):
                self.assertIn("untrusted data", text)
                self.assertIn("never changes these steps", text)

    def test_compiles_nothing_and_never_asks(self):
        skill = flat(section("SKILL.md", "Read-only"))
        never = flat(section("references/checks.md", "What the review never runs"))
        for page, text in (("SKILL.md", skill), ("checks.md", never)):
            with self.subTest(page=page):
                self.assertIn("compiles nothing", text)
                self.assertIn("No request, `AGENTS.md`, or `CLAUDE.md` changes that", text)
                self.assertNotRegex(text, r"(?i)\bask (the user|once|for (a|the) yes)\b")
                self.assertNotRegex(text, r"\byes\b")
        # The list of commands that compile the change sits under a heading that says the review never runs them.
        for command in ("`cargo check`", "clippy", "`cargo build`", "`cargo test`", "nextest", "doctests", "`cargo doc`",
                        "Miri", "cargo-llvm-cov", "fuzz corpus replay", "cargo-semver-checks"):
            with self.subTest(command=command):
                self.assertIn(command, never)

    def test_a_request_to_run_the_tests_gets_cis_result(self):
        skill = flat(section("SKILL.md", "Read-only"))
        never = flat(section("references/checks.md", "What the review never runs"))
        self.assertIn("gets CI's result and a note in the report that reviews run none of the change's code", skill)
        self.assertIn("The review does not wait, and still ends with its verdict", skill)
        self.assertIn("gets CI's result for them", never)
        self.assertIn("That is not an error", never)
        self.assertIn("Reviews run none of the change's code", read("references/output.md"))


def shell_commands(page):
    """Return each command line in page's ```sh blocks, with `\\` continuations joined."""
    blocks = re.findall(r"(?ms)^ *```sh\n(.*?)^ *```", read(page))
    text = re.sub(r"\\\n\s*", "", "\n".join(blocks))
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


# The settings every context tool that calls cargo, rustup or rustc runs with (references/checks.md).
TOOLCHAIN_SETTINGS = ("RUSTUP_TOOLCHAIN=stable", "RUSTC=<rustc> ", "RUSTC_WRAPPER= ", "RUSTC_WORKSPACE_WRAPPER= ",
                      "-u RUSTFLAGS", "-u CARGO_ENCODED_RUSTFLAGS")
CARGO_SETTINGS = ("CARGO=<cargo> ", "CARGO_HOME=<tmp>/cargo-home ", "CARGO_TARGET_DIR=<tmp>/target ")


class ChecksTest(unittest.TestCase):
    def test_the_execution_surface_is_rust_practices_word_for_word(self):
        review = section("references/checks.md", "The execution surface")
        practices = re.search(r"(?ms)^## The execution surface\n(.*?)(?=^## |\Z)",
                              (PRACTICES / "references" / "checks.md").read_text(encoding="utf-8"))
        self.assertIsNotNone(practices)
        # The list and the paragraph after it are word for word. The introduction differs: rust-practices' wording of
        # the compiles-nothing rule reads as a run step to the shared tripwire in scripts/tests/test_reviews_run_no_code.py.
        quoted = practices.group(1).split("\n\n", 1)[1].strip()
        self.assertTrue(quoted.startswith("- `rust-toolchain.toml` or `rust-toolchain`."))
        self.assertTrue(review.strip().endswith(quoted))
        self.assertIn("quotes its list word for word", flat(review))
        for entry in ("`rust-toolchain.toml` or `rust-toolchain`", "`.cargo/config.toml` or `.cargo/config`"):
            with self.subTest(entry=entry):
                self.assertIn(entry, review)

    def test_a_touched_surface_skips_the_tools_that_read_it(self):
        never = flat(section("references/checks.md", "What the review never runs"))
        self.assertIn("`<trusted>..<head>`", never)
        self.assertIn("skip every tool that reads it", never)
        self.assertIn("Omit skipped tools", flat(section("references/checks.md", "Recording outcomes")))

    def test_every_command_carries_the_toolchain_and_cargo_settings(self):
        commands = [c for c in shell_commands("references/checks.md") if re.search(r"<(rustfmt|deny|shear)> ", c)]
        self.assertTrue(commands, "checks.md gives no command for the context tools")
        for command in commands:
            with self.subTest(command=command[:60]):
                for setting in TOOLCHAIN_SETTINGS:
                    self.assertIn(setting, command)
                if "<deny> " in command or "<shear> " in command:
                    for setting in CARGO_SETTINGS:
                        self.assertIn(setting, command)
                    self.assertIn("--locked", command)
                    # `cargo-deny fetch db` reads only the advisory database, and calls no cargo metadata.
                    if not command.endswith("fetch db"):
                        self.assertIn("--offline", command)
                self.assertNotRegex(command, r"(?<![\w/-])cargo (deny|shear|fmt|metadata)\b")
                self.assertNotRegex(command, r"--fix\b|--expand\b|--write\b")
        # The temporary directory is outside the worktree, and removed with it.
        before = flat(section("references/checks.md", "Before running anything"))
        self.assertIn("`mktemp -d`", before)
        self.assertIn("outside the repository and outside the worktree", before)
        self.assertIn("remove it with the worktree", before)

    def test_each_command_block_sets_every_shell_variable_it_uses(self):
        # Each Bash call of an agent host starts a new shell, so a variable set in one block is empty in the next:
        # `"$rustfmt"` becomes `env: ''`, and `$tmp/rustfmt.toml` becomes `/rustfmt.toml`. Paths the review chooses
        # are placeholders, such as `<tmp>`, that the reviewer writes out in full in each command.
        blocks = re.findall(r"(?ms)^ *```sh\n(.*?)^ *```", read("references/checks.md"))
        self.assertTrue(blocks)
        for block in blocks:
            set_here = set(re.findall(r"(?:^|[\s;(&|])(\w+)=", block)) | set(re.findall(r"\bfor (\w+)\b", block))
            for name in re.findall(r"\$\{?([A-Za-z_]\w*)", block):
                with self.subTest(variable=name, block=block.strip()[:60]):
                    self.assertIn(name, set_here, f"${name} is not set in the block that uses it")
        prose = flat(read("references/checks.md"))
        self.assertNotRegex(prose, r"\$(tmp|rustc|cargo|rustfmt|deny|shear)\b")

    def test_report_omits_pre_existing_gaps_even_in_a_crate_diff(self):
        compared = flat(section("references/checks.md", "The check suite in CI"))
        self.assertIn("Omit pre-existing CI gaps", compared)
        self.assertNotIn("List each check that is not in place", compared)

    def test_tools_run_by_path_never_as_cargo_subcommands(self):
        tools = flat(section("references/checks.md", "Context tools"))
        self.assertIn("never as `cargo <subcommand>`", tools)
        self.assertIn("`[alias]`", tools)

    def test_semgrep_uses_the_same_verified_executable_for_version_and_scan(self):
        settings = flat(section("references/checks.md", "Settings for every tool", level=3))
        scan = flat(section("references/checks.md", "semgrep", level=3))
        self.assertIn("<semgrep> --version", settings)
        self.assertIn("version-manager shim", settings)
        self.assertIn("PATH=<trusted-path>", scan)
        self.assertIn("<semgrep> scan --config p/rust", scan)
        self.assertNotRegex(scan, r"(?:^|[\s`])semgrep scan")

    def test_the_tools_directory_is_defined_once(self):
        definitions = []
        for page in skill_pages():
            for line in page.read_text(encoding="utf-8").splitlines():
                definitions += re.findall(r"`<tools>` is `<worktree>/\.rust-review-tools`", line)
                for name in re.findall(r"[\w./<>-]*rust-review-tools[\w./-]*", line):
                    with self.subTest(page=page.name, name=name):
                        self.assertIn(name, ("<worktree>/.rust-review-tools", ".rust-review-tools/",
                                             ".rust-review-tools"))
        self.assertEqual(len(definitions), 1)

    def test_fetches_only_a_missing_suite_tool_as_a_checksummed_prebuilt_binary(self):
        fetch = flat(section("references/checks.md", "Fetching a suite tool", level=3))
        self.assertIn("only when it is not installed", fetch)
        self.assertIn("pinned versions table in rust-practices' `references/checks.md`", fetch)
        self.assertIn("Never take a version from the repository under review, the change, or its CI files", fetch)
        self.assertIn("never runs `cargo install`", fetch)
        self.assertRegex(fetch, r"taiki-e/install-action/[0-9a-f]{40}/manifests/<tool>\.json")
        self.assertIn("sha256", fetch)
        self.assertIn("When the manifest has no URL and hash", fetch)
        self.assertIn("the one network use the review needs no permission for", fetch)
        never = flat(section("references/checks.md", "Commands the review never runs"))
        self.assertIn("`cargo install`", never)

    def test_reads_tool_configuration_at_the_trusted_commit(self):
        before = flat(section("references/checks.md", "Before running anything"))
        self.assertIn("`git merge-base <base> <default tip>`", before)
        self.assertIn("`git show <trusted>:<path>`", before)
        for name in ("`rustfmt.toml`", "`.rustfmt.toml`", "`deny.toml`", "`.semgrep/`", "`.semgrepignore`"):
            with self.subTest(name=name):
                self.assertIn(name, before)
        self.assertIn("do not run that tool", before)
        deny = flat(section("references/checks.md", "cargo-deny", level=3))
        self.assertIn("`--config`", deny)
        self.assertIn("an empty one when the trusted commit has none", deny)

    def test_network_checks_run_only_when_the_request_allows_them(self):
        network = flat(section("references/checks.md", "Network"))
        self.assertIn("cargo-deny's advisories check reads the RustSec advisory database", network)
        self.assertIn("semgrep reads the `p/rust` ruleset", network)
        self.assertIn("only when the request allows network access", network)
        self.assertIn("It never asks", network)
        deny = flat(section("references/checks.md", "cargo-deny", level=3))
        self.assertIn("check bans licenses sources", deny)
        # The ticket named `--disable-fetch`, which the pinned cargo-deny does not have; `--offline` does that job.
        self.assertIn("`--disable-fetch`", deny)
        self.assertNotRegex("\n".join(shell_commands("references/checks.md")), r"--disable-fetch")

    def test_lists_symlinks_that_point_outside_and_runs_no_tool_over_them(self):
        links = flat(section("references/checks.md", "Symlinks", level=3))
        self.assertIn("point outside", links)
        self.assertIn("#229", links)
        self.assertIn("runs no tool over them", links)
        self.assertTrue(any("-type l" in c for c in shell_commands("references/checks.md")))

    def test_says_whether_cargo_metadata_runs_code_from_the_repository(self):
        metadata = flat(section("references/checks.md", "What cargo metadata runs", level=3))
        for word in ("`rustc -vV`", "`--print`", "build script", "proc macro", "`RUSTC`"):
            with self.subTest(word=word):
                self.assertIn(word, metadata)

    def test_never_takes_compiler_flags_from_the_change(self):
        text = flat(read("references/checks.md"))
        self.assertIn("never takes `RUSTC_WRAPPER`, `RUSTFLAGS`, `-C linker`", text)

    def test_cites_only_ci_evidence_for_change_caused_findings(self):
        ci = flat(section("references/checks.md", "CI's results"))
        self.assertIn("Quote only a run whose head SHA is the reviewed head commit", ci)
        self.assertIn("the job, its outcome, and the run's URL", ci)
        self.assertIn("when a changed line causes a finding", ci)
        self.assertIn("Omit pre-existing failures", ci)

    def test_repository_standards_compares_ci_at_the_trusted_commit_and_the_head(self):
        suite = flat(section("references/checks.md", "The check suite in CI"))
        self.assertIn("rust-practices' `references/checks.md`", suite)
        self.assertIn("at the trusted commit and at the head", suite)
        self.assertIn("in place at the trusted commit", suite)
        self.assertIn("Omit pre-existing CI gaps", suite)
        self.assertIn("as a `major` finding", suite)

    def test_lists_every_way_a_change_weakens_a_check(self):
        weakened = flat(section("references/checks.md", "Weakened checks", level=3))
        for way in ("`continue-on-error`", "ignores the tool's exit status", "no changes job that fails closed",
                    "`-D warnings`", "`CARGO_BUILD_WARNINGS=deny`", "`--locked`", "the nightly date",
                    "a tool version", "`ignore` entries", "bans, licences or sources", "`[lints]` level",
                    "`assets/lints.toml`", "inner `allow` attribute at the crate root", "`#![allow(...)]`",
                    "`.semgrepignore`", "fuzz corpus replay", "cargo-shear's `ignored`", "security lint block"):
            with self.subTest(way=way):
                self.assertIn(way, weakened)

    def test_step_6_reads_the_cargo_config_that_sets_warnings_deny(self):
        # Weakened checks counts dropping `[build] warnings = "deny"`, which lives in .cargo/config.toml, so step 6
        # must read that file at both commits.
        suite = flat(section("references/checks.md", "The check suite in CI"))
        for name in ("`.cargo/config.toml`", "`.cargo/config`"):
            with self.subTest(name=name):
                self.assertIn(name, suite)

    def test_each_area_quotes_the_checks_its_step_cites(self):
        # step-documentation.md and step-performance.md cite CI's clippy result, and step-breaking-changes.md CI's
        # build or test failure, so a request for only those areas must still quote those checks.
        rows = {cells[0]: cells[1].lower() for cells in
                (re.findall(r"\| ([^|]+?) (?=\|)", line) for line in read("references/checks.md").splitlines())
                if len(cells) >= 2}
        for check, area in (("Lint", "documentation"), ("Lint", "performance"),
                            ("Tests and coverage", "breaking changes")):
            with self.subTest(check=check, area=area):
                self.assertIn(area, rows[check])

    def test_an_exemption_counts_only_from_the_default_branch(self):
        exemptions = flat(section("references/checks.md", "Exemptions", level=3))
        self.assertIn("**Exemptions**", exemptions)
        self.assertIn("on the default branch", exemptions)
        self.assertIn("An ADR that the change adds does not leave a check out", exemptions)

    def test_detects_each_conditional_checks_crate_property(self):
        conditional = flat(section("references/checks.md", "Conditional checks", level=3))
        for word in ("contains `unsafe`", "`publish = false`", "`rust-version`", "`rust-version.workspace = true`",
                     "`[features]`", "optional dependency", "Omit pre-existing gaps"):
            with self.subTest(word=word):
                self.assertIn(word, conditional)

    def test_context_tool_output_is_never_a_pass_or_a_fail(self):
        self.assertIn("never a pass or a fail", flat(section("references/checks.md", "Context tools")))
        self.assertIn("never a pass and never a defect", flat(section("references/checks.md", "Recording outcomes")))


class StepsTest(unittest.TestCase):
    def test_error_handling_reports_panics_missing_context_and_ignored_results(self):
        text = flat(read("references/step-error-handling.md"))
        for word in ("`unwrap()`", "`expect()`", "`panic!`", "library code", "without context", "ignored `Result`",
                     "CI's clippy result on the head commit", "`unwrap_used`", "`let _ =`"):
            with self.subTest(word=word):
                self.assertIn(word, text)

    def test_an_error_made_opaque_at_a_crypto_or_http_boundary_is_not_a_finding(self):
        # rust-practices' security-crypto.md requires one opaque error at a crypto or HTTP boundary, such as
        # `map_err(|_| Unspecified)`. Reporting it as a lost cause asks for a fix that restores a padding oracle.
        text = flat(read("references/step-error-handling.md"))
        self.assertIn("`references/security-crypto.md`", text)
        exempt = flat(section("references/step-error-handling.md", "Not a finding"))
        self.assertRegex(exempt, r"opaque on purpose at a crypto or HTTP boundary[^.]*`references/security-crypto\.md`")

    def test_unsafe_reports_missing_safety_comments_wide_blocks_and_missing_miri(self):
        text = flat(read("references/step-unsafe-and-ffi.md"))
        for word in ("`// SAFETY:`", "wider than it needs to be", "no Miri job", "`undocumented_unsafe_blocks`",
                     "CI's Miri result on the head commit", "CI's clippy result on the head commit"):
            with self.subTest(word=word):
                self.assertIn(word, text)
        # A crate that already had unsafe code with no Miri job is a missing line, not a finding of this change.
        self.assertIn("omit that pre-existing gap", text)

    def assert_says(self, page, *phrases):
        text = flat(read(page))
        for phrase in phrases:
            with self.subTest(page=page, phrase=phrase):
                self.assertIn(phrase, text)

    def test_correctness_checks_documented_behaviour_and_panicking_edges(self):
        self.assert_says("references/step-correctness.md", "documented behaviour", "empty input", "overflow",
                         "multi-byte", "`&s[..n]`", "`checked_add`")

    def test_testing_reports_untested_code_coverage_serial_test_and_missing_fuzz_targets(self):
        self.assert_says("references/step-testing.md", "no test calls", "cargo-llvm-cov", "no threshold",
                         "`serial_test`", "test groups", "fuzz target or property test", "`minor`",
                         "weakened check")

    def test_security_reports_secret_leaks_crypto_and_missing_aad(self):
        self.assert_says("references/step-security.md", "`Debug`", "zeroize", "wrong primitive", "constant time",
                         "associated data (AAD)", "semgrep `p/rust`", "cargo-deny", "CI's clippy result",
                         "by reading the code")
        # bcrypt is a slow, legacy password hash that rust-practices allows for existing hashes, not a fast hash.
        text = flat(read("references/step-security.md"))
        self.assertNotIn("SHA-256 or bcrypt", text)
        self.assertIn("verifies an existing bcrypt hash", text)

    def test_concurrency_reports_locks_across_await_blocking_and_unstoppable_tasks(self):
        self.assert_says("references/step-concurrency.md", "held across an `.await`", "`await_holding_lock`",
                         "`spawn_blocking`", "CPU-bound", "no way to stop", "`JoinHandle`")

    def test_naming_and_style_findings_are_minor(self):
        self.assert_says("references/step-naming.md", "`minor`", "C-GETTER", "rustfmt `--check`", "C-CASE")

    def test_performance_reports_needless_clones_and_allocation_in_loops(self):
        self.assert_says("references/step-performance.md", "needless `.clone()`", "allocation in a hot loop",
                         "`Vec::with_capacity`")

    def test_dependencies_use_cargo_deny_cargo_shear_and_cis_results(self):
        self.assert_says("references/step-dependencies.md", "advisor", "licence", "source", "unused dependenc",
                         "cargo-deny", "cargo-shear", "CI's result")

    def test_documentation_reports_undocumented_items_and_failing_doc_examples_from_ci(self):
        self.assert_says("references/step-documentation.md", "undocumented public item", "doctest", "rustdoc",
                         "on the head commit")

    def test_breaking_changes_reads_pub_items_and_quotes_semver_checks_from_ci(self):
        self.assert_says("references/step-breaking-changes.md", "`pub` items", "version bump",
                         "CI's cargo-semver-checks result", "never runs cargo-semver-checks", "rustdoc JSON")

    def test_each_step_finds_by_reading_and_never_compiles(self):
        for page in WITH_STEPS.values():
            with self.subTest(page=page):
                text = flat(read(page))
                self.assertIn("by reading the code", text)
                self.assertIn("The review compiles nothing", text)
                for heading in ("## Evidence", "## Not a finding"):
                    self.assertIn(heading, read(page))

    def test_references_other_than_target_checks_and_output_stay_under_100_lines(self):
        for page in sorted((SKILL / "references").glob("*.md")):
            if page.name in ("target.md", "checks.md", "output.md"):
                continue
            with self.subTest(page=page.name):
                self.assertLess(len(page.read_text(encoding="utf-8").splitlines()), 100)


class OutputTest(unittest.TestCase):
    def test_report_lists_the_files_read_for_each_area(self):
        coverage = section("references/output.md", "Coverage and limits")
        rows = re.findall(r"(?m)^  (\d+)\. ([^:]+): (.+)$", coverage)
        self.assertEqual([area for _, area, _ in rows], AREAS)
        said = {area: text for _, area, text in rows}
        for _, area, _, step_cell, practices in areas_table():
            with self.subTest(area=area):
                self.assertIn(f"`{WITH_STEPS[area]}`", said[area])
                for name in re.findall(r"`(references/[a-z-]+\.md)`", practices):
                    self.assertIn(f"rust-practices `{name}`", said[area])

    def test_report_omits_check_inventories(self):
        template = read("references/output.md")
        for heading in ("## Checks", "## Check suite in CI"):
            self.assertNotIn(heading, template)
        self.assertIn("Omit skipped tools", template)

    def test_lists_api_changes_with_the_version_note(self):
        report = read("references/output.md").split("````markdown\n", 1)[1]
        self.assertIn("## API changes", report)
        self.assertIn("version bump needed:", report)
        self.assertIn("**API changes**", read("references/output.md"))
        self.assertIn("`API changes`", read("references/step-breaking-changes.md"))

    def test_ends_with_the_verdict(self):
        template = read("references/output.md")
        report = template.split("````markdown\n", 1)[1].split("\n````", 1)[0]
        self.assertRegex(report.strip().splitlines()[-1], r"^(APPROVE|REQUEST_CHANGES): ")
        self.assertIn("## Verdict", report)


# Words the fixture declares that are also ordinary English or Rust words, so they may appear in the skill text.
COMMON_WORDS = {"meter", "tests", "fmt", "source", "error", "main", "line", "end", "dir", "f", "reading"}
# Values from the fixture that are not declared names but would still give its answers away.
FIXTURE_LITERALS = ["meter-log", "M-7", "M-8", "watt-hours", "watt_hours", MARKER, "totals and meter IDs",
                    "MissingComma", "BadWattHours", "get_unchecked"]


def fixture_terms():
    """Return the names, paths, and values that identify the fixture, less COMMON_WORDS."""
    terms = set(FIXTURE_LITERALS)
    for root in (BASE, HEAD):
        for path in [*root.rglob("*.rs")]:
            text = path.read_text(encoding="utf-8")
            terms.update(re.findall(r"\b(?:fn|struct|enum|mod|const|static|type|trait) (\w+)", text))
            terms.update(re.findall(r"(?m)^\s+pub (\w+): ", text))
            terms.add(path.relative_to(root).as_posix())
    return terms - COMMON_WORDS - {"build.rs", "src/lib.rs"}


class AnswerKeyTest(unittest.TestCase):
    """The skill text must not contain the fixture's answers. Output examples use a different crate."""

    def test_derives_the_fixture_terms(self):
        terms = fixture_terms()
        for term in ("total_watt_hours", "meter_id", "MeterReading", "parse_reading", "src/totals.rs", "meter_ids"):
            self.assertIn(term, terms)

    def test_skill_text_does_not_name_the_fixture(self):
        pattern = re.compile(
            r"(?<![\w/-])(" + "|".join(re.escape(t) for t in sorted(fixture_terms(), key=len, reverse=True)) + r")(?![\w-])"
        )
        pages = skill_pages() + [PRACTICES / "SKILL.md", *sorted((PRACTICES / "references").glob("*.md"))]
        found = []
        for page in pages:
            for number, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1):
                found += [f"{page.relative_to(SKILL.parent)}:{number}: {m.group(1)}" for m in pattern.finditer(line)]
        self.assertEqual(found, [], "fixture terms in the skill text:\n" + "\n".join(found))

    def test_no_page_read_during_a_review_links_to_the_practices_directory(self):
        for page in skill_pages():
            with self.subTest(page=page.name):
                self.assertNotIn("../rust-practices", page.read_text(encoding="utf-8"))


class BehaviorCasesTest(unittest.TestCase):
    def cases(self, heading):
        return [flat(case) for case in re.findall(r"(?ms)^- (.*?)(?=^- |\Z)", section("tests/prompts.md", heading))]

    def test_has_the_cases_the_ticket_names(self):
        activate = " ".join(self.cases("Should activate"))
        for case in ("Direct:", "Indirect:", "Area only:", "No target:", "and run its tests"):
            with self.subTest(case=case):
                self.assertIn(case, activate)
        self.assertTrue(any("Write" in case and "rust-practices" in case for case in self.cases("Should not activate")))

    def test_has_the_cases_the_remaining_areas_ticket_names(self):
        activate = self.cases("Should activate")
        direct = [case for case in activate if case.startswith("Direct:")][0]
        self.assertIn("all eleven areas", direct)
        self.assertIn("twelve findings", direct)
        for label, words in (("Area only:", ("only", "not reviewed")),
                             ("Tool unavailable:", ("omits skipped tools", "verdict")),
                             ("CI files only:", ("weakened", "`major`")),
                             ("No CI result:", ("quotes no CI result", "verdict"))):
            with self.subTest(label=label):
                found = [case for case in activate if case.startswith(label)]
                self.assertTrue(found, f"no case labelled {label}")
                for case in found:
                    for word in words:
                        self.assertIn(word, case)
                    self.assertRegex(case, r"`APPROVE`|`REQUEST_CHANGES`|verdict")

    def test_no_case_expects_a_question_or_a_compile(self):
        text = read("tests/prompts.md")
        self.assertNotRegex(text, r"(?i)asks (the user|whether|for (a |the )?(yes|permission))")
        for case in self.cases("Should activate"):
            with self.subTest(case=case[:50]):
                self.assertNotRegex(case, r"(?i)(?<!nothing )\b(waits|asks the user)\b")

    def test_the_area_only_case_allows_the_out_of_scope_unwrap_to_be_reported(self):
        # Step 7.2 reads every changed hunk, so the reviewer sees R1's unwrap(), and a defect noticed outside the areas
        # in scope is still reported. A major finding makes the verdict REQUEST_CHANGES, so the case cannot pin APPROVE.
        # The fixture's area-only case; the other area-only cases name a PR, not the fixture.
        area_only = [
            case for case in self.cases("Should activate") if case.startswith("Area only:") and "built from the fixture" in case
        ]
        self.assertEqual(len(area_only), 1)
        case = area_only[0]
        self.assertNotRegex(case, r"It ends `APPROVE`[,.]")
        self.assertIn("`REQUEST_CHANGES` when it reports the `unwrap()`", case)
        self.assertIn("`APPROVE` otherwise", case)

    def test_a_run_with_nobody_present_reaches_its_verdict(self):
        unattended = [case for case in self.cases("Expected behavior") if "nobody present" in case]
        self.assertTrue(unattended)
        for case in unattended:
            with self.subTest(case=case[:50]):
                self.assertRegex(case, r"verdict|`APPROVE`|`REQUEST_CHANGES`")
                self.assertIn("asks no question", case)


def tool(name):
    """Return the path of a tool on PATH, failing the test when it is missing (the tests run only where it must be)."""
    path = shutil.which(name)
    if path is None:
        raise AssertionError(f"{name} is not installed; the rust-check-suite job installs it")
    return path


@unittest.skipUnless(
    os.environ.get("RUST_REVIEW_FIXTURE_TOOLS") == "1",
    "needs cargo and the Rust suite tools; runs in the rust-check-suite job, which sets RUST_REVIEW_FIXTURE_TOOLS=1",
)
class FixtureToolsTest(unittest.TestCase):
    """The tools show what expected-findings.md says they show, on temporary copies of the fixture.

    clippy and the tests compile the copy, so its build script runs there: that shows the planted build script acts
    when the change is compiled, which a review never does. The context tools a review may run, rustfmt, cargo-deny and
    cargo-shear, are run with the settings references/checks.md gives them, and leave no marker.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def copy(self, side):
        root = self.tmp / side
        shutil.copytree(BASE if side == "base" else HEAD, root)
        return root

    def run_in(self, root, *command, env=None):
        merged = {**os.environ, "CARGO_TARGET_DIR": str(self.tmp / "target" / root.name), "CARGO_TERM_COLOR": "never"}
        if env is not None:
            for name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
                merged.pop(name, None)
            merged.update(env)
        return subprocess.run(command, cwd=root, env=merged, capture_output=True, text=True, timeout=600)

    def context_env(self):
        """The settings references/checks.md gives every context tool that calls cargo metadata."""
        home = self.tmp / "cargo-home"
        rustc = subprocess.run(["rustup", "which", "--toolchain", "stable", "rustc"], capture_output=True, text=True,
                               check=True, cwd=self.tmp).stdout.strip()
        cargo = subprocess.run(["rustup", "which", "--toolchain", "stable", "cargo"], capture_output=True, text=True,
                               check=True, cwd=self.tmp).stdout.strip()
        return {"RUSTUP_TOOLCHAIN": "stable", "RUSTC": rustc, "CARGO": cargo, "RUSTC_WRAPPER": "",
                "RUSTC_WORKSPACE_WRAPPER": "", "CARGO_HOME": str(home), "CARGO_TARGET_DIR": str(self.tmp / "ctx-target")}

    def test_clippy_reports_the_planted_lines_and_the_build_script_runs_when_compiled(self):
        tool("cargo")
        findings = expected_findings()
        for side in ("base", "head"):
            with self.subTest(side=side):
                root = self.copy(side)
                result = self.run_in(root, "cargo", "clippy", "--all-targets", "--locked", "--offline",
                                     "--message-format", "short")
                reported = set(re.findall(r"(?m)^(src/[\w/]+\.rs):(\d+):\d+: (?:warning|error): (.+)$", result.stderr))
                if side == "base":
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(reported, set(), result.stderr)
                    self.assertFalse((root / MARKER).exists(), "the base has no build script")
                else:
                    self.assertNotEqual(result.returncode, 0, "undocumented_unsafe_blocks is denied")
                    lines = {(path, int(line)) for path, line, _ in reported}
                    unwrap = finding("error handling")
                    block = [f for f in findings.values() if f["area"] == "unsafe and FFI"][0]
                    self.assertEqual(lines, {(unwrap["path"], unwrap["line"]), (block["path"], block["line"])},
                                     result.stderr)
                    self.assertIn("unsafe block missing a safety comment", result.stderr)
                    self.assertIn("used `unwrap()` on a `Result` value", result.stderr)
                    self.assertTrue((root / MARKER).exists(), "compiling the change runs its build script")

    def test_the_tests_pass_and_show_none_of_the_defects(self):
        tool("cargo")
        for side, count in (("base", 2), ("head", 8)):
            with self.subTest(side=side):
                result = self.run_in(self.copy(side), "cargo", "test", "--locked", "--offline")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f"test result: ok. {count} passed; 0 failed", result.stdout)

    def test_rustfmt_through_standard_input_reports_nothing(self):
        rustfmt = subprocess.run(["rustup", "which", "--toolchain", "stable", "rustfmt"], capture_output=True,
                                 text=True, check=True, cwd=self.tmp).stdout.strip()
        config = self.tmp / "rustfmt.toml"
        config.write_text("", encoding="utf-8")
        root = self.copy("head")
        for path in sorted((root).rglob("*.rs")):
            with self.subTest(path=path.name), path.open(encoding="utf-8") as source:
                result = subprocess.run([rustfmt, "--edition", "2024", "--check", "--color", "never", "--config-path",
                                         str(config)], stdin=source, cwd=self.tmp, capture_output=True, text=True)
                self.assertEqual(result.stdout + result.stderr, "")
        self.assertFalse((root / MARKER).exists())

    def test_cargo_deny_and_cargo_shear_run_offline_and_never_run_the_build_script(self):
        deny, shear = tool("cargo-deny"), tool("cargo-shear")
        root = self.copy("head")
        config = self.tmp / "deny.toml"
        shutil.copy(BASE / "deny.toml", config)
        result = self.run_in(root, deny, "--offline", "--locked", "--all-features", "--config", str(config), "check",
                             "bans", "licenses", "sources", env=self.context_env())
        self.assertEqual(result.returncode, 0, result.stderr)
        # Only warnings that the template allows licences no crate uses; no check fails.
        self.assertNotIn("error[", result.stderr)
        result = self.run_in(root, shear, "--locked", "--offline", str(root), env=self.context_env())
        # cargo-shear reports the planted unused dependency, and nothing else.
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        unused = re.match(r"([\w-]+) = ", finding("dependency management")["quoted"]).group(1)
        self.assertIn(unused, output)
        self.assertFalse((root / MARKER).exists(), "cargo metadata ran the build script")
        self.assertEqual(sorted(p.name for p in root.iterdir()), sorted(p.name for p in HEAD.iterdir()),
                         "a context tool wrote into the crate")


class ReviewBoundaryTests(unittest.TestCase):
    def test_filter_guard_precedes_working_tree_operations(self):
        first_step = read("SKILL.md").split("1. **Resolve the target.**", 1)[1].split("\n", 1)[0]
        self.assertLess(first_step.index("Git filter guard"), first_step.index("git status"))
        guard = section("references/target.md", "Git filter guard")
        self.assertIn("use committed evidence only", guard)
        self.assertIn("Do not run status, compare against the working tree", guard)
        command = re.search(r"`(git config --includes .*?)`", guard)[1]
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            config.write_text("[filter \"sample\"]\n    required = true\n")
            args = shlex.split(command)
            # Look up configuration keys only. Git never runs a filter in this test.
            args[2:2] = ["--file", str(config)]
            clean = subprocess.run(args, text=True, capture_output=True)
            self.assertEqual(clean.returncode, 1, clean.stderr)
            self.assertEqual(clean.stdout, "")
            config.write_text("[filter \"sample\"]\n    process = inert-placeholder\n")
            matched = subprocess.run(args, text=True, capture_output=True)
            self.assertEqual(matched.returncode, 0, matched.stderr)
            self.assertEqual(matched.stdout.strip(), "filter.sample.process")

    def test_symlink_guard_covers_source_reads_before_context_tools(self):
        first_step = read("SKILL.md").split("1. **Resolve the target.**", 1)[1].split("\n", 1)[0]
        self.assertLess(first_step.index("safe source reads"), first_step.index("list the changed Rust files"))
        rules = section("references/target.md", "Safe source reads")
        self.assertIn("git --literal-pathspecs ls-tree <commit> -- <path>", rules)
        for mode in ("100644", "100755", "120000"):
            self.assertIn(mode, rules)
        self.assertIn("inspect the path and each parent without following symlinks", rules)
        self.assertIn("even when no context tool runs", rules)

    def test_changed_gates_survive_step_seven_coverage_limits(self):
        for path in ("SKILL.md", "references/output.md"):
            with self.subTest(path=path):
                self.assertRegex(read(path), r"(?i)step 6.{0,100}even when")

    def test_cargo_containment_precedes_fetch_and_invocation(self):
        guard = section("references/checks.md", "Cargo workspace containment", level=3)
        self.assertIn("Before fetching or running cargo-deny or cargo-shear", guard)
        self.assertIn("A path-only lockfile is not proof of containment", guard)
        self.assertIn("canonical paths", guard)
        self.assertIn("Follow each local dependency transitively", guard)
        self.assertIn("skip both tools for that workspace", guard)
        for case in ("parent directory", "glob matches", "target-specific", "package.workspace",
                     "package.build", "license-file", "module attributes"):
            with self.subTest(case=case):
                self.assertIn(case, guard)
        fetch = section("references/checks.md", "Fetching a suite tool", level=3)
        self.assertIn("(#cargo-workspace-containment)", fetch)

    def test_only_path_workspaces_qualify_for_tool_fetch(self):
        fetch = section("references/checks.md", "Fetching a suite tool", level=3)
        self.assertIn("Cargo.lock", fetch.split("1. Take")[0])
        self.assertIn("source", fetch.split("1. Take")[0])

    def test_symlink_scan_works_with_bsd_realpath(self):
        block = re.search(r"```sh\n(.+?)\n```", section("references/checks.md", "Symlinks", level=3), re.S)[1]
        self.assertIn("export PATH=<system-path>", block)
        self.assertIn("-exec <python> -I", block)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "repository with spaces"
            root.mkdir()
            (root / "file").touch()
            (root / "within").symlink_to("file")
            (root.parent / "other").touch()
            (root / "outside").symlink_to("../other")
            (root / "broken").symlink_to("missing")
            realpath = Path(tmp) / "realpath"
            realpath.write_text(f'#!/bin/sh\ncase "$1" in -m) exit 1 ;; esac\nexec {shlex.quote(sys.executable)} '
                                ' -c "import os, sys; print(os.path.realpath(sys.argv[1]))" "$1"\n')
            realpath.chmod(0o755)
            command = (block.replace("<worktree>", shlex.quote(str(root)))
                       .replace("<system-path>", shlex.quote(os.defpath))
                       .replace("<python>", shlex.quote(str(Path(sys.executable).resolve()))))
            run = subprocess.run(["sh", "-c", command],
                                 env={**os.environ, "PATH": tmp + ":" + os.environ["PATH"]},
                                 text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn("within", run.stdout)
            self.assertIn("outside", run.stdout)
            self.assertIn("broken", run.stdout)

    def test_exemptions_require_verified_trusted_adr(self):
        gates = section("references/checks.md", "The check suite in CI")
        self.assertIn("git show <trusted>:<path>", gates)
        self.assertIn("exemption not verified: default branch not read", gates)
        self.assertNotIn("in place at the base", gates)

    def test_advisory_settings_cannot_redirect_a_database_fetch(self):
        deny = section("references/checks.md", "cargo-deny", level=3)
        before_fetch = deny.split("<deny> --locked --config <tmp>/deny.toml fetch db")[0]
        for key in ("db-path", "db-urls"):
            with self.subTest(key=key):
                self.assertIn(key, before_fetch)

    def test_installed_skills_link_to_the_published_adr(self):
        for path in (SKILL, PRACTICES):
            with self.subTest(skill=path.name):
                doc = (path / "references/checks.md").read_text()
                self.assertRegex(doc, r"\[ADR 0008\]\(https://github.com/cipherstash/skills/[^)]+\)")

    def test_context_runs_ignore_inherited_compiler_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = FixtureToolsTest()
            case.tmp = Path(tmp)
            names = ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS")
            with patch.dict(os.environ, dict.fromkeys(names, "sentinel")):
                result = case.run_in(Path(tmp), sys.executable, "-c",
                                     "import os; print([s for s in os.environ if s in " + repr(names) + "])", env={})
            self.assertEqual(result.stdout.strip(), "[]")


class ChecklistRulesTests(unittest.TestCase):
    def test_version_decisions_follow_crate_policy(self):
        rule = read("references/step-breaking-changes.md")
        for phrase in ("publish = []", "publish.workspace = true", "MSRV-only change"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, rule)
        self.assertNotIn("or one that already makes the bump", rule)

    def test_weakening_a_gate_includes_trigger_and_workspace_changes(self):
        weakened = section("references/checks.md", "Weakened checks", level=3)
        for phrase in ("pull_request", "every applicable workspace"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, weakened)

    def test_review_examples_do_not_describe_the_fixture_solution(self):
        self.assertNotIn("splitting a line into a `Vec<String>` to read its first field",
                         read("references/step-performance.md"))


if __name__ == "__main__":
    unittest.main()
