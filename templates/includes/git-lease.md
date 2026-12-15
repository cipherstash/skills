{% if operation == "record" %}
{{ prefix | default('') }}Before the first edit or rewrite, record the remote tips with `python3 "{{ scripts }}/guard_push.py" record {{ arguments }}`. Keep these original leases through publication.
{% else %}
{{ prefix | default('') }}Publish with `python3 "{{ scripts }}/guard_push.py" {{ operation }} {{ arguments }}`. Use the verified tips it returns. On refusal, stop and compare the recorded and current remote tips.
{% endif %}
