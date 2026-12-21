{{ lead }} {{ login_step }} with `gh api user --hostname <host> --jq .login`. Save `gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --hostname <host>` to a scratch file, and run `python3 <skill dir>/../using-github/scripts/find_attestation.py --reviewed <{{ head }}> --login <login> < <reviews file>`. {% if coverage %}{{ coverage }} {% endif %}{{ lookup_failure }}
{{ indent }}When it prints `found: true`, {{ reuse }} Then save `gh api --paginate repos/<owner>/<repo>/pulls/<number>/comments --hostname <host>` to another scratch file, and run the script again with `--comments <comments file>` added. When reading the comments or that run fails, {{ comments_failure }}
{{ indent }}{{ status }}
{{ indent }}{{ missing }}
