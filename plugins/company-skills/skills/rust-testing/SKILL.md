---
name: rust-testing
description: Deprecated alias for rust-practices. Use only when a person or routine explicitly requests rust-testing by name.
---

<!-- Generated from templates/skills/rust-testing/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# rust-testing

1. Read `../rust-practices/SKILL.md` from this alias's installed directory. Its `<skill dir>`, `scripts/`, `assets/`, `examples/` and `references/` paths resolve from `../rust-practices/`. This alias directory holds none of them.
2. If the invocation supplies no Rust task, end the run after that read. In the final response, name the missing input: the Rust change to make. Do not inspect the project, suggest work, or ask a question.
3. Otherwise follow `rust-practices` with the same request and inputs. For a test change, read `references/testing.md` before drafting the tests. For HTTP client behavior, including token refresh and HTTP status handling, also read `references/testing-mocks.md`, even if the code under test takes a status directly. Read the other references that apply according to its reference table.

Include this notice once, in the final response for either outcome: “`rust-testing` is deprecated. Use `rust-practices` instead.”
