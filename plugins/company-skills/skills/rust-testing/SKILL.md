---
name: rust-testing
description: Deprecated alias for rust-practices, kept so existing explicit invocations keep working until a later release removes it. Applies rust-practices unchanged, starting from its testing references.
disable-model-invocation: true
---

# rust-testing

This skill was folded into `rust-practices`. Read `../rust-practices/SKILL.md`, resolved from this skill's installed directory, and follow it exactly as if `rust-practices` had been invoked, with the same request and inputs given here. Its skill directory is `../rust-practices/`, not this one, so its `<skill dir>`, `scripts/`, `assets/`, `examples/` and `references/` paths resolve from `../rust-practices/`. This alias directory holds none of them.

The rules this skill held are now in `references/testing.md`, `references/testing-mocks.md`, `references/stress-testing.md` and `references/napi-testing.md` of `rust-practices`. Read the ones the change touches, as its reference table says.

Tell the user once that `rust-testing` is deprecated and that `rust-practices` applies from now on.
