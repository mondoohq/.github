#!/usr/bin/env python3
"""Find and check the ADRs in docs/adr/ and docs/adr/archived/.

  python3 scripts/adr.py find src/api              # ADRs that govern or are cited by a path
  python3 scripts/adr.py find webhook ticket       # ADRs that mention all words
  python3 scripts/adr.py check                     # validate the ADR files

Every run reads the files again. There is no cache and no committed index on
purpose: a committed index would conflict in every open pull request that adds an
ADR. Python 3.9+, standard library only.

The script is the same in every project. What differs is docs/adr/format-since: it
holds the first ADR id (YYYYMMDDHHMM) that has to follow the format. Without the
file, every ADR with such an id has to.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ADR_DIR = "docs/adr"
ARCHIVE_DIR = "docs/adr/archived"

# The format rules apply only to ids from the minute in this file on. ADRs started
# earlier keep the header they have, so that open pull requests do not go red.
FORMAT_SINCE_FILE = "docs/adr/format-since"
# Files in docs/adr/ that are not ADRs.
NOT_ADRS = ("README.md", "adr-template.md")

STATUSES = ("proposed", "accepted", "rejected", "superseded")
IMPLEMENTATIONS = ("none", "partial", "done")
REQUIRED = ("status", "implementation", "created", "summary", "paths")
LIST_KEYS = ("paths", "supersedes", "superseded_by")
REQUIRED_SECTIONS = (
    "Rules in force",
    "Security implications",
    "Performance implications",
    "Alternatives considered",
)
MAX_SUMMARY = 300
MAX_WORDS = 3000
DEFAULT_LIMIT = 20

ID_RE = re.compile(r"ADR-(?:\d{12}|\d{3,4})")
NAME_RE = re.compile(r"(?:ADR-\d{12}|\d{3,4}|draft)-.+\.md")
# Statuses of older ADRs that mean the decision holds.
MEANS_ACCEPTED = ("implemented", "partially-implemented", "partially", "approved", "shipped")
STATUS_BULLET_RE = re.compile(r"^(?:[-*>] +)?(?:\*\*)?Status(?:\*\*)? *[:.](?:\*\*)? *(.*)$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n\s*\n).)+?)(?<!`)\1(?!`)", re.S)
LINK_RE = re.compile(
    r"\]\(\s*(<[^<>\n]*>|(?:[^()\s]|\([^()\s]*\))+)(?:\s+(?:\"[^\"\n]*\"|'[^'\n]*'))?\s*\)"
)
# A reference definition: only an optional title may follow the target.
LINK_DEF_RE = re.compile(
    r"^ {0,3}\[[^\]^\n][^\]\n]*\]:[ \t]*(<[^<>\n]*>|\S+)"
    r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*$",
    re.M,
)


# ---------------------------------------------------------------- parsing


def _scalar(text):
    """One YAML scalar: plain, 'single' or "double" quoted."""
    text = text.strip()
    if text[:1] == '"':
        m = re.match(r'"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$', text)
        if not m:
            raise ValueError("bad double-quoted value")
        escapes = {"n": "\n", "t": "\t"}
        return re.sub(r"\\(.)", lambda e: escapes.get(e[1], e[1]), m[1])
    if text[:1] == "'":
        m = re.match(r"'((?:[^']|'')*)'\s*(?:#.*)?$", text)
        if not m:
            raise ValueError("bad single-quoted value")
        return m[1].replace("''", "'")
    return re.sub(r"(^|\s+)#.*$", "", text).strip()


def _inline_list(text):
    m = re.match(r"\[(.*)\]\s*(?:#.*)?$", text)
    if not m:
        raise ValueError("bad inline list")
    items = re.findall(r"""\s*("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^,]+)\s*(?:,|$)""", m[1])
    return [_scalar(i) for i in items if i.strip()]


def parse_frontmatter(text):
    """Returns (fields, body, errors). fields is None without frontmatter."""
    lines = text.lstrip("\ufeff").split("\n")
    if not lines or lines[0].rstrip() != "---":
        return None, text, []
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
    if end is None:
        return None, text, ["frontmatter has no closing ---"]
    fields, errors, key = {}, [], None
    for line in lines[1:end]:
        line = line.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        item = re.match(r"\s*-(?:\s+(.*))?$", line)
        pair = re.match(r"([A-Za-z_][\w-]*):(?:\s+(.*))?$", line)
        try:
            if item and key and isinstance(fields[key], list):
                fields[key].append(_scalar(item[1] or ""))
            elif key and line[0] in " \t" and isinstance(fields[key], str):
                fields[key] = f"{fields[key]} {_scalar(line)}".strip()
            elif pair:
                key, value = pair[1], (pair[2] or "").strip()
                if key in fields:
                    errors.append(f"frontmatter key {key} appears twice")
                if not value or value.startswith("#"):
                    fields[key] = []
                elif value.startswith("["):
                    fields[key] = _inline_list(value)
                elif value[0] in "|>":
                    fields[key] = ""
                    errors.append(f"{key}: multi-line values are not supported")
                else:
                    fields[key] = _scalar(value)
            else:
                errors.append(f"cannot read frontmatter line: {line.strip()}")
        except ValueError as err:
            errors.append(f"{key}: {err}")
    return fields, "\n".join(lines[end + 1 :]), errors


def outside_fences(text):
    """The text with fenced code blocks blanked out."""
    out, fence = [], None
    for line in text.split("\n"):
        m = FENCE_RE.match(line)
        if fence:
            if m and m[1].startswith(fence) and not m[2].strip():
                fence = None
            out.append("")
        elif m and not (m[1][0] == "`" and "`" in m[2]):
            fence = m[1]
            out.append("")
        else:
            out.append(line)
    return "\n".join(out)


class ADR:
    def __init__(self, root, path, since=""):
        self.since = since
        self.path = path.relative_to(root).as_posix()
        self.name = path.name
        self.archived = path.parent.name == "archived"
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        fields, self.body, self.parse_errors = parse_frontmatter(text)
        self.has_frontmatter = fields is not None
        self.fields = fields or {}
        self.prose = outside_fences(self.body)

        m = re.match(r"ADR-(\d{12})-", self.name) or re.match(r"(\d{3,4})-", self.name)
        self.number = m[1] if m else ""
        self.id = "ADR-" + self.number if m else ""

        heading = re.search(r"^# +(.+)$", self.prose, re.M)
        title = heading[1].strip() if heading else path.stem
        self.title = re.sub(r"^(?:(?:ADR|RFC)[- ]?\d*\s*[:.—–-]|\d+\.)\s*", "", title)

        # Only the part above the first section is the header.
        top = re.split(r"^## ", self.prose, maxsplit=1, flags=re.M)[0]
        self.bullets = [b[1] for b in map(STATUS_BULLET_RE.match, top.split("\n")) if b]
        raw = self.text("status")
        if not raw and self.bullets:
            raw = self.bullets[0]
        word = re.match(r"[\s*_~]*([A-Za-z][A-Za-z-]*)", raw)
        self.status = word[1].lower() if word else ""
        if self.status in MEANS_ACCEPTED or re.match(r"\W*(partially superseded|superseded in part)", raw, re.I):
            self.status = "accepted"

    def text(self, key):
        value = self.fields.get(key, "")
        return value if isinstance(value, str) else ""

    def items(self, key):
        value = self.fields.get(key, [])
        if isinstance(value, str):
            return [value] if value else []
        return value

    @property
    def strict(self):
        """True when the format rules apply."""
        return len(self.number) == 12 and self.number >= self.since

    @property
    def new_header(self):
        return self.strict or ("summary" in self.fields and "implementation" in self.fields)


def format_since(root):
    """The first id that has to follow the format; "" means all of them."""
    try:
        since = (root / FORMAT_SINCE_FILE).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""
    if not re.fullmatch(r"\d{12}", since):
        sys.exit(f"{FORMAT_SINCE_FILE}: expected YYYYMMDDHHMM, got {since!r}")
    return since


def load(root):
    since = format_since(root)
    files = []
    for directory in (ADR_DIR, ARCHIVE_DIR):
        files += sorted((root / directory).glob("*.md"))
    return [ADR(root, f, since) for f in files if f.is_file() and f.name not in NOT_ADRS]


# ---------------------------------------------------------------- find


def repo_path(root, arg):
    """arg as a repo-relative path, or None if it is not an existing one."""
    for base in (root, Path.cwd()):
        candidate = Path(os.path.normpath(base / arg))
        if candidate.exists():
            try:
                return candidate.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                continue
    return None


def citations(root, paths):
    """How often the tracked files under paths cite each ADR id."""
    # No \b in the pattern: git grep -E on macOS then matches nothing. The
    # greedy [0-9]+ and the fullmatch below keep ADR-123 out of ADR-12345.
    cmd = ["git", "-C", str(root), "grep", "-I", "-ohE", "ADR-[0-9]+|docs/adr/(archived/)?[0-9]+-", "--"]
    cmd += [f":(literal){p}" for p in paths]
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if res.returncode > 1:
        print(f"warning: git grep failed, no citation counts: {res.stderr.strip()}", file=sys.stderr)
        return {}
    counts = {}
    for cited in res.stdout.split():
        cited = re.sub(r"^docs/adr/(?:archived/)?(\d+)-$", r"ADR-\1", cited)
        if ID_RE.fullmatch(cited):
            counts[cited] = counts.get(cited, 0) + 1
    return counts


def overlaps(entry, path):
    """True when entry is equal to, above or below path."""
    entry = os.path.normpath(entry.strip()).replace(os.sep, "/") if entry.strip() else ""
    if not entry:
        return False
    if "." in (entry, path):
        return True
    return entry == path or entry.startswith(path + "/") or path.startswith(entry + "/")


def has_words(adr, words):
    haystack = " ".join((adr.id, adr.title, adr.name, adr.text("summary"))).lower()
    return all(w.lower() in haystack for w in words)


def find(root, args, limit, archived):
    adrs = load(root)
    paths, words = [], []
    for arg in args:
        path = repo_path(root, arg)
        if path is None:
            if "/" in arg:
                print(f"no such path: {arg}")
                return 1
            words.append(arg)
        else:
            paths.append(path)

    cites = citations(root, paths) if paths else {}
    shared = {}
    for adr in adrs:
        shared[adr.id] = shared.get(adr.id, 0) + 1

    hits = []  # (governs, citation count, adr)
    for adr in adrs:
        governs = any(overlaps(e, p) for e in adr.items("paths") for p in paths)
        count = cites.get(adr.id, 0)
        if paths and not (governs or count):
            continue
        if has_words(adr, words):
            hits.append((governs, count, adr))

    # Governing ADRs first, then by citations, then newest first.
    hits.sort(key=lambda h: (len(h[2].number), h[2].number, h[2].name), reverse=True)
    hits.sort(key=lambda h: (not h[0], -h[1]))

    hidden = 0
    if not archived:
        hidden = sum(1 for h in hits if h[2].archived)
        hits = [h for h in hits if not h[2].archived]

    unsure = False
    for governs, count, adr in hits[:limit]:
        status = adr.status or "no-status"
        if status in ("proposed", "draft") and not adr.new_header:
            status += "?"
            unsure = True
        parts = [adr.id or "(no id)", status]
        if adr.text("implementation"):
            parts.append("impl=" + adr.text("implementation"))
        parts.append(adr.path)
        line = " ".join(parts) + " - " + " ".join((adr.text("summary") or adr.title).split())
        if paths:
            line += f" [cited {count}x{', governs' if governs else ''}]"
        if count and shared[adr.id] > 1:
            line += " [ambiguous id]"
        print(line)

    if not hits:
        print("no matching ADR")
    if len(hits) > limit:
        print(f"{len(hits) - limit} more left out, use --limit N")
    if hidden:
        print(f"{hidden} archived ADR(s) left out, use --archived")
    if unsure:
        print("? = old-style status, often outdated: check in the code whether it is built")
    return 0 if hits else 1


# ---------------------------------------------------------------- check


def links(adr):
    """Targets of the Markdown links outside code."""
    text = CODE_SPAN_RE.sub("", adr.prose)
    for target in LINK_RE.findall(text) + LINK_DEF_RE.findall(text):
        yield target.strip("<>")


def check_links(root, adr, names):
    adr_dir = os.path.normpath(root / ADR_DIR)
    for target in links(adr):
        if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|//|#", target):
            continue
        path = unquote(re.split(r"[#?]", target)[0])
        # Prose such as handlers[name](ctx) parses as a link too.
        if not path.endswith(".md"):
            continue
        base = root if path.startswith("/") else (root / adr.path).parent
        full = os.path.normpath(os.path.join(base, path.lstrip("/")))
        name = os.path.basename(full)
        # Links that leave docs/adr count only if they clearly mean an ADR.
        means_adr = full.startswith(adr_dir + os.sep) or name in names
        means_adr = means_adr or re.match(r"ADR-\d{12}-.*\.md$", name)
        if means_adr and not os.path.exists(full):
            yield f"broken link: {target} (cite an ADR that is not merged by its id, without a link)"


def is_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def check_format(root, adr, ids, archived_ids):
    """The rules for ADRs from the id in FORMAT_SINCE_FILE on."""
    yield from adr.parse_errors
    if not adr.has_frontmatter:
        yield "no frontmatter"
    for key in REQUIRED:
        if key not in adr.fields:
            yield f"missing field: {key}"

    status = adr.fields.get("status")
    if status is not None and status not in STATUSES:
        yield f"unknown status {status!r}, use one of: {', '.join(STATUSES)}"
    implementation = adr.fields.get("implementation")
    if implementation is not None and implementation not in IMPLEMENTATIONS:
        yield f"unknown implementation {implementation!r}, use one of: {', '.join(IMPLEMENTATIONS)}"
    for key in ("created", "updated"):
        if key in adr.fields and not is_date(adr.fields[key]):
            yield f"{key} is not a real YYYY-MM-DD date: {adr.fields[key]!r}"
    if "summary" in adr.fields:
        summary = adr.text("summary").strip()
        if not summary:
            yield "summary is empty"
        elif len(summary) > MAX_SUMMARY:
            yield f"summary has {len(summary)} characters, the limit is {MAX_SUMMARY}"

    for key in LIST_KEYS:
        if key in adr.fields and not isinstance(adr.fields[key], list):
            yield f"{key} must be a list"
    for entry in adr.items("paths"):
        if not entry or os.path.isabs(entry) or os.path.normpath(entry).split(os.sep)[0] == "..":
            yield f"paths entry is not repo-relative: {entry!r}"
    for key in ("supersedes", "superseded_by"):
        for ref in adr.items(key):
            if ref not in ids:
                yield f"{key} names an unknown ADR id: {ref}"
    if adr.status == "accepted":
        for ref in adr.items("supersedes"):
            if ref in ids and ref not in archived_ids:
                yield f"supersedes {ref}: move that ADR to {ARCHIVE_DIR}/"

    if adr.bullets:
        yield "remove the Status bullet from the body, the frontmatter holds the status"
    prose = re.sub(r"<!--.*?-->", "", adr.prose, flags=re.S)
    sections = [s.strip() for s in re.findall(r"^## +(.*?)(?: +#+)? *$", prose, re.M)]
    for section in REQUIRED_SECTIONS:
        if section not in sections:
            yield f"missing section: ## {section}"
    if "Rules in force" in sections and sections[0] != "Rules in force":
        yield "## Rules in force must come before every other ## section"


def missing_paths(root, adr):
    """Governed paths that are gone.

    Only a warning: the PR that deletes a directory does not run this check, so
    an error would fail the next PR that changes any ADR.
    """
    if adr.archived or adr.text("implementation") == "none":
        return []
    return [p for p in adr.items("paths") if p and not (root / p).exists()]


def run_checks(root):
    """Returns (errors, warnings, number of ADRs); entries are (path, message)."""
    adrs = load(root)
    errors, warnings = [], []
    ids = {a.id for a in adrs if a.id}
    archived_ids = {a.id for a in adrs if a.archived}
    names = {a.name for a in adrs}
    seen = {}
    for adr in adrs:
        found = []
        if adr.archived and adr.status != "superseded":
            found.append("is in archived/ but its status is not superseded")
        if adr.archived and not (adr.items("superseded_by") or adr.text("archived_reason").strip()):
            found.append("an archived ADR needs superseded_by or archived_reason in its header")
        if not NAME_RE.fullmatch(adr.name):
            found.append("name the file ADR-YYYYMMDDHHMM-short-title.md")
        if not adr.archived and adr.status == "superseded":
            found.append(f"status is superseded: move the file to {ARCHIVE_DIR}/")
        if len(adr.number) == 12:
            if adr.id in seen:
                found.append(f"{adr.id} is also the id of {seen[adr.id]}: move the newer one forward a minute")
            seen.setdefault(adr.id, adr.path)
        found += check_links(root, adr, names)
        if adr.strict:
            found += check_format(root, adr, ids, archived_ids)
        if adr.strict or (adr.new_header and adr.has_frontmatter):
            for path in missing_paths(root, adr):
                warnings.append((adr.path, f"paths entry does not exist: {path}"))
            words = len(adr.body.split())
            if words > MAX_WORDS:
                warnings.append((adr.path, f"{words} words, aim for at most {MAX_WORDS}"))
        errors += [(adr.path, message) for message in dict.fromkeys(found)]
    return errors, warnings, len(adrs)


def annotation(level, path, message):
    """A GitHub Actions workflow command."""

    def data(s):
        return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    prop = data(path).replace(":", "%3A").replace(",", "%2C")
    return f"::{level} file={prop}::{data(message)}"


def check(root):
    errors, warnings, total = run_checks(root)
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for level, entries in (("error", errors), ("warning", warnings)):
        for path, message in entries:
            prefix = "warning: " if level == "warning" else ""
            print(f"{path}: {prefix}{message}")
            if in_actions:
                print(annotation(level, path, message))
    print(f"checked {total} ADRs: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


# ---------------------------------------------------------------- main


def main(argv=None, root=None):
    root = Path(root) if root else Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Find and check ADRs.")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("find", help="list the ADRs for paths or words")
    p.add_argument("terms", nargs="+", metavar="path-or-word")
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    p.add_argument("--archived", action="store_true", help="include archived ADRs")
    commands.add_parser("check", help="validate the ADR files")
    args = parser.parse_args(argv)
    if args.command == "check":
        return check(root)
    return find(root, args.terms, max(args.limit, 0), args.archived)


if __name__ == "__main__":
    sys.exit(main())
