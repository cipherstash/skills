---
name: filing-github-issues
description: Files GitHub issues on CipherStash repositories, with a duplicate search, verified evidence, and a plain-language Background / Problem / Proposal body, and stops at a draft only when the request asks for one. Use when drafting or filing a GitHub issue on a CipherStash repository, or writing up a bug, gap, or proposal as one. Not for Linear issues or pull requests (authoring-pull-requests).
---

<!-- Generated from templates/skills/filing-github-issues/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# filing-github-issues

Turn a problem into a GitHub issue that a reader who joined yesterday can act on. The issue is a set of claims: each one is checked before it is written.

Invoking this skill is the request to file the issue. It never waits for a yes: it files the issue, or it stops and reports why it did not.

## Inputs

- **The problem**: what breaks, where, and how it was found, from the request or the conversation. Without one, stop and say the problem is missing.
- **The repository**: `owner/repo`. When the request names one, file there. A suspected cause in another repository goes in the body, marked plausible. With none named, default to the current repository's GitHub remote when the problem lives there. With no repository given and none to infer, stop and say the repository is missing. With none named and the cause perhaps in another repository, step 3 picks it and the report says why.
- **Mode**: file. "File an issue", "open an issue", and "write up an issue" all file it. Stop at a draft only when the request explicitly asks for one, such as "draft an issue".

A stop takes no further action. It reports what the skill found, what it had already done, and what would let it go on.

Use the GitHub MCP tools when the host provides the tools required for the requested work. If a required tool is missing, use the authenticated `gh` CLI for the run and report the fallback. Stop and report when a step needs the GitHub API and neither route is available, or when the selected route refuses authentication or permission.

Use `search_issues`, `issue_read`, `get_label`, `issue_write`, and `add_issue_comment`. With the CLI, use these REST commands, which also work where the host refuses GraphQL:

- Search: `gh api --method GET search/issues -f 'q=repo:<owner>/<repo> is:issue <symptom>'`
- Read an issue: `gh api repos/<owner>/<repo>/issues/<number>`
- Read the labels: `gh api --paginate 'repos/<owner>/<repo>/labels?per_page=100' --jq '.[].name'`
- File an issue: `gh api --method POST repos/<owner>/<repo>/issues -f 'title=<title>' -f 'labels[]=<label>' -F body=@-`, with one `-f 'labels[]=<label>'` for each label
- Comment: `gh api --method POST repos/<owner>/<repo>/issues/<number>/comments -F body=@-`

A body goes in on standard input, from a heredoc with a quoted delimiter (`<<'EOF'`), so the shell leaves its backticks alone.

## Steps

1. **Search for existing coverage.** Search open *and* closed issues in the target repo *and* each sibling repo the problem might belong to (an upstream library, a consumer of it, a shared SDK). Call `search_issues` with `owner`, `repo`, the symptom in plain words, and `fields: ["number", "title", "state", "state_reason", "html_url", "labels"]`; try two or three wordings. An open or closed issue that covers the problem is a stop: file nothing. Read a closed match with `issue_read` first, and check *why* it closed (a linked PR, a shipped release, a silent close). Report the issue, its state, and why it closed. Say that a request to reopen it, comment on it, or file anyway would let the skill go on. Reopen an issue, comment on one, or edit its labels only when the request asks for that. Completion: each searched repo and query is listed, with any matches and their state.

2. **Verify every mechanical claim** against the code or the installed package before asserting it, and cite `file:line` (or the command and its output). Sort claims into **verified** (you read or ran it) and **plausible** (inferred, not checked). Never present a plausible claim as verified. Completion: every claim in the draft is one or the other.

3. **Pick the right repo.** Skip this step when the request names a repository. Otherwise, a problem caused upstream gets its issue upstream. The consumer repo gets its own consumer-impact issue only when it needs its own mitigation. Cross-reference with the full `owner/repo#N` form so links work from both sides. Example: a bug in the SQL that `cipherstash/encrypt-query-language` ships is filed there; a `cipherstash/stack` issue is added only if stack must work around it.

4. **Draft** the title and body following [Structure](#structure) and [Wording](#wording). Pick labels from those already in use: read them off the issues found in step 1, and confirm each with `get_label`. Never invent a label. When the request asked for a draft, stop here, and say that nothing was filed. Report the target repo, title, labels, body, planned back-link comments, and step 1 findings.

5. **File.** Call `issue_write` with `method: "create"`, `owner`, `repo`, `title`, `body`, and `labels`. Report the new issue's URL.

6. **Leave back-links.** On each related issue named in the body, post a short comment with `add_issue_comment` that names the new issue (`owner/repo#N`). Readers of either issue then find the other. These comments are part of the filing the request asked for; list them in the report. A comment is only a mention. When the request asks for a stored link, such as a sub-issue, "blocked by", or "relates to", make it with the linking-github-issues skill.

## Structure

Required sections, in this order:

- **Background** — orient a reader who is new to CipherStash and the product involved. One short paragraph: what the relevant piece does and why it exists. Define every product term and acronym at first use, for example "EQL (Encrypt Query Language) — the SQL library we install into the customer's database as the `eql_v3` schema".
- **Problem** — the mechanism (what actually happens, step by step), then the impact (who hits it, when, how often), then why nothing catches it today. A concrete failure narrative beats an abstraction: "queries slow from instant to scan-every-row, silently", not "performance degradation may occur".
- **Proposal** — numbered, concrete steps. When the full fix is large, include a cheap interim step that could ship first. State the failure behaviour you want, for example "fail loudly, listing the statements — a loud failure beats a silent deletion".

Optional sections, only when they earn their place:

- **Affected versions** — when the problem is version-bounded.
- **Evidence / Verification** — commands run, output observed, `file:line`, with verified and plausible claims marked.
- **Relationship to other work** — links to related issues and PRs, and what each does and does not cover.

## Wording

These rules apply to anything an agent writes on GitHub for a CipherStash repo: issues, pull requests, and comments. Other skills link here instead of restating them.

Plain, always. Assume the reader joined yesterday:

- Short sentences. Plain verbs. No internal shorthand or codenames.
- Expand every acronym at first use, even "obvious" ones (EQL, ZeroKMS, FFI).
- Say what breaks in the user's world, not just in the code's world.
- Titles are symptom-first and name the command or package. For example, `` `stash eql upgrade` silently deletes search indexes — save and restore them `` beats "Improve EQL upgrade robustness".
- Write `#N` **only** for a real GitHub issue or PR. GitHub autolinks every `#N`, so "step #2 of the plan" links to issue 2. Write "step 2" or "item 3" instead. Use `owner/repo#N` for anything in another repo.
- **Never** reference internal Linear issues (`CIP-…` numbers) anywhere on GitHub: issues, PRs, comments, or commit messages. Linear is private and some repos are public. GitHub references are fine.
- **Never** name a private repository anywhere on GitHub: issues, PRs, comments, or commit messages, `owner/repo#N` references included. The name alone can reveal unreleased work. Check a repository's visibility before naming it (`gh api repos/<owner>/<repo> --jq .private`), and when you cannot check, leave the name out.

## Report

The new issue's URL, or, after a stop, the reason and what would let the skill go on. A draft request reports the draft and says that nothing was filed. Also give the repos and queries searched with what they found, the labels applied, the back-link comments posted, and any claim left as plausible.

## Boundaries

- Filing the issue and its back-link comments is the outcome this skill's request asks for. Reopen an issue, comment on an existing issue for any other reason, or edit labels only when the request asks.
- Never create new labels; reuse existing ones.
- Never file a duplicate of an open or closed issue. Stop and report it instead.
- Never wait for a person. A missing input or a matching issue is a stop that names it.
