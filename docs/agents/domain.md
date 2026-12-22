# Domain docs

Fava has one bounded context. Read these before exploring an area:

- `GLOSSARY.md` for vocabulary.
- `docs/decisions/` for decisions that touch the area. Wherever an upstream skill
  says ADR or `docs/adr/`, it means this directory.
- The approved issue, and any contract in `specs/` that it cites or supersedes.
  `specs/` is a historical record; do not add new features there.

Use glossary terms in issue titles, test names and proposals, and avoid the
synonyms it rules out. If a term is missing, raise it in `$grill-with-docs`.

If a proposal contradicts a decision, say so and name it, for example:
"Contradicts ADR-001 (deterministic CI), but worth reopening because…".

## Changing these files

Record a decision only when it is hard to reverse, surprising without context and
the result of a real tradeoff. Name it `docs/decisions/NNN-slug.md`, taking the
next number after checking main and open PRs. Decisions are append-only: a new one
names the decision it supersedes, and the old file stays.

Glossary and decision edits go in a documentation PR ending in
`SDD-Type: process`, never in an `issue/<number>` product PR.
