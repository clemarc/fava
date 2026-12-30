# Issue-led delivery

Use after constitution 4.0.0 adoption and successful main CI.

1. Record behavior, exclusions, acceptance examples and the test seam in one
   GitHub issue. Preserve approved wording in an owner comment. Link affected
   requirements. Split into linked issues only for independently useful slices.
   For a small bug use the approved reproduction and a regression test.
2. Branch from current main as `issue/123` for issue #123. Write a failing
   public-behavior test, implement the smallest passing change, then refactor.
   Limit product PRs to Fava/, FavaTests/, FavaUITests/ and the Xcode project.
   Record durable decisions in separate documentation PRs. Never mix changes
   to policy, legacy specs or tooling with product work. If main advances,
   preserve signed history. For a signed update merge use the same issue trailer
   and pass the verified current main SHA as `--base` during staged validation.
   Cloud's single-parent publisher cannot create a merge. Leave that update to
   the owner or publish a fresh signed issue branch from updated main.
3. End each product commit with a blank line followed by exactly `Issue: #123`
   using the actual number. Use a non-closing reference. Governance commits keep
   their `SDD-Type` trailer. The owner's merge to main needs no trailer:
   [CI uses the PR head's](ci-and-agent-verification.md#owner-merge-message-handoff).
   Use [signed publication](github-cloud-commits.md). Check identity, parent,
   branch, full tree and verified signature for every introduced commit.
4. Link the approved issue and cases, changes, risks, test evidence and missing
   acceptance in the PR. CI validates the reference offline. The owner and
   independent Codex reviewer verify the actual approved scope. Resolve findings
   with evidence. Follow [bounded review](codex-review.md). Timeout never passes.
5. Require up-to-date main and successful ci-required. For product changes inspect
   both independent simulator jobs, builds, expected nonzero unit and UI test
   counts, failures and diagnostics. Record physical iPhone and iPad results
   for HealthKit behavior with revision and OS, using sanitized evidence.
   Owner accepts and merge-commits only after all applicable gates pass.
   Verify the merge, main CI and actual outcome before closing the issue.

## Owner Mac rehearsal

For the governance rehearsal in [issue #64](https://github.com/clemarc/fava/issues/64),
follow the [Mac verification runbook](mac-native-verification.md). The rehearsal
requires both hosted native jobs and the owner Mac check on the same published
revision. A separate owner-approved cutover controls removal of hosted macOS.

## First issue

Use the [partial delivery boundary](lightweight-delivery-rfc.md) and link #39.
Preserve the archived branch. Port the reviewed product delta to a fresh issue
branch. Keep retention inactive unless the approved clearing and recovery
behavior is verified. Record unresolved criteria as linked GitHub issues.
No Linear setup, projection or synchronization is required.
