---
name: rust-security
description: Deprecated alias for rust-practices, kept so existing explicit invocations keep working until a later release removes it. Applies rust-practices unchanged, starting from its secrets, cryptography and serialization references.
disable-model-invocation: true
---

# rust-security

1. Read `../rust-practices/SKILL.md` from this alias's installed directory. Use `../rust-practices/` as the skill directory. Its `<skill dir>`, `scripts/`, `assets/`, `examples/` and `references/` paths resolve there. This alias directory holds none of them.
2. If the invocation supplies no Rust task, end the run after that read. In the final response, name the missing input: the Rust change to make. Do not inspect the project, suggest work, or ask a question.
3. Otherwise follow `rust-practices` with the same request and inputs. For a secret type or a logging or redaction change, read `references/security-secrets.md` before drafting the change. Read the other references that apply according to its reference table.

Include this notice once, in the final response for either outcome: “`rust-security` is deprecated. Use `rust-practices` instead.”
