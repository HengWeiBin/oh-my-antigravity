---
name: call-prometheus
description: "Call Prometheus subagent directly to execute tasks. Trigger when the user mentions Prometheus, asks to send a message to Prometheus, or requests Prometheus. Triggers: call-prometheus, prometheus, 呼叫 prometheus, 傳送給 prometheus, prometheus subagent."
---

# Call Prometheus

This skill forwards the user's planning request directly to the `prometheus` subagent (Strategic Planner, paired with `ulw-plan`).

## Instructions

When this skill is loaded, do the following:
1. Extract the core planning goal or message provided by the user.
2. Call `invoke_subagent` with flat canonical parameters:
   - `TypeName`: `"prometheus"`
   - `Role`: `"Prometheus - Planner"`
   - `Workspace`: `"inherit"`
   - `Prompt`:
     ```text
     [User's Message — include /ulw-plan context or target spec/plan scope if applicable]
     ```
3. Do NOT perform duplicate exploration, file edits (`write_file`, `edit_file`), or `run_command` work yourself unless explicitly requested by Prometheus or the user.
4. Wait for Prometheus to report back via `send_message` (do not poll).
5. If Prometheus asks the user any clarifying questions, forward those questions in plain text directly to the user and wait for the user's answer—never answer on the user's behalf.
6. When Prometheus returns a plan path (e.g., `.omo/plans/<slug>.md`), do NOT re-validate, re-explore, or regenerate the plan—report the plan path directly to the user and note `ulw-execute` as the execution follow-up.
