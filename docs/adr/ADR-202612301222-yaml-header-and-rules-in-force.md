---
status: proposed
implementation: done
created: 2026-12-30
summary: A new ADR starts with a YAML header and a "Rules in force" section, is edited in place, and moves to archived/ when it no longer holds.
paths:
  - docs/adr
---

# ADR-202612301222. A YAML header, rules in force first, edits in place, and an archive

- **Deciders:** to be named in review
- **Consulted / Informed:** All Mondoo project maintainers

## Rules in force

1. A new ADR starts with the YAML header of the [template](adr-template.md). The
   header is the only place that states the status.
2. The first section is `## Rules in force`: what to do and what not to do.
3. An ADR says what holds now. When a detail changes, change the text; do not
   append an amendment. When the decision changes, write a new ADR.
4. An ADR of which nothing holds any more moves to `docs/adr/archived/` when its
   replacement is accepted. Its file name and its id stay.
5. An older ADR keeps its format until a pull request of its own converts it.

## Context

People read ADRs before they change code, and so do coding agents. Both need
three answers quickly: which ADRs apply to this code, do they still hold, and
what do they ask for.

The template makes these answers expensive. The status is a list item, and in
practice it grows into prose such as "Accepted, first part implemented", which a
script cannot read. It mixes the decision with the state of the code, so an ADR
can say "Proposed" long after the code shipped. A superseded ADR sits next to the
ones that hold, and a text search shows its content without its status. The rule
itself is somewhere below the context.

The log was append-only until now: an accepted ADR was not edited. In practice
details change while the decision stands, and they arrived as dated amendments.
The reader then has to work out which of several statements holds.

## Decision

We will change the template and the [guide](README.md):

- **A YAML header** replaces the `Status` and `Date` list items. `status` is the
  decision, `implementation` is the code. `summary` and `paths` make an ADR
  findable. `Deciders` and `Consulted / Informed` stay below the title.
- **`## Rules in force`** is the first section.
- **`docs/adr/archived/`** holds the ADRs of which nothing holds any more.
- **Edits in place.** An ADR whose decision stands is edited, and Git has the
  history. This replaces the append-only rule of
  [ADR 0001](0001-record-architecture-decisions.md).
- **Four statuses.** `deprecated` goes away: a decision that ends without a
  successor is `superseded` with an `archived_reason`.

## Security implications

None - this decision changes the form of ADRs. The rule in
[ADR 0001](0001-record-architecture-decisions.md) that an ADR never holds
secrets, internal hostnames, customer names or embargoed details is unchanged.

## Performance implications

None - ADRs are Markdown files and are not on any runtime path.

## Consequences

### Positive

- A script or an agent can list the ADRs for a directory and see which ones hold.
- A reader who stops after the first section knows the rules.
- The path of an archived ADR says that it does not hold.
- An ADR has one statement for each rule.

### Negative

- A project's log mixes two header formats.
- The history of an ADR is in Git and no longer on the page.
- Moving a file to the archive breaks links to it from outside the repository.
- `summary` and `Rules in force` repeat the decision, and have to agree with it.

### Follow-up

- Projects adopt the template with their next ADR.

## Alternatives considered

### Option A - Keep the status as a list item with fixed values

It needs no new syntax. It was the rule until now, and nothing keeps prose out of
a list item.

### Option B - Leave superseded ADRs in place

Links from outside keep working. But a search result shows the path and the
matching line, not the status at the top of the file.

### Option C - Delete superseded ADRs

Code comments still cite them, and their reasons explain why something is no
longer done the old way.

### Option D - Keep the append-only log

The page shows how a decision developed. But a reader who wants to follow it has
to read all of it, and the last amendment is the easiest one to miss.

## References

- [Coding agents love decision records](https://oreilly.com/radar/coding-agents-love-decision-records/)
- [ADR guide](README.md)
