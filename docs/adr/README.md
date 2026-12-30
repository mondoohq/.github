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

ADRs with a `- **Status:**` list keep it. There is no need to convert them.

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

## Changing a decision

ADRs are an append-only log, not a wiki. Do not rewrite an accepted ADR when
the world changes. Instead:

- Write a new ADR that supersedes it.
- When the new one is accepted, set the old ADR's status to `superseded` and its
  `superseded_by` to the new id. In an ADR with a `- **Status:**` list, write
  `Superseded by [ADR-YYYYMMDDHHMM](ADR-YYYYMMDDHHMM-new-title.md)`.
- Move the old ADR to `docs/adr/archived/` if nothing in it holds any more, and
  fix the links to and from it. Its file name and its id stay.
- Name the old ADR in `supersedes` of the new one.

Editing an accepted ADR is fine only for typos, broken links, and status
updates.

## Statuses

| Status | Meaning |
| --- | --- |
| `proposed` | Under discussion in an open pull request. |
| `accepted` | Decided. This is what we do today. |
| `rejected` | Considered and turned down. Kept so we do not revisit it blindly. |
| `deprecated` | No longer relevant, and nothing replaced it. |
| `superseded` | Replaced by the decision in `superseded_by`. |

## Further reading

- [Michael Nygard, "Documenting Architecture Decisions"](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- [MADR - Markdown Any Decision Records](https://adr.github.io/madr/)
