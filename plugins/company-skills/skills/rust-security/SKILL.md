---
name: rust-security
description: Deprecated alias for rust-practices, kept so existing explicit invocations keep working until a later release removes it. Applies rust-practices unchanged, starting from its secrets, cryptography and serialization references.
disable-model-invocation: true
---

# rust-security

This skill was folded into `rust-practices`. Read `../rust-practices/SKILL.md`, resolved from this skill's installed directory, and follow it exactly as if `rust-practices` had been invoked, with the same request and inputs given here. Its skill directory is `../rust-practices/`, not this one, so its `<skill dir>`, `scripts/`, `assets/`, `examples/` and `references/` paths resolve from `../rust-practices/`. This alias directory holds none of them.

The rules this skill held are now in `references/security-secrets.md`, `references/security-crypto.md` and `references/serialization.md` of `rust-practices`, and its lint block is in `assets/lints.toml`. Read the ones the change touches, as its reference table says.

Tell the user once that `rust-security` is deprecated and that `rust-practices` applies from now on.
