# Behavior cases

## Should activate

- A Claude routine explicitly invokes `company-skills:stacking-pull-requests` to sync a stack.
- A Codex user selects `$stacking-pull-requests` with branches in bottom-first order.

## Should not activate

- “Stack these three branches.” Select authoring-pull-requests directly.

## Expected behavior

- Run the installed authoring-pull-requests stack procedure with the supplied inputs. Resolve references from the target skill. Report the deprecation.
- With no branches, change or existing stack to operate on, report the missing input and stop.
- A run with nobody present follows the same stack procedure and reports its result without waiting.
