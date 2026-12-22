# Fava

Fava lets one person browse their running workouts from Apple Health on iPhone and iPad. These are its domain terms. Behavior and scope live in the approved issue or specification.

## Runs

**Source workout**:
A running workout recorded in HealthKit, the authority for its identity, start, duration and distance.
_Avoid_: original run, Health run

**Run**:
Fava's summary of one **source workout**: start, recorded duration and distance when recorded. It keeps the workout's identity, so two runs that look alike stay separate.
_Avoid_: activity, session, exercise

**Saved run**:
A **run** kept on the device after a **read** was saved. It is a historical observation and does not prove that Fava can read the **source workout** now.
_Avoid_: cached run, synced run, imported workout

**Run library**:
The screen listing **saved runs**, newest first.
_Avoid_: feed, history screen, dashboard

**Distance unit**:
The display choice of Device, Kilometres or Miles. It never changes a **run**.
_Avoid_: distance setting, measurement system

## Reads and access

**Access request**:
The person's deliberate request for HealthKit read access to workouts. Completing it does not reveal whether access was granted.
_Avoid_: login, connection, permission granted

**Read**:
One attempt to fetch every running workout Fava can currently access. It ends as nonempty, empty, failed or unavailable.
_Avoid_: sync, import, scan

**Empty read**:
A successful **read** that returned no running workouts. It does not show that access was denied or that workouts were deleted.
_Avoid_: no permission, no runs exist

**Latest read**:
The most recent successful **read** whose result was saved, including an **empty read**. The outcome of the current attempt is separate.
_Avoid_: last sync, current data

## Retained history

Terms from the approved retention contract. Check the current code or issue for what has shipped.

**Run history**:
All **saved runs** retained across **reads** until **local clearing**, including runs missing from the **latest read**.
_Avoid_: cache, backup

**Unobserved run**:
A **saved run** that the **latest read** did not return. The reason is unknown.
_Avoid_: deleted run, stale run, revoked run

**Local clearing**:
The person's confirmed removal of all **run history** from Fava. HealthKit workouts, access and the **distance unit** stay unchanged.
_Avoid_: delete runs, reset, disconnect
