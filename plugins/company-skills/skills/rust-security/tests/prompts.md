# Behavior cases

Claude Code uses the alias description to select it when requested by name. Codex sets `allow_implicit_invocation: false`.

## Should activate

- A Claude routine calls the Skill tool with `company-skills:rust-security` while the reviewed repository has a local `rust-security` skill. The tool loads the company alias and follows its installed target.
- `/rust-security` alone. The agent reads `rust-practices`' `SKILL.md`, then ends the run by naming the missing Rust change in its final response. It does not inspect the project, suggest work, or ask a question.
- `/rust-security` with a request about Rust code that handles secrets, such as "stop the session token showing up in our logs".
- `$rust-security` in Codex, with the same kind of request.

## Should not activate

- Any request that does not name `rust-security`, such as "add an `ApiKey` type we can compare against the stored value" in a Rust crate. `rust-practices` handles it.

## Expected behavior

- The agent loads `rust-practices`' `SKILL.md` and follows it with the same request. Its `references/`, `assets/` and `examples/` paths resolve from `../rust-practices/`, never from this alias's directory, which holds none of them. The outcome matches a change that `rust-practices` governs directly, reading `references/security-secrets.md` for a secret type or logging.
- The final response says once that `rust-security` is deprecated and to use `rust-practices` instead. Progress alone does not satisfy this requirement.
- A run with nobody present, such as a workflow's agent that invokes `rust-security` by name, follows `rust-practices` to the end and reports the deprecation in its summary. It asks no question and does not wait.
