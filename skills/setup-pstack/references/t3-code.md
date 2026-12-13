# pstack in T3 Code

Use this adapter for model selection, child creation, isolation and completion whenever T3 orchestration is present, whichever harness runs the parent. It takes precedence over CLI mappings, Cursor slugs, tool flags and fallback instructions in pstack. The calling skill still defines the work, roles and evidence. Follow the host's permissions and delegation rules.

## Discover once

Look up `orchestrator_capabilities` and `delegate_task`, including deferred or prefixed tools such as `mcp__t3_code__orchestrator_capabilities` and `mcp__t3_code_direct__delegate_task`. Reuse this thread's capabilities or call once before the first T3 delegation. Repeat only after an error or a user-named provider change, per the host. A native model list describes only that harness. A tool failure, a disabled provider and an incomplete catalog are different findings.

Use the returned `structuredContent` for the current environment. Keep `inheritedProviderInstanceId`, `inheritedModel`, `runtimeMode`, `features.appOwnedSubagents` and `providers`. For each instance keep its exact ID, child flags, constraints, runtime modes, omitted count and model IDs with their options. Skip unrelated metadata, credentials and thread IDs. If a catalog is truncated, check `omittedModels`. On an allowed lookup use `search` for a missing requested model, merging hits by instance and exact ID within this thread. Never treat the short list as exhaustive.

The helper [t3_models.py](../scripts/t3_models.py) takes this JSON as a file. Use a private temporary directory, remove it afterwards and never commit the snapshot. A projection containing only the relevant providers and models works for one saved role. For a new proposal use the whole available catalog. Pass JSON as data, never as shell code. The helper runs locally with Python 3.9+ and makes no network calls. If file access or Python is unavailable, apply the same checks directly.

- Require `canRunChildTask` and, across instances, `canRunCrossProviderChildTask`. Respect constraints, inherited runtime and available modes. Show relevant blockers in the provider's own terms. Never change authentication or permissions to make a target fit.
- Keep `providerInstanceId` and `model` together. A label, driver kind, CLI alias or similar model on a different account cannot stand in for that pair. Only use options and typed values advertised on that exact model.
- If T3 orchestration is absent in a standalone CLI, use the skill's original harness instructions. In a T3 session with missing or failing tools, report the gap. Never launch a provider CLI or silently change a requested target.

## Configure with /setup-pstack

Use `~/.agents/pstack-t3.json` across T3 parent harnesses. Leave native rule files alone. On first setup, offer to carry over existing role preferences from the current CLI settings if present. Treat old slugs as hints to match against the catalog and show every change. Preserve list order, repetitions and aliases. Resolve ambiguous instances with the user. On later runs start from the T3 file. Explain newly available models even if the saved panel is full.

1. Show eligible instances and relevant constraints. Explicit requests take precedence over the proposal. If a requested provider cannot run, explain why and leave that choice open. Ask for the budget from setup step 3a, unless supplied. Name the current budget. Use the host's question tool when available.
2. Run the preview below using absolute paths. Omit `--budget` to preserve the current budget. With no settings it proposes all nine roles. It prefers Opus for code and one seat each for Claude, Gemini and GPT when available. Fable can fill a vacant seat. Inherited seats may repeat. Tell the user which models would repeat and where the target effort cannot be set.
3. Show each role, exact instance, model and options. Offer all eligible catalog choices, including other families, and `auto` or `inherit-parent`. Both aliases inherit the current parent at dispatch. The judge pool is an ordered preference list and may be empty. Every other panel entry starts one child. A reasoning budget controls effort, not spend or concurrency.
4. Edit only the temporary draft. Each role is an array, with exactly one entry for a single-model role. Each entry is an alias string or a `delegate_task.target` object containing `providerInstanceId`, `model` and optional `options`. Rerun the preview with `--config` into a **different** file to validate and fill in missing effort. Check stderr. If a pin is stale, show the exact problem and get a replacement choice. Never discard working settings on a failed preview.
5. Confirm the normalized plan with the user. Save only that confirmed file. Report the path. Return to setup steps 7–8. Setup itself launches no tasks. A dry run stops before saving or offering unrelated work.

```sh
# router points to scripts/t3_models.py beside setup-pstack/SKILL.md.
python3 "$router" "$tmp/catalog.json" --budget medium > "$tmp/draft.json"
python3 "$router" "$tmp/catalog.json" --config "$tmp/draft.json" > "$tmp/checked.json"
# After confirmation only
python3 "$router" "$tmp/catalog.json" --config "$tmp/checked.json" --save
```

For example, if advertised, a Claude target can be `{"providerInstanceId":"claudeAgent","model":"claude-opus-5-5","options":{"effort":"high","fastMode":true}}`. Codex may expose `reasoningEffort`, Pi may expose `thinking`, and Antigravity may expose different options or none. Match the budget to the highest advertised level at or below the role's target. Keep model IDs intact. With no helper, use the nine role names from setup step 5. Start primary roles and Gemini panel seats at xhigh, other panel seats and swarm workers at high. Lower one level for medium and two for small. Save a JSON object with `version` 1, `budget` and `roles`, keyed by those role names. Speed options such as `fastMode` and paid service tiers are opt-in. Never infer them from a suffix. If no effort control exists, disclose the provider default.

## Resolve before dispatch

Read the T3 file when choosing a model. Use the role from the calling skill. With no file, preview first and disclose proposed cross-provider routing before sending work. Respect explicit per-task targets over saved roles. To override a role for one run, use a temporary `--config` and leave the saved file alone. Do not apply a second CLI model substitution or effort adjustment.

```sh
python3 "$router" "$tmp/catalog.json" --role 'arena runners'
python3 "$router" "$tmp/catalog.json" --role 'arena cross-judge pool'
```

The output is a list of fragments for child requests. `{}` inherits the parent and still counts as a seat. The judge command selects at most one eligible model from a **different model vendor** than the parent. Pass `--author-model ID` when reviewing work by another model. Opus and Fable share a vendor. Two providers serving GPT also share a vendor. Skip unknown vendors, aliases and unavailable pool members. An empty result means no independent judge. Record the gap and never claim cross-vendor review. A rejected explicit target is a blocker for that seat. Continue independent work and report gaps. Never replace a failed launch with another model without authorization.

## Run and collect

- Follow T3's native routing rule. For an eligible foreground child on the same instance with supported model, options and checkout, use the host's native subagent tool and wait. Use `delegate_task` for another provider, background work, settings the native tool cannot express, extra capacity or a separate checkout. Never pass a foreign model to a native tool. Do not create top-level threads or a Workflow for fan-out.
- For each T3 child, merge one fragment into a fresh request with `task`, the appropriate `role` (e.g. `implementation`, `review`, `test`, `research`) and `isolation`. Inherit permissions. Preserve the exact provider, model and options on native calls too. If they cannot be expressed, use T3. Omit Cursor-only fields. A role label does not enforce read-only access. State write restrictions and check the diff. The child sees the task alone. Include goal, scope, inputs, required evidence, stop conditions and accessible skill paths or the necessary brief. Preserve poteto-mode's worker kickoff when applicable. Keep secrets and unrelated chat content out. Keep nested delegation off unless assigned.
- Use `isolation: "worktree"` for independent writers or repros. T3 prepares it from the parent commit. Never create or switch the child's checkout yourself. Uncommitted changes stay behind. Hand over a scoped patch plus needed untracked inputs or use shared read-only inspection. Verify the intended diff is present before counting coverage. For a different base, arrange the correct parent revision first. Keep shared writes disjoint.
- Keep each `taskId` with its role, target and input revision. Follow the returned `next`. A timeout leaves the child running. Wait for completion notifications, never poll a running task or replace it on timeout. Use `task_status` after completion if needed. Cancel unwanted work by `task_cancel(taskId)`. Start a fresh delegation for each recheck. Follow host limits and bound parallelism to the requested scope.
- Inspect terminal evidence, including executed model when reported, revision, artifacts and verification output. Flag a mismatch, dropout or missing proof as a gap. The parent owns integration and independent verification. For PRs use the host's linking, watch and handback rules. The parent owns watches. Avoid shell polling and watcher children in T3.

## Project history

When a workflow needs context across harnesses, prefer `t3_thread_list` or `t3_thread_search` scoped to the current project, then `t3_thread_read` for the relevant thread and time window. Search can miss results. For an audit, check activity and pagination. Use returned thread links in reports. Never inspect unrelated projects, send raw private transcripts to a different provider without authorization or use thread tools to poll live children. If history is unavailable, identify the gap.
