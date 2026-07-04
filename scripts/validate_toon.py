#!/usr/bin/env python3
"""Structural validator for TOON artefacts and templates.

Dev/CI tooling for any ``.toon`` files in a target tree. The way to catch a
malformed table — the failure mode that silently breaks ``decode()`` — is to
read the prose; this script automates the mechanical half of that read.

For every TOON *tabular* header it finds (``name[N<delim?>]{f1,f2,...}:`` with
its rows indented two spaces below), it checks:

  * COUNT  — the declared length ``[N]`` equals the number of data rows.
  * ARITY  — every row has exactly as many cells as the header declares
             fields, using a quote-aware split so a delimiter inside a quoted
             cell (e.g. ``"a|b"`` under a pipe header) does not miscount.
  * DELIM  — the field-brace delimiter matches the bracket delimiter. The spec
             requires the delimiter symbol in BOTH places: ``[N|]{a|b}`` — a
             common authoring slip is ``[N|]{a,b}`` (pipe rows, comma fields),
             which a strict decoder reads as a single field named "a,b".
  * STRAND — no prose is stranded *after* the rows at a deeper indent than the
             header (the slip introduced when a table is lifted out of the
             middle of a ``body: |`` block but its trailing prose is left
             behind, where no decoder can place it).

It also count-checks inline primitive arrays written on one line
(``tags[3]: a,b,c``). List-form arrays, ``body: |`` block scalars, comments,
and ``<placeholder>`` / literal-``[N]`` template slots are intentionally left
alone (a header whose length is the literal letter ``N`` is a fill-in slot, not
a number, so it is skipped — no false positives on templates).

Stdlib only. Exit code 0 = clean, 1 = problems found, 2 = usage error.

Usage:
    python3 scripts/validate_toon.py                       # scan .claude/skills
    python3 scripts/validate_toon.py path/to/file.toon ... # specific files
    python3 scripts/validate_toon.py some/dir --quiet      # only show problems
"""

import argparse
import os
import re
import sys

# A tabular header: optional indent, key, [N] with an optional delimiter symbol,
# {fields}, trailing colon, nothing after it (rows live on the following lines).
_TABULAR_HEADER = re.compile(r"^(\s*)([A-Za-z_]\w*)\[(\d+)([|\t]?)\]\{(.*)\}:\s*$")
# An inline primitive array: key[N] with an optional delimiter, then values on
# the same line after the colon.
_INLINE_ARRAY = re.compile(r"^(\s*)([A-Za-z_]\w*)\[(\d+)([|\t]?)\]:\s+(\S.*)$")


def _delim_char(symbol: str) -> str:
    """Map a header delimiter symbol ('', '|', '\\t') to its actual character."""
    if symbol == "|":
        return "|"
    if symbol == "\t":
        return "\t"
    return ","


def split_cells(text: str, delim: str) -> list:
    """Split a TOON row/field string on ``delim``, honouring double quotes.

    A delimiter inside a double-quoted span is literal; ``\\"`` is an escaped
    quote within a span. Mirrors how a TOON decoder tokenises a tabular row,
    so cells like ``"a|b"`` count as one cell under a pipe delimiter.
    """
    cells = []
    current = []
    in_quotes = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and in_quotes and i + 1 < len(text):
            current.append(text[i : i + 2])
            i += 2
            continue
        if ch == '"':
            in_quotes = not in_quotes
            current.append(ch)
            i += 1
            continue
        if ch == delim and not in_quotes:
            cells.append("".join(current))
            current = []
            i += 1
            continue
        current.append(ch)
        i += 1
    cells.append("".join(current))
    return cells


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def check_file(path: str) -> list:
    """Return a list of problem strings for one TOON file (empty == clean)."""
    problems = []
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
    except OSError as exc:  # unreadable file — report, don't crash the run
        return [f"{path}: cannot read ({exc})"]

    for idx, line in enumerate(lines):
        inline = _INLINE_ARRAY.match(line)
        if inline:
            n = int(inline.group(3))
            delim = _delim_char(inline.group(4))
            count = len(split_cells(inline.group(5), delim))
            if count != n:
                problems.append(
                    f"{path}:{idx + 1} {inline.group(2)} — COUNT: header [{n}] "
                    f"but {count} inline value(s)"
                )
            continue

        header = _TABULAR_HEADER.match(line)
        if not header:
            continue

        indent = len(header.group(1))
        name = header.group(2)
        n = int(header.group(3))
        delim = _delim_char(header.group(4))
        fields = split_cells(header.group(5), delim)
        nfields = len(fields)
        row_indent = indent + 2

        # Field-brace delimiter sanity: a pipe/tab header whose braces split to
        # one field but contain a comma is almost certainly the wrong delimiter.
        if header.group(4) in ("|", "\t") and nfields == 1 and "," in header.group(5):
            problems.append(
                f"{path}:{idx + 1} {name} — DELIM: header is [{n}{header.group(4)!r}] "
                f"(pipe/tab) but the {{fields}} use commas — they must use the same "
                f"delimiter, e.g. {{{header.group(5).replace(',', header.group(4) or ',')}}}"
            )

        # Collect the contiguous data rows directly below, at row_indent.
        rows = []
        j = idx + 1
        while j < len(lines):
            row = lines[j]
            if row.strip() == "":
                break
            if _indent_of(row) == row_indent:
                rows.append((j + 1, row[row_indent:]))
                j += 1
            else:
                break

        if len(rows) != n:
            problems.append(
                f"{path}:{idx + 1} {name} — COUNT: header [{n}] but {len(rows)} row(s)"
            )
        for row_no, body in rows:
            cells = len(split_cells(body, delim))
            if cells != nfields:
                problems.append(
                    f"{path}:{row_no} {name} — ARITY: {cells} cell(s), "
                    f"expected {nfields}"
                )

        # Stranded prose: the next non-blank line after the rows is indented
        # deeper than the header (so it is neither a sibling key nor a dedent to
        # the parent) — it cannot be parsed as part of this object.
        k = j
        while k < len(lines) and lines[k].strip() == "":
            k += 1
        if k < len(lines) and _indent_of(lines[k]) > indent:
            problems.append(
                f"{path}:{idx + 1} {name} — STRANDED prose after rows at "
                f"line {k + 1}: {lines[k].strip()[:70]!r}"
            )

    return problems


def collect_paths(args_paths: list) -> list:
    """Resolve CLI paths (files or dirs) to a sorted list of .toon files."""
    if not args_paths:
        args_paths = [".claude/skills"]
    found = []
    for p in args_paths:
        if os.path.isdir(p):
            for root, _dirs, names in os.walk(p):
                for name in names:
                    if name.endswith(".toon"):
                        found.append(os.path.join(root, name))
        elif os.path.isfile(p):
            found.append(p)
        else:
            print(f"warning: no such file or directory: {p}", file=sys.stderr)
    return sorted(set(found))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Structurally validate TOON tabular arrays in .toon files."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Files or directories to scan (default: .claude/skills).",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Only print problems and the summary line.",
    )
    args = parser.parse_args(argv)

    paths = collect_paths(args.paths)
    if not paths:
        print("error: no .toon files found", file=sys.stderr)
        return 2

    total_problems = 0
    for path in paths:
        problems = check_file(path)
        total_problems += len(problems)
        if problems:
            for problem in problems:
                print(f"[BAD] {problem}")
        elif not args.quiet:
            print(f"[OK ] {path}")

    print(
        f"\n=== {len(paths)} file(s) scanned, {total_problems} problem(s) found ==="
    )
    return 1 if total_problems else 0


if __name__ == "__main__":
    sys.exit(main())
