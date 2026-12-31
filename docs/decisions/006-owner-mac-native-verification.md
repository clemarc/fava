# ADR-006: Owner Mac native verification

The owner approved the scope in [issue #64][approval]. This proposal adds a
rehearsal in which `ci-required` requires both hosted macOS and owner Mac
evidence for native changes. The owner must approve cutover separately after
comparing the two paths. At cutover this decision supersedes the hosted-runner
choice in [ADR-001](001-ci-and-cloud-delivery.md).

[approval]: https://github.com/clemarc/fava/issues/64#issuecomment-8197687130

## Trust and evidence

The owner installs a private GitHub App with Checks read/write access to
`clemarc/fava`. Its numeric App ID is the CI trust anchor. Only the owner
controls the key and chooses which signed, reviewed-for-execution revisions to
test. The Mac trusts the code it runs. A signed commit identifies the
published revision and does not attest to the code's behavior. Use dedicated
synthetic simulators and run only code the owner has inspected. The test
account cannot read the publishing service’s App key. The owner authorizes
the simulator account to queue reports from reviewed revisions. A background
service with a separate, non-interactive identity verifies and posts them.

The reporter verifies the published tip and signature, creates a fresh checkout,
runs the same Xcode harness once per simulator family and reads the resulting
bundles for passing unit and UI counts. It keeps logs and bundles on the Mac.
GitHub receives the commit, target, tree, toolchain, simulator models and OS
versions, and test counts. An interrupted local run produces no publishable report. A successful App result is an owner-operated attestation. GitHub proves
which App submitted it. The owner protects the key and reviews workflow and gate
changes before merging.

GitHub-hosted Linux still runs SDD, tooling, native applicability and
`ci-required`. Its workflow token reads checks, commits and PR metadata. The Mac
key stays off Actions. CI uses the newest named check from the configured App
on the exact current PR head and compares its target to live `main`. It fails
on missing, failed, cancelled, stale or incomplete evidence. Keep the existing
up-to-date branch rule, signed publication, independent Codex review, human
merge and applicable physical iPhone and iPad HealthKit acceptance.

## Main verification

On a main push, CI can reuse the second parent's evidence only if GitHub
identifies that head as belonging to the PR merged by that exact commit. The
first parent must be the previous main revision and the resulting tree must
equal the tested tree. Otherwise the reporter must publish fresh evidence
on the main commit against its first parent. An exact main check takes
precedence over reused evidence. Review the resulting main run before closing
the issue.

## Rehearsal, cutover and rollback

[The runbook](../process/mac-native-verification.md) covers setup, comparison and
reevaluation. Keep both hosted jobs in the gate throughout the rehearsal. If
the comparison and rejection cases pass and the owner approves, use a separate
owner-reviewed governance change to switch `ci-required` to Mac evidence and
remove the hosted jobs. Keep `ci-required` on GitHub Actions as the ruleset
check.

A Mac or App outage blocks native changes after cutover. Restore the hosted
workflow and hosted requirement in a signed, owner-reviewed rollback PR. Use
the pre-rehearsal hosted-only gate if the Mac evidence path is unavailable.
Keep the `ci-required` job name and branch protections. Confirm both hosted
simulators and Linux checks on the rollback PR before the owner merges it.

## Cutover

The side-by-side rehearsal passed on #67. Its main run reused the exact Mac
evidence, and both hosted jobs were abandoned before running a step. The owner
authorized proceeding. Native changes require Mac iPhone and iPad evidence.
The hosted workflow is available through manual dispatch. To restore hosted
validation as the required provider during a Mac outage, submit an owner-reviewed
rollback PR restoring the hosted-only gate from the parent of the #67 merge.
Keep Linux checks, the Actions source for `ci-required`, and branch protections.
