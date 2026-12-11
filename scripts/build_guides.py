#!/usr/bin/env python3
"""Render the generated guides from templates/skills/ into plugins/company-skills/skills/.

Usage:
    python3 scripts/build_guides.py          # render every template and write its guide
    python3 scripts/build_guides.py --check  # write nothing; fail on a missing, stale, or orphaned guide

Each Markdown file under templates/skills/ is an entry point. It renders to the same path under
plugins/company-skills/skills/, headed by an HTML comment that names the template, or, when the rendered text starts
with YAML frontmatter, with that comment as the first line after the frontmatter. Shared text lives in
templates/includes/, and a template pulls it in with {% include "includes/<name>.md" %} on a line of its own.

Every template renders before any guide is written, so a render failure leaves every guide as it was. A guide whose
comment names a template that no longer renders to it is orphaned: both modes name it and exit 1, and the author
deletes it or removes its comment to keep it as a hand-written guide. A file without the comment at a template's
rendered path is hand-written: both modes name it, exit 1, and write nothing, so a template never replaces it.

Needs Jinja2, at the version .github/workflows/validate.yml installs. Exits 0 when every guide is fresh or written,
1 on a render failure or a missing, stale, or orphaned guide, and 2 on a usage error.
"""

import argparse
from pathlib import Path
import re
import sys
import traceback

try:
    import jinja2
except ImportError:
    sys.exit("build_guides.py needs Jinja2: python3 -m pip install jinja2==3.1.6 markupsafe==3.0.4")


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
ENTRIES = TEMPLATES / "skills"
SKILLS = ROOT / "plugins/company-skills/skills"


SOURCE_PREFIX = "<!-- Generated from "
SOURCE_SUFFIX = (
    " in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->"
)
BUILD = "python3 scripts/build_guides.py"


class RenderError(Exception):
    """A template failed to render. The message names the file, and the line when Jinja2 gives one."""


# A frontmatter delimiter, as scripts/validate.py reads one: three dashes at the start of the line.
DELIMITER_RE = re.compile(r"---[ \t]*\r?")


def frontmatter_end(lines):
    """Return the index of the line after the frontmatter that opens lines, or 0 when they open with none."""
    if not lines or not DELIMITER_RE.fullmatch(lines[0]):
        return 0
    for index, line in enumerate(lines[1:], 1):
        if DELIMITER_RE.fullmatch(line):
            return index + 1
    return 0


def with_source_comment(template, text):
    """Return text headed by the source comment, placed after any frontmatter so the frontmatter stays first."""
    comment = f"{SOURCE_PREFIX}{template}{SOURCE_SUFFIX}\n"
    lines = text.split("\n")
    end = frontmatter_end(lines)
    if not end:
        return comment + "\n" + text
    return "\n".join(lines[:end]) + "\n\n" + comment + "\n".join(lines[end:])


def comment_line(text):
    """Return the line where with_source_comment puts the source comment: the first, or the first after frontmatter."""
    lines = text.split("\n")
    end = frontmatter_end(lines)
    if end:
        end += 1
    return lines[end].rstrip("\r") if end < len(lines) else ""


def display(path):
    """Return path relative to the checkout root, with forward slashes, for diagnostics."""
    try:
        return Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def failing_template(error, default):
    """Return (template, line) of the innermost template frame in error's traceback, or (default, None).

    Jinja2 rewrites a render error's traceback so each template's frame carries the template's file and line.
    """
    templates = TEMPLATES.resolve()
    found = (default, None)
    for frame in traceback.extract_tb(error.__traceback__):
        path = Path(frame.filename)
        if path.is_absolute() and path.resolve().is_relative_to(templates):
            found = (display(path), frame.lineno)
    return found


class TemplateLoader(jinja2.FileSystemLoader):
    """Load templates from TEMPLATES, ending every include's text with a newline.

    trim_blocks drops the newline after an {% include %} tag, so the include's own final newline is what ends its
    last line. Without one, that line would run into the template's next line.
    """

    def get_source(self, environment, template):
        try:
            source, filename, uptodate = super().get_source(environment, template)
        except jinja2.TemplateNotFound:
            raise
        except (OSError, UnicodeError) as error:
            raise jinja2.TemplateError(f"cannot read templates/{template}: {error}") from None
        if template.startswith("includes/") and not source.endswith(("\n", "\r")):
            source += "\n"
        return source, filename, uptodate


def render(environment, name):
    """Render the template at templates/<name>, with its source comment, or raise RenderError."""
    template = f"templates/{name}"
    try:
        return with_source_comment(template, environment.get_template(name).render())
    except jinja2.TemplateSyntaxError as error:
        where = display(error.filename) if error.filename else template
        raise RenderError(f"{where}:{error.lineno}: {error.message}") from None
    except jinja2.TemplateNotFound as error:
        consumer, _ = failing_template(error, template)
        raise RenderError(f"{consumer}: missing include {error.name}") from None
    except jinja2.TemplateError as error:
        consumer, line = failing_template(error, template)
        where = f"{consumer}:{line}" if line else consumer
        raise RenderError(f"{where}: {error}") from None


def markdown_files(root):
    """Return the Markdown files the build and orphan check can discover."""
    return sorted(path for path in root.rglob("*.md") if path.is_file())


def generated_guides():
    """Return {guide: template it names} for each guide carrying the generator's source comment where it puts one."""
    guides = {}
    for path in markdown_files(SKILLS):
        line = comment_line(path.read_bytes().decode("utf-8", "replace"))
        if line.startswith(SOURCE_PREFIX) and line.endswith(SOURCE_SUFFIX):
            guides[path] = line.removeprefix(SOURCE_PREFIX).removesuffix(SOURCE_SUFFIX)
    return guides


def render_all():
    """Return ({guide path: text}, [error]) for every entry point under ENTRIES."""
    environment = jinja2.Environment(
        loader=TemplateLoader(TEMPLATES),
        keep_trailing_newline=True,
        trim_blocks=True,
        undefined=jinja2.StrictUndefined,
    )
    rendered = {}
    errors = []
    for path in markdown_files(ENTRIES):
        try:
            rendered[SKILLS / path.relative_to(ENTRIES)] = render(environment, path.relative_to(TEMPLATES).as_posix())
        except RenderError as error:
            errors.append(str(error))
    return rendered, errors


def orphans(rendered):
    """Return a problem line for each generated guide that no template renders to."""
    return [
        f"orphaned: {display(guide)} names {template}, which does not render to it. "
        "Delete the guide, or remove its source comment to keep it as a hand-written guide."
        for guide, template in generated_guides().items()
        if guide not in rendered
    ]


def hand_written(rendered):
    """Return a problem line for each file at a rendered path that has no source comment.

    Any comment that starts as the generator's does counts, so a build can rewrite guides made by an earlier wording.
    """
    return [
        f"hand-written: {display(guide)} has no source comment, so the build will not replace it. "
        "Move the template, or delete the guide to generate it."
        for guide in rendered
        if guide.is_file() and not comment_line(guide.read_bytes().decode("utf-8", "replace")).startswith(SOURCE_PREFIX)
    ]


def stale(rendered):
    """Return a problem line for each guide that is missing or differs from its rendered text."""
    problems = []
    for guide, text in rendered.items():
        if not guide.is_file():
            problems.append(f"missing: {display(guide)}")
        else:
            expected = text.encode("utf-8")
            actual = guide.read_bytes()
            # Git can check out an LF file with CRLF endings. Build still writes LF.
            if actual != expected and actual != expected.replace(b"\n", b"\r\n"):
                problems.append(f"stale: {display(guide)}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render the generated guides from templates/skills/.")
    parser.add_argument("--check", action="store_true", help="write nothing; fail on a missing, stale, or orphaned guide")
    args = parser.parse_args(argv)

    # Render every template before writing any guide, so a failure leaves every guide as it was.
    rendered, errors = render_all()
    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        print("No guide was written." if not args.check else "Fix the templates, then run the check again.",
              file=sys.stderr)
        return 1

    overwrites = hand_written(rendered)
    if overwrites:
        for problem in overwrites:
            print(problem, file=sys.stderr)
        print("No guide was written." if not args.check else "Fix the templates, then run the check again.",
              file=sys.stderr)
        return 1

    if args.check:
        problems = stale(rendered) + orphans(rendered)
        for problem in problems:
            print(problem, file=sys.stderr)
        if problems:
            print(f"Run {BUILD} and commit the guides it writes. Retire an orphaned guide by hand.", file=sys.stderr)
            return 1
        print(f"{len(rendered)} generated guides are fresh.")
        return 0

    for guide, text in rendered.items():
        guide.parent.mkdir(parents=True, exist_ok=True)
        guide.write_bytes(text.encode("utf-8"))
    print(f"Wrote {len(rendered)} generated guides.")
    problems = orphans(rendered)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
