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
3. Set the Actions repository variable `FAVA_MAC_CHECK_APP_ID` to the numeric
   App ID. Keep the downloaded key in an owner-only directory (`chmod 700`)
   outside the checkout, with mode `600`.

## Install the background publisher

Run the reviewed installer once from the signed checkout. Replace the sample
IDs and use the absolute path to the downloaded key. Authenticate at the local
`sudo` prompt.

```sh
sudo /bin/bash tools/github/install-mac-publisher.sh \
  "$(id -un)" 123456 789012 "$HOME/.config/fava/mac-check.pem"
```

The installer moves the key into the publisher's private directory and tests
that the simulator login cannot read it. The service account has no interactive
login. macOS starts the publisher independently of the simulator login.
The login that runs Xcode must have an active desktop session for UI tests.

The publisher reads reports from
`/Library/Application Support/Fava Mac Publisher/inbox` and records successful
publication in its private state directory. It retries temporary failures and
retires reports when GitHub confirms that their branch is gone or that the head
or target has moved. It skips already published revisions. Verify the resulting
check on GitHub. Inspect
the service with `sudo launchctl print system/org.fava.mac-publisher` and its
logs under `/Library/Application Support/Fava Mac Publisher/state`.

To pause publication, run `sudo launchctl bootout system/org.fava.mac-publisher`.
To restart it, run
`sudo launchctl bootstrap system /Library/LaunchDaemons/org.fava.mac-publisher.plist`.
To rotate the key, pause the service, install the new key as
`_fava_publisher:_fava_publisher` with mode `600` in its credentials directory,
then restart the service and verify a successful check before revoking the old
key in GitHub.

## Verify a published revision

Inspect the revision before running it on the Mac. Publish it using
[Fava’s signed commit procedure](github-cloud-commits.md). Fetch the signed
branch and current main, and check out the published revision locally. The
reporter copies the local repository into a temporary checkout and verifies the
tested tree against GitHub. Run one verification at a time. Replace the branch
name when verifying another PR.

```sh
git fetch origin
branch=governance/64-mac-ci-rehearsal
git switch --detach "origin/$branch"
head_sha=$(git rev-parse HEAD)
base_sha=$(git rev-parse origin/main)
python3 .github/checks/mac_reporter.py test \
  --branch "$branch" --head "$head_sha" --base "$base_sha" \
  --results "$HOME/.local/state/fava/mac-ci" \
  --inbox "/Library/Application Support/Fava Mac Publisher/inbox"
```

The test command keeps logs, `.xcresult` bundles and `report.json` in a private
results directory. It queues a report only after both families pass. The
publisher posts it without another login or approval. Retain the local
diagnostics through review and rehearsal. Open the PR after both simulator
runs pass and the signed revision and App check agree. Refresh verification
whenever the head or target changes.

If evidence arrives after a PR opens, use **Re-run all jobs** on its existing
Fava CI run. The Linux gate rereads the App check and current main. Review the
new run before merging. Use the same workflow rerun after a failed or cancelled
Mac attempt, once a fresh attempt succeeds. If the owner replaces the App
identity, rerun CI for all open PRs before merging any of them.

For fresh post-merge evidence, check out the published main commit, pass
`--branch main`, supply its SHA to `--head` and its first parent to `--base`.
Queue the result and rerun the corresponding main-push workflow after its App
check appears.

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

## Hosted fallback after cutover

Run **Optional hosted iOS validation** from the Actions tab on the branch you
want to test. It runs both simulator families independently of `ci-required`.
Use the [rollback procedure](../decisions/006-owner-mac-native-verification.md#cutover)
to restore hosted validation as the required provider during a Mac outage.
