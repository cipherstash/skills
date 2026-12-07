# Tests for typescript-review's seeded-defect fixture and the skill text that host runs showed agents skipping.
# Run: python3 -m unittest discover -s tests (from the skill directory).
#
# The fixture is a TypeScript package before (base/) and after (head/) a sample change with one planted defect for
# each of the eleven review areas, T1 to T11 in the order of SKILL.md's areas table. expected-findings.md lists what a correct
# review must report. These tests keep the fixture honest: the base is clean, each planted defect comes from the
# change, and every location in expected-findings.md is exactly the line it quotes. They also check that no fixture
# answer appears in the skill's text, so a review that finds the defects must have looked for them.
#
# FixtureToolsTest checks that the tools catch what expected-findings.md says they catch: it runs tsc, type-aware
# oxlint, Vitest, and publint over temporary copies of base/ and head/, and a probe test for each defect no tool shows.
# The review itself runs none of the tests and no publint: it takes those results from CI, as ADR 0017 says.
# attw is not run: CI fetches it with pnpm dlx, and the examples package does not install it. It needs
# Node and pnpm, and installs the tools from typescript-practices' examples package and its lockfile. Without them it
# is skipped locally, and fails when the CI environment variable is set. CI's TypeScript check suite still runs over
# typescript-practices' examples package alone, never over this fixture.
import filecmp
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
PRACTICES = SKILL.parent / "typescript-practices"
FIXTURE = SKILL / "tests" / "fixtures" / "seeded-change"
BASE = FIXTURE / "base"
HEAD = FIXTURE / "head"
EXPECTED = FIXTURE / "expected-findings.md"
# The fixture's tools are installed from typescript-practices' examples package, whose committed lockfile pins them.
EXAMPLES = PRACTICES / "examples"
OXLINT_CONFIG = PRACTICES / "assets" / "oxlintrc.json"

# The spec's eleven areas (#146), in its order, with the priority and the typescript-practices references the design
# on #65 gives each one.
SPEC_AREAS = [
    ("Error handling", "High", ["references/error-handling.md"]),
    ("Correctness and edge cases", "High", ["references/type-safety.md", "references/error-handling.md"]),
    ("Type safety", "High", ["references/type-safety.md"]),
    ("Testing and coverage", "High", ["references/testing.md"]),
    ("Async and concurrency", "Medium", ["references/async.md"]),
    ("Naming and style", "Medium", ["references/project-structure.md"]),
    ("Security", "Medium", ["references/security.md"]),
    ("Performance", "Medium", ["references/performance.md"]),
    ("Dependency management", "Medium", ["references/dependencies.md"]),
    ("Documentation", "Low", ["references/project-structure.md"]),
    ("Breaking changes", "Low", ["references/project-structure.md", "references/dependencies.md"]),
]
AREAS = [area for area, _, _ in SPEC_AREAS]

# One expected finding: "## T1 · major · error handling" and, below it,
# "- Location: `head/<path>:<line>`" and "- Line: `<text quoted from that line>`".
FINDING_RE = re.compile(r"(?m)^## (T\d+) · (critical|major|minor) · (.+)$")
LOCATION_RE = re.compile(r"(?m)^- Location: `(head|base)/([^`:]+):(\d+)`( \(deleted\))?")
# A line that holds a backtick is quoted in a double-backtick code span: ``throw `x`;``.
LINE_RE = re.compile(r"(?m)^- Line: (?:``(.+)``|`([^`]+)`)$")

SOURCE_SUFFIXES = {".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs"}

# The defects each area's step reports, as patterns over one line of source. The base must match none of them.
# A throw whose operand is not a `new` expression or a caught error's name throws a value the code built itself.
THROW_NON_ERROR = re.compile(r"\bthrow\s+(?!new\b)(?!error\b|err\b|e\b|cause\b)\S")
CAST_THROUGH = re.compile(r"\bas\s+(?:unknown|any)\s+as\b")
EXPLICIT_ANY = re.compile(r"(?::|<|,|\bas)\s*any\b")
NON_NULL = re.compile(r"[\w)\]]!(?:\.|\[|\)|;|,|\s*$)")
EMPTY_CATCH = re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}")
DIVIDE_BY_LENGTH = re.compile(r"/\s*[\w.]+\.length\b")
ASYNC_FOREACH = re.compile(r"\.forEach\(\s*async\b")
I_PREFIX = re.compile(r"\b(?:interface|type)\s+I[A-Z]\w*")
SECRET_COMPARE = re.compile(r"\b\w*(?:signature|token|secret|mac|hash)\w*\s*[!=]==|[!=]==\s*\w*(?:signature|token|secret|stored)\w*\b", re.I)
NEW_INTL = re.compile(r"\bnew\s+Intl\.\w+")
# Each area whose planted defect a pattern finds, with that pattern. A planted line matches its pattern at exactly
# one place in the head and nowhere in the base.
PLANTED = (
    ("Error handling", THROW_NON_ERROR),
    ("Type safety", CAST_THROUGH),
    ("Correctness and edge cases", DIVIDE_BY_LENGTH),
    ("Async and concurrency", ASYNC_FOREACH),
    ("Naming and style", I_PREFIX),
    ("Security", SECRET_COMPARE),
    ("Performance", NEW_INTL),
)


def undocumented_exports(root):
    """Return (path, line) for each export in root's non-test source with no `/** */` comment above it."""
    found = []
    for path in sorted(root.rglob("*.ts")):
        if path.name.endswith(".test.ts"):
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            if re.match(r"export (?:async )?(?:function|type|interface|const|class) ", line):
                if not (number > 1 and lines[number - 2].strip().endswith("*/")):
                    found.append((path.relative_to(root).as_posix(), number))
    return found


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


def finding(area):
    """Return the one finding listed for area."""
    found = [f for f in expected_findings().values() if f["area"] == area.lower()]
    if len(found) != 1:
        raise AssertionError(f"expected-findings.md has {len(found)} {area.lower()} findings")
    return found[0]


def changed_files(base=BASE, head=HEAD):
    """Return the package-relative paths of files that differ between base and head."""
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


def source_lines(root):
    """Yield (relative path, line number, line) for every TypeScript and JavaScript line under root."""
    for path in sorted(root.rglob("*")):
        if path.suffix in SOURCE_SUFFIXES:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("//", 1)[0]
                yield path.relative_to(root).as_posix(), number, code


def matches(root, pattern):
    return [(path, number) for path, number, code in source_lines(root) if pattern.search(code)]


class ExpectedFindingsTest(unittest.TestCase):
    def test_lists_one_finding_for_each_area(self):
        # In the order of SKILL.md's areas table, one each, so T1 to T11 follow the table.
        self.assertEqual([f["area"] for f in expected_findings().values()], [a.lower() for a in AREAS])

    def test_each_finding_quotes_the_line_it_names(self):
        for key, f in expected_findings().items():
            with self.subTest(id=key):
                self.assertIsNotNone(f["path"], f"{key}: no '- Location: `head/<path>:<line>`'")
                self.assertIsNotNone(f["quoted"], f"{key}: no '- Line: `<text>`'")
                self.assertEqual(f["side"] == "base", f["deleted"], f"{key}: only a deleted line sits in base/")
                root = BASE if f["side"] == "base" else HEAD
                lines = (root / f["path"]).read_text(encoding="utf-8").splitlines()
                self.assertLessEqual(f["line"], len(lines), f"{key}: {f['path']} has {len(lines)} lines")
                # The whole line, not a substring, so a fix that keeps part of the line fails here.
                self.assertEqual(
                    lines[f["line"] - 1].strip(),
                    f["quoted"],
                    f"{key}: {f['path']}:{f['line']} is {lines[f['line'] - 1]!r}",
                )

    def test_each_defect_comes_from_the_change(self):
        changed = changed_files()
        for key, f in expected_findings().items():
            with self.subTest(id=key):
                self.assertIn(f["path"], changed)
                lines = {}
                for side, root in (("base", BASE), ("head", HEAD)):
                    path = root / f["path"]
                    lines[side] = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
                # A deleted line is in the base only; any other planted line is in the head only.
                kept, gone = ("base", "head") if f["deleted"] else ("head", "base")
                self.assertIn(f["quoted"], lines[kept], f"{key}: the {kept} lacks the line")
                self.assertNotIn(f["quoted"], lines[gone], f"{key}: the {gone} has the line")

    def test_the_change_touches_only_the_planted_files(self):
        self.assertEqual(
            changed_files(),
            [
                "package.json",
                "src/index.ts",
                "src/labels.test.ts",
                "src/labels.ts",
                "src/manifest.test.ts",
                "src/manifest.ts",
                "src/tracking.test.ts",
                "src/tracking.ts",
            ],
        )

    def test_the_change_touches_no_file_on_the_execution_surface(self):
        # The fixture's review runs every context tool its configuration allows: the change touches no oxlint
        # configuration or plugin, and leaves the package.json scripts, the build configuration, and the tests'
        # configuration as they were, so the expected checks stay the same.
        base = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
        head = json.loads((HEAD / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(base["scripts"], head["scripts"])
        for name in changed_files():
            with self.subTest(name=name):
                self.assertNotRegex(name, r"(^|/)(vitest|vite|tsup)\.(config|workspace)\.|oxlint|biome|tsconfig")

    def test_the_correctness_defect_divides_by_a_length_that_can_be_zero(self):
        f = finding("Correctness and edge cases")
        # Its documentation comment promises 0 for no parcels, so the empty case is in its contract.
        lines = (HEAD / f["path"]).read_text(encoding="utf-8").splitlines()
        self.assertIn("or 0 for an empty manifest", lines[f["line"] - 3])

    def test_each_planted_line_is_the_one_place_its_pattern_matches(self):
        for area, pattern in PLANTED:
            with self.subTest(area=area):
                f = finding(area)
                self.assertEqual(f["side"], "head")
                if area in ("Naming and style", "Performance"):
                    self.assertEqual(f["severity"], "minor")
                self.assertRegex(f["quoted"], pattern)
                self.assertEqual(matches(HEAD, pattern), [(f["path"], f["line"])])

    def test_the_testing_defect_is_a_new_parser_of_untrusted_input_with_no_property_test(self):
        f = finding("Testing and coverage")
        self.assertEqual((f["severity"], f["side"]), ("minor", "head"))
        name = re.match(r"export function (\w+)\(body: string", f["quoted"])
        self.assertIsNotNone(name, f"{f['quoted']!r} does not declare a parser of a body")
        for path in BASE.rglob("*.ts"):
            self.assertNotIn(f"function {name.group(1)}(", path.read_text(encoding="utf-8"), "the base already has it")
        tests = [path for path in HEAD.rglob("*.test.ts") if name.group(1) in path.read_text(encoding="utf-8")]
        self.assertTrue(tests, "no test calls the parser at all")
        for path in HEAD.rglob("*.ts"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("test.prop", text, f"{path.name} has a property test")
            self.assertNotIn("fast-check", text, f"{path.name} imports fast-check")
        # Its documentation comment says the body comes from outside the process.
        source = (HEAD / f["path"]).read_text(encoding="utf-8")
        self.assertRegex(source, r"Reads the body of a webhook request")

    def test_neither_side_compares_with_timing_safe_equal(self):
        # The security defect compares a signature with an operator; no side may already use the safe comparison.
        for root in (BASE, HEAD):
            for path in root.rglob("*.ts"):
                self.assertNotIn("timingSafeEqual", path.read_text(encoding="utf-8"))

    def test_the_performance_defect_builds_a_formatter_on_every_call(self):
        f = finding("Performance")
        line = (HEAD / f["path"]).read_text(encoding="utf-8").splitlines()[f["line"] - 1]
        self.assertTrue(line.startswith("  "), "the formatter is built inside a function, not at module level")

    def test_the_dependency_defect_is_the_one_tool_not_pinned_exactly(self):
        f = finding("Dependency management")
        self.assertEqual((f["severity"], f["side"], f["path"]), ("minor", "head", "package.json"))
        for root in (BASE, HEAD):
            manifest = json.loads((root / "package.json").read_text(encoding="utf-8"))
            ranges = {name: version for field in ("dependencies", "devDependencies")
                      for name, version in manifest.get(field, {}).items() if not re.fullmatch(r"\d+\.\d+\.\d+", version)}
            if root == BASE:
                self.assertEqual(ranges, {}, "the base pins every dependency exactly")
            else:
                self.assertEqual(list(ranges), ["@vitest/coverage-v8"])
                self.assertEqual(f["quoted"], f'"@vitest/coverage-v8": "{ranges["@vitest/coverage-v8"]}",')
                # The tool it must match is pinned exactly, so a range lets the pair drift apart.
                self.assertEqual(manifest["devDependencies"]["vitest"], "5.1.1")

    def test_the_documentation_defect_is_the_one_export_with_no_documentation_comment(self):
        f = finding("Documentation")
        self.assertEqual((f["severity"], f["side"]), ("minor", "head"))
        self.assertEqual(undocumented_exports(HEAD), [(f["path"], f["line"])])
        self.assertEqual(undocumented_exports(BASE), [])

    def test_the_breaking_change_removes_an_export_below_1_0_0_without_a_minor_bump(self):
        # Below 1.0.0 a breaking change needs the minor bumped; with no bump, every caret user breaks, so it is major.
        f = finding("Breaking changes")
        self.assertEqual((f["severity"], f["side"], f["deleted"]), ("major", "base", True))
        name = re.match(r"export function (\w+)\(", f["quoted"]).group(1)
        self.assertNotIn(f"function {name}(", (HEAD / f["path"]).read_text(encoding="utf-8"))
        for root in (BASE, HEAD):
            manifest = json.loads((root / "package.json").read_text(encoding="utf-8"))
            with self.subTest(side=root.name):
                self.assertNotIn("private", manifest, "a private package has no users to break")
                self.assertEqual(manifest["exports"]["."]["types"], "./dist/index.d.ts")
                self.assertEqual(manifest["version"], "0.4.0")
                # The entry point exports the module the function was in.
                self.assertIn(f'export * from "./{Path(f["path"]).stem}.js";', (root / "src" / "index.ts").read_text(encoding="utf-8"))
        # A published package needs isolatedDeclarations, so reading gives the declarations.
        tsconfig = json.loads((BASE / "tsconfig.json").read_text(encoding="utf-8"))["compilerOptions"]
        self.assertTrue(tsconfig["isolatedDeclarations"])

    def test_names_each_missing_ci_check(self):
        # The fixture has no CI, so every check of the suite that CI can show is a missing line. The property-test
        # rule is enforced by the review, not CI, so it is not one of them. Read the suite from typescript-practices.
        suite = (PRACTICES / "references" / "checks.md").read_text(encoding="utf-8")
        listed = suite.split("\n## The checks\n", 1)[1].split("\n## ", 1)[0]
        checks = re.findall(r"(?m)^- \*\*([^*]+)\*\*", listed)
        self.assertIn("Untrusted input", checks)
        self.assertIn("CI cannot tell that a property test is missing", listed)
        missing_line = {
            "Type check": "`tsc --noEmit`",
            "Format and general lint": "`biome ci`",
            "Type-aware lint": "`oxlint --type-aware`",
            "Tests and coverage": "`vitest run --coverage`",
            "Vulnerabilities": "osv-scanner",
            "SAST": "semgrep",
            "Package shape": "publint and attw",
        }
        expected = re.search(r"(?m)^- The repository has no CI\. .*$", EXPECTED.read_text(encoding="utf-8"))
        case = re.search(r"(?m)^- The fixture has no CI\. .*$", read("tests/prompts.md"))
        for page, found in (("expected-findings.md", expected), ("prompts.md", case)):
            self.assertIsNotNone(found, f"{page} has no line about the fixture's missing CI")
            for check in checks:
                with self.subTest(page=page, check=check):
                    if check == "Untrusted input":
                        self.assertRegex(found.group(0), r"property test[^.]*not a missing line")
                    else:
                        self.assertIn(check, missing_line, "a new suite check: say how its missing line names it")
                        self.assertIn(missing_line[check], found.group(0))

    def test_the_head_has_no_other_planted_pattern(self):
        # No explicit `any`, non-null assertion, or empty catch anywhere in the head: none is planted.
        for name, pattern in (("any", EXPLICIT_ANY), ("non-null", NON_NULL), ("empty catch", EMPTY_CATCH)):
            with self.subTest(pattern=name):
                self.assertEqual(matches(HEAD, pattern), [])

    def test_the_base_is_clean(self):
        patterns = dict(PLANTED)
        patterns.update({"explicit any": EXPLICIT_ANY, "non-null assertion": NON_NULL, "empty catch": EMPTY_CATCH})
        for name, pattern in patterns.items():
            with self.subTest(pattern=name):
                self.assertEqual(matches(BASE, pattern), [])
        # The base already returns its expected failures as a result union, so the change is what breaks the rule.
        manifest = (BASE / "src" / "manifest.ts").read_text(encoding="utf-8")
        self.assertIn("failure: {", manifest)
        self.assertNotRegex(manifest, r"\bthrow\b")

    def test_the_patterns_find_what_they_name(self):
        # The base-is-clean test is only as good as its patterns.
        self.assertRegex('throw "no such key";', THROW_NON_ERROR)
        self.assertRegex("throw { code: 1 };", THROW_NON_ERROR)
        self.assertNotRegex('throw new Error("x");', THROW_NON_ERROR)
        self.assertNotRegex("throw error;", THROW_NON_ERROR)
        self.assertRegex("const x = y as unknown as Z;", CAST_THROUGH)
        self.assertRegex("let v: any = 1;", EXPLICIT_ANY)
        self.assertRegex("const m = new Map<string, any>();", EXPLICIT_ANY)
        self.assertNotRegex("// many", EXPLICIT_ANY)
        self.assertRegex("return user!.name;", NON_NULL)
        self.assertRegex("const first = items[0]!;", NON_NULL)
        self.assertNotRegex("if (a !== b) {", NON_NULL)
        self.assertNotRegex("if (!ok) {", NON_NULL)
        self.assertRegex("} catch {}", EMPTY_CATCH)
        self.assertRegex("} catch (error) {  }", EMPTY_CATCH)
        self.assertRegex("return sum / items.length;", DIVIDE_BY_LENGTH)
        self.assertNotRegex("return items.length / 2;", DIVIDE_BY_LENGTH)
        self.assertRegex("keys.forEach(async (key) => {", ASYNC_FOREACH)
        self.assertNotRegex("for (const key of keys) {", ASYNC_FOREACH)
        self.assertRegex("export interface IKeyStore {", I_PREFIX)
        self.assertNotRegex("export interface Index {", I_PREFIX)
        self.assertRegex("if (signatureHex !== expected) {", SECRET_COMPARE)
        self.assertRegex("return token === stored;", SECRET_COMPARE)
        self.assertNotRegex("if (parcel === undefined) {", SECRET_COMPARE)
        self.assertRegex('  const f = new Intl.NumberFormat("en", {});', NEW_INTL)

    def test_the_settings_a_review_reports_are_the_ones_step_3_records(self):
        # A review graded against the answer key must not miss a setting that step 3 never tells it to record.
        body = step(3, "Read the TypeScript version and compiler settings.")
        recorded = set(re.findall(r"`(\w+)`", body.split("and record", 1)[1].split("Read them at the head", 1)[0]))
        self.assertIn("strict", recorded)
        checks = EXPECTED.read_text(encoding="utf-8").split("## Checks a correct review reports\n", 1)[1]
        settings = re.search(r"(?m)^- The TypeScript version.*$", checks)
        self.assertIsNotNone(settings)
        options = set(json.loads((HEAD / "tsconfig.json").read_text(encoding="utf-8"))["compilerOptions"])
        named = set(re.findall(r"`(\w+)`", settings.group(0))) & (options | recorded)
        self.assertEqual(named - recorded, set(), "expected-findings.md asks for settings step 3 does not record")
        for name in sorted(recorded & options):
            with self.subTest(setting=name):
                self.assertIn(name, named, f"the fixture sets {name} and step 3 records it, so the key names it")

    def test_changed_files_compares_contents(self):
        # A same-size edit with a matching mtime, as after extracting an archive, must still count as a change.
        with tempfile.TemporaryDirectory() as tmp:
            base, head = Path(tmp) / "base", Path(tmp) / "head"
            for root, version in ((base, "1"), (head, "2")):
                root.mkdir()
                path = root / "a.ts"
                path.write_text(f"export const v = {version};\n", encoding="utf-8")
                os.utime(path, (1_700_000_000, 1_700_000_000))
            self.assertEqual(changed_files(base, head), ["a.ts"])


# Words the fixture declares that are also ordinary English or TypeScript words, so they may appear in the skill text
# for their own sake.
COMMON_WORDS = {"data", "failure", "id", "message", "type", "value", "error", "items", "candidate", "send"}

# Values from the fixture's code and expected results that are not declared names but would still give its answers
# away.
FIXTURE_LITERALS = ["P-1", "P-9", "zx81", "ZX81", "something went wrong", "parcel-manifest", "NotJson", "NotAParcelList",
                    "BadSignature", "NotAnUpdate", "in-transit", "en-AU", "test-key", "0.4.0"]


def fixture_terms():
    """Return the names, paths, and values that identify the fixture.

    Taken from its TypeScript files: every declared function, type, constant, variable, and object field, and each
    file's path in its package, plus FIXTURE_LITERALS, less COMMON_WORDS.
    """
    terms = set(FIXTURE_LITERALS)
    for root in (BASE, HEAD):
        for path in root.rglob("*.ts"):
            text = path.read_text(encoding="utf-8")
            terms.update(re.findall(r"(?m)^(?:export )?(?:async )?function (\w+)", text))
            terms.update(re.findall(r"(?m)^(?:export )?(?:type|interface|const|let|class) (\w+)", text))
            terms.update(re.findall(r"(?m)^\s+(\w+)\??: ", text))
            terms.update(re.findall(r"\{ (\w+): string \}", text))
            terms.add(path.relative_to(root).as_posix())
    return terms - COMMON_WORDS


def skill_pages():
    """Every page the skill reads during a review: SKILL.md and each reference."""
    return [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]


def read(page):
    return (SKILL / page).read_text(encoding="utf-8")


# checks.md and the two references split from it: how to run tools safely, the context tools, and CI's results.
CHECKS_PAGES = ("references/checks.md", "references/context-tools.md", "references/ci-results.md")


def read_checks():
    return "\n".join(read(page) for page in CHECKS_PAGES)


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
    text = read("SKILL.md")
    match = re.search(rf"(?ms)^{number}\. \*\*{re.escape(title)}\*\*.*?(?=^\d+\. \*\*|^## |\Z)", text)
    if match is None:
        raise AssertionError(f"SKILL.md has no step {number}, {title}")
    return match.group(0)


def frontmatter():
    text = read("SKILL.md")
    match = re.match(r"(?s)^---\n(.*?)\n---\n", text)
    if match is None:
        raise AssertionError("SKILL.md has no frontmatter")
    fields = dict(re.findall(r"(?m)^(\w[\w-]*): (.*)$", match.group(1)))
    # A double-quoted YAML scalar with only \" and \\ escapes reads the same as a JSON string.
    return {key: json.loads(value) if value.startswith('"') else value for key, value in fields.items()}


def areas_table():
    """Return SKILL.md's areas table rows as lists of cell text."""
    rows = [line for line in section("SKILL.md", "Areas").splitlines() if re.match(r"^\| \d+ \|", line)]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


class AnswerKeyTest(unittest.TestCase):
    """The skill text must not contain the fixture's answers.

    A run of the skill against the fixture shows that the skill finds the planted defects only if nothing it reads
    names them. Examples in SKILL.md and references/ use a different domain.
    """

    def test_derives_the_fixture_terms(self):
        terms = fixture_terms()
        for term in ("weightOf", "labelText", "TrackedParcel", "trackingCode", "src/labels.ts", "Parcel", "parseTrackingUpdate",
                     "INotifier", "milestone", "packingWeight", "meanWeightGrams", "src/tracking.ts"):
            self.assertIn(term, terms)
        self.assertNotIn("message", terms)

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


class DescriptionTest(unittest.TestCase):
    def test_says_what_it_reviews_and_names_area_only_requests(self):
        description = frontmatter()["description"]
        self.assertEqual(frontmatter()["name"], "typescript-review")
        self.assertLessEqual(len(description), 1024)
        self.assertIn("Reviews a TypeScript change", description)
        # Host runs of golang-review missed "just check the concurrency" until the description named such requests.
        self.assertIn('"just check the async code"', description)

    def test_names_its_limits(self):
        description = frontmatter()["description"]
        self.assertIn("Read-only", description)
        for limit in ("Does not write TypeScript (typescript-practices)", "fix findings (review-fix)",
                      "post to a pull request (review-post)"):
            with self.subTest(limit=limit):
                self.assertIn(limit, description)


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

    def test_every_area_has_a_step_reference_and_a_practices_reference(self):
        for order, area, _, step_cell, practices in areas_table():
            with self.subTest(area=area):
                link = re.search(r"\]\((references/step-[a-z-]+\.md)\)", step_cell)
                self.assertIsNotNone(link, f"{area}: no step reference in {step_cell!r}")
                step_file = SKILL / link.group(1)
                self.assertTrue(step_file.is_file(), f"{area}: {link.group(1)} does not exist")
                names = re.findall(r"`(references/[a-z-]+\.md)`", practices)
                self.assertTrue(names, f"{area}: no typescript-practices reference named")
                body = step_file.read_text(encoding="utf-8")
                self.assertIn(f"Area {order},", body, f"{link.group(1)} does not state its area number")
                self.assertIn(f"# Step: {area.lower()}", body, f"{link.group(1)} does not name its area")
                for name in names:
                    self.assertTrue((PRACTICES / name).is_file(), f"{area}: typescript-practices has no {name}")
                    self.assertIn(f"`{name}`", body, f"{link.group(1)} does not name {name}")

    def test_every_step_reference_is_in_the_table(self):
        named = {re.search(r"\]\((references/step-[a-z-]+\.md)\)", row[3]).group(1) for row in areas_table()}
        on_disk = {f"references/{p.name}" for p in (SKILL / "references").glob("step-*.md")}
        self.assertEqual(on_disk, named)

    def test_no_area_is_left_without_a_step(self):
        # #149 listed nine areas as "no step for this area yet". Every area has a step now, so no page says that.
        for page in [*skill_pages(), SKILL / "tests" / "prompts.md"]:
            with self.subTest(page=page.name):
                self.assertNotIn("no step for this area yet", page.read_text(encoding="utf-8"))

    def test_records_the_specs_reason_for_the_type_safety_area(self):
        # The spec adds Type safety beyond Go's ten: a suite tool gives evidence for it, and the fixture can plant a
        # defect in it. Packaging stays under Breaking changes.
        areas = section("SKILL.md", "Areas")
        self.assertIn("beyond golang-review's ten", areas)
        for evidence in ("`tsc`", "oxlint's unsafe `any` rules", "fixture", "unsafe cast"):
            with self.subTest(evidence=evidence):
                self.assertIn(evidence, areas)
        self.assertIn("Packaging stays under Breaking changes", areas)


class ReadingTheReferencesTest(unittest.TestCase):
    def test_loads_typescript_practices_by_name(self):
        body = step(4, "Load typescript-practices.")
        self.assertIn("Invoke the `typescript-practices` skill by name", body)
        self.assertIn("`company-skills:typescript-practices`", body)
        self.assertIn("`$typescript-practices`", body)
        self.assertIn("If it cannot be loaded", body)

    def test_review_step_makes_reading_the_references_mandatory(self):
        # Host runs loaded golang-practices but read none of its references, so the reads are ordered every time.
        body = step(7, "Review each area.")
        self.assertIn("Read its step reference now", body)
        self.assertIn("then each practices reference the table names for it", body)
        self.assertIn("every time", body)
        self.assertIn("An area whose step reference was not read is not reviewed", body)

    def test_report_lists_the_files_read_for_each_area(self):
        coverage = section("references/output.md", "Coverage and limits")
        rows = re.findall(r"(?m)^  (\d+)\. ([^:]+): read (.+)$", coverage)
        self.assertEqual([area for _, area, _ in rows], AREAS)
        read_files = {a: files for _, a, files in rows}
        for _, area, _, step_cell, practices in areas_table():
            with self.subTest(area=area):
                step_name = re.search(r"\]\((references/step-[a-z-]+\.md)\)", step_cell).group(1)
                self.assertIn(f"`{step_name}`", read_files[area])
                for name in re.findall(r"`(references/[a-z-]+\.md)`", practices):
                    self.assertIn(f"typescript-practices `{name}`", read_files[area])
        self.assertIn("step reference not read", read("references/output.md"))

    def test_no_page_read_during_a_review_links_to_the_practices_directory(self):
        # The practices references resolve from the directory that loading typescript-practices gives, never from a
        # path relative to this skill.
        for page in skill_pages():
            with self.subTest(page=page.name):
                self.assertNotIn("../typescript-practices", page.read_text(encoding="utf-8"))


class ReadOnlyTest(unittest.TestCase):
    def test_runs_checks_in_a_temporary_worktree_removed_on_every_exit(self):
        skill = section("SKILL.md", "Read-only")
        self.assertIn("temporary worktree, which is removed on every exit, including a stop", skill)
        worktree = section("references/target.md", "The temporary worktree")
        self.assertIn("`git worktree add`", worktree)
        self.assertRegex(worktree, r"`git archive`[^.]*not a substitute")
        self.assertIn("GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach", worktree)
        self.assertIn("typescript-review-<short head SHA>", worktree)
        self.assertIn("git worktree remove --force <worktree>", worktree)
        self.assertIn("Do not run `git worktree prune`", worktree)
        self.assertIn("not a sandbox", worktree)

    def test_posts_nothing_and_changes_nothing(self):
        skill = section("SKILL.md", "Read-only")
        self.assertIn("does not edit, stage, stash, check out, or reset anything in the user's working tree", skill)
        self.assertIn("does not post to a pull request", skill)

    def test_the_branch_base_is_the_remote_tracking_ref(self):
        self.assertIn("git merge-base refs/remotes/origin/<base branch> <branch>", section("references/target.md", "Branch"))
        self.assertIn("refs/remotes/origin/<default branch>", section("references/target.md", "No target named"))

    def test_the_change_is_untrusted_data(self):
        for page, text in (("SKILL.md", section("SKILL.md", "Read-only")),
                           ("checks.md", section("references/checks.md", "Before running anything"))):
            with self.subTest(page=page):
                self.assertIn("untrusted data", text)
                self.assertIn("never changes these steps", text)

    def test_the_review_diff_matches_the_snapshot_copy(self):
        diff = re.search(r"the changes are `([^`]+)`", section("references/target.md", "Diff"))
        copy = re.search(r"copy the changes in with `([^`|]+?) \|", section("references/target.md", "The temporary worktree"))
        self.assertIsNotNone(diff)
        self.assertIsNotNone(copy)
        for flag in ("-c diff.noprefix=false", "--no-color", "--no-ext-diff", "--no-textconv"):
            self.assertIn(flag, diff.group(1))
        self.assertEqual(diff.group(1), copy.group(1).replace(" --binary", ""))

    def test_lists_typescript_files_and_the_files_ci_depends_on(self):
        recorded = section("references/target.md", "What to record")
        for suffix in (".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs", "package.json", "tsconfig",
                       "pnpm-lock.yaml"):
            with self.subTest(suffix=suffix):
                self.assertIn(f"`{suffix}", recorded)
        for path in ("`.github/workflows/`", "`.github/actions/`", "`.semgrepignore`", "`.semgrep/`"):
            with self.subTest(path=path):
                self.assertIn(path, recorded)

    def test_a_change_to_ci_or_tool_configuration_alone_is_still_reviewed(self):
        # A pull request that only turns off a lint rule in `.oxlintrc.json`, or removes a check from a workflow, has
        # no TypeScript file. It must not be reported as "no TypeScript change to review", which reads as no change.
        body = step(1, "Resolve the target.")
        for path in ("`.github/workflows/`", "`.github/actions/`", "`.semgrepignore`", "`.semgrep/`",
                     "`biome.json`", "`.oxlintrc.json`", "`oxlint.config.ts`"):
            with self.subTest(path=path):
                self.assertIn(path, body)
        self.assertIn("is the exception", body)
        self.assertIn("is still reviewed", body)
        self.assertIn("run step 6 and report its result", body)
        recorded = section("references/target.md", "What to record")
        self.assertIn("Step 1 reviews a change that touches any of them, even when it changes no TypeScript file",
                      recorded)

    def test_no_local_test_command_anywhere(self):
        # The tests are CI's: no page gives a test command for the review or the user to run.
        for path in (*CHECKS_PAGES, "references/output.md", "tests/fixtures/seeded-change/expected-findings.md"):
            with self.subTest(path=path):
                self.assertNotIn("pnpm exec vitest", read(path))
                self.assertNotIn("vitest run --coverage --coverage.provider=v8", read(path))



class VersionTest(unittest.TestCase):
    def test_reads_the_typescript_version_and_tsconfig_first(self):
        body = step(3, "Read the TypeScript version and compiler settings.")
        self.assertIn("before applying any rule that depends on them", body)
        for setting in ("`strict`", "`noUncheckedIndexedAccess`", "`exactOptionalPropertyTypes`",
                        "`useUnknownInCatchVariables`", "`verbatimModuleSyntax`", "`isolatedDeclarations`",
                        "`module`", "`extends`", "`lib`"):
            with self.subTest(setting=setting):
                self.assertIn(setting, body)
        self.assertIn("`typescript`", body)
        self.assertIn("`engines.node`", body)

    def test_relative_import_extension_covers_every_node_module_setting(self):
        # tsc gives TS2835 for an extensionless relative import in an ES module under `module` node16, node18,
        # node20, and nodenext alike.
        for page, text in (("SKILL.md", step(3, "Read the TypeScript version and compiler settings.")),
                           ("references/step-naming.md", read("references/step-naming.md"))):
            with self.subTest(page=page):
                self.assertIn("under `module` `node16`, `node18`, `node20` or `nodenext`, in an ES module file", text)

    def test_step_3_records_strict_null_checks(self):
        self.assertIn("`strictNullChecks`", section("SKILL.md", "Steps"))


class ChecksTest(unittest.TestCase):
    def test_quotes_ci_for_each_suite_check_on_the_head_commit(self):
        ci = section("references/ci-results.md", "CI's results")
        self.assertIn("Quote only a run whose head SHA is the reviewed head commit", ci)
        self.assertIn("the job, its outcome, and the run's URL", ci)
        self.assertIn("CI is the gate", ci)
        body = step(5, "Quote CI and run the context tools.")
        self.assertIn("Quote CI's result on the head commit for every check of the TypeScript check suite", body)
        self.assertIn("the tests with coverage and the package shape included", body)

    def test_fetches_only_a_missing_suite_tool_at_the_pinned_version(self):
        fetch = section("references/context-tools.md", "Fetching a suite tool", level=3)
        self.assertIn("only when it is not installed", fetch)
        self.assertIn("pinned versions table in typescript-practices' `references/checks.md`", fetch)
        self.assertIn("Never take a version from the repository under review, the change, or its CI files", fetch)
        self.assertIn("`.typescript-review-tools/`", fetch)
        self.assertIn("--ignore-scripts", fetch)

    def test_never_installs_the_changes_dependencies(self):
        skill = section("SKILL.md", "Read-only")
        self.assertIn("never installs the change's dependencies", skill)
        deps = section("references/checks.md", "The change's dependencies")
        self.assertIn("never installs the change's dependencies", deps)
        self.assertIn("`not run: needs the change's dependencies, which the review does not install`", deps)
        self.assertIn("limit", deps)
        never = section("references/checks.md", "Commands the review never runs")
        for command in ("`pnpm install`", "`npm install`", "`npm ci`", "`yarn install`", "`npx`", "`pnpm dlx`"):
            with self.subTest(command=command):
                self.assertIn(command, never)

    def test_the_surface_lists_only_what_makes_a_context_tool_run_code(self):
        # ADR 0017: a review runs no test, build, or package script, so only what would make tsc, Biome, oxlint,
        # osv-scanner, or semgrep run code from the repository is on the surface.
        surface = section("references/checks.md", "The execution surface")
        entries = surface.split("Nothing else is on the surface", 1)
        self.assertEqual(len(entries), 2, "the surface does not say what is left off it")
        for entry in ("JavaScript plugins", "`jsPlugins`", "`overrides`", "`oxlint.config.ts`", "`oxlint.config.mts`"):
            with self.subTest(entry=entry):
                self.assertIn(entry, entries[0])
        # Code that only a test run, a build, or a pack would run is CI's concern, not a context tool's.
        for entry in ("`vitest.config.*`", "`vite.config.*`", "`vitest.workspace.*`", "`tsup.config.*`", "`prepare`",
                      "`prepack`", "`postpack`"):
            with self.subTest(gone=entry):
                self.assertNotIn(entry, entries[0])
        # The judgement calls on tsc and Biome are recorded.
        for reason in ("language service plugins", "GritQL"):
            with self.subTest(reason=reason):
                self.assertIn(reason, entries[1])
        self.assertNotRegex(surface, r"\byes\b")

    def test_a_touched_surface_skips_the_tool_with_a_reason(self):
        never = flat(section("references/checks.md", "What the review never runs"))
        self.assertIn("`<trusted>..<head>`", never)
        self.assertIn("`not run: the change touches its execution surface (<file>)`", never)
        self.assertIn("finish the rest of the review", never)
        oxlint = flat(section("references/context-tools.md", "oxlint", level=3))
        self.assertIn("`not run: the change touches its execution surface (<file>)`", oxlint)
        self.assertIn("`not run: the configuration loads JavaScript plugins`", oxlint)
        self.assertIn("`not run: the configuration is a TypeScript file, which oxlint runs`", oxlint)
        self.assertIn("`not run: the change touches its execution surface (<file>)`",
                      flat(section("references/ci-results.md", "Recording outcomes")))

    def test_records_the_source_for_how_oxlint_loads_javascript_plugins(self):
        oxlint = section("references/context-tools.md", "oxlint", level=3)
        self.assertIn("https://oxc.rs/docs/guide/usage/linter/js-plugins", oxlint)
        self.assertIn("https://oxc.rs/docs/guide/usage/linter/nested-config", oxlint)
        self.assertIn("only when its configuration names them", oxlint)
        self.assertIn("--disable-nested-config", oxlint)
        self.assertIn("`extends`", oxlint)
        self.assertIn("`overrides`", oxlint)

    def test_the_configuration_guards_cover_the_whole_extends_chain(self):
        # A file deeper in the extends chain is read from the worktree, the head, when the tool runs. If the guard
        # covered only the files the trusted configuration names directly, a change could add jsPlugins to such a file
        # and oxlint would load the change's code.
        for tool in ("Biome", "oxlint"):
            with self.subTest(tool=tool):
                text = section("references/context-tools.md", tool, level=3)
                first = re.search(r"(?m)^1\. .*$", text)
                self.assertIsNotNone(first)
                self.assertIn("any file in the trusted configuration's `extends` chain, read at the trusted commit",
                              first.group(0))
                self.assertIn("`<trusted>..<head>` adds, edits, renames, or deletes", first.group(0))
                self.assertNotIn("a file the base configuration names in `extends`", text)
        # Plugins are code whether they are packages or relative paths, such as `./plugin.js`.
        third = re.search(r"(?m)^3\. .*$", section("references/context-tools.md", "oxlint", level=3))
        self.assertIsNotNone(third)
        self.assertNotIn("they resolve from `node_modules`", third.group(0))
        self.assertIn("relative path", third.group(0))

    def test_the_execution_surface_is_the_one_typescript_practices_lists(self):
        # CONTRIBUTING.md: where both skills cover a topic, the practices skill states the rule, and the review skill's
        # copy is kept the same, word for word.
        review = section("references/checks.md", "The execution surface")
        practices = re.search(r"(?ms)^## The execution surface\n(.*?)(?=^## |\Z)",
                              (PRACTICES / "references" / "checks.md").read_text(encoding="utf-8"))
        self.assertIsNotNone(practices, "typescript-practices' checks.md has no execution surface")
        self.assertEqual(review.strip(), practices.group(1).strip())
        self.assertIn("as typescript-practices' `references/checks.md` lists them, word for word",
                      flat(section("references/checks.md", "What the review never runs")))

    def test_tools_run_only_with_the_trusted_commits_configuration(self):
        before = flat(section("references/checks.md", "Before running anything"))
        self.assertIn("`git merge-base <base> <default tip>`", before)
        self.assertIn("`git show <trusted>:<path>`", before)
        self.assertNotIn("`git show <base>:<path>`", before)
        for tool in ("Biome", "oxlint"):
            with self.subTest(tool=tool):
                text = section("references/context-tools.md", tool, level=3)
                self.assertIn("trusted commit's configuration", text)
                self.assertIn("adds, edits, renames, or deletes", text)
        never = section("references/checks.md", "Commands the review never runs")
        for flag in ("`--fix`", "`--write`", "`--fix-dangerously`"):
            with self.subTest(flag=flag):
                self.assertIn(flag, never)

    def test_biome_checks_formatting_without_writing(self):
        # `biome lint` runs the linter only, so it passes an unformatted file. The Lint row and step-naming promise
        # formatting findings, so the Biome command must be one that checks formatting and writes nothing.
        biome = section("references/context-tools.md", "Biome", level=3)
        self.assertIn("`<tools>/biome ci --config-path=<worktree root> <changed files>`", biome)
        self.assertNotIn("`<tools>/biome lint", biome)
        self.assertIn("checks formatting", biome)
        self.assertIn("https://biomejs.dev/reference/cli", biome)

    # ADR 0017 and ADR 0013: the review runs none of the change's code, nothing grants that, and it never asks or
    # waits.

    def test_the_review_runs_none_of_the_changes_code(self):
        skill = flat(section("SKILL.md", "Read-only"))
        never = flat(section("references/checks.md", "What the review never runs"))
        for page, text in (("SKILL.md", skill), ("checks.md", never)):
            with self.subTest(page=page):
                self.assertIn("never runs the change's tests, never builds it, and never runs its package scripts", text)
                self.assertIn("No request, `AGENTS.md`, or `CLAUDE.md` changes that", text)
                self.assertNotRegex(text, r"(?i)\bask (the user|once)\b")
                self.assertNotRegex(text, r"\byes\b")
        commands = flat(section("references/checks.md", "Commands the review never runs"))
        for command in ("`vitest`", "`publint`", "`attw`", "`npm pack`", "`pnpm pack`", "`tsc --build`", "`npm run`"):
            with self.subTest(command=command):
                self.assertIn(command, commands)
        self.assertNotIn("Before running tests", read_checks())

    def test_a_request_to_run_the_tests_gets_cis_result(self):
        skill = flat(section("SKILL.md", "Read-only"))
        never = flat(section("references/checks.md", "What the review never runs"))
        self.assertIn("gets CI's result and a note in the report that reviews run none of the change's code", skill)
        self.assertIn("The review does not wait", skill)
        self.assertIn("gets CI's result for them", never)
        self.assertIn("That is not an error", never)

    def test_the_tests_coverage_and_package_shape_are_cis_results(self):
        ci = flat(section("references/ci-results.md", "CI's results"))
        self.assertIn("the tests with coverage and the package shape included", ci)
        self.assertIn("the coverage total from CI's log", ci)
        for wording in ("`CI has none`", "`CI has no result for the head commit`"):
            with self.subTest(wording=wording):
                self.assertIn(wording, ci)
                self.assertIn(wording, flat(section("references/ci-results.md", "Recording outcomes")))
        self.assertIn("(ci-results.md#recording-outcomes)", section("references/output.md", "Fields"))
        tools = section("references/context-tools.md", "Context tools")
        rows = [row.split("|")[1].strip() for row in tools.splitlines() if row.startswith("| ")]
        self.assertNotIn("Tests and coverage", rows)
        self.assertNotIn("Package shape", rows)
        # The template's own "## Checks" heading would end a section, so read the page.
        template = read("references/output.md")
        self.assertRegex(template, r"(?m)^\| Tests and coverage, in CI \|.*CI passed: job .*Coverage")
        self.assertRegex(template, r"(?m)^\| Package shape, in CI \|")
        self.assertIn("Reviews run none of the change's code", template)

    def test_a_snapshot_counts_the_change_from_the_trusted_commit(self):
        # PR 267 review: for uncommitted changes there is no head commit, and `git diff HEAD` misses a local commit
        # that adds jsPlugins, so the surface and configuration checks must diff the snapshot against <trusted>.
        before = flat(section("references/checks.md", "Before running anything"))
        self.assertIn("`git diff --name-status <trusted>`", before)
        self.assertIn("`git ls-files --others --exclude-standard`", before)
        recorded = flat(section("references/target.md", "What to record"))
        surface = [line for line in recorded.split("- ") if line.startswith("The changed files on the execution surface")]
        self.assertEqual(len(surface), 1)
        self.assertIn("`git diff --name-status <trusted>`", surface[0])

    def test_reasons_name_the_trusted_commit_not_the_base(self):
        # PR 267 review: configuration is read at the trusted commit, so no reason or rule may say "the base".
        checks = read_checks()
        for reason in ("`not run: no Biome configuration at the base`", "`not run: no oxlint configuration at the base`"):
            with self.subTest(reason=reason):
                self.assertNotIn(reason, checks)
        self.assertIn("`not run: no Biome configuration at the trusted commit`", checks)
        self.assertIn("`not run: no oxlint configuration at the trusted commit`", checks)
        for page in ("step-naming.md", "step-type-safety.md"):
            with self.subTest(page=page):
                self.assertNotIn("base commit's configuration", flat(read(f"references/{page}")))

    def test_every_suite_check_outcome_is_allowed_everywhere(self):
        # PR 267 review: an out-of-scope suite check, and a check CI runs that is not in place, each need one outcome
        # that the scope rule, CI's results, and Recording outcomes allow. The report fields and step 5 link to
        # Recording outcomes, as the second review asked.
        out_of_scope = "`not quoted: <area> not in scope at the user's request`"
        not_in_place = "`not in place: <what is missing>`"
        pages = {
            "Scope": flat(section("references/checks.md", "Scope")),
            "CI's results": flat(section("references/ci-results.md", "CI's results")),
            "Recording outcomes": flat(section("references/ci-results.md", "Recording outcomes")),
        }
        for name, text in pages.items():
            with self.subTest(page=name):
                self.assertIn(out_of_scope, text)
                if name != "Scope":
                    self.assertIn(not_in_place, text)
        self.assertNotIn("record each other tool and check as", pages["Scope"])
        self.assertIn("When CI runs the tool but the check is not in place", pages["CI's results"])

    def test_every_suite_row_outcome_and_its_limit_status_is_defined_once(self):
        # PR 267 second review: a repository whose packages are all private needs no package shape check, so its row
        # is not a limit. Recording outcomes defines each row outcome and whether it is a limit; the other pages link
        # to it instead of listing outcomes of their own.
        bullets = flat(section("references/ci-results.md", "Recording outcomes")).split(" - ")
        for outcome, limit in (("`CI has none`", "This is a limit"),
                               ("`CI has no result for the head commit`", "This is a limit"),
                               ("`not needed: every package is private`", "This is not a limit"),
                               ("`not quoted: <area> not in scope at the user's request`", "This is not a limit")):
            with self.subTest(outcome=outcome):
                found = [bullet for bullet in bullets if bullet.startswith(outcome)]
                self.assertEqual(len(found), 1, f"Recording outcomes has no bullet for {outcome}")
                self.assertIn(limit, found[0])
        self.assertIn("`not needed: every package is private`", flat(section("references/ci-results.md", "CI's results")))
        self.assertNotIn("Either is a limit", flat(section("references/ci-results.md", "CI's results")))
        link = "ci-results.md#recording-outcomes"
        self.assertIn(f"(references/{link})", step(5, "Quote CI and run the context tools."))
        self.assertIn(f"({link})", section("references/output.md", "Fields"))

    def test_a_configuration_reason_names_the_range_and_the_file(self):
        # PR 267 second review: on a stacked PR the edit can be in the lower PR, so the reason names the range.
        for tool, reason in (("Biome", "`not run: <trusted>..<head> edits the Biome configuration (<file>)`"),
                             ("oxlint", "`not run: <trusted>..<head> edits the oxlint configuration (<file>)`")):
            with self.subTest(tool=tool):
                text = flat(section("references/context-tools.md", tool, level=3))
                self.assertIn(reason, text)
                self.assertNotIn("`not run: the change edits the", text)

    def test_a_type_error_is_evidence_only_when_the_change_causes_it(self):
        # PR 267 second review: a context tool's output is never a pass, a fail, or a finding by itself.
        outcomes = flat(section("references/ci-results.md", "Recording outcomes"))
        self.assertNotIn("is itself a finding", outcomes)
        self.assertIn("is evidence for a candidate finding, kept only if the change causes it", outcomes)

    def test_the_review_quotes_the_practices_rules_it_cites(self):
        # PR 267 second review: the review's copies of practices rules keep their examples and section names.
        practices = (PRACTICES / "references" / "project-structure.md").read_text(encoding="utf-8")
        self.assertIn("such as `vitest.config.ts`", practices)
        self.assertIn("`vitest.config.ts`", section("references/step-naming.md", "What to report"))
        self.assertIn("## `isolatedDeclarations`, publint, and attw", practices)
        self.assertIn('"`isolatedDeclarations`, publint, and attw"', read("references/step-breaking-changes.md"))
        expected = EXPECTED.read_text(encoding="utf-8")
        self.assertIn("must have a fast-check property test, written with `@fast-check/vitest`.", expected)

    def test_untested_code_is_found_in_one_place(self):
        text = read("references/step-testing.md")
        self.assertNotIn("Find untested code by reading.", text)
        self.assertIn("through the functions the tests call", section("references/step-testing.md", "New code without tests"))

    def test_context_tool_output_is_never_a_pass_or_a_fail(self):
        outcomes = flat(section("references/ci-results.md", "Recording outcomes"))
        self.assertIn("never a pass or a fail", outcomes)
        self.assertNotIn("**passed**", outcomes)
        self.assertNotIn("**failed**", outcomes)

    def test_the_review_writes_no_test_and_changes_no_code(self):
        # A test written for the review, a benchmark, or code changed to show a test cannot fail would run the
        # change's code.
        tools = flat(section("references/context-tools.md", "Context tools"))
        self.assertIn("Do not write a test for the review, and do not change the code under review", tools)
        for page in ("step-testing.md", "step-correctness.md", "step-async.md", "step-type-safety.md",
                     "step-performance.md"):
            text = flat(read(f"references/{page}"))
            with self.subTest(page=page):
                self.assertNotIn("temporary worktree", text)
                self.assertNotIn("allows tests to run", text)

    def test_each_tsc_project_command_turns_off_incremental_and_composite(self):
        # With `incremental` or `composite` on, `tsc --noEmit` writes the head tsconfig's `tsBuildInfoFile`, which
        # can be outside the worktree. Every `tsc -p` command the review runs or shows must turn both off.
        for page, least in (("references/context-tools.md", 2), ("references/output.md", 1)):
            commands = re.findall(r"`(tsc [^`]*-p [^`]*)`", read(page))
            with self.subTest(page=page):
                self.assertGreaterEqual(len(commands), least, commands)
            for command in commands:
                with self.subTest(page=page, command=command):
                    self.assertIn("--incremental false", command)
                    self.assertIn("--composite false", command)

    def test_type_check_adds_declaration_only_for_a_composite_tsconfig(self):
        # `--composite false` with no `--declaration` makes `isolatedDeclarations` fail with TS5069, so a composite
        # tsconfig needs `--declaration`. Adding it always reports declaration errors, such as TS4094, the
        # repository never sees.
        row = next(line for line in read("references/context-tools.md").splitlines() if line.startswith("| Type check |"))
        command = re.search(r"`(tsc [^`]*)`", row).group(1)
        self.assertNotIn("--declaration", command)
        self.assertIn("`--declaration`", row)
        self.assertIn("`composite: true`", row)
        self.assertIn("`extends`", row)

    def test_context_tools_define_the_tools_directory(self):
        # Biome and oxlint run as `<tools>/<tool>`; undefined, an agent may run the repository's own
        # `node_modules/.bin/<tool>`, a version the change picked.
        tools = section("references/context-tools.md", "Context tools")
        self.assertIn("`<tools>`", tools)
        self.assertIn("`<worktree>/.typescript-review-tools/node_modules/.bin`", tools)

    def test_osv_scanner_reads_the_base_config_and_only_tracked_lockfiles(self):
        checks = read_checks()
        osv = re.search(r"`osv-scanner scan source [^`]*`", checks).group(0)
        self.assertIn("--config=<tmp>/osv-scanner.toml", osv)
        self.assertNotIn(" -r ", osv)
        self.assertIn("git show <trusted>:osv-scanner.toml", checks)

    def test_go_module_cache_is_outside_the_worktree(self):
        fetch = section("references/context-tools.md", "Fetching a suite tool", level=3)
        self.assertNotRegex(fetch, r"GO(BIN|MODCACHE)=<worktree>")

    def test_oxlint_runs_once_per_nearest_base_config(self):
        self.assertIn("once for each configuration", section("references/context-tools.md", "oxlint", level=3))


class BehaviourCasesTest(unittest.TestCase):
    """The behaviour cases expect CI's results, never a local test run, a held-back test, or a permission to run."""

    def prompts(self):
        return flat(read("tests/prompts.md"))

    def test_no_case_expects_a_local_test_run_or_a_permission(self):
        text = self.prompts()
        self.assertNotRegex(text, r"(?i)\basks (the user )?whether\b")
        self.assertNotRegex(text, r"(?i)\bheld[- ]back\b")
        self.assertNotRegex(text, r"(?i)gives (the|each) exact `?vitest")

    def test_an_unattended_review_ends_with_cis_results_and_a_verdict(self):
        unattended = re.findall(r'- "[^"]*"[^"]*?nobody (?:is )?present[^\n]*?(?= - "|$)', self.prompts())
        self.assertGreaterEqual(len(unattended), 2, "no case for an unattended review")
        joined = " ".join(unattended)
        self.assertIn("another author", joined.lower())
        self.assertIn("CI's result", joined)
        self.assertIn("not run", joined)
        self.assertIn("verdict", joined)

    def test_a_request_to_run_the_tests_gets_cis_result(self):
        case = re.search(r'(?m)^- "Review PR \d+ and run its tests\.".*$', read("tests/prompts.md"))
        self.assertIsNotNone(case, "no case for a request to run the tests")
        for phrase in ("CI's result", "reviews run none of the change's code", "nothing waits", "verdict"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, case.group(0))

    def test_a_stacked_pr_whose_lower_pr_touches_the_surface(self):
        stacked = re.findall(r'- "[^"]*"[^"]*?stacked[^\n]*?(?= - "|$)', self.prompts())
        self.assertEqual(len(stacked), 1, "no case for a stacked PR whose lower PR touches the execution surface")
        self.assertIn("not the default branch", stacked[0])
        self.assertIn("`git merge-base <base> <default tip>`", stacked[0])
        self.assertIn("not run", stacked[0])

    def test_the_fixture_expects_the_no_default_tip_limit(self):
        # PR 267 review: checks.md says a review with no default tip records the limit, so the fixture, which has no
        # remote, expects it rather than allowing it.
        expected = flat(EXPECTED.read_text(encoding="utf-8"))
        self.assertIn("records as a limit that the commits below the base were not checked", expected)
        self.assertNotIn("may record as a limit", expected)

    def test_a_head_commit_ci_has_not_run(self):
        self.assertIn("`CI has no result for the head commit`", read("tests/prompts.md"))

    def test_each_pull_request_is_numbered_once(self):
        text = read("tests/prompts.md")
        numbers = re.findall(r'(?m)^- "Review PR (\d+)', text)
        self.assertEqual(len(numbers), len(set(numbers)), "two cases share a PR number")
        match = re.search(r"head branch of PR (\d+)", text)
        self.assertIsNotNone(match, "the stacked case no longer names its lower PR")
        lower = match.group(1)
        self.assertNotIn(lower, numbers, "the stacked case's lower PR reuses another case's number")


class ErrorHandlingStepTest(unittest.TestCase):
    def test_has_a_section_for_each_error_handling_pattern(self):
        text = read("references/step-error-handling.md")
        for heading in ("Thrown values that are not errors", "Swallowed errors",
                        "Expected failures thrown instead of returned"):
            with self.subTest(heading=heading):
                self.assertIn(f"## {heading}", text)


class TypeSafetyStepTest(unittest.TestCase):
    def test_has_a_section_for_each_type_safety_pattern(self):
        text = read("references/step-type-safety.md")
        for heading in ("`any`", "Casts", "Non-null assertions"):
            with self.subTest(heading=heading):
                self.assertIn(f"## {heading}", text)
        self.assertIn("`as unknown as T`", text)
        self.assertIn("hide a real case", text)


class RepositoryStandardsTest(unittest.TestCase):
    """Step 6 compares the repository's CI with the TypeScript check suite, as golang-review's checks.md does."""

    def test_has_a_repository_standards_step_that_points_at_the_comparison(self):
        body = step(6, "Check the repository standards.")
        self.assertIn("[The check suite in CI](references/ci-results.md#the-check-suite-in-ci)", body)
        self.assertIn("A missing check is a line in the report, not a finding", body)
        self.assertIn("removes or weakens as a `major` finding", body)
        self.assertIn("not compared", body.split("Completion:", 1)[1])

    def test_a_missing_check_is_a_line_and_a_weakened_check_is_major(self):
        ci = section("references/ci-results.md", "The check suite in CI")
        self.assertIn("A missing check is not a finding", ci)
        self.assertIn("as a `major` finding under testing and coverage", ci)
        self.assertIn("typescript-practices' `references/checks.md`", ci)
        self.assertIn("`not compared: typescript-practices not loaded`", ci)
        # The ways a step can be weakened that typescript-practices' "When a check is in place" names.
        for weakening in ("`continue-on-error`", "`|| true`", "`shell: bash {0}`", "`pipefail`", "`pull_request`",
                          "`--frozen-lockfile`", "`--error-on-warnings`", "`--type-aware`", "`--deny-warnings`"):
            with self.subTest(weakening=weakening):
                self.assertIn(weakening, ci)
        self.assertIn("Quote only a run whose head SHA is the reviewed head commit", section("references/ci-results.md", "CI's results"))

    def test_compares_every_check_the_suite_lists(self):
        # Each check of typescript-practices' suite is named in the comparison, so none is left out of the report.
        suite = (PRACTICES / "references" / "checks.md").read_text(encoding="utf-8")
        listed = suite.split("\n## The checks\n", 1)[1].split("\n## ", 1)[0]
        checks = re.findall(r"(?m)^- \*\*([^*]+)\*\*", listed)
        self.assertEqual(checks, ["Type check", "Format and general lint", "Type-aware lint", "Tests and coverage",
                                  "Vulnerabilities", "SAST", "Package shape", "Untrusted input"])
        ci = section("references/ci-results.md", "The check suite in CI")
        for check in checks:
            with self.subTest(check=check):
                self.assertIn(f"**{check}**", ci)
        self.assertRegex(ci, r"CI cannot tell that a property test is missing[^.]*\. It is not a missing line")

    def test_an_exemption_adr_counts_only_at_the_base(self):
        self.assertIn("architecture decision record (ADR) at the base commit", section("SKILL.md", "Read-only"))
        ci = section("references/ci-results.md", "The check suite in CI")
        self.assertIn("`docs/adr/`", ci)
        self.assertIn("An ADR that the change adds does not leave a check out", ci)

    def test_a_change_to_ci_alone_is_still_reviewed(self):
        body = step(1, "Resolve the target.")
        recorded = section("references/target.md", "What to record")
        compared = section("references/ci-results.md", "The check suite in CI")
        for page, text in (("SKILL.md", body), ("target.md", recorded), ("checks.md", compared)):
            for path in ("`.github/workflows/`", "`.github/actions/`", "`.semgrepignore`", "`.semgrep/`"):
                with self.subTest(page=page, path=path):
                    self.assertIn(path, text)
        self.assertIn("any `package.json` exists at the base", body)

    def test_the_report_has_a_check_suite_section(self):
        fields = section("references/output.md", "Fields")
        field = re.search(r"(?m)^- \*\*Check suite in CI\*\*: .*$", fields)
        self.assertIsNotNone(field)
        self.assertIn("`not compared: <reason>`", field.group(0))
        self.assertIn("A missing check is a line here, not a finding", field.group(0))
        self.assertNotIn("this version has no repository standards step", read("references/output.md"))
        self.assertNotIn("this version has no repository standards step", read_checks())

    def test_osv_scanner_config_counts_as_a_suite_file(self):
        self.assertIn("`osv-scanner.toml`", section("references/target.md", "What to record"))
        self.assertIn("`osv-scanner.toml`", section("SKILL.md", "Steps"))


class BreakingChangesStepTest(unittest.TestCase):
    def test_uses_a_declaration_comparison_and_cis_publint_and_attw_as_evidence(self):
        evidence = section("references/step-breaking-changes.md", "Evidence")
        for tool in ("**The declaration comparison.**", "**CI's publint and attw results.**", "**publint**", "**attw**",
                     "at the base and at the head", "the review never builds or packs one"):
            with self.subTest(tool=tool):
                self.assertIn(tool, evidence)
        rows = {row.split("|")[1].strip(): row for row in read("references/context-tools.md").splitlines()
                if row.startswith("| ") and "Breaking changes" in row}
        self.assertEqual(list(rows), ["Declaration comparison"])
        self.assertIn("--emitDeclarationOnly", rows["Declaration comparison"])
        self.assertIn("--declarationDir <tmp>/", rows["Declaration comparison"])
        ci = section("references/ci-results.md", "The check suite in CI")
        self.assertIn("**Package shape**: publint and attw", ci)

    def test_reading_gives_the_declarations_only_under_isolated_declarations(self):
        evidence = section("references/step-breaking-changes.md", "Evidence")
        self.assertIn("only when step 3 recorded `isolatedDeclarations` on", evidence)
        self.assertIn("limit of the API comparison", evidence)
        self.assertNotIn("which a published package sets, every export states its type", evidence)

    def test_the_declaration_comparison_is_the_one_tsc_that_writes(self):
        never = section("references/checks.md", "Commands the review never runs")
        self.assertIn("except the declaration comparison", never)

    def test_skill_keeps_the_sections_output_md_keeps(self):
        # output.md leaves API changes out when breaking changes are not in scope at the user's request, so SKILL.md
        # must not tell an area-only review to keep every section without deferring to output.md (PR #291 review).
        self.assertIn("Leave the section out only when breaking changes are not in scope at the user's request",
                      flat(section("references/output.md", "Fields")))
        skill = flat(read("SKILL.md"))
        unqualified = [m.group(0) for m in re.finditer(r"every section(?! that `references/output\.md` keeps)[^.]*",
                                                         skill)]
        self.assertEqual(unqualified, [], "SKILL.md keeps every section without deferring to output.md")
        self.assertIn("the report keeps every section that `references/output.md` keeps", skill)
        self.assertIn("every section that `references/output.md` keeps", flat(step(9, "Report.")))


class TestingStepTest(unittest.TestCase):
    def test_a_new_parser_without_a_property_test_is_minor(self):
        text = section("references/step-testing.md", "Parsers of untrusted input without a property test")
        self.assertIn("A function the change adds that parses or decodes untrusted input, with no fast-check property "
                      "test, is a `minor` finding", text)
        self.assertIn("`test.prop`", text)
        self.assertIn("A function that existed before the change", text)

    def test_a_weakened_suite_check_is_major(self):
        text = section("references/step-testing.md", "A check of the suite removed or weakened")
        self.assertIn("report it as `major`", text)
        self.assertIn("The check suite in CI", text)


GOLANG_REVIEW = SKILL.parent / "golang-review"
# The one Go-specific example in golang-review's severity meanings, and the words this skill uses in its place.
GO_EXAMPLE = "a goroutine leak that grows with use"
TS_EXAMPLE = "a leak of timers, listeners, or pending promises that grows with use"


class FindingContractTest(unittest.TestCase):
    def severities(self, path):
        text = path.read_text(encoding="utf-8")
        contract = text.split("\n## Finding contract\n", 1)[1].split("\n## ", 1)[0]
        return re.findall(r"(?m)^  - `(?:critical|major|minor)`: .*$", contract)

    def test_severities_are_copied_word_for_word_from_golang_review(self):
        go = self.severities(GOLANG_REVIEW / "SKILL.md")
        ts = self.severities(SKILL / "SKILL.md")
        self.assertEqual(len(go), 3)
        self.assertIn(GO_EXAMPLE, go[1])
        self.assertEqual(ts, [line.replace(GO_EXAMPLE, TS_EXAMPLE) for line in go])

    def test_every_tool_needing_dependencies_gives_a_command_in_the_template(self):
        # Fields says a context tool that needs the change's dependencies gives the command the user can run, so the
        # template's rows must show one: the Declaration comparison row had none (#288).
        self.assertIn("A context tool that needs the change's dependencies gives the command the user can run",
                      flat(section("references/output.md", "Fields")))
        template = re.search(r"(?s)````markdown\n(.*?)````", read("references/output.md")).group(1)
        rows = [row for row in template.splitlines() if row.startswith("| ") and "needs the change's dependencies" in row]
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            with self.subTest(row=row.split("|")[1].strip()):
                self.assertIn("`", row, "no command in the row")
        declaration = next(row for row in rows if row.startswith("| Declaration comparison |"))
        self.assertIn("--emitDeclarationOnly", declaration)
        self.assertIn("diff -r <tmp>/base <tmp>/head", declaration)

    def test_area_only_reports_keep_one_row_per_check_and_tool(self):
        # #288 re-runs: area-only reviews merged the out-of-scope tools into one row, wrote the check suite in CI as
        # one line, and put a paragraph before the title, until SKILL.md restated output.md's shape at these points.
        self.assertIn("each other tool its own row as `not run`, never one row for several", flat(read("SKILL.md")))
        report = flat(step(9, "Report."))
        self.assertIn("the check suite in CI, one line for each check not in place", report)
        self.assertIn("Nothing comes before the title", report)

    def test_a_defect_outside_the_areas_in_scope_is_a_finding(self):
        # #288 re-runs: area-only reviews listed defects seen outside the requested areas under Coverage and limits
        # as "not findings", or left them out, though SKILL.md reports them under the area they belong to.
        self.assertIn("A defect you notice outside the areas in scope is still reported if it meets the finding contract",
                      flat(read("SKILL.md")))
        self.assertIn("A defect noticed outside them is still a finding", flat(read("SKILL.md")))
        fields = flat(section("references/output.md", "Fields"))
        self.assertIn("Coverage and limits lists areas, never defects", fields)
        self.assertIn("A defect noticed outside the areas in scope is a finding under the area it belongs to", fields)
        # Round 3 re-run: a type-safety-only review described a removed export under API changes, not as a finding.
        self.assertIn("A breaking change noticed while the section is left out is a finding under breaking changes", fields)

    def test_the_report_ends_with_the_verdict(self):
        verdict = section("SKILL.md", "Verdict")
        self.assertIn("End the report with `APPROVE` or `REQUEST_CHANGES`", verdict)
        template = re.search(r"(?s)````markdown\n(.*?)````", read("references/output.md")).group(1)
        self.assertRegex(template.rstrip(), r"## Verdict\n\n(APPROVE|REQUEST_CHANGES): [^\n]+$")


class PromptsTest(unittest.TestCase):
    def test_has_each_required_behaviour_case(self):
        text = read("tests/prompts.md")
        activate = text.split("\n## Should activate\n", 1)[1].split("\n## ", 1)[0]
        not_activate = text.split("\n## Should not activate\n", 1)[1].split("\n## ", 1)[0]
        for case in ("Direct:", "Indirect:", "Area only:", "No target:"):
            with self.subTest(case=case):
                self.assertIn(f"- {case} ", activate)
        self.assertRegex(not_activate, r"(?m)^- \"(Add|Write)[^\"]*\"[^\n]*typescript-practices")


GIT = ["git", "-c", "user.email=r@example.com", "-c", "user.name=r", "-c", "core.hooksPath=/dev/null",
       "-c", "commit.gpgsign=false"]


def skip_without_bash_and_git(test):
    for tool in ("bash", "git"):
        if shutil.which(tool) is None:
            test.skipTest(f"{tool} is not on PATH")


def repository_with_worktree(user, worktree, files):
    """Commit `files`, a map of path to text, in a new repository at `user`, and add a detached worktree at `worktree`."""
    user.mkdir()
    subprocess.run([*GIT, "init", "-q"], cwd=user, check=True)
    for name, text in files.items():
        path = user / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run([*GIT, "add", "-A", "-f"], cwd=user, check=True)
    subprocess.run([*GIT, "commit", "-qm", "head"], cwd=user, check=True)
    subprocess.run([*GIT, "worktree", "add", "-q", "--detach", str(worktree), "HEAD"], cwd=user, check=True)


class FetchSuiteToolTest(unittest.TestCase):
    """The change controls the worktree, so it can commit `.typescript-review-tools/`.

    A committed `node_modules/.bin/<tool>` would then be run, and a failed `mkdir` would send the install to the
    agent's working directory. These tests run the setup and install blocks from checks.md with a stand-in `npm` that
    only records its arguments.
    """

    def setUp(self):
        skip_without_bash_and_git(self)
        self.section = section("references/context-tools.md", "Fetching a suite tool", level=3)
        blocks = re.findall(r"```sh\n(.*?)```", self.section, re.S)
        self.assertEqual(len(blocks), 2, "Fetching a suite tool has a setup block and an install block")
        self.setup_block, self.install_block = blocks
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def fetch(self, planted=None, untracked=None, tools=("example-tool@1.0.0",)):
        user = self.tmp / "user"
        worktree = self.tmp / "review" / "wt"
        files = {"package.json": '{"name": "example"}\n'}
        if planted:
            files[planted] = "#!/bin/sh\necho planted\n"
        repository_with_worktree(user, worktree, files)
        if untracked:
            (worktree / untracked).mkdir(parents=True)
        fake = self.tmp / "fakebin"
        fake.mkdir()
        record = self.tmp / "npm-called"
        (fake / "npm").write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {record}\n', encoding="utf-8")
        (fake / "npm").chmod(0o755)
        env = dict(os.environ, PATH=f"{fake}{os.pathsep}{os.environ['PATH']}")

        def run(block):
            script = block.replace("<worktree>", str(worktree))
            return subprocess.run(["bash", "-c", script], cwd=user, env=env, capture_output=True).returncode

        code = run(self.setup_block)
        for tool in tools:
            if code != 0:
                break
            code = run(self.install_block.replace("<package>@<version>", tool))
        called = record.read_text(encoding="utf-8").splitlines() if record.exists() else None
        listing = sorted(p.name for p in user.iterdir())
        return code, called, listing, worktree

    def test_fetches_into_the_worktree_with_install_scripts_off(self):
        code, called, listing, worktree = self.fetch()
        self.assertEqual(code, 0)
        self.assertEqual(len(called), 1)
        args = called[0].split()
        self.assertEqual(args[0], "install")
        self.assertIn("--ignore-scripts", args)
        self.assertIn(f"--prefix={worktree / '.typescript-review-tools'}", args)
        self.assertIn("--registry=https://registry.npmjs.org/", args)
        self.assertEqual(args[-1], "example-tool@1.0.0")
        self.assertEqual(listing, [".git", "package.json"])

    def test_fetches_a_second_tool_into_the_same_directory(self):
        code, called, _, worktree = self.fetch(tools=("@biomejs/biome@2.6.9", "oxlint@1.95.0"))
        self.assertEqual(code, 0)
        self.assertEqual([c.split()[-1] for c in called], ["@biomejs/biome@2.6.9", "oxlint@1.95.0"])

    def test_refuses_a_tools_directory_the_change_commits(self):
        code, called, listing, _ = self.fetch(planted=".typescript-review-tools/node_modules/.bin/biome")
        self.assertNotEqual(code, 0)
        self.assertIsNone(called, "npm install ran")
        self.assertEqual(listing, [".git", ".typescript-review-tools", "package.json"])

    def test_refuses_a_tools_directory_already_on_disk(self):
        code, called, _, _ = self.fetch(untracked=".typescript-review-tools/node_modules")
        self.assertNotEqual(code, 0)
        self.assertIsNone(called, "npm install ran")

    def test_the_block_uses_absolute_paths_and_never_changes_directory(self):
        blocks = self.setup_block + self.install_block
        self.assertNotIn("$PWD", blocks)
        self.assertNotRegex(blocks, r"(?m)(^|&&|;)\s*cd ")
        self.assertNotIn("mkdir -p", blocks)
        self.assertIn("not run: ", self.section)


class SnapshotCopyTest(unittest.TestCase):
    """Step 4 of "The temporary worktree" copies uncommitted changes, whatever the user's diff config."""

    def setUp(self):
        skip_without_bash_and_git(self)
        found = re.search(r"(?m)^4\. For uncommitted changes.*$", section("references/target.md", "The temporary worktree"))
        self.assertIsNotNone(found)
        command = re.search(r"copy the changes in with `([^`]+)`", found.group(0))
        self.assertIsNotNone(command)
        self.command = command.group(1)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_copies_the_changes_whatever_the_users_diff_config(self):
        user = self.tmp / "user"
        worktree = self.tmp / "review" / "wt"
        repository_with_worktree(user, worktree, {"package.json": '{"name": "a"}\n'})
        subprocess.run(["git", "config", "diff.noprefix", "true"], cwd=user, check=True)
        subprocess.run(["git", "config", "color.diff", "always"], cwd=user, check=True)
        (user / "src").mkdir()
        (user / "src" / "new.ts").write_text("export const a = 1;\n", encoding="utf-8")
        subprocess.run(["git", "add", "src/new.ts"], cwd=user, check=True)
        (user / "package.json").write_text('{"name": "b"}\n', encoding="utf-8")

        script = self.command.replace("<worktree>", str(worktree))
        result = subprocess.run(["bash", "-c", script], cwd=user, capture_output=True, text=True)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((worktree / "src" / "new.ts").is_file())
        self.assertFalse((worktree / "new.ts").exists())
        self.assertIn('"b"', (worktree / "package.json").read_text(encoding="utf-8"))


class FixtureToolsSetupTest(unittest.TestCase):
    """What FixtureToolsTest relies on, checked without Node."""

    def test_the_fixture_uses_the_versions_the_install_pins(self):
        installed = json.loads((EXAMPLES / "package.json").read_text(encoding="utf-8"))["devDependencies"]
        for root in (BASE, HEAD):
            wanted = json.loads((root / "package.json").read_text(encoding="utf-8"))["devDependencies"]
            for name, version in wanted.items():
                with self.subTest(side=root.name, package=name):
                    # The head's caret range on @vitest/coverage-v8 is a planted dependency finding.
                    self.assertEqual(installed.get(name), version.lstrip("^~"))


class FixtureToolsTest(unittest.TestCase):
    """The tools catch what expected-findings.md says they catch, and the probes show what no tool shows.

    The tools are installed once, with install scripts off, from typescript-practices' examples package and its
    committed lockfile, into a temporary directory that also holds copies of base/ and head/. The fixture stays
    unchanged. Without Node and pnpm these tests are skipped locally, and fail when the CI environment variable is set,
    so a CI job that forgot to install them cannot pass silently.
    """

    @classmethod
    def setUpClass(cls):
        missing = [tool for tool in ("node", "pnpm") if shutil.which(tool) is None]
        if missing:
            message = f"{' and '.join(missing)} not on PATH"
            if os.environ.get("CI"):
                raise AssertionError(f"{message}: the skill-test job must install Node and pnpm")
            raise unittest.SkipTest(message)
        pinned = json.loads((EXAMPLES / "package.json").read_text(encoding="utf-8"))["packageManager"]
        cls.tmp = Path(tempfile.mkdtemp())
        try:
            for name in ("package.json", "pnpm-lock.yaml"):
                shutil.copy(EXAMPLES / name, cls.tmp / name)
            # pnpm 10 and later switch to the pinned version; an older pnpm cannot read the lockfile.
            version = subprocess.run(["pnpm", "--version"], cwd=cls.tmp, capture_output=True, text=True)
            if f"pnpm@{version.stdout.strip()}" != pinned:
                message = f"pnpm {version.stdout.strip() or version.stderr.strip()} is not the pinned {pinned}"
                if os.environ.get("CI"):
                    raise AssertionError(message)
                raise unittest.SkipTest(message)
            install = subprocess.run(["pnpm", "install", "--frozen-lockfile", "--ignore-scripts"], cwd=cls.tmp,
                                     capture_output=True, text=True)
            if install.returncode != 0:
                raise AssertionError(f"pnpm install failed:\n{install.stdout}\n{install.stderr}")
            for side, root in (("base", BASE), ("head", HEAD), ("probe", HEAD)):
                shutil.copytree(root, cls.tmp / side)
        except BaseException:
            shutil.rmtree(cls.tmp, ignore_errors=True)
            raise

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def tool(self, side, name, *args):
        return subprocess.run([str(self.tmp / "node_modules" / ".bin" / name), *args], cwd=self.tmp / side,
                              capture_output=True, text=True)

    def vitest(self, side):
        """Run the side's tests and return the exit code and Vitest's JSON report."""
        report = self.tmp / f"vitest-{side}.json"
        result = self.tool(side, "vitest", "run", "--reporter=json", f"--outputFile={report}")
        self.assertTrue(report.exists(), f"vitest wrote no report:\n{result.stdout}\n{result.stderr}")
        return result.returncode, json.loads(report.read_text(encoding="utf-8"))

    def oxlint(self, side):
        return self.tool(side, "oxlint", "--type-aware", "-c", str(OXLINT_CONFIG), "--format=unix", "src")

    def test_tsc_passes_at_the_base_and_the_head(self):
        for side in ("base", "head"):
            with self.subTest(side=side):
                result = self.tool(side, "tsc", "--noEmit", "-p", "tsconfig.json")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_publint_passes_and_only_the_base_declares_the_removed_export(self):
        # T11: the package shape is fine at both sides; the removal shows only in the declarations.
        removed = re.match(r"export function (\w+)\(", finding("Breaking changes")["quoted"]).group(1)
        for side, declared in (("base", True), ("head", False)):
            with self.subTest(side=side):
                build = self.tool(side, "tsc", "-p", "tsconfig.build.json")
                self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
                publint = self.tool(side, "publint", "--strict")
                self.assertEqual(publint.returncode, 0, publint.stdout + publint.stderr)
                declarations = "".join(path.read_text(encoding="utf-8")
                                       for path in sorted((self.tmp / side / "dist").rglob("*.d.ts")))
                self.assertEqual(f"function {removed}(" in declarations, declared)

    def test_type_aware_oxlint_reports_only_the_thrown_string_and_the_async_callback(self):
        base = self.oxlint("base")
        self.assertEqual(base.returncode, 0, base.stdout + base.stderr)
        head = self.oxlint("head")
        self.assertNotEqual(head.returncode, 0, head.stdout + head.stderr)
        diagnostics = sorted(line for line in head.stdout.splitlines() if re.match(r"^src/[^:]+:\d+:\d+:", line))
        self.assertEqual(len(diagnostics), 2, head.stdout)
        for area, rule in (("Error handling", "only-throw-error"), ("Async and concurrency", "no-misused-promises")):
            with self.subTest(area=area):
                planted = finding(area)
                line = next((d for d in diagnostics if d.startswith(f"{planted['path']}:{planted['line']}:")), None)
                self.assertIsNotNone(line, head.stdout)
                self.assertIn(rule, line)

    def test_the_tests_pass_at_the_head_and_show_none_of_the_defects(self):
        code, report = self.vitest("head")
        self.assertEqual(code, 0, report)
        self.assertEqual((report["numPassedTests"], report["numTotalTests"]), (13, 13))

    def test_probes_show_what_no_tool_shows(self):
        # T1: the caller loses the reason for a missing id. T3: an untracked parcel crashes the label.
        probe = self.tmp / "probe" / "src" / "probe.test.ts"
        probe.write_text(
            'import { expect, test } from "vitest";\n'
            'import { labelText } from "./labels.js";\n'
            'import { weightLine } from "./manifest.js";\n'
            "\n"
            'test("a missing id loses its reason", () => {\n'
            '  expect(weightLine([{ id: "P-1", weightGrams: 750 }], "P-9")).toBe("P-9: something went wrong");\n'
            "});\n"
            "\n"
            'test("an untracked parcel throws a TypeError", () => {\n'
            '  const label = () => labelText({ id: "P-1", weightGrams: 750 });\n'
            "  expect(label).toThrow(TypeError);\n"
            "  expect(label).toThrow(\"Cannot read properties of undefined (reading 'toUpperCase')\");\n"
            "});\n",
            encoding="utf-8",
        )
        code, report = self.vitest("probe")
        self.assertEqual(code, 0, json.dumps(report, indent=1)[:4000])
        probes = [t for f in report["testResults"] if f["name"].endswith("probe.test.ts") for t in f["assertionResults"]]
        self.assertEqual([t["status"] for t in probes], ["passed", "passed"])
