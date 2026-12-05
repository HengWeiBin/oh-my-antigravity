---
name: github
description: "GitHub operations via `gh` CLI and the bundled typed Bun CLI (`scripts/cli.ts`): pull requests (view, create, edit, review, comment, merge, checks, diff, files, review threads), waiting for CI, issues, Actions runs and failed-job logs, workflow dispatch, releases, search, raw REST/GraphQL, and repository setup (create repo, topics, labels, secrets, rulesets, branch protection, workflows). Local commits, rebases, and history belong to the `git` skill. Triggers: GitHub, PR, pull request, issue, CI, checks, Actions, workflow run, release, gh, gh pr, gh api, 'is CI green', 'wait for CI', 'open a PR', 'merge the PR', 'why did the workflow fail', 'comment on the issue', 'make a new repo', 'protect the branch'."
---

# GitHub

Use this skill for any GitHub operation: pull requests, review threads, CI checks, issues, Actions runs, releases, rulesets, and repository settings. Local git commits, worktrees, rebases, and history belong to the `git` skill.

## Windows / PowerShell & Antigravity Invariants

- **PowerShell 5.1 syntax**: use `;` instead of `&&` between commands and check `$LASTEXITCODE` on dependent steps. Always quote git refs containing `@` (e.g., `'@{u}'`, `'@{upstream}'`).
- **Temp files**: use `$env:TEMP` or `.scratch/` (for example `--body-file "$env:TEMP\pr-body.md"`), never Unix-only temp paths, and clean up with `Remove-Item`.
- **Execution surfaces**: use `gh` CLI via `run_command` for standard GitHub commands, OR the bundled zero-dependency Bun CLI (`bun "<skill-root>/scripts/cli.ts" <group> <op> --repo owner/name ...`) for typed JSON output, pagination, waiting (`pr wait`, `run wait`), and operations `gh` lacks (`pr reviews`, `pr reply-to-thread`, `pr resolve-thread`, `ruleset`, `branch-protection`).
- **Waiting for CI**: never poll with `sleep` in a shell loop. Use `run_command` with `NotificationTimeoutSeconds` (or `schedule` / `manage_task`) running `bun "<skill-root>/scripts/cli.ts" pr wait ...` or `gh pr checks --watch`. See [references/waiting.md](references/waiting.md).

## Rules

1. **PASS `--repo owner/name` EXPLICITLY** whenever your working directory might differ from the target repository.
2. **NEVER READ `scripts/src/` TO LEARN AN OPERATION.** Run `bun "<skill-root>/scripts/cli.ts" <group> --help` or `<group> <op> --help` to see its exact flags and JSON schema. Every list returns `{ ...scope, items, truncated }`.
3. **NEVER MERGE WITHOUT VERIFYING `headSha`.** Read `pr view` (`mergeState`, `reviewDecision`, `headSha`) and `pr checks`, then merge with `--match-head-sha <40-char-sha>` (or `gh pr merge --match-head-sha <sha>`). If the head moved after verification, stop and re-verify instead of landing unchecked commits.
4. **NEVER POLL CHECKS OR SLEEP FOR CI.** Read [references/waiting.md](references/waiting.md) before arming a long wait.
5. **A WRITE THAT FAILS WITH `server` OR `network` MAY HAVE LANDED.** Writes are never retried automatically. Read the target back (`pr view`, `issue view`) before re-sending to avoid duplicate comments or actions.
6. **BEFORE CREATING OR CONFIGURING A REPO, READ THE REFERENCE FOR THAT STEP.**
   - Repo creation, description, topics, README, merge options, labels, secrets: [references/repo-setup.md](references/repo-setup.md)
   - Rulesets and branch protection: [references/branch-rules.md](references/branch-rules.md)
   - Workflow files and pinned action SHAs: [references/workflows.md](references/workflows.md)
7. **CHANGE REPO SETTINGS ONLY WHERE THE TASK OWNS THE REPO.** On a shared repo, visibility, rulesets, secrets, Actions, and merge options belong to the owner: read and report, write only on their word.
8. **PR BODY SCREENSHOTS GO THROUGH GITHUB USER ATTACHMENTS ONLY.** Never commit temporary images, never use Releases or external image hosts: [references/evidence-attachments.md](references/evidence-attachments.md).

## Pull requests, issues, runs (`gh` CLI & `scripts/cli.ts`)

| Task | `gh` CLI | `cli.ts` typed operation | Notes |
|---|---|---|---|
| View PR | `gh pr view <n> --repo o/n --json ...` | `pr view --repo o/n --number <n>` | `cli.ts` returns `headSha`, `baseSha`, `mergeState`, `reviewDecision`, `checks` rollup; `--comments N` / `--commits N` |
| PR checks | `gh pr checks <n> --repo o/n` | `pr checks --repo o/n --number <n>` | `cli.ts` adds `bucket`, `required`, `runId`, `counts`; `--only fail` filters |
| Wait for PR checks | `gh pr checks <n> --watch` | `pr wait --repo o/n --number <n> --head-sha <sha>` | Returns `verdict`: `pass`, `fail`, `timeout`, `no_checks`, `head_moved` |
| List / status PRs | `gh pr list` / `gh pr status` | `pr list` / `pr status` | `cli.ts` follows pagination and sets `truncated` |
| PR diff / files | `gh pr diff <n>` | `pr files` / `pr diff` | Read `files` first; `diff` supports `--max-bytes` |
| Create / edit / comment / ready / close | `gh pr create --body-file ...` / `edit` / `comment` / `ready` / `close` | `pr create` / `edit` / `comment` / `ready` / `close` | `cli.ts` supports `--body-file <path\|->` on any text field |
| Review / update branch / revert / lock | `gh pr review` / `update-branch` / `lock` | `pr review` / `update-branch` / `revert` / `lock` / `unlock` | `update-branch --expected-head-sha` refuses a moved head |
| Review threads (no `gh` equivalent) | — | `pr reviews`, `pr reply-to-thread`, `pr resolve-thread`, `pr dismiss-review` | Use `--unresolved-only` to list open threads; reply first, then resolve |
| Checkout PR | `gh pr checkout <n>` | `pr checkout --repo o/n --number <n> --dir <path>` | Runs git in `--dir` |
| Merge PR | `gh pr merge <n> --match-head-sha <sha>` | `pr merge --repo o/n --number <n> --match-head-sha <sha>` | Always pass the verified 40-char `headSha` (Rule 3) |
| Issues | `gh issue view/list/status/create/edit/comment/close/reopen` | `issue view/list/status/create/edit/comment/close` | `pin`, `unpin`, `lock`, `unlock`, `transfer`, `develop`, `delete` also supported |
| Workflow runs | `gh run list/view` | `run list` / `run view` | Filter by `--workflow`, `--branch`, `--sha`, `--status` |
| Failed logs / jobs | `gh run view <id> --log-failed` | `run logs --repo o/n --run-id <id>` / `run job` | Pass `--grep "##[error]"` on `run logs` to skip runner cleanup noise |
| Wait / rerun / cancel / download | `gh run watch/rerun/cancel/download` | `run wait` / `rerun` / `cancel` / `download` | Cancel only runs you started |
| Workflows & caches | `gh workflow list/view/run/enable/disable`, `gh cache list/delete` | `workflow *`, `run dispatch`, `cache *` | |
| Commits & check annotations | `gh api repos/{o}/{r}/commits/{ref}` | `commit view/list/status/checks`, `check annotations` | `check annotations` gives `path`, `startLine`, `level`, `message` |

## Repositories, rulesets, releases, secrets, raw API

| Task | `gh` CLI | `cli.ts` / SDK operation | Notes |
|---|---|---|---|
| Repo read / manage | `gh repo view/list/create/edit/rename/archive/fork/sync/delete` | `repo view/list/create/edit/rename/archive/unarchive/fork/sync/delete` | `delete` requires `confirm` equal to `owner/name` and `delete_repo` scope |
| Repo files / clone | `gh repo clone` | `repo read-file` / `read-dir` / `url` / `clone` | |
| Rulesets & branch protection | `gh ruleset list/view/check` | `ruleset list/view/check/create/edit/delete`, `branch-protection view/set/delete` | Read [references/branch-rules.md](references/branch-rules.md) first |
| Releases & assets | `gh release list/view/create/edit/upload/download/delete` | `release *` | |
| Labels, secrets, variables | `gh label *`, `gh secret *`, `gh variable *` | `label *`, `secret *`, `variable *` | Secrets on CLI use `--input <file\|->` only, never flags or argv |
| Gists, projects, discussions, codespaces, keys | `gh gist/project/codespace/ssh-key/gpg-key *` | `gist.*`, `project.*`, `discussion.*`, `codespace.*`, `ssh-key.*`, `gpg-key.*` | |
| Search & auth | `gh search *`, `gh auth status` | `search issues/code/repos/commits`, `status`, `org list`, `auth status` | `auth status` reports login and scopes without exposing the token |
| Raw REST / GraphQL | `gh api <route>` / `gh api graphql` | `api rest` / `api graphql` / `api rate` | Use `--pick a,b.c` on `cli.ts` like `gh --jq` |
| Branches, tags, compare | `gh api .../branches`, `.../compare/{base}...{head}` | `branch *`, `tag *`, `repo compare` | |

**Run directly on `gh` CLI (not wrapped by `cli.ts`):** `gh auth login/logout/refresh/switch/setup-git/token`, `gh alias`, `gh completion`, `gh config`, `gh extension`, `gh repo set-default`, `gh attestation verify`, `gh release verify`.

## Errors (when using `cli.ts` / `sdk.ts`)

Every failure in `cli.ts` / `sdk.ts` carries a `kind` and a `hint`. Branch on `kind`, never message text:

- `conflict`: not mergeable, or head moved. Re-read `pr view`; **DO NOT RETRY**.
- `not_found`: missing resource or private repo invisible to the current token.
- `forbidden`: missing token scope (`auth status`) or plan limitation.
- `rate_limited`: reset time is in `hint`; waits of 60s or less happen automatically.
- `usage`: schema validation failed; nothing was sent.
- `git`: a local `git` command invoked by `pr checkout` / `repo clone` exited non-zero.

## Auth & CLI / MCP options

- Auth precedence for `cli.ts`: `GH_TOKEN`, then `GITHUB_TOKEN`, then the active `gh` login.
- `cli.ts` CLI helpers: `--pick a,b.c` extracts fields; `--<field>-file <path|->` reads large text fields from a file or stdin; `--help` works at every level.
- MCP mode (if needed by an external client): `bun "<skill-root>/scripts/cli.ts" mcp` (`--read-only` drops writers).
