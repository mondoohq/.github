# Architecture Decision Records (ADRs)

An ADR is a short document that captures one significant architectural
decision, the context that forced it, and the consequences we accepted. ADRs
are how Mondoo projects answer "why is it built this way?" months or years
after the people in the room have moved on.

This directory holds the org-wide template. Every Mondoo project uses it.

## When to write one

Write an ADR when a decision is expensive to reverse or hard to infer from the
code:

- Choosing or replacing a datastore, queue, protocol, or major dependency
- Public API, schema, or wire format changes
- Authentication, authorization, tenancy, or key handling
- Service boundaries, deployment topology, or build/release architecture
- Deliberately accepting technical debt or a known limitation

Skip the ADR for reversible, local choices - a library swap behind an
interface, naming, formatting. Those belong in the PR description.

## How to use the template in your project

1. Create `docs/adr/` in your repository.
2. Copy [`adr-template.md`](adr-template.md) from this repo into it as
   `ADR-YYYYMMDDHHMM-short-title.md`. The id is the UTC minute you create the
   file (see [Ids](#ids)).
3. Copy [`0001-record-architecture-decisions.md`](0001-record-architecture-decisions.md)
   as your project's first ADR if you are starting a new log.
4. Fill in the template, open a pull request with status `proposed`, and let
   the discussion happen in review.
5. When the PR merges, set the status to `accepted` and `updated` to the date. The
   id stays as it is.

## Ids

A new ADR is identified by the UTC minute its file was created, not by a
sequence number. Take the id once, when you create the file:

```bash
date -u +%Y%m%d%H%M   # 202611291542 -> docs/adr/ADR-202611291542-short-title.md
```

- The heading is `# ADR-YYYYMMDDHHMM. Title`. Cite the ADR as
  `ADR-YYYYMMDDHHMM` in other ADRs, code comments and pull requests.
- The id never changes, so a pull request that implements the ADR can cite it
  from its first commit, and merge order does not matter.
- ADRs that already have a sequence number (`0001`, `046`, ...) keep it. Do
  not rename them: other ADRs and code cite those numbers. Do not add new
  sequence-numbered ADRs.
- Two ADRs from the same minute share an id. The one that is not merged yet moves
  forward a minute.
- Cite an ADR that is not merged yet by its id, without a link.
- Do not run a sequence check on `docs/adr/`. There is no sequence to check.

Why: "the next free number" is computed the same by every open pull request,
so all but the first to merge had to renumber and rewrite every reference.
See [ADR-202611282350](ADR-202611282350-adr-ids-by-creation-time.md).

## Header

A new ADR starts with a YAML header. It is the only place that states the status,
so that people, scripts and coding agents read the same one. The
[template](adr-template.md) lists the fields.

- `status` is where the decision stands. `implementation` is where the code
  stands: `none`, `partial` or `done`. They change at different times, so update
  `implementation` in the pull request that ships the code.
- `summary` and `paths` let a reader find the ADRs for some code without opening
  all of them.

ADRs with a `- **Status:**` list keep their format. Convert one in a pull request
of its own, not as a side effect of another change.

The first section is `## Rules in force`. See [ADR-202612301222](ADR-202612301222-yaml-header-and-rules-in-force.md).

## Security and performance are not optional

Two sections in the template are mandatory and must not be deleted:
**Security implications** and **Performance implications**.

We build security tooling. An architectural decision that never states what it
does to the threat model is not finished, and "we didn't think about it" and
"there was nothing to think about" look identical once the section is missing.
The same holds for performance: scan time and resource footprint are product
qualities for us, not implementation details.

If a decision genuinely has no impact, say so explicitly and give the reason -
"None - this decision does not change the threat model, it only affects the
build pipeline". That is a complete answer and takes one line. An empty or
absent section is not.

Reviewers: treat a missing or hand-waved Security or Performance section the
way you would treat a missing test. "Should be fine" is not a performance
analysis, and "we use TLS" is not a threat model.

## Changing an ADR

An ADR says what holds now. Git has its history.

- **The decision stands and a detail moved:** change the text and `## Rules in
  force`, and set `updated`. Do not append a dated amendment. Say in the pull
  request why it changed.
- **A lesson that stops somebody from repeating a mistake** stays in the text, as
  a reason next to the rule or as a rejected alternative.
- **The decision changed:** write a new ADR and name the old one in its
  `supersedes`. The old one holds until the new one is accepted.
- **A part of an ADR is replaced:** the ADR stays `accepted`. Take the replaced
  part out, and link to the ADR that has it now.

Keep an ADR below about 3,000 words. Measurements and runbooks belong in the pull
request or in another document.

## Archive

`docs/adr/archived/` has the ADRs that are superseded as a whole, so that the path
already says that they do not hold.

- The pull request that accepts the replacement moves the file, sets `status:
  superseded` and `superseded_by`, and fixes the links to and from it. The file
  name and the id stay.
- A decision that ends without a successor gets `archived_reason` instead of
  `superseded_by`.
- An ADR of which one part still holds is not archived.

## For coding agents

- `accepted` is binding. If a task conflicts with it, stop and say so.
- `proposed` is context.
- `docs/adr/archived/` is history, never a rule.

## Find and check ADRs

`scripts/adr.py` needs only Python 3.9 or later:

```bash
python3 scripts/adr.py find src/api     # the ADRs that govern or are cited by a path
python3 scripts/adr.py check            # header, sections, ids, archive and links
```

To use it in a project:

1. Copy `scripts/adr.py`, `scripts/adr_test.py` and `.github/workflows/adr.yaml`.
2. Put the current minute into `docs/adr/format-since`
   (`date -u +%Y%m%d%H%M > docs/adr/format-since`). ADRs with an earlier id keep
   their format.

Do not change the copy. Change the script here, and copy it again.

## Statuses

| Status | Meaning |
| --- | --- |
| `proposed` | Under discussion in an open pull request. |
| `accepted` | Decided. This is what we do today. |
| `rejected` | Considered and turned down. Kept so we do not revisit it blindly. |
| `superseded` | Does not hold any more. `superseded_by` or `archived_reason` says why. |

An ADR with a `- **Status:**` list can still say `Deprecated`: nothing replaced it.

## Further reading

- [Michael Nygard, "Documenting Architecture Decisions"](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- [MADR - Markdown Any Decision Records](https://adr.github.io/madr/)
