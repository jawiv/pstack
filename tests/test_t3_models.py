"""Exercise the same command the skills run, without T3, accounts or network."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTER = ROOT / "skills/setup-pstack/scripts/t3_models.py"
POOL = "arena cross-judge pool"
LEVELS = ["low", "medium", "high", "xhigh", "max"]


def provider(instance, driver, model, effort):
    return {
        "providerInstanceId": instance,
        "driverKind": driver,
        "canRunChildTask": True,
        "canRunCrossProviderChildTask": True,
        "models": [{"id": model, "options": [{"id": effort, "values": LEVELS}]}],
    }


class Routing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.settings = self.home / ".agents/pstack-t3.json"
        self.draft = self.home / "draft.json"
        self.codex = provider("codex-main", "codex", "gpt-6.3-astra", "reasoningEffort")
        self.claude = provider("claude-work", "claudeAgent", "claude-opus-5-5", "effort")
        self.claude["models"][0]["options"].append({"id": "fastMode", "values": [True, False]})
        self.google = provider("google-work", "antigravity", "gemini-example", "thinking")
        self.caps = {
            "runtimeMode": "auto",
            "inheritedProviderInstanceId": "codex-main",
            "inheritedModel": "gpt-6.3-astra",
            "features": {"appOwnedSubagents": True},
            "providers": [self.codex, self.claude, self.google],
        }

    def cli(self, *args, config=None, error=None):
        catalog = self.home / "caps.json"
        catalog.write_text(json.dumps(self.caps))
        if config is not None:
            self.draft.write_text(json.dumps(config))
            args = (*args, "--config", self.draft)
        result = subprocess.run(
            [sys.executable, ROUTER, catalog, *args],
            env={**os.environ, "HOME": str(self.home)},
            cwd=self.home,
            check=False,
            capture_output=True,
            text=True,
        )
        self.diagnostics = result.stderr
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertEqual(result.stdout, "")
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        if "--save" not in args:
            return json.loads(result.stdout)

    def test_preview_save_resolve_roundtrip(self):
        self.settings.parent.mkdir()
        native = self.settings.with_name("pstack-models.md")
        native.write_text("bug-fix: inherit-parent\n")
        plan = self.cli("--budget", "medium")
        self.assertFalse(self.settings.exists())
        self.assertEqual(len(plan["roles"]), 9)
        self.assertEqual(
            plan["roles"]["bug-fix"],
            [
                {
                    "providerInstanceId": "claude-work",
                    "model": "claude-opus-5-5",
                    "options": {"effort": "high"},
                }
            ],
        )
        expected = [
            {
                "target": {
                    "providerInstanceId": "claude-work",
                    "model": "claude-opus-5-5",
                    "options": {"effort": "medium"},
                }
            },
            {
                "target": {
                    "providerInstanceId": "google-work",
                    "model": "gemini-example",
                    "options": {"thinking": "high"},
                }
            },
            {
                "target": {
                    "providerInstanceId": "codex-main",
                    "model": "gpt-6.3-astra",
                    "options": {"reasoningEffort": "medium"},
                }
            },
        ]
        self.cli("--save", config=plan)
        self.assertEqual(self.cli(), plan)
        self.assertEqual(self.cli("--role", "interrogate reviewers"), expected)
        self.assertEqual(self.cli("--role", "arena runners"), expected)
        self.assertEqual(native.read_text(), "bug-fix: inherit-parent\n")
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)

    def test_switch_parent_changes_judge_without_rewriting_config(self):
        self.cli("--save", config=self.cli())
        self.assertEqual(self.cli("--role", POOL)[0]["target"]["providerInstanceId"], "claude-work")
        self.caps.update(
            inheritedProviderInstanceId="claude-work", inheritedModel="claude-fable-5-2"
        )
        result = self.cli("--role", POOL)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["target"]["providerInstanceId"], "google-work")
        self.assertEqual(self.cli("--role", POOL, "--author-model", "unknown"), [])
        self.assertEqual(
            self.cli("--role", POOL, "--author-model", "gemini-other")[0]["target"][
                "providerInstanceId"
            ],
            "claude-work",
        )

    def test_different_provider_is_not_a_different_vendor(self):
        pi = provider("pi", "pi", "openai-codex/gpt-other", "thinking")
        self.caps["providers"].append(pi)
        plan = self.cli()
        plan["roles"][POOL] = [
            "auto",
            {"providerInstanceId": "pi", "model": "openai-codex/gpt-other"},
            "inherit-parent",
        ]
        self.assertEqual(self.cli("--role", POOL, config=plan), [])

    def test_disabled_provider_and_truncated_catalog(self):
        self.codex["omittedModels"] = 4
        self.google.update(canRunChildTask=False, constraints=["Provider is not authenticated."])
        self.claude["models"].append({"id": "claude-fable-5-2"})
        panel = self.cli()["roles"]["arena runners"]
        self.assertEqual(
            [t["model"] for t in panel], ["claude-opus-5-5", "gpt-6.3-astra", "claude-fable-5-2"]
        )
        self.assertIn("Provider is not authenticated.", self.diagnostics)
        self.assertIn("catalog is partial", self.diagnostics)
        self.assertNotIn("options", panel[-1])

    def test_no_provider_and_explicit_over_budget_effort(self):
        plan = self.cli("--budget", "medium")
        plan["roles"]["swarm workers"][0]["options"]["effort"] = "xhigh"
        self.cli(config=plan, error="unsupported")
        self.caps["providers"] = []
        self.cli(error="no eligible models")

    def test_unfamiliar_provider_and_model_ids_round_trip(self):
        self.caps["providers"].append(provider("local-team", "custom", "org/v2:latest", "effort"))
        plan = self.cli()
        choice = {"providerInstanceId": "local-team", "model": "org/v2:latest"}
        plan["roles"]["swarm workers"] = [choice]
        result = self.cli("--role", "swarm workers", config=plan)
        self.assertEqual(result, [{"target": {**choice, "options": {"effort": "high"}}}])

    def test_runtime_and_cross_provider_restrictions(self):
        self.codex["canRunCrossProviderChildTask"] = False
        self.google["runtimeModes"] = ["approval-required"]
        self.claude["canRunCrossProviderChildTask"] = False
        panel = self.cli()["roles"]["arena runners"]
        self.assertEqual(panel[0]["providerInstanceId"], "codex-main")
        self.assertEqual(panel[1], "inherit-parent")
        self.assertIn("inherited runtime unsupported", self.diagnostics)
        self.assertIn("cross-provider tasks unavailable", self.diagnostics)
        self.caps["features"]["appOwnedSubagents"] = False
        self.cli(error="disabled")

    def test_stale_target_blocks_only_its_role_and_judge_skips_it(self):
        plan = self.cli()
        self.cli("--save", config=plan)
        self.claude["canRunChildTask"] = False
        self.cli("--role", "bug-fix", error="claude-work/claude-opus-5-5")
        self.assertEqual(self.cli("--role", POOL)[0]["target"]["providerInstanceId"], "google-work")
        self.cli("--save", config=plan, error="absent")
        self.assertEqual(json.loads(self.settings.read_text()), plan)

    def test_preserves_exact_instance_aliases_and_typed_options(self):
        second = provider("claude-other", "claudeAgent", "claude-opus-5-5", "effort")
        self.caps["providers"].append(second)
        plan = self.cli()
        plan["roles"]["bug-fix"][0]["options"]["fastMode"] = True
        plan["roles"]["arena runners"] = [
            "inherit-parent",
            "auto",
            "auto",
            {"providerInstanceId": "claude-other", "model": "claude-opus-5-5"},
        ]
        changed = self.cli("--budget", "small", config=plan)
        self.assertEqual(
            changed["roles"]["bug-fix"][0]["options"], {"effort": "medium", "fastMode": True}
        )
        self.assertEqual(
            self.cli("--role", "arena runners", config=changed),
            [
                {},
                {},
                {},
                {
                    "target": {
                        "providerInstanceId": "claude-other",
                        "model": "claude-opus-5-5",
                        "options": {"effort": "low"},
                    }
                },
            ],
        )
        self.caps["providers"].remove(second)
        self.cli("--role", "arena runners", config=changed, error="claude-other")

    def test_effort_ladder_and_unsupported_options(self):
        self.google["models"][0]["options"][0]["values"] = ["low", "high"]
        plan = self.cli()
        self.assertEqual(plan["roles"]["arena runners"][1]["options"], {"thinking": "high"})
        for invalid in (
            {"effort": "max"},
            {"fastMode": "true"},
            {"fastMode": 1},
            {"reasoningEffort": "low"},
            {"serviceTier": "priority"},
        ):
            with self.subTest(invalid=invalid):
                plan["roles"]["bug-fix"][0]["options"] = invalid
                self.cli(config=plan, error="unsupported")
        self.google["models"][0]["options"][0]["values"] = ["high"]
        self.cli("--budget", "small", error="no supported effort")

    def test_save_requires_complete_checked_settings(self):
        self.cli("--save", error="requires")
        plan = self.cli()
        plan["roles"]["bug-fix"][0].pop("options")
        self.cli("--save", config=plan, error="preview")
        plan["roles"]["bug-fix"] = []
        self.cli("--save", config=plan, error="bug-fix")
        plan["roles"]["bug-fix"] = ["auto", "auto"]
        self.cli("--save", config=plan, error="bug-fix")
        plan["roles"]["bug-fix"] = [
            {
                "model": "claude-opus-5-5",
                "providerInstanceId": "claude-work",
                "runtimeMode": "full-access",
            }
        ]
        self.cli("--save", config=plan, error="T3 target")
        self.assertFalse(self.settings.exists())


if __name__ == "__main__":
    unittest.main()
