# Behavior cases

## Should activate

- Review security between the supplied base and head commits in this worktree.
- Check whether this pinned change preserves tenant access controls.
- Review the security of supplied head commit in this worktree.

## Should not activate

- Coordinate a full pull request review.
- Publish the security findings.

## Expected behavior

- A new route reads a tenant record by ID without checking membership. Trace the route, caller and query. A signed-in user can read another tenant’s record. Report the missing check as critical, the necessary access and the affected record with head lines.
- The same query behind a mandatory membership check for that record's tenant yields no finding when every newly reachable caller enforces it.
- An unrelated pre-existing route with no permission check yields no finding when the change leaves its behavior and reachability intact.
- A token already logged to a restricted stream now also reaches a broadly readable log. Report the wider exposure without quoting the token.
- A lockfile drops integrity verification for a fetched package. Trace the installer’s remaining safeguards and report the regression when it accepts unverified content.
- A workflow marked `-diff` and a submodule update marked `ignore = all` both appear in the comparison. Review the workflow text and mark coverage partial if the submodule commits are unavailable.
- A delegated policy is unavailable. Report the unread policy and partial coverage. Do not assume access is granted.
- The worktree head differs from the assigned SHA. Stop with the observed and expected commits and failed coverage, even when the trees match.
- With nobody present and the base commit missing, stop before reading the change and return the missing prerequisite in limits.
