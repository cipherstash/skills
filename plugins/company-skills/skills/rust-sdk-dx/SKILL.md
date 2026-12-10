---
name: rust-sdk-dx
description: Deprecated alias for rust-practices, kept so existing explicit invocations keep working until a later release removes it. Applies rust-practices unchanged, starting from its API design and documentation references.
disable-model-invocation: true
---

# rust-sdk-dx

1. Read `../rust-practices/SKILL.md` from this alias's installed directory. Use `../rust-practices/` as the skill directory. Its `<skill dir>`, `scripts/`, `assets/`, `examples/` and `references/` paths resolve there. This alias directory holds none of them.
2. If the invocation supplies no Rust task, end the run after that read. In the final response, name the missing input: the Rust change to make. Do not inspect the project, suggest work, or ask a question.
3. Otherwise follow `rust-practices` with the same request and inputs. For a public API change, including a builder, read `references/api-design.md` before drafting the change. Read the other references that apply according to its reference table.

Include this notice once, in the final response for either outcome: “`rust-sdk-dx` is deprecated. Use `rust-practices` instead.”
