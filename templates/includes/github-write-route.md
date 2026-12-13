Reach GitHub only with `gh api`, GitHub's REST API through the `gh` command line tool (ADR 0026). `gh`, authenticated for the target repository, is a prerequisite. Use no other GitHub tool or connector, even when the host offers one, and no other `gh` command. Make no GraphQL call, unless this skill gives its command. Run no `gh auth status` check first: it can fail where `gh` works, so the first real call is the test.

Run each write as one plain command, with no heredoc, redirection, variable, or other command joined to it. A host's permission rules can then match it.

Some calls do not go through. The first three cases below are stops: make no more GitHub calls, and report what was done and what was not. They stop only a step that calls GitHub, so a request that needs Git alone still finishes:

- **`gh` is missing.** Stop and name `gh` as the missing tool.
- **Access refusal.** GitHub turns the call down because the login lacks the access: a 401, a 403, or a 404 for the target repository itself. A 404 for something else is an answer, such as a label that does not exist. On a refusal, stop and report GitHub's error as it stands. Never try another route, account, or token.
- **Denied action.** A person, or a permission rule on the host, says no to the command. Stop, and never reach the same result another way, such as with another tool, another spelling of the command, a script, or another agent.
- **Temporary failure.** The call meets a 5xx or a network error. Retry a read once, then stop. Never repeat a write before you check whether the first one landed, with the read named below for that write.
