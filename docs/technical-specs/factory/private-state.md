---
type: technical-spec
domain: factory
summary: "The host-only private local state a clone keeps off GitHub, the random identifiers and route references that stand for host bindings in public records, the publication check every publisher runs and the repair tool's preview, apply and journal."
implements: ["PRIV-ASSIGN-1", "PRIV-ASSIGN-2", "PRIV-ASSIGN-3", "PRIV-ASSIGN-6", "PRIV-ROUTE-1", "PRIV-ROUTE-2", "PRIV-ROUTE-6", "PRIV-USAGE-1", "PRIV-USAGE-5", "PRIV-USAGE-7", "PRIV-USAGE-8", "PRIV-USAGE-9", "PRIV-LOCAL-1", "PRIV-LOCAL-2", "PRIV-LOCAL-3", "PRIV-PUB-1", "PRIV-PUB-2", "PRIV-PUB-3", "PRIV-PUB-4", "PRIV-PUB-5", "PRIV-PUB-6", "PRIV-OUT-1", "PRIV-OUT-2", "PRIV-OUT-4", "PRIV-OUT-5", "PRIV-SETUP-2", "PRIV-SETUP-3", "PRIV-COMPAT-1", "PRIV-COMPAT-2", "PRIV-REPAIR-2", "PRIV-REPAIR-6", "PRIV-REPAIR-7", "PRIV-REPAIR-8", "PRIV-REPAIR-9", "PRIV-REPAIR-11", "PRIV-REPAIR-12", "PRIV-REPAIR-15", "PRIV-REPAIR-16", "PRIV-REPAIR-17"]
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
JSON files of exactly three kinds: host bindings (assignment ID to issue, the worktree's absolute Git directory and
branch; route references to issue, kind `assistant` or `lead` and the chat route; this clone's lease IDs), the
repair preview and journal, and preview-only usage detail by acceptance. Nothing in it is authority or a lifecycle
fact; it is never pushed, uploaded or copied into a public record.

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

### PSTATE-STORE-4: Reduction of earlier state

WHEN a command opens private local state holding entries of a kind outside the three above (private references of kind `reply`, `question`, `message` or `delegation`, or a repair inventory holding original bytes), it SHALL delete those entries and verify their removal by readback before any other write, reporting `private_state_reduced: {<kind>: <count>}` on success and refusing with `private-state-unavailable` on failure except for public inspection under PRIV-LOCAL-5.

#### Scenario: store with quoted answers

Given a store holding two `reply` references, one `question` reference, one assignment and the usage detail of one acceptance,
When a Lead runs `status`,
Then the result reports `{"reply": 2, "question": 1}`, the assignment and usage detail remain and no reply or question text is printed.

#### Scenario: deletion fails

Given a store whose `reply` entries cannot be deleted,
When a command that writes a public record runs,
Then it refuses with `private-state-unavailable` and writes nothing.

### PSTATE-STORE-7: Absence must be established

WHEN checking for earlier private state, the command SHALL skip reduction for a missing store only on confirmed absence, treating failure to locate, safely open or verify the store as `private-state-unavailable` subject to the same inspection exception as PSTATE-STORE-4.

#### Scenario: absent directory

Given the private directory is confirmed absent,
When `watch` checks for obsolete entries,
Then there is nothing to reduce and the normal ownership check still applies.

#### Scenario: inaccessible directory

Given the clone cannot determine whether its private directory exists,
When `watch` checks for obsolete entries,
Then it refuses with `private-state-unavailable` before any lease attempt, even for an exact legacy owner.

### PSTATE-STORE-5: Expiry by the sweep

WHEN `clean --apply` reports a target `removed`, it SHALL delete the assignment bindings and route references of that target's issues, leaving their preview-only usage detail and any repair journal.

#### Scenario: removed and partial targets

Given done issue 41 removed and done issue 42 reported `partial`,
When the sweep finishes,
Then issue 41's bindings and routes are deleted and issue 42's remain.

### PSTATE-STORE-6: Usage detail is held only until settled

WHILE the store holds an acceptance's usage detail, the system SHALL delete it only after repair verifies that acceptance's restored usage record or applies a preview whose disposition for it is `decline`.

#### Scenario: verified restoration

Given held detail and an applied restoration whose readback equals the replacement,
When repair records the item verified,
Then the held detail is deleted.

## Identifiers and private references
Status: implemented

Assignment IDs are `asg_` followed by 32 lowercase hex, lease IDs `lease_` followed by 32 lowercase hex and private
references `private:` followed by 32 lowercase hex, each from 16 bytes of the operating system's secure random
source: 128 bits make an accidental collision negligible and a guess infeasible, the same source and length as the
start token. A new private reference stands only for a chat route, of kind `assistant` or `lead`; human decisions are
recorded by their public decision summaries, never by a reference.

### PSTATE-ID-1: Identifiers carry no derived information

The system SHALL draw every assignment ID, lease ID and private reference from fresh secure randomness, never from a hash, encoding or truncation of a path, host, process, login, branch, issue, time or chat route.

#### Scenario: same inputs twice

Given the same issue, worktree and chat route used for two dispatches,
When their private references and assignment IDs are drawn,
Then all of them differ.

### PSTATE-ID-2: References resolve only for their issue

WHEN a command resolves a private reference, it SHALL accept it only when the private local state holds it for the same issue and kind, reporting any other reference as unresolved without guessing a substitute.

#### Scenario: reference from another issue

Given an Assistant route reference recorded for issue 40 cited as the notified Assistant by a pause report on issue 41,
When issue 41's Lead resumes,
Then the reference is reported unresolved and the decision rests on issue 41's public records alone.

#### Scenario: reference of another kind

Given a private reference recorded on issue 41 for its Lead chat route,
When a pause report on issue 41 cites it as the Assistant route it notified,
Then it is reported unresolved and grants nothing.

#### Scenario: reference whose entry was reduced

Given an answer record citing a `reply` reference deleted by the reduction of earlier state,
When its Lead resumes,
Then the reference is reported unresolved and resume is judged from the public answer and amendment records.

## Publication check
Status: implemented

The publication check is one function every publisher calls with the complete content and the field path of each
string, including nested JSON values, Markdown bodies and copied earlier values. It runs the engine categories below
and passes everything else, usage measurements and `https` links included; private contacts in prose, unrelated
project references, raw logs and quoted human questions or replies remain the authoring agent's review
([Public records and private data](../../product-specs/factory/public-records.md#publication-check-for-delivery-records)).

| Category | Content refused |
|---|---|
| `local-path` | A path under a personal home directory (`/home/<name>/` other than a hosted runner's `/home/runner/`, `/Users/<name>/`, `/root/` or a drive-letter `\Users\<name>\`), `~/`, a `file:` URI, and any occurrence of the running user's home directory or the clone's absolute path; other absolute paths (`/usr/bin/python3`, `/tmp/check.log`) pass |
| `chat-route` | A URI whose scheme is not `https`, `http` or `mailto`, and any value recorded as a chat route in private local state |
| `local-identity` | The running host's name, the local user name as a path or `user@host` segment, and a process identifier in a holder or diagnostic field |
| `credential` | A URL with user information, and token formats GitHub documents for its tokens |
| `private-contact` | An email address other than a GitHub no-reply address |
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

### PUBCHECK-3: Repository citations and technical content pass

The publication check SHALL pass `https://github.com/<owner>/<repo>/...` links into the configured repository and SPLICE's repository, other `https` links outside its categories, `#N` references, repository-relative paths, absolute paths outside the `local-path` category, usage measurements, the `asg_`, `lease_`, `private:`, `legacy:` and `withheld:` identifiers and the `agent-host-session://withheld/<32 lowercase hex>` repair placeholder.

#### Scenario: repository-relative path

Given evidence naming `kit/.github/skills/splice-cli/scripts/splice.py` and an issue link of this repository,
When the check runs,
Then it passes.

#### Scenario: runner and system paths

Given a workflow summary naming `/home/runner/work/app/app/report.xml` and `/usr/bin/python3`, run on a host whose user is not `runner`,
When the check runs,
Then it passes.

## Withheld placeholders
Status: implemented

Publishers other than the lifecycle commands account for earlier content that fails the check without republishing
it.

### PUBCHECK-4: Withheld placeholders for earlier content

WHEN a publisher copies an earlier entry that fails the check, or a learnings entry from a record without `reviewed: true` that has no trusted `publishable` verdict, into a publication that must account for it, it SHALL render `withheld:<category>`, or `withheld:unreviewed`, with a link to the source record in place of the whole entry.

#### Scenario: digest entry

Given a learnings entry whose `what` holds a chat route,
When the digest renders it,
Then the page shows `withheld:chat-route` linking the source checkpoint and no part of the entry text.

### PUBCHECK-5: Review verdicts name one entry

WHEN the Assistant runs `assistant --issue N learnings-review --learnings URL --entry K --verdict publishable|withheld [--category CATEGORY]`, the system SHALL write one `learnings-review` record naming that source checkpoint URL, the one-based entry index and the digest of the entry's current text, running the publication check on that text before accepting `publishable`.

#### Scenario: verdict for an entry that fails

Given an earlier learnings checkpoint whose second entry has a home-directory path in its `evidence` text,
When the Assistant requests a `publishable` verdict with `--entry 2`,
Then the command refuses with `unsafe-content` and lists `{"field": "entries[1].evidence", "category": "local-path"}` without the path.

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
request bodies and comments of the configured repository through `gh` and runs the publication check on them. A
preview item is `{url, id, kind, categories, disposition, original, replacement, plan}` where `kind` is `current`,
`history`, `ambiguous`, `unreachable`, `committed`, `usage-restore`, `usage-unavailable` or `usage-nulled`,
`original` and `replacement` are `sha256:` digests of the exact bytes, and `plan` lists each span to change as a JSON
field path or character range of the current bytes with its replacement value; the preview digest is `sha256:` of
the canonical JSON list of items in comment-id order. Only `current` items and `usage-restore` items are ever edited;
the other kinds are reported. The stored preview holds the items, whose plans carry replacement values
(placeholders, `legacy:` ids and decision summaries the human approved, never an original span), withholding
citations as described below, per-issue recovery fingerprints and two
mappings: for each chat route on an issue, the `sha256:` digest of the original route to its placeholder; and for
each start checkpoint on an issue, the `sha256:` digest of its original owner, recorded before any item is edited, so
every later item and a resumed or repeated run replace one original by the same value and still find each record's
start after that start checkpoint is itself repaired. The original bytes and held usage values appear only
in the preview's private output and are recomputed from the current bytes on apply.

Each recovery fingerprint is a `sha256:` digest of what readers derive from an issue's records, not original
text. The local preview carries forward the earlier digests across interruptions. Record edits that together
would not reproduce a stored derivation are held as dependent. An interruption can temporarily leave linked
records inconsistent: while still idle, retry the exact approved preview and verify the final state.

For a quote, `--decide ID=withhold:D,A,E,R` records the human's confirmation of the decision, authority,
effect and reason given, respectively. Each citation is `COMMENT/dotted.field` in a trusted record on that
issue. One field can serve several roles. The plan binds the four field references and their value digests,
not the original text. Each must resolve to nonempty surviving public text, not a placeholder or raw quote.
Plain `withhold` needs a separately approved summary of the same quote on the same event. A planned summary
must be verified in place before any withholding that relies on it. Missing or incomplete support
cannot authorize withholding; changed support invalidates the planned edit.

| Finding | Replacement |
|---|---|
| A legacy `owner` | `legacy:<id>` of the latest start checkpoint at or before the record whose stored original-owner digest equals the digest of that original value, so two starts from the same worktree and branch keep separate ids; an item with no such start is `ambiguous` |
| `acknowledgement.binding.worktree` | `withheld:local-path` |
| A chat link in `dispatch`, `pause`, `answer`, `report`, `approval` or `ack` | `agent-host-session://withheld/<32 lowercase hex>`, drawn fresh per distinct original route on an issue and reused for every occurrence of that route there, so readers that require a chat URI accept it and readers comparing two chat fields find them equal exactly when their originals were |
| `intervention.question`, `report.notification.question` and `answer.quote` | The human's disposition: `keep`, or a decision summary they approved; `withheld:raw-question` or `withheld:raw-reply` only when other confirmed public fields or an approved summary elsewhere state the decision, its authority, its effect and the reason given; no default |
| A failing span inside free text, or a span the human marked protected | `withheld:<category>`, `withheld:human-marked` for a marked span |
| A usage record of schema 2 whose detail this clone holds (`usage-restore`) | The same record with `schema: 1` and the held `model`, `models_used`, `model_calls`, `tokens`, `active_min` and `elapsed_min` added, every other field unchanged; disposition `restore` or `decline`, no default |

Usage measurements, decision summaries, `https` links and absolute paths outside the publication check's categories
are never findings unless the human marks them protected; a credential in a URL and a recorded chat route stay
findings whatever their scheme. The `withheld:`, `legacy:`, `private:` and `agent-host-session://withheld/` values an
earlier repair wrote are repaired spans, not findings, and the publication check passes them; a schema 1 usage record
with `coverage: complete` and a null detailed field was nulled by an earlier repair and is reported as `usage-nulled`,
its measurement missing.

After the verified readback of an edited issue body, repair posts one comment starting with
`<!-- splice-repair:v1 -->` holding `{"issue", "previous", "revision", "preview"}`: the body's earlier and new
contract revisions and the preview digest. Delivery-record readers ignore this marker, so earlier releases are
unaffected; readers of this release treat a trusted attestation as an authorized revision change rather than an
unapproved edit.

### REPAIR-1: Preview digest binds the apply

WHEN `repair --apply --preview DIGEST` runs, it SHALL recompute each item's current original digest and apply only items of `current` kind, and `usage-restore` items whose disposition is `restore`, whose original and replacement digests equal those of the stored preview with that digest, refusing with `preview-stale` when no stored preview has that digest.

#### Scenario: unknown digest

Given a preview digest that no stored preview has,
When `repair --apply` runs,
Then it refuses with `preview-stale` and edits nothing.

#### Scenario: approved restoration passes the apply gate

Given an idle factory and the exact approved preview holding a `usage-restore` item with disposition `restore` and matching held detail,
When repair applies that digest,
Then it rewrites and verifies the record in place, mirrors its measurements and leaves its Budget accounting and the issue's counted spend unchanged.

#### Scenario: restoration left undecided

Given the same preview with that item's disposition unset,
When repair applies that digest,
Then the record is unchanged and the item is reported undecided.

### REPAIR-2: Replacements keep records valid

WHEN repair replaces a span in a delivery record, the resulting comment SHALL remain a well-formed record of the same kind whose state derivation, owner equality, usage measurements, Budget accounting, proof subjects and recorded revisions equal those of the original.

#### Scenario: two starts by the same worktree

Given an issue started, shelved and started again from the same worktree path and branch, so both owners hold the same legacy string,
When repair replaces the owner values across an interrupted run and its resumption, supporting summaries first and otherwise newest records first,
Then records of the first ownership carry the first start's id and records of the second carry the second's, so ownership derives exactly as before and the earlier records stay inert for the later ownership.

#### Scenario: late record from a superseded owner

Given starts by owner A and then, after shelving, owner B, followed by a late record still naming A,
When repair replaces the owner values,
Then the late record carries A's start id and stays inert for B's ownership.

### REPAIR-3: Journal before and after each edit

WHILE `repair --apply` runs, it SHALL persist each item's intent in its private journal, holding only the item's URL, id, original and replacement digests and its plan, before editing it and its verified readback after, a later run editing a journaled item only when its current bytes still equal the preview's original and reporting it stale when they equal neither original nor replacement.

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

### REPAIR-4: Usage restoration binds to the held detail

WHEN repair lists or applies a `usage-restore` item, it SHALL require held detail stored under the record's own acceptance `event` whose `issue` equals the record's and, when both its `models_used` and the record's `credits_used` are recorded, whose per-model credits sum to `credits_used` at the recorded precision, computing the replacement from those held values alone and listing any other schema 2 record as `usage-unavailable` with its missing fields and, for a disagreeing sum, the reason `detail-mismatch`.

#### Scenario: same totals, other acceptance

Given held detail for issue 41's first acceptance and a usage record for its second,
When the preview runs,
Then the second record is `usage-unavailable` and no detail of the first is offered for it.

#### Scenario: per-model credits disagree

Given held detail under the record's acceptance whose per-model credits sum to 412 while the record's `credits_used` is 420,
When the preview runs,
Then the record is `usage-unavailable` with `detail-mismatch`, nothing is offered for publication and the held detail is kept until the human declines it.

#### Scenario: restored record read back

Given an applied `usage-restore` item,
When repair reads the record back,
Then it is schema 1 with the held values and the record's original Budget accounting, and the issue's Project item is mirrored before the item is recorded verified.

### REPAIR-5: Approved summaries bind the digest

WHEN the human approves a decision summary for a quoted question or reply, the system SHALL store that summary text with its item, check it with the publication check and include its digest as the item's replacement, so a changed summary changes the preview digest.

#### Scenario: summary edited after the go

Given a go for a preview digest and a summary changed afterwards,
When repair applies with that digest,
Then no stored preview has it, repair refuses with `preview-stale` and edits nothing.

### REPAIR-6: Body repairs are attested

WHEN repair has verified the readback of an edited issue body, it SHALL post one trusted `splice-repair:v1` attestation naming the previous and new contract revisions and the preview digest before recording the item verified, a resumed run posting a missing attestation without editing the body again.

#### Scenario: closed contract repaired

Given a Done issue whose body repair is verified,
When the attestation is posted and `status` and `card` read the issue,
Then they keep its approval, proof and acceptance on the previous revision and report the body as repaired, not as an unapproved edit.

#### Scenario: interrupted before the attestation

Given a body edited and verified whose attestation was not posted,
When repair runs again with the same preview,
Then it posts the attestation once and does not edit the body.

#### Scenario: attestation by an outside account

Given a `splice-repair:v1` comment by an account outside the trusted authors,
When `status` reads the issue,
Then it is ignored and a body differing from the recorded revision is an unapproved edit.

### REPAIR-7: Chat placeholders keep equality

WHEN repair replaces chat links, it SHALL give every occurrence of one original route on an issue the same `agent-host-session://withheld/` placeholder from its stored mapping and different originals different placeholders, including across resumed and repeated runs.

#### Scenario: pause and answer naming the same Lead chat

Given a legacy pause whose `lead_chat` and a legacy answer whose `source` name the same Lead chat,
When repair replaces both, in two runs,
Then both fields hold the same placeholder and the earlier release's reader still matches the answer to that pause.
