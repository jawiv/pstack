# Running a software factory with pstack and T3 Code

## A first run

Choose a small bug with a deterministic reproduction. Give one agent write access to the fix and give another a separate checkout to verify it. Ask the parent to rerun the proof. This gives you a baseline before paying for a panel.

```text
/setup-pstack dry run. Show my T3 providers and any constraints. Propose a medium
budget. Keep swarm workers on the parent. Use Claude for bug fixes and list
Gemini, GPT and Claude as judge preferences where available. Flag missing targets.
```

Confirm the choices in setup once the listed accounts and models look right. In a project with an existing reproduction, try the following brief.

```text
Fix the failing import test. Reproduce it on the base revision. Give one
implementation worker the failing test and ownership of the importer only.
Have a fresh reviewer from another model vendor verify the exact patch and
try an empty input. Report the revision, commands and failures. No PR or push.
```

A parent switch changes inherited roles and the vendor excluded from Arena judging. Explicit model choices stay pinned. The [adapter](../../skills/setup-pstack/references/t3-code.md) explains how to check the provider, options and actual result. When Antigravity reports an authentication constraint, sign in to that provider in T3 and rerun setup. A Gemini model on another account is a separate choice.

## What to build next

The fork adds routing, validation and instructions for collecting evidence. The controls below are proposals for teams operating larger queues.

### 1. Prove which code each worker saw

[Swarm](../../skills/swarm/SKILL.md) already asks for commit IDs. [Interrogate](../../skills/interrogate/SKILL.md) can also review dirty code. A SHA alone cannot distinguish two patches against the same base.

Add a small, machine-readable record per task alongside the [decision trail](../../skills/show-me-your-work/SKILL.md). Record the task ID, slice, requested and executed target, base SHA, digest of the scoped patch and untracked inputs, artifact location, command, exit code and verdict. Leave unknown fields explicit. Avoid storing raw prompts or secrets. Have the parent reject evidence for the wrong inputs and rerun the command on the integrated change.

**Acceptance check.** Change an uncommitted input after a reviewer starts. The old result should become stale even though HEAD is unchanged.

### 2. Put limits on the whole run

[Setup](../../skills/setup-pstack/SKILL.md) budgets reasoning effort. [Arena](../../skills/arena/SKILL.md) multiplies candidates, [Swarm](../../skills/swarm/SKILL.md) multiplies slices and [Autopilot](../../skills/poteto-mode/playbooks/autopilot-full.md) can multiply both across PRs.

Give the parent a queue with per-provider concurrency limits, a total task limit, a retry allowance and a deadline. Count retries against the same allowance. Leave excess work queued. Distinguish an unavailable provider from a failed implementation. Report unfinished slices explicitly when the limit is reached.

**Acceptance check.** With six slices and a two-worker limit, only two start. A timed-out wait consumes no extra worker. Cancelling the run leaves no replacement tasks.

### 3. Make restarts safe

[Pause safely](../../skills/poteto-mode/playbooks/pause-safely.md) records a checkpoint. [Session pickup](../../skills/poteto-mode/playbooks/session-pickup.md) reconstructs the work. Add stable IDs for each unit of work and persist the handoff before launching another attempt. Reconcile received completions, pending approvals and open PRs against that record before resuming. Keep one owner for externally visible actions.

**Acceptance check.** Interrupt after a child opens a PR, then resume with a different parent provider. The resumed run should recover that PR and continue the pending verification exactly once.

### 4. Measure the value of another model

Use the [Eval playbook](../../skills/poteto-mode/playbooks/eval.md) on representative past defects with known outcomes. Compare a single worker, a worker plus an independent reviewer and a full panel on identical inputs. Blind the grader, rerun the same tests and retain dropouts. Track verified fixes, genuinely new defects found, time to a passing change and cost when the provider exposes it. Report unknown cost as unknown.

**Decision rule.** For each task class, prefer the least expensive setup that meets the quality target. Reserve broader panels for cases where the extra review catches failures that the ordinary path misses.
