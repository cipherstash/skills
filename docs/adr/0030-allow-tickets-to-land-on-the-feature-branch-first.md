# Allow tickets to land on the feature branch first

Proposed for [issue 260](https://github.com/cipherstash/skills/issues/260). Amends [ADR 0016](0016-a-feature-branch-is-optional.md).

A spec can require a review of the combined ticket changes before they land on the default branch. A feature PR at the bottom of the ticket stack would merge with those tickets.

| Request | Ticket stack trunk | Human merge order |
| --- | --- | --- |
| Default for several tickets | Default branch, with the feature PR as the bottom member | Top ticket |
| `feature-branch off` | Default branch, bottom ticket as the first member | Top ticket |
| `feature-branch first` | Feature branch, with the feature PR outside the stack | Top ticket into the feature branch, then the separate feature PR into the default branch |

Keep a verified existing layout on a rerun. Stop on a conflicting request. A single ticket defaults to an ordinary PR into the default branch. With an explicit two-stage request, merge the single ticket into the feature branch, then the feature PR into the default branch.

The PR into the default branch carries eligible closing lines for the spec and tickets. With tickets landing on a feature branch first, ticket PRs reference their issues while that separate feature PR carries the closing lines. [ADR 0022](0022-releases-are-made-by-release-please.md) assigns version changes to the release PR.
