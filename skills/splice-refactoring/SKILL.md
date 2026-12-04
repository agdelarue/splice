---
name: splice-refactoring
description: "Restructure code without changing its behavior: start from a green baseline, find every reference, move rather than copy, update all callers and prove behavior unchanged. Use when extracting, moving, renaming or splitting modules, or reorganizing code across architectural layers."
---

# Refactoring

A refactoring changes structure, never behavior. When behavior must change too, make it a separate step with its
own tests. Stay inside the contract's boundaries: a tempting refactor outside them is a follow-up proposal, not part
of this diff.

## Before

1. Establish a green baseline through the repository's lint, type and test entrypoints (`splice-local-command`
   skill). Never refactor on red; report a pre-existing failure instead of absorbing it.
2. Check that tests pin the behavior being moved. Where they don't, add characterization tests first.
3. Find every reference to each symbol and path:
   - imports in every form: absolute, relative, aliased, wildcard, and package re-exports;
   - tests importing deep paths, and mocks or patches targeting the old location;
   - string references: configuration, dependency-injection or plugin registrations, reflection, entry points,
     build files, templates, string type annotations, documentation links.
4. Write the plan: old path or name to new path or name, per symbol.

## Steps

1. Create the destination and move the code; do not copy it.
2. Update every reference found, then search again for each variant of the old path and name.
3. Update package re-exports and public API files. Keeping a deprecated alias for external consumers is a contract
   decision, not a default.
4. Run lint and type checks, then the tests. Both must stay green.
5. Delete the old location only after every reference is updated and checks pass. Leave no shims unless the contract
   asks for them.

## Layer moves

Follow the repository's architecture spec and checks when they exist; they override these defaults.

| Moving | Check |
|---|---|
| Into a core or domain layer | No infrastructure dependencies: frameworks, storage, network, I/O. |
| Into an application or service layer | Depends on interfaces, never on concrete adapters. |
| Out of an adapter or integration layer | No vendor-specific types leak inward. |
| Into API or transport schemas | Transport shapes only; no domain models. |

## Pitfalls

- **Dependency cycles**: check that the destination does not already depend on the source.
- **Patch targets**: a mock patches the name where it is looked up, which moves with the code.
- **Persisted names**: serialized type names, schema or migration metadata discovery, message topics, cache keys
  and file formats tie stored data to a name. Renaming them changes behavior and needs a migration plan; it is not
  a refactoring.
- **Generated code**: change the generator or its source, then regenerate; never hand-edit the output.

## Done

- Lint, types and every relevant suite pass through the repository entrypoints, on the same tests as the baseline.
- A search for the old names returns only intended hits.
- The diff reads as moves, not rewrites: version control detects the renames.
- "Behavior unchanged" is proven by the baseline tests, not by narrative.
