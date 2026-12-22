# Matt Pocock's skills: source and upgrades

Copied from [mattpocock/skills](https://github.com/mattpocock/skills) at commit
[`6634aff3416b6cd9cc6ac825ab68349096ff35eb`](https://github.com/mattpocock/skills/tree/6634aff3416b6cd9cc6ac825ab68349096ff35eb),
reviewed on 2026-12-22. MIT licensed; see [LICENSE](LICENSE). Sessions read the
committed copies in `.agents/skills/` and download nothing.

The [delivery RFC](../../process/lightweight-delivery-rfc.md) named `665a2d0`. For
the skills below, the later pin changes only two setup files: it drops a note
about symlinked instruction files and edits the unused GitLab template.

| Skill | Upstream folder | Why it is here |
| --- | --- | --- |
| `setup-matt-pocock-skills` | `skills/engineering` | Requested. Already run for Fava |
| `grill-with-docs` | `skills/engineering` | Requested |
| `prototype` | `skills/engineering` | Requested |
| `to-spec` | `skills/engineering` | Requested |
| `to-tickets` | `skills/engineering` | Requested |
| `tdd` | `skills/engineering` | Requested |
| `domain-modeling` | `skills/engineering` | Required by `grill-with-docs` |
| `codebase-design` | `skills/engineering` | Referenced by `tdd` for interface questions |
| `grilling` | `skills/productivity` | Required by `grill-with-docs` |

## Fava's changes

[fava.patch](fava.patch) holds every edit to the upstream text:

- Drafts are shown first. Issues are created only when the owner asks, without labels.
- Decisions go in `docs/decisions/`, append-only, with Fava's numbering and status line.
- Prototypes are HTML files kept outside the repository and app code.
- Specs carry acceptance examples and a named test seam, without exhaustive user stories.
- `tdd` accepts the seam approved in the issue, refactors on green and reports only
  tests that ran. Its pointer to the uninstalled `code-review` skill is gone.
- One agent works by default. Parallel designs need an owner request.
- Integration branches, label creation and local ticket files are removed.

## Left out

- `wayfinder` maps work too large for one session. It needs the `research` skill
  and creates, labels, assigns and closes many issues, which adds a second planning
  layer. Reconsider it when an effort cannot be settled in one planning chat.
- `improve-codebase-architecture` starts a sub-agent and builds a report that loads
  Tailwind and Mermaid from a CDN. Fava has 12 app source files, and #53 is changing
  most of them. Reconsider it when a refactor needs a survey; `codebase-design`
  already covers single-interface questions.
- `implement`, `implement-spec`, `code-review`, `pr` and `triage` duplicate or
  conflict with Fava's delivery, review and approval rules.

## Verify

From the repository root, check that the installed files match the reviewed copy:

```sh
sha256sum --check --quiet docs/agents/matt-pocock-skills/SHA256SUMS
```

## Upgrade

Use a governance PR, separate from product work. In Bash, from the repository root:

```sh
SHA=6634aff3416b6cd9cc6ac825ab68349096ff35eb   # replace with the reviewed commit
ENG="setup-matt-pocock-skills grill-with-docs prototype to-spec to-tickets tdd domain-modeling codebase-design"
DOCS="$PWD/docs/agents/matt-pocock-skills"
WORK=$(mktemp -d)

git clone https://github.com/mattpocock/skills "$WORK/src"
git -C "$WORK/src" checkout --detach "$SHA"
mkdir -p "$WORK/a" "$WORK/b"
for s in $ENG; do cp -R "$WORK/src/skills/engineering/$s" "$WORK/a/"; done
cp -R "$WORK/src/skills/productivity/grilling" "$WORK/a/"
cp -R "$WORK/a/." "$WORK/b/"
patch -d "$WORK/b" -p1 < "$DOCS/fava.patch"
```

1. Read the upstream diff between the old and new commits, including any new
   dependency, script or download. Resolve rejected hunks in `$WORK/b`, then delete
   any `.rej` and `.orig` files.
2. Install the result and refresh the records:

   ```sh
   for s in $ENG grilling; do rm -rf ".agents/skills/$s"; cp -R "$WORK/b/$s" .agents/skills/; done
   cp "$WORK/src/LICENSE" "$DOCS/LICENSE"
   (cd "$WORK" && diff -ruN a b | sed -E 's/^((---|\+\+\+) [^\t]+)\t.*/\1/; s/^ $//') > "$DOCS/fava.patch"
   for s in $ENG grilling; do find ".agents/skills/$s" -type f; done | LC_ALL=C sort | xargs sha256sum > "$DOCS/SHA256SUMS"
   ```

3. Update the commit, date and lists above. Run the checks in
   `docs/process/ci-and-agent-verification.md`.

Running this with the current commit must leave the working tree unchanged. To
change Fava's edits without upgrading, use the current commit and edit `$WORK/b`
before step 2. Edits made only in `.agents/skills/` are lost at the next upgrade.
