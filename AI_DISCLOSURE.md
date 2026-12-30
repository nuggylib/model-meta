# AI Disclosure

This document discloses how AI was leveraged in the development of `model-meta`.

This document was NOT written by AI, and never will be.

## Tl;dr

* **Claude Opus 5.5 was leveraged in the develop of `model-meta` to:**
    * Generate code changes
    * Write unit tests
    * Seek out hard-to-find, human-written documentation sources
* **No documentation is written by AI**
* **No usage of agentic flows or auto-mode**
* **AI tells deveploper "the what"; developer tell's AI "the why"**
* **`model-meta` is a **tool**, not a creative work**

## AI Usage Workflow

The general workflow for how AI was used in implementing the code for
`model-meta` is as follows:

1. Developer sets out to address a concern found in testing, or implement a
   planned feature (DEVELOPER-planned, NOT AI)
2. Developer locates the files to be edited and writes "scaffold code" **by
   hand**
    * Scaffold code is things like stubbed functions and classes and
      prescriptive TODO comments based on what the developer knows is needed
3. Developer prompts AI to review and generate code in response to the new
   changes and TODO comments
4. Every suggestion is manually-reviewed - for each change:
    1. If code change is clear and understood, it's approved
    2. If code change is unclear, developer requests clarification on intent
       (often indicates an error by the AI, or lack of clarity in the prompt)
    3. If code change is outright wrong, reject it with clear and correct
       suggestion
5. Developer prompts AI to commit code in linear fashion
6. DEVELOPER (NOT AI) pushes up the code to the remote
7. DEVELOPER (NOT AI) writes the PR description and QA steps
8. DEVELOPER (NOT AI) manually-reviews the changes prior to merging
9. DEVELOPER (NOT AI) manually QA tests the changes prior to merging
10. Developer merges the code

The intent behind this flow is that the **developer is always driving**. The
flip side is, there is no hiding behind "AI wrote it" as an excuse when
something breaks.

## No AI-written Docs, ever

AI somehow manages to write in a way that is both way too verbose and says
nothing meaningful. I've never seen AI-written docs that don't require a good
deal of manually-parsing to fix. It's better to just write your docs yourself.

All documentation for `model-meta` is human-written. No exceptions.

## No "Agentic" flows, ever

Agentic flows are AI flows that are either entirely, or almost-entirely run
outside of the purview of the developer. Code Factories are an example of this -
they remove the developer from the code far too much and prevent you from
halting the job when errors are being made.

In my unwaivering opinion, AI tools should NEVER be used in agentic flows or in
auto mode. If you aren't frequently rejecting changes, you probably don't
understand what you're doing.

All AI usage in the development of `model-meta` was done entirely in **manual
mode**, meaning every line of change is manually-reviewed by the developer
before being added to the codebase (and usually not without a somewhat-tedious
back-and-forth with the AI).

## "The What" vs "The Why"

In all flows where AI is leveraged, the developer employs a split where **AI
tells them "the what", and they tell AI "the why"**. This split came about
through experience using AI in the developer's day job. Observations:

* "The What" is things like:
    * Finding API/SDK documentation
    * Surfacing implementation examples
    * Parsing large amounts of text for specific items
* "The Why" is things like:
    * Intent behind company business logic
    * Meaning of internal, company-defined statuses
    * Business implications for user account states
    * (For `model-meta`) why glTF was used as the only supported model file type

In every task, the developer should ALWAYS know "the why" of what they are about
to implement as thoroughly and completely as possible.

## `model-meta` is a Tool (Not a Creative Work)

`model-meta` is a tool aimed at assisting creatives in the process of creating
optimized 3D models for use in Godot. Fundamentally, it is a testing tool.

While `model-meta` was built using AI with the intent of assisting creatives,
**the developer of `model-meta` DOES NOT endorse or respect the use of
AI-generated visual artwork of any kind in, partial or in-whole, for user-facing
or production-grade assets.**
