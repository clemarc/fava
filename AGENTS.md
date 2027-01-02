# Fava agent operations

Read `.specify/memory/constitution.md` and `docs/process/issue-delivery.md`.
Constitution 4.0.0 governs: the owner adopted it in #52 and main CI passed. Keep
`docs/process/writing.md` for documentation. Spec Kit and milestone procedures
are historical. Never resume R3.5, run Linear or infer acceptance from a merge.

- Work from current main on one owner-approved GitHub issue. Use test-first
  vertical slices. Keep HealthKit authoritative, local data private and tests,
  logs, screenshots and artifacts synthetic. Never expose credentials.
- Use `.agents/skills/fava-ci-verify/SKILL.md` for delivery. In Codex Cloud use
  GitHub GraphQL `createCommitOnBranch`. On a local Mac use an authorized SSH
  or GPG signer, or use the same mutation through an authorized local `gh`
  login. If neither path is available, hand off the staged change to the owner.
  Verify every published commit on GitHub. No unsigned fallback, direct main
  writes, agent merges or auto-merge. Owner reviews governance too.
- Monitor latest Actions, inspect actual failures and stop after three automatic
  correction rounds. Escalate with evidence, proposed fix, risks and owner decision.
  Refresh CI and independent review after head or target changes.

## Agent skills

Each skill lives in `.agents/skills/`. Invoke one by name, such as `$to-spec`.

- **Plan**: `$grill-with-docs` settles open questions. `$prototype` answers one UX
  or logic question. `$to-spec` drafts one issue. `$to-tickets` splits work only
  when each slice is useful alone. Planning writes no product code.
- **Build**: one agent uses `$tdd` on one approved issue and delivers one PR.
- **Small change**: skip discovery. If no issue exists, `$to-spec` drafts a short one
  with a reproduction. Once approved, use `$tdd`.
- `grilling`, `domain-modeling` and `codebase-design` support these skills.
  `$setup-matt-pocock-skills` has already run.

Issues: `docs/agents/issue-tracker.md`. Never write to the tracker unless the owner
asks for that write. Labels: `docs/agents/triage-labels.md`. Vocabulary and
decisions: `docs/agents/domain.md`. Sources and upgrades:
`docs/agents/matt-pocock-skills/README.md`. Fava's rules win over any skill.

## Code Review Rules

Use `.agents/skills/fava-review/SKILL.md`. Compare the full diff to the approved
issue or governance scope. Check callers, valid and failure cases, regression
coverage, truthful UI and data safety. Give concrete triggers, impact and line
references. Verify actual test and review evidence. Distinguish missing proof
from defects. Preserve historical gates for historical changes.
