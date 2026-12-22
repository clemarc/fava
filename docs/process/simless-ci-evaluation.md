# Simless CI evaluation

Status: draft. The recommendation is pending the Simless fault-detection run.

Evidence was collected on 2026-12-22 for [issue #58](https://github.com/clemarc/fava/issues/58) in [PR #59](https://github.com/clemarc/fava/pull/59), at `f231c87`. App and test sources there match main at `7e274a6`: 28 unit and 13 UI tests. Simless is pinned to v0.8.0, `72e39796d07b2fd196c798266095fa21ad091253`. "Measured" means read from Actions logs or harness reports. Anything else is marked as an estimate.

## Benchmark

All times are seconds on fresh `macos-26` hosted runners with Xcode 26.6, excluding queue time.

| | Current native, one job per device | Native, booting while compiling | Simless, both sizes in one job |
|---|---|---|---|
| Samples | 48 jobs, 2026-10-22 to 12-15 | 2, iPhone only | 3 |
| Build and setup | iPhone 20, iPad 18 | 224, 224 | 193, 208, 198 |
| Simulator boot and install | iPhone 287, iPad 245 | in tests | none |
| Unit tests | under 1 | in tests | 3, 3, 3 |
| UI tests, iPhone | 538 (472 to 842) | 565, 567 | 203, 218, 190 |
| UI tests, iPad | 556 (468 to 645) | not run | 165, 164, 162 |
| Script total | | 930, 911 | 557, 592, 553 |
| Job total | iPhone 978, iPad 907 | 969, 937 | see runs |
| Runner-minutes per push, both sizes | 30.6 median | not measured | about 10 (estimate: script total plus checkout and upload) |
| First failing assertion | not measured | not measured | 348, 383, 348 |

Native figures are medians with the range in brackets. The slower job of each native pair took a median of 16.8 minutes.

- The five-minute target was missed. Setup and unit tests take about 3.4 minutes. One UI size brings the script to 6.5 to 7.1 minutes (estimate: measured total minus the iPad pass) and both sizes to 9.2 to 9.9 minutes.
- Compiling Simless takes 112 to 135 seconds of every cold run. A cached build could bring one size to about 4.4 to 4.9 minutes. This is an estimate, and the cache was not tested.
- On a warm runner after a one-line edit, setup fell to 14 seconds and the iPhone UI pass took 169 to 178 seconds. Hosted CI never starts warm, so this applies only to a developer's Mac.
- Booting the simulator while compiling did not help. Compilation rose from about 20 to 224 seconds and the job took about as long as today's.
- On [#53's suite](https://github.com/clemarc/fava/actions/runs/51016052027/job/157519143430) of 75 unit and 24 UI tests at `b93d6f1`, the Simless script took 972 seconds for both sizes. No native job finished on that branch, for the reasons under Bottlenecks.

Runs: [Simless and native lanes](https://github.com/clemarc/fava/actions/runs/51016052027), [current native jobs on the same commit](https://github.com/clemarc/fava/actions/runs/51016052119), [first Simless attempt](https://github.com/clemarc/fava/actions/runs/51014832662).

## Test compatibility

| Tests | Simless 0.8.0 | Notes |
|---|---|---|
| 28 unit tests | 28 pass | Injected HealthKit fixtures work. The real HealthKit store is never used. |
| 12 UI tests, iPhone and iPad size | 12 pass at each size | Includes both Dynamic Type tests, relaunch persistence and background return. |
| `testSettingsPersistAndDoNotReadUntilAnotherLibraryEntry` | fails in all 9 passes | Tapping "Done" leaves the Settings sheet open. The iPhone simulator passes it. #53 removes that sheet, and its version passes. The cause inside Simless is unknown. |
| 75 unit and 24 UI tests from #53 | all pass at both sizes | One sample. |
| HealthKit permission sheet, real workout reads | unsupported | Needs a physical iPhone and iPad, as today. |
| Home Screen, iPad multitasking, exact layout | unsupported | Text runs 2 to 4% wider than on iOS (upstream figure). |

Nothing was skipped or excluded. Three limits affect how far a pass can be trusted:

- Simless does not run Apple's XCUITest. It compiles the test sources for macOS against its own `XCUIApplication` and drives the app, retagged as Mac Catalyst, inside a hidden Mac process. Taps, swipes and `isHittable` are its own implementations.
- Fava's UI tests do not compile unmodified. The stand-in `XCUIApplication` is isolated to the main actor, so the harness adds `@MainActor` to both test classes on the runner. No committed test changed.
- Simless retries a failed test alone and still exits 0 if it then passes. The harness rejects that, along with skipped, excluded and missing tests.

## Fault detection

The native iPhone simulator [caught all six synthetic faults](https://github.com/clemarc/fava/actions/runs/51016052027/job/157519143618), each through the targeted UI test. The Simless run is pending.

## Reliability, supply chain and upkeep

- One of six Simless unit passes took 303 seconds instead of 3 and still reported success without a warning. The tool allows 300 seconds for a test host to answer, then restarts it silently. That matches the delay but is not proven to be the cause.
- Apart from the Settings test, no Simless test failed or needed a retry in the 12 UI passes on the two revisions.
- Simless is Apache-2.0, has no package dependencies and makes no network calls of its own. It is about ten weeks old, 177 of its 225 commits come from one author, and only the latest release gets security fixes. It rewrites binaries, signs them ad hoc and relies on private UIKit and runtime APIs, so an Xcode update can break it.
- It needs no secrets. It adds a pinned revision to review, a 201-line harness and the annotation above.

## Bottlenecks

1. macOS runner supply. By 11:36 UTC on 2026-12-22 GitHub had dropped six required native jobs and five benchmark jobs that never got a runner, citing arm64 capacity. The previous two months had five. The benchmark queue may have added to the waits. Simless needs the same runners, so it does not fix this.
2. The two Dynamic Type tests take a median of 58% of iPhone and 56% of iPad UI time. Each relaunches the app for 12 text sizes.
3. Simulator boot and install takes four to five minutes per job.
4. Repeated runs. 25 PR branches ran native tests on 81 commits, so 56 were not the last commit tested. They used 2,721 macOS minutes, including cancelled and failed jobs.
5. Runs after merge. Main used 384 macOS minutes in 23 native jobs. All 16 merges have the same file tree as the PR head they merged. Three jobs failed, all in [one run](https://github.com/clemarc/fava/actions/runs/49420245931) on source that had passed, and it went green on the fourth attempt. No regression was found.
6. Timing races. `FoundationUITests.swift:93` checks the navigation bar right after a tap, without waiting, and [failed on this PR](https://github.com/clemarc/fava/actions/runs/51016052119/job/157504157962) with unchanged app code. A re-run passed.
7. The 30-minute job limit. Three native jobs on #53 exceeded it. One iPad job had passed 19 of 24 UI tests when it was stopped, and one iPhone job printed nothing for 26 minutes after its unit tests. The third job's log is unavailable.

The earlier [shared-build experiment](https://github.com/clemarc/fava/pull/42) used 36.9 runner-minutes against 32.8 and took longer. It also pointed to simulator startup and UI test variance.
