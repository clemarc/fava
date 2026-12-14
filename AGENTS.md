# Fava agent operations

Read `.specify/memory/constitution.md` and `docs/process/issue-delivery.md`.
Until owner adoption and successful main CI, follow 3.0.0 on main. Keep
`docs/process/writing.md` for documentation. Spec Kit and milestone procedures
are historical. Never resume R3.5, run Linear or infer acceptance from a merge.

- Work from current main on one owner-approved GitHub issue. Use test-first
  vertical slices. Keep HealthKit authoritative, local data private and tests,
  logs, screenshots and artifacts synthetic. Never expose credentials.
- Use `.agents/skills/fava-ci-verify/SKILL.md` for delivery. Publish only signed
  GitHub GraphQL createCommitOnBranch commits in Cloud. No unsigned fallback,
  direct main writes, agent merges or auto-merge. Owner reviews governance too.
- Monitor latest Actions, inspect actual failures and stop after three automatic
  correction rounds. Escalate with evidence, proposed fix, risks and owner decision.
  Refresh CI and independent review after head or target changes.

## Code Review Rules

Use `.agents/skills/fava-review/SKILL.md`. Compare the full diff to the approved
issue or governance scope. Check callers, valid and failure cases, regression
coverage, truthful UI and data safety. Give concrete triggers, impact and line
references. Verify actual test and review evidence. Distinguish missing proof
from defects. Preserve historical gates for historical changes.
