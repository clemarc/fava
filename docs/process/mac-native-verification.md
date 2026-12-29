# Native verification on the owner’s Mac

## Install and configure

1. Install Xcode 26.6 and its iOS simulator runtime. Open Xcode once. Check
   `xcodebuild -version` and `xcrun simctl list devices available`. Set
   `DEVELOPER_DIR` if you keep multiple Xcode versions. Use simulators with
   synthetic data and keep the Mac awake until both runs finish.
2. Create a private GitHub App under Developer settings. Leave its webhook
   disabled. Grant repository **Checks: Read and write** and install it only on
   `clemarc/fava`. Record the App ID from its settings and the installation ID
   from the installation URL. Generate a private key. [GitHub App setup][app]
3. Store the key outside the repository in a private directory (`chmod 700`)
   and restrict the key file to the account that publishes results
   (`chmod 600`). Run simulator tests under a separate macOS account that
   cannot read the key. Set Actions
   repository variable `FAVA_MAC_CHECK_APP_ID` to the numeric App ID. Export
   these values in the local reporter shell. Use the path to the key file.

   ```sh
   export FAVA_MAC_CHECK_APP_ID=123456
   export FAVA_MAC_CHECK_INSTALLATION_ID=789012
   export FAVA_MAC_CHECK_KEY_FILE="$HOME/.config/fava/mac-check.pem"
   ```

To rotate the key, create a new key in the App settings, install it with the
same file restrictions and point the reporter to it. Verify a successful check
with the new key, then revoke the old key and remove its local copy. Rotate the
key immediately if it is exposed. The App ID remains the same.

## Verify a published revision

Inspect the revision before running it on the Mac. Publish it using
[Fava’s signed commit procedure](github-cloud-commits.md). Fetch the signed
branch and current main, and check out the published revision locally. The
reporter copies the local repository into a temporary checkout and verifies the
tested tree against GitHub. Run one verification at a time. Replace the branch
name when verifying another PR.

```sh
git fetch origin
branch=governance/64-mac-ci
git switch --detach "origin/$branch"
head_sha=$(git rev-parse HEAD)
base_sha=$(git rev-parse origin/main)
python3 .github/checks/mac_reporter.py test \
  --branch "$branch" --head "$head_sha" --base "$base_sha" \
  --results "$HOME/.local/state/fava/mac-ci"
```

The test command prints the path to a private results directory with logs,
`.xcresult` bundles and, after both families pass, `report.json`. Review both
bundles and transfer the report file locally to the publishing account.
From an owner-reviewed checkout with the reporter and the App configuration,
publish the report with the same branch, head and base values used for testing.

```sh
python3 .github/checks/mac_reporter.py publish \
  --branch "$branch" --head "$head_sha" --base "$base_sha" \
  --report /path/to/reviewed/report.json
```

The publisher prints the GitHub check link. Retain the local diagnostics through
review and rehearsal. Open the PR after both simulator runs pass and the signed
revision and App check agree. Refresh verification whenever the head or target
changes.

If evidence arrives after a PR opens, use **Re-run all jobs** on its existing
Fava CI run. The Linux gate rereads the App check and current main. Review the
new run before merging. Use the same workflow rerun after a failed or cancelled
Mac attempt, once a fresh attempt succeeds. If the owner replaces the App
identity, rerun CI for all open PRs before merging any of them.

For fresh post-merge evidence, check out the published main commit, pass
`--branch main`, supply its SHA to `--head` and its first parent to `--base`.
Use these values for both commands. Rerun the corresponding main-push workflow
after its App check appears.

## Record the rehearsal

- Compare hosted and Mac results from the same signed revision. Record
  the Xcode version and build, simulator model and OS, passing unit and UI
  counts, and links to the App check and both hosted jobs.
- Run `python3 -m unittest discover -s .github/checks -p 'test_mac*.py'`.
  The fixtures exercise the aggregate decision for wrong-source, missing,
  failed, cancelled, stale and incomplete reports, and matching versus changed
  merge trees. Inspect the Linux tooling job for their results on the PR.
- Confirm `ci-required` reads the App check at the exact head and target. If
  hosted macOS cancels, preserve the logs and rerun the workflow. Keep the
  rehearsal open until both hosted jobs and Mac evidence pass on one revision.
- Review rollback with the owner. Record separate cutover approval before
  changing the gate or removing hosted jobs. [Trust and rollback][adr]

[app]: https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app
[adr]: ../decisions/006-owner-mac-native-verification.md
