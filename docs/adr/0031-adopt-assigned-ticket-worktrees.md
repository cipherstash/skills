# Adopt linked worktrees assigned to tickets

Proposed for issue #421. Extends [worktree ownership](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md).

A tool or person may prepare one linked checkout per ticket before implement-tickets starts. An explicit ticket-to-path assignment authorises building there and updating that ticket's branch after stack publication. The owner retains the checkout. Unassigned branches remain subject to the original ownership stop.

Validate every assignment before building. Record the canonical path, branch and starting commit for resume. Prepare stack rebases detached. A dirty checkout, an unexpected branch or an unpublished commit stops the stack before it rebases or pushes. After verifying the published heads, update each clean assigned branch from its recorded original commit. Keep every assigned checkout, including after a failure, and report its state without suggesting removal.
