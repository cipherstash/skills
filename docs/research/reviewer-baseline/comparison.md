# Shared reviewer release decision

**Do not merge the reviewer switch into `main` or release it.** Fresh installs follow `main`. Keep #566 open. The matched comparison has 48 planned pairs and no measured pairs. Neither host has demonstrated discovery and invocation of both integrated skills in this comparison. No release version has been assigned.

| Host | Role | Baseline complete | Candidate complete | Verified pairs |
| --- | --- | ---: | ---: | ---: |
| Claude Code | Correctness | 0/12 | 0/12 | 0/12 |
| Claude Code | Security | 0/12 | 0/12 | 0/12 |
| Codex | Correctness | 0/12 | 0/12 | 0/12 |
| Codex | Security | 0/12 | 0/12 | 0/12 |

All 96 observations are unattempted. Failed and unverified attempts both total zero. Recall, precision, serious misses, duplicates, cost and elapsed time are unavailable for every cell. There are no observed misses or false positives to adjudicate.

## Reproduce the comparison

Use the [frozen protocol and case manifest](https://github.com/cipherstash/skills/tree/91206bd4ff32f1979f74823c5fdcddbad22117ad/docs/research/reviewer-baseline). In the operator clone, extract the baseline assignments and brief from `d2d7bc98b2a1ddc219376f78aa2cd03fcbd44c9d` and record the full integrated candidate commit. Supply the candidate assignment and pinned skill text in isolation. Neither variant installs the plugin. Use fresh profiles with no shared history. The isolated profiles lack authentication, so runs remain blocked.

Run all four cases three times per role, host and variant. Pair by case, role, host and repeat. Apply the frozen verification, adjudication and scoring rules separately per role and host. Block on any newly missed serious defect, lower recall or precision, higher duplicate fraction, one-sided silence or incomplete coverage. Record instruction fixes with their commit, original result and rerun result.

## Merge and release prerequisites

Separately install the same candidate in clean profiles on Claude Code and Codex. On each host verify both skills appear and run review-pr against a default-branch comparison and a stacked PR. For each reviewer capture the invocation, distinct reviewer session ID, assigned checkout, actual HEAD, comparison pins and completion evidence. Require each session to start at the target head, use the intended base and exclude lower-ticket changes on the stack. Verify cleanup preserves user files, including untracked files.

The current rollback pin is `v0.34.0` at `8db3405fc1dea60ef96edcb87fc4b1ad96f3564f`. Before merging, recheck and record the latest release tag without the switch, its full commit ID and the exact commands tested on each host in the release record. Rehearse rollback in clean profiles without another company marketplace or plugin copy. Set `tag` and `commit` to the recorded values and run from the operator clone with a new absolute path in `rollback`.

```sh
set -eu
git worktree add --detach "$rollback" "refs/tags/$tag"
cd "$rollback"
test "$(git rev-parse HEAD)" = "$commit"
```

For Claude Code run `claude --plugin-dir "$rollback/plugins/company-skills"`. For Codex run `codex plugin marketplace add .` then `codex plugin add company-skills@company` from that checkout and start a new session. Verify the previous reviewer dispatch on both hosts. Repeat these pinned steps if rollback is needed.

Keep the switch out of `main` and hold release until all 48 pairs are verified, every quality threshold passes and both hosts pass the integration and rollback checks.
