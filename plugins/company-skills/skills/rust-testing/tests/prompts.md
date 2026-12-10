# Behavior cases

The alias sets `disable-model-invocation: true` (Claude Code) and `allow_implicit_invocation: false` (Codex), so it activates only when invoked by name and never competes with `rust-practices`.

## Should activate

- `/rust-testing` alone. The agent reports the alias, follows `rust-practices`, and names the missing Rust change when it has no task to apply the conventions to.

- `/rust-testing` with a request about Rust tests, such as "add tests for the token refresh path, including the 401".
- `$rust-testing` in Codex, with the same kind of request.

## Should not activate

- Any request that does not name `rust-testing`, such as "these integration tests are flaky in parallel against Postgres; fix them" in a Rust workspace. `rust-practices` handles it.

## Expected behavior

- The agent loads `rust-practices`' `SKILL.md` and follows it with the same request. Its `references/`, `assets/` and `examples/` paths resolve from `../rust-practices/`, never from this alias's directory, which holds none of them. The outcome matches a change that `rust-practices` governs directly, reading `references/testing.md` and `references/testing-mocks.md` for the tests.
- The user is told once that `rust-testing` is deprecated in favour of `rust-practices`.
- A run with nobody present, such as a workflow's agent that invokes `rust-testing` by name, follows `rust-practices` to the end and reports the deprecation in its summary. It asks no question and does not wait.
