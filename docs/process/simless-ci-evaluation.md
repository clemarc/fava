# Simless CI evaluation

Do not adopt Simless as a CI gate or as the routine feedback layer. It missed two of six deliberate faults that the iPhone simulator caught, fails one correct test on main's source and missed the five-minute target. The owner approved option D instead on 2026-12-22: run the full native suite when a PR leaves draft, run iPhone build and unit tests while it is a draft, and skip the repeat run after a merge that is identical to a commit with verified passing CI. Option D is not implemented yet. Estimated saving on Fava's past pushes: 48 to 63% of macOS minutes.

Evidence was collected on 2026-12-22 for [issue #58](https://github.com/clemarc/fava/issues/58) in [PR #59](https://github.com/clemarc/fava/pull/59), at `f231c87`, which holds the full benchmark harness. App and test sources there match main at `7e274a6`: 28 unit and 13 UI tests. Simless is pinned to v0.8.0, `72e39796d07b2fd196c798266095fa21ad091253`. "Measured" means read from Actions logs or harness reports. Anything else is marked as an estimate.

## Benchmark

All times are seconds on fresh `macos-26` hosted runners with Xcode 26.6, excluding queue time.

| | Current native, one job per device | Native, booting while compiling | Simless, both sizes in one job |
|---|---|---|---|
| Samples | 48 jobs, 2026-10-22 to 12-15 | 2, iPhone only | 3 |
| Build and setup | iPhone 20, iPad 18 | 224, 224 | 186, 208, 198 |
| Simulator boot and install | iPhone 287, iPad 245 | in tests | none |
| Unit tests | under 1 | in tests | 3, 3, 3 |
| UI tests, iPhone | 538 (472 to 842) | 565, 567 | 203, 218, 190 |
| UI tests, iPad | 556 (468 to 645) | not run | 165, 164, 162 |
| Script total | | 930, 911 | 557, 592, 553 |
| Job total | iPhone 978, iPad 907 | 969, 937 | not comparable, jobs included an extra warm pass |
| Runner-minutes per push, both sizes | 30.6 median | not measured | about 10 (estimate: script total plus checkout and upload) |
| First failing assertion | not measured | not measured | 348, 383, 348 |

Native figures are medians with the range in brackets. The slower job of each native pair took a median of 16.8 minutes.

- The five-minute target was missed. Setup and unit tests take about 3.4 minutes. One UI size brings the script to 6.5 to 7.1 minutes (estimate: measured total minus the iPad pass) and both sizes to 9.2 to 9.9 minutes.
- Compiling Simless takes 112 to 135 seconds of every cold run. A cached build could bring one size to about 4.4 to 4.9 minutes. With #53's larger suite the same estimate is 8.4 minutes. The cache was not tested.
- After the benchmark, the trimmed workflow [ran once more](https://github.com/clemarc/fava/actions/runs/51053114023/job/157629964021) at `a684a8c` on the same app and test source. The script took 502 seconds for both sizes, with the same single failure. The table and ranges above exclude it.
- On a warm runner after a one-line edit, setup fell to 14 seconds and the iPhone UI pass took 169 to 178 seconds. Hosted CI never starts warm, so this applies only to a developer's Mac.
- Booting the simulator while compiling did not help. Compilation rose from about 20 to 224 seconds and the job took about as long as today's.
- On [#53's suite](https://github.com/clemarc/fava/actions/runs/51016052027/job/157519143430) of 75 unit and 24 UI tests at `b93d6f1`, the Simless script took 972 seconds for both sizes. No native job finished on that branch, for the reasons under Bottlenecks.

Runs: [Simless and native lanes](https://github.com/clemarc/fava/actions/runs/51016052027), [current native jobs on the same commit](https://github.com/clemarc/fava/actions/runs/51016052119), [first Simless attempt](https://github.com/clemarc/fava/actions/runs/51014832662).

## Test compatibility

| Tests | Simless 0.8.0 | Notes |
|---|---|---|
| 28 unit tests | 28 pass | Injected HealthKit fixtures work. The real HealthKit store is never used. |
| 12 UI tests, iPhone and iPad size | 12 pass at each size | Includes both Dynamic Type tests, relaunch persistence and background return. |
| `testSettingsPersistAndDoNotReadUntilAnotherLibraryEntry` | fails in all 9 benchmark passes | Tapping "Done" leaves the Settings sheet open. The iPhone simulator passes it. #53 removes that sheet, and its version passes. The cause inside Simless is unknown. |
| 75 unit and 24 UI tests from #53 | all pass at both sizes | One sample. |
| HealthKit permission sheet, real workout reads | unsupported | Needs a physical iPhone and iPad, as today. |
| Home Screen, iPad multitasking, exact layout | unsupported | Text runs 2 to 4% wider than on iOS (upstream figure). |

Nothing was skipped or excluded. Three limits affect how far a pass can be trusted:

- Simless does not run Apple's XCUITest. It compiles the test sources for macOS against its own `XCUIApplication` and drives the app, retagged as Mac Catalyst, inside a hidden Mac process. Taps, swipes and `isHittable` are its own implementations.
- Fava's UI tests do not compile unmodified. The stand-in `XCUIApplication` is isolated to the main actor, so the harness adds `@MainActor` to both test classes on the runner. No committed test changed.
- Simless retries a failed test alone and still exits 0 if it then passes. The harness rejects that, along with skipped, excluded and missing tests.

## Fault detection

Six synthetic faults were applied, one at a time, to the runner's checkout at iPhone size. Each run used all unit tests and the UI test expected to catch the fault. The [native job](https://github.com/clemarc/fava/actions/runs/51016052027/job/157519143618) caught six. The [Simless job](https://github.com/clemarc/fava/actions/runs/51016052027/job/157620907171) caught four.

| Fault | Native | Simless |
|---|---|---|
| Missing distance shown as 0.00 km | caught | caught |
| Saved history never written to disk | caught | caught |
| Actions unreachable at large text sizes | caught | caught |
| Selected row not announced as selected | caught | caught |
| Request status reset after returning from background | caught | passed |
| Request button covered by an invisible view, so taps do nothing | caught | passed |

Both misses fit the Simless source. For an element with an accessibility action, `tap()` calls that action without checking what covers the element. Pressing Home posts background notifications and never suspends the app, while the fault depended on SwiftUI's `scenePhase`. Fava's request flow and background return rely on both behaviors. The injector was removed after these runs and remains in history at `f231c87`.

## Reliability, supply chain and upkeep

- One of the eight Simless unit passes in the benchmark lanes took 303 seconds instead of 3 and still reported success without a warning. The tool allows 300 seconds for a test host to answer, then restarts it silently. That matches the delay but is not proven to be the cause.
- Apart from the Settings test, no Simless test failed or needed a retry in the 12 UI passes on the two revisions.
- Simless is Apache-2.0, has no package dependencies and makes no network calls of its own. It is about ten weeks old, 177 of its 225 commits come from one author, and only the latest release gets security fixes. It rewrites binaries, signs them ad hoc and relies on private UIKit and runtime APIs, so an Xcode update can break it.
- It needs no secrets. It adds a pinned revision to review, a 172-line harness and the annotation above.

## Bottlenecks

1. macOS runner supply. By 11:36 UTC on 2026-12-22 GitHub had dropped six required native jobs and five benchmark jobs that never got a runner, citing arm64 capacity. The previous two months had five. The benchmark queue may have added to the waits. Simless needs the same runners, so it does not fix this.
2. The two Dynamic Type tests take a median of 58% of iPhone and 56% of iPad UI time. Each relaunches the app for 12 text sizes.
3. Simulator boot and install takes four to five minutes per job.
4. Repeated runs. 25 PR branches ran native tests on 81 commits, so 56 were not the last commit tested. They used 2,721 macOS minutes, including cancelled and failed jobs.
5. Runs after merge. Main used 384 macOS minutes in 23 native jobs. All 16 merges have the same file tree as the PR head they merged. Three jobs failed, all in [one run](https://github.com/clemarc/fava/actions/runs/49420245931) on source that had passed, and it went green on the fourth attempt. No regression was found.
6. Timing races. `FoundationUITests.swift:93` checks the navigation bar right after a tap, without waiting, and [failed on this PR](https://github.com/clemarc/fava/actions/runs/51016052119/job/157504157962) with unchanged app code. A re-run passed.
7. The 30-minute job limit, raised to 45 in this PR. Three native jobs on #53 exceeded it. One iPad job had passed 19 of 24 UI tests when it was stopped, and one iPhone job printed nothing for 26 minutes after its unit tests. The third job's log is unavailable.

The earlier [shared-build experiment](https://github.com/clemarc/fava/pull/42) used 36.9 runner-minutes against 32.8 and took longer. It also pointed to simulator startup and UI test variance.

## Options

Feedback is the time on the runner, without queueing. Cost applies each option to Fava's 81 past native PR pushes on 25 branches, assuming one push per branch after it is ready and today's 13 UI tests. It uses 30.6 runner-minutes for a native pair, 10 for Simless at both sizes and 5.5 for an iPhone build with unit tests. All costs and the 5.5-minute figure are estimates. Keeping the run after merge adds 384 minutes to any option.

| | A. Native every push | B. Simless every push, native when ready | C. Simless every push, native manual or scheduled | D. Native only, staged | E. D plus Simless on drafts |
|---|---|---|---|---|---|
| Feedback on a draft push | 16.8 min | 9 to 10 min | 9 to 10 min | 5.5 min, build and unit tests only | 5.5 min, UI result at 9 to 10 |
| macOS minutes for past pushes | 2,479 | 1,575 | 810 plus scheduled runs | 1,073 | 1,633 |
| Reliability | timing races, simulator boot | adds a false failure and a silent stall | same as B | same as A, on fewer runs | same as B |
| Regressions caught before merge | all six faults | all six, UI faults late | four of six | all six, UI faults late | all six, some UI faults early |
| HealthKit and platform risk | unchanged | unchanged at merge | background and tap faults can reach main | unchanged at merge | unchanged at merge |
| Upkeep | none | pinned tool and harness | pinned tool and harness | small workflow change | both |
| Protected main | fits | fits | breaks the native requirement before merge | fits | fits |

D costs least of the options that keep native proof before merge. Its weak point is that UI regressions surface when the PR is marked ready, or earlier if someone starts the full suite by hand.

If a branch with more than one past push needs two ready pushes instead of one, D costs 1,500 minutes. Against today's 2,863 including main, that gives the 48% lower bound. One ready push gives 63%. Waiting time falls from 16.8 to about 5.5 minutes on a draft push and stays at 16.8 for the final one.

Rerunning the full suite after merge is not worth its cost when the merged files are identical to the PR head and that head passed both native jobs. Matching files alone prove nothing about test results, so the skip also needs the PR's recorded CI result. Keep the run whenever the files differ or that result cannot be confirmed.

## Changes needed for option D

Governance, in one owner-approved process PR:

- `docs/process/ci-and-agent-verification.md`: add the `draft` and `tested-tree` states to the CI architecture section, and the one job that needs `actions: read`. State that a draft can never satisfy `ci-required`.
- `docs/process/issue-delivery.md`, step 5: require both simulator jobs on the final ready head. Accept a `tested-tree` result on main as the post-merge check, with a link to the PR run that supplied the evidence.
- The constitution needs no change. It requires simulator tests and passing checks on the latest commit before merge, which still holds.

Workflow and validators, in one tooling PR with failing tests first:

- `sdd-quality.yml`: add `ready_for_review` to the pull request types and keep the three defaults. Pass the draft flag and event name to `native.py classify`. Add a draft-only job for iPhone.
- `native.py`: return `draft` for a required change on a draft PR. Return `tested-tree` on a main push only when all the conditions below hold. Add a unit-only mode that runs `-only-testing:FavaTests` and still fails on zero tests.
- `aggregate.py`: always fail for `draft`, with a message to mark the PR ready. For `tested-tree`, pass only if native was skipped.
- `ci-applicability` job: grant `actions: read`, so it can look up the PR's run with the built-in token. No new secret is needed.

`tested-tree` requires all of these. If any check fails, or GitHub's API does not answer, the full native suite runs:

1. HEAD is a merge commit with two parents, and `HEAD^{tree}` equals `HEAD^2^{tree}`.
2. The Fava CI workflow has a completed, successful pull request run for exactly `HEAD^2`.
3. In that run, `ci-required` and both the iPhone and iPad jobs succeeded. A skipped native job does not count.

Two fixes come first:

- `ios-ci.yml`: raise the 30-minute limit to 45, because #53 has already hit it. Done in this PR.
- `FoundationUITests.swift`: use `waitForExistence(timeout: 3)` for the "Run library" check on lines 57, 67, 78 and 93. All four check right after a tap, and line 93 has failed this way. This needs its own issue and `issue/<number>` branch, because the validator rejects app tests in a tooling PR.

Branch protection stays as it is: `ci-required` from GitHub Actions remains the only required check.

## Rollout and rollback

1. Raise the time limit (this PR) and fix the race. Both are useful without option D.
2. Merge the process PR, then the tooling PR. The tooling PR changes its own checks, so it must pass both native jobs before merge.
3. For the first five product PRs, record runner-minutes, waiting time, and UI failures first seen after the PR was ready.
4. Stop and revert if a regression reaches main that the current rules would have caught, or if more than one PR in five first fails UI tests after it is ready.

To roll back, revert the tooling PR through a signed owner merge. Every push then runs both native jobs again. No branch setting or data needs restoring.

Reconsider Simless if a later release dismisses sheets, hit-tests taps and drives `scenePhase`. Rerun the benchmark and all six faults before relying on it. The experimental workflow stays outside `ci-required` and can be deleted without affecting any other check.

## Owner decisions

Decided on 2026-12-22:

1. Option D is approved, in a dedicated governance and tooling change.
2. The native run after an identical merge may be skipped, with verified CI evidence as defined above.
3. The Simless workflow stays for manual runs only. It no longer runs on pull requests.
4. The Dynamic Type tests keep all 12 text sizes. Revisit this after measuring option D over five product PRs. Four sizes would save about three minutes per device (estimate) and reduce coverage.
5. The native job limit rises from 30 to 45 minutes as an immediate priority. This PR makes that change.
