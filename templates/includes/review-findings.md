## Finding contract

Every finding has:

- **Location**: the repository-relative path and the line or range at the head. A deleted line is located at the base and marked as deleted. A design-level finding names the files and says it has no single line.
- **Cause**: what in the change causes it. A defect that the change does not introduce or make reachable is out of scope.
- **Trigger and consequence**, or **rule**: the input, state, or timing that makes it fail and what goes wrong then; or {% if language == "generic" %}an explicit project rule{% else %}the {{ language }}-practices rule{% endif %} it breaks, quoted or named with its reference{% if language == "generic" %}; or, for a **test gap**, the plausible regression and the missing assertion that would catch it. Without one of these{% else %}. Without either{% endif %}, it is not a finding.
- **Evidence**: the lines read, and CI's result or a context tool's output that shows it, such as {{ evidence_example }}. Say which parts are observed and which are inferred.
- **Severity**: one of `critical`, `major`, or `minor`, the vocabulary `review-cross-check`, `review-post`, and `review-fix` take unchanged.
  - `critical`: the review traces a realistic trigger to severe harm outside the function's result: {{ critical_examples }}.
  - `major`: wrong behaviour under a concrete trigger. {{ major_examples }} is major, even when it yields a wrong result, unless the review shows it reaching critical harm.
  - `minor`: a bounded defect, {% if language == "generic" %}a test gap, {% endif %}or a broken rule with no demonstrated runtime consequence.

{% if language != "generic" %}
  A step reference's severity rules refine these for its area, and win where they are more specific.
{% endif %}
- **Fix**: a short, concrete correction. {{ fix_limits }}
- **Source**: `{{ language }}-review` and the model that ran it, or `unknown`.

## Verdict

End the report with `APPROVE` or `REQUEST_CHANGES` and a summary of one to three sentences.

- `REQUEST_CHANGES` when any finding is critical or major, including a finding noticed outside the areas in scope.
- `APPROVE` otherwise. The summary then names any limit or area not reviewed, so an approval is never read as wider than the review was.

The verdict is a recommendation in the report. The skill never submits an approving or blocking review on GitHub. To publish findings, the user runs `review-post`, which posts a comment review only. To fix them, the user runs `review-fix`.
