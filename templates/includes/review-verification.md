{% if verifier is defined %}
A false positive costs less than missing a finding or staying silent. Refute only with positive evidence. When evidence is incomplete or a preference has no written rule, return `needs-decision` with the question for a person.

For a test gap or convention, use this check instead of every production trigger or trace below, including in the return. Set the failure scenario and trigger to `n/a`. A conditional claim can describe missing protection even when the code works today.

- Cite the exact missing assertion or applicable written rule. Inspect related tests, helpers and code at head. Cite file:line evidence showing what the tests actually assert or where the code breaks the rule. With that evidence the claim is confirmed{% if verifier == "audit" %} (return `unresolved`){% else %} (`confirmed`){% endif %}.
- Refute with a citation showing that another test already asserts the case, the code complies or the rule does not apply.{% if verifier == "audit" %} If later work closed a real gap, return `addressed` with that evidence instead. Keep a posted `needs-decision` question in that state for a person, even from a trusted reviewer, until a trusted person answers on its thread after it was posted. Then verify an answer asking for a change as the claim, like any claim. After any other answer, such as one saying the code is intended, keep the question `needs-decision`: a person settles it by resolving its thread.{% endif %}

{% else %}
   Group only the entries requiring investigation. With none, start no delegate. If no entry cites a file, put all entries in one group. Otherwise group entries by the first file each cites, pool the smallest groups until at most three remain, then add each entry without a file to the smallest group.

   When the request names an agent limit, have never more than that many delegates active at once. With a limit of 0, or without subagents, start no delegate. Verify each group yourself, in turn, following [references/verify-brief.md](references/verify-brief.md) exactly as a delegate would. With no limit given, run at most three delegates, and start every group's delegate together. Start one delegate per group otherwise, in Claude Code a `general-purpose` agent. With a limit, start the next group's delegate as a slot becomes free. Build each delegate's prompt from that brief: fill its assignment with the PR URL, the head commit, {{ extra_fields }}the tree path, and the group's entries verbatim, and paste the rest of the brief unchanged. A prompt naming ids alone arrives empty. A delegate works its own assignment and starts no agents.

   Check every assigned entry. If an entry is missing, its delegate failed or its verdict lacks required head file:line evidence, retry that entry once. Send it back to a delegate under the same limit or repeat the verification yourself if you verified inline. If the retry still lacks a supported verdict, mark the entry `needs-decision`. A `needs-decision` question needs no citation.

   Before accepting any `refuted` verdict, including your own, reread the cited head lines. Keep the refutation only if they disprove the claim, including a claimed gap or rule violation. Otherwise mark the entry `needs-decision` and state the gap.
{% endif %}
