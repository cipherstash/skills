A repository may leave a check out only through an exemption architecture decision record (ADR). The ADR is a file in `docs/adr/` on the repository's default branch, added through an issue and a reviewed pull request. It:

- names each check it exempts, and each {{ scope }} it covers;
- gives the reason;
- links the issue it came from and the pull request that adds it. The ADR counts once that pull request is merged.

An ADR leaves out only the checks and {{ scopes }} it names. A pull request cannot exempt itself by adding one.
