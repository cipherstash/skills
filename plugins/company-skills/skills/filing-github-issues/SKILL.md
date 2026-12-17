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
- **Repository**: Use the repository named in the request. A URL or `host/owner/repo` supplies its host; a plain `owner/repo` uses the requested host, defaulting to `github.com`.
  A suspected cause in another repository goes in the body, marked plausible. If no repository is named and the problem lives in the current checkout:
  From the target clone, run `python3 "<skill dir>/../using-github/scripts/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.
  If the cause may belong elsewhere, use step 3 to choose the repository and report why. If no repository can be inferred, stop and report the missing input.
- **Mode**: file. "File an issue", "open an issue", and "write up an issue" all file it. Stop at a draft only when the request explicitly asks for one, such as "draft an issue".

A stop takes no further action. It reports what the skill found, what it had already done, and what would let it go on.

Use authenticated `gh api` over REST with `--hostname <host>` after the endpoint. Run each write as one plain command for the resolved repository. Preserve the documented endpoint spelling, including literal `{owner}/{repo}` where permission rules require it, and pass the resolved hostname literally. On access refusal or a denied action, stop and report it. Retry a temporary read failure once (the shared scripts already do). After a temporary write failure, read back the result before retrying.

Write the body to `<run directory>/body.md` and the title to `<run directory>/title.txt` without a trailing newline in the title. Use absolute paths in the commands.

Create a private run directory under `.scratch/filing-github-issues/` with `*` in its own `.gitignore`, or use `mktemp -d` outside a working tree. Remove it on every exit.

Use these commands:

- Search: `gh api --method GET search/issues --hostname <host> -f 'q=repo:<owner>/<repo> is:issue <symptom>'`. A 422 that says the repository `cannot be searched` is an access refusal, not a bad query or an empty result
- Read an issue: `gh api repos/<owner>/<repo>/issues/<number> --hostname <host>`
- Read an issue's comments: `gh api --paginate 'repos/<owner>/<repo>/issues/<number>/comments?per_page=100' --hostname <host>`
- Read what closed an issue, such as a commit or a linked PR: `gh api --paginate 'repos/<owner>/<repo>/issues/<number>/timeline?per_page=100' --hostname <host>`
- Read the newest issues: `gh api 'repos/<owner>/<repo>/issues?state=all&sort=created&direction=desc&per_page=100' --hostname <host> --jq '.[] | {number, title, html_url}'`
- Confirm one label: `gh api 'repos/<owner>/<repo>/labels/<label>' --hostname <host>`, with each space in the name written as `%20`. A 404 means that the label does not exist: leave it out and go on
- File an issue: `gh api --method POST repos/<owner>/<repo>/issues --hostname <host> -F title=@<run directory>/title.txt -f 'labels[]=<label>' -F body=@<run directory>/body.md`, with one `-f 'labels[]=<label>'` for each label
- Comment: `gh api --method POST repos/<owner>/<repo>/issues/<number>/comments --hostname <host> -F body=@<run directory>/body.md`
- Reopen an issue, only when the request asks: `gh api --method PATCH repos/<owner>/<repo>/issues/<number> --hostname <host> -f state=open`
- Edit an issue's labels, only when the request asks: `gh api --method POST repos/<owner>/<repo>/issues/<number>/labels --hostname <host> -f 'labels[]=<label>'` adds one, and `gh api --method DELETE 'repos/<owner>/<repo>/issues/<number>/labels/<label>' --hostname <host>` removes one

To check whether a write landed after a temporary failure, read the newest issues for one with the exact title you filed, because search results can lag. Read the comments for one you posted, and read the issue for a changed state or label.

## Steps

1. **Search for existing coverage.** Search open *and* closed issues in the target repo *and* each sibling repo the problem might belong to (an upstream library, a consumer of it, a shared SDK). Search for the symptom in plain words; try two or three wordings. An open or closed issue that covers the problem is a stop: file nothing. Read a closed match first, with its comments and what closed it, and check *why* it closed (a linked PR, a shipped release, a silent close). Report the issue, its state, and why it closed. Say that a request to reopen it, comment on it, or file anyway would let the skill go on. Reopen an issue, comment on one, or edit its labels only when the request asks for that. Completion: each searched repo and query is listed, with any matches and their state.

2. **Verify every mechanical claim** against the code or the installed package before asserting it, and cite `file:line` (or the command and its output). Sort claims into **verified** (you read or ran it) and **plausible** (inferred, not checked). Never present a plausible claim as verified. Completion: every claim in the draft is one or the other.

3. **Pick the right repo.** Skip this step when the request names a repository. Otherwise, a problem caused upstream gets its issue upstream. The consumer repo gets its own consumer-impact issue only when it needs its own mitigation. Cross-reference another repository with the full `owner/repo#N` form only when that repository is public, as [GitHub wording](#github-wording) says. Example: a bug in the SQL that `cipherstash/encrypt-query-language` ships is filed there; a `cipherstash/stack` issue is added only if stack must work around it.

4. **Draft** the title and body following [Structure](#structure), [Wording](#wording) and [GitHub wording](#github-wording). Apply only the labels that the request names, and confirm that each one exists. If the request is only for a draft, such as "draft an issue about X", stop here and file nothing. Say that nothing was filed, and report the target repo, title, labels, body, planned back-link comments, and step 1 findings.

5. **File.** File the issue with its title, body, and labels. Report the new issue's URL.

6. **Leave back-links.** On each related issue named in the body, post a short comment that names the new issue, so readers of either issue find the other. On a related issue in the same repository, name the new issue as `#N`. On a related issue in another repository, name it as `owner/repo#N` only when the new issue's repository is public. When it is private, or its visibility is unknown, post no back-link there, and name that related issue and why in the report. These comments are part of the filing the request asked for; list them in the report. A comment is only a mention. Use the linking-github-issues skill for sub-issue and "blocked by" links. For an unsupported link type such as "relates to", report the requested link as unmade.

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

Plain, always. Assume the reader joined yesterday:

- Short sentences. Plain verbs. No internal shorthand or codenames.
- Expand every acronym at first use, even "obvious" ones (EQL, ZeroKMS, FFI).
- Say what breaks in the user's world, not just in the code's world.
- Titles are symptom-first and name the command or package. For example, `` `stash eql upgrade` silently deletes search indexes — save and restore them `` beats "Improve EQL upgrade robustness".

## GitHub wording

These rules apply to everything written on GitHub for a CipherStash repository: issues, pull requests, comments, commit messages, and closing and reference lines.

- Write `#N` **only** for a real GitHub issue or pull request. GitHub autolinks every `#N`, so "step #2 of the plan" links to issue 2. Write "step 2" or "item 3" instead.
- **Never** reference internal Linear issues (`CIP-…` numbers) anywhere on GitHub. Linear is private and some repositories are public. GitHub references are fine.
- **Never** name a private repository anywhere on GitHub, including in an `owner/repo#N` reference or a `Closes owner/repo#N` line. The name alone can reveal unreleased work. A reference within the same repository, such as `#N`, names no other repository and needs no check. Before naming any other repository, check its visibility with `gh api repos/<owner>/<repo> --hostname <host> --jq .private`:
  - `false`: the repository is public. Name it, and use `owner/repo#N` for its issues and pull requests.
  - `true`: the repository is private. Leave its name out.
  - A 404 or any other error: you cannot check, so the visibility is unknown. Leave the name out.

  When a name is left out, go on with the rest of the text. In your report, outside GitHub, name each reference or link you did not write and why.

## Report

The new issue's URL, or, after a stop, the reason and what would let the skill go on. A draft request reports the draft and says that nothing was filed. Also give the repos and queries searched with what they found, the labels applied, the back-link comments posted and each one left out with why, and any claim left as plausible.

## Boundaries

- Filing the issue and its back-link comments is the outcome this skill's request asks for. Reopen an issue, comment on an existing issue for any other reason, or edit labels only when the request asks.
- Never create a label.
- Never file a duplicate of an open or closed issue. Stop and report it instead.
- Never wait for a person. A missing input or a matching issue is a stop that names it.
