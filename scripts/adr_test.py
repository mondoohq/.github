#!/usr/bin/env python3
"""Tests for adr.py. Run: python3 scripts/adr_test.py"""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adr  # noqa: E402

NEW = "docs/adr/ADR-202701110000-new.md"
OLD = "docs/adr/ADR-202701102359-old.md"
ARCHIVED = "docs/adr/archived/ADR-202701120000-gone.md"

SECTIONS = """
## Rules in force
## Context
## Security implications
## Performance implications
## Alternatives considered
"""


def doc(body=SECTIONS, **overrides):
    """A valid new-format ADR. A field set to None is left out."""
    fields = {
        "status": "accepted",
        "implementation": "done",
        "created": "2027-01-02",
        "summary": "The rule.",
        "paths": "[src]",
    }
    fields.update(overrides)
    head = "".join(f"{k}: {v}\n" for k, v in fields.items() if v is not None)
    return f"---\n{head}---\n# Title\n{body}"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.write("src/a.go", "package a\n")
        self.write(adr.FORMAT_SINCE_FILE, "202701110000\n")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def reset(self):
        for f in self.root.glob("docs/adr/**/*.md"):
            f.unlink()


class ParseTest(unittest.TestCase):
    def test_yaml_subset(self):
        fields, body, errors = adr.parse_frontmatter(
            "---\nstatus: accepted # note\nsummary: \"A \\\"b\\\": c # d\"\n"
            "title: 'it''s'\npaths:\n  - a/b\n  - 'c d'\n# comment\n"
            "supersedes: [ADR-100, \"ADR-101\"]\nsuperseded_by: []\n---\nbody\n"
        )
        self.assertEqual(errors, [])
        self.assertEqual(body, "body\n")
        self.assertEqual(
            fields,
            {
                "status": "accepted",
                "summary": 'A "b": c # d',
                "title": "it's",
                "paths": ["a/b", "c d"],
                "supersedes": ["ADR-100", "ADR-101"],
                "superseded_by": [],
            },
        )

    def test_bad_frontmatter(self):
        for text in ('summary: "open', "summary: >\n  folded", "junk", "a: 1\na: 2"):
            _, _, errors = adr.parse_frontmatter(f"---\n{text}\n---\n")
            self.assertTrue(errors, text)
        self.assertTrue(adr.parse_frontmatter("---\nstatus: x\n")[2])
        self.assertIsNone(adr.parse_frontmatter("# T\n")[0])


class CheckTest(Base):
    def errors(self):
        return [f"{p}: {m}" for p, m in adr.run_checks(self.root)[0]]

    def passes(self, files):
        self.reset()
        for path, text in files.items():
            self.write(path, text)
        self.assertEqual(self.errors(), [])

    def fails(self, files, *wanted):
        self.reset()
        for path, text in files.items():
            self.write(path, text)
        got = "\n".join(self.errors())
        for part in wanted:
            self.assertIn(part, got)

    def test_valid(self):
        self.passes({NEW: doc()})
        self.passes({ARCHIVED: doc(status="superseded", archived_reason="dropped")})

    def test_archived_needs_superseded_status(self):
        self.fails({"docs/adr/archived/001-a.md": "- Status: Accepted\n"}, "not superseded")
        self.fails({"docs/adr/archived/001-a.md": "# no status\n"}, "not superseded")
        self.passes({"docs/adr/archived/001-a.md": "---\nstatus: superseded\nsuperseded_by: [ADR-002]\n---\n"})

    def test_superseded_needs_archive(self):
        for text in (
            "- **Status:** Superseded by ADR-1.\n",
            "- **Status.** **Superseded**\n",
            "---\nstatus: superseded\n---\n",
        ):
            self.fails({"docs/adr/001-a.md": text}, "move the file")
        for text in (
            "- Status: Draft; §2 superseded by ADR-172\n",
            "- **Status:** Accepted, superseded in part by ADR-304\n",
            "---\nstatus: accepted\n---\n- Status: Superseded\n",  # frontmatter wins
            "```\n- Status: Superseded\n```\n",
        ):
            self.passes({"docs/adr/001-a.md": text})

    def test_duplicate_id(self):
        self.fails({NEW: doc(), "docs/adr/ADR-202701110000-b.md": doc()}, "is also the id of")
        self.passes({"docs/adr/001-a.md": "", "docs/adr/001-b.md": ""})

    def test_links(self):
        target = "docs/adr/001-a.md"
        gone = "docs/adr/archived/002-b.md"
        superseded = "---\nstatus: superseded\narchived_reason: x\n---\n"
        self.passes(
            {
                target: "[b](archived/002-b.md#x) [self](<001-a.md> \"t\") [w](https://x/y.md) [h](#h)\n"
                "[ADR-1]: this is a sentence.\n[code](../../nowhere.go)\n`[x](missing.md)`\n```\n[x](missing.md)\n```\n",
                gone: superseded + "[a](../001-a.md)\n[ref]: ../001-a.md\n",
            }
        )
        self.fails({target: "[x](missing.md)\n"}, "broken link: missing.md")
        self.fails({target: "[`x`](archived/009-no.md)\n"}, "broken link")
        self.fails({target: "[ref]: ./missing.md\n"}, "broken link")
        # Wrong directory level in both directions.
        self.fails({target: "", gone: superseded + "[a](001-a.md)\n"}, "broken link: 001-a.md")
        self.fails({target: "[b](../archived/002-b.md)\n", gone: superseded}, "broken link")

    def test_old_ids_are_not_format_checked(self):
        self.passes({OLD: "- Status: Whatever\n", "docs/adr/draft-x.md": "", "docs/adr/001-a.md": ""})
        self.fails({NEW: "- Status: Accepted\n"}, "no frontmatter", "missing field: summary")

    def test_format_since(self):
        self.write(adr.FORMAT_SINCE_FILE, "tomorrow")
        with self.assertRaises(SystemExit):
            adr.run_checks(self.root)
        (self.root / adr.FORMAT_SINCE_FILE).unlink()
        self.fails({OLD: "- Status: Accepted\n"}, "no frontmatter")
        self.passes({"docs/adr/001-a.md": "- Status: Accepted\n"})

    def test_four_digit_ids_and_other_files(self):
        self.passes({"docs/adr/README.md": "", "docs/adr/adr-template.md": "", "docs/adr/0001-a.md": ""})
        self.assertEqual(adr.run_checks(self.root)[2], 1)
        self.passes({"docs/adr/0001-a.md": "", NEW: doc(status="proposed", supersedes="[ADR-0001]")})
        self.fails({"docs/adr/00001-a.md": ""}, "name the file")

    def test_required_fields(self):
        for key in adr.REQUIRED:
            self.fails({NEW: doc(**{key: None})}, f"missing field: {key}")

    def test_values(self):
        for overrides, wanted in (
            ({"status": "draft"}, "unknown status"),
            ({"status": "Accepted"}, "unknown status"),
            ({"implementation": "some"}, "unknown implementation"),
            ({"created": "2027-02-30"}, "created is not a real"),
            ({"created": "20270102"}, "created is not a real"),
            ({"updated": "soon"}, "updated is not a real"),
            ({"summary": '""'}, "summary is empty"),
            ({"summary": "x" * 301}, "301 characters"),
            ({"paths": "src"}, "paths must be a list"),
            ({"supersedes": "ADR-100"}, "supersedes must be a list"),
        ):
            self.fails({NEW: doc(**overrides)}, wanted)
        self.passes({NEW: doc(updated="2027-02-28", summary="x" * 300, paths="[]")})

    def test_paths_exist(self):
        self.passes({NEW: doc(paths="[src/a.go, src/]")})
        self.passes({NEW: doc(paths="[not/yet]", implementation="none")})
        self.passes({NEW: doc(paths="[not/yet]")})
        self.assertEqual(adr.run_checks(self.root)[1], [(NEW, "paths entry does not exist: not/yet")])
        self.passes({ARCHIVED: doc(status="superseded", archived_reason="x", paths="[gone]")})
        self.assertEqual(adr.run_checks(self.root)[1], [])
        self.fails({NEW: doc(paths="[../x]")}, "not repo-relative")
        self.fails({NEW: doc(paths="[/tmp]")}, "not repo-relative")

    def test_references(self):
        other = "docs/adr/100-a.md"
        self.passes({NEW: doc(status="proposed", supersedes="[ADR-100]"), other: ""})
        self.fails({NEW: doc(supersedes="[ADR-101]"), other: ""}, "unknown ADR id: ADR-101")
        self.fails({NEW: doc(superseded_by="[100-a.md]"), other: ""}, "unknown ADR id")

    def test_status_bullet(self):
        self.fails({NEW: doc("- **Status:** Accepted\n" + SECTIONS)}, "Status bullet")
        self.passes({NEW: doc(SECTIONS + "```\n- Status: x\n```\n")})

    def test_sections(self):
        for section in adr.REQUIRED_SECTIONS:
            body = SECTIONS.replace(f"## {section}", "```\n## x\n```")
            self.fails({NEW: doc(body)}, f"missing section: ## {section}")
        self.fails({NEW: doc("## Context\n" + SECTIONS)}, "must come before")
        self.passes({NEW: doc("### Before\n```\n## Context\n```\n" + SECTIONS)})

    def test_archived_reason(self):
        self.fails({ARCHIVED: doc(status="superseded")}, "needs superseded_by or archived_reason")
        self.passes({ARCHIVED: doc(status="superseded", superseded_by="[ADR-100]"), "docs/adr/100-a.md": ""})

    def test_review_cases(self):
        self.passes({"docs/adr/001-a.md": "handlers[name](ctx) and [url](url)\n"})
        self.passes({"docs/adr/001-a.md": "- **Status:** Superseded in part by ADR-301\n"})
        self.fails({"docs/adr/ADR-2027010412-short.md": "# T\n"}, "name the file")
        self.fails({"docs/adr/archived/001-a.md": "- Status: Superseded\n"}, "needs superseded_by")
        text = doc().replace("## Security implications", "## Security implications   <!-- required -->")
        self.assertIn("<!--", text)
        self.passes({NEW: text + "\n- **Status:** `open` or `fixed`\n"})
        fields, _, errors = adr.parse_frontmatter("---\nsummary: one\n  two\nstatus: x\n---\n")
        self.assertEqual((fields, errors), ({"summary": "one two", "status": "x"}, []))
        old = {"docs/adr/001-a.md": "- Status: Accepted\n"}
        self.passes({**old, NEW: doc(status="proposed", supersedes="[ADR-001]")})
        self.fails({**old, NEW: doc(status="accepted", supersedes="[ADR-001]")}, "move that ADR")

    def test_length_warning(self):
        self.write(NEW, doc(SECTIONS + "word " * 3001))
        self.write(OLD, "word " * 4000)
        errors, warnings, _ = adr.run_checks(self.root)
        self.assertEqual(errors, [])
        self.assertEqual([p for p, _ in warnings], [NEW])
        self.write(NEW, doc())
        self.assertEqual(adr.run_checks(self.root)[1], [])

    def run_check(self, actions):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": actions}):
            with contextlib.redirect_stdout(out):
                code = adr.main(["check"], root=self.root)
        return code, out.getvalue()

    def test_exit_code_and_annotations(self):
        self.write(NEW, doc())
        self.assertEqual(self.run_check("true"), (0, "checked 1 ADRs: 0 error(s), 0 warning(s)\n"))
        self.write("docs/adr/001-a,b.md", "[x](50%.md)\n")
        code, out = self.run_check("true")
        self.assertEqual(code, 1)
        self.assertIn("docs/adr/001-a,b.md: broken link: 50%.md (", out)
        self.assertIn("::error file=docs/adr/001-a%2Cb.md::broken link: 50%25.md (", out)
        self.assertNotIn("::error", self.run_check("false")[1])
        self.assertEqual(adr.annotation("warning", "a:b", "x\ny"), "::warning file=a%3Ab::x%0Ay")


class FindTest(Base):
    def setUp(self):
        super().setUp()
        self.write("docs/adr/100-hooks.md", "- **Status:** Proposed. Text.\n# ADR-100: Webhook tickets\n")
        self.write("docs/adr/084-one.md", "# One\n")
        self.write("docs/adr/084-two.md", "# Two\n")
        self.write("docs/adr/123-num.md", "# Num\n")
        self.write(NEW, doc(paths="[pkg/sub]", summary="Governs the sub package."))
        self.write(ARCHIVED, doc(status="superseded", paths="[pkg]", summary="Old webhook."))
        self.write("pkg/sub/a.go", "// ADR-100 ADR-100 ADR-084 ADR-12345 (ADR-202701120000)\n")
        self.write("other/b.go", "// ADR-123\n")
        for cmd in (["init", "-q"], ["add", "-A"]):
            subprocess.run(["git", "-C", str(self.root)] + cmd, check=True)

    def find(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = adr.main(["find", *args], root=self.root)
        return code, out.getvalue().splitlines()

    def test_path(self):
        code, lines = self.find("pkg/sub")
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith(f"ADR-202701110000 accepted impl=done {NEW} - Governs"))
        self.assertIn("[cited 0x, governs]", lines[0])
        self.assertTrue(lines[1].startswith("ADR-100 proposed? docs/adr/100-hooks.md - Webhook tickets"))
        self.assertIn("[cited 2x]", lines[1])
        ambiguous = [line for line in lines if "ambiguous id" in line]
        self.assertEqual(len(ambiguous), 2)
        self.assertNotIn("ADR-123", "\n".join(lines))
        self.assertIn("1 archived ADR(s) left out, use --archived", lines)
        self.assertTrue(lines[-1].startswith("? = "))

    def test_above_and_below(self):
        for path in ("pkg", "pkg/sub/a.go"):
            self.assertIn(NEW, "\n".join(self.find(path)[1]), path)
        self.assertNotIn(NEW, "\n".join(self.find("other")[1]))

    def test_archived_and_limit(self):
        _, lines = self.find("pkg", "--archived", "--limit", "1")
        self.assertTrue(lines[0].startswith("ADR-202701120000 superseded"))
        self.assertIn("4 more left out, use --limit N", lines)
        self.assertFalse([line for line in lines if "archived ADR" in line])

    def test_words(self):
        code, lines = self.find("WEBHOOK", "ticket")
        self.assertEqual(code, 0)
        self.assertEqual(len([line for line in lines if line.startswith("ADR-")]), 1)
        self.assertNotIn("cited", lines[0])
        self.assertEqual(self.find("webhook", "nothing"), (1, ["no matching ADR"]))
        code, lines = self.find("old", "webhook")
        self.assertEqual(code, 1)
        self.assertIn("1 archived ADR(s) left out, use --archived", lines)


if __name__ == "__main__":
    unittest.main()
