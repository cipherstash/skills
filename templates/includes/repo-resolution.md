{% if mode == 'origin' %}
{{ prefix | default('') }}From the target clone, run `python3 "{{ scripts | default('<skill dir>/../using-github/scripts') }}/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.
{% elif mode == 'named' %}
{{ prefix | default('') }}Use the repository named in the request. A URL or `host/owner/repo` supplies its host; a plain `owner/repo` uses the requested host, defaulting to `github.com`.
{% else %}
{{ prefix | default('') }}A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.
{% endif %}
