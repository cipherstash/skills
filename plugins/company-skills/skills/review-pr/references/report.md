# Review report

Read this at step 10. Write the report as Markdown to `<scratch>/review-pr-<number>-<pinned head short sha>.md`, with these sections in order. Every raw finding appears in exactly one findings section, by its id.

1. **Review**: the status, `complete` or `partial`, with each reason it is partial; the pull request's URL, the pinned base and head, the comparison `<base>...<head>`, the host, whether the run was `report-only`, the `agents` cap, and which agents ran beyond it: each built-in command that started agents of its own inside its slot, such as `/code-review`, and how many it started where known. When a review of the pinned commit exists: the reviewed commit, the review's URL, and the posting login, and whether this run posted it or found it from an earlier try (step 9.1), in which case "Nothing more was posted." When the head moved before posting: the head it moved to, which is the posted review's `commit_id` (step 9.4), and that the post was the summary-only attestation. When review-post stopped: its reason, and what it had posted, if anything. With `report-only`: "Nothing was posted to GitHub."
2. **Reviewers**: one row per reviewer, with why it was picked (the mapping, `added: <reason>`) and its outcome: findings verified, no findings, failed, unavailable (and what was missing), or left out by `only`. Then any name `only` gave that nothing picked. Then the **coverage**: each reviewer's checklist areas that were covered in full, in part, and not at all, with what was missed and why for the last two, and whether a gap reviewer closed it.
3. **Counts**: raw findings, and how many ended in each outcome. Say whether they reconcile.
4. **New**, **Adds to existing**, and **Confirmed at the pinned head only**: id, severity, location, the defect in one line, its reviewer and source, for an addition the comment it adds to, and for the last cross-check's verdict, its evidence, and the head it verified. These are the postable set.
5. **Questions for a person**: each `needs-decision` finding, with its question. None of these is posted.
6. **Already covered**: id and the comment that covers it.
7. **Duplicates**: id and the finding it duplicates.
8. **Refuted**: id, by whom (the verifier, or cross-check at the pinned head), and the evidence.
9. **Deviations**: each finding with no outcome or with two, each reviewer or verifier that failed, a cross-check head that was not the pinned head, a head that moved before the post, and every other deviation logged during the run.
10. **Limits**: each unavailable reviewer, each area not covered in full, each limit a reviewer reported, and "no spec was checked" when no issue was linked.
