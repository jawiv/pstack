#!/usr/bin/env python3
"""Plan or resolve pstack roles against a supplied T3 Code capability snapshot."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

SETTINGS = Path.home() / ".agents" / "pstack-t3.json"
PRIMARY = ("feature, refactoring", "bug-fix", "perf-issue", "hillclimb", "judgment and prose")
SINGLE = (*PRIMARY, "swarm workers")
POOL = "arena cross-judge pool"
ROLES = (*SINGLE, "arena runners", "interrogate reviewers", POOL)
ALIASES = ("auto", "inherit-parent")
BUDGETS = ("large", "medium", "small")
LEVELS = ("low", "medium", "high", "xhigh")
EFFORT = ("reasoningEffort", "effort", "thinking")


def vendor(model):
    """A driver can serve several vendors, including via a qualified ID."""
    name = (model or "").rsplit("/", 1)[-1].lower().removeprefix("cursor-")
    for prefix, company in (
        ("claude-", "Anthropic"),
        ("gemini-", "Google"),
        ("gpt-", "OpenAI"),
        ("grok-", "xAI"),
    ):
        if name.startswith(prefix):
            return company
    return None


def available(caps):
    if caps.get("features", {}).get("appOwnedSubagents") is False:
        raise ValueError("T3 child tasks are disabled")
    models = {}
    for provider in caps["providers"]:
        instance = provider["providerInstanceId"]
        reason = None
        if provider.get("canRunChildTask") is not True:
            reason = "child tasks unavailable"
        elif (
            instance != caps["inheritedProviderInstanceId"]
            and provider.get("canRunCrossProviderChildTask") is not True
        ):
            reason = "cross-provider tasks unavailable"
        elif (
            provider.get("runtimeModes") is not None
            and caps["runtimeMode"] not in provider["runtimeModes"]
        ):
            reason = "inherited runtime unsupported"
        if reason:
            print(instance, reason, *provider.get("constraints", []), file=sys.stderr)
            continue
        if provider.get("omittedModels"):
            print(instance, "catalog is partial", file=sys.stderr)
        for model in provider["models"]:
            models[instance, model["id"]] = model
    if not models:
        raise ValueError("no eligible models in this T3 snapshot")
    return models


def propose(caps, models):
    """Offer a diverse first setup. Saved choices never enter this ranking."""
    parent = (caps["inheritedProviderInstanceId"], caps.get("inheritedModel"))

    # Prefer upstream defaults, then the current model or a favorite.
    def pick(prefix, default=None):
        matches = [k for k in models if k[1].rsplit("/", 1)[-1].startswith(prefix)]
        if not matches:
            return None
        instance, model = min(
            matches,
            key=lambda k: (
                k[1] != default,
                k != parent,
                not models[k].get("favorite"),
                "/" in k[1],
                k[0] != parent[0],
            ),
        )
        return {"providerInstanceId": instance, "model": model}

    opus = pick("claude-opus-", "claude-opus-5-5")
    gemini = pick("gemini-", "gemini-4-neon")
    gpt = pick("gpt-")
    fable = pick("claude-fable-", "claude-fable-5-2")
    claude = opus or pick("claude-sonnet-") or fable
    pool = [t for t in (claude, gemini, gpt) if t]
    panel = pool.copy()
    if len(panel) < 3 and fable and fable not in panel:
        panel.append(fable)
    while len(panel) < 2:
        panel.append("inherit-parent")
    return {
        **{role: [opus or "inherit-parent"] for role in SINGLE},
        "arena runners": panel,
        "interrogate reviewers": panel,
        POOL: pool,
    }


def effort_levels(role, model, budget):
    # Upstream starts primary jobs and Gemini panel seats one level higher.
    gemini_seat = role not in SINGLE and vendor(model) == "Google"
    baseline = "xhigh" if role in PRIMARY or gemini_seat else "high"
    limit = LEVELS.index(baseline) - BUDGETS.index(budget)
    return LEVELS[: limit + 1]


def target(entry, role, budget, models, rebudget):
    if entry in ALIASES:
        return entry
    if not isinstance(entry, dict) or entry.keys() - {"providerInstanceId", "model", "options"}:
        raise ValueError(f"{role} needs a T3 target or an inheritance alias")
    instance, model = entry.get("providerInstanceId"), entry.get("model")
    if (instance, model) not in models:
        raise ValueError(f"{role} requires {instance}/{model}, absent from eligible catalog")
    spec = models[instance, model]
    allowed = {o["id"]: o["values"] for o in spec.get("options") or []}
    options = entry.get("options", {})
    if not isinstance(options, dict):
        raise TypeError(f"{role} options must be an object")
    options = options.copy()
    effort = next((k for k in EFFORT if k in allowed), None)
    choices = effort_levels(role, model, budget)
    if effort and (rebudget or effort not in options):
        level = next((v for v in reversed(choices) if v in allowed[effort]), None)
        if not level:
            raise ValueError(f"{role} has no supported effort within budget for {model}")
        options[effort] = level
    elif not effort:
        print(model, "uses provider default effort", file=sys.stderr)
    for name, value in options.items():
        if (
            type(value) not in (str, bool)
            or value not in allowed.get(name, [])
            or (name in EFFORT and value not in choices)
        ):
            raise ValueError(f"{role} has unsupported {name}={value!r} for {instance}/{model}")
    result = {"providerInstanceId": instance, "model": model}
    if options:
        result["options"] = options
    return result


def route(caps, config=None, budget=None, role=None, author_model=None):
    models = available(caps)
    if config is None:
        config = {"version": 1, "budget": "large", "roles": propose(caps, models)}
    if (
        not isinstance(config, dict)
        or set(config) != {"version", "budget", "roles"}
        or config["version"] != 1
    ):
        raise ValueError("expected T3 settings version 1 with budget and roles")
    roles = config["roles"]
    if config["budget"] not in BUDGETS or not isinstance(roles, dict) or roles.keys() - set(ROLES):
        raise ValueError("invalid budget or unknown role")
    rebudget = budget is not None and budget != config["budget"]
    budget = budget or config["budget"]
    author = vendor(author_model or caps.get("inheritedModel"))
    result = {}
    for name in [role] if role else ROLES:
        entries = roles.get(name)
        if (
            not isinstance(entries, list)
            or (not entries and name != POOL)
            or (name in SINGLE and len(entries) != 1)
        ):
            raise ValueError(f"missing or invalid choices for {name}")
        choices = []
        for entry in entries:
            if role == POOL:
                judge = vendor(entry.get("model")) if isinstance(entry, dict) else None
                if not author or not judge or author == judge:
                    continue
            try:
                choices.append(target(entry, name, budget, models, rebudget))
            except (ValueError, TypeError) as error:
                if role != POOL:
                    raise
                print(error, file=sys.stderr)
                continue
            if role == POOL:
                break
        result[name] = choices
    if role:
        # An alias occupies a seat but inherits all fields from the parent.
        return [{} if t in ALIASES else {"target": t} for t in result[role]]
    return {"version": 1, "budget": budget, "roles": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path, help="orchestrator_capabilities JSON")
    parser.add_argument("--config", type=Path, help="use this draft instead of saved settings")
    parser.add_argument("--budget", choices=BUDGETS)
    parser.add_argument("--role", choices=ROLES, help="resolve one role for dispatch")
    parser.add_argument("--author-model", help="for cross-judging a different author")
    parser.add_argument("--save", action="store_true", help="install a confirmed draft")
    args = parser.parse_args()
    if args.save and (not args.config or args.role or args.budget):
        parser.error("--save requires a confirmed --config without --role or --budget")
    if args.author_model and args.role != POOL:
        parser.error("--author-model requires the cross-judge pool")
    path = args.config or SETTINGS
    config = None
    if args.config or path.exists():
        config = json.loads(path.read_text())
        if config is None:
            parser.error("empty settings")
    plan = route(
        json.loads(args.catalog.read_text()), config, args.budget, args.role, args.author_model
    )
    data = json.dumps(plan, indent=2) + "\n"
    if args.save:
        if plan != config:
            parser.error("preview the normalized draft and confirm it before saving")
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=SETTINGS.parent, mode="w", delete=False) as tmp:
            tmp.write(data)
        os.replace(tmp.name, SETTINGS)
        print(SETTINGS)
    else:
        sys.stdout.write(data)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"T3 routing failed: {exc}")
