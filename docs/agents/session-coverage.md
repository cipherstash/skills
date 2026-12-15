# Session workflow coverage

The session coordinates both skills on both hosts ([ADR 0029](../adr/0029-the-session-coordinates-ticket-builds-and-fix-loops.md)). Use the following map when changing a behavior formerly exercised through the workflow scripts. Repository tests live in `scripts/tests/`. Skill tests live in each skill’s `tests/` directory.

| Former coverage | Current check |
| --- | --- |
| Ticket selection, blockers, line order, stack membership, merge instructions and changed heads in `test_implement_tickets_workflow.py` | implement-tickets’ `test_ticket_line.py` runs each command against progress files. |
| Ticket settings, phase handoffs, budget, pushed branches, retained feature worktree on failure and posting fallback on failure | `test_implement_tickets_session.py` checks the session instructions, including both skills’ defaults and the CI-only wait cap. implement-tickets’ `test_continue_branch.py` exercises Git. |
| Interrupted builds, adoption, independent review and report delivery | `test_implement_tickets_resume.py`, `test_implement_tickets_review.py`, `test_implement_tickets_report.py` and implement-tickets’ `test_adopted_worktrees.py`. |
| Fix-loop settings, eligibility, round accounting, publication, verification, recovery and reporting in `test_review_fix_loop_workflow.py` | `test_review_fix_loop_session.py` checks the session instructions. Exercise the agent handoffs with review-fix-loop’s `prompts.md`. |
| Installed script discovery and launch in `test_workflow_launch.py`, script staging, JavaScript harness mutations and script-to-session parity | Retired with the script entry points. `RetiredWorkflowTest` checks their absence. Test selection and invocation on each host with both skills’ `prompts.md`. |

Instruction checks catch missing rules. Only a live run exercises the host’s scheduling, GitHub writes and report delivery.
