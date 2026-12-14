Use authenticated `gh api` over REST. On access refusal or a denied action, stop. Run each GitHub write as one plain command with the literal target repository and host. Write the body to `<run directory>/body.md` and the title to `<run directory>/title.txt` without a trailing newline in the title. Use absolute paths in the commands.

Create a private run directory under `.scratch/{{ skill }}/` with `*` in its own `.gitignore`, or use `mktemp -d` outside a working tree. Remove it on every exit.
