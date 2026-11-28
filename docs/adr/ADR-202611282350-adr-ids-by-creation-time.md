# ADR-202611282350. Identify ADRs by the minute they were created

- **Status:** Proposed
- **Date:** 2026-11-28
- **Deciders:** @chris-rock
- **Consulted / Informed:** All Mondoo project maintainers

## Context

[ADR 0001](0001-record-architecture-decisions.md) gives each decision "one
numbered Markdown file", and the [guide](README.md) names it
`NNNN-short-title.md`, where `NNNN` is the next free number.

"The next free number" is computed the same way by every open pull request:
the highest number on `main`, plus one. Only the first pull request to merge
keeps it. Every other one renames its file and rewrites every reference to
it, in other ADRs, code comments and the descriptions of the pull requests
that implement it. Projects with several ADRs in review at once renumber the
same ADR more than once in a week. A sequence check in CI catches a number
below the highest on `main`, but it cannot stop two open pull requests from
claiming the same number, and in projects without the check, duplicate
numbers merge.

## Decision

We will identify a new ADR by the UTC minute its file was created, not by a
sequence number:

- The id is taken once, when the file is created: `date -u +%Y%m%d%H%M`.
- The file is `docs/adr/ADR-YYYYMMDDHHMM-short-title.md`, its heading
  `# ADR-YYYYMMDDHHMM. Title`, and it is cited as `ADR-YYYYMMDDHHMM`
  everywhere.
- The id never changes: not when the pull request merges, not when the status
  changes.
- ADRs that already have a sequence number keep it and are not renamed. No
  new sequence-numbered ADR is added. A project's log can mix both forms.
- A project does not run a sequence check on its ADR directory.

## Security implications

None - this decision changes how ADR files are named, not what they contain
or any system they describe. The rule in ADR 0001 that an ADR never holds
secrets, internal hostnames, customer names or embargoed details is
unchanged.

## Performance implications

None - ADRs are Markdown files and are not on any runtime path.

## Consequences

### Positive

- An id is final when the file is created, so a pull request that implements
  an ADR can cite it from its first commit.
- No coordination between open pull requests, and merge order no longer
  matters.
- The id tells when the decision was first written down.

### Negative

- Ids are longer than four digits and do not read as a count of decisions.
- Two ADRs created in the same minute would share an id. The short title
  still tells their files apart; whoever notices takes the next minute for
  the newer one.
- A log that existed before keeps its sequence numbers next to the new ids.

### Follow-up

- Projects that run a sequence check on `docs/adr/` remove it.

## Alternatives considered

### Option A - Keep sequence numbers and renumber on conflict

What we did before. Rejected: the renumbering, and the rewriting of every
reference, is the cost this decision removes.

### Option B - Number an ADR when its pull request merges

An open ADR is `draft-short-title.md` and gets the next number just before it
merges. It avoids collisions between open pull requests, but the file is
still renamed and every reference still rewritten at merge, and a pull
request that implements the ADR cannot cite its final id until then.
Rejected.

### Option C - A date without the time

`YYYYMMDD` ids collide whenever two ADRs are written on the same day.
Rejected.

## References

- [ADR 0001](0001-record-architecture-decisions.md): record architecture
  decisions
- [ADR usage guide](README.md)
