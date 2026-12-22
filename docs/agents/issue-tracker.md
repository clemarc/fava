# Issue tracker: GitHub

GitHub Issues on `clemarc/fava` is the only tracker for specs and tickets. Do not
use Linear, `.scratch/` files or any other repository, including
`mattpocock/skills`. [Issue-led delivery](../process/issue-delivery.md) governs
what an issue contains and how it reaches main.

## Writes need the owner

Read issues freely. Create, edit, comment on, label, assign, link or close one
only when the owner asks for that write in the current chat. For a new issue, show
the exact title and body first. Agreement on a plan, a spec or a ticket breakdown
is not permission to publish it. After an ambiguous API response, check whether
the write landed before retrying.

## From draft to approved

1. **Draft**: text in the chat. Nothing exists on GitHub.
2. **Published**: an open issue. It is a proposal and nobody implements it yet.
3. **Approved**: a dated comment preserves the exact approved text. The owner
   writes it, or tells the agent to record their approval and quotes the wording.
   Implementation starts here, on branch `issue/<number>`.

Changed scope or acceptance examples need a new approval comment. No label stands
in for approval. See [triage labels](triage-labels.md).

## Operations

Use the GitHub connector or `gh`. Some Cloud sessions block `gh issue`, which
uses GraphQL. The REST forms below work there.

| Task | Command |
| --- | --- |
| Read | `gh api repos/clemarc/fava/issues/<n>` and `gh api --paginate repos/clemarc/fava/issues/<n>/comments` |
| List open issues, without PRs | `gh api --paginate 'repos/clemarc/fava/issues?state=open' --jq '.[] \| select(.pull_request == null) \| "#\(.number) \(.title)"'` |
| Create | `gh api repos/clemarc/fava/issues -f title='<title>' -F body=@<file>` |
| Comment | `gh api repos/clemarc/fava/issues/<n>/comments -F body=@<file>` |
| Get a database ID | `gh api repos/clemarc/fava/issues/<n> --jq .id` |
| Add a sub-issue | `gh api repos/clemarc/fava/issues/<parent>/sub_issues -F sub_issue_id=<child database ID>` |
| Add a blocker | `gh api repos/clemarc/fava/issues/<n>/dependencies/blocked_by -F issue_id=<blocker database ID>` |

If sub-issues or dependencies are unavailable, write `Part of #<parent>` or
`Blocked by: #<n>` at the top of the child body.

## When a skill refers to the tracker

- **"Publish to the issue tracker"**: show the draft, get the owner's go-ahead, then create the issue.
- **"Fetch the relevant ticket"**: read the body and every comment. The latest owner approval comment controls scope.
- **Pull requests as a request surface**: no.
