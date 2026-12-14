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

Reach GitHub only with `gh api`, GitHub's REST API through the `gh` command line tool (ADR 0026). `gh`, authenticated for the target repository, is a prerequisite. Use no other GitHub tool or connector, even when the host offers one, and no other `gh` command. Run no `gh auth status` check first: it can fail where `gh` works, so the first real call is the test.

Run each write as one plain command, with no heredoc, redirection, variable, or other command joined to it. A host's permission rules can then match it.

Some calls do not go through. The first three cases below are stops: make no more GitHub calls, and report what was done and what was not. They stop only a step that calls GitHub, so a request that needs Git alone still finishes:

- **`gh` is missing.** Stop and name `gh` as the missing tool.
- **Access refusal.** GitHub turns the call down because the login lacks the access: a 401, a 403, or a 404 for the target repository itself. A 404 for something else is an answer, such as a label that does not exist. On a refusal, stop and report GitHub's error as it stands. Never try another route, account, or token.
- **Denied action.** A person, or a permission rule on the host, says no to the command. Stop, and never reach the same result another way, such as with another tool, another spelling of the command, a script, or another agent.
- **Temporary failure.** The call meets a 5xx or a network error. Retry a read once, then stop. Never repeat a write before you check whether the first one landed, with the read named below for that write.

Use these commands:

- Search: `gh api --method GET search/issues -f 'q=repo:<owner>/<repo> is:issue <symptom>'`. A 422 that says the repository `cannot be searched` is an access refusal, not a bad query or an empty result
- Read an issue: `gh api repos/<owner>/<repo>/issues/<number>`
- Read an issue's comments: `gh api --paginate 'repos/<owner>/<repo>/issues/<number>/comments?per_page=100'`
- Read what closed an issue, such as a commit or a linked PR: `gh api --paginate 'repos/<owner>/<repo>/issues/<number>/timeline?per_page=100'`
- Read the newest issues: `gh api 'repos/<owner>/<repo>/issues?state=all&sort=created&direction=desc&per_page=100' --jq '.[] | {number, title, html_url}'`
- Read the labels, never to choose one for a new issue: `gh api --paginate 'repos/<owner>/<repo>/labels?per_page=100' --jq '.[].name'`
- Confirm one label: `gh api 'repos/<owner>/<repo>/labels/<label>'`, with each space in the name written as `%20`. A 404 means that the label does not exist: leave it out, go on, and say so in the report
- File an issue: `gh api --method POST repos/<owner>/<repo>/issues -F title=@<run directory>/title.txt -f 'labels[]=<label>' -F body=@<run directory>/body.md`, with one `-f 'labels[]=<label>'` for each label, and none when there are no labels
- Comment: `gh api --method POST repos/<owner>/<repo>/issues/<number>/comments -F body=@<run directory>/body.md`
- Reopen an issue, only when the request asks: `gh api --method PATCH repos/<owner>/<repo>/issues/<number> -f state=open`
- Edit an issue's labels, only when the request asks: `gh api --method POST repos/<owner>/<repo>/issues/<number>/labels -f 'labels[]=<label>'` adds one, and `gh api --method DELETE 'repos/<owner>/<repo>/issues/<number>/labels/<label>'` removes one

Write each body to `<run directory>/body.md` first, and the title to `<run directory>/title.txt`, with no newline at its end. `<run directory>` is a new directory under `.scratch/filing-github-issues/` at the working tree root, with `*` in its `.gitignore`, or one from `mktemp -d` outside a working tree. Use its absolute path, and remove the directory when the run ends, even when it ends in a stop.

To check whether a write landed after a temporary failure, read the newest issues for one with the exact title you filed, because search results can lag. Read the comments for one you posted, and read the issue for a changed state or label.

## Steps

1. **Search for existing coverage.** Search open *and* closed issues in the target repo *and* each sibling repo the problem might belong to (an upstream library, a consumer of it, a shared SDK). Search for the symptom in plain words; try two or three wordings. An open or closed issue that covers the problem is a stop: file nothing. Read a closed match first, with its comments and what closed it, and check *why* it closed (a linked PR, a shipped release, a silent close). Report the issue, its state, and why it closed. Say that a request to reopen it, comment on it, or file anyway would let the skill go on. Reopen an issue, comment on one, or edit its labels only when the request asks for that. Completion: each searched repo and query is listed, with any matches and their state.

2. **Verify every mechanical claim** against the code or the installed package before asserting it, and cite `file:line` (or the command and its output). Sort claims into **verified** (you read or ran it) and **plausible** (inferred, not checked). Never present a plausible claim as verified. Completion: every claim in the draft is one or the other.

3. **Pick the right repo.** Skip this step when the request names a repository. Otherwise, a problem caused upstream gets its issue upstream. The consumer repo gets its own consumer-impact issue only when it needs its own mitigation. Cross-reference with the full `owner/repo#N` form so links work from both sides. Example: a bug in the SQL that `cipherstash/encrypt-query-language` ships is filed there; a `cipherstash/stack` issue is added only if stack must work around it.

4. **Draft** the title and body following [Structure](#structure) and [Wording](#wording). Apply only the labels that the request names, and confirm that each one exists. Never copy a label from another issue: a label such as `ready-for-agent` records a maintainer's triage decision about that issue alone. Never create a label. When the request names no labels, use none: a maintainer adds them at triage. A word that only describes the problem, such as "file this bug", does not name a label. When the request asked for a draft, stop here, and say that nothing was filed. Report the target repo, title, labels, body, planned back-link comments, and step 1 findings.

5. **File.** File the issue with its title, its body, and any labels. Report the new issue's URL.

6. **Leave back-links.** On each related issue named in the body, post a short comment that names the new issue (`owner/repo#N`). Readers of either issue then find the other. These comments are part of the filing the request asked for; list them in the report. A comment is only a mention. When the request asks for a stored link, such as a sub-issue, "blocked by", or "relates to", make it with the linking-github-issues skill.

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
- **Never** name a private repository anywhere on GitHub: issues, PRs, comments, or commit messages, `owner/repo#N` references included. The name alone can reveal unreleased work. Check a repository's visibility before naming it (`gh api repos/<owner>/<repo> --jq .private`). A 404 means that you cannot check. When you cannot check, leave the name out and go on.

## Report

The new issue's URL, or, after a stop, the reason and what would let the skill go on. A draft request reports the draft and says that nothing was filed. Also give the repos and queries searched with what they found, the labels applied, the back-link comments posted, and any claim left as plausible. When the request named no labels, say that the issue has none for that reason. Name each label left out because it does not exist.

## Boundaries

- Filing the issue and its back-link comments is the outcome this skill's request asks for. Reopen an issue, comment on an existing issue for any other reason, or edit labels only when the request asks.
- Never create a label, and never add one to the new issue that the request does not name.
- Never file a duplicate of an open or closed issue. Stop and report it instead.
- Never wait for a person. A missing input or a matching issue is a stop that names it.
