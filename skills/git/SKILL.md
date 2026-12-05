---
name: git
description: "Local git: commit, push, worktree, base sync, rebase/squash/fixup, and history search (blame, bisect, log -S, reflog). Load before a task's first commit, push, or worktree, or pass /git in the subagent Prompt. GitHub PRs, checks, and merges belong to the `github` skill. Triggers: 'commit', 'push', 'rebase', 'worktree', 'who wrote', 'when was X added'."
---

# Git

Local git: state, commits, worktrees, base sync, history rewrite, push, history questions. Anything on GitHub itself (pull requests, checks, issues, merging) belongs to the `github` skill; hand it the head SHA you pushed.

Commit, push, rebase, reset, stash, or delete only when the user asked for it or a workflow they started requires it (`ulw-loop` commits each verified unit; a PR workflow pushes its branch). An investigative ask ends with findings.

## Shell & Environment Invariants (PowerShell / Windows)

- **Quote `@` refs in PowerShell**: always quote git references containing `@` (e.g., `'@{u}'`, `'@{upstream}'`, `'HEAD@{1}'`) to avoid PowerShell hashtable parsing errors (`MissingEqualsInHashLiteral`).
- **Command chaining**: in Windows PowerShell 5.1, `&&` is invalid; use `;` and check `$LASTEXITCODE` (or `if ($LASTEXITCODE -eq 0)` / `$?`) between dependent steps so a failed `fetch` or `checkout` stops what depends on it. On POSIX shells, use `set -e` or `&&`.
- **Use explicit repo paths**: pass `git -C <abs-path>` on every `run_command` call; a `cd` does not carry across calls.
- **No concurrent writes**: two git commands that write to one worktree never run at the same time (the second fails on `index.lock`).
- **Fetch before using remote refs**: fetch the exact ref (`git fetch origin <branch>`, `refs/pull/<n>/head`), then `git rev-parse --verify '<ref>^{commit}'` before checking out, diffing, or merging.
- **Keep output small**: use `--stat` or `--name-only` first, then read only the file needed.

## Reading state

`git status --short --branch` gives the upstream and ahead/behind. `git symbolic-ref --short refs/remotes/origin/HEAD` names the default branch, so never guess `main` or `master`. `git log -15 --format="%h %s"` shows the message style. `git diff A..B` compares the two tips, including what A gained since they split; `git diff A...B` shows only B's side since the merge base.

Missing upstream or missing `main`/`master` is normal; fall back to the best available branch or report the missing fact.

## Commits

1. Message style comes from the log: language, casing, prefix. Conventional Commits only where the log uses them.
2. One commit per behavior that could be reverted alone, with its tests. Generated files travel with the source that produced them.
3. **Stage the paths you name.** `git add -A`, `git add .`, and `commit -a` are for a worktree you created in which every change is yours; anywhere else they sweep in someone else's work.
4. Hooks run. `--no-verify` needs the user's word.
5. Commit under the repository's configured identity. If none is configured, report it; never invent one with `-c user.name=`.
6. Report commit hashes, subjects, and what is still uncommitted.

## Worktrees

- One task, one worktree on its own branch: fetch, then `git worktree add -b <branch> <path> origin/<base>`. Read `git worktree list` first; a branch checked out elsewhere cannot be checked out or force-moved here.
- **No `git stash` where worktrees share a repository.** The stash belongs to all of them, and a `stash pop` in the wrong one drops foreign changes into your tree. Park work as a commit on your branch.
- Remove what you added (`git worktree remove <path>`, then delete the branch) once its work is merged or abandoned.

## Syncing with the base, rewriting, pushing

- Follow the repository's rule for merge versus rebase. Without one, merge the base into a branch that is already pushed and rebase only unpushed work.
- Preview first: `git merge-tree --write-tree --name-only HEAD origin/<base>` exits 1 and lists conflicted paths without touching the tree.
- A merge that stops on a conflict exits 1: list conflicted paths with `git diff --name-only --diff-filter=U`, and resolve each by reading both sides. A generated file, bundle, or lockfile is regenerated from the resolved sources, never picked with `--ours` or `--theirs`.
- **Never push while a merge or rebase is in progress.** Before every push, `git status` must show no operation in progress and no unmerged paths, and checks must have passed on this exact HEAD.
- Never rewrite `main`, `master`, `dev`, or a release branch. On your own pushed branch use `--force-with-lease`, never `--force`.
- Fixups: `git commit --fixup=<hash>`, then `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <base>`. A rebase gone wrong: `git rebase --abort` first, reflog after.
- `reset --hard` and `clean` destroy uncommitted work: run them only in a tree whose `status` you just read.
- After a push, read the pushed head SHA back (`git ls-remote origin refs/heads/<branch>`) and hand it to the `github` skill for PR checks/waiting/merging. Never poll with `sleep`.

## History questions

`git log -S "<text>"` (a string's count changed), `git log -G "<regex>"` (a diff line matches), `git blame -L a,b -- <file>`, `git log --follow -- <file>`, `git bisect` with a deterministic test and known good and bad commits, `git reflog` for local movement. Answer with the commit hash, subject, and path that prove it, and say what stays unproven.
