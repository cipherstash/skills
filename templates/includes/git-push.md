{{ prefix | default('') }}From the worktree, push with `git push {% if set_upstream | default(false) %}-u {% endif %}{{ remote }} HEAD:refs/heads/{{ branch }}`.
{% with observed='the SHA from `git ls-remote ' ~ remote ~ ' refs/heads/' ~ branch ~ '`', expected='the local `HEAD`', mismatch='Report publication only on a match. On refusal or an unverified tip, preserve the local commits and report the error and observed tip.', prefix=' ' * (prefix | default('') | length) %}
{% include "includes/verify-head.md" %}
{% endwith %}
