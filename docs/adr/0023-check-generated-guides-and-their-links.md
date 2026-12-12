# Check generated guides and their links

Status: accepted, 2026-12-10. Amends [ADR 0012](0012-content-checks-gate-every-pull-request.md).

The Go and TypeScript check guides share wording, but each host installs plain Markdown from Git. We commit both rendered guides so installation does not need a build. The validate job compares the committed guides with their templates and fails if a guide is missing, stale, or orphaned. The freshness check runs before the repository validator. A freshness failure does not skip the validator or the other content checks.

Template links resolve from the published guide, not from the template directory. Checking them in both places would reject valid links. The link and anchor check reads the rendered guides and all other tracked Markdown. The only exceptions are the entry points under `templates/skills/` and the shared includes that rendered guides use.
