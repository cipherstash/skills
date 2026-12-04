# Step: testing and coverage

Area 3, high priority. Read this, and rust-practices' `references/testing.md`, `references/testing-mocks.md`, and `references/fuzzing.md`, before judging the change's tests. The practices references hold the rules for writing tests. This file says what to look for in a change, what evidence shows it, and what is not a finding. The step finds defects by reading the code and the tests. The review compiles nothing, so it runs none of the tests: their results and the coverage figure are CI's, as `checks.md` describes.

## Contents

- [New code without tests](#new-code-without-tests)
- [Coverage figure](#coverage-figure)
- [serial_test under nextest](#serial_test-under-nextest)
- [Untrusted input with no fuzz target](#untrusted-input-with-no-fuzz-target)
- [Tests that cannot fail](#tests-that-cannot-fail)
- [A weakened check](#a-weakened-check)
- [Evidence](#evidence)
- [Not a finding](#not-a-finding)

## New code without tests

For each function, method, or branch the change adds or alters, look for a test that calls it: in the `#[cfg(test)]` module of its file, in `tests/`, or through a public function a test calls. Report one that no test calls when a plausible regression there would go unnoticed: a calculation, a parser, an error path, a boundary. Name the function and the regression a test would catch, such as "a total that stopped skipping blank lines would pass every test". `minor`, unless the untested code is where another finding's defect sits; then fold it into that finding's cause.

Report a test the change deletes or weakens, such as a removed case or a loosened assertion, when the behaviour it covered still exists.

## Coverage figure

The coverage figure is CI's: quote the total from CI's cargo-llvm-cov report on the head commit, as `checks.md` describes. When CI has no coverage result for the head commit, write `CI has none` or `CI has no result for the head commit`, and give no figure. rust-practices reports coverage with no threshold, so a figure is never a finding by itself, high or low, and a missing `--fail-under` is not a missing check. When CI's report names a changed function with no covered lines, quote it as evidence for an untested-code finding.

## serial_test under nextest

nextest runs each test in its own process, so `serial_test`'s locks do not reach across tests. A change that adds `serial_test` to a crate whose CI runs the tests with nextest, or adds `#[serial]` to a test there, is a `minor` finding: the tests it meant to serialise can still run at once. nextest test groups replace it: the fix is a test group in `.config/nextest.toml`, or random data per test so the tests need no order, as rust-practices' `references/testing.md` shows. A repository whose CI still runs `cargo test` keeps the `serial_test` it has.

## Untrusted input with no fuzz target

A function the change adds that parses or decodes input from outside the process, such as a wire format, a token, a file format, or a header, needs a cargo-fuzz target with a committed corpus, as rust-practices' `references/fuzzing.md` says. CI cannot tell that a target is missing, so the review enforces this rule. Look for a target under `fuzz/fuzz_targets/` that calls the function, or a property test over it, such as with `proptest`. A new function with no fuzz target or property test is a `minor` finding at its signature. A function that existed before the change is not a finding. A crash in CI's fuzz corpus replay on the head commit is reported at its own severity, under the area of the defect.

## Tests that cannot fail

Report a test the change adds that cannot fail for the defect it names:

- it calls the code but asserts nothing, or asserts only `is_ok()`;
- its expected value is computed the same way as the code under test;
- it is `#[ignore]`d, or `#[cfg_attr(miri, ignore)]` on the test that covers new `unsafe`, with no reason;
- it waits with `thread::sleep` or `tokio::time::sleep` on a real clock for a condition, where paused time would do, as rust-practices' `references/testing-mocks.md` says;
- its mock server is shared between tests, so one test's expectations satisfy another's.

## A weakened check

A change that removes or weakens a check of the Rust check suite in CI, such as the tests or the fuzz corpus replay, is a weakened check: a `major` finding under this area, as step 6 and `checks.md` describe under "The check suite in CI".

## Evidence

- The test files read: name the function no test calls, and the files searched.
- CI's coverage total and any per-function report, quoted for the head commit.
- The diff of the test files: quote a deleted case or a weakened assertion.
- To show that a test cannot fail, quote its assertion and the code it checks, and name the defect it would miss.

## Not a finding

- A coverage percentage, high or low, by itself.
- No test for code with no logic to get wrong: a constant, a type, a derive, a one-line getter, or generated code.
- A test style the practices references prefer, such as `given_*` modules, when the existing tests check the behaviour. Note it only when the change adds a new test file that breaks the naming rule, as `minor`.
- A parser that reads only trusted input, such as a file the program wrote itself.
