---
description: Quick fix — focused bug fix or small change on its own branch, verified and sent as a PR
argument-hint: <what to fix, or an issue number>
---

# Fix: $ARGUMENTS

**Goal**: a minimal, verified fix with its own PR. No plan or task files.

1. **Understand.** If `$ARGUMENTS` is an issue number, read it (`gh issue view <n>`). Read
   `CLAUDE.md`, `MEMORY.md`, the docs of the affected area and the affected code. Reproduce the
   problem when possible (a failing test is the best reproduction). If the cause or the expected
   behaviour is unclear, ask. If it grows beyond ~3 files or needs design, stop and propose
   `/dev-1-plan`.
2. **Branch** `fix/<slug>` from an up-to-date `master` (unless the user wants it on the current
   branch).
3. **Fix** with the smallest change that solves it, plus a test that would have caught it.
4. **Verify** through Docker (`dev-workflow`): `make lint`, the touched area's tests
   (`make test-one T=…`), the full suite (`make test-run`), the site build if `site/` changed, and the
   image build if the `Dockerfile` or dependencies changed.
5. **QA**: for anything beyond a trivial change, launch the `qa` subagent with a short description
   of the fix instead of a task id (it reviews `git diff` and re-runs the suite).
6. **Ship**: `/push` (commit, push, PR with `Closes #<n>` when it fixes an issue, CI). Report the PR
   link and anything the user must check by hand. Other problems found on the way → a GitHub issue
   each, not part of this fix.
