---
name: quality-gates
description: Use before any Contention work leaves a task — before opening a PR, publishing an artifact, sending the PO images/video/builds, or handing a subagent's output onward. Says which specialist reviewers (.claude/agents) must pass the work and how to run them so the review is independent.
---

# Quality gates

Contention is a solo-studio project: one PO and Claude. A studio would have an art director,
tech artist, designer, QA, legal. These gates are those people. **Nothing reaches the PO, `main`
or a published artifact without passing the gates for its kind of work.** The `review` CI job
(Claude PR review) is the last gate, not the only one.

## Which gates

| Work | Required gates | Add when relevant |
|---|---|---|
| `simcore/` code, data schemas, sim bridge | sim-reviewer | tactics-advisor (unit behaviour), player-advocate (feel) |
| Renders, mock-ups, screenshots, materials, building kits | art-director, tech-artist | ip-licence-auditor (any third-party asset or text in shot), player-advocate (if shown to PO) |
| Unreal presentation, VFX, LOD, crowds | tech-artist | art-director |
| Unit AI / movement / combat rules | tactics-advisor, sim-reviewer | player-advocate |
| New asset or data source, downloads, credits | ip-licence-auditor | tech-artist (pipeline) |
| Anything sent to the PO for a decision | player-advocate | the discipline gates above |
| Tools/pipeline scripts (Python, PowerShell) | normal PR review | ip-licence-auditor (if it fetches data) |

## How to run a gate (independence matters)
1. Finish the work and gather **evidence**: image paths, perf numbers, test output, the diff.
2. Launch the reviewer with the Agent tool (`subagent_type` = the agent name). Give it the
   evidence and the target. **Do not give it your own verdict or say what you think is good** —
   a reviewer handed a conclusion tends to confirm it.
3. Run independent gates in parallel (one message, several Agent calls).
4. Act on every finding: fix BLOCKING and WARNING; fix NITPICK or record it as tech debt
   (issue). Re-run the gate after fixes that change what it judged.
5. Record the outcome where the work lands: PR body "Gates" section (gate → verdict →
   what changed), or a line in the artifact/PO message.

## Rules
- Visual work needs **pictures checked**, not data about the pictures (see memory:
  verify-rendering-not-just-data). If the renderer can't produce an image yet, say so; don't
  substitute stats.
- A gate PASS is not permission to skip the PO; it is permission to show the PO.
- If gates disagree (art-director wants volumetrics, tech-artist says over budget), surface the
  trade-off to the PO with a recommendation instead of silently picking.
- When a gate keeps finding the same class of problem, update the producing skill or tool so it
  stops happening (fix the factory, not just the product).
