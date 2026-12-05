# Waiting for CI and workflow runs

**WAIT ON THE END STATE WITHOUT BUSY-POLLING.** Never write a `while sleep` loop, a fixed sleep followed by a single check, or repeated manual `pr checks` calls.

## Pick the shape by how long the wait can run

### Short waits (under ~5–10 minutes)

Run `cli.ts` or `gh` directly in `run_command` with `NotificationTimeoutSeconds` set higher than the check timeout, or let `run_command` background automatically when it exceeds `WaitMsBeforeAsync` (500–10000 ms). The system notifies you automatically when the background task finishes.

Using the bundled Bun CLI (PowerShell):

```powershell
$outDir = Join-Path $env:TEMP "pr-42-wait-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$out = Join-Path $outDir 'result.json'
bun "<skill-root>/scripts/cli.ts" pr wait --repo o/n --number 42 --head-sha $headSha --timeout-minutes 10 > $out
Get-Content $out
```

Or using `gh` CLI:

```powershell
gh pr checks 42 --repo o/n --watch --interval 30
```

### Long waits (full CI, slow release workflows)

Run `cli.ts pr wait` (or `cli.ts run wait`) via `run_command` with `WaitMsBeforeAsync: 500` and `NotificationTimeoutSeconds` above `--timeout-minutes * 60`. End your turn if nothing else is independent; reactive wakeup resumes you when the command exits. You can also check progress via `manage_task(Action='status', TaskId=...)` if needed, or schedule a follow-up check with `schedule`.

- **SET `NotificationTimeoutSeconds` ABOVE `--timeout-minutes * 60`.** That way `cli.ts` writes its structured JSON before exiting on timeout.
- For a workflow run ID, use `bun "<skill-root>/scripts/cli.ts" run wait --repo o/n --run-id <id> --timeout-minutes 60`.
- **THE CLI EXIT STATUS FOLLOWS THE VERDICT**: `pr wait` and `run wait` exit `0` for `pass`, `8` for `timeout`, and `1` for any other verdict; `pr checks` exits `1` when a check failed or was cancelled, `8` when pending, else `0`. In PowerShell, use `; if ($LASTEXITCODE -eq 0) { ... }` instead of `&&`.

## Inputs that decide the result

- **PASS `--head-sha` WHENEVER THE WAIT GUARDS A MERGE.** Take it from the `pr view` you verified, or from `git rev-parse HEAD` right after your push. A fresh push takes a few seconds to appear on the PR, so a mismatch counts as still starting for `graceSeconds` (default 120). A head that still differs after that returns `head_moved`, instead of green checks for an unreviewed commit.
- **RUN ONE WAIT PER PR AT A TIME.** Each `pr wait` poll is one GraphQL call against a shared budget.
- Defaults in `cli.ts`: poll every 30s (minimum 10), `timeoutMinutes` 60, and `failFast` true because one red check blocks a merge. Zero checks count as still starting for `graceSeconds`, then return `no_checks`.
- Inside `graceSeconds`, `pass` requires the same check set on two consecutive polls, and required base-branch checks that have not reported count as `pending`. A re-run on the same head counts once by its newest run.
- `run wait` needs a run ID from `pr checks` (`runId`) or `run list` (`id`). After `run rerun`, pass `--attempt` (`previous + 1`) so an old attempt is not read.

## After the verdict

| Verdict | Next step |
|---|---|
| `pass` | `pr merge --match-head-sha <res.headSha>` (or `gh pr merge --match-head-sha <sha>`). A moved head refuses with `conflict`. |
| `fail` | `bun "<skill-root>/scripts/cli.ts" run logs --repo o/n --run-id <id> --grep "##[error]"` (or `gh run view <id> --log-failed`). Fix at the root, push, and wait on the new head. |
| `head_moved` | Someone pushed. Re-read `pr view`, verify again, and wait on the new `headSha`. |
| `no_checks` | **DO NOT MERGE ON AN EMPTY ROLLUP.** Check `run list --repo o/n --sha <sha>` to confirm workflows triggered for this branch/event. |
| `timeout` | Inspect `pending` checks and `run view` them. **DO NOT RE-TRIGGER CI** with label toggles, close/reopen, or empty commits. |
