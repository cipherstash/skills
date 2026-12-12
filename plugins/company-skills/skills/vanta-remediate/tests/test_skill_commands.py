"""Tests for the gh commands SKILL.md tells an agent to run.

Run: python3 -m unittest discover -s tests -p 'test_skill_commands.py' (from the skill directory)."""

import re
import shlex
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"
CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
SEPARATORS = {"|", "||", "&&", ";"}
OUTPUT_FILTERS = {"--jq", "-q", "--template", "-t"}


def gh_api_commands(markdown: str) -> list[list[str]]:
    """The tokens of each `gh api` command in the Markdown's code spans and fenced blocks."""
    commands = []
    for _, code in CODE.findall(markdown):
        if "gh api" not in code:
            continue
        lexer = shlex.shlex(code, posix=True, punctuation_chars=True)
        lexer.commenters = ""
        tokens = list(lexer)
        command = None
        for i, token in enumerate(tokens):
            if tokens[i:i + 2] == ["gh", "api"]:
                command = []
                commands.append(command)
            elif token in SEPARATORS:
                command = None
            if command is not None:
                command.append(token)
    return commands


def flags(command: list[str]) -> set[str]:
    return {token.split("=", 1)[0] for token in command if token.startswith("-")}


class GhApiCommands(unittest.TestCase):
    def setUp(self):
        self.commands = gh_api_commands(SKILL.read_text(encoding="utf-8"))

    def test_no_command_combines_slurp_with_an_output_filter(self):
        """gh exits 1 on `--slurp` with `--jq` or `--template`, before it sends a request."""
        for command in self.commands:
            with self.subTest(command=" ".join(command)):
                if "--slurp" in flags(command):
                    self.assertEqual(flags(command) & OUTPUT_FILTERS, set(),
                                     "gh refuses --slurp with --jq or --template")

    def test_pull_request_lookups_read_every_page(self):
        for state in ("state=open", "state=all"):
            with self.subTest(state=state):
                lookups = [c for c in self.commands if any(state in token for token in c)]
                self.assertTrue(lookups, f"no gh api lookup with {state}")
                for command in lookups:
                    self.assertIn("--paginate", flags(command))


if __name__ == "__main__":
    unittest.main()
