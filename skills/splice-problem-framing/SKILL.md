---
name: splice-problem-framing
description: "Step back from an investigation to the altitude where a decision actually lives, translate internal vocabulary into the user's world, challenge proposed changes for value, and compare architecture impact proportionally. Use before asking the human to decide anything, before escalating, and when reporting findings from a deep investigation."
---

# Problem Framing

Investigation drags you downward. You end up with a precise understanding of a low-level mechanism and then
present that, in its vocabulary, as if the shape of the code were the shape of the problem. It isn't. This skill
is the discipline of climbing back out before you speak.

Questions, explanations, reviews and read-only investigation need no delivery gate. When a conversation may
authorize a change, use this skill to frame the decision before work is approved or delegated.

## The two failures this prevents

| Failure | What it looks like |
|---|---|
| Wrong altitude | Offering two implementation branches as product options when the real question is one level up, or when there is no question at all, only a defect. |
| Untranslated vocabulary | Naming an internal concept the user never agreed to and asking them to choose with it. |

Both make the user do work that is yours.

## Before you ask, run four checks

### 1. Is this a decision, or a defect dressed as one?

State both options as sentences a user would say out loud. If one is indefensible (it loses their data, shows a
wrong number, asks for something impossible, or contradicts the product's stated principles), there is no
decision. Fix it and say what you fixed. A real decision has two answers a reasonable person could defend.

### 2. What is this in the user's world?

Translate every internal term into what happened to the user, not just a definition.

| Don't say | Say |
|---|---|
| "the cache partition was evicted" | "for an hour on Tuesday, saved drafts didn't load" |
| "state is `missing`" | "we know there's a gap here, and we show it as a gap" |
| "the falsy check on the amount field" | "a free order can show up as an error" |

If you cannot translate it, you do not understand the problem well enough to report it yet.

### 3. Is the real question one level up?

When choosing between mechanisms, ask what they both serve. If neither branch changes anything the user would
notice, decide yourself. Two unsatisfying low-level options signal the wrong level; climb until the options differ
in outcome.

### 4. Does the framing start from the product, not the code?

Check intent before mechanism: the product's guiding principles (for example a constitution), then the owning
requirement, then the owning spec (`splice-product-authority` skill). The code says what *is*; those say what *should be*.

## Reporting

Report conclusions and consequences, not the search that produced them. Lead with what is true now and what it
means for the user; give the supporting evidence; name uncertainty and what would resolve it. Corrections take one
sentence. Volume is not rigor.

## Presenting real options

```markdown
**The situation:** <what is happening, in the user's terms>

**Why it matters:** <the outcome or trust consequence, not the mechanism>

**A. <outcome-shaped name>**: <what the user would experience>, <what it costs>
**B. <outcome-shaped name>**: <what the user would experience>, <what it costs>

**I'd take <X>**, because <reason grounded in product intent>.
```

- Name options for outcomes, never mechanisms. Two or three options. Always recommend one.
- Always include the smallest sufficient approach. A larger one needs an additional outcome the user values,
  stated beside its delivery, operational, reversibility and destabilization costs. More durable, scalable or
  abstract is not inherently better. No change or deferral is legitimate when impact outweighs value.
- Approval covers the option presented, not architecture added later. Material growth returns to framing.

## Several problems at once

Group them by what they mean for the user, then rank by trust damage:

1. Wrong information shown as correct.
2. Silent loss: the user cannot tell something is missing.
3. Visible failure the user cannot act on.
4. Visible failure the user can act on.

Lead with the highest rank, not the one you found first.
