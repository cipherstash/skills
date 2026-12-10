# The ledger and its groups

Read this for steps 1 and 2 of review-fix, which merge the findings into one ledger and split it into groups that agents can work on side by side.

## Ledger

Merge every finding into one ledger: an id used in every prompt and in the report — for a finding from an assignment, the ledger keeps the caller's id; for any other, a short id minted here — file:line, claim, failure scenario (`n/a` for a finding with no behaviour, such as naming or a convention), severity, sources. Normalise each source's severity to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor; unstated → minor — and keep the original wording beside it. The same defect reported twice is one entry listing both sources, at the higher normalised severity; when both carry a caller's id, the entry lists both ids, and the report gives each of them the entry's outcome. Order most-severe first.

## Partition

Each finding owns the files its claim cites — or, citing none, the files located for it here. Group findings by owned files, pooling any two that share one. A test file joins the group whose files it covers; one covering several groups' files — a shared integration suite — belongs to none, and a regression test that would land there goes in a new file instead. Plan every new test file's path here, one group each. Every ledger entry sits in exactly one group, and no file, existing or planned, appears in two groups.
