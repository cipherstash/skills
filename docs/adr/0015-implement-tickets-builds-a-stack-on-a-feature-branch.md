# implement-tickets builds a stack on a feature branch

Status: accepted, 2026-12-02

The implement-tickets workflow built a chain: each ticket's pull request based on its first blocker's branch, with no GitHub stack. Every run with more than one ticket since 27 November was then rebuilt by hand into one shape: a feature PR into `main` at the bottom of a GitHub stack, and each ticket PR on the one below. The rebuilds cost retargeted pull requests, merges whose conflicts were resolved by hand, and reverted version bumps, and GitHub refuses to change the base of a pull request once it is in a stack. So we decided that, for every spec with more than one ticket, the workflow builds that shape itself: a feature branch, its feature PR into `main` at the bottom, and the ticket PRs stacked in one line above it (see **Feature branch**, **Feature PR** and **Trunk** in GLOSSARY). The person still marks pull requests ready and presses Merge.

## Considered options

- **Keep the chain** (#140, which names it a chain and forbids `gh stack`). Rejected: the output was not the shape anyone merged, so every run ended in a hand rebuild.
- **A stack only when the person asks for one.** Rejected: the workflow, its tests and its run report would have to support both shapes.
