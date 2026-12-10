#!/usr/bin/env python3
"""Render the generated guides from templates/skills/ into plugins/company-skills/skills/.

Usage:
    python3 scripts/build_guides.py          # render every template and write its guide
    python3 scripts/build_guides.py --check  # write nothing; fail on a missing, stale, or orphaned guide

Each Markdown file under templates/skills/ is an entry point. It renders to the same path under
plugins/company-skills/skills/, headed by an HTML comment that names the template. Shared text lives in
templates/includes/, and a template pulls it in with {% include "includes/<name>.md" %} on a line of its own.

Every template renders before any guide is written, so a render failure leaves every guide as it was. A guide whose
comment names a template that no longer renders to it is orphaned: both modes name it and exit 1, and the author
deletes it or removes its comment to keep it as a hand-written guide.

Needs Jinja2, at the version .github/workflows/validate.yml installs. Exits 0 when every guide is fresh or written,
1 on a render failure or a missing, stale, or orphaned guide, and 2 on a usage error.
"""

import argparse
from pathlib import Path
import sys
import traceback

try:
    import jinja2
except ImportError:
    sys.exit("build_guides.py needs Jinja2: python3 -m pip install jinja2==3.1.6")


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
ENTRIES = TEMPLATES / "skills"
SKILLS = ROOT / "plugins/company-skills/skills"


SOURCE_PREFIX = "<!-- Generated from "
SOURCE_SUFFIX = " by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->"
BUILD = "python3 scripts/build_guides.py"


class RenderError(Exception):
    """A template failed to render. The message names the file, and the line when Jinja2 gives one."""


def source_comment(template):
    return f"{SOURCE_PREFIX}{template}{SOURCE_SUFFIX}\n\n"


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
        source, filename, uptodate = super().get_source(environment, template)
        if template.startswith("includes/") and not source.endswith(("\n", "\r")):
            source += "\n"
        return source, filename, uptodate


def render(environment, name):
    """Render the template at templates/<name>, with its source comment, or raise RenderError."""
    template = f"templates/{name}"
    try:
        return source_comment(template) + environment.get_template(name).render()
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
    """Return {guide: template it names} for each guide starting with the generator's source comment."""
    guides = {}
    for path in markdown_files(SKILLS):
        with path.open("rb") as handle:
            first_line = handle.readline().decode("utf-8", "replace").rstrip("\r\n")
        if first_line.startswith(SOURCE_PREFIX) and first_line.endswith(SOURCE_SUFFIX):
            guides[path] = first_line.removeprefix(SOURCE_PREFIX).removesuffix(SOURCE_SUFFIX)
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
        "Delete the guide, or remove its first line to keep it as a hand-written guide."
        for guide, template in generated_guides().items()
        if guide not in rendered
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
