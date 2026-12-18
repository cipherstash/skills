# Tool requirements by skill

Start with the [GitHub prerequisites](../README.md#requirements-for-github-workflows). Both hosts use local command-line tools. The plugin does not bundle an MCP server.

## GitHub access

Authenticate `gh` for the target repository. The shared scripts need Python 3.9 or later. Use `gh` 2.48 or later to read PRs and threads.

| Task | Requirements |
| --- | --- |
| File and link issues | `filing-github-issues` uses `gh api`. `linking-github-issues` uses authenticated `gh` to manage issue dependencies and ordered sub-issues. |
| Publish commits | `authoring-pull-requests` needs Git, a signing key and push access to the head branch, including on forks. Mark an existing draft ready on GitHub. |
| Sync a stack | Ask explicitly to sync dependent branches after publishing a fix to one PR. Rebasing needs Git 2.38 or later. |
| Audit or cross-check feedback | `review-audit` and `review-cross-check` need Git. They and `review-resolve` use `origin` for bare PR numbers. Pass a URL for another repository. |
| Resolve threads | `review-resolve` also needs Git when given a bare PR number or when it runs an audit. |
| Post a review | `review-post` needs `gh` and either Python 3 or `jq`. |

## Language reviews

Reviewers use CI results for the reviewed commit and skip tools that would run code from the change. They can continue by reading the diff. See [ADR 0017](adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md).

- **Go** uses Git and the Go toolchain. If needed, the reviewer fetches the versions of `golangci-lint` and `govulncheck` pinned by `golang-practices` from the Go module proxy.
- **TypeScript** uses Git and can fetch pinned tools with npm, with install scripts disabled. It uses the Go toolchain to fetch osv-scanner. It never installs the change’s dependencies.
- **Rust** uses Git and can use stable rustfmt, cargo-deny, cargo-shear and semgrep. The RustSec database and semgrep’s `p/rust` ruleset require permission for network access.

## Vanta and Linear

Both skills need the Linear connector and can run unattended.

- **Triage** needs read-only Vanta access (`vanta-api.all:read`) and network access to `api.vanta.com`. Configure an OAuth 2.0 client credentials network secret for that host or set `VANTA_CLIENT_ID` and `VANTA_CLIENT_SECRET`. An unknown repository or image filter triggers an unfiltered dry run.
- **Remediation** needs Git push access, authenticated `gh` 2.48 or later and the package manager for each target project. Supported tools include Cargo, pnpm, npm, Yarn, Bun, Go, Poetry and uv.

## Plain language

The bundled checker needs Python 3.9 or later and no extra packages. The [upstream plugin](https://github.com/auxesis/plain-language-skill) supplies optional session hooks separately.
