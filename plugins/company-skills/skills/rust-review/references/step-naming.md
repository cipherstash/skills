# Step: naming and style

Area 7, medium priority. Read this, and rust-practices' `references/api-design.md`, before reviewing the names and formatting the change adds. The practices reference holds the naming rules, cited by their Rust API Guidelines IDs (C-*). This file says what to look for, what evidence shows it, and what is not a finding. The step finds defects by reading the code, with rustfmt `--check` from step 5 for formatting. The review compiles nothing, so it never runs clippy: it quotes CI's format and clippy results on the head commit as evidence.

## Contents

- [Names](#names)
- [Formatting](#formatting)
- [Evidence](#evidence)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## Names

Check every name the change adds or renames against rust-practices' `references/api-design.md`:

- Case (C-CASE): `UpperCamelCase` for types, traits and variants, `snake_case` for functions, methods, modules and crates, `SCREAMING_SNAKE_CASE` for constants and statics. An acronym is one word: `Uuid`, not `UUID`.
- Getters (C-GETTER): a getter is named after its field, with no `get_` prefix.
- Conversions (C-CONV): `as_` for a free borrow, `to_` for an expensive or owned result, `into_` for one that consumes `self`.
- Iterators (C-ITER, C-ITER-TY): `iter`, `iter_mut`, and `into_iter`, with iterator types named after the method.
- Features (C-FEATURE): named after what they turn on, never `use-` or `with-`.
- Error types: named after their operation or crate with an `Error` suffix.
- In a new test file, a test name that starts with `test_`, or packs the scenario and the expectation into one name, where rust-practices' `references/testing.md` asks for `given_*` modules.

Also report a name that says something the code does not do, such as `is_valid` that also writes, or a name that differs from the same concept elsewhere in the crate.

## Formatting

rustfmt `--check`, run in step 5 through standard input with the trusted configuration, shows a changed file that is not formatted, with its diff. Report each such file once, with the first line of the diff. CI's format result on the head commit is the gate: quote it. When neither ran, the formatting is not reviewed, and the report records that as a limit. Do not report formatting by eye.

## Evidence

Quote the line with the name, and the rule's ID. For formatting, quote rustfmt's diff or CI's format log. CI's clippy result on the head commit can show a name lint, such as `module_name_repetitions` or `wrong_self_convention`, when the crate turns it on: quote it with its file and line.

## Severity

Every finding in this area is `minor`. A name that misleads a caller into a defect is reported under the area of that defect, at its own severity.

## Not a finding

- A name the repository already uses for the same concept, even if the guidelines would name it differently.
- A public name the change keeps for compatibility, with a deprecation note.
- A name in generated code, such as from `bindgen` or a protobuf build.
- Taste: a shorter or longer name with the same meaning, or a different word order.
