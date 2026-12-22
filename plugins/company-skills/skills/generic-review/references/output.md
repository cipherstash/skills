# Output format

Return the report in the conversation or to the PR coordinator. Use the headings below in order for a completed review. If no target resolves, report the missing input and stop.

## Reviewed change

Name the target, full comparison SHAs or supplied patch identity, and reviewed languages. For a local snapshot, give the full comparison base SHA and use `HEAD <full SHA> plus uncommitted changes` as the reviewed state. The user must commit the snapshot before posting. Verify the reviewed content against that commit before giving its SHA to `review-post`. Include the source skill and model when known.

## Coverage and limits

Name the areas reviewed and the files that support them. Give reasons for excluded or inapplicable areas and state any gaps in the available context.

## Findings

Use the [finding contract](../SKILL.md#finding-contract), most severe first. State when there are no findings. Include CI or tool output only as evidence for a finding.

## Verdict

End with `APPROVE` or `REQUEST_CHANGES` and a short summary under the [verdict rules](../SKILL.md#verdict).
