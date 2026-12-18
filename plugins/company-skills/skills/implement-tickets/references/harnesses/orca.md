# Orca worktree handoff

Use the version-matched guide from `orca skills get orca-cli` for workspace selectors and launch options. Apply [the coordinator’s adoption checks](../in-session.md#adopting-a-worktree) before dispatch.

When Orca launches the coordinator, use its trusted launch context only when it explicitly links the requested GitHub issue to the current checkout. A workspace name or branch that resembles the issue number is insufficient.

For a fresh Build, run `orca worktree create --name <workspace> --branch <ticket-branch> --base-branch <pinned-base-commit> --json` in the target repository. Choose `--no-parent` for an independent workspace or `--parent-worktree <selector>` for a requested parent. Parentage controls Orca lineage independently of the Git base. For an existing assigned workspace, use its ID and checkout directly.

Read the workspace ID and path from Orca and verify the actual checkout. Orca can suffix a taken branch name. Report a mismatch before launching a worker and leave the workspace intact.

Write the brief and verified assignment as literal text to a file outside the checkout. With its path in `brief_file`, the verified ID in `workspace_id` and the selected agent in `agent`, launch the worker:

```sh
build_prompt=$(cat "$brief_file")
orca agent launch --worktree "id:$workspace_id" --agent "$agent" --prompt "$build_prompt" --json
```
