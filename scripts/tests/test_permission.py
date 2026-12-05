from __future__ import annotations

import os
import sys

# Ensure scripts path is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.hooks.models import AgentRole
from scripts.hooks.permission import PermissionPolicy


def test_orchestrator_code_edits_denied_or_ask() -> None:
    res = PermissionPolicy.evaluate(
        role=AgentRole.ORCHESTRATOR,
        tool_name="write_to_file",
        target_path="src/app.py",
    )
    assert not res.allowed
    assert res.decision == "ask"
    assert res.reason is not None
    assert "Lead Orchestrator agents do not edit source code directly" in res.reason


def test_orchestrator_allowed_paths() -> None:
    for path in [
        "plans/plan.md",
        ".omo/boulder.json",
        ".agents/hooks.json",
        "task_list.md",
        "docs/spec.md",
    ]:
        res = PermissionPolicy.evaluate(
            role=AgentRole.ORCHESTRATOR,
            tool_name="write_to_file",
            target_path=path,
        )
        assert res.allowed, f"Failed on path: {path}"
        assert res.decision == "allow"


def test_orchestrator_scratch_and_brain_allowed() -> None:
    for path in [
        ".scratch/test.py",
        "C:/Users/test/.gemini/antigravity/brain/conv123/scratch/script.py",
        "brain/conv123/artifact.md",
    ]:
        res = PermissionPolicy.evaluate(
            role=AgentRole.ORCHESTRATOR,
            tool_name="write_to_file",
            target_path=path,
        )
        assert res.allowed, f"Failed on path: {path}"
        assert res.decision == "allow"


def test_worker_restrictions() -> None:
    # Subagent writing to .omo/plans/plan.md should be denied
    res1 = PermissionPolicy.evaluate(
        role=AgentRole.WORKER,
        tool_name="write_to_file",
        target_path=".omo/plans/plan.md",
    )
    assert not res1.allowed
    assert res1.decision == "deny"
    assert res1.reason is not None
    assert "Subagents (workers) are forbidden from modifying .omo/" in res1.reason

    # Subagent writing to .omo/drafts/draft.md should be denied
    res2 = PermissionPolicy.evaluate(
        role=AgentRole.WORKER,
        tool_name="write_to_file",
        target_path=".omo/drafts/draft.md",
    )
    assert not res2.allowed
    assert res2.decision == "deny"

    # Subagent writing to .agents/ should be denied
    res3 = PermissionPolicy.evaluate(
        role=AgentRole.WORKER,
        tool_name="write_to_file",
        target_path=".agents/hooks.json",
    )
    assert not res3.allowed
    assert res3.decision == "deny"

    # Subagent writing to rules/ at plugin/config locations should be denied
    for blocked_rules_path in [
        "rules/oh-my-openagent-rules.md",
        "C:/workspace/.agents/rules/custom.md",
        "C:/Users/me/.gemini/config/plugins/oh-my-antigravity/rules/oh-my-openagent-rules.md",
    ]:
        res_rules = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name="write_to_file",
            target_path=blocked_rules_path,
        )
        assert not res_rules.allowed, f"Expected deny for {blocked_rules_path}"
        assert res_rules.decision == "deny"

    # Subagent writing to .omo/boulder.json should be denied
    for boulder_path in [".omo/boulder.json", "/repo/.omo/boulder.json"]:
        res_boulder = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name="write_to_file",
            target_path=boulder_path,
        )
        assert not res_boulder.allowed, f"Expected deny for {boulder_path}"
        assert res_boulder.decision == "deny"


def test_worker_allowed_paths() -> None:
    # Subagent writing to .omo/notepads/learnings.md should be allowed
    res1 = PermissionPolicy.evaluate(
        role=AgentRole.WORKER,
        tool_name="write_to_file",
        target_path=".omo/notepads/learnings.md",
    )
    assert res1.allowed
    assert res1.decision == "allow"

    # Subagent writing to application rules/ source code should be allowed
    for app_rules_path in ["src/rules/pricing.py", "/app/src/rules/validator.ts"]:
        res2 = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name="write_to_file",
            target_path=app_rules_path,
        )
        assert res2.allowed, f"Expected allow for {app_rules_path}"
        assert res2.decision == "allow"

    # Subagent writing to source code should be allowed
    res3 = PermissionPolicy.evaluate(
        role=AgentRole.WORKER,
        tool_name="write_to_file",
        target_path="src/app.py",
    )
    assert res3.allowed
    assert res3.decision == "allow"


def test_orchestrator_plan_and_task_source_files_require_ask() -> None:
    for code_path in ["src/planner.py", "src/task_runner.ts"]:
        res = PermissionPolicy.evaluate(
            role=AgentRole.ORCHESTRATOR,
            tool_name="write_to_file",
            target_path=code_path,
        )
        assert not res.allowed, f"Expected ask for {code_path}"
        assert res.decision == "ask"


def test_read_tools_always_allowed() -> None:
    for tool in ["view_file", "read_file"]:
        res1 = PermissionPolicy.evaluate(
            role=AgentRole.ORCHESTRATOR,
            tool_name=tool,
            target_path="src/app.py",
        )
        assert res1.allowed
        assert res1.decision == "allow"

        res2 = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name=tool,
            target_path="src/app.py",
        )
        assert res2.allowed
        assert res2.decision == "allow"


def test_orchestrator_write_file_and_edit_file() -> None:
    for tool in ["write_file", "edit_file"]:
        # Blocked on product source code
        res_code = PermissionPolicy.evaluate(
            role=AgentRole.ORCHESTRATOR,
            tool_name=tool,
            target_path="src/app.py",
        )
        assert not res_code.allowed
        assert res_code.decision == "ask"

        # Allowed on docs/plans
        res_doc = PermissionPolicy.evaluate(
            role=AgentRole.ORCHESTRATOR,
            tool_name=tool,
            target_path="plans/plan.md",
        )
        assert res_doc.allowed
        assert res_doc.decision == "allow"


def test_worker_write_file_and_edit_file() -> None:
    for tool in ["write_file", "edit_file"]:
        # Allowed on source code
        res_code = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name=tool,
            target_path="src/app.py",
        )
        assert res_code.allowed
        assert res_code.decision == "allow"

        # Denied on plugin config or plan state
        res_config = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name=tool,
            target_path="hooks.json",
        )
        assert not res_config.allowed
        assert res_config.decision == "deny"

        res_plan = PermissionPolicy.evaluate(
            role=AgentRole.WORKER,
            tool_name=tool,
            target_path=".omo/plans/feature.md",
        )
        assert not res_plan.allowed
        assert res_plan.decision == "deny"
