---
status: proposed
implementation: done
created: 2026-12-30
summary: A new ADR starts with a YAML header and a "Rules in force" section, and an ADR that no longer holds moves to archived/.
paths:
  - docs/adr
---

# ADR-202612301222. A YAML header, rules in force first, and an archive

- **Deciders:** to be named in review
- **Consulted / Informed:** All Mondoo project maintainers

## Rules in force

1. A new ADR starts with the YAML header of the [template](adr-template.md). The
   header is the only place that states the status.
2. The first section is `## Rules in force`: what to do and what not to do.
3. An ADR of which nothing holds any more moves to `docs/adr/archived/` when its
   replacement is accepted. Its file name and its id stay.
4. An ADR that exists keeps its format.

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

## Decision

We will change the template and the [guide](README.md):

- **A YAML header** replaces the `Status` and `Date` list items. `status` is the
  decision, `implementation` is the code. `summary` and `paths` make an ADR
  findable. `Deciders` and `Consulted / Informed` stay below the title.
- **`## Rules in force`** is the first section.
- **`docs/adr/archived/`** holds the ADRs of which nothing holds any more.

ADRs stay an append-only log. This decision does not change when an accepted ADR
can be edited.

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

### Negative

- A project's log mixes two header formats.
- Moving a file to the archive breaks links to it from outside the repository.
- `summary` and `Rules in force` repeat the decision, and have to agree with it.

### Follow-up

- Projects adopt the template with their next ADR. There is no conversion of
  existing ADRs.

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

## References

- [Coding agents love decision records](https://oreilly.com/radar/coding-agents-love-decision-records/)
- [ADR guide](README.md)
