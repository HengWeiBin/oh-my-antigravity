---
name: call-atlas
description: "Call Atlas subagent directly to execute tasks. Trigger when the user mentions Atlas, asks to send a message to Atlas, or requests Atlas. Triggers: call-atlas, atlas, 呼叫 atlas, 傳送給 atlas, atlas subagent."
---

# Call Atlas

This skill forwards the user's execution request directly to the `atlas` subagent (Master Orchestrator, paired with `ulw-execute`).

## Instructions

When this skill is loaded, do the following:
1. Extract the core task, plan path, or message provided by the user.
2. Call `invoke_subagent` with flat canonical parameters:
   - `TypeName`: `"atlas"`
   - `Role`: `"Atlas - Master Orchestrator"`
   - `Workspace`: `"inherit"`
   - `Prompt`:
     ```text
     [User's Message — include plan path or ulw-execute context if applicable]
     ```
3. Do NOT perform duplicate exploration, file edits (`write_file`, `edit_file`), or `run_command` work yourself unless explicitly requested by Atlas or the user.
4. Wait for Atlas to report back via `send_message` (do not poll).
5. If Atlas asks the user any clarifying questions, forward those questions in plain text directly to the user and wait for the user's answer—never answer on the user's behalf.
