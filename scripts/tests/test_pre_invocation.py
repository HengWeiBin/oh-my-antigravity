from __future__ import annotations

import io
import json
import os
import sys
import uuid
from pathlib import Path

# Ensure scripts directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts import pre_invocation
from scripts.hooks.agent_usage_reminder import AgentUsageReminderHook
from scripts.hooks.compaction_todo_preserver import CompactionTodoPreserverHook
from scripts.hooks.engine import (
    CodegraphRecommendationHook,
    HookEngine,
    StopContinuationCommandHook,
    SubagentSkillAutoloaderHook,
)
from scripts.hooks.init_project_dir_replacer import InitProjectDirReplacerHook
from scripts.hooks.keyword_detector import KeywordDetectorHook
from scripts.hooks.models import HookContext, LifecycleEvent
from scripts.hooks.skill_resolver import SkillResolver
from scripts.hooks.todo_continuation_enforcer import TodoContinuationEnforcerHook
from scripts.hooks.utils import StopContinuationState, extract_user_prompt

EXPECTED_EPHEMERAL_MESSAGE = (
    "A `.codegraph` directory and the `codegraph` MCP server are active in this workspace. "
    "You should prioritize using `codegraph_explore` to explore symbols, find call paths, "
    "and understand the codebase architecture in a single round-trip instead of standard grep + read loops."
)


def test_codegraph_recommendation_hook(tmp_path: Path) -> None:
    ws_dir = tmp_path / "workspace"
    ws_dir.mkdir()
    codegraph_dir = ws_dir / ".codegraph"
    codegraph_dir.mkdir()

    mcp_dir = ws_dir / ".gemini" / "antigravity" / "mcp" / "codegraph"
    mcp_dir.mkdir(parents=True)

    hook = CodegraphRecommendationHook()

    # SessionStart recommends codegraph when .codegraph and mcp exist
    ctx0 = HookContext(
        lifecycle=LifecycleEvent.SESSION_START,
        conversation_id="c1",
        cwd=str(ws_dir),
        raw_payload={
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )
    res0 = hook.execute(ctx0)
    assert len(res0.injected_steps) == 1
    assert (
        res0.injected_steps[0]["systemMessage"]["systemMessage"]
        == EXPECTED_EPHEMERAL_MESSAGE
    )

    # When codegraph dir does not exist, no recommendation
    empty_ws = tmp_path / "empty_ws"
    empty_ws.mkdir()
    ctx1 = HookContext(
        lifecycle=LifecycleEvent.SESSION_START,
        conversation_id="c2",
        cwd=str(empty_ws),
        raw_payload={
            "workspacePaths": [str(empty_ws)],
            "cwd": str(empty_ws),
        },
    )
    res1 = hook.execute(ctx1)
    assert len(res1.injected_steps) == 0


def test_subagent_skill_autoloader_hook(tmp_path: Path) -> None:
    ws_dir = tmp_path / "workspace"
    skill_dir = ws_dir / ".agents" / "skills" / "my-test-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("Do testing carefully.", encoding="utf-8")

    artifact_dir = tmp_path / "brain" / "sub-1"
    artifact_dir.mkdir(parents=True)

    resolver = SkillResolver()
    hook = SubagentSkillAutoloaderHook(skill_resolver=resolver)

    ctx_sub = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="sub-1",
        cwd=str(ws_dir),
        user_prompt="Please execute /my-test-skill now",
        artifact_directory_path=str(artifact_dir),
        invocation_num=0,
        raw_payload={
            "isSubagent": True,
            "invocationNum": 0,
            "prompt": "Please execute /my-test-skill now",
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
            "artifactDirectoryPath": str(artifact_dir),
        },
    )
    res_sub = hook.execute(ctx_sub)
    assert len(res_sub.injected_steps) == 1
    assert res_sub.injected_steps[0]["systemMessage"]["systemMessage"] == (
        "<skill-instruction>\nDo testing carefully.\n</skill-instruction>"
    )

    # Subsequent invocationNum=1 or new hook instance in same conversation must NOT re-inject
    ctx_sub_second = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="sub-1",
        cwd=str(ws_dir),
        user_prompt="Please execute /my-test-skill now",
        artifact_directory_path=str(artifact_dir),
        invocation_num=1,
        raw_payload={
            "isSubagent": True,
            "invocationNum": 1,
            "prompt": "Please execute /my-test-skill now",
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
            "artifactDirectoryPath": str(artifact_dir),
        },
    )
    assert hook.execute(ctx_sub_second).injected_steps == []
    fresh_hook = SubagentSkillAutoloaderHook(skill_resolver=resolver)
    assert fresh_hook.execute(ctx_sub_second).injected_steps == []

    # Main agent session should be ignored by subagent autoloader
    ctx_main = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="main-1",
        cwd=str(ws_dir),
        user_prompt="Please execute /my-test-skill now",
        raw_payload={
            "isSubagent": False,
            "prompt": "Please execute /my-test-skill now",
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )
    res_main = hook.execute(ctx_main)
    assert len(res_main.injected_steps) == 0


def test_subagent_skill_autoloader_invocation_guard_and_empty_cid(
    tmp_path: Path,
) -> None:
    ws_dir = tmp_path / "workspace"
    skill_dir = ws_dir / ".agents" / "skills" / "guard-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("Guard instructions.", encoding="utf-8")

    resolver = SkillResolver()

    # invocationNum > 1 skips even if never seen before
    hook_skip = SubagentSkillAutoloaderHook(skill_resolver=resolver)
    ctx_inv2 = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="",
        cwd=str(ws_dir),
        user_prompt="/guard-skill",
        raw_payload={
            "isSubagent": True,
            "invocationNum": 2,
            "prompt": "/guard-skill",
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )
    assert hook_skip.execute(ctx_inv2).injected_steps == []

    # Empty conversation_id without artifactDirectoryPath injects once and deduplicates in-memory
    hook_empty = SubagentSkillAutoloaderHook(skill_resolver=resolver)
    ctx_empty = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="",
        cwd=str(ws_dir),
        user_prompt="/guard-skill",
        raw_payload={
            "isSubagent": True,
            "invocationNum": 1,
            "prompt": "/guard-skill",
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )
    assert len(hook_empty.execute(ctx_empty).injected_steps) == 1
    assert hook_empty.execute(ctx_empty).injected_steps == []

    # Unique conversation_id without artifactDirectoryPath persists to tempdir across hook instances
    unique_cid = f"sub-temp-{uuid.uuid4().hex}"
    temp_state_path = SubagentSkillAutoloaderHook._resolve_state_path(unique_cid, "")
    assert temp_state_path is not None
    try:
        ctx_temp = HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id=unique_cid,
            cwd=str(ws_dir),
            user_prompt="/guard-skill",
            invocation_num=1,
            raw_payload={
                "isSubagent": True,
                "invocationNum": 1,
                "prompt": "/guard-skill",
                "workspacePaths": [str(ws_dir)],
                "cwd": str(ws_dir),
            },
        )
        assert (
            len(
                SubagentSkillAutoloaderHook(skill_resolver=resolver)
                .execute(ctx_temp)
                .injected_steps
            )
            == 1
        )
        assert os.path.isfile(temp_state_path)
        assert (
            SubagentSkillAutoloaderHook(skill_resolver=resolver)
            .execute(ctx_temp)
            .injected_steps
            == []
        )
    finally:
        if os.path.isfile(temp_state_path):
            os.remove(temp_state_path)


def test_compaction_todo_preserver_hook(tmp_path: Path) -> None:
    ws_dir = tmp_path / "workspace"
    plans_dir = ws_dir / ".omo" / "plans"
    plans_dir.mkdir(parents=True)
    (plans_dir / "feature.md").write_text(
        "- [ ] Implement feature\n- [x] Write spec", encoding="utf-8"
    )
    (ws_dir / ".omo" / "boulder.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "active_work_id": "w1",
                "works": {
                    "w1": {
                        "active_plan": ".omo/plans/feature.md",
                        "session_ids": ["codex:c1"],
                        "status": "active",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    hook = CompactionTodoPreserverHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="c1",
        cwd=str(ws_dir),
        raw_payload={
            "invocationNum": 15,
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )
    res = hook.execute(ctx)
    assert len(res.injected_steps) == 1
    assert (
        "COMPACTION TODO PRESERVER"
        in res.injected_steps[0]["systemMessage"]["systemMessage"]
    )
    assert (
        "- [ ] Implement feature"
        in res.injected_steps[0]["systemMessage"]["systemMessage"]
    )


def test_compaction_todo_preserver_hook_ignores_unbound_or_other_session(
    tmp_path: Path,
) -> None:
    ws_dir = tmp_path / "workspace"
    plans_dir = ws_dir / ".omo" / "plans"
    plans_dir.mkdir(parents=True)
    (plans_dir / "feature.md").write_text("- [ ] Implement feature\n", encoding="utf-8")

    hook = CompactionTodoPreserverHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="c1",
        cwd=str(ws_dir),
        raw_payload={
            "invocationNum": 15,
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )

    # Missing boulder.json
    assert hook.execute(ctx).injected_steps == []

    # Boulder bound to a different session
    (ws_dir / ".omo" / "boulder.json").write_text(
        json.dumps(
            {
                "active_plan": ".omo/plans/feature.md",
                "session_ids": ["other-session"],
            }
        ),
        encoding="utf-8",
    )
    assert hook.execute(ctx).injected_steps == []


def test_todo_continuation_enforcer_hook(tmp_path: Path) -> None:
    ws_dir = tmp_path / "workspace"
    plans_dir = ws_dir / ".omo" / "plans"
    plans_dir.mkdir(parents=True)
    (plans_dir / "todo.md").write_text("- [ ] Finish tests", encoding="utf-8")
    (ws_dir / ".omo" / "boulder.json").write_text(
        json.dumps(
            {
                "active_plan": ".omo/plans/todo.md",
                "session_ids": ["conv-1"],
            }
        ),
        encoding="utf-8",
    )

    artifact_dir = tmp_path / "brain" / "conv-1"
    artifact_dir.mkdir(parents=True)

    hook = TodoContinuationEnforcerHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="conv-1",
        cwd=str(ws_dir),
        raw_payload={
            "invocationNum": 4,
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
            "artifactDirectoryPath": str(artifact_dir),
        },
    )
    res = hook.execute(ctx)
    assert len(res.injected_steps) == 1
    assert (
        "TODO CONTINUATION ENFORCER"
        in res.injected_steps[0]["systemMessage"]["systemMessage"]
    )


def test_todo_continuation_enforcer_hook_ignores_unbound_or_other_session(
    tmp_path: Path,
) -> None:
    ws_dir = tmp_path / "workspace"
    plans_dir = ws_dir / ".omo" / "plans"
    plans_dir.mkdir(parents=True)
    (plans_dir / "todo.md").write_text("- [ ] Finish tests", encoding="utf-8")

    artifact_dir = tmp_path / "brain" / "conv-1"
    artifact_dir.mkdir(parents=True)

    hook = TodoContinuationEnforcerHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="conv-1",
        cwd=str(ws_dir),
        raw_payload={
            "invocationNum": 4,
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
            "artifactDirectoryPath": str(artifact_dir),
        },
    )

    # Missing boulder.json
    assert hook.execute(ctx).injected_steps == []

    # Boulder bound to a different session
    (ws_dir / ".omo" / "boulder.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "works": {
                    "w1": {
                        "active_plan": ".omo/plans/todo.md",
                        "session_ids": ["codex:other-conv"],
                        "status": "active",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    assert hook.execute(ctx).injected_steps == []


def test_agent_usage_reminder_hook() -> None:
    hook = AgentUsageReminderHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="c1",
        cwd="/tmp",
        raw_payload={"invocationNum": 5, "isSubagent": False},
    )
    res = hook.execute(ctx)
    assert len(res.injected_steps) == 1
    assert (
        "AGENT USAGE REMINDER"
        in res.injected_steps[0]["systemMessage"]["systemMessage"]
    )


def test_keyword_detector_hook() -> None:
    hook = KeywordDetectorHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="c1",
        cwd="/tmp",
        user_prompt="Let's start with $programming style",
        raw_payload={"prompt": "Let's start with $programming style"},
    )
    res = hook.execute(ctx)
    assert len(res.injected_steps) == 1
    assert (
        "<skill-instruction>" in res.injected_steps[0]["systemMessage"]["systemMessage"]
    )


def test_init_project_dir_replacer_hook(tmp_path: Path) -> None:
    ws_dir = tmp_path / "workspace"
    ws_dir.mkdir()

    hook = InitProjectDirReplacerHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="c1",
        cwd=str(ws_dir),
        user_prompt="/init the project",
        raw_payload={
            "prompt": "/init the project",
            "workspacePaths": [str(ws_dir)],
            "cwd": str(ws_dir),
        },
    )
    res = hook.execute(ctx)
    assert len(res.injected_steps) == 1
    assert (
        "<skill-instruction>" in res.injected_steps[0]["systemMessage"]["systemMessage"]
    )
    assert str(ws_dir) in res.injected_steps[0]["systemMessage"]["systemMessage"]


def test_pre_invocation_runner_delegation(capsys) -> None:
    HookEngine.clear_pipelines()
    input_payload = json.dumps(
        {
            "invocationNum": 5,
            "isSubagent": False,
            "cwd": "/tmp",
        }
    )
    sys.stdin = io.StringIO(input_payload)
    pre_invocation.main()

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert "injectSteps" in output
    assert len(output["injectSteps"]) >= 1


def test_extract_user_prompt_last_user_input() -> None:
    # Given payload with lastUserInput
    payload_direct = {"lastUserInput": "Build the feature now"}
    # When extracted
    res = extract_user_prompt(payload_direct)
    # Then direct value is returned
    assert res == "Build the feature now"

    # Given payload with lastUserInput prioritized over prompt
    payload_priority = {
        "lastUserInput": "Official user turn",
        "prompt": "Old synthetic prompt",
        "transcriptPath": "/invalid/nonexistent.jsonl",
    }
    assert extract_user_prompt(payload_priority) == "Official user turn"

    # Given empty lastUserInput, it falls back to prompt
    payload_fallback = {
        "lastUserInput": "",
        "prompt": "Fallback prompt",
    }
    assert extract_user_prompt(payload_fallback) == "Fallback prompt"


def test_stop_continuation_command_hook_pause_negation_and_resume(
    tmp_path: Path,
) -> None:
    artifact_dir = tmp_path / "brain" / "conv-stop-cmd"
    artifact_dir.mkdir(parents=True)

    hook = StopContinuationCommandHook()

    # Negated / forwarded / quoted mentions must NOT pause continuation
    for ignored_prompt in [
        "don't use /stop-continuation right now",
        "不要使用 /stop-continuation",
        "> /stop-continuation",
        "[REPORT] subagent mentioned /stop-continuation",
    ]:
        res_ignored = hook.execute(
            HookContext(
                lifecycle=LifecycleEvent.PRE_INVOCATION,
                conversation_id="conv-stop-cmd",
                cwd=str(tmp_path),
                user_prompt=ignored_prompt,
                artifact_directory_path=str(artifact_dir),
                raw_payload={
                    "prompt": ignored_prompt,
                    "artifactDirectoryPath": str(artifact_dir),
                },
            )
        )
        assert res_ignored.injected_steps == []
        assert (
            StopContinuationState.is_paused("conv-stop-cmd", str(artifact_dir)) is False
        )

    # Active /stop-continuation sets marker and returns systemMessage
    res_pause = hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id="conv-stop-cmd",
            cwd=str(tmp_path),
            user_prompt="Please /stop-continuation now",
            artifact_directory_path=str(artifact_dir),
            raw_payload={
                "prompt": "Please /stop-continuation now",
                "artifactDirectoryPath": str(artifact_dir),
            },
        )
    )
    assert len(res_pause.injected_steps) == 1
    assert (
        "Continuation paused"
        in res_pause.injected_steps[0]["systemMessage"]["systemMessage"]
    )
    assert StopContinuationState.is_paused("conv-stop-cmd", str(artifact_dir)) is True

    # Negated /ulw-execute does NOT clear marker
    hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id="conv-stop-cmd",
            cwd=str(tmp_path),
            user_prompt="don't run /ulw-execute yet",
            artifact_directory_path=str(artifact_dir),
            raw_payload={
                "prompt": "don't run /ulw-execute yet",
                "artifactDirectoryPath": str(artifact_dir),
            },
        )
    )
    assert StopContinuationState.is_paused("conv-stop-cmd", str(artifact_dir)) is True

    # /ulw-execute clears marker
    res_resume = hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id="conv-stop-cmd",
            cwd=str(tmp_path),
            user_prompt="/ulw-execute",
            artifact_directory_path=str(artifact_dir),
            raw_payload={
                "prompt": "/ulw-execute",
                "artifactDirectoryPath": str(artifact_dir),
            },
        )
    )
    assert res_resume.injected_steps == []
    assert StopContinuationState.is_paused("conv-stop-cmd", str(artifact_dir)) is False

    # /ulw-loop also clears marker
    StopContinuationState.pause("conv-stop-cmd", str(artifact_dir))
    assert StopContinuationState.is_paused("conv-stop-cmd", str(artifact_dir)) is True
    hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id="conv-stop-cmd",
            cwd=str(tmp_path),
            user_prompt="/ulw-loop",
            artifact_directory_path=str(artifact_dir),
            raw_payload={
                "prompt": "/ulw-loop",
                "artifactDirectoryPath": str(artifact_dir),
            },
        )
    )
    assert StopContinuationState.is_paused("conv-stop-cmd", str(artifact_dir)) is False
