from __future__ import annotations

import io
import json
import os
import sys

import pytest

# Ensure scripts directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.hooks.engine import BaseHook, HookEngine, HookPipeline
from scripts.hooks.models import HookContext, HookResult, LifecycleEvent


class DummyHook(BaseHook):
    def __init__(self, hook_name: str, result: HookResult) -> None:
        self._name = hook_name
        self._result = result

    @property
    def name(self) -> str:
        return self._name

    def execute(self, context: HookContext) -> HookResult:
        return self._result


class ExceptionHook(BaseHook):
    @property
    def name(self) -> str:
        return "exception_hook"

    def execute(self, context: HookContext) -> HookResult:
        raise RuntimeError("Something failed in hook")


def test_hook_models() -> None:
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="conv-123",
        cwd="/tmp",
        user_prompt="test prompt",
        step_idx=2,
        model_name="claude-3-5-sonnet",
    )
    assert ctx.lifecycle == LifecycleEvent.PRE_INVOCATION
    assert ctx.conversation_id == "conv-123"
    assert ctx.cwd == "/tmp"
    assert ctx.user_prompt == "test prompt"
    assert ctx.tool_name is None
    assert ctx.tool_input == {}
    assert ctx.step_idx == 2
    assert ctx.model_name == "claude-3-5-sonnet"
    assert ctx.tool_error is None

    with pytest.raises(AttributeError):
        ctx.conversation_id = "new-id"  # type: ignore[misc]

    # SessionStart, PostInvocation, and Stop enums
    assert LifecycleEvent.SESSION_START.value == "SessionStart"
    assert LifecycleEvent.POST_INVOCATION.value == "PostInvocation"
    assert LifecycleEvent.STOP.value == "Stop"

    ctx_post = HookContext(
        lifecycle=LifecycleEvent.POST_INVOCATION,
        conversation_id="conv-post",
        cwd="/tmp",
        tool_error="Tool execution timed out",
        raw_payload={"response": {"text": "summary"}},
    )
    assert ctx_post.lifecycle == LifecycleEvent.POST_INVOCATION
    assert ctx_post.tool_error == "Tool execution timed out"
    assert ctx_post.raw_payload == {"response": {"text": "summary"}}
    assert ctx_post.step_idx is None
    assert ctx_post.model_name is None

    ctx_stop = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop",
        cwd="/tmp",
        raw_payload={"stopReason": "completed"},
    )
    assert ctx_stop.lifecycle == LifecycleEvent.STOP
    assert ctx_stop.raw_payload == {"stopReason": "completed"}

    res = HookResult(
        decision="block",
        reason="Tasks still running",
        error_message="Fatal error encountered",
        injected_steps=[{"ephemeralMessage": "hello"}],
        permission_overrides=["ALLOW_RUN_COMMAND"],
        overwrite={"arg_name": "val"},
    )
    assert res.decision == "block"
    assert res.reason == "Tasks still running"
    assert res.error_message == "Fatal error encountered"
    assert res.injected_steps == [{"ephemeralMessage": "hello"}]
    assert res.permission_overrides == ["ALLOW_RUN_COMMAND"]
    assert res.overwrite == {"arg_name": "val"}


def test_hook_pipeline_error_containment() -> None:
    res1 = HookResult(injected_steps=[{"step": 1}])
    res2 = HookResult(injected_steps=[{"step": 2}])

    h1 = DummyHook("h1", res1)
    h_err = ExceptionHook()
    h2 = DummyHook("h2", res2)

    pipeline = HookPipeline([h1, h_err, h2])
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_INVOCATION,
        conversation_id="c1",
        cwd="/app",
    )

    results = pipeline.run(ctx)
    assert len(results) == 2
    assert results[0] == res1
    assert results[1] == res2


def test_hook_engine_default_pipelines() -> None:
    post_inv_pipeline = HookEngine.create_default_pipeline(
        LifecycleEvent.POST_INVOCATION
    )
    assert isinstance(post_inv_pipeline, HookPipeline)
    assert len(post_inv_pipeline.hooks) == 0

    stop_pipeline = HookEngine.create_default_pipeline(LifecycleEvent.STOP)
    assert isinstance(stop_pipeline, HookPipeline)
    assert len(stop_pipeline.hooks) == 1
    assert stop_pipeline.hooks[0].name == "stop_plan_continuation"


def test_hook_engine_build_context_post_invocation_and_stop() -> None:
    post_payload = {
        "conversationId": "conv-post-1",
        "cwd": "/workspace",
        "invocationNum": 2,
        "stepIdx": 5,
        "modelName": "claude-3-5-sonnet",
        "response": {"text": "Model output", "toolCalls": []},
        "usage": {"promptTokens": 100, "completionTokens": 50},
    }
    ctx_post = HookEngine.build_context(LifecycleEvent.POST_INVOCATION, post_payload)
    assert ctx_post.lifecycle == LifecycleEvent.POST_INVOCATION
    assert ctx_post.conversation_id == "conv-post-1"
    assert ctx_post.cwd == "/workspace"
    assert ctx_post.step_idx == 5
    assert ctx_post.model_name == "claude-3-5-sonnet"
    assert ctx_post.raw_payload["response"] == {"text": "Model output", "toolCalls": []}

    snake_payload = {
        "conversation_id": "conv-snake-1",
        "cwd": "/workspace",
        "step_idx": 8,
        "model_name": "gpt-4o",
    }
    ctx_snake = HookEngine.build_context(LifecycleEvent.PRE_INVOCATION, snake_payload)
    assert ctx_snake.conversation_id == "conv-snake-1"
    assert ctx_snake.step_idx == 8
    assert ctx_snake.model_name == "gpt-4o"

    stop_payload = {
        "conversationId": "conv-stop-1",
        "cwd": "/workspace",
        "stopReason": "completed",
        "transcriptPath": "/tmp/transcript.jsonl",
    }
    ctx_stop = HookEngine.build_context(LifecycleEvent.STOP, stop_payload)
    assert ctx_stop.lifecycle == LifecycleEvent.STOP
    assert ctx_stop.conversation_id == "conv-stop-1"
    assert ctx_stop.cwd == "/workspace"
    assert ctx_stop.raw_payload["stopReason"] == "completed"
    assert ctx_stop.step_idx is None
    assert ctx_stop.model_name is None


def test_hook_engine_run_pre_invocation(capsys: pytest.CaptureFixture[str]) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(injected_steps=[{"ephemeralMessage": "step 1"}])
    res2 = HookResult(injected_steps=[{"ephemeralMessage": "step 2"}])

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_INVOCATION, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-456",
            "cwd": "/workspace",
            "prompt": "do something",
        }
    )
    input_stream = io.StringIO(input_json)

    exit_code = HookEngine.run(LifecycleEvent.PRE_INVOCATION, input_stream)
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert "injectSteps" in output
    assert len(output["injectSteps"]) == 2
    assert output["injectSteps"][0] == {"ephemeralMessage": "step 1"}
    assert output["injectSteps"][1] == {"ephemeralMessage": "step 2"}


def test_hook_engine_run_post_invocation_decision_and_steps(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(
        decision="force_continue",
        injected_steps=[{"ephemeralMessage": "continue loop"}],
    )
    res2 = HookResult(injected_steps=[{"ephemeralMessage": "additional step"}])

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.POST_INVOCATION, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-post-2",
            "cwd": "/workspace",
            "response": {"text": "Model output"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.POST_INVOCATION, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert "decision" not in output
    assert output["terminationBehavior"] == "force_continue"
    assert output["injectSteps"] == [
        {"ephemeralMessage": "continue loop"},
        {"ephemeralMessage": "additional step"},
    ]


def test_hook_engine_run_post_invocation_terminate(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res = HookResult(decision="terminate")
    pipeline = HookPipeline([DummyHook("term_hook", res)])
    HookEngine.set_pipeline(LifecycleEvent.POST_INVOCATION, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-post-3",
            "cwd": "/workspace",
            "response": {"text": "Stopping here"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.POST_INVOCATION, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {"terminationBehavior": "terminate"}


def test_hook_engine_run_post_invocation_empty(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    pipeline = HookPipeline([DummyHook("noop_hook", HookResult())])
    HookEngine.set_pipeline(LifecycleEvent.POST_INVOCATION, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-post-4",
            "cwd": "/workspace",
            "response": {"text": "Clean response"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.POST_INVOCATION, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {}


def test_hook_engine_run_stop_empty(capsys: pytest.CaptureFixture[str]) -> None:
    HookEngine.clear_pipelines()

    pipeline = HookPipeline([DummyHook("stop_hook", HookResult())])
    HookEngine.set_pipeline(LifecycleEvent.STOP, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-stop-2",
            "cwd": "/workspace",
            "stopReason": "completed",
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {}


def test_hook_engine_run_stop_continue_with_reason(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res = HookResult(decision="continue", reason="Custom unfinished tasks reason")
    pipeline = HookPipeline([DummyHook("stop_hook", res)])
    HookEngine.set_pipeline(LifecycleEvent.STOP, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-stop-3",
            "cwd": "/workspace",
            "terminationReason": "model_stop",
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {
        "decision": "continue",
        "reason": "Custom unfinished tasks reason",
    }


def test_hook_engine_run_stop_continue_default_reason(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res = HookResult(decision="continue", reason=None)
    pipeline = HookPipeline([DummyHook("stop_hook", res)])
    HookEngine.set_pipeline(LifecycleEvent.STOP, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-stop-4",
            "cwd": "/workspace",
            "terminationReason": "model_stop",
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {"decision": "continue", "reason": "Tasks incomplete"}


def test_hook_engine_run_pre_tool_use_allow_and_deny(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res_allow = HookResult(decision="allow")
    res_deny = HookResult(decision="deny", reason="Unauthorized file access")

    pipeline = HookPipeline(
        [DummyHook("allow_hook", res_allow), DummyHook("deny_hook", res_deny)]
    )
    HookEngine.set_pipeline(LifecycleEvent.PRE_TOOL_USE, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-789",
            "tool_name": "write_to_file",
            "tool_input": {"TargetFile": "rules.json"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.PRE_TOOL_USE, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["decision"] == "deny"
    assert output["reason"] == "Unauthorized file access"


def test_hook_engine_run_post_tool_use(capsys: pytest.CaptureFixture[str]) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(additional_context="Warning 1")
    res2 = HookResult(additional_context="Warning 2")

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.POST_TOOL_USE, pipeline)

    input_json = json.dumps({"tool_name": "invoke_subagent"})

    exit_code = HookEngine.run(LifecycleEvent.POST_TOOL_USE, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {}
    assert "Warning 1\n\nWarning 2" in captured.err


def test_hook_engine_empty_and_malformed_input(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()
    HookEngine.set_pipeline(LifecycleEvent.PRE_INVOCATION, HookPipeline([]))
    HookEngine.set_pipeline(LifecycleEvent.POST_INVOCATION, HookPipeline([]))
    HookEngine.set_pipeline(LifecycleEvent.PRE_TOOL_USE, HookPipeline([]))
    HookEngine.set_pipeline(LifecycleEvent.STOP, HookPipeline([]))

    # Empty stream - PRE_INVOCATION
    exit_code = HookEngine.run(LifecycleEvent.PRE_INVOCATION, io.StringIO(""))
    assert exit_code == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"injectSteps": []}

    # Empty stream - POST_INVOCATION
    exit_code = HookEngine.run(LifecycleEvent.POST_INVOCATION, io.StringIO(""))
    assert exit_code == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {}

    # Empty stream - STOP
    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(""))
    assert exit_code == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {}

    # Malformed JSON - PRE_TOOL_USE
    exit_code = HookEngine.run(
        LifecycleEvent.PRE_TOOL_USE, io.StringIO("{invalid json")
    )
    assert exit_code == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"decision": "allow"}


def test_hook_engine_run_pre_tool_use_permission_overrides(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(
        decision="allow", permission_overrides=["ALLOW_WRITE", "ALLOW_READ"]
    )
    res2 = HookResult(permission_overrides=["ALLOW_EXEC"])

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_TOOL_USE, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-overrides-1",
            "tool_name": "run_command",
            "tool_input": {"CommandLine": "ls"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.PRE_TOOL_USE, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["decision"] == "allow"
    assert output["permissionOverrides"] == ["ALLOW_WRITE", "ALLOW_READ", "ALLOW_EXEC"]


def test_hook_engine_run_pre_tool_use_deny_with_permission_overrides(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res = HookResult(
        decision="deny",
        reason="Admin policy blocked",
        permission_overrides=["ALLOW_READ"],
    )

    pipeline = HookPipeline([DummyHook("deny_hook", res)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_TOOL_USE, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-overrides-2",
            "tool_name": "write_to_file",
            "tool_input": {"TargetFile": "/etc/passwd"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.PRE_TOOL_USE, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["decision"] == "deny"
    assert output["reason"] == "Admin policy blocked"
    assert output["permissionOverrides"] == ["ALLOW_READ"]


def _write_boulder(
    ws_dir: str,
    data: dict,
) -> None:
    omo_dir = os.path.join(ws_dir, ".omo")
    os.makedirs(omo_dir, exist_ok=True)
    with open(os.path.join(omo_dir, "boulder.json"), "w", encoding="utf-8") as f:
        json.dump(data, f)


def test_stop_plan_continuation_hook_with_uncompleted_plan(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "feature_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("# Task\n- [ ] Unfinished task 1\n- [x] Finished task 2\n")

    _write_boulder(
        ws_dir,
        {
            "schema_version": 2,
            "active_work_id": "w1",
            "works": {
                "w1": {
                    "active_plan": ".omo/plans/feature_plan.md",
                    "session_ids": ["conv-stop-test"],
                    "status": "active",
                }
            },
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-test",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision == "continue"
    assert result.reason is not None
    assert "incomplete task" in result.reason
    assert "feature_plan.md" in result.reason


def test_stop_plan_continuation_hook_when_all_completed(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "done_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("# Task\n- [x] Finished task 1\n- [x] Finished task 2\n")

    _write_boulder(
        ws_dir,
        {
            "active_plan": ".omo/plans/done_plan.md",
            "session_ids": ["conv-stop-test-2"],
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-test-2",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_non_model_stop(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "feature_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("- [ ] Unfinished task 1\n")

    _write_boulder(
        ws_dir,
        {
            "active_plan": ".omo/plans/feature_plan.md",
            "session_ids": ["conv-stop-test-3"],
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-test-3",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "user_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_not_fully_idle(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "feature_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("- [ ] Unfinished task 1\n")

    _write_boulder(
        ws_dir,
        {
            "active_plan": ".omo/plans/feature_plan.md",
            "session_ids": ["conv-stop-test-4"],
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-test-4",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": False,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_no_plans(tmp_path: pytest.TempPathFactory) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-test-5",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_no_tool_call(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "feature_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("# Task\n- [ ] Unfinished task\n")

    _write_boulder(
        ws_dir,
        {
            "active_plan": ".omo/plans/feature_plan.md",
            "session_ids": ["conv-stop-no-tool-call"],
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-no-tool-call",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "NO_TOOL_CALL",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision == "continue"
    assert result.reason is not None
    assert "incomplete task" in result.reason
    assert "treat that refusal as final" in result.reason


def test_stop_plan_continuation_hook_continuation_active(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "feature_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("# Task\n- [ ] Unfinished task\n")

    _write_boulder(
        ws_dir,
        {
            "active_plan": ".omo/plans/feature_plan.md",
            "session_ids": ["conv-stop-ca-1", "conv-stop-ca-2"],
        },
    )

    hook = StopPlanContinuationHook()
    # Test payload.get("continuationActive") is True
    ctx1 = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-ca-1",
        cwd=ws_dir,
        continuation_active=True,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "continuationActive": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )
    assert hook.execute(ctx1).decision is None

    # Test context.continuation_active is True even if payload lacks it
    ctx2 = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-ca-2",
        cwd=ws_dir,
        continuation_active=True,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )
    assert hook.execute(ctx2).decision is None


def test_stop_plan_continuation_hook_in_progress_tasks(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    plan_file = os.path.join(plans_dir, "wip_plan.md")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write("# Task\n- [~] In progress task\n")

    _write_boulder(
        ws_dir,
        {
            "schema_version": 2,
            "active_work_id": "w-wip",
            "works": {
                "w-wip": {
                    "active_plan": ".omo/plans/wip_plan.md",
                    "session_ids": ["codex:conv-stop-wip"],
                    "status": "active",
                }
            },
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-wip",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision == "continue"
    assert result.reason is not None
    assert "incomplete task" in result.reason
    assert "wip_plan.md" in result.reason


def test_stop_plan_continuation_hook_review_file_exclusion(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    reviews_dir = os.path.join(plans_dir, "reviews")
    os.makedirs(reviews_dir, exist_ok=True)

    # Put unchecked item in -review.md
    with open(os.path.join(plans_dir, "feature-review.md"), "w", encoding="utf-8") as f:
        f.write("- [ ] Review feedback\n")
    # Put unchecked item in .review.md
    with open(os.path.join(plans_dir, "code.review.md"), "w", encoding="utf-8") as f:
        f.write("- [ ] Review feedback\n")
    # Put unchecked item inside reviews subfolder
    with open(os.path.join(reviews_dir, "momus.md"), "w", encoding="utf-8") as f:
        f.write("- [ ] Review feedback\n")

    _write_boulder(
        ws_dir,
        {
            "schema_version": 2,
            "works": {
                "r1": {
                    "active_plan": ".omo/plans/feature-review.md",
                    "session_ids": ["conv-stop-review-exclude"],
                    "status": "active",
                },
                "r2": {
                    "active_plan": ".omo/plans/code.review.md",
                    "session_ids": ["conv-stop-review-exclude"],
                    "status": "active",
                },
            },
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-review-exclude",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_ignores_unbound_without_boulder(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    with open(os.path.join(plans_dir, "unrelated.md"), "w", encoding="utf-8") as f:
        f.write("- [ ] Unfinished task in unrelated plan\n")

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-no-boulder",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_ignores_different_conversation_id(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    with open(os.path.join(plans_dir, "other_session.md"), "w", encoding="utf-8") as f:
        f.write("- [ ] Unfinished task\n")

    _write_boulder(
        ws_dir,
        {
            "schema_version": 2,
            "active_work_id": "w1",
            "works": {
                "w1": {
                    "active_plan": ".omo/plans/other_session.md",
                    "session_ids": ["codex:other-conv-id"],
                    "status": "active",
                }
            },
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="my-conv-id",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_ignores_completed_boulder_status(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    os.makedirs(plans_dir, exist_ok=True)
    with open(os.path.join(plans_dir, "completed_work.md"), "w", encoding="utf-8") as f:
        f.write("- [ ] Unchecked optional note\n")

    _write_boulder(
        ws_dir,
        {
            "schema_version": 2,
            "active_work_id": "w1",
            "works": {
                "w1": {
                    "active_plan": ".omo/plans/completed_work.md",
                    "session_ids": ["conv-completed"],
                    "status": "completed",
                }
            },
        },
    )

    hook = StopPlanContinuationHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-completed",
        cwd=ws_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
        },
    )

    result = hook.execute(ctx)
    assert result.decision is None


def test_stop_plan_continuation_hook_schemas_and_prefixed_session_ids(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    hook = StopPlanContinuationHook()

    # Schema v1 with unprefixed and prefixed session_ids
    ws_v1 = os.path.join(str(tmp_path), "v1")
    os.makedirs(os.path.join(ws_v1, ".omo", "plans"), exist_ok=True)
    with open(
        os.path.join(ws_v1, ".omo", "plans", "v1_plan.md"), "w", encoding="utf-8"
    ) as f:
        f.write("- [ ] V1 task\n")
    _write_boulder(
        ws_v1,
        {
            "active_plan": ".omo/plans/v1_plan.md",
            "session_ids": ["antigravity:conv-v1"],
        },
    )
    res_v1 = hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.STOP,
            conversation_id="conv-v1",
            cwd=ws_v1,
            raw_payload={
                "terminationReason": "model_stop",
                "fullyIdle": True,
                "cwd": ws_v1,
            },
        )
    )
    assert res_v1.decision == "continue"
    assert res_v1.reason is not None
    assert "v1_plan.md" in res_v1.reason

    # Schema v2 with codex:<cid> and worktree_path
    ws_v2 = os.path.join(str(tmp_path), "v2")
    wt_v2 = os.path.join(str(tmp_path), "v2_worktree")
    os.makedirs(os.path.join(wt_v2, ".omo", "plans"), exist_ok=True)
    with open(
        os.path.join(wt_v2, ".omo", "plans", "v2_plan.md"), "w", encoding="utf-8"
    ) as f:
        f.write("- [ ] V2 task\n")
    _write_boulder(
        ws_v2,
        {
            "schema_version": 2,
            "active_work_id": "w2",
            "works": {
                "w2": {
                    "active_plan": ".omo/plans/v2_plan.md",
                    "session_ids": ["codex:conv-v2"],
                    "status": "active",
                    "worktree_path": wt_v2,
                }
            },
        },
    )
    res_v2 = hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.STOP,
            conversation_id="conv-v2",
            cwd=ws_v2,
            raw_payload={
                "terminationReason": "model_stop",
                "fullyIdle": True,
                "cwd": ws_v2,
            },
        )
    )
    assert res_v2.decision == "continue"
    assert res_v2.reason is not None
    assert "v2_plan.md" in res_v2.reason


def test_hook_engine_run_session_start(capsys: pytest.CaptureFixture[str]) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(
        injected_steps=[
            {"systemMessage": {"systemMessage": "Repo guideline", "metadata": {"v": 1}}}
        ]
    )
    res2 = HookResult(injected_steps=[{"ephemeralMessage": "Welcome to session"}])

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.SESSION_START, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-session-start-1",
            "cwd": "/workspace",
            "workspacePaths": ["/workspace"],
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.SESSION_START, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": "Repo guideline",
                    "metadata": {"v": 1},
                }
            },
            {"ephemeralMessage": "Welcome to session"},
        ]
    }


def test_hook_engine_run_session_start_empty(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()
    default_pipeline = HookEngine.create_default_pipeline(LifecycleEvent.SESSION_START)
    assert isinstance(default_pipeline, HookPipeline)
    assert len(default_pipeline.hooks) == 1
    assert default_pipeline.hooks[0].name == "codegraph_recommendation"

    HookEngine.set_pipeline(LifecycleEvent.SESSION_START, default_pipeline)

    exit_code = HookEngine.run(LifecycleEvent.SESSION_START, io.StringIO(""))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {"injectSteps": []}


def test_hook_engine_pre_tool_use_sequential_overwrite_merge(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(
        decision="allow",
        overwrite={"CommandLine": "echo first", "Timeout": 10, "Flag": False},
    )
    res2 = HookResult(
        decision="allow",
        overwrite={"CommandLine": "echo second", "Flag": True, "Extra": "added"},
    )

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_TOOL_USE, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-overwrite-1",
            "tool_name": "run_command",
            "tool_input": {"CommandLine": "echo original"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.PRE_TOOL_USE, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["decision"] == "allow"
    assert output["overwrite"] == {
        "CommandLine": "echo second",
        "Timeout": 10,
        "Flag": True,
        "Extra": "added",
    }


def test_hook_engine_pre_tool_use_decision_arbitration_hierarchy() -> None:
    # Priority: deny / deny_unless_prior_grant > force_ask > ask > auto_approve > allow

    # 1. deny beats ask
    HookEngine.clear_pipelines()
    p_deny_ask = HookPipeline(
        [
            DummyHook("h_ask", HookResult(decision="ask", reason="Please confirm")),
            DummyHook(
                "h_deny", HookResult(decision="deny", reason="Blocked by policy")
            ),
        ]
    )
    out = HookEngine.serialize_output(
        LifecycleEvent.PRE_TOOL_USE,
        p_deny_ask.run(HookContext(LifecycleEvent.PRE_TOOL_USE, "c1", "/tmp")),
    )
    assert out["decision"] == "deny"
    assert out["reason"] == "Blocked by policy"

    # 2. deny_unless_prior_grant beats force_ask
    p_grant_force = HookPipeline(
        [
            DummyHook(
                "h_force",
                HookResult(decision="force_ask", reason="Force user confirmation"),
            ),
            DummyHook(
                "h_grant",
                HookResult(
                    decision="deny_unless_prior_grant", reason="Permission not granted"
                ),
            ),
        ]
    )
    out = HookEngine.serialize_output(
        LifecycleEvent.PRE_TOOL_USE,
        p_grant_force.run(HookContext(LifecycleEvent.PRE_TOOL_USE, "c1", "/tmp")),
    )
    assert out["decision"] == "deny_unless_prior_grant"
    assert out["reason"] == "Permission not granted"

    # 3. force_ask beats ask
    p_force_ask = HookPipeline(
        [
            DummyHook("h_ask", HookResult(decision="ask", reason="Prompt user")),
            DummyHook(
                "h_force",
                HookResult(decision="force_ask", reason="Force confirmation required"),
            ),
        ]
    )
    out = HookEngine.serialize_output(
        LifecycleEvent.PRE_TOOL_USE,
        p_force_ask.run(HookContext(LifecycleEvent.PRE_TOOL_USE, "c1", "/tmp")),
    )
    assert out["decision"] == "force_ask"
    assert out["reason"] == "Force confirmation required"

    # 4. ask beats auto_approve
    p_ask_auto = HookPipeline(
        [
            DummyHook(
                "h_auto", HookResult(decision="auto_approve", reason="Safe by policy")
            ),
            DummyHook("h_ask", HookResult(decision="ask", reason="Risky operation")),
        ]
    )
    out = HookEngine.serialize_output(
        LifecycleEvent.PRE_TOOL_USE,
        p_ask_auto.run(HookContext(LifecycleEvent.PRE_TOOL_USE, "c1", "/tmp")),
    )
    assert out["decision"] == "ask"
    assert out["reason"] == "Risky operation"

    # 5. auto_approve beats allow
    p_auto_allow = HookPipeline(
        [
            DummyHook("h_allow", HookResult(decision="allow")),
            DummyHook(
                "h_auto",
                HookResult(decision="auto_approve", reason="Auto-approved rule"),
            ),
        ]
    )
    out = HookEngine.serialize_output(
        LifecycleEvent.PRE_TOOL_USE,
        p_auto_allow.run(HookContext(LifecycleEvent.PRE_TOOL_USE, "c1", "/tmp")),
    )
    assert out["decision"] == "auto_approve"
    assert out["reason"] == "Auto-approved rule"


def test_hook_engine_pre_tool_use_combined_arbitration_and_overwrite(
    capsys: pytest.CaptureFixture[str],
) -> None:
    HookEngine.clear_pipelines()

    res1 = HookResult(
        decision="auto_approve",
        reason="Rule 1 approved",
        permission_overrides=["ALLOW_NET"],
        overwrite={"Timeout": 5},
    )
    res2 = HookResult(
        decision="ask",
        reason="Admin confirmation needed",
        permission_overrides=["ALLOW_FILE"],
        overwrite={"Timeout": 10, "SafeMode": True},
    )

    pipeline = HookPipeline([DummyHook("h1", res1), DummyHook("h2", res2)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_TOOL_USE, pipeline)

    input_json = json.dumps(
        {
            "conversationId": "conv-comb-1",
            "tool_name": "run_command",
            "tool_input": {"CommandLine": "curl example.com"},
        }
    )

    exit_code = HookEngine.run(LifecycleEvent.PRE_TOOL_USE, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["decision"] == "ask"
    assert output["reason"] == "Admin confirmation needed"
    assert output["permissionOverrides"] == ["ALLOW_NET", "ALLOW_FILE"]
    assert output["overwrite"] == {"Timeout": 10, "SafeMode": True}


def test_hook_engine_build_context_tool_error() -> None:
    # Given payload with error
    payload_err = {
        "conversationId": "conv-err-1",
        "cwd": "/workspace",
        "tool_name": "run_command",
        "error": "Command failed with exit code 127: command not found",
    }
    # When building context
    ctx = HookEngine.build_context(LifecycleEvent.POST_TOOL_USE, payload_err)
    # Then tool_error is populated
    assert ctx.tool_error == "Command failed with exit code 127: command not found"

    # Given payload without error
    payload_no_err = {
        "conversationId": "conv-noerr-1",
        "cwd": "/workspace",
        "tool_name": "run_command",
    }
    # When building context
    ctx_no_err = HookEngine.build_context(LifecycleEvent.POST_TOOL_USE, payload_no_err)
    # Then tool_error is None
    assert ctx_no_err.tool_error is None


def test_hook_engine_serialize_pre_invocation_terminate(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given a hook returning terminate decision
    HookEngine.clear_pipelines()
    res = HookResult(decision="terminate")
    pipeline = HookPipeline([DummyHook("term_hook", res)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_INVOCATION, pipeline)

    input_json = json.dumps({"conversationId": "c1", "cwd": "/workspace"})
    exit_code = HookEngine.run(LifecycleEvent.PRE_INVOCATION, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output.get("terminationBehavior") == "terminate"
    assert "injectSteps" in output


def test_hook_engine_serialize_pre_invocation_error_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given a hook returning error_message
    HookEngine.clear_pipelines()
    res = HookResult(
        error_message="Unauthorized prompt detected: safety boundary violation",
        injected_steps=[{"ephemeralMessage": "Safety alert"}],
    )
    pipeline = HookPipeline([DummyHook("safety_hook", res)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_INVOCATION, pipeline)

    input_json = json.dumps({"conversationId": "c2", "cwd": "/workspace"})
    exit_code = HookEngine.run(LifecycleEvent.PRE_INVOCATION, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output.get("terminationBehavior") == "terminate"
    assert "errorMessage" not in output
    assert output.get("injectSteps") == [
        {"ephemeralMessage": "Safety alert"},
        {
            "errorMessage": {
                "userMessage": "Unauthorized prompt detected: safety boundary violation"
            }
        },
    ]


def test_hook_engine_serialize_pre_invocation_terminate_with_reason(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given a hook returning decision="terminate" and reason
    HookEngine.clear_pipelines()
    res = HookResult(decision="terminate", reason="Pre-condition check failed")
    pipeline = HookPipeline([DummyHook("pre_check", res)])
    HookEngine.set_pipeline(LifecycleEvent.PRE_INVOCATION, pipeline)

    input_json = json.dumps({"conversationId": "c3", "cwd": "/workspace"})
    exit_code = HookEngine.run(LifecycleEvent.PRE_INVOCATION, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output.get("terminationBehavior") == "terminate"
    assert "errorMessage" not in output
    assert output.get("injectSteps") == [
        {"errorMessage": {"userMessage": "Pre-condition check failed"}},
    ]


def test_hook_engine_serialize_stop_block(capsys: pytest.CaptureFixture[str]) -> None:
    # Given a hook returning decision="block" with custom reason
    HookEngine.clear_pipelines()
    res = HookResult(
        decision="block", reason="Verification incomplete: pytest must run before stop"
    )
    pipeline = HookPipeline([DummyHook("stop_gate", res)])
    HookEngine.set_pipeline(LifecycleEvent.STOP, pipeline)

    input_json = json.dumps({"conversationId": "c-stop", "cwd": "/workspace"})
    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {
        "decision": "continue",
        "reason": "Verification incomplete: pytest must run before stop",
    }


def test_hook_engine_serialize_stop_block_default_reason(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given a hook returning decision="block" with None reason
    HookEngine.clear_pipelines()
    res = HookResult(decision="block")
    pipeline = HookPipeline([DummyHook("stop_gate_def", res)])
    HookEngine.set_pipeline(LifecycleEvent.STOP, pipeline)

    input_json = json.dumps({"conversationId": "c-stop-def", "cwd": "/workspace"})
    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["decision"] == "continue"
    assert bool(output.get("reason"))


def test_hook_engine_serialize_stop_block_priority_over_continue(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given one hook continuing and one hook blocking
    HookEngine.clear_pipelines()
    res_cont = HookResult(decision="continue", reason="Keep working")
    res_block = HookResult(decision="block", reason="Hard stop block")
    pipeline = HookPipeline(
        [DummyHook("h_cont", res_cont), DummyHook("h_block", res_block)]
    )
    HookEngine.set_pipeline(LifecycleEvent.STOP, pipeline)

    input_json = json.dumps({"conversationId": "c-stop-prio", "cwd": "/workspace"})
    exit_code = HookEngine.run(LifecycleEvent.STOP, io.StringIO(input_json))
    assert exit_code == 0

    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output == {
        "decision": "continue",
        "reason": "Hard stop block",
    }


def test_hook_engine_build_context_new_fields() -> None:
    payload = {
        "conversationId": "c-new-fields",
        "cwd": "/workspace",
        "hookEventName": "PreToolUse",
        "continuationActive": True,
        "toolCall": {
            "id": "call_12345",
            "name": "write_file",
            "args": {"Path": "test.txt", "Content": "hi"},
        },
    }
    ctx = HookEngine.build_context(LifecycleEvent.PRE_TOOL_USE, payload)
    assert ctx.hook_event_name == "PreToolUse"
    assert ctx.tool_call_id == "call_12345"
    assert ctx.continuation_active is True
    assert ctx.tool_name == "write_file"
    assert ctx.tool_input == {"Path": "test.txt", "Content": "hi"}


def test_hook_engine_build_context_extended_fields() -> None:
    camel_payload = {
        "conversationId": "c-ext-1",
        "cwd": "/workspace",
        "workspacePaths": ["/workspace/a", "", 123, "/workspace/b"],
        "transcriptPath": "/tmp/transcript.jsonl",
        "artifactDirectoryPath": "/tmp/brain/c-ext-1",
        "invocationNum": 7,
        "executionNum": "12",
    }
    ctx_camel = HookEngine.build_context(LifecycleEvent.PRE_INVOCATION, camel_payload)
    assert ctx_camel.workspace_paths == ["/workspace/a", "/workspace/b"]
    assert ctx_camel.transcript_path == "/tmp/transcript.jsonl"
    assert ctx_camel.artifact_directory_path == "/tmp/brain/c-ext-1"
    assert ctx_camel.invocation_num == 7
    assert ctx_camel.execution_num == 12

    snake_payload = {
        "conversation_id": "c-ext-2",
        "cwd": "/workspace",
        "workspace_paths": ["/workspace/snake"],
        "transcript_path": "/tmp/snake_transcript.jsonl",
        "artifact_directory_path": "/tmp/brain/c-ext-2",
        "invocation_num": "0",
        "execution_num": 3,
    }
    ctx_snake = HookEngine.build_context(LifecycleEvent.PRE_INVOCATION, snake_payload)
    assert ctx_snake.workspace_paths == ["/workspace/snake"]
    assert ctx_snake.transcript_path == "/tmp/snake_transcript.jsonl"
    assert ctx_snake.artifact_directory_path == "/tmp/brain/c-ext-2"
    assert ctx_snake.invocation_num == 0
    assert ctx_snake.execution_num == 3

    invalid_payload = {
        "conversationId": "c-ext-3",
        "cwd": "/workspace",
        "workspacePaths": "not-a-list",
        "transcriptPath": 123,
        "artifactDirectoryPath": ["invalid"],
        "invocationNum": True,
        "executionNum": "not-an-int",
    }
    ctx_invalid = HookEngine.build_context(
        LifecycleEvent.PRE_INVOCATION, invalid_payload
    )
    assert ctx_invalid.workspace_paths == []
    assert ctx_invalid.transcript_path is None
    assert ctx_invalid.artifact_directory_path is None
    assert ctx_invalid.invocation_num is None
    assert ctx_invalid.execution_num is None


def test_check_mcp_active_global_home_dir(tmp_path: pytest.TempPathFactory) -> None:
    from pathlib import Path

    from scripts.hooks.utils import check_mcp_active

    base = Path(str(tmp_path))

    # Empty home_dir -> False
    empty_home = base / "empty_home"
    empty_home.mkdir()
    assert check_mcp_active([], home_dir=str(empty_home)) is False

    # 1. Global .gemini/antigravity/mcp/codegraph directory
    dir_home = base / "dir_home"
    (dir_home / ".gemini" / "antigravity" / "mcp" / "codegraph").mkdir(parents=True)
    assert check_mcp_active([], home_dir=str(dir_home)) is True

    # 2. Global .gemini/antigravity/mcp_config.json containing "codegraph"
    ag_cfg_home = base / "ag_cfg_home"
    (ag_cfg_home / ".gemini" / "antigravity").mkdir(parents=True)
    (ag_cfg_home / ".gemini" / "antigravity" / "mcp_config.json").write_text(
        '{"mcpServers": {"codegraph": {}}}', encoding="utf-8"
    )
    assert check_mcp_active([], home_dir=str(ag_cfg_home)) is True

    # 3. Global .gemini/config/mcp_config.json containing "codegraph"
    cfg_home = base / "cfg_home"
    (cfg_home / ".gemini" / "config").mkdir(parents=True)
    (cfg_home / ".gemini" / "config" / "mcp_config.json").write_text(
        '{"mcpServers": {"codegraph": {}}}', encoding="utf-8"
    )
    assert check_mcp_active([], home_dir=str(cfg_home)) is True

    # 4. Config file without "codegraph" -> False
    other_home = base / "other_home"
    (other_home / ".gemini" / "antigravity").mkdir(parents=True)
    (other_home / ".gemini" / "antigravity" / "mcp_config.json").write_text(
        '{"mcpServers": {"other": {}}}', encoding="utf-8"
    )
    assert check_mcp_active([], home_dir=str(other_home)) is False


def test_stop_plan_continuation_respects_stop_continuation_command_and_marker(
    tmp_path: pytest.TempPathFactory,
) -> None:
    from scripts.hooks.engine import StopContinuationCommandHook
    from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

    ws_dir = str(tmp_path)
    plans_dir = os.path.join(ws_dir, ".omo", "plans")
    artifact_dir = os.path.join(ws_dir, "brain", "conv-stop-pause")
    os.makedirs(plans_dir, exist_ok=True)
    os.makedirs(artifact_dir, exist_ok=True)

    with open(os.path.join(plans_dir, "feature_plan.md"), "w", encoding="utf-8") as f:
        f.write("# Task\n- [ ] Unfinished task 1\n")

    _write_boulder(
        ws_dir,
        {
            "active_plan": ".omo/plans/feature_plan.md",
            "session_ids": ["conv-stop-pause"],
        },
    )

    stop_hook = StopPlanContinuationHook()
    cmd_hook = StopContinuationCommandHook()

    # 1. Direct /stop-continuation in prompt suppresses stop continuation
    res_prompt = stop_hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.STOP,
            conversation_id="conv-stop-pause",
            cwd=ws_dir,
            user_prompt="/stop-continuation",
            artifact_directory_path=artifact_dir,
            raw_payload={
                "terminationReason": "model_stop",
                "fullyIdle": True,
                "cwd": ws_dir,
                "workspacePaths": [ws_dir],
                "artifactDirectoryPath": artifact_dir,
                "prompt": "/stop-continuation",
            },
        )
    )
    assert res_prompt.decision is None

    # 2. Marker written during PreInvocation suppresses subsequent Stop without prompt
    cmd_hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id="conv-stop-pause",
            cwd=ws_dir,
            user_prompt="/stop-continuation",
            artifact_directory_path=artifact_dir,
            raw_payload={
                "prompt": "/stop-continuation",
                "artifactDirectoryPath": artifact_dir,
            },
        )
    )
    stop_ctx_no_prompt = HookContext(
        lifecycle=LifecycleEvent.STOP,
        conversation_id="conv-stop-pause",
        cwd=ws_dir,
        artifact_directory_path=artifact_dir,
        raw_payload={
            "terminationReason": "model_stop",
            "fullyIdle": True,
            "cwd": ws_dir,
            "workspacePaths": [ws_dir],
            "artifactDirectoryPath": artifact_dir,
        },
    )
    assert stop_hook.execute(stop_ctx_no_prompt).decision is None

    # 3. /ulw-execute clears marker and Stop continuation resumes
    cmd_hook.execute(
        HookContext(
            lifecycle=LifecycleEvent.PRE_INVOCATION,
            conversation_id="conv-stop-pause",
            cwd=ws_dir,
            user_prompt="/ulw-execute",
            artifact_directory_path=artifact_dir,
            raw_payload={
                "prompt": "/ulw-execute",
                "artifactDirectoryPath": artifact_dir,
            },
        )
    )
    res_resumed = stop_hook.execute(stop_ctx_no_prompt)
    assert res_resumed.decision == "continue"
