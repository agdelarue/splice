# Publishing SPLICE

A one-time checklist, run with the human just before SPLICE's repository goes public, after the remaining adoption
fixes. Its single purpose: no trace of the source project anywhere in what becomes public, with every version
unchanged. Tracked files are already clean (the trace guard in `tests/test_plugin.py` checks every tracked file);
three early commit messages and one pull-request description still name the source project.

Every step that changes GitHub settings or rewrites history needs the human's explicit go for that step.

## Until then

- Immutable releases stay **off**: a release published while they are on can never be re-created on a rewritten
  commit. Doctor's `release-tags` check reports this, expectedly, until step 9.
- The tag ruleset stays on: blessing and preview tagging only create tags, so they keep working.

## Checklist

1. **Find what names the source project.** Commit messages across every ref (`git log --all`), issue and pull-request
   titles and bodies, issue and review comments, release names and notes, and tag messages, using the trace guard's
   terms. Expect the three commits whose messages port two source-project contract changes and two source-project
   dispatch changes, and pull request #3's description.
2. **Record every tag.** For each `v*` tag: its name, message, and the commit it points at; for each GitHub Release:
   its tag, title and notes. Keep this list outside the repository until step 11.
3. **Rewrite the commit messages** in a fresh mirror clone with `git filter-repo --message-callback`, replacing each
   source-project mention with "the source project" wording and nothing else. Keep a map of old to new commit IDs
   (filter-repo writes `commit-map`).
4. **Lift the rulesets**, on the human's go: disable `splice default branch` (it blocks force pushes) and
   `splice release tags` (it blocks moving and deleting `v*` tags).
5. **Force-push `main`** from the rewritten clone. Delete every other branch the rewrite left pointing at old commits.
6. **Re-create every tag** on its rewritten commit (through the commit map): same name, same annotated message,
   versions unchanged. Delete the old tag first.
7. **Re-create every GitHub Release** on its re-created tag, with its recorded title and notes. Bump nothing.
8. **Edit the issue and pull-request text** found in step 1, replacing the mentions with source-project wording.
9. **Re-enable the protections**: both rulesets, then immutable releases (`github-setup ruleset --apply` does both).
10. **Verify**:
    - `git log --all` (fresh clone), every issue, pull request, comment, release and tag message: no source-project
      name;
    - the trace guard passes (`make check`);
    - `.github/splice/config.json`'s `spliceVersion` still resolves to its `v<version>` tag, and every SPLICE workflow
      call's `@v<version>` tag exists;
    - doctor reports every check green, `release-tags` included.
11. **Make the repository public**, then discard the recorded list and the old mirror.

Clones made before the rewrite still hold the old commits: re-clone them, never push from them.
