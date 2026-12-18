---
type: technical-spec
domain: factory
summary: "The private local state a clone keeps off GitHub, the random identifiers and private references that replace private facts in public records, the publication check every publisher runs and the repair tool's preview, apply and journal."
implements: ["PRIV-ASSIGN-1", "PRIV-ASSIGN-2", "PRIV-ASSIGN-3", "PRIV-ASSIGN-6", "PRIV-ROUTE-1", "PRIV-ROUTE-2", "PRIV-ROUTE-6", "PRIV-USAGE-1", "PRIV-USAGE-5", "PRIV-PUB-1", "PRIV-PUB-2", "PRIV-PUB-3", "PRIV-PUB-4", "PRIV-PUB-5", "PRIV-PUB-6", "PRIV-OUT-1", "PRIV-OUT-2", "PRIV-SETUP-2", "PRIV-SETUP-3", "PRIV-COMPAT-1", "PRIV-COMPAT-2", "PRIV-REPAIR-2", "PRIV-REPAIR-6", "PRIV-REPAIR-7", "PRIV-REPAIR-11", "PRIV-REPAIR-12"]
depends_on: ["docs/product-specs/factory/public-records.md", "docs/technical-specs/factory/delivery-records.md", "docs/technical-specs/factory/command-line.md", "docs/technical-specs/factory/ci-queue.md"]
---

# Private state and publication checks

These contracts realize [Public records and private data](../../product-specs/factory/public-records.md). The public
record shapes that carry the identifiers below are in [Delivery records](delivery-records.md#record-format); the queue
lease that carries a lease ID is in [CI queue](ci-queue.md#queue-step).

## Private local state
Status: implemented

The private local state is the directory `splice/private/` inside the clone's Git common directory
(`git rev-parse --git-common-dir`), shared by every worktree of the clone and never part of a working tree. It holds
JSON files: assignments (assignment ID to issue, the worktree's absolute Git directory and branch), chat routes and
private references (reference to issue, kind and value), detailed usage per acceptance, this clone's lease IDs and the
repair inventory, previews and journal. Nothing in it is authority; it is never pushed, uploaded or copied into a
public record.

### PSTATE-STORE-1: Verified location and permissions

WHEN a command first writes private local state in a clone, it SHALL create the directory with owner-only permissions (`0700`, files `0600` on POSIX) inside the Git common directory and refuse with `private-state-unavailable` if the resolved location is inside a working tree, tracked by Git or not restricted to the current user.

#### Scenario: directory readable by others

Given an existing private state directory readable by other users,
When a command would write a private fact,
Then it refuses with `private-state-unavailable` and writes neither the private fact nor its public record.

### PSTATE-STORE-2: Private before public

WHEN a command records a public record that refers to a private fact, it SHALL first write that private fact and read it back, writing the public record only after the readback succeeds.

#### Scenario: private write fails

Given a `dispatch --assistant LINK` whose private route write fails,
When the command runs,
Then no reservation is written and the result refuses with `private-state-unavailable`.

#### Scenario: private readback fails

Given a private fact written but not read back intact,
When the command continues,
Then it writes no public record and refuses with `private-state-unavailable`.

### PSTATE-STORE-3: Exact worktree match

WHEN a Lead command checks its context, it SHALL compare the issue's current owner assignment ID with the private assignment whose recorded Git directory equals the running worktree's absolute Git directory and whose branch equals its current branch, both compared exactly.

#### Scenario: branch switched in the recorded worktree

Given an assignment recorded for one worktree on branch `agents/41`,
When a Lead command for that issue runs in the same worktree after it switched to another branch,
Then the branch differs and the command refuses with `wrong-context`.

#### Scenario: another worktree with the recorded branch name

Given an assignment recorded for one worktree,
When a Lead command runs in a different worktree whose Git directory differs but whose branch has the recorded name,
Then the Git directory differs and the command refuses with `wrong-context`.

## Identifiers and private references
Status: implemented

Assignment IDs are `asg_` followed by 32 lowercase hex, lease IDs `lease_` followed by 32 lowercase hex and private
references `private:` followed by 32 lowercase hex, each from 16 bytes of the operating system's secure random
source: 128 bits make an accidental collision negligible and a guess infeasible, the same source and length as the
start token.

### PSTATE-ID-1: Identifiers carry no derived information

The system SHALL draw every assignment ID, lease ID and private reference from fresh secure randomness, never from a hash, encoding or truncation of a path, host, process, login, branch, issue, time or chat route.

#### Scenario: same inputs twice

Given the same issue, worktree and chat route used for two dispatches,
When their private references and assignment IDs are drawn,
Then all of them differ.

### PSTATE-ID-2: References resolve only for their issue

WHEN a command resolves a private reference, it SHALL accept it only when the private local state holds it for the same issue and kind, reporting any other reference as unresolved without guessing a substitute.

#### Scenario: reference from another issue

Given a private reference recorded for issue 40 cited by an answer on issue 41,
When issue 41's Lead resumes,
Then the reference is reported unresolved and the decision rests on issue 41's public records alone.

#### Scenario: reference of another kind

Given a private reference recorded on issue 41 for a chat route,
When an answer record on issue 41 cites it as its answer source,
Then it is reported unresolved and grants nothing.

## Publication check
Status: implemented

The publication check is one function every publisher calls with the complete content and the field path of each
string, including nested JSON values, Markdown bodies and copied earlier values. It runs the engine categories below
and passes everything else; private contacts in prose, unrelated project references and raw logs remain the authoring
agent's review ([Public records and private data](../../product-specs/factory/public-records.md#publication-check-for-delivery-records)).

| Category | Content refused |
|---|---|
| `local-path` | An absolute filesystem path (`/` followed by two or more segments outside a URL, a drive-letter path, `~/`, or a `file:` URI), and any occurrence of the running user's home directory or the clone's absolute path |
| `chat-route` | A URI whose scheme is not `https`, `http` or `mailto`, and any value recorded as a chat route in private local state |
| `local-identity` | The running host's name, the local user name as a path or `user@host` segment, and a process identifier in a holder or diagnostic field |
| `credential` | A URL with user information, and token formats GitHub documents for its tokens |
| `private-contact` | An email address other than a GitHub no-reply address |
| `usage-detail` | A model, per-model credit, call, token or minute field in a public usage record or Project field outside a verified private Project |
| `terminal-control` | ANSI escape sequences and other control characters except tab and newline |

### PUBCHECK-1: One check before every send

WHEN any command or workflow is about to send content to GitHub or print a result, it SHALL run the publication check on every string field of that content outside its private output, including copies of earlier values, before the first write.

#### Scenario: second write of a two-write command

Given `close` whose usage record passes but whose report content fails,
When `close` runs,
Then the check fails before the learnings record, the first write, is sent.

### PUBCHECK-2: Refusal names the field, not the value

IF the publication check fails, THEN the command SHALL refuse with `unsafe-content` and a `findings` list of `{field, category}` entries, holding no substring of the failing content.

#### Scenario: path in a nested proof field

Given proof results whose `criteria[1].evidence[0]` holds a home-directory path,
When `proof` runs,
Then the refusal lists `{"field": "criteria[1].evidence[0]", "category": "local-path"}` and nothing of the path.

### PUBCHECK-3: Repository citations pass

The publication check SHALL pass `https://github.com/<owner>/<repo>/...` links into the configured repository and SPLICE's repository, `#N` references, repository-relative paths and the `asg_`, `lease_`, `private:`, `legacy:` and `withheld:` identifiers.

#### Scenario: repository-relative path

Given evidence naming `kit/.github/skills/splice-cli/scripts/splice.py` and an issue link of this repository,
When the check runs,
Then it passes.

## Withheld placeholders
Status: implemented

Publishers other than the lifecycle commands account for earlier content that fails the check without republishing
it.

### PUBCHECK-4: Withheld placeholders for earlier content

WHEN a publisher copies an earlier entry that fails the check, or a learnings entry from a record without `reviewed: true`, into a publication that must account for it, it SHALL render `withheld:<category>`, or `withheld:unreviewed`, with a link to the source record in place of the whole entry.

#### Scenario: digest entry

Given a learnings entry whose `what` holds a chat route,
When the digest renders it,
Then the page shows `withheld:chat-route` linking the source checkpoint and no part of the entry text.

## Legacy owners
Status: implemented

A legacy owner reference is `legacy:` followed by the decimal comment id of the start checkpoint that established an
owner recorded by an earlier release as `<worktree path>#<branch>`.

### PSTATE-LEGACY-1: Legacy owners by start checkpoint

WHEN a new-release command writes a record for an issue whose current owner was recorded in the earlier `<worktree path>#<branch>` form, it SHALL set `owner` to `legacy:<start checkpoint comment id>` after matching that legacy value against the running worktree's absolute path and branch locally.

#### Scenario: legacy owner closes

Given a start checkpoint with id 7823 whose owner is a legacy path and branch matching the running worktree,
When its Lead runs `close` under the new release,
Then the closure records carry `owner: "legacy:7823"` and the readers treat them as that start's owner.

## Repair tool
Status: implemented

`splice.py repair` previews by default and applies with `--apply --preview DIGEST`. Its inventory reads issue and pull
request bodies and comments of the configured repository through `gh`, runs the publication check on them and keeps
items, original bytes and proposed replacements only in private local state. A preview item is `{url, id, kind,
categories, disposition, original, replacement}` where `kind` is `current`, `history`, `ambiguous`, `unreachable` or
`committed`, and `original` and `replacement` are `sha256:` digests of the exact bytes; the preview digest is
`sha256:` of the canonical JSON list of items in comment-id order.

| Original value | Deterministic replacement |
|---|---|
| A legacy `owner` | `legacy:<id>` of the latest start checkpoint at or before the record whose own owner equals that original value; an item with no such start is `ambiguous` |
| `acknowledgement.binding.worktree` | `withheld:local-path` |
| A chat link in `dispatch`, `pause`, `answer`, `report`, `approval` or `ack` | `withheld:chat-route` |
| `intervention.question` and `answer.quote` | `withheld:raw-question` and `withheld:raw-reply` |
| A usage `model`, `models_used`, `model_calls`, `tokens`, `active_min` or `elapsed_min` value | `null` |
| A failing span inside free text | `withheld:<category>` |

### REPAIR-1: Preview digest binds the apply

WHEN `repair --apply --preview DIGEST` runs, it SHALL recompute each item's current original digest and apply only items of `current` kind whose original and replacement digests equal those of the stored preview with that digest, refusing with `preview-stale` when no stored preview has that digest.

#### Scenario: unknown digest

Given a preview digest that no stored preview has,
When `repair --apply` runs,
Then it refuses with `preview-stale` and edits nothing.

### REPAIR-2: Replacements keep records valid

WHEN repair replaces a span in a delivery record, the resulting comment SHALL remain a well-formed record whose state derivation, owner equality, usage totals, proof subjects and recorded revisions equal those of the original.

#### Scenario: two starts by the same worktree

Given an issue started, shelved and started again from the same worktree path,
When repair replaces the owner values,
Then records of the first ownership carry the first start's id and records of the second carry the second's, so ownership derives exactly as before.

#### Scenario: late record from a superseded owner

Given starts by owner A and then, after shelving, owner B, followed by a late record still naming A,
When repair replaces the owner values,
Then the late record carries A's start id and stays inert for B's ownership.

### REPAIR-3: Journal before and after each edit

WHILE `repair --apply` runs, it SHALL persist each item's intent in its private journal before editing it and its verified readback after, a later run editing a journaled item only when its current bytes still equal the preview's original and reporting it stale when they equal neither original nor replacement.

#### Scenario: crash between edit and readback

Given a journal holding an item's intent but no verified readback,
When repair runs again,
Then it reads the item back, records it verified if it equals the replacement and edits it if it still equals the original.

#### Scenario: interrupted item changed externally

Given a journaled intent and an item whose current bytes equal neither the original nor the replacement,
When repair runs again,
Then the item is reported stale and left unchanged.

#### Scenario: journal write fails

Given an item whose intent cannot be persisted in the journal,
When repair would edit it,
Then it edits nothing and stops.
