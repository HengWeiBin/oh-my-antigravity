from __future__ import annotations

import json
import os
import sys
import tempfile
from abc import ABC, abstractmethod
from typing import Any, ClassVar, TextIO

from scripts.hooks.models import HookContext, HookResult, LifecycleEvent
from scripts.hooks.skill_resolver import SkillResolver
from scripts.hooks.utils import (
    StopContinuationState,
    check_codegraph_dir_exists,
    check_mcp_active,
    extract_user_prompt,
    has_resume_continuation_command,
    has_stop_continuation_command,
    is_subagent_session,
    parse_skill_commands,
    resolve_path,
    sanitize_state_key,
    setup_utf8_streams,
)

DECISION_PRIORITY: dict[str, int] = {
    "deny": 5,
    "deny_unless_prior_grant": 5,
    "force_ask": 4,
    "ask": 3,
    "auto_approve": 2,
    "allow": 1,
}


class BaseHook(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """The human-readable name of the hook."""
        ...

    @abstractmethod
    def execute(self, context: HookContext) -> HookResult:
        """Execute hook logic using typed context and return structured result."""
        ...


class CodegraphRecommendationHook(BaseHook):
    @property
    def name(self) -> str:
        return "codegraph_recommendation"

    def execute(self, context: HookContext) -> HookResult:
        payload = context.raw_payload
        workspace_paths_raw = payload.get("workspacePaths", [])
        workspace_paths = [
            wp for wp in workspace_paths_raw if isinstance(wp, str) and wp
        ]
        cwd = payload.get("cwd", "")
        resolved_cwd = resolve_path(cwd) if cwd else ""
        resolved_workspaces = [
            resolve_path(wp, resolved_cwd if resolved_cwd else None)
            for wp in workspace_paths
        ]
        codegraph_exists = check_codegraph_dir_exists(resolved_workspaces, resolved_cwd)
        mcp_active = check_mcp_active(resolved_workspaces)

        if codegraph_exists and mcp_active:
            msg = (
                "A `.codegraph` directory and the `codegraph` MCP server are active in this workspace. "
                "You should prioritize using `codegraph_explore` to explore symbols, find call paths, "
                "and understand the codebase architecture in a single round-trip instead of standard grep + read loops."
            )
            return HookResult(
                injected_steps=[{"systemMessage": {"systemMessage": msg}}]
            )
        return HookResult()


class SubagentSkillAutoloaderHook(BaseHook):
    _TEMP_SUBDIR = "oma-autoloaded-skills"

    def __init__(self, skill_resolver: SkillResolver | None = None) -> None:
        self.skill_resolver = skill_resolver or SkillResolver()
        self._injected_skills: dict[str, set[str]] = {}

    @property
    def name(self) -> str:
        return "subagent_skill_autoloader"

    @classmethod
    def _resolve_state_path(cls, conversation_id: str, artifact_dir: str) -> str | None:
        if artifact_dir:
            return os.path.join(artifact_dir, "oma_autoloaded_skills.json")
        if conversation_id:
            safe_cid = sanitize_state_key(conversation_id)
            return os.path.join(
                tempfile.gettempdir(), cls._TEMP_SUBDIR, f"{safe_cid}.json"
            )
        return None

    @staticmethod
    def _load_persisted_skills(state_path: str | None) -> set[str]:
        if not state_path or not os.path.isfile(state_path):
            return set()
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return {item for item in data if isinstance(item, str)}
        except (OSError, json.JSONDecodeError):
            pass
        return set()

    @staticmethod
    def _save_persisted_skills(state_path: str | None, skills: set[str]) -> None:
        if not state_path:
            return
        try:
            os.makedirs(os.path.dirname(state_path), exist_ok=True)
            with open(state_path, "w", encoding="utf-8") as f:
                json.dump(sorted(skills), f)
        except OSError:
            pass

    def execute(self, context: HookContext) -> HookResult:
        payload = context.raw_payload
        if not is_subagent_session(payload):
            return HookResult()

        invocation_num = context.invocation_num
        if invocation_num is None:
            invocation_num = HookEngine._parse_optional_int(
                payload, "invocationNum", "invocation_num"
            )
        if invocation_num is not None and invocation_num > 1:
            return HookResult()

        user_prompt = context.user_prompt or extract_user_prompt(payload)
        if not user_prompt:
            return HookResult()

        skill_names = parse_skill_commands(user_prompt)
        if not skill_names:
            return HookResult()

        cid = (
            context.conversation_id
            or payload.get("conversationId")
            or payload.get("conversation_id")
            or ""
        )
        if not isinstance(cid, str):
            cid = ""
        artifact_dir = (
            context.artifact_directory_path
            or payload.get("artifactDirectoryPath")
            or payload.get("artifact_directory_path")
            or ""
        )
        if not isinstance(artifact_dir, str):
            artifact_dir = ""

        state_path = self._resolve_state_path(cid, artifact_dir)
        memory_key = f"{artifact_dir}::{cid}" if artifact_dir else cid
        already_injected = set(self._injected_skills.get(memory_key, set()))
        already_injected.update(self._load_persisted_skills(state_path))

        workspace_paths_raw = payload.get("workspacePaths", [])
        workspace_paths = [
            wp for wp in workspace_paths_raw if isinstance(wp, str) and wp
        ]
        cwd = payload.get("cwd", "")
        resolved_cwd = resolve_path(cwd) if cwd else ""
        resolved_workspaces = [
            resolve_path(wp, resolved_cwd if resolved_cwd else None)
            for wp in workspace_paths
        ]

        steps: list[dict] = []
        newly_injected: list[str] = []
        for s_name in skill_names:
            if s_name in already_injected:
                continue
            formatted = self.skill_resolver.format_instruction_block(
                s_name, workspace_paths=resolved_workspaces, cwd=resolved_cwd
            )
            if formatted:
                steps.append({"systemMessage": {"systemMessage": formatted}})
                already_injected.add(s_name)
                newly_injected.append(s_name)

        if newly_injected:
            self._injected_skills.setdefault(memory_key, set()).update(newly_injected)
            self._save_persisted_skills(state_path, already_injected)
            return HookResult(injected_steps=steps)
        return HookResult()


class StopContinuationCommandHook(BaseHook):
    @property
    def name(self) -> str:
        return "stop_continuation_command"

    def execute(self, context: HookContext) -> HookResult:
        payload = context.raw_payload
        prompt = context.user_prompt or extract_user_prompt(payload)
        if not prompt:
            return HookResult()

        cid = (
            context.conversation_id
            or payload.get("conversationId")
            or payload.get("conversation_id")
            or ""
        )
        if not isinstance(cid, str):
            cid = ""
        artifact_dir = (
            context.artifact_directory_path
            or payload.get("artifactDirectoryPath")
            or payload.get("artifact_directory_path")
            or ""
        )
        if not isinstance(artifact_dir, str):
            artifact_dir = ""

        if has_stop_continuation_command(prompt):
            StopContinuationState.pause(
                conversation_id=cid,
                artifact_directory_path=artifact_dir or None,
            )
            return HookResult(
                injected_steps=[
                    {
                        "systemMessage": {
                            "systemMessage": (
                                "Continuation paused for this session (/stop-continuation). "
                                "Automatic todo and stop continuation hooks are disabled until "
                                "/ulw-execute or /ulw-loop is invoked."
                            )
                        }
                    }
                ]
            )

        if has_resume_continuation_command(prompt):
            StopContinuationState.clear(
                conversation_id=cid,
                artifact_directory_path=artifact_dir or None,
            )

        return HookResult()


class HookPipeline:
    def __init__(self, hooks: list[BaseHook] | None = None) -> None:
        self.hooks: list[BaseHook] = list(hooks) if hooks else []

    def register(self, hook: BaseHook) -> None:
        self.hooks.append(hook)

    def run(self, context: HookContext) -> list[HookResult]:
        results: list[HookResult] = []
        for hook in self.hooks:
            try:
                res = hook.execute(context)
                if res is not None:
                    results.append(res)
            except Exception as e:  # noqa: BLE001
                sys.stderr.write(f"[HookEngine] Error in hook '{hook.name}': {e}\n")
        return results


class HookEngine:
    _pipelines: ClassVar[dict[LifecycleEvent, HookPipeline]] = {}

    @classmethod
    def register_hook(cls, lifecycle: LifecycleEvent, hook: BaseHook) -> None:
        if lifecycle not in cls._pipelines:
            cls._pipelines[lifecycle] = cls.create_default_pipeline(lifecycle)
        cls._pipelines[lifecycle].register(hook)

    @classmethod
    def set_pipeline(cls, lifecycle: LifecycleEvent, pipeline: HookPipeline) -> None:
        cls._pipelines[lifecycle] = pipeline

    @classmethod
    def get_pipeline(cls, lifecycle: LifecycleEvent) -> HookPipeline:
        if lifecycle not in cls._pipelines:
            cls._pipelines[lifecycle] = cls.create_default_pipeline(lifecycle)
        return cls._pipelines[lifecycle]

    @classmethod
    def create_default_pipeline(cls, lifecycle: LifecycleEvent) -> HookPipeline:
        pipeline = HookPipeline()
        if lifecycle == LifecycleEvent.SESSION_START:
            pipeline.register(CodegraphRecommendationHook())

        elif lifecycle == LifecycleEvent.PRE_INVOCATION:
            from scripts.hooks.agent_usage_reminder import AgentUsageReminderHook
            from scripts.hooks.compaction_todo_preserver import (
                CompactionTodoPreserverHook,
            )
            from scripts.hooks.init_project_dir_replacer import (
                InitProjectDirReplacerHook,
            )
            from scripts.hooks.keyword_detector import KeywordDetectorHook
            from scripts.hooks.todo_continuation_enforcer import (
                TodoContinuationEnforcerHook,
            )

            pipeline.register(StopContinuationCommandHook())
            pipeline.register(CompactionTodoPreserverHook())
            pipeline.register(TodoContinuationEnforcerHook())
            pipeline.register(AgentUsageReminderHook())
            pipeline.register(KeywordDetectorHook())
            pipeline.register(InitProjectDirReplacerHook())
            pipeline.register(SubagentSkillAutoloaderHook())

        elif lifecycle == LifecycleEvent.POST_INVOCATION:
            pass

        elif lifecycle == LifecycleEvent.PRE_TOOL_USE:
            from scripts.hooks.edit_error_recovery import EditErrorRecoveryHook
            from scripts.hooks.fsync_skip_warning import FsyncSkipWarningHook
            from scripts.hooks.notepad_write_guard import NotepadWriteGuardHook
            from scripts.hooks.permission_hook import PermissionHook
            from scripts.hooks.write_existing_file_guard import (
                WriteExistingFileGuardHook,
            )

            pipeline.register(PermissionHook())
            pipeline.register(NotepadWriteGuardHook())
            pipeline.register(WriteExistingFileGuardHook())
            pipeline.register(EditErrorRecoveryHook())
            pipeline.register(FsyncSkipWarningHook())

        elif lifecycle == LifecycleEvent.POST_TOOL_USE:
            from scripts.hooks.comment_checker import CommentCheckerHook
            from scripts.hooks.edit_error_recovery import EditErrorRecoveryHook
            from scripts.hooks.empty_task_response_detector import (
                EmptyTaskResponseDetectorHook,
            )
            from scripts.hooks.plan_format_validator import PlanFormatValidatorHook
            from scripts.hooks.subagent_verification_reminder import (
                SubagentVerificationReminderHook,
            )

            pipeline.register(SubagentVerificationReminderHook())
            pipeline.register(EmptyTaskResponseDetectorHook())
            pipeline.register(CommentCheckerHook())
            pipeline.register(PlanFormatValidatorHook())
            pipeline.register(EditErrorRecoveryHook())

        elif lifecycle == LifecycleEvent.STOP:
            from scripts.hooks.stop_plan_continuation import StopPlanContinuationHook

            pipeline.register(StopPlanContinuationHook())

        return pipeline

    @classmethod
    def clear_pipelines(cls) -> None:
        cls._pipelines.clear()

    @classmethod
    def parse_payload(cls, input_stream: TextIO) -> dict:
        try:
            raw_text = input_stream.read().strip()
            if not raw_text:
                return {}
            data = json.loads(raw_text)
            return data if isinstance(data, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    @staticmethod
    def _parse_optional_int(payload: dict[str, Any], *keys: str) -> int | None:
        value: Any = None
        for key in keys:
            value = payload.get(key)
            if value is not None:
                break
        if isinstance(value, bool) or not isinstance(value, int):
            try:
                if isinstance(value, str) and value.isdigit():
                    return int(value)
                return None
            except Exception:  # noqa: BLE001
                return None
        return value

    @classmethod
    def build_context(cls, lifecycle: LifecycleEvent, payload: dict) -> HookContext:
        conversation_id = (
            payload.get("conversationId") or payload.get("conversation_id") or ""
        )
        if not isinstance(conversation_id, str):
            conversation_id = ""

        cwd = payload.get("cwd") or ""
        if not isinstance(cwd, str):
            cwd = ""

        tool_name = payload.get("tool_name")
        if (
            not tool_name
            and "toolCall" in payload
            and isinstance(payload["toolCall"], dict)
        ):
            tool_name = payload["toolCall"].get("name")
        if not isinstance(tool_name, str):
            tool_name = None

        tool_input = payload.get("tool_input")
        if (
            not tool_input
            and "toolCall" in payload
            and isinstance(payload["toolCall"], dict)
        ):
            tool_input = payload["toolCall"].get("args", {})
        if not isinstance(tool_input, dict):
            tool_input = {}

        tool_output = (
            payload.get("tool_response")
            or payload.get("tool_output")
            or payload.get("response")
        )
        if tool_output is not None and not isinstance(tool_output, str):
            tool_output = str(tool_output)

        tool_error = payload.get("error")
        if tool_error is not None and not isinstance(tool_error, str):
            tool_error = str(tool_error)

        user_prompt = extract_user_prompt(payload)

        step_idx = cls._parse_optional_int(payload, "stepIdx", "step_idx")

        model_name = payload.get("modelName")
        if model_name is None:
            model_name = payload.get("model_name")
        if not isinstance(model_name, str):
            model_name = None

        hook_event_name = payload.get("hookEventName")
        if not isinstance(hook_event_name, str):
            hook_event_name = None

        tool_call_id = None
        if "toolCall" in payload and isinstance(payload["toolCall"], dict):
            t_id = payload["toolCall"].get("id")
            if isinstance(t_id, str):
                tool_call_id = t_id

        continuation_active = bool(payload.get("continuationActive", False))

        raw_wp = payload.get("workspacePaths") or payload.get("workspace_paths")
        workspace_paths = (
            [wp for wp in raw_wp if isinstance(wp, str) and wp]
            if isinstance(raw_wp, list)
            else []
        )

        transcript_path = payload.get("transcriptPath") or payload.get(
            "transcript_path"
        )
        if not isinstance(transcript_path, str):
            transcript_path = None

        artifact_directory_path = payload.get("artifactDirectoryPath") or payload.get(
            "artifact_directory_path"
        )
        if not isinstance(artifact_directory_path, str):
            artifact_directory_path = None

        invocation_num = cls._parse_optional_int(
            payload, "invocationNum", "invocation_num"
        )
        execution_num = cls._parse_optional_int(
            payload, "executionNum", "execution_num"
        )

        return HookContext(
            lifecycle=lifecycle,
            conversation_id=conversation_id,
            cwd=cwd,
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output=tool_output,
            tool_error=tool_error,
            user_prompt=user_prompt if user_prompt else None,
            raw_payload=payload,
            step_idx=step_idx,
            model_name=model_name,
            hook_event_name=hook_event_name,
            tool_call_id=tool_call_id,
            continuation_active=continuation_active,
            workspace_paths=workspace_paths,
            transcript_path=transcript_path,
            artifact_directory_path=artifact_directory_path,
            invocation_num=invocation_num,
            execution_num=execution_num,
        )

    @classmethod
    def serialize_output(
        cls, lifecycle: LifecycleEvent, results: list[HookResult]
    ) -> dict:
        if lifecycle == LifecycleEvent.SESSION_START:
            steps: list[dict] = []
            for res in results:
                if res.injected_steps:
                    steps.extend(res.injected_steps)
            return {"injectSteps": steps}

        elif lifecycle == LifecycleEvent.PRE_INVOCATION:
            steps = []
            termination_behavior: str | None = None
            error_message: str | None = None

            for res in results:
                if res.injected_steps:
                    steps.extend(res.injected_steps)
                if (
                    res.decision == "terminate" or res.error_message
                ) and termination_behavior is None:
                    termination_behavior = "terminate"
                if res.error_message and error_message is None:
                    error_message = res.error_message
                elif (
                    res.decision == "terminate" and res.reason and error_message is None
                ):
                    error_message = res.reason

            if error_message is not None:
                steps.append({"errorMessage": {"userMessage": error_message}})
                termination_behavior = "terminate"

            out: dict[str, Any] = {"injectSteps": steps}
            if termination_behavior is not None:
                out["terminationBehavior"] = termination_behavior
            return out

        elif lifecycle == LifecycleEvent.POST_INVOCATION:
            out: dict = {}
            steps: list[dict] = []
            for res in results:
                if (
                    res.decision
                    and "terminationBehavior" not in out
                    and res.decision in ("force_continue", "terminate")
                ):
                    out["terminationBehavior"] = res.decision
                if res.injected_steps:
                    steps.extend(res.injected_steps)
            if steps:
                out["injectSteps"] = steps
            return out

        elif lifecycle == LifecycleEvent.PRE_TOOL_USE:
            overrides: list[str] = []
            for res in results:
                if res.permission_overrides:
                    for ov in res.permission_overrides:
                        if ov not in overrides:
                            overrides.append(ov)

            merged_overwrite: dict[str, Any] = {}
            for res in results:
                if res.overwrite:
                    merged_overwrite.update(res.overwrite)

            best_priority = 0
            winning_decision = "allow"
            winning_result: HookResult | None = None

            for res in results:
                if res.decision:
                    norm_decision = res.decision.lower()
                    prio = DECISION_PRIORITY.get(norm_decision, 0)
                    if prio > best_priority:
                        best_priority = prio
                        winning_decision = norm_decision
                        winning_result = res

            out: dict[str, Any] = {"decision": winning_decision}
            if winning_result and winning_result.reason:
                out["reason"] = winning_result.reason
            if overrides:
                out["permissionOverrides"] = overrides
            if merged_overwrite:
                out["overwrite"] = merged_overwrite
            return out

        elif lifecycle == LifecycleEvent.POST_TOOL_USE:
            # Official Google Antigravity contract for PostToolUse stdout is strictly {}
            # Contextual warnings are routed to stderr to avoid protojson unmarshal errors
            contexts: list[str] = []
            for res in results:
                if res.additional_context and res.additional_context.strip():
                    contexts.append(res.additional_context.strip())
            if contexts:
                sys.stderr.write("\n\n".join(contexts) + "\n")
            return {}

        elif lifecycle == LifecycleEvent.STOP:
            for res in results:
                if res.decision == "block":
                    return {
                        "decision": "continue",
                        "reason": res.reason or "Stop blocked",
                    }
            for res in results:
                if res.decision == "continue":
                    return {
                        "decision": "continue",
                        "reason": res.reason or "Tasks incomplete",
                    }
            return {}

        return {}

    @classmethod
    def run(cls, lifecycle: LifecycleEvent, input_stream: TextIO = sys.stdin) -> int:
        setup_utf8_streams()
        payload = cls.parse_payload(input_stream)
        context = cls.build_context(lifecycle, payload)

        pipeline = cls.get_pipeline(lifecycle)
        results = pipeline.run(context)

        output = cls.serialize_output(lifecycle, results)
        print(json.dumps(output, ensure_ascii=False))
        return 0
