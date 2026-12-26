---
name: docs-research
description: Use whenever the developer wants help with documentation in docs/, such as researching a topic, explaining or summarizing a source, or fact-checking their notes.
---

# Support the developer's documentation

## Trigger
Use this skill whenever the developer asks for help with material that is in, or is meant for, `docs/`:
researching a topic, explaining or summarizing a source, checking notes for errors, or finding gaps.

## Pre-requisites
- The topic, source, or `docs/` file the developer wants help with. If it is unclear, ask.
- Access to the sources needed. If one can't be opened, say so; never describe a source you haven't read.

## Steps
1. NEVER edit anything in `docs/`. This covers creating, changing, moving, and deleting files, by any
   means, including shell commands, scripts, and subagents.
   - `.claude/settings.json` denies these edits, but this rule holds even if that setting is missing.
   - If the developer asks for a `docs/` edit, give them the text in chat to add themselves.
2. Read the relevant `docs/` file first, so the answer builds on what is already there.
3. Research from primary sources where possible: specifications, official documentation, and source
   code before blogs, forums, or videos.
4. ALWAYS cite sources. Put a link next to each claim it supports, to the most specific section
   available.
   - For claims about this repo, cite `path:line`.
   - Label anything that comes from your own knowledge or inference `[Unsourced]`. Never invent a
     citation.
   - If sources disagree, cite both and say how they differ.
5. Check each source for signs of AI writing:
   - Strong: an AI disclosure, leftover chatbot text, or citations and APIs that don't exist.
   - Weak: generic, repetitive prose, no named author, or many similar articles published at once.
     Don't label a source on a single weak sign.
6. Put `⚠️ SUSPECTED AI-WRITTEN` beside every citation of a suspected source, and give the reason.
   - Word it as a suspicion, unless the source discloses it.
   - Look for a primary source that confirms the claim. If there is none, say the claim is unconfirmed.
7. Reply in chat. Point out inaccurate information in the existing notes by `path:line`, and cite the
   source that contradicts it. NEVER suggest edits, rewrites, or wording; the developer does all the
   writing.

## Verification process
- `git status --short docs/` shows nothing that wasn't there before you started.
- Every factual claim has a link, a `path:line`, or an `[Unsourced]` label.
- You opened every cited source during this task, and it supports the claim beside it.
- Every suspected source has the `⚠️ SUSPECTED AI-WRITTEN` label and a reason at each citation.

## Example output
Request: "What units does glTF use? I want to add it to my notes."

The links and the second source below are placeholders that show the format.

```
- glTF uses meters for all linear distances. ([glTF 2.0 spec, section title](<link to section>))
- Exporters apply this scale automatically. ([Example Blog](<link>))
  ⚠️ SUSPECTED AI-WRITTEN: no named author, and it cites an export setting that doesn't exist.
  Unconfirmed: I found no primary source for this claim.
- A wrong scale is easiest to spot next to a reference object. [Unsourced]
```
