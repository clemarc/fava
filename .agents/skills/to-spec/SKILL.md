---
name: to-spec
description: "Turn the current conversation into a spec for one GitHub issue, published once the owner approves: no interview, just synthesis of what you've already discussed."
disable-model-invocation: true
---

This skill takes the current conversation context and codebase understanding and produces a spec for one GitHub issue. Do NOT interview the user; just synthesize what you already know. Never fill a gap with your own choice: list each undecided point above the draft for the owner to settle before publication.

Read `docs/agents/issue-tracker.md` and step 1 of `docs/process/issue-delivery.md` first.

## Process

1. Explore the repo to understand the current state of the codebase, if you haven't already. Use the project's domain glossary vocabulary throughout the spec, and respect any ADRs in the area you're touching.

2. Sketch out the seams at which you're going to test the feature. Existing seams should be preferred to new ones. Use the highest seam possible. If new seams are needed, propose them at the highest point you can. The fewer seams across the codebase, the better - the ideal number is one.

Check with the user that these seams match their expectations.

3. Write the spec using the template below. Show the owner the exact title and body, and stop. Drop any section with nothing to say. A small bug needs only the reproduction, expected behavior, exclusions and regression test seam.

4. Create the issue only when the owner tells you to publish that draft. Apply no labels. Publishing is not approval to implement: that is the dated owner comment described in `docs/agents/issue-tracker.md`.

<spec-template>

## Problem Statement

The problem that the user is facing, from the user's perspective.

## Solution

The solution to the problem, from the user's perspective.

## User Stories

A short, numbered list covering each distinct outcome. Each user story should be in the format of:

1. As an <actor>, I want a <feature>, so that <benefit>

<user-story-example>
1. As a mobile bank customer, I want to see balance on my accounts, so that I can make better informed decisions about my spending
</user-story-example>

## Acceptance Examples

Concrete cases the owner can accept or reject, with synthetic data: starting state, action, visible result. Cover failure, empty and unavailable outcomes where they apply. Say which cases need a physical iPhone and iPad.

## Implementation Decisions

A list of implementation decisions that were made. This can include:

- The modules that will be built/modified
- The interfaces of those modules that will be modified
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts
- Specific interactions

Do NOT include specific file paths or code snippets. They may end up being outdated very quickly.

Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it within the relevant decision and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.

## Testing Decisions

A list of testing decisions that were made. Include:

- The agreed test seam, by name
- A description of what makes a good test (only test external behavior, not implementation details)
- Which modules will be tested
- Prior art for the tests (i.e. similar types of tests in the codebase)

## Out of Scope

A description of the things that are out of scope for this spec.

## Further Notes

Any further notes about the feature. Link earlier requirements in `specs/` or decisions in `docs/decisions/` that this changes, and name each superseded clause.

</spec-template>
