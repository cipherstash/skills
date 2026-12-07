# Stack operations target origin

Status: accepted, 2026-12-07.

The stacking skill takes a clone with the target GitHub repository at `origin`. An unattended checkout can succeed while using two different repositories. In a test with two remotes, gh-stack read the stack and pull requests from one repository and fetched the branches from the other. Both remotes had the expected branch names but contained different commits.

We use origin's fetch URL to select the repository for the whole operation. `GH_REPO` identifies the stack for gh-stack and supplies the owner and repository placeholders for `gh api`. Every direct `gh api` call also names origin's host because the CLI can default to another authenticated host.

For Git operations the skill passes `--remote origin` where gh-stack accepts it. For `checkout` and `trunk`, it overrides the Git push default and the relevant branch's push remote for that command. Checkout uses the incoming stack's trunk to choose the fetch remote. When `trunk` must fetch a missing trunk, it uses the current branch to choose the remote. The branch-specific setting takes precedence over the push default. [gh-stack remote selection](https://github.com/github/gh-stack/blob/v0.3.0/internal/git/gitops.go)

A persistent change to the push default would affect later work in the clone. Command-scoped overrides preserve those preferences. Before initialization, the skill enables `rerere` locally so gh-stack can remember conflict resolutions and complete its first run without asking for input. The run report names that configuration change. [GitHub's unattended setup](https://github.com/github/gh-stack/blob/main/skills/gh-stack/SKILL.md#setup)
