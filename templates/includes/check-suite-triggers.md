{# The check-suite trigger rules shared by the Go and TypeScript check guides. ADR 0001 records the decision; this file owns the wording. Edit it, then run python3 scripts/build_guides.py and commit every guide it changes. #}
- runs on `pull_request`. A path-filtered trigger counts only alongside a changes job that fails closed;
