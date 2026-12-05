# #5: Migrate PreToolUse & PostToolUse Lifecycles to HookEngine

**Labels**: `ready-for-agent`  
**Blocked by**: [#2](02-pure-permission-policy-and-session-resolver-extraction.md), [#4](04-migrate-pre-invocation-lifecycle-to-hook-engine.md)  
**Spec**: [0001-unified-hook-engine.md](../specs/0001-unified-hook-engine.md)

## What it delivers
Converts all `PreToolUse` and `PostToolUse` hooks into `BaseHook` implementations. Integrates `PermissionPolicy` and `SessionResolver` into `PreToolUse` execution. Reduces `scripts/pre_tool_use.py` and `scripts/post_tool_use.py` to 5-line runners delegating to `HookEngine.run()`.

## Key Files
- `[MODIFY]` [scripts/pre_tool_use.py](../../scripts/pre_tool_use.py)
- `[MODIFY]` [scripts/post_tool_use.py](../../scripts/post_tool_use.py)
- `[MODIFY]` [scripts/hooks/notepad_write_guard.py](../../scripts/hooks/notepad_write_guard.py)
- `[MODIFY]` [scripts/hooks/comment_checker.py](../../scripts/hooks/comment_checker.py)
- `[MODIFY]` [scripts/hooks/plan_format_validator.py](../../scripts/hooks/plan_format_validator.py)
- `[MODIFY]` [scripts/hooks/empty_task_response_detector.py](../../scripts/hooks/empty_task_response_detector.py)
- `[MODIFY]` [scripts/hooks/fsync_skip_warning.py](../../scripts/hooks/fsync_skip_warning.py)

## Acceptance Criteria
- [ ] `PreToolUse` pipeline executes permission checks via `PermissionPolicy` and `notepad_write_guard` as typed `BaseHook`s.
- [ ] `PostToolUse` pipeline executes comment checking, plan validation, and response warnings as typed `BaseHook`s.
- [ ] `pre_tool_use.py` and `post_tool_use.py` contain only 5-line `HookEngine.run()` entrypoints.
- [ ] Unit tests verify tool interception, `allow`/`deny` decisions, and feedback message formatting without stream mocking.
