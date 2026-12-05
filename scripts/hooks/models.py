from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class LifecycleEvent(Enum):
    SESSION_START = "SessionStart"
    PRE_INVOCATION = "PreInvocation"
    POST_INVOCATION = "PostInvocation"
    PRE_TOOL_USE = "PreToolUse"
    POST_TOOL_USE = "PostToolUse"
    STOP = "Stop"


class AgentRole(Enum):
    ORCHESTRATOR = "orchestrator"
    WORKER = "worker"
    RESEARCH = "research"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class HookContext:
    lifecycle: LifecycleEvent
    conversation_id: str
    cwd: str
    tool_name: str | None = None
    tool_input: dict[str, Any] = field(default_factory=dict)
    tool_output: str | None = None
    tool_error: str | None = None
    user_prompt: str | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)
    step_idx: int | None = None
    model_name: str | None = None
    hook_event_name: str | None = None
    tool_call_id: str | None = None
    continuation_active: bool = False
    workspace_paths: list[str] = field(default_factory=list)
    transcript_path: str | None = None
    artifact_directory_path: str | None = None
    invocation_num: int | None = None
    execution_num: int | None = None


@dataclass
class HookResult:
    injected_steps: list[dict[str, Any]] = field(default_factory=list)
    decision: str | None = (
        None  # "allow" | "deny" | "ask" | "auto_approve" | "force_ask" | "deny_unless_prior_grant" | "force_continue" | "terminate" | "block"
    )
    reason: str | None = None
    additional_context: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    permission_overrides: list[str] = field(default_factory=list)
    overwrite: dict[str, Any] | None = None
    error_message: str | None = None
